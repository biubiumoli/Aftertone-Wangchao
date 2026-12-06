"""UE 5.8 Metal GPU MRQ Visual Audit for v1.5 Cast Overhaul & Zero-Clipping Verification.
Renders 6 targeted close-up & wide views in /Game/Maps/L_Medical_Lower with ALL 15 Cast_* visible
(GameModeOverride = GameModeBase so runtime visibility filter doesn't hide seated pod/nursery actors!).
"""
import json
import shutil
import traceback
from pathlib import Path
import unreal as ue

PROJECT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
OUT_DIR = PROJECT / "Saved/V15Audit"
WORK_DIR = OUT_DIR / "_raw"
MANIFEST = OUT_DIR / "v15_cast_audit.json"
TEMP_FOLDER = "/Game/__V15Audit"
SIZE = (1280, 720)
FRAMES_PER_VIEW = 8

VIEWS = [
    # 1. Wide shot of Seventh Nursery: all 6 children + Liang Qiu + south stools/bunks clearance check!
    ("V15_01_Nursery_Wide", (110, -55, 138), (380, 50, 95), 24.0),
    # 2. Close-up of Xiao Sui, Xiao Nan, Yan Yan, Dou Zi, Xia Mi, A Zhao (faces, hair, hats, scarves, outfits!)
    ("V15_02_Nursery_Kids_Closeup", (150, 35, 118), (350, 35, 92), 34.0),
    # 3. Unobstructed full-body close-up of Liang Qiu in Nursery beside Whale Mural (head to cloth shoes!)
    ("V15_03_LiangQiu_FullBody", (175, 105, 106), (295, 215, 86), 28.0),
    # 4. Exact bug-repro angle right in front of POD-04 LaunchDesk (MUST show ZERO head clipping!)
    ("V15_04_Pod_LaunchDesk_Check", (1170, 20, 142), (1260, 125, 145), 28.0),
    # 5. Escape Pod North Bench close-up: Seated Liang Qiu + Xiao Sui on east PodBench_N (check bench & feet!)
    ("V15_05_Pod_Seated_Crew_N", (1280, -25, 125), (1375, 200, 82), 28.0),
    # 6. Escape Pod South Bench close-up: All 5 seated children on PodBench_S (check bench Z & zero clip!)
    ("V15_06_Pod_Seated_Kids_S", (1270, 45, 118), (1310, -178, 72), 24.0),
]


