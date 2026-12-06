"""UE 5.8 Editor Python:
1. Import all 8 mastered 48 kHz cinema audio WAV sidecars into /Game/Audio/Cinema/
2. Replace all 15 low-poly M3 cast actors in /Game/Maps/L_Medical_Lower with genuine UE 5.8 MetaHumans
   (BP_LiangQiu, BP_XiaoSui, BP_NurseryBoy) matching 4K BP_CenYao visual fidelity!
"""
import json
import traceback
from pathlib import Path

import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
CINEMA_WAV_DIR = ROOT / "RawAssets/CinemaAudio"
REPORT = ROOT / "Saved/M1Build/11_upgrade_m3_cinema.json"
MAP = "/Game/Maps/L_Medical_Lower"

LIB = ue.EditorAssetLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()
LEVELS = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
ACTORS = ue.get_editor_subsystem(ue.EditorActorSubsystem)


def require(cond, msg):
    if not cond:
        raise RuntimeError(msg)


def save(obj):
    require(LIB.save_loaded_asset(obj, only_if_is_dirty=False), f"Failed to save {obj.get_path_name()}")


def import_wav(src_path, dest_dir):
    LIB.make_directory(dest_dir)
    task = ue.AssetImportTask()
    task.filename = str(src_path)
    task.destination_path = dest_dir
    task.destination_name = src_path.stem
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = True
    TOOLS.import_asset_tasks([task])
    asset = LIB.load_asset(f"{dest_dir}/{src_path.stem}")
    require(asset is not None, f"Failed to import cinema audio {src_path}")
    save(asset)
    return asset.get_path_name()


