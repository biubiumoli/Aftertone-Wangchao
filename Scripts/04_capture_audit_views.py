"""UE 5.8 foreground editor -ExecutePythonScript capture; ordinary Python --verify RUN_ID."""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import struct
import sys
import time
import traceback
import uuid
import zlib

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT/"Scripts"))
from clinic_detail_views import ensure, DETAIL_FRAMES
REVIEW = PROJECT / "Review" / "01"
MANIFEST = REVIEW / "audit_capture.json"
MAP = "/Game/Maps/L_Clinic_Awakening"
SEQUENCE = "/Game/Cinematics/SEQ_CenYao_Awakening"
SIZE = (3840, 2160)
VIEWS = {"Audit_SupineStart": 0.0, "Audit_Front": 16.9, "Audit_ThreeQuarter": 13.0, "Audit_Side": 8.5,
         "Audit_Rear": 13.0, "Audit_Overhead": 6.0, **{k:v/24 for k,v in DETAIL_FRAMES.items()}}


def write_json(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(path)


def check_png(path):
    data = path.read_bytes()
    if data[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" or struct.unpack(">II", data[16:24]) != SIZE:
        raise ValueError(f"Invalid PNG or unexpected resolution: {path}")
    index = 8
    saw_data = False
    while index + 12 <= len(data):
        length = struct.unpack_from(">I", data, index)[0]
        tag = data[index+4:index+8]
        end = index + 8 + length
        if end+4 > len(data) or zlib.crc32(data[index+4:end]) != struct.unpack_from(">I", data, end)[0]:
            raise ValueError(f"Truncated PNG or CRC mismatch: {path}")
        saw_data |= tag == b"IDAT" and length > 0
        index = end + 4
        if tag == b"IEND" and length == 0 and saw_data and index == len(data):
            return hashlib.sha256(data).hexdigest()
    raise ValueError(f"Incomplete PNG: {path}")


def verify(run_id):
    manifest = json.loads(MANIFEST.read_text())
    if manifest["run_id"] != run_id or manifest["map"] != MAP or manifest["sequence"] != SEQUENCE:
        raise RuntimeError("Published files belong to a different capture.")
    if set(manifest["views"]) != set(VIEWS):
        raise RuntimeError("Missing camera evidence.")
    hashes = set()
    for label, seconds in VIEWS.items():
        view = manifest["views"][label]
        filename = label + ".png"
        path = REVIEW / filename
        if view["file"] != filename or view["requested_seconds"] != seconds:
            raise RuntimeError(f"Incorrect camera evidence for {label}")
        if path.stat().st_mtime_ns < manifest["started_ns"]:
            raise RuntimeError(f"File predates capture: {path}")
        digest = check_png(path)
        if digest != view["sha256"] or digest in hashes:
            raise RuntimeError(f"Unexpected image hash: {path}")
        hashes.add(digest)
    return manifest


class Capture:
    def __init__(self, ue):
        self.ue = ue
        self.run = os.environ.get("AFTERTONE_CAPTURE_RUN_ID") or uuid.uuid4().hex
        if not re.fullmatch(r"[a-zA-Z0-9_]{1,64}", self.run):
            raise ValueError("AFTERTONE_CAPTURE_RUN_ID must be alphanumeric or underscores.")
        self.started = time.time_ns()
        self.work = PROJECT / "Saved" / "AuditCaptures" / self.run
        self.work.mkdir(parents=True, exist_ok=False)
        self.asset_folder = "/Game/__AuditCapture/R_" + self.run
        self.created_assets = []
        self.views = {}
        self.rendered = {}
        self.errors = []
        self.finished = False

    def status(self, state, **details):
        write_json(self.work / "status.json", {"run_id": self.run, "state": state, **details})

    def start(self):
        ue = self.ue
        self.status("preparing")
        level = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
        if not level.load_level(MAP):
            raise RuntimeError(f"Could not open {MAP}")
        ensure(ue, PROJECT, measured=True)
        if not level.save_current_level():
            raise RuntimeError("Unable to persist measured audit cameras for MRQ")
        world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
        actors = ue.get_editor_subsystem(ue.EditorActorSubsystem).get_all_level_actors()
        source = ue.load_asset(SEQUENCE)
        if not isinstance(source, ue.LevelSequence):
            raise RuntimeError(f"Missing LevelSequence {SEQUENCE}")
        if not any(a.get_actor_label() == "CenYao" for a in actors):
            raise RuntimeError("The map must contain the assembled CenYao actor.")
        self.subsystem = ue.get_editor_subsystem(ue.MoviePipelineQueueSubsystem)
        if self.subsystem.is_rendering():
            raise RuntimeError("Another render is in progress.")
        self.queue = ue.MoviePipelineQueue()
        for label, seconds in VIEWS.items():
            found = [a for a in actors if a.get_actor_label() == label and isinstance(a, ue.CineCameraActor)]
            if len(found) != 1:
                raise RuntimeError(f"Expected one CineCameraActor named {label}, found {len(found)}")
            self.add_job(source, world, found[0], label, seconds)
        self.executor = ue.MoviePipelinePIEExecutor(self.subsystem)
        self.executor.on_individual_job_work_finished_delegate.add_callable_unique(self.on_job)
        self.executor.on_executor_errored_delegate.add_callable_unique(self.on_error)
        self.executor.on_executor_finished_delegate.add_callable_unique(self.on_finished)
        self.status("rendering", views=self.views)
        ue.log(f"Starting seven MRQ stills under {self.work}")
        self.subsystem.render_queue_instance_with_executor_instance(self.queue, self.executor)

    def add_job(self, source, world, camera, label, seconds):
        ue = self.ue
        sequence = ue.AssetToolsHelpers.get_asset_tools().duplicate_asset(label, self.asset_folder, source)
        if not sequence:
            raise RuntimeError(f"Could not duplicate sequence for {label}")
        self.created_assets.append(sequence.get_path_name())
        for cut in sequence.find_tracks_by_type(ue.MovieSceneCameraCutTrack):
            sequence.remove_track(cut)
        if label=="Audit_NeutralFace":
            # Remove the facial animation on this disposable shot only. Body FK and head pose still play.
            removed=0
            for binding in sequence.get_bindings():
                if any(isinstance(o,ue.SkeletalMeshComponent) and o.get_name().lower()=="face"
                       for o in sequence.locate_bound_objects(binding,world)):
                    for track in binding.get_tracks():
                        if isinstance(track,ue.MovieSceneControlRigParameterTrack):
                            binding.remove_track(track)
                            removed+=1
            if removed!=1:
                raise RuntimeError(f"Expected one facial rig in neutral portrait, found {removed}")
        binding = sequence.add_possessable(camera)
        if camera not in sequence.locate_bound_objects(binding, world):
            raise RuntimeError(f"Possessable failed to resolve to {label} in {MAP}")
        section = sequence.add_track(ue.MovieSceneCameraCutTrack).add_section()
        start, end = sequence.get_playback_start(), sequence.get_playback_end()
        section.set_range(start, end)
        section.set_camera_binding_id(sequence.get_binding_id(binding))
        if not ue.EditorAssetLibrary.save_loaded_asset(sequence, only_if_is_dirty=False):
            raise RuntimeError(f"Failed to save audit camera cut for {label}")

        rate = sequence.get_display_rate()
        fps = rate.numerator / rate.denominator
        frame = start + math.floor(seconds * fps + .5)
        if not start <= frame < end:
            raise ValueError(f"{label}: capture outside sequence range")
        self.views[label] = {"requested_seconds": seconds, "display_frame": frame,
            "actual_seconds": (frame-start)/fps, "display_rate": [rate.numerator, rate.denominator],
            "camera_actor": camera.get_path_name(), "file": label+".png"}
        job = self.queue.allocate_new_job(ue.MoviePipelineExecutorJob)
        job.set_config_mode(ue.MoviePipelineConfigMode.PRESET)
        job.job_name = label
        job.sequence = ue.SoftObjectPath(sequence.get_path_name())
        job.map = ue.SoftObjectPath(world.get_path_name())
        config = job.get_configuration()
        output = config.find_or_add_setting_by_class(ue.MoviePipelineOutputSetting)
        output.output_resolution = ue.IntPoint(*SIZE)
        shot_dir = self.work / label
        shot_dir.mkdir()
        output.output_directory = ue.DirectoryPath(str(shot_dir))
        output.file_name_format = label + ".{frame_number}"
        output.use_custom_playback_range = True
        output.custom_start_frame, output.custom_end_frame = frame, frame+1
        output.handle_frame_count = 0
        output.flush_disk_writes_per_shot = True
        config.find_or_add_setting_by_class(ue.MoviePipelineImageSequenceOutput_PNG)
        deferred = config.find_or_add_setting_by_class(ue.MoviePipelineDeferredPassBase)
        deferred.disable_multisample_effects = True
        aa = config.find_or_add_setting_by_class(ue.MoviePipelineAntiAliasingSetting)
        aa.spatial_sample_count = 4
        aa.temporal_sample_count = 1
        aa.engine_warm_up_count = 24
        aa.render_warm_up_count = 8
        # The 5.8 default SoftGameModeOverride is AMoviePipelineGameMode, a
        # GameModeBase that hides player and HUD and never invokes the E trigger.
        config.find_or_add_setting_by_class(ue.MoviePipelineGameOverrideSetting)

    def on_error(self, executor, pipeline, fatal, reason):
        if fatal:
            self.errors.append(str(reason))
        self.ue.log_warning(f"MRQ diagnostic (fatal={fatal}): {reason}")

    def on_job(self, data):
        try:
            label = str(data.job.job_name)
            paths = [Path(str(p)).resolve() for shot in data.shot_data
                     for result in shot.render_pass_data.values() for p in result.file_paths]
            if label in self.rendered or label not in VIEWS or not data.success or len(paths) != 1:
                raise RuntimeError(f"Expected one successful PNG for {label}, got {paths}")
            path = paths[0]
            if path.parent != self.work / label or path.suffix.lower() != ".png":
                raise RuntimeError(f"Unexpected render path {path}")
            if path.stat().st_mtime_ns < self.started:
                raise RuntimeError(f"Render file predates this run: {path}")
            self.views[label]["sha256"] = check_png(path)
            self.rendered[label] = path
            self.status("rendering", completed=list(self.rendered))
        except Exception:
            self.errors.append(traceback.format_exc())

    def on_finished(self, executor, success):
        self.finish(success)

    def finish(self, success):
        if self.finished:
            return
        self.finished = True
        try:
            if not success or self.errors or set(self.rendered) != set(VIEWS):
                raise RuntimeError(f"Capture incomplete: {list(self.rendered)}; {self.errors}")
            if len({v["sha256"] for v in self.views.values()}) != len(VIEWS):
                raise RuntimeError("Duplicate camera images in MRQ outputs.")
            REVIEW.mkdir(parents=True,exist_ok=True)
            # Publish only after all seven job callbacks validate. The manifest is
            # the commit marker; callers verify its run ID and every image hash.
            for label, path in self.rendered.items():
                path.replace(REVIEW / self.views[label]["file"])
            write_json(MANIFEST, {"run_id":self.run, "started_ns":self.started,
                       "map":MAP, "sequence":SEQUENCE, "renderer":"UE 5.8 MRQ Deferred",
                       "resolution":SIZE, "views":self.views})
            verify(self.run)
            self.status("verified", manifest=str(MANIFEST))
            self.ue.log(f"Verified MRQ audit capture {self.run}: {MANIFEST}")
        except Exception:
            reason = traceback.format_exc()
            self.ue.log_error(reason)
            self.status("failed", error=reason)
        finally:
            try:
                for name in self.created_assets:
                    if not self.ue.EditorAssetLibrary.delete_asset(name):
                        self.ue.log_warning(f"Could not clear temporary capture asset {name}")
            finally:
                self.ue.EditorPythonScripting.set_keep_python_script_alive(False)


if "--verify" in sys.argv:
    i = sys.argv.index("--verify")
    print("Verified seven 3840 x 2160 MRQ PNGs:", verify(sys.argv[i+1])["run_id"])
else:
    import unreal
    # Retain Python-bound methods and their executor across asynchronous PIE sessions.
    capture = Capture(unreal)
    setattr(unreal, "_aftertone_audit_capture", capture)
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    try:
        capture.start()
    except Exception:
        capture.errors.append(traceback.format_exc())
        capture.finish(False)
