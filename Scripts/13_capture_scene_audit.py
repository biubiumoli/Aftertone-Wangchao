"""UE 5.8 GPU MRQ Scene Visual Audit Capture across ALL 3 gameplay levels (11 key angles!).

Run with GPU-enabled UnrealEditor (NOT -NullRHI):
  /Users/Shared/Epic Games/UE_5.8/Engine/Binaries/Mac/UnrealEditor \
    ./AftertoneUE.uproject \
    -ExecutePythonScript=./Scripts/13_capture_scene_audit.py \
    -Unattended -NoSplash -NoSound

Captures 1280x720 real Metal Lumen + Volumetric Fog + ACES PostProcess PNGs into Saved/V13Audit/,
then automatically deletes all temporary V13AuditCam_* actors and /Game/__V13Audit sequences
and re-saves all 3 maps cleanly!
"""
import json
import shutil
import traceback
from pathlib import Path
import unreal as ue

PROJECT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
OUT_DIR = PROJECT / "Saved/V13Audit"
WORK_DIR = OUT_DIR / "_raw"
MANIFEST = OUT_DIR / "audit_manifest.json"
TEMP_FOLDER = "/Game/__V13Audit"
SIZE = (1280, 720)
FRAMES_PER_VIEW = 6  # 6 frames per camera cut so Lumen GI & Exposure settle cleanly!

AUDIT_PLAN = [
    {
        "map": "/Game/Maps/L_Act1_Wangchao",
        "job": "M2_Act1",
        "views": [
            # (name, cam_loc, aim_loc, focal_mm)
            ("01_Dock_Interior_Walls_Ceiling", (-980, -140, 155), (-610, 65, 175), 22.0),
            ("02_Dock_WestWindow_Lifeboat", (-830, 10, 168), (-1630, 25, 178), 32.0),
            ("03_Commons_Hall_Ceiling_Earth", (-310, 310, 168), (150, -240, 158), 22.0),
            ("04_Commons_ChaoXun_Closeup", (180, -250, 172), (230, -1420, 188), 34.0),
            ("05_Quarters_Walls_Ceiling", (0, 520, 162), (0, 880, 155), 22.0),
            ("12_HeroProp_BuoyConsole_Closeup", (-612, -108, 138), (-640, -215, 115), 36.0),
            ("13_HeroProp_PowerCell_Closeup", (-615, 132, 138), (-640, 208, 124), 42.0),
        ],
    },
    {
        "map": "/Game/Maps/L_Medical_Lower",
        "job": "M3_Medical",
        "views": [
            ("06_Pumps_Well_Hydraulics", (-800, -170, 165), (-440, 115, 150), 22.0),
            ("07_Garden_MetaHumans_Nursery", (90, -125, 148), (330, 65, 128), 24.0),
            ("08_Cradle_Pod_ChaoXun", (780, 165, 168), (1120, -180, 160), 22.0),
            ("14_HeroProp_SignalLamp_Closeup", (910, -195, 138), (985, -285, 112), 40.0),
        ],
    },
    {
        "map": "/Game/Maps/L_Relay_Upper",
        "job": "M4_Relay",
        "views": [
            ("09_Lift_Shaft_Breakers", (-810, -160, 168), (-460, 110, 160), 22.0),
            ("10_Archive_TapeRacks", (-20, -145, 162), (320, 120, 158), 22.0),
            ("11_Antenna_270Gallery_Dish_Earth", (810, -120, 168), (1500, 15, 165), 22.0),
            ("15_HeroProp_TapeDeck_Closeup", (135, -135, 148), (120, -245, 128), 36.0),
            ("16_HeroProp_CopperSeal_Closeup", (-480, 28, 162), (-480, -55, 108), 44.0),
        ],
    },
]


