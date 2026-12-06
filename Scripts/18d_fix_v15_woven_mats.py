"""Fix sampler type on the 5 v1.5 woven-cloth skeletal materials (M_LQ_Sweater/Trousers/Shoes + 2 Kid Beanies)."""
import unreal as ue

LIB = ue.EditorAssetLibrary
MAT_ED = ue.MaterialEditingLibrary

n_tex = LIB.load_asset("/Game/Characters/CenYao/Wardrobe/Textures/T_Jacket_Canvas_N")
r_tex = LIB.load_asset("/Game/Characters/CenYao/Wardrobe/Textures/T_Jacket_Canvas_R")
assert n_tex and r_tex, "Missing T_Jacket_Canvas textures"
ue.log(f"T_Jacket_Canvas_N comp={n_tex.compression_settings} srgb={n_tex.srgb} | R comp={r_tex.compression_settings} srgb={r_tex.srgb}")

SPECS = [
    ("/Game/Characters/LiangQiu/M_LQ_Sweater", (0.026, 0.098, 0.112), 4.5, 0.88),
    ("/Game/Characters/LiangQiu/M_LQ_Trousers", (0.018, 0.024, 0.036), 4.5, 0.91),
    ("/Game/Characters/LiangQiu/M_LQ_Shoes", (0.014, 0.015, 0.018), 5.5, 0.93),
    ("/Game/M3/Characters_V15/Kid04_DouZi/M_Kid04_DouZi_Beanie", (0.34, 0.11, 0.06), 4.5, 0.92),
    ("/Game/M3/Characters_V15/Kid06_AZhao/M_Kid06_AZhao_Beanie", (0.045, 0.095, 0.185), 4.5, 0.92),
]

for mat_path, rgb, tile, rough in SPECS:
    mat = LIB.load_asset(mat_path)
    assert mat is not None, f"Missing material {mat_path}"
    MAT_ED.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_skeletal_mesh", True)

    uv = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -640, 120)
    uv.set_editor_property("u_tiling", float(tile))
    uv.set_editor_property("v_tiling", float(tile))

    c_tint = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant3Vector, -300, -180)
    c_tint.set_editor_property("constant", ue.LinearColor(*rgb, 1.0))
    MAT_ED.connect_material_property(c_tint, "", ue.MaterialProperty.MP_BASE_COLOR)

    c_m = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant, -300, -60)
    c_m.set_editor_property("r", 0.0)
    MAT_ED.connect_material_property(c_m, "", ue.MaterialProperty.MP_METALLIC)

    c_sp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant, -300, 20)
    c_sp.set_editor_property("r", 0.20)
    MAT_ED.connect_material_property(c_sp, "", ue.MaterialProperty.MP_SPECULAR)

    c_r = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant, -300, 100)
    c_r.set_editor_property("r", float(rough))
    MAT_ED.connect_material_property(c_r, "", ue.MaterialProperty.MP_ROUGHNESS)

    s_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -420, 220)
    s_n.set_editor_property("texture", n_tex)
    s_n.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    MAT_ED.connect_material_expressions(uv, "", s_n, "UVs")
    MAT_ED.connect_material_property(s_n, "RGB", ue.MaterialProperty.MP_NORMAL)

    MAT_ED.recompile_material(mat)
    assert LIB.save_loaded_asset(mat, only_if_is_dirty=False), f"Save failed {mat_path}"
    ue.log(f"FIXED_WOVEN_MAT: {mat_path}")
