"""UE 5.8 Metal GPU MRQ Visual Audit for v2.0 Brand-New 3D Spaces, Props & Diegetic Plaques.
Captures 6 views across L_Medical_Lower (3 views) and L_Relay_Upper (3 views).
"""
import json
import shutil
import traceback
from pathlib import Path
import unreal as ue

PROJECT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
OUT_DIR = PROJECT / "Saved/V20Audit"
WORK_DIR = OUT_DIR / "_raw"
MANIFEST = OUT_DIR / "v20_spaces_audit.json"
TEMP_FOLDER = "/Game/__V20Audit"
SIZE = (1280, 720)
FRAMES_PER_VIEW = 6

MAP_SPECS = [
    (
        "/Game/Maps/L_Medical_Lower",
        "Med",
        [
            # 1. Pumps: Leaking NW 3D Red Valve V-01 + Steam Plume + HYD/04 + Boyle's Law Plaque + NE Vent Hatch
            ("V20_01_Pumps_Valves_Boyle", (-580, -30, 155), (-520, 295, 142), 20.0),
            # 2. Brand-new 3D Upper Maintenance Vent Tunnel interior looking East past crimson lights & 2 steam jets
            ("V20_02_VentTunnel_Interior", (-445, 0, 468), (152, 0, 446), 20.0),
            # 3. Nursery Vestibule Space Life-Support Gas Mixing Wall Plaque
            ("V20_03_LifeSupport_Plaque", (-15, 22, 150), (-15, 168, 152), 28.0),
        ],
    ),
    (
        "/Game/Maps/L_Relay_Upper",
        "Relay",
        [
            # 4. Lift Shaft PWR/06 + 48V/30A Ohm's Law Wall Plaque
            ("V20_04_Lift_OhmPlaque", (-505, 115, 148), (-510, 305, 152), 24.0),
            # 5. UNOBSTRUCTED 270° Glass Gallery over waist-high Pedestal Console + Brass Signal Lamp + 3D Chao Xun Ship outside!
            ("V20_05_Antenna_Clear270_ChaoXun", (910, 45, 162), (2180, -640, 190), 22.0),
            # 6. International Morse Code & Kepler Orbital Rendezvous Wall Plaque in Antenna Gallery
            ("V20_06_Antenna_MorseOrbitalPlaque", (885, -210, 156), (718, -220, 158), 28.0),
        ],
    ),
]


class V20SpacesAudit:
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
        self.cur_seq_path = f"{TEMP_FOLDER}/SEQ_V20_{tag}"
        self.cur_frame_map = {}

        if not self.levels.load_level(map_path):
            raise RuntimeError(f"Failed to load {map_path}")

        for a in list(self.actors.get_all_level_actors()):
            if a.get_actor_label().startswith("V20AuditCam_"):
                self.actors.destroy_actor(a)

        cams = []
        for vname, loc, aim, focal_mm in views:
            pos = ue.Vector(float(loc[0]), float(loc[1]), float(loc[2]))
            rot = ue.MathLibrary.find_look_at_rotation(pos, ue.Vector(float(aim[0]), float(aim[1]), float(aim[2])))
            cam = self.actors.spawn_actor_from_class(ue.CineCameraActor, pos, rot)
            cam.set_actor_label(f"V20AuditCam_{vname}")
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
        seq = self.tools.create_asset(f"SEQ_V20_{tag}", TEMP_FOLDER, ue.LevelSequence, ue.LevelSequenceFactoryNew())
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
        job.job_name = f"V20_{tag}"
        job.sequence = ue.SoftObjectPath(seq.get_path_name())
        job.map = ue.SoftObjectPath(world.get_path_name())
        cfg = job.get_configuration()
        out = cfg.find_or_add_setting_by_class(ue.MoviePipelineOutputSetting)
        out.output_resolution = ue.IntPoint(*SIZE)
        out.output_directory = ue.DirectoryPath(str(WORK_DIR))
        out.file_name_format = f"V20_{tag}.{{frame_number}}"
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
                cand = WORK_DIR / f"V20_{self.cur_tag}.{fidx:04d}.png"
                if not cand.exists():
                    ms = sorted(WORK_DIR.glob(f"V20_{self.cur_tag}*{fidx:04d}.png"))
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
                    if a.get_actor_label().startswith("V20AuditCam_"):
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


cap = V20SpacesAudit()
setattr(ue, "_aftertone_v20_spaces_audit", cap)
ue.EditorPythonScripting.set_keep_python_script_alive(True)
cap.start()