class V15CastAudit:
    def __init__(self):
        self.lib = ue.EditorAssetLibrary
        self.tools = ue.AssetToolsHelpers.get_asset_tools()
        self.levels = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
        self.actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
        self.ued = ue.get_editor_subsystem(ue.UnrealEditorSubsystem)
        self.errors = []
        self.finished = False
        self.seq_path = f"{TEMP_FOLDER}/SEQ_V15CastAudit"
        self.frame_map = {}

    def start(self):
        if WORK_DIR.exists():
            shutil.rmtree(WORK_DIR)
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        WORK_DIR.mkdir(parents=True, exist_ok=True)

        map_path = "/Game/Maps/L_Medical_Lower"
        if not self.levels.load_level(map_path):
            raise RuntimeError(f"Failed to load {map_path}")

        for a in list(self.actors.get_all_level_actors()):
            if a.get_actor_label().startswith("V15AuditCam_"):
                self.actors.destroy_actor(a)

        cams = []
        for vname, loc, aim, focal_mm in VIEWS:
            pos = ue.Vector(float(loc[0]), float(loc[1]), float(loc[2]))
            rot = ue.MathLibrary.find_look_at_rotation(pos, ue.Vector(float(aim[0]), float(aim[1]), float(aim[2])))
            cam = self.actors.spawn_actor_from_class(ue.CineCameraActor, pos, rot)
            cam.set_actor_label(f"V15AuditCam_{vname}")
            cc = cam.get_cine_camera_component()
            fb = ue.CameraFilmbackSettings()
            fb.sensor_width = 36.0
            fb.sensor_height = 20.25
            cc.set_editor_property("filmback", fb)
            cc.set_editor_property("current_focal_length", float(focal_mm))
            cc.set_editor_property("current_aperture", 8.0)
            fs = ue.CameraFocusSettings()
            fs.focus_method = ue.CameraFocusMethod.DISABLE
            cc.set_editor_property("focus_settings", fs)
            cams.append((vname, cam))

        if not self.levels.save_current_level():
            raise RuntimeError("Failed to save temp cameras")

        world = self.ued.get_editor_world()
        self.lib.make_directory(TEMP_FOLDER)
        if self.lib.does_asset_exist(self.seq_path):
            self.lib.delete_asset(self.seq_path)
        seq = self.tools.create_asset("SEQ_V15CastAudit", TEMP_FOLDER, ue.LevelSequence, ue.LevelSequenceFactoryNew())
        total_frames = len(cams) * FRAMES_PER_VIEW
        seq.set_display_rate(ue.FrameRate(24, 1))
        seq.set_playback_start(0)
        seq.set_playback_end(total_frames)
        cut_track = seq.add_track(ue.MovieSceneCameraCutTrack)

        for idx, (vname, cam) in enumerate(cams):
            binding = seq.add_possessable(cam)
            sec = cut_track.add_section()
            f0 = idx * FRAMES_PER_VIEW
            f1 = (idx + 1) * FRAMES_PER_VIEW
            sec.set_range(f0, f1)
            sec.set_camera_binding_id(seq.get_binding_id(binding))
            self.frame_map[f1 - 1] = vname

        self.lib.save_loaded_asset(seq, only_if_is_dirty=False)

        self.subsystem = ue.get_editor_subsystem(ue.MoviePipelineQueueSubsystem)
        self.queue = ue.MoviePipelineQueue()
        job = self.queue.allocate_new_job(ue.MoviePipelineExecutorJob)
        job.set_config_mode(ue.MoviePipelineConfigMode.PRESET)
        job.job_name = "V15Cast"
        job.sequence = ue.SoftObjectPath(seq.get_path_name())
        job.map = ue.SoftObjectPath(world.get_path_name())
        cfg = job.get_configuration()
        out = cfg.find_or_add_setting_by_class(ue.MoviePipelineOutputSetting)
        out.output_resolution = ue.IntPoint(*SIZE)
        out.output_directory = ue.DirectoryPath(str(WORK_DIR))
        out.file_name_format = "V15Cast.{frame_number}"
        out.use_custom_playback_range = True
        out.custom_start_frame = 0
        out.custom_end_frame = total_frames
        out.handle_frame_count = 0
        out.flush_disk_writes_per_shot = True
        cfg.find_or_add_setting_by_class(ue.MoviePipelineImageSequenceOutput_PNG)
        deferred = cfg.find_or_add_setting_by_class(ue.MoviePipelineDeferredPassBase)
        deferred.disable_multisample_effects = True
        aa = cfg.find_or_add_setting_by_class(ue.MoviePipelineAntiAliasingSetting)
        aa.spatial_sample_count = 2
        aa.temporal_sample_count = 1
        aa.engine_warm_up_count = 16
        aa.render_warm_up_count = 4
        gm = cfg.find_or_add_setting_by_class(ue.MoviePipelineGameOverrideSetting)
        gm.game_mode_override = ue.GameModeBase  # Keep ALL 15 Cast_* actors visible without gameplay hiding!

        self.executor = ue.MoviePipelinePIEExecutor(self.subsystem)
        self.executor.on_executor_errored_delegate.add_callable_unique(self.on_error)
        self.executor.on_executor_finished_delegate.add_callable_unique(self.on_finished)
        self.subsystem.render_queue_instance_with_executor_instance(self.queue, self.executor)

    def on_error(self, executor, pipeline, fatal, reason):
        if fatal:
            self.errors.append(str(reason))

    def on_finished(self, executor, success):
        if self.finished:
            return
        self.finished = True
        exported = {}
        try:
            for fidx, vname in self.frame_map.items():
                cand = WORK_DIR / f"V15Cast.{fidx:04d}.png"
                if not cand.exists():
                    ms = sorted(WORK_DIR.glob(f"*{fidx:04d}.png"))
                    cand = ms[0] if ms else cand
                dst = OUT_DIR / f"{vname}.png"
                shutil.copy2(cand, dst)
                exported[vname] = str(dst)
            MANIFEST.write_text(json.dumps({
                "status": "ok" if (success and not self.errors) else "failed",
                "errors": self.errors,
                "views": exported,
            }, indent=2, ensure_ascii=False))
        except Exception:
            MANIFEST.write_text(json.dumps({"status": "failed", "error": traceback.format_exc()}, indent=2))
        finally:
            try:
                if self.lib.does_asset_exist(self.seq_path):
                    self.lib.delete_asset(self.seq_path)
                if self.levels.load_level("/Game/Maps/L_Medical_Lower"):
                    for a in list(self.actors.get_all_level_actors()):
                        if a.get_actor_label().startswith("V15AuditCam_"):
                            self.actors.destroy_actor(a)
                    self.levels.save_current_level()
            finally:
                ue.EditorPythonScripting.set_keep_python_script_alive(False)
                try:
                    ue.SystemLibrary.execute_console_command(None, "QUIT_EDITOR")
                except Exception:
                    pass


cap = V15CastAudit()
setattr(ue, "_aftertone_v15_cast_audit", cap)
ue.EditorPythonScripting.set_keep_python_script_alive(True)
cap.start()
