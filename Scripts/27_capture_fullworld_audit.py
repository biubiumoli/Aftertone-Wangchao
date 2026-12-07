"""UE 5.8 Metal GPU MRQ Full-World Blind-Spot Visual Audit across ALL 4 gameplay maps.
Captures 5 previously uninspected spaces into Saved/FullWorldAudit/ and cleans up all temp cameras:
  1. FW_01_Act1_Commons_3DEarth      (L_Act1_Wangchao: Tide Commons + South window 3D NASA Earth)
  2. FW_02_Clinic_Awakening_CenYao   (L_Clinic_Awakening: Cen Yao CryoPod + gantry + East window 3D Earth)
  3. FW_03_Medical_Nursery_Sanctuary (L_Medical_Lower: Seventh Nursery with Liang Qiu & 6 children)
  4. FW_04_Relay_Archive_MAG09       (L_Relay_Upper: Voice Archive ARC-03 panel & copper tape racks)
  5. FW_05_Relay_Archive_TapeDesks   (L_Relay_Upper: Master/Pilot open-reel tape decks, shelf & warm desk lamp)
"""
import json
import shutil
import traceback
from pathlib import Path
import unreal as ue

PROJECT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
OUT_DIR = PROJECT / "Saved/FullWorldAudit"
WORK_DIR = OUT_DIR / "_raw"
MANIFEST = OUT_DIR / "fullworld_audit.json"
TEMP_FOLDER = "/Game/__FullWorldAudit"
SIZE = (1280, 720)
FRAMES_PER_VIEW = 6

MAP_SPECS = [
    (
        "/Game/Maps/L_Act1_Wangchao",
        "Act1",
        [
            ("FW_01_Act1_Commons_3DEarth", (-150, 260, 165), (10, -450, 152), 20.0),
        ],
    ),
    (
        "/Game/Maps/L_Clinic_Awakening",
        "Clinic",
        [
            ("FW_02_Clinic_Awakening_CenYao", (-185, 195, 160), (65, -75, 108), 22.0),
        ],
    ),
    (
        "/Game/Maps/L_Medical_Lower",
        "Medical",
        [
            ("FW_03_Medical_Nursery_Sanctuary", (115, -135, 152), (365, 85, 122), 22.0),
        ],
    ),
    (
        "/Game/Maps/L_Relay_Upper",
        "Relay",
        [
            ("FW_04_Relay_Archive_MAG09", (-15, -145, 158), (320, 145, 138), 22.0),
            ("FW_05_Relay_Archive_TapeDesks", (285, 165, 158), (225, -245, 112), 22.0),
        ],
    ),
]


