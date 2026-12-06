"""Export COMPLETE UN-CULLED MetaHuman Body geometry for Liang Qiu using MetaHumanCharacterEditorSubsystem."""
import json
import traceback
from pathlib import Path
import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
OUT_DIR = ROOT / "RawAssets/M3/Characters_V15"
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT_OBJ = OUT_DIR / "LiangQiu_MH_FullBody.obj"
OUT_JSON = OUT_DIR / "LiangQiu_MH_Bones.json"

try:
    LIB = ue.EditorAssetLibrary
    char = LIB.load_asset("/Game/Characters/LiangQiu/MHC_LiangQiu")
    assert isinstance(char, ue.MetaHumanCharacter), "Missing /Game/Characters/LiangQiu/MHC_LiangQiu"

    sub = ue.get_editor_subsystem(ue.MetaHumanCharacterEditorSubsystem)
    opened = False
    if not sub.is_object_added_for_editing(char):
        opened = sub.try_add_object_to_edit(char)
        assert opened, "try_add_object_to_edit failed on MHC_LiangQiu"

    folder = "/Game/Characters/LiangQiu"
    try:
        params = ue.MetaHumanGeometryExportParams()
        params.project_path = folder
        params.head_skeletal_mesh = False
        params.full_body_skeletal_mesh = False
        params.body_skeletal_mesh = True
        params.overwrite_existing_assets = True
        ue.MetaHumanCharacterExportBlueprintLibrary.export_geometry(char, params)
    finally:
        if opened:
            sub.remove_object_to_edit(char)

    full_body = LIB.load_asset(f"{folder}/{char.get_name()}_Body")
    assert isinstance(full_body, ue.SkeletalMesh), f"Failed to export full body at {folder}/{char.get_name()}_Body"
    LIB.save_loaded_asset(full_body, only_if_is_dirty=False)

    skin = ue.DynamicMesh()
    opts = ue.GeometryScriptCopyMeshFromAssetOptions()
    lod = ue.GeometryScriptMeshReadLOD()
    _, outcome = ue.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(full_body, skin, opts, lod)
    assert outcome == ue.GeometryScriptOutcomePins.SUCCESS, f"copy_mesh_from_skeletal_mesh failed: {outcome}"

    queries = ue.GeometryScript_MeshQueries
    lists = ue.GeometryScript_List
    bones = ue.GeometryScript_BoneWeights

    _, vlist, _ = queries.get_all_vertex_positions(skin, False)
    _, tlist, _ = queries.get_all_triangle_indices(skin, False)
    verts = lists.convert_vector_list_to_array(vlist)
    tris = lists.convert_triangle_list_to_array(tlist)

    torso_count = sum(1 for v in verts if 95.0 < v.z < 130.0 and abs(v.x) < 16.0)
    assert torso_count > 1000, f"Exported body still missing torso! torso_count={torso_count}"

    lines = ["# COMPLETE UN-CULLED MHC_LiangQiu_Body (UE cm)"]
    for v in verts:
        lines.append(f"v {v.x:.5f} {v.y:.5f} {v.z:.5f}")
    for t in tris:
        lines.append(f"f {int(t.x)+1} {int(t.y)+1} {int(t.z)+1}")
    OUT_OBJ.write_text("\n".join(lines) + "\n", encoding="utf-8")

    _, binfo = bones.get_all_bones_info(skin)
    bone_map = {}
    for b in binfo:
        t = b.world_transform.translation
        bone_map[str(b.name)] = [round(float(t.x), 3), round(float(t.y), 3), round(float(t.z), 3)]

    OUT_JSON.write_text(json.dumps({
        "status": "ok",
        "full_body_asset": full_body.get_path_name(),
        "verts": len(verts),
        "tris": len(tris),
        "torso_verts": torso_count,
        "bones_cm": bone_map,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    ue.log(f"LQ_FULLBODY_EXPORT_OK verts={len(verts)} tris={len(tris)} torso={torso_count}")
except Exception:
    err = traceback.format_exc()
    OUT_JSON.write_text(json.dumps({"status": "failed", "error": err}, indent=2), encoding="utf-8")
    ue.log_error(err)
    raise
