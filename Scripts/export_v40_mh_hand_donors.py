#!/usr/bin/env python3
"""Export MetaHuman 4K donor body SkeletalMeshes (XiaoSui & NurseryBoy) and baked 4K textures
for grafting high-resolution sculpted MetaHuman hands onto SK_V40_Kid01..06."""
import json
from pathlib import Path
import traceback
import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
OUT = ROOT / "RawAssets/V40/C3/MH_Hands"
OUT_TEX = OUT / "Textures"
OUT.mkdir(parents=True, exist_ok=True)
OUT_TEX.mkdir(parents=True, exist_ok=True)
REPORT = OUT / "mh_donor_export_report.json"

LIB = ue.EditorAssetLibrary


def export_skm_fbx(asset_path: str, dst_fbx: Path):
    asset = LIB.load_asset(asset_path)
    if asset is None:
        raise RuntimeError(f"Missing SkeletalMesh: {asset_path}")
    task = ue.AssetExportTask()
    task.object = asset
    task.filename = str(dst_fbx)
    task.automated = True
    task.prompt = False
    task.replace_identical = True
    opt = ue.FbxExportOption()
    opt.ascii = False
    opt.level_of_detail = False
    opt.collision = False
    opt.vertex_color = False
    opt.force_front_x_axis = False
    opt.export_morph_targets = False
    task.options = opt
    ok = ue.Exporter.run_asset_export_task(task)
    if not ok or not dst_fbx.is_file():
        raise RuntimeError(f"Failed FBX export: {asset_path} -> {dst_fbx}")
    ue.log(f"[MH_EXPORT] FBX OK: {dst_fbx.name} ({dst_fbx.stat().st_size} bytes)")
    return {"asset": asset_path, "fbx": str(dst_fbx), "size": dst_fbx.stat().st_size}


def export_tex(asset_path: str, dst_stem: Path):
    tex = LIB.load_asset(asset_path)
    if tex is None:
        raise RuntimeError(f"Missing Texture: {asset_path}")
    info = {
        "asset": asset_path,
        "class": tex.get_class().get_name(),
        "vt": bool(tex.get_editor_property("virtual_texture_streaming")),
        "srgb": bool(tex.get_editor_property("srgb")),
        "compression": str(tex.get_editor_property("compression_settings")),
        "size_x": int(tex.blueprint_get_size_x()),
        "size_y": int(tex.blueprint_get_size_y()),
    }
    # Export PNG (for UDIM textures UE writes <stem>.1001.png, <stem>.1002.png, etc., or <stem>.png)
    dst_file = Path(str(dst_stem) + ".png")
    task = ue.AssetExportTask()
    task.object = tex
    task.filename = str(dst_file)
    task.automated = True
    task.prompt = False
    task.replace_identical = True
    ok = ue.Exporter.run_asset_export_task(task)
    # Also try TGA if PNG didn't emit (some UE builds prefer TGA for VT/UDIM!)
    emitted = sorted(str(p) for p in dst_stem.parent.glob(f"{dst_stem.name}*"))
    if not emitted:
        dst_tga = Path(str(dst_stem) + ".tga")
        task2 = ue.AssetExportTask()
        task2.object = tex
        task2.filename = str(dst_tga)
        task2.automated = True
        task2.prompt = False
        task2.replace_identical = True
        ok = ue.Exporter.run_asset_export_task(task2)
        emitted = sorted(str(p) for p in dst_stem.parent.glob(f"{dst_stem.name}*"))
    info["export_ok"] = bool(ok)
    info["files"] = emitted
    ue.log(f"[MH_EXPORT] TEX {asset_path}: vt={info['vt']} {info['size_x']}x{info['size_y']} files={len(emitted)}")
    return info


def main():
    rep = {"donors": {}, "kid_bones": []}
    for key, base in (
        ("girl", "/Game/MetaHumans/XiaoSui/Body"),
        ("boy", "/Game/MetaHumans/NurseryBoy/Body"),
    ):
        mesh_name = "SKM_MHC_XiaoSui_BodyMesh" if key == "girl" else "SKM_MHC_NurseryBoy_BodyMesh"
        d = {}
        d["mesh"] = export_skm_fbx(f"{base}/{mesh_name}", OUT / f"{mesh_name}.fbx")
        d["textures"] = {}
        for tname in ("T_Body_BC", "T_Body_N", "T_Body_SRMF", "T_Body_Scatter"):
            d["textures"][tname] = export_tex(f"{base}/Baked/{tname}", OUT_TEX / f"{key}_{tname}")
        rep["donors"][key] = d

    # Inspect exact UE skeleton bone names on SK_V40_Kid01_XiaoSui for socket attachment
    sk_kid = LIB.load_asset("/Game/V40/C3/Kids/SK_V40_Kid01_XiaoSui")
    if sk_kid:
        sk = sk_kid.get_editor_property("skeleton")
        # Collect hand/spine bone names from SkeletalMesh ref skeleton via helper
        tmp_a = ue.EditorLevelLibrary.spawn_actor_from_class(ue.SkeletalMeshActor, ue.Vector(0, 0, -5000))
        skc = tmp_a.skeletal_mesh_component
        skc.set_skeletal_mesh_asset(sk_kid)
        bnames = [str(skc.get_bone_name(i)) for i in range(skc.get_num_bones())]
        rep["kid_bones"] = [b for b in bnames if any(k in b.lower() for k in ("hand", "spine", "forearm", "finger", "pelvis"))]
        ue.EditorLevelLibrary.destroy_actor(tmp_a)

    REPORT.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    ue.log(f"MH_DONOR_EXPORT_ALL_OK -> {REPORT}")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        try:
            ue.SystemLibrary.quit_editor()
        except Exception:
            pass
        raise
    try:
        ue.SystemLibrary.quit_editor()
    except Exception:
        pass