class V13AuditCapture:
    def __init__(self):
        self.lib = ue.EditorAssetLibrary
        self.tools = ue.AssetToolsHelpers.get_asset_tools()
        self.levels = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
        self.actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
        self.ued = ue.get_editor_subsystem(ue.UnrealEditorSubsystem)
        self.created_seqs = []
        self.touched_maps = []
        self.job_meta = {}
        self.errors = []
        self.finished = False

    def start(self):
        if WORK_DIR.exists():
            shutil.rmtree(WORK_DIR)
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        WORK_DIR.mkdir(parents=True, exist_ok=True)

        self.subsystem = ue.get_editor_subsystem(ue.MoviePipelineQueueSubsystem)
        if self.subsystem.is_rendering():
            raise RuntimeError("MRQ is already rendering")
        self.queue = ue.MoviePipelineQueue()

        for entry in AUDIT_PLAN:
            self._prepare_map_job(entry)

        self.executor = ue.MoviePipelinePIEExecutor(self.subsystem)
        self.executor.on_individual_job_work_finished_delegate.add_callable_unique(self.on_job)
        self.executor.on_executor_errored_delegate.add_callable_unique(self.on_error)
        self.executor.on_executor_finished_delegate.add_callable_unique(self.on_finished)
        ue.log(f"Starting V1.3 MRQ Visual Audit ({len(AUDIT_PLAN)} maps, 11 views)...")
        self.subsystem.render_queue_instance_with_executor_instance(self.queue, self.executor)

    def _prepare_map_job(self, entry):
        map_path = entry["map"]
        job_name = entry["job"]
        views = entry["views"]
        if not self.levels.load_level(map_path):
            raise RuntimeError(f"Failed to load {map_path}")
        self.touched_maps.append(map_path)

        # Clear any stale audit cameras
        for a in list(self.actors.get_all_level_actors()):
            if a.get_actor_label().startswith("V13AuditCam_"):
                self.actors.destroy_actor(a)

        # Spawn temporary CineCameraActors for each view
        cams = []
        for vname, loc, aim, focal_mm in views:
            pos = ue.Vector(float(loc[0]), float(loc[1]), float(loc[2]))
            rot = ue.MathLibrary.find_look_at_rotation(pos, ue.Vector(float(aim[0]), float(aim[1]), float(aim[2])))
            cam = self.actors.spawn_actor_from_class(ue.CineCameraActor, pos, rot)
            if cam is None:
                raise RuntimeError(f"Failed to spawn CineCameraActor {vname}")
            cam.set_actor_label(f"V13AuditCam_{vname}")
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
            raise RuntimeError(f"Failed to save temporary audit cameras in {map_path}")

        world = self.ued.get_editor_world()
        self.lib.make_directory(TEMP_FOLDER)
        seq_name = f"SEQ_{job_name}"
        seq_path = f"{TEMP_FOLDER}/{seq_name}"
        if self.lib.does_asset_exist(seq_path):
            self.lib.delete_asset(seq_path)
        seq = self.tools.create_asset(seq_name, TEMP_FOLDER, ue.LevelSequence, ue.LevelSequenceFactoryNew())
        if not isinstance(seq, ue.LevelSequence):
            raise RuntimeError(f"Failed to create temp sequence {seq_path}")
        self.created_seqs.append(seq_path)

        total_frames = len(cams) * FRAMES_PER_VIEW
        seq.set_display_rate(ue.FrameRate(24, 1))
        seq.set_playback_start(0)
        seq.set_playback_end(total_frames)
        cut_track = seq.add_track(ue.MovieSceneCameraCutTrack)

        frame_map = {}
        for idx, (vname, cam) in enumerate(cams):
            binding = seq.add_possessable(cam)
            sec = cut_track.add_section()
            f0 = idx * FRAMES_PER_VIEW
            f1 = (idx + 1) * FRAMES_PER_VIEW
            sec.set_range(f0, f1)
            sec.set_camera_binding_id(seq.get_binding_id(binding))
            # Pick the settled final frame of this cut!
            frame_map[f1 - 1] = vname

        if not self.lib.save_loaded_asset(seq, only_if_is_dirty=False):
            raise RuntimeError(f"Failed to save temp sequence {seq_path}")

        shot_dir = WORK_DIR / job_name
        shot_dir.mkdir(parents=True, exist_ok=True)
        self.job_meta[job_name] = {"map": map_path, "shot_dir": shot_dir, "frame_map": frame_map}

        job = self.queue.allocate_new_job(ue.MoviePipelineExecutorJob)
        job.set_config_mode(ue.MoviePipelineConfigMode.PRESET)
        job.job_name = job_name
        job.sequence = ue.SoftObjectPath(seq.get_path_name())
        job.map = ue.SoftObjectPath(world.get_path_name())
        cfg = job.get_configuration()
        out = cfg.find_or_add_setting_by_class(ue.MoviePipelineOutputSetting)
        out.output_resolution = ue.IntPoint(*SIZE)
        out.output_directory = ue.DirectoryPath(str(shot_dir))
        out.file_name_format = job_name + ".{frame_number}"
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
        cfg.find_or_add_setting_by_class(ue.MoviePipelineGameOverrideSetting)

    def on_error(self, executor, pipeline, fatal, reason):
        if fatal:
            self.errors.append(str(reason))
        ue.log_warning(f"V13Audit MRQ (fatal={fatal}): {reason}")

    def on_job(self, data):
        jname = str(data.job.job_name)
        ue.log(f"V13Audit job finished: {jname} success={data.success}")
        if not data.success:
            self.errors.append(f"Job {jname} failed")

    def on_finished(self, executor, success):
        if self.finished:
            return
        self.finished = True
        exported = {}
        try:
            for jname, meta in self.job_meta.items():
                shot_dir = meta["shot_dir"]
                for frame_idx, vname in meta["frame_map"].items():
                    cand = shot_dir / f"{jname}.{frame_idx:04d}.png"
                    if not cand.exists():
                        # Fallback search by frame suffix
                        matches = sorted(shot_dir.glob(f"*{frame_idx:04d}.png"))
                        cand = matches[0] if matches else cand
                    if not cand.exists():
                        raise RuntimeError(f"Missing rendered frame {cand}")
                    dst = OUT_DIR / f"{vname}.png"
                    shutil.copy2(cand, dst)
                    exported[vname] = str(dst)
            MANIFEST.write_text(json.dumps({
                "status": "ok" if (success and not self.errors) else "failed",
                "errors": self.errors,
                "count": len(exported),
                "views": exported,
            }, indent=2, ensure_ascii=False))
            ue.log(f"V13Audit exported {len(exported)} PNGs to {OUT_DIR}")
        except Exception:
            err = traceback.format_exc()
            ue.log_error(err)
            MANIFEST.write_text(json.dumps({"status": "failed", "error": err}, indent=2, ensure_ascii=False))
        finally:
            # Clean up all temporary audit cameras from every map and delete /Game/__V13Audit!
            try:
                for sp in self.created_seqs:
                    if self.lib.does_asset_exist(sp):
                        self.lib.delete_asset(sp)
                for mp in self.touched_maps:
                    if self.levels.load_level(mp):
                        removed = 0
                        for a in list(self.actors.get_all_level_actors()):
                            if a.get_actor_label().startswith("V13AuditCam_"):
                                self.actors.destroy_actor(a)
                                removed += 1
                        if removed:
                            self.levels.save_current_level()
                            ue.log(f"Cleaned {removed} audit cameras from {mp}")
            except Exception as exc:
                ue.log_warning(f"Audit cleanup warning: {exc}")
            finally:
                ue.EditorPythonScripting.set_keep_python_script_alive(False)
                try:
                    ue.SystemLibrary.execute_console_command(None, "QUIT_EDITOR")
                except Exception:
                    pass


cap = V13AuditCapture()
setattr(ue, "_aftertone_v13_audit", cap)
ue.EditorPythonScripting.set_keep_python_script_alive(True)
try:
    cap.start()
except Exception:
    err = traceback.format_exc()
    ue.log_error(err)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps({"status": "failed", "error": err}, indent=2, ensure_ascii=False))
    ue.EditorPythonScripting.set_keep_python_script_alive(False)
    try:
        ue.SystemLibrary.execute_console_command(None, "QUIT_EDITOR")
    except Exception:
        pass
