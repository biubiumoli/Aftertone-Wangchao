"""Enable bUsedWithSkeletalMesh=True on ALL Cen Yao + M3 MetaHuman outfit materials."""
import json
import unreal as ue

LIB = ue.EditorAssetLibrary
MEL = ue.MaterialEditingLibrary

fixed = []
for path in [
    "/Game/CinemaPBR/Materials/M_Outfit_LiangQiu_Top",
    "/Game/CinemaPBR/Materials/M_Outfit_LiangQiu_Bot",
    "/Game/CinemaPBR/Materials/M_Outfit_XiaoSui_Top",
    "/Game/CinemaPBR/Materials/M_Outfit_XiaoSui_Bot",
    "/Game/CinemaPBR/Materials/M_Outfit_NurseryBoy_Top",
    "/Game/CinemaPBR/Materials/M_Outfit_NurseryBoy_Bot",
]:
    if not LIB.does_asset_exist(path):
        raise RuntimeError(f"Missing {path}")
    mat = LIB.load_asset(path)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    MEL.recompile_material(mat)
    LIB.save_loaded_asset(mat, False)
    fixed.append(path)
    ue.log(f"[FixSkeletalMat] Enabled used_with_skeletal_mesh on {path}")

open(str(Path(__file__).resolve().parent.parent / "Saved/M1Build/17_fix_m3_outfit_mats.json"), "w").write(json.dumps({"status": "ok", "fixed": fixed}, indent=2))