def build():
    # 1. Import all 8 mastered Cinema Audio WAV sidecars
    imported_audio = []
    for p in sorted(CINEMA_WAV_DIR.glob("cinema_*.wav")):
        imported_audio.append(import_wav(p, "/Game/Audio/Cinema"))
    require(len(imported_audio) >= 8, f"Expected 8 cinema WAVs, got {len(imported_audio)}")

    # 2. Load the 3 newly assembled 4K UE 5.8 MetaHuman Blueprints & strip any unintended Beard/Mustache/Fuzz grooms!
    bp_paths = {
        "LiangQiu": "/Game/MetaHumans/LiangQiu/BP_LiangQiu",
        "XiaoSui": "/Game/MetaHumans/XiaoSui/BP_XiaoSui",
        "NurseryBoy": "/Game/MetaHumans/NurseryBoy/BP_NurseryBoy",
    }
    subsys = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
    data_lib = ue.SubobjectDataBlueprintFunctionLibrary

    def clean_grooms_on_components(comps):
        for comp in comps:
            if isinstance(comp, ue.GroomComponent):
                cname = comp.get_name().lower()
                gname = comp.groom_asset.get_name().lower() if comp.groom_asset else ""
                if any(bad in cname or bad in gname for bad in ("beard", "mustache", "peachfuzz", "fuzz")):
                    comp.modify()
                    comp.set_editor_property("groom_asset", None)
                    comp.set_visibility(False)
                    comp.set_hidden_in_game(True)
                    comp.set_cast_shadow(False)

    bp_classes = {}
    for k, bp_p in bp_paths.items():
        require(LIB.does_asset_exist(bp_p), f"Missing assembled MetaHuman Blueprint: {bp_p}")
        bp = LIB.load_asset(bp_p)
        if isinstance(bp, ue.Blueprint):
            bp.modify()
            bp_comps = []
            for h in subsys.k2_gather_subobject_data_for_blueprint(bp):
                d = data_lib.get_data(h)
                c = data_lib.get_object_for_blueprint(d, bp) or data_lib.get_associated_object(d)
                if isinstance(c, ue.ActorComponent) and c.get_outermost() == bp.get_outermost():
                    bp_comps.append(c)
            clean_grooms_on_components(bp_comps)
            ue.BlueprintEditorLibrary.compile_blueprint(bp)
            save(bp)
        cls = LIB.load_blueprint_class(bp_p)
        require(cls is not None, f"Failed to load Blueprint class: {bp_p}")
        bp_classes[k] = cls

    # 3. Load /Game/Maps/L_Medical_Lower and replace all old Cast_* low-poly actors with MetaHumans
    require(LEVELS.load_level(MAP), f"Failed to load {MAP}")
    removed = []
    for a in list(ACTORS.get_all_level_actors()):
        label = a.get_actor_label()
        tags = [str(t) for t in a.get_editor_property("tags")]
        if label.startswith("Cast_") or any(t.startswith("Cast_") for t in tags):
            removed.append(label)
            ACTORS.destroy_actor(a)

    # Note: UE MetaHuman Blueprints face +Y locally, identical to the previous cast convention:
    # Yaw=90 faces -X (West toward player); Yaw=145 faces South-West; Yaw=180 faces -Y (South); Yaw=0 faces +Y (North).
    CAST_LAYOUT = [
        # Pumps: Liang Qiu standing beside winch after hoist
        ("Cast_LiangQiu_Pumps", "LiangQiu", (-325, -45, 0), 90.0, 1.00),
        # Seventh Nursery: Xiao Sui front-center hero + Liang Qiu beside Whale Mural + 5 Nursery children
        ("Cast_XiaoSui_Garden", "XiaoSui", (255, 25, 0), 90.0, 1.00),
        ("Cast_LiangQiu_Garden", "LiangQiu", (295, 215, 0), 145.0, 1.00),
        ("Cast_Kid_Outer1", "NurseryBoy", (360, -90, 0), 65.0, 0.98),
        ("Cast_Kid_Outer2", "XiaoSui", (425, -40, 0), 95.0, 0.94),
        ("Cast_Kid_Inner1", "NurseryBoy", (495, -135, 0), 70.0, 1.02),
        ("Cast_Kid_Inner2", "XiaoSui", (535, -55, 0), 95.0, 0.91),
        ("Cast_Kid_Inner3", "NurseryBoy", (560, 40, 0), 110.0, 0.95),
        # Escape Pod Bay boarding crew standing ready inside cabin
        ("Cast_Pod_LiangQiu", "LiangQiu", (1230, 130, 0), 180.0, 1.00),
        ("Cast_Pod_Kid1", "XiaoSui", (1300, 135, 0), 180.0, 1.00),
        ("Cast_Pod_Kid2", "NurseryBoy", (1365, 135, 0), 180.0, 0.98),
        ("Cast_Pod_Kid3", "XiaoSui", (1235, -120, 0), 0.0, 0.94),
        ("Cast_Pod_Kid4", "NurseryBoy", (1295, -120, 0), 0.0, 1.02),
        ("Cast_Pod_Kid5", "XiaoSui", (1355, -120, 0), 0.0, 0.91),
        ("Cast_Pod_Kid6", "NurseryBoy", (1410, -120, 0), 0.0, 0.95),
    ]

    spawned = []
    for tag, which, loc, yaw, sc in CAST_LAYOUT:
        actor = ACTORS.spawn_actor_from_class(
            bp_classes[which],
            ue.Vector(float(loc[0]), float(loc[1]), float(loc[2])),
            ue.Rotator(0.0, 0.0, float(yaw)),
        )
        require(actor is not None, f"Failed to spawn MetaHuman {tag} ({which})")
        actor.set_actor_label(tag)
        actor.set_editor_property("tags", [ue.Name(tag)])
        if abs(sc - 1.0) > 1e-3:
            actor.set_actor_scale3d(ue.Vector(sc, sc, sc))
        # Ensure zero blocking collision, zero unintended facial hair, and crisp LOD0 Groom on every placed MetaHuman
        for comp in actor.get_components_by_class(ue.PrimitiveComponent):
            comp.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        clean_grooms_on_components(actor.get_components_by_class(ue.GroomComponent))
        for lod in actor.get_components_by_class(ue.LODSyncComponent):
            lod.set_editor_property("forced_lod", 0)
        # Hard verify Face & Body skeletal meshes are genuinely populated!
        sk_assets = [c.get_skeletal_mesh_asset().get_name() for c in actor.get_components_by_class(ue.SkeletalMeshComponent) if c.get_skeletal_mesh_asset()]
        require(len(sk_assets) >= 2, f"{tag} ({which}) missing skeletal meshes! Found: {sk_assets}")
        spawned.append({"tag": tag, "bp": which, "loc": list(loc), "yaw": yaw, "scale": sc, "meshes": sk_assets})

    require(LEVELS.save_current_level(), f"Failed to save {MAP}")
    return {
        "status": "upgraded_m3_metahumans_and_cinema_audio",
        "cinema_audio_imported": imported_audio,
        "removed_old_cast_count": len(removed),
        "spawned_metahumans_count": len(spawned),
        "spawned_metahumans": spawned,
    }


REPORT.parent.mkdir(parents=True, exist_ok=True)
try:
    res = build()
except Exception:
    err = traceback.format_exc()
    REPORT.write_text(json.dumps({"status": "failed", "error": err}, indent=2, ensure_ascii=False), encoding="utf-8")
    ue.log_error(err)
    raise

REPORT.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
ue.log("M3 MetaHumans & Cinema Audio upgraded cleanly: " + json.dumps({"audio": len(res["cinema_audio_imported"]), "cast": res["spawned_metahumans_count"]}))