class FullWorldAudit:
    def __init__(self):
        self.lib = ue.EditorAssetLibrary
        self.tools = ue.AssetToolsHelpers.get_asset_tools()
        self.levels = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
        self.actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
        self.ued = ue.get_editor_subsystem(ue.UnrealEditorSubsystem)
        self.errors = []
        self.exported = {}
        self.map_idx = 0

    def start(self):
        if WORK_DIR.exists():
            shutil.rmtree(WORK_DIR)
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        WORK_DIR.mkdir(parents=True, exist_ok=True)
        self.run_next_map()

    def run_next_map(self):
        if self.map_idx >= len(MAP_SPECS):
            self.finish_all()
            return
        map_path, tag, views = MAP_SPECS[self.map_idx]
        self.cur_map = map_path
        self.cur_tag = tag
        self.cur_seq_path = f"{TEMP_FOLDER}/SEQ_FW_{tag}"
        self.cur_frame_map = {}

        if not self.levels.load_level(map_path):
            raise RuntimeError(f"Failed to load {map_path}")

        for a in list(self.actors.get_all_level_actors()):
            if a.get_actor_label().startswith("FWAuditCam_"):
                self.actors.destroy_actor(a)

        cams = []
        for vname, loc, aim, focal_mm in views:
            pos = ue.Vector(float(loc[0]), float(loc[1]), float(loc[2]))
            rot = ue.MathLibrary.find_look_at_rotation(pos, ue.Vector(float(aim[0]), float(aim[1]), float(aim[2])))
            cam = self.actors.spawn_actor_from_class(ue.CineCameraActor, pos, rot)
            cam.set_actor_label(f"FWAuditCam_{vname}")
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
            raise RuntimeError(f"Failed to save temp cams on {map_path}")

        world = self.ued.get_editor_world()
        self.lib.make_directory(TEMP_FOLDER)
        if self.lib.does_asset_exist(self.cur_seq_path):
            self.lib.delete_asset(self.cur_seq_path)
        seq = self.tools.create_asset(f"SEQ_FW_{tag}", TEMP_FOLDER, ue.LevelSequence, ue.LevelSequenceFactoryNew())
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
            self.cur_frame_map[f1 - 1] = vname

        self.lib.save_loaded_asset(seq, only_if_is_dirty=False)

        self.subsystem = ue.get_editor_subsystem(ue.MoviePipelineQueueSubsystem)
        self.queue = ue.MoviePipelineQueue()
        job = self.queue.allocate_new_job(ue.MoviePipelineExecutorJob)
        job.set_config_mode(ue.MoviePipelineConfigMode.PRESET)
        job.job_name = f"FW_{tag}"
        job.sequence = ue.SoftObjectPath(seq.get_path_name())
        job.map = ue.SoftObjectPath(world.get_path_name())
        cfg = job.get_configuration()
        out = cfg.find_or_add_setting_by_class(ue.MoviePipelineOutputSetting)
        out.output_resolution = ue.IntPoint(*SIZE)
        out.output_directory = ue.DirectoryPath(str(WORK_DIR))
        out.file_name_format = f"FW_{tag}.{{frame_number}}"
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
        aa.engine_warm_up_count = 12
        aa.render_warm_up_count = 3
        gm = cfg.find_or_add_setting_by_class(ue.MoviePipelineGameOverrideSetting)
        gm.game_mode_override = ue.GameModeBase

        self.executor = ue.MoviePipelinePIEExecutor(self.subsystem)
        self.executor.on_executor_errored_delegate.add_callable_unique(self.on_error)
        self.executor.on_executor_finished_delegate.add_callable_unique(self.on_map_finished)
        self.subsystem.render_queue_instance_with_executor_instance(self.queue, self.executor)

    def on_error(self, executor, pipeline, fatal, reason):
        if fatal:
            self.errors.append(str(reason))

    def on_map_finished(self, executor, success):
        try:
            for fidx, vname in self.cur_frame_map.items():
                cand = WORK_DIR / f"FW_{self.cur_tag}.{fidx:04d}.png"
                if not cand.exists():
                    ms = sorted(WORK_DIR.glob(f"FW_{self.cur_tag}*{fidx:04d}.png"))
                    cand = ms[0] if ms else cand
                dst = OUT_DIR / f"{vname}.png"
                shutil.copy2(cand, dst)
                self.exported[vname] = str(dst)
        except Exception:
            self.errors.append(traceback.format_exc())
        finally:
            if self.lib.does_asset_exist(self.cur_seq_path):
                self.lib.delete_asset(self.cur_seq_path)
            if self.levels.load_level(self.cur_map):
                for a in list(self.actors.get_all_level_actors()):
                    if a.get_actor_label().startswith("FWAuditCam_"):
                        self.actors.destroy_actor(a)
                self.levels.save_current_level()
            self.map_idx += 1
            self.run_next_map()

    def finish_all(self):
        MANIFEST.write_text(json.dumps({
            "status": "ok" if not self.errors else "failed",
            "errors": self.errors,
            "views": self.exported,
        }, indent=2, ensure_ascii=False))
        ue.EditorPythonScripting.set_keep_python_script_alive(False)
        try:
            ue.SystemLibrary.execute_console_command(None, "QUIT_EDITOR")
        except Exception:
            pass


cap = FullWorldAudit()
setattr(ue, "_aftertone_fullworld_audit", cap)
ue.EditorPythonScripting.set_keep_python_script_alive(True)
cap.start()
