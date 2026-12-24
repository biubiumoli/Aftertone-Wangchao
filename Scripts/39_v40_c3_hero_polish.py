#!/usr/bin/env python3
"""UE 5.8 v4.0 C3 Character & Hero Shot Polish Importer + Level/Sequence Overhaul.

Applies BOTH Task 1 (L_Clinic_Awakening Cen Yao pose, slate quilted mattress, draped
thermal blanket + headrest linen, cinema 3-point portrait lighting with 0 VSM overflow)
and Task 2 (L_Medical_Lower Seventh Nursery 6 kids upgraded meshes, layered 3D hair,
snug ribbed cuffed beanies, 6 bespoke grounded non-A-pose animations, warm/cool lighting
& contact AO decals, plus Pod Bay compatibility).

Run via UE 5.8 Editor (full toolkit required for Sequencer FK ControlRig keying):
  "/Users/Shared/Epic Games/UE_5.8/Engine/Binaries/Mac/UnrealEditor" \
    /Users/luolingrui/codex_project/AftertoneUE/AftertoneUE.uproject \
    -ExecutePythonScript=/Users/luolingrui/codex_project/AftertoneUE/Scripts/39_v40_c3_hero_polish.py \
    -unattended -nop4 -nosplash
"""
import importlib.util
import json
import math
from pathlib import Path
import sys
import traceback
import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
sys.path.insert(0, str(ROOT / "Scripts"))

RAW_TEX = ROOT / "RawAssets/V40/C3/Textures"
RAW_MESH = ROOT / "RawAssets/V40/C3/Meshes"
RAW_KIDS = ROOT / "RawAssets/V40/C3/Kids"
RAW_ANIMS = ROOT / "RawAssets/V40/C3/Anims"
V40_DIR = "/Game/V40/C3"
REPORT = ROOT / "Saved/V40/C3_Hero/ue_c3_polish_report.json"
REPORT.parent.mkdir(parents=True, exist_ok=True)

LIB = ue.EditorAssetLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()
MAT_ED = ue.MaterialEditingLibrary
LEVELS = ue.EditorLevelLibrary
ACTORS = ue.EditorActorSubsystem()


def require(cond, msg):
    if not cond:
        raise RuntimeError(msg)


def safe_set(obj, prop, val):
    try:
        obj.set_editor_property(prop, val)
        return True
    except Exception:
        return False


def save(asset):
    p = asset.get_path_name().split(".")[0]
    require(LIB.save_asset(p, only_if_is_dirty=False), f"Failed to save {p}")


def V(x, y, z):
    return ue.Vector(float(x), float(y), float(z))


def R(roll, pitch, yaw):
    return ue.Rotator(float(roll), float(pitch), float(yaw))


def import_tex(src: Path, dest_dir: str, is_normal=False, is_linear=False):
    require(src.is_file(), f"Missing texture {src}")
    LIB.make_directory(dest_dir)
    task = ue.AssetImportTask()
    task.filename = str(src)
    task.destination_path = dest_dir
    task.destination_name = src.stem
    task.replace_existing = True
    task.automated = True
    task.save = False
    TOOLS.import_asset_tasks([task])
    asset = LIB.load_asset(f"{dest_dir}/{src.stem}")
    require(asset is not None, f"Failed to import texture {src}")
    if is_normal:
        asset.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_NORMALMAP)
        asset.set_editor_property("srgb", False)
    elif is_linear:
        asset.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_MASKS)
        asset.set_editor_property("srgb", False)
    else:
        asset.set_editor_property("srgb", True)
    save(asset)
    return asset


def import_static_mesh(src: Path, dest_dir: str):
    require(src.is_file(), f"Missing static mesh {src}")
    LIB.make_directory(dest_dir)
    task = ue.AssetImportTask()
    task.filename = str(src)
    task.destination_path = dest_dir
    task.destination_name = src.stem
    task.replace_existing = True
    task.automated = True
    task.save = False
    opt = ue.FbxImportUI()
    opt.import_mesh = True
    opt.import_as_skeletal = False
    opt.import_materials = False
    opt.import_textures = False
    opt.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH
    opt.static_mesh_import_data.combine_meshes = True
    opt.static_mesh_import_data.auto_generate_collision = False
    opt.static_mesh_import_data.import_uniform_scale = 1.0
    task.options = opt
    task.factory = ue.FbxFactory()
    TOOLS.import_asset_tasks([task])
    asset = LIB.load_asset(f"{dest_dir}/{src.stem}")
    require(asset is not None, f"Failed to import static mesh {src}")
    save(asset)
    return asset


def import_skeletal_mesh(src: Path, dest_dir: str, existing_skel):
    require(src.is_file(), f"Missing skeletal mesh {src}")
    LIB.make_directory(dest_dir)
    task = ue.AssetImportTask()
    task.filename = str(src)
    task.destination_path = dest_dir
    task.destination_name = src.stem
    task.replace_existing = True
    task.automated = True
    task.save = False
    opt = ue.FbxImportUI()
    opt.automated_import_should_detect_type = False
    opt.set_editor_property("import_mesh", True)
    opt.import_as_skeletal = True
    opt.import_materials = False
    opt.import_textures = False
    opt.import_animations = False
    opt.skeleton = existing_skel
    opt.mesh_type_to_import = ue.FBXImportType.FBXIT_SKELETAL_MESH
    sm_opts = opt.skeletal_mesh_import_data
    sm_opts.set_editor_property("import_morph_targets", True)
    sm_opts.set_editor_property("normal_import_method", ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
    sm_opts.set_editor_property("convert_scene", True)
    sm_opts.set_editor_property("convert_scene_unit", True)
    sm_opts.set_editor_property("update_skeleton_reference_pose", False)
    task.replace_existing_settings = True
    task.options = opt
    task.factory = ue.FbxFactory()
    TOOLS.import_asset_tasks([task])
    asset = LIB.load_asset(f"{dest_dir}/{src.stem}")
    require(asset is not None, f"Failed to import skeletal mesh {src}")
    save(asset)
    return asset


def import_anim_seq(src: Path, dest_dir: str, skel):
    require(src.is_file(), f"Missing anim FBX {src}")
    LIB.make_directory(dest_dir)
    task = ue.AssetImportTask()
    task.filename = str(src)
    task.destination_path = dest_dir
    task.destination_name = src.stem
    task.replace_existing = True
    task.automated = True
    task.save = False
    opt = ue.FbxImportUI()
    opt.automated_import_should_detect_type = False
    opt.set_editor_property("import_mesh", False)
    opt.import_as_skeletal = False
    opt.import_materials = False
    opt.import_textures = False
    opt.import_animations = True
    opt.skeleton = skel
    opt.mesh_type_to_import = ue.FBXImportType.FBXIT_ANIMATION
    a_opts = opt.anim_sequence_import_data
    a_opts.set_editor_property("import_meshes_in_bone_hierarchy", False)
    a_opts.set_editor_property("animation_length", ue.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
    a_opts.set_editor_property("convert_scene", True)
    a_opts.set_editor_property("convert_scene_unit", True)
    task.replace_existing_settings = True
    task.options = opt
    task.factory = ue.FbxFactory()
    TOOLS.import_asset_tasks([task])
    asset = LIB.load_asset(f"{dest_dir}/{src.stem}")
    require(asset is not None, f"Failed to import anim {src}")
    if asset.get_editor_property("skeleton") is None:
        asset.set_skeleton(skel)
    save(asset)
    return asset


def make_or_clear_mat(name: str, folder: str):
    LIB.make_directory(folder)
    full = f"{folder}/{name}"
    m = LIB.load_asset(full) if LIB.does_asset_exist(full) else TOOLS.create_asset(name, folder, ue.Material, ue.MaterialFactoryNew())
    require(m is not None, f"Could not create/load material {full}")
    MAT_ED.delete_all_material_expressions(m)
    return m


def make_or_load_mi(name: str, folder: str, parent):
    LIB.make_directory(folder)
    full = f"{folder}/{name}"
    mi = LIB.load_asset(full) if LIB.does_asset_exist(full) else TOOLS.create_asset(
        name, folder, ue.MaterialInstanceConstant, ue.MaterialInstanceConstantFactoryNew()
    )
    require(mi is not None, f"Could not create MI {full}")
    MAT_ED.set_material_instance_parent(mi, parent)
    return mi


def _c1(mat, val, x=-240, y=0):
    n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant, x, y)
    n.set_editor_property("r", float(val))
    return n


def _c3(mat, rgb, x=-240, y=0):
    n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant3Vector, x, y)
    n.set_editor_property("constant", ue.LinearColor(float(rgb[0]), float(rgb[1]), float(rgb[2]), 1.0))
    return n


def _conn(a, out_a, b, in_b):
    require(MAT_ED.connect_material_expressions(a, out_a, b, in_b), f"Conn failed {out_a}->{in_b}")


def _tex_coord(mat, tile, x=-760, y=0):
    tc = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, x, y)
    tc.set_editor_property("u_tiling", float(tile))
    tc.set_editor_property("v_tiling", float(tile))
    return tc


def build_pbr_tex_mat(full_path: str, t_bc, t_n, t_r, uv_tile=1.0, spec=0.14, two_sided=False, skeletal=False):
    folder, name = full_path.rsplit("/", 1)
    m = make_or_clear_mat(name, folder)
    if two_sided:
        safe_set(m, "two_sided", True)
    if skeletal:
        safe_set(m, "used_with_skeletal_mesh", True)
        safe_set(m, "used_with_morph_targets", True)

    tc = _tex_coord(m, uv_tile, -760, 0)
    s_bc = MAT_ED.create_material_expression(m, ue.MaterialExpressionTextureSample, -460, -220)
    s_bc.set_editor_property("texture", t_bc)
    s_bc.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_COLOR)
    _conn(tc, "", s_bc, "UVs")

    s_n = MAT_ED.create_material_expression(m, ue.MaterialExpressionTextureSample, -460, 20)
    s_n.set_editor_property("texture", t_n)
    s_n.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    _conn(tc, "", s_n, "UVs")

    s_r = MAT_ED.create_material_expression(m, ue.MaterialExpressionTextureSample, -460, 240)
    s_r.set_editor_property("texture", t_r)
    s_r.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_MASKS)
    _conn(tc, "", s_r, "UVs")

    require(MAT_ED.connect_material_property(s_bc, "RGB", ue.MaterialProperty.MP_BASE_COLOR), f"{name} BC")
    require(MAT_ED.connect_material_property(s_n, "RGB", ue.MaterialProperty.MP_NORMAL), f"{name} N")
    require(MAT_ED.connect_material_property(s_r, "R", ue.MaterialProperty.MP_ROUGHNESS), f"{name} R")
    require(MAT_ED.connect_material_property(_c1(m, 0.0, -200, -60), "", ue.MaterialProperty.MP_METALLIC), f"{name} M")
    require(MAT_ED.connect_material_property(_c1(m, spec, -200, 40), "", ue.MaterialProperty.MP_SPECULAR), f"{name} S")
    MAT_ED.recompile_material(m)
    save(m)
    return m


def build_contact_ao_decal_mat(t_ao):
    m = make_or_clear_mat("M_V40_ContactAO", f"{V40_DIR}/Materials")
    m.set_editor_property("material_domain", ue.MaterialDomain.MD_DEFERRED_DECAL)
    m.set_editor_property("blend_mode", ue.BlendMode.BLEND_TRANSLUCENT)
    s = MAT_ED.create_material_expression(m, ue.MaterialExpressionTextureSample, -460, 0)
    s.set_editor_property("texture", t_ao)
    s.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_COLOR)

    op_p = MAT_ED.create_material_expression(m, ue.MaterialExpressionScalarParameter, -460, 220)
    op_p.set_editor_property("parameter_name", ue.Name("AOStrength"))
    op_p.set_editor_property("default_value", 0.52)

    mul = MAT_ED.create_material_expression(m, ue.MaterialExpressionMultiply, -200, 120)
    _conn(s, "A", mul, "A")
    _conn(op_p, "", mul, "B")

    require(MAT_ED.connect_material_property(s, "RGB", ue.MaterialProperty.MP_BASE_COLOR), "AO BC")
    require(MAT_ED.connect_material_property(_c1(m, 0.96, -200, -40), "", ue.MaterialProperty.MP_ROUGHNESS), "AO R")
    require(MAT_ED.connect_material_property(_c1(m, 0.0, -200, -120), "", ue.MaterialProperty.MP_METALLIC), "AO M")
    require(MAT_ED.connect_material_property(mul, "", ue.MaterialProperty.MP_OPACITY), "AO Op")
    MAT_ED.recompile_material(m)
    save(m)
    return m


def build_kid_masters(tex):
    """Build 5 dedicated V4.0 C3 Skeletal PBR Master Materials for SK_V40_Kid01..06."""
    folder = f"{V40_DIR}/Materials"
    ssp_path = "/Game/MetaHumans/Common/Lookdev_UHM/Skin/Materials/SSP_skin_unified"
    ssp = LIB.load_asset(ssp_path) if LIB.does_asset_exist(ssp_path) else None
    t_pore = LIB.load_asset("/Game/V32/Textures/T_V32_SkinMicroPore_N")

    # 1. M_V40_KidSkin_Master (natural soft East Asian child skin SSS, matte-satin R=0.50..0.60, Spec=0.26)
    m_skin = make_or_clear_mat("M_V40_KidSkin_Master", folder)
    safe_set(m_skin, "used_with_skeletal_mesh", True)
    safe_set(m_skin, "used_with_morph_targets", True)
    if ssp:
        safe_set(m_skin, "shading_model", ue.MaterialShadingModel.MSM_SUBSURFACE_PROFILE)
        safe_set(m_skin, "subsurface_profile", ssp)

    tp_head = MAT_ED.create_material_expression(m_skin, ue.MaterialExpressionTextureSampleParameter2D, -560, -220)
    tp_head.set_editor_property("parameter_name", ue.Name("HeadTex"))
    tp_head.set_editor_property("texture", tex["T_V40_Kid01_XiaoSui_Head"])

    skin_mul = MAT_ED.create_material_expression(m_skin, ue.MaterialExpressionMultiply, -280, -200)
    _conn(tp_head, "RGB", skin_mul, "A")
    _conn(_c3(m_skin, (0.84, 0.84, 0.86), -500, -40), "", skin_mul, "B")

    require(MAT_ED.connect_material_property(skin_mul, "", ue.MaterialProperty.MP_BASE_COLOR), "Skin BC")
    require(MAT_ED.connect_material_property(_c1(m_skin, 0.0, -220, -40), "", ue.MaterialProperty.MP_METALLIC), "Skin M")
    require(MAT_ED.connect_material_property(_c1(m_skin, 0.22, -220, 40), "", ue.MaterialProperty.MP_SPECULAR), "Skin S")
    require(MAT_ED.connect_material_property(_c1(m_skin, 0.58, -220, 120), "", ue.MaterialProperty.MP_ROUGHNESS), "Skin R")
    if t_pore:
        tc_p = _tex_coord(m_skin, 16.0, -760, 260)
        sn = MAT_ED.create_material_expression(m_skin, ue.MaterialExpressionTextureSample, -520, 260)
        sn.set_editor_property("texture", t_pore)
        sn.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        _conn(tc_p, "", sn, "UVs")
        lerp_n = MAT_ED.create_material_expression(m_skin, ue.MaterialExpressionLinearInterpolate, -240, 260)
        _conn(_c3(m_skin, (0.0, 0.0, 1.0), -480, 400), "", lerp_n, "A")
        _conn(sn, "RGB", lerp_n, "B")
        lerp_n.set_editor_property("const_alpha", 0.18)
        require(MAT_ED.connect_material_property(lerp_n, "", ue.MaterialProperty.MP_NORMAL), "Skin N")
    if ssp:
        require(MAT_ED.connect_material_property(_c1(m_skin, 0.62, -220, 200), "", ue.MaterialProperty.MP_OPACITY), "Skin SSP Op")
    MAT_ED.recompile_material(m_skin)
    save(m_skin)

    # 2. M_V40_KidHair_Master (pure silky dark espresso-black East Asian hair + directional strand normal, ZERO face-tex UV bleed!)
    m_hair = make_or_clear_mat("M_V40_KidHair_Master", folder)
    safe_set(m_hair, "used_with_skeletal_mesh", True)
    safe_set(m_hair, "used_with_morph_targets", True)
    safe_set(m_hair, "two_sided", True)

    vp_h = MAT_ED.create_material_expression(m_hair, ue.MaterialExpressionVectorParameter, -520, -220)
    vp_h.set_editor_property("parameter_name", ue.Name("HairColor"))
    vp_h.set_editor_property("default_value", ue.LinearColor(0.022, 0.018, 0.017, 1.0))

    tc_h = _tex_coord(m_hair, 2.5, -760, 140)
    sn_h = MAT_ED.create_material_expression(m_hair, ue.MaterialExpressionTextureSample, -520, 140)
    sn_h.set_editor_property("texture", tex["T_V40_HairStrands_N"])
    sn_h.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    _conn(tc_h, "", sn_h, "UVs")

    require(MAT_ED.connect_material_property(vp_h, "RGB", ue.MaterialProperty.MP_BASE_COLOR), "Hair BC")
    require(MAT_ED.connect_material_property(_c1(m_hair, 0.0, -220, -40), "", ue.MaterialProperty.MP_METALLIC), "Hair M")
    require(MAT_ED.connect_material_property(_c1(m_hair, 0.26, -220, 30), "", ue.MaterialProperty.MP_SPECULAR), "Hair S")
    require(MAT_ED.connect_material_property(_c1(m_hair, 0.46, -220, 100), "", ue.MaterialProperty.MP_ROUGHNESS), "Hair R")
    require(MAT_ED.connect_material_property(sn_h, "RGB", ue.MaterialProperty.MP_NORMAL), "Hair N")
    MAT_ED.recompile_material(m_hair)
    save(m_hair)

    # 3. M_V40_KidEyes_Master (wet glossy cornea R=0.04, Spec=0.88 -> live crisp catchlight!)
    m_eyes = make_or_clear_mat("M_V40_KidEyes_Master", folder)
    safe_set(m_eyes, "used_with_skeletal_mesh", True)
    safe_set(m_eyes, "used_with_morph_targets", True)
    tp_e = MAT_ED.create_material_expression(m_eyes, ue.MaterialExpressionTextureSampleParameter2D, -520, -140)
    tp_e.set_editor_property("parameter_name", ue.Name("HeadTex"))
    tp_e.set_editor_property("texture", tex["T_V40_Kid01_XiaoSui_Head"])
    require(MAT_ED.connect_material_property(tp_e, "RGB", ue.MaterialProperty.MP_BASE_COLOR), "Eyes BC")
    require(MAT_ED.connect_material_property(_c1(m_eyes, 0.0, -220, -40), "", ue.MaterialProperty.MP_METALLIC), "Eyes M")
    require(MAT_ED.connect_material_property(_c1(m_eyes, 0.88, -220, 30), "", ue.MaterialProperty.MP_SPECULAR), "Eyes S")
    require(MAT_ED.connect_material_property(_c1(m_eyes, 0.04, -220, 100), "", ue.MaterialProperty.MP_ROUGHNESS), "Eyes R")
    MAT_ED.recompile_material(m_eyes)
    save(m_eyes)

    # 4. M_V40_KidBeanie_Master (chunky ribbed wool knit beanie with knit normal & matte roughness!)
    m_beanie = make_or_clear_mat("M_V40_KidBeanie_Master", folder)
    safe_set(m_beanie, "used_with_skeletal_mesh", True)
    safe_set(m_beanie, "used_with_morph_targets", True)
    safe_set(m_beanie, "two_sided", True)

    vp_col = MAT_ED.create_material_expression(m_beanie, ue.MaterialExpressionVectorParameter, -520, -200)
    vp_col.set_editor_property("parameter_name", ue.Name("BeanieColor"))
    vp_col.set_editor_property("default_value", ue.LinearColor(0.36, 0.10, 0.06, 1.0))

    tc_b = _tex_coord(m_beanie, 1.5, -760, 80)
    sn_b = MAT_ED.create_material_expression(m_beanie, ue.MaterialExpressionTextureSample, -520, 60)
    sn_b.set_editor_property("texture", tex["T_V40_KnitBeanie_N"])
    sn_b.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    _conn(tc_b, "", sn_b, "UVs")

    sr_b = MAT_ED.create_material_expression(m_beanie, ue.MaterialExpressionTextureSample, -520, 260)
    sr_b.set_editor_property("texture", tex["T_V40_KnitBeanie_R"])
    sr_b.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_MASKS)
    _conn(tc_b, "", sr_b, "UVs")

    # Subtle AO modulation of base color by knit roughness texture so rib valleys darken naturally!
    ao_mul = MAT_ED.create_material_expression(m_beanie, ue.MaterialExpressionMultiply, -240, -160)
    _conn(vp_col, "RGB", ao_mul, "A")
    _conn(sr_b, "R", ao_mul, "B")

    require(MAT_ED.connect_material_property(ao_mul, "", ue.MaterialProperty.MP_BASE_COLOR), "Beanie BC")
    require(MAT_ED.connect_material_property(_c1(m_beanie, 0.0, -200, -40), "", ue.MaterialProperty.MP_METALLIC), "Beanie M")
    require(MAT_ED.connect_material_property(_c1(m_beanie, 0.07, -200, 30), "", ue.MaterialProperty.MP_SPECULAR), "Beanie S")
    require(MAT_ED.connect_material_property(sr_b, "R", ue.MaterialProperty.MP_ROUGHNESS), "Beanie R")
    require(MAT_ED.connect_material_property(sn_b, "RGB", ue.MaterialProperty.MP_NORMAL), "Beanie N")
    MAT_ED.recompile_material(m_beanie)
    save(m_beanie)

    # 5. M_V40_KidCloth_Master (original Kid body albedo + garment folds normal + fine woven cotton micro-normal & matte R!)
    m_cloth = make_or_clear_mat("M_V40_KidCloth_Master", folder)
    safe_set(m_cloth, "used_with_skeletal_mesh", True)
    safe_set(m_cloth, "used_with_morph_targets", True)

    tp_b = MAT_ED.create_material_expression(m_cloth, ue.MaterialExpressionTextureSampleParameter2D, -600, -260)
    tp_b.set_editor_property("parameter_name", ue.Name("BodyTex"))
    t_body_def = LIB.load_asset("/Game/M3/Characters_V15/Textures/T_Kid01_XiaoSui_Body")
    if t_body_def:
        tp_b.set_editor_property("texture", t_body_def)

    tp_bn = MAT_ED.create_material_expression(m_cloth, ue.MaterialExpressionTextureSampleParameter2D, -600, -20)
    tp_bn.set_editor_property("parameter_name", ue.Name("BodyNorm"))
    tp_bn.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    t_bn_def = LIB.load_asset("/Game/M3/Characters_V15/Textures/T_Kid01_XiaoSui_Normal")
    if t_bn_def:
        tp_bn.set_editor_property("texture", t_bn_def)

    tc_w = _tex_coord(m_cloth, 12.0, -840, 220)
    sn_w = MAT_ED.create_material_expression(m_cloth, ue.MaterialExpressionTextureSample, -600, 180)
    sn_w.set_editor_property("texture", tex["T_V40_ClothWeave_N"])
    sn_w.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    _conn(tc_w, "", sn_w, "UVs")

    sr_w = MAT_ED.create_material_expression(m_cloth, ue.MaterialExpressionTextureSample, -600, 380)
    sr_w.set_editor_property("texture", tex["T_V40_ClothWeave_R"])
    sr_w.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_MASKS)
    _conn(tc_w, "", sr_w, "UVs")

    # Blend garment fold normal (75%) + fine woven micro-normal (25%)
    n_blend = MAT_ED.create_material_expression(m_cloth, ue.MaterialExpressionLinearInterpolate, -280, 100)
    _conn(tp_bn, "RGB", n_blend, "A")
    _conn(sn_w, "RGB", n_blend, "B")
    n_blend.set_editor_property("const_alpha", 0.30)

    c_mul = MAT_ED.create_material_expression(m_cloth, ue.MaterialExpressionMultiply, -280, -220)
    _conn(tp_b, "RGB", c_mul, "A")
    _conn(_c3(m_cloth, (0.82, 0.82, 0.82), -500, -140), "", c_mul, "B")

    require(MAT_ED.connect_material_property(c_mul, "", ue.MaterialProperty.MP_BASE_COLOR), "Cloth BC")
    require(MAT_ED.connect_material_property(_c1(m_cloth, 0.0, -220, -40), "", ue.MaterialProperty.MP_METALLIC), "Cloth M")
    require(MAT_ED.connect_material_property(_c1(m_cloth, 0.10, -220, 20), "", ue.MaterialProperty.MP_SPECULAR), "Cloth S")
    require(MAT_ED.connect_material_property(sr_w, "R", ue.MaterialProperty.MP_ROUGHNESS), "Cloth R")
    require(MAT_ED.connect_material_property(n_blend, "", ue.MaterialProperty.MP_NORMAL), "Cloth N")
    MAT_ED.recompile_material(m_cloth)
    save(m_cloth)

    # 6. M_V40_KidHandSkin_Master (Path A: Real MetaHuman 4K T_Body_BC + 8K T_Body_N + SSP_skin_unified!)
    # Directly drives the grafted MetaHuman LOD0 sculpted hands with authentic fingernails, cuticles,
    # palm creases & fine skin micro-normals (non-VT cooked assets -> 100% sharp on macOS Metal & Win64 DX12!).
    m_hand = make_or_clear_mat("M_V40_KidHandSkin_Master", folder)
    safe_set(m_hand, "used_with_skeletal_mesh", True)
    safe_set(m_hand, "used_with_morph_targets", True)
    if ssp:
        safe_set(m_hand, "shading_model", ue.MaterialShadingModel.MSM_SUBSURFACE_PROFILE)
        safe_set(m_hand, "subsurface_profile", ssp)

    t_mh_girl_bc = LIB.load_asset("/Game/MetaHumans/XiaoSui/Body/Baked/T_Body_BC")
    t_mh_girl_n  = LIB.load_asset("/Game/MetaHumans/XiaoSui/Body/Baked/T_Body_N")
    require(t_mh_girl_bc is not None and t_mh_girl_n is not None, "Missing MetaHuman XiaoSui 4K/8K baked body textures!")

    tp_hbc = MAT_ED.create_material_expression(m_hand, ue.MaterialExpressionTextureSampleParameter2D, -620, -240)
    tp_hbc.set_editor_property("parameter_name", ue.Name("HandBC"))
    tp_hbc.set_editor_property("texture", t_mh_girl_bc)
    tp_hbc.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_COLOR)

    vp_htint = MAT_ED.create_material_expression(m_hand, ue.MaterialExpressionVectorParameter, -620, -40)
    vp_htint.set_editor_property("parameter_name", ue.Name("SkinTint"))
    vp_htint.set_editor_property("default_value", ue.LinearColor(0.84, 0.92, 0.93, 1.0))

    hand_mul = MAT_ED.create_material_expression(m_hand, ue.MaterialExpressionMultiply, -300, -180)
    _conn(tp_hbc, "RGB", hand_mul, "A")
    _conn(vp_htint, "RGB", hand_mul, "B")

    tp_hn = MAT_ED.create_material_expression(m_hand, ue.MaterialExpressionTextureSampleParameter2D, -620, 220)
    tp_hn.set_editor_property("parameter_name", ue.Name("HandN"))
    tp_hn.set_editor_property("texture", t_mh_girl_n)
    tp_hn.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    lerp_hn = MAT_ED.create_material_expression(m_hand, ue.MaterialExpressionLinearInterpolate, -280, 220)
    _conn(_c3(m_hand, (0.0, 0.0, 1.0), -520, 380), "", lerp_hn, "A")
    _conn(tp_hn, "RGB", lerp_hn, "B")
    lerp_hn.set_editor_property("const_alpha", 0.86)

    require(MAT_ED.connect_material_property(hand_mul, "", ue.MaterialProperty.MP_BASE_COLOR), "HandSkin BC")
    require(MAT_ED.connect_material_property(_c1(m_hand, 0.0, -220, -40), "", ue.MaterialProperty.MP_METALLIC), "HandSkin M")
    require(MAT_ED.connect_material_property(_c1(m_hand, 0.26, -220, 40), "", ue.MaterialProperty.MP_SPECULAR), "HandSkin S")
    require(MAT_ED.connect_material_property(_c1(m_hand, 0.48, -220, 120), "", ue.MaterialProperty.MP_ROUGHNESS), "HandSkin R")
    require(MAT_ED.connect_material_property(lerp_hn, "", ue.MaterialProperty.MP_NORMAL), "HandSkin N")
    if ssp:
        require(MAT_ED.connect_material_property(_c1(m_hand, 0.62, -220, 200), "", ue.MaterialProperty.MP_OPACITY), "HandSkin SSP Op")
    MAT_ED.recompile_material(m_hand)
    save(m_hand)

    return {"skin": m_skin, "handskin": m_hand, "hair": m_hair, "eyes": m_eyes, "beanie": m_beanie, "cloth": m_cloth}


def tune_light(amap, label, intensity=None, color_rgb=None, use_temp=None, temp_k=None,
               cast_shadow=None, spec_scale=None, source_radius=None, source_w=None, source_h=None,
               radius=None, outer_cone=None):
    a = amap.get(label)
    if not a:
        return False
    lc = a.get_component_by_class(ue.LightComponent)
    if not lc:
        return False
    if intensity is not None:
        lc.set_intensity(float(intensity))
    if color_rgb is not None:
        lc.set_light_color(ue.LinearColor(float(color_rgb[0]), float(color_rgb[1]), float(color_rgb[2]), 1.0))
    if use_temp is not None:
        safe_set(lc, "use_temperature", bool(use_temp))
    if temp_k is not None:
        safe_set(lc, "temperature", float(temp_k))
    if cast_shadow is not None:
        lc.set_cast_shadows(bool(cast_shadow))
    if spec_scale is not None:
        safe_set(lc, "specular_scale", float(spec_scale))
    if source_radius is not None:
        safe_set(lc, "source_radius", float(source_radius))
    if source_w is not None:
        safe_set(lc, "source_width", float(source_w))
    if source_h is not None:
        safe_set(lc, "source_height", float(source_h))
    if radius is not None:
        safe_set(lc, "attenuation_radius", float(radius))
    if outer_cone is not None:
        safe_set(lc, "outer_cone_angle", float(outer_cone))
    return True


def spawn_spot(label, loc, target, rgb, intensity, inner=22.0, outer=48.0, radius=550.0,
               src_rad=24.0, cast_shadow=False, spec_scale=0.14, temp_k=None):
    v_loc = V(*loc)
    v_tgt = V(*target)
    rot = ue.MathLibrary.find_look_at_rotation(v_loc, v_tgt)
    a = ACTORS.spawn_actor_from_class(ue.SpotLight, v_loc, rot)
    a.set_actor_label(label)
    a.tags = [ue.Name(label), ue.Name("V40_C3_Light")]
    lc = a.spot_light_component
    lc.set_intensity(float(intensity))
    lc.set_light_color(ue.LinearColor(float(rgb[0]), float(rgb[1]), float(rgb[2]), 1.0))
    safe_set(lc, "inner_cone_angle", float(inner))
    safe_set(lc, "outer_cone_angle", float(outer))
    safe_set(lc, "attenuation_radius", float(radius))
    safe_set(lc, "source_radius", float(src_rad))
    safe_set(lc, "specular_scale", float(spec_scale))
    lc.set_cast_shadows(bool(cast_shadow))
    if temp_k is not None:
        safe_set(lc, "use_temperature", True)
        safe_set(lc, "temperature", float(temp_k))
    return a


def spawn_point(label, loc, rgb, intensity, radius=420.0, src_rad=36.0, cast_shadow=False, spec_scale=0.10):
    a = ACTORS.spawn_actor_from_class(ue.PointLight, V(*loc), R(0, 0, 0))
    a.set_actor_label(label)
    a.tags = [ue.Name(label), ue.Name("V40_C3_Light")]
    lc = a.point_light_component
    lc.set_intensity(float(intensity))
    lc.set_light_color(ue.LinearColor(float(rgb[0]), float(rgb[1]), float(rgb[2]), 1.0))
    safe_set(lc, "attenuation_radius", float(radius))
    safe_set(lc, "source_radius", float(src_rad))
    safe_set(lc, "specular_scale", float(spec_scale))
    lc.set_cast_shadows(bool(cast_shadow))
    return a


def spawn_rect(label, loc, target, rgb, intensity, w=200.0, h=120.0, radius=480.0, cast_shadow=False, spec_scale=0.12):
    v_loc = V(*loc)
    v_tgt = V(*target)
    rot = ue.MathLibrary.find_look_at_rotation(v_loc, v_tgt)
    a = ACTORS.spawn_actor_from_class(ue.RectLight, v_loc, rot)
    a.set_actor_label(label)
    a.tags = [ue.Name(label), ue.Name("V40_C3_Light")]
    lc = a.rect_light_component
    lc.set_intensity(float(intensity))
    lc.set_light_color(ue.LinearColor(float(rgb[0]), float(rgb[1]), float(rgb[2]), 1.0))
    safe_set(lc, "source_width", float(w))
    safe_set(lc, "source_height", float(h))
    safe_set(lc, "attenuation_radius", float(radius))
    safe_set(lc, "specular_scale", float(spec_scale))
    lc.set_cast_shadows(bool(cast_shadow))
    return a


def rebuild_cenyao_master_sequence_in_open_clinic():
    """In-place non-destructive Body FK track rebuild on /Game/Cinematics/SEQ_CenYao_ClinicMaster!
    Preserves 100% of existing Face ControlBoard lip-sync clips, Canopy track & audio tracks while
    applying our C3 natural post-cryo seated posture + seamless 5.0-second seated breathing [504..624]."""
    import importlib
    import awakening_pose
    importlib.reload(awakening_pose)
    from awakening_pose import END, FPS, Skeleton, add, build_pose, qm, rotate

    master_path = "/Game/Cinematics/SEQ_CenYao_ClinicMaster"
    seq = LIB.load_asset(master_path)
    require(seq is not None, f"Missing {master_path}")
    master_end = int(seq.get_playback_end())

    all_actors = list(ACTORS.get_all_level_actors())
    cenyao = next(a for a in all_actors if a.get_actor_label() == "CenYao")
    body = next(c for c in cenyao.get_components_by_class(ue.SkeletalMeshComponent) if c.get_name().lower() == "body")
    fixture = json.loads((ROOT / "RawAssets/Environment/clinic_anchors.json").read_text(encoding="utf-8"))
    anchors = fixture["anchors_cm"]

    SEQ_ED = ue.LevelSequenceEditorBlueprintLibrary
    CR_LIB = ue.ControlRigSequencerLibrary

    def goto(fr):
        params = ue.MovieSceneSequencePlaybackParams()
        params.frame = ue.FrameTime(frame_number=ue.FrameNumber(value=int(fr)))
        params.position_type = ue.MovieScenePositionType.FRAME
        SEQ_ED.set_global_position(params)

    require(SEQ_ED.open_level_sequence(seq), f"Failed to open {master_path} in Sequencer")
    try:
        SEQ_ED.refresh_current_level_sequence()
        goto(0)
        SEQ_ED.force_update()
        rigs = CR_LIB.get_control_rigs(seq)
        body_proxy = next((p for p in rigs if "fkcontrolrig" in p.control_rig.get_class().get_name().lower()), None)
        require(body_proxy is not None, "Could not locate FKControlRig track on SEQ_CenYao_ClinicMaster")
        body_rig = body_proxy.control_rig
        body_sec = body_proxy.track.get_sections()[0]

        # Read bind skeleton transforms in world cm
        h = body_rig.get_hierarchy()
        p_map, q_map, parents = {}, {}, {}
        comp_tr = body.get_world_transform()
        cq = (comp_tr.rotation.x, comp_tr.rotation.y, comp_tr.rotation.z, comp_tr.rotation.w)
        ct = (comp_tr.translation.x, comp_tr.translation.y, comp_tr.translation.z)
        for key in h.get_bones():
            name = str(key.name).lower()
            tr = h.get_global_transform(key, True)
            tv = (tr.translation.x, tr.translation.y, tr.translation.z)
            tq = (tr.rotation.x, tr.rotation.y, tr.rotation.z, tr.rotation.w)
            p_map[name] = add(ct, rotate(cq, tv))
            q_map[name] = qm(cq, tq)
            par = h.get_first_parent(key)
            if str(par.name).lower() != "none":
                parents[name] = str(par.name).lower()
        sk = Skeleton(p_map, q_map, parents)

        body_channels = {str(c.channel_name).casefold(): c for c in body_sec.get_all_channels()}
        linear = ue.MovieSceneKeyInterpolation.LINEAR

        # Clear ONLY the old keys on the channels we are re-authoring (preserving scale defaults!)
        wake_poses = [build_pose(sk, anchors, fr / float(FPS)) for fr in range(END)]
        authored_bones = sorted(wake_poses[0].local_controls().keys())
        for bname in authored_bones:
            key = bname.lower() + "_control"
            for tr_kind in ("location", "rotation"):
                for ax in "xyz":
                    ch = body_channels.get(f"{key}.{tr_kind}.{ax}")
                    if ch:
                        for k in list(ch.get_keys()):
                            ch.remove_key(k)

        # 1. Key awakening frames 0..479
        prev_angles = {}
        for fr, pose in enumerate(wake_poses):
            fn = ue.FrameNumber(value=fr)
            for bone_name, (trans, rot_q) in pose.local_controls().items():
                key = bone_name.lower() + "_control"
                rot = ue.Quat(*rot_q).rotator()
                angles = (rot.roll, rot.pitch, rot.yaw)
                if key in prev_angles:
                    angles = tuple(
                        prev + (ang - prev + 180.0) % 360.0 - 180.0
                        for prev, ang in zip(prev_angles[key], angles)
                    )
                prev_angles[key] = angles
                for ax, loc, ang in zip("xyz", trans, angles):
                    body_channels[f"{key}.location.{ax}"].add_key(fn, loc, interpolation=linear)
                    body_channels[f"{key}.rotation.{ax}"].add_key(fn, ang, interpolation=linear)

        # 2. Key seamless 5.0-second periodic breathing across Seated Idle [504..624]
        for fr in range(504, 625, 4):
            pose = build_pose(sk, anchors, 20.0 + (fr - 504) / float(FPS))
            fn = ue.FrameNumber(value=fr)
            for bone_name, (trans, rot_q) in pose.local_controls().items():
                key = bone_name.lower() + "_control"
                rot = ue.Quat(*rot_q).rotator()
                angles = tuple(
                    prev + (ang - prev + 180.0) % 360.0 - 180.0
                    for prev, ang in zip(prev_angles[key], (rot.roll, rot.pitch, rot.yaw))
                )
                prev_angles[key] = angles
                for ax, loc, ang in zip("xyz", trans, angles):
                    body_channels[f"{key}.location.{ax}"].add_key(fn, loc, interpolation=linear)
                    body_channels[f"{key}.rotation.{ax}"].add_key(fn, ang, interpolation=linear)

        # 3. Hold clean seated frame-624 (= frame-479 zero-breath neutral) solidly through dialogue clips to master_end!
        end_controls = build_pose(sk, anchors, 20.0).local_controls()
        fn_end = ue.FrameNumber(value=master_end)
        for bone_name, (trans, rot_q) in end_controls.items():
            key = bone_name.lower() + "_control"
            rot = ue.Quat(*rot_q).rotator()
            angles = tuple(
                prev + (ang - prev + 180.0) % 360.0 - 180.0
                for prev, ang in zip(prev_angles[key], (rot.roll, rot.pitch, rot.yaw))
            )
            for ax, loc, ang in zip("xyz", trans, angles):
                body_channels[f"{key}.location.{ax}"].add_key(fn_end, loc, interpolation=linear)
                body_channels[f"{key}.rotation.{ax}"].add_key(fn_end, ang, interpolation=linear)

        save(seq)
    finally:
        SEQ_ED.close_level_sequence()

    ue.log(f"[V40_C3] Updated Body FK track in-place on {master_path} ({len(authored_bones)} bones, 0..{master_end})!")
    return master_path


def build_cenyao_socks_material(t_sock_mask, t_knit_n):
    """Build Clinic-only Cen Yao Body+Medical Recovery Socks material (leaves FP MI_Body_Baked 100% untouched!).
    Duplicates M_Body_Masked -> M_V40_CenYao_BodySocks and MI_Body_Baked -> MI_V40_CenYao_BodySocks,
    blending feet/ankles (T_V40_CenYao_SockMask on UDIM 1002: UV.x - 1.0) into matte dark charcoal-slate knitted socks."""
    folder = f"{V40_DIR}/Materials"
    LIB.make_directory(folder)
    src_master = "/Game/MetaHumans/CenYao/Body/Materials/M_Body_Unified_Masked"
    src_base_mi = "/Game/MetaHumans/CenYao/Body/Materials/MI_Body_Masked_Base"
    src_mi = "/Game/MetaHumans/CenYao/Body/Materials/MI_Body_Baked"
    dst_master = f"{folder}/M_V40_CenYao_BodySocks"
    dst_base_mi = f"{folder}/MI_V40_CenYao_BodySocks_Base"
    dst_mi = f"{folder}/MI_V40_CenYao_BodySocks"

    if LIB.does_asset_exist(dst_master):
        LIB.delete_asset(dst_master)
    require(LIB.duplicate_asset(src_master, dst_master), f"Duplicate {src_master} -> {dst_master} failed")
    m = LIB.load_asset(dst_master)
    require(m is not None, f"Could not load {dst_master}")

    ma_node = MAT_ED.get_material_property_input_node(m, ue.MaterialProperty.MP_MATERIAL_ATTRIBUTES)
    ma_pin = MAT_ED.get_material_property_input_node_output_name(m, ue.MaterialProperty.MP_MATERIAL_ATTRIBUTES)
    require(ma_node is not None, f"Missing MaterialAttributes input on {dst_master}")

    # Sample T_V40_CenYao_SockMask in UDIM tile 1002 (u_local = UV.x - 1.0, clamped 0..1)
    tc_sock = MAT_ED.create_material_expression(m, ue.MaterialExpressionTextureCoordinate, -920, 1280)
    sub_u = MAT_ED.create_material_expression(m, ue.MaterialExpressionConstant2Vector, -920, 1420)
    sub_u.set_editor_property("r", -1.0)
    sub_u.set_editor_property("g", 0.0)
    uv_udim = MAT_ED.create_material_expression(m, ue.MaterialExpressionAdd, -720, 1320)
    _conn(tc_sock, "", uv_udim, "A")
    _conn(sub_u, "", uv_udim, "B")

    s_mask = MAT_ED.create_material_expression(m, ue.MaterialExpressionTextureSample, -520, 1320)
    s_mask.set_editor_property("texture", t_sock_mask)
    s_mask.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_MASKS)
    _conn(uv_udim, "", s_mask, "UVs")

    # Fine ribbed knit normal for dark charcoal-slate medical recovery socks
    tc_knit = _tex_coord(m, 16.0, -760, 1560)
    s_kn = MAT_ED.create_material_expression(m, ue.MaterialExpressionTextureSample, -520, 1560)
    s_kn.set_editor_property("texture", t_knit_n)
    s_kn.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    _conn(tc_knit, "", s_kn, "UVs")

    brk = MAT_ED.create_material_expression(m, ue.MaterialExpressionBreakMaterialAttributes, -260, 1080)
    mk = MAT_ED.create_material_expression(m, ue.MaterialExpressionMakeMaterialAttributes, 260, 1080)
    _conn(ma_node, ma_pin, brk, "")

    # Forward unchanged attributes
    for attr in ("Metallic", "Anisotropy", "EmissiveColor", "OpacityMask", "Tangent",
                 "SubsurfaceColor", "ClearCoat", "ClearCoatRoughness", "AmbientOcclusion", "Refraction", "WorldPositionOffset"):
        _conn(brk, attr, mk, attr)

    # Blend BaseColor -> dark cold charcoal-slate medical thermal sock (0.042, 0.052, 0.064)
    l_bc = MAT_ED.create_material_expression(m, ue.MaterialExpressionLinearInterpolate, 20, 960)
    _conn(brk, "BaseColor", l_bc, "A")
    _conn(_c3(m, (0.042, 0.052, 0.064), -220, 920), "", l_bc, "B")
    _conn(s_mask, "R", l_bc, "Alpha")
    _conn(l_bc, "", mk, "BaseColor")

    # Blend Roughness -> 0.88 matte thermal knit
    l_r = MAT_ED.create_material_expression(m, ue.MaterialExpressionLinearInterpolate, 20, 1120)
    _conn(brk, "Roughness", l_r, "A")
    _conn(_c1(m, 0.88, -220, 1140), "", l_r, "B")
    _conn(s_mask, "R", l_r, "Alpha")
    _conn(l_r, "", mk, "Roughness")

    # Blend Specular -> 0.08 matte textile
    l_s = MAT_ED.create_material_expression(m, ue.MaterialExpressionLinearInterpolate, 20, 1240)
    _conn(brk, "Specular", l_s, "A")
    _conn(_c1(m, 0.08, -220, 1260), "", l_s, "B")
    _conn(s_mask, "R", l_s, "Alpha")
    _conn(l_s, "", mk, "Specular")

    # Blend SSS Opacity -> 0.0 on socks (zero skin scatter on fabric!)
    l_op = MAT_ED.create_material_expression(m, ue.MaterialExpressionLinearInterpolate, 20, 1360)
    _conn(brk, "Opacity", l_op, "A")
    _conn(_c1(m, 0.0, -220, 1380), "", l_op, "B")
    _conn(s_mask, "R", l_op, "Alpha")
    _conn(l_op, "", mk, "Opacity")

    # Blend Normal -> fine ribbed knit normal on socks
    mask_n = MAT_ED.create_material_expression(m, ue.MaterialExpressionMultiply, -180, 1520)
    _conn(s_mask, "R", mask_n, "A")
    mask_n.set_editor_property("const_b", 0.65)
    l_n = MAT_ED.create_material_expression(m, ue.MaterialExpressionLinearInterpolate, 20, 1520)
    _conn(brk, "Normal", l_n, "A")
    _conn(s_kn, "RGB", l_n, "B")
    _conn(mask_n, "", l_n, "Alpha")
    _conn(l_n, "", mk, "Normal")

    require(MAT_ED.connect_material_property(mk, "", ue.MaterialProperty.MP_MATERIAL_ATTRIBUTES), "BodySocks MA")
    MAT_ED.recompile_material(m)
    save(m)

    if LIB.does_asset_exist(dst_base_mi):
        LIB.delete_asset(dst_base_mi)
    require(LIB.duplicate_asset(src_base_mi, dst_base_mi), f"Duplicate {src_base_mi} -> {dst_base_mi} failed")
    base_mi = LIB.load_asset(dst_base_mi)
    require(base_mi is not None, f"Could not load {dst_base_mi}")
    MAT_ED.set_material_instance_parent(base_mi, m)
    ov_b = base_mi.get_editor_property("base_property_overrides")
    ov_b.set_editor_property("override_blend_mode", True)
    ov_b.set_editor_property("blend_mode", ue.BlendMode.BLEND_MASKED)
    base_mi.set_editor_property("base_property_overrides", ov_b)
    MAT_ED.update_material_instance(base_mi)
    save(base_mi)

    if LIB.does_asset_exist(dst_mi):
        LIB.delete_asset(dst_mi)
    require(LIB.duplicate_asset(src_mi, dst_mi), f"Duplicate {src_mi} -> {dst_mi} failed")
    mi = LIB.load_asset(dst_mi)
    require(mi is not None, f"Could not load {dst_mi}")
    MAT_ED.set_material_instance_parent(mi, base_mi)
    ov = mi.get_editor_property("base_property_overrides")
    ov.set_editor_property("override_blend_mode", True)
    ov.set_editor_property("blend_mode", ue.BlendMode.BLEND_MASKED)
    mi.set_editor_property("base_property_overrides", ov)
    MAT_ED.update_material_instance(mi)
    save(mi)
    ue.log(f"[V40_C3] Built Clinic-only CenYao recovery socks material: {dst_mi}")
    return mi


def main():
    report = {"clinic": {}, "nursery": {}}

    # 1. Import all C3 PBR textures
    tex_dir = f"{V40_DIR}/Textures"
    tex = {}
    for p in sorted(RAW_TEX.glob("*.png")):
        is_n = p.stem.endswith("_N")
        is_r = p.stem.endswith("_R") or p.stem.endswith("Mask")
        t = import_tex(p, tex_dir, is_normal=is_n, is_linear=is_r)
        if p.stem.endswith("Mask"):
            t.set_editor_property("address_x", ue.TextureAddress.TA_CLAMP)
            t.set_editor_property("address_y", ue.TextureAddress.TA_CLAMP)
            save(t)
        tex[p.stem] = t

    # 2. Build Clinic PBR materials & import soft-goods meshes
    m_mattress = build_pbr_tex_mat(
        "/Game/Environment/C07/Materials/M_MattressFabric",
        tex["T_V40_CryoMattress_BC"], tex["T_V40_CryoMattress_N"], tex["T_V40_CryoMattress_R"],
        uv_tile=1.35, spec=0.14, two_sided=False, skeletal=False,
    )
    m_blanket = build_pbr_tex_mat(
        f"{V40_DIR}/Materials/M_V40_ThermalBlanket",
        tex["T_V40_ThermalBlanket_BC"], tex["T_V40_ThermalBlanket_N"], tex["T_V40_ThermalBlanket_R"],
        uv_tile=1.0, spec=0.10, two_sided=True, skeletal=False,
    )
    m_contact_ao = build_contact_ao_decal_mat(tex["T_V40_ContactAO"])

    sm_blanket = import_static_mesh(RAW_MESH / "SM_V40_CryoThermalBlanket.fbx", f"{V40_DIR}/Meshes")
    sm_blanket.set_material(0, m_blanket)
    save(sm_blanket)

    sm_pillow = import_static_mesh(RAW_MESH / "SM_V40_CryoPillowLinen.fbx", f"{V40_DIR}/Meshes")
    sm_pillow.set_material(0, m_blanket)
    save(sm_pillow)

    m_stool_wood = LIB.load_asset("/Game/M3/Materials/M_NurseryWood") or LIB.load_asset("/Game/M3/Materials/M_GardenFloor")
    sm_low_stool = import_static_mesh(RAW_MESH / "SM_V40_NurseryLowStool.fbx", f"{V40_DIR}/Meshes")
    if m_stool_wood:
        sm_low_stool.set_material(0, m_stool_wood)
    save(sm_low_stool)

    # Import 5 sculpted Seventh Nursery handheld narrative props + bespoke PBR materials (0 VSM cost!)
    prop_specs_cfg = [
        ("ClothWhale",  "Cast_XiaoSui_Garden", 0.08),
        ("PictureBook", "Cast_Kid_Outer1",     0.14),
        ("OrigamiStar", "Cast_Kid_Outer2",     0.16),
        ("WoodBlock",   "Cast_Kid_Inner2",     0.18),
        ("Crayon",      "Cast_Kid_Inner3",     0.22),
    ]
    handheld_props = {}
    for pname, owner_lbl, pspec in prop_specs_cfg:
        m_p = build_pbr_tex_mat(
            f"{V40_DIR}/Materials/M_V40_Prop_{pname}",
            tex[f"T_V40_Prop_{pname}_BC"], tex[f"T_V40_Prop_{pname}_N"], tex[f"T_V40_Prop_{pname}_R"],
            uv_tile=1.0, spec=pspec, two_sided=False, skeletal=False,
        )
        sm_p = import_static_mesh(RAW_MESH / f"SM_V40_Prop_{pname}.fbx", f"{V40_DIR}/Meshes")
        sm_p.set_material(0, m_p)
        save(sm_p)
        handheld_props[owner_lbl] = (pname, sm_p, m_p)

    # =========================================================================
    # TASK 1: L_Clinic_Awakening (Mattress, Draped Blanket, Pose, 3-Point Lighting)
    # =========================================================================
    require(LEVELS.load_level("/Game/Maps/L_Clinic_Awakening"), "Load L_Clinic_Awakening failed")
    # Remove any prior V40_Clinic_* actors for idempotency
    for a in list(ACTORS.get_all_level_actors()):
        if a.get_actor_label().startswith("V40_Clinic_"):
            ACTORS.destroy_actor(a)
    cmap = {a.get_actor_label(): a for a in ACTORS.get_all_level_actors()}

    # Ensure CryoPod slot 15 uses our rebuilt desaturated medical slate-blue M_MattressFabric
    if "CryoPod" in cmap:
        smc = cmap["CryoPod"].get_component_by_class(ue.StaticMeshComponent)
        if smc:
            for idx, sn in enumerate(smc.get_material_slot_names()):
                if "mattress" in str(sn).lower():
                    smc.set_material(idx, m_mattress)

    # User-Approved Plan A: Restore CenYao's original warm natural MetaHuman barefoot skin (MI_Body_Baked)!
    # Explicitly clear any prior MI_V40_CenYao_BodySocks override on Clinic CenYao's Body component.
    cenyao_body_mat_path = ""
    orig_body_mi = LIB.load_asset("/Game/MetaHumans/CenYao/Body/Materials/MI_Body_Baked")
    if "CenYao" in cmap:
        for skc in cmap["CenYao"].get_components_by_class(ue.SkeletalMeshComponent):
            if skc.get_name().lower() == "body":
                safe_set(skc, "override_materials", [])
                if orig_body_mi is not None and skc.get_material(0) != orig_body_mi:
                    skc.set_material(0, orig_body_mi)
                cur_m = skc.get_material(0)
                cenyao_body_mat_path = cur_m.get_path_name() if cur_m else ""
                ue.log(f"[V40_C3] Restored Clinic CenYao natural barefoot Body material: {cenyao_body_mat_path}")
    # Remove unused legacy sock MI assets if present so no grey sock override can accidentally linger
    for legacy_sock in (f"{V40_DIR}/Materials/MI_V40_CenYao_BodySocks", f"{V40_DIR}/Materials/MI_V40_CenYao_BodySocksBase"):
        if LIB.does_asset_exist(legacy_sock):
            LIB.delete_asset(legacy_sock)

    # Spawn neatly folded foot-end medical thermal recovery blanket + headrest linen at CryoPod origin (0,0,0), cast_shadow=False (0 VSM!)
    for lbl, sm in (("V40_Clinic_ThermalBlanket", sm_blanket), ("V40_Clinic_PillowLinen", sm_pillow)):
        a = ACTORS.spawn_actor_from_class(ue.StaticMeshActor, V(0, 0, 0), R(0, 0, 0))
        a.set_actor_label(lbl)
        a.tags = [ue.Name(lbl), ue.Name("V40_C3_Clinic")]
        a.static_mesh_component.set_static_mesh(sm)
        a.static_mesh_component.set_material(0, m_blanket)
        a.static_mesh_component.set_cast_shadow(False)
        a.static_mesh_component.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)

    # Cinema 3-Point Portrait Lighting in L_Clinic_Awakening (STRICTLY 1 shadow caster: AmberServiceKey -> 0 VSM overflow!)
    tune_light(cmap, "AmberServiceKey", intensity=132.0, color_rgb=(1.0, 0.96, 0.92),
               use_temp=True, temp_k=4450.0, cast_shadow=True, spec_scale=0.10,
               source_w=95.0, source_h=65.0, radius=540.0)
    tune_light(cmap, "P0_MoodLight_MedicalWarmBounce", intensity=34.0, color_rgb=(1.0, 0.80, 0.56),
               cast_shadow=False, spec_scale=0.06, source_radius=36.0)
    tune_light(cmap, "ColdViewportBounce", intensity=190.0, color_rgb=(0.76, 0.90, 1.0),
               use_temp=True, temp_k=7600.0, cast_shadow=False, spec_scale=0.15,
               source_w=115.0, source_h=85.0)
    tune_light(cmap, "GroomEdge", intensity=250.0, color_rgb=(0.72, 0.90, 1.0),
               use_temp=True, temp_k=7500.0, cast_shadow=False, spec_scale=0.09, source_radius=32.0)
    tune_light(cmap, "CC0_Spot_ClinicCryoSpot", intensity=42.0, color_rgb=(0.72, 0.88, 0.98),
               cast_shadow=False, spec_scale=0.08, source_radius=22.0)

    # Crisp cool cryo-canopy backlight separating Cen Yao's dark hair & khaki shoulders from dark cabin bulkhead!
    spawn_spot("V40_Clinic_CoolRimCanopy", (-64, -95, 206), (2, 10, 134),
               (0.66, 0.89, 1.0), 290.0, inner=18.0, outer=48.0, radius=520.0,
               src_rad=24.0, cast_shadow=False, spec_scale=0.14, temp_k=7600.0)
    # Dedicated soulful eye catchlight (low diffuse intensity, crisp corneal reflection!)
    spawn_point("V40_Clinic_EyeCatchlight", (-62, 88, 160), (0.88, 0.96, 1.0),
                14.0, radius=185.0, src_rad=3.5, cast_shadow=False, spec_scale=0.90)
    # Subtle deep-steel ambient depth lift on left dark bulkhead (prevents crushed #000000 void!)
    spawn_point("V40_Clinic_BulkheadDepthFill", (-165, 25, 135), (0.42, 0.68, 0.84),
                28.0, radius=460.0, src_rad=48.0, cast_shadow=False, spec_scale=0.04)

    # Rebuild SEQ_CenYao_ClinicMaster with C3 natural seated pose + live idle breathing!
    seq_path = rebuild_cenyao_master_sequence_in_open_clinic()
    shadow_casters_clinic = [
        a.get_actor_label() for a in ACTORS.get_all_level_actors()
        if a.get_component_by_class(ue.LightComponent) and a.get_component_by_class(ue.LightComponent).get_editor_property("cast_shadows")
    ]
    require(LEVELS.save_current_level(), "Save L_Clinic_Awakening failed")
    report["clinic"] = {
        "master_sequence": seq_path,
        "cenyao_body_material": cenyao_body_mat_path,
        "shadow_casters": shadow_casters_clinic,
        "soft_goods": ["V40_Clinic_ThermalBlanket", "V40_Clinic_PillowLinen"],
    }

    # =========================================================================
    # TASK 2: L_Medical_Lower (Upgraded 6 Kids, 6 Grounded Poses, Lighting & AO)
    # =========================================================================
    kid_masters = build_kid_masters(tex)
    t_mh_donors = {
        "girl": (
            LIB.load_asset("/Game/MetaHumans/XiaoSui/Body/Baked/T_Body_BC"),
            LIB.load_asset("/Game/MetaHumans/XiaoSui/Body/Baked/T_Body_N"),
        ),
        "boy": (
            LIB.load_asset("/Game/MetaHumans/NurseryBoy/Body/Baked/T_Body_BC"),
            LIB.load_asset("/Game/MetaHumans/NurseryBoy/Body/Baked/T_Body_N"),
        ),
    }
    require(all(t is not None for pair in t_mh_donors.values() for t in pair), "Missing MetaHuman donor BC/N textures!")

    kid_defs = [
        ("Kid01_XiaoSui", "girl", (0.80, 0.87, 0.88), None,                  "Anim_C3_XiaoSui_HeroStand", "Anim_C3_PodSeat_Kid01"),
        ("Kid02_XiaoNan", "boy",  (0.85, 0.92, 0.91), None,                  "Anim_C3_Kid_StoolSit",      "Anim_C3_PodSeat_Kid02"),
        ("Kid03_YanYan",  "girl", (0.89, 0.95, 0.96), None,                  "Anim_C3_Kid_RelaxedStandB", "Anim_C3_PodSeat_Kid03"),
        ("Kid04_DouZi",   "boy",  (0.82, 0.89, 0.87), (0.46, 0.12, 0.065),   "Anim_C3_Kid_RelaxedStandA", "Anim_C3_PodSeat_Kid04"),
        ("Kid05_XiaMi",   "girl", (0.86, 0.92, 0.91), None,                  "Anim_C3_Kid_FloorSitLook",  "Anim_C3_PodSeat_Kid05"),
        ("Kid06_AZhao",   "boy",  (0.85, 0.91, 0.90), (0.045, 0.095, 0.19),  "Anim_C3_Kid_FloorDraw",     "Anim_C3_PodSeat_Kid06"),
    ]

    kid_assets = {}
    for kid_id, donor_key, hand_tint, beanie_col, anim_name, pod_anim_name in kid_defs:
        # Reuse existing V15/V32 skeleton so ALL Nursery & Pod Bay animations remain 100% compatible!
        old_sk = LIB.load_asset(f"/Game/V32/Kids/SK_V32_{kid_id}")
        require(old_sk is not None, f"Missing existing SK_V32_{kid_id}")
        skel = old_sk.get_editor_property("skeleton")
        require(skel is not None, f"Missing skeleton on SK_V32_{kid_id}")

        sk_v40 = import_skeletal_mesh(RAW_KIDS / f"SK_V40_{kid_id}.fbx", f"{V40_DIR}/Kids", skel)
        anim_v40 = import_anim_seq(RAW_ANIMS / f"{anim_name}.fbx", f"{V40_DIR}/Anims", skel)
        pod_anim_v40 = import_anim_seq(RAW_ANIMS / f"{pod_anim_name}.fbx", f"{V40_DIR}/Anims", skel)

        # Build MaterialInstances per child (use calibrated matte T_V40_{kid_id}_Body -> zero yellow/white blowout!)
        mi_dir = f"{V40_DIR}/Materials/Kids"
        t_head = tex[f"T_V40_{kid_id}_Head"]
        t_body = tex.get(f"T_V40_{kid_id}_Body") or LIB.load_asset(f"/Game/M3/Characters_V15/Textures/T_{kid_id}_Body")
        t_bnorm = LIB.load_asset(f"/Game/M3/Characters_V15/Textures/T_{kid_id}_Normal")

        mi_skin = make_or_load_mi(f"MI_V40_{kid_id}_Skin", mi_dir, kid_masters["skin"])
        MAT_ED.set_material_instance_texture_parameter_value(mi_skin, ue.Name("HeadTex"), t_head)
        save(mi_skin)

        mi_hair = make_or_load_mi(f"MI_V40_{kid_id}_Hair", mi_dir, kid_masters["hair"])
        MAT_ED.set_material_instance_vector_parameter_value(
            mi_hair, ue.Name("HairColor"), ue.LinearColor(0.022, 0.018, 0.017, 1.0)
        )
        save(mi_hair)

        mi_eyes = make_or_load_mi(f"MI_V40_{kid_id}_Eyes", mi_dir, kid_masters["eyes"])
        MAT_ED.set_material_instance_texture_parameter_value(mi_eyes, ue.Name("HeadTex"), t_head)
        save(mi_eyes)

        mi_cloth = make_or_load_mi(f"MI_V40_{kid_id}_Cloth", mi_dir, kid_masters["cloth"])
        if t_body:
            MAT_ED.set_material_instance_texture_parameter_value(mi_cloth, ue.Name("BodyTex"), t_body)
        if t_bnorm:
            MAT_ED.set_material_instance_texture_parameter_value(mi_cloth, ue.Name("BodyNorm"), t_bnorm)
        save(mi_cloth)

        # MetaHuman 4K Hand Material Instance: real 4K T_Body_BC + 8K T_Body_N + per-child facial SkinTint!
        mh_bc, mh_n = t_mh_donors[donor_key]
        mi_handskin = make_or_load_mi(f"MI_V40_{kid_id}_HandSkin", mi_dir, kid_masters["handskin"])
        MAT_ED.set_material_instance_texture_parameter_value(mi_handskin, ue.Name("HandBC"), mh_bc)
        MAT_ED.set_material_instance_texture_parameter_value(mi_handskin, ue.Name("HandN"), mh_n)
        MAT_ED.set_material_instance_vector_parameter_value(
            mi_handskin, ue.Name("SkinTint"), ue.LinearColor(hand_tint[0], hand_tint[1], hand_tint[2], 1.0)
        )
        save(mi_handskin)

        mi_beanie = None
        if beanie_col is not None:
            mi_beanie = make_or_load_mi(f"MI_V40_{kid_id}_Beanie", mi_dir, kid_masters["beanie"])
            MAT_ED.set_material_instance_vector_parameter_value(
                mi_beanie, ue.Name("BeanieColor"), ue.LinearColor(beanie_col[0], beanie_col[1], beanie_col[2], 1.0)
            )
            save(mi_beanie)

        # Bind materials cleanly onto SK_V40_{kid_id} slots (CRITICAL: check "handskin" BEFORE "skin"!)
        s_mats = list(sk_v40.get_editor_property("materials"))
        handskin_bound = False
        for sm in s_mats:
            sn = str(sm.get_editor_property("material_slot_name")).lower()
            if "eyes" in sn:
                sm.set_editor_property("material_interface", mi_eyes)
            elif "hair" in sn:
                sm.set_editor_property("material_interface", mi_hair)
            elif "handskin" in sn:
                sm.set_editor_property("material_interface", mi_handskin)
                handskin_bound = True
            elif "skin" in sn or "head" in sn:
                sm.set_editor_property("material_interface", mi_skin)
            elif "beanie" in sn and mi_beanie is not None:
                sm.set_editor_property("material_interface", mi_beanie)
            else:
                sm.set_editor_property("material_interface", mi_cloth)
        require(handskin_bound, f"{kid_id}: Missing dedicated HandSkin material slot on SK_V40_{kid_id}!")
        sk_v40.set_editor_property("materials", s_mats)
        save(sk_v40)

        kid_assets[kid_id] = {
            "sk": sk_v40, "anim": anim_v40, "pod_anim": pod_anim_v40,
            "skin": mi_skin, "handskin": mi_handskin, "hair": mi_hair, "eyes": mi_eyes, "cloth": mi_cloth, "beanie": mi_beanie,
        }

    # Open L_Medical_Lower and upgrade ALL 12 children + Nursery staging + lighting + Contact AO decals!
    require(LEVELS.load_level("/Game/Maps/L_Medical_Lower"), "Load L_Medical_Lower failed")
    for a in list(ACTORS.get_all_level_actors()):
        if a.get_actor_label().startswith("V40_Nursery_"):
            ACTORS.destroy_actor(a)
    mmap = {a.get_actor_label(): a for a in ACTORS.get_all_level_actors()}

    # Story-rich Seventh Nursery staging (ALL 6 kids 100% unobstructed in Hero Shot 03, ZERO A-pose!)
    # Note: Kid mesh faces +Y in UE at Yaw=0 -> Yaw=90 faces -X, Yaw=155 faces -X,-Y toward camera (198,152)!
    # StoolA_2 is at (502, -125, 0) completely unobstructed on left-midground next to bunks!
    nursery_stage = {
        "Cast_XiaoSui_Garden": ("Kid01_XiaoSui", (358.0, 166.0, 1.6),   156.0, None,              0.15),  # Hero foreground-right 3/4 stance
        "Cast_Kid_Outer1":     ("Kid02_XiaoNan", (502.0, -125.0, 0.0),   48.0, "C3_SeatedLocked", 0.50),  # Seated cleanly on wooden StoolA_2 facing rug!
        "Cast_Kid_Outer2":     ("Kid03_YanYan",  (525.0, -32.0, 0.0),   142.0, None,              1.10),  # Relaxed 3/4 standing clear of XiaoNan, AZhao & XiaMi!
        "Cast_Kid_Inner1":     ("Kid04_DouZi",   (462.0, 198.0, 1.6),   152.0, None,              1.75),  # Relaxed boy stance w/ cuffed terracotta beanie
        "Cast_Kid_Inner2":     ("Kid05_XiaMi",   (472.0, 108.0, 1.6),   146.0, "C3_SeatedLocked", 2.20),  # Seated gracefully on child-sized wooden stool V40_Nursery_XiaMiStool!
        "Cast_Kid_Inner3":     ("Kid06_AZhao",   (392.0, 50.0, 1.6),    104.0, "C3_SeatedLocked", 2.85),  # Kneeling naturally on rug leaning forward drawing over sketchbook (345,42)!
    }

    # Spawn child-sized handcrafted wooden Nursery low stool directly beneath Kid05_XiaMi (28.3cm top = 0.0mm kiss contact!)
    stool_actor = ACTORS.spawn_actor_from_class(ue.StaticMeshActor, V(470.9, 106.3, 1.6), R(0.0, 0.0, 146.0))
    stool_actor.set_actor_label("V40_Nursery_XiaMiStool")
    stool_actor.tags = [ue.Name("V40_Nursery_XiaMiStool"), ue.Name("V40_C3_Nursery")]
    stool_actor.static_mesh_component.set_static_mesh(sm_low_stool)
    if m_stool_wood:
        stool_actor.static_mesh_component.set_material(0, m_stool_wood)
    stool_actor.static_mesh_component.set_cast_shadow(True)
    stool_actor.static_mesh_component.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
    pod_kids = {
        "Cast_Pod_Kid1": "Kid01_XiaoSui",
        "Cast_Pod_Kid2": "Kid02_XiaoNan",
        "Cast_Pod_Kid3": "Kid03_YanYan",
        "Cast_Pod_Kid4": "Kid04_DouZi",
        "Cast_Pod_Kid5": "Kid05_XiaMi",
        "Cast_Pod_Kid6": "Kid06_AZhao",
    }

    def apply_v40_materials(skc, ka):
        safe_set(skc, "override_materials", [])
        hs_ok = False
        for idx, sname_raw in enumerate(skc.get_material_slot_names()):
            sn = str(sname_raw).lower()
            if "eyes" in sn:
                skc.set_material(idx, ka["eyes"])
            elif "hair" in sn:
                skc.set_material(idx, ka["hair"])
            elif "handskin" in sn:
                skc.set_material(idx, ka["handskin"])
                hs_ok = True
            elif "skin" in sn or "head" in sn:
                skc.set_material(idx, ka["skin"])
            elif "beanie" in sn and ka["beanie"] is not None:
                skc.set_material(idx, ka["beanie"])
            else:
                skc.set_material(idx, ka["cloth"])
        require(hs_ok, f"apply_v40_materials: HandSkin slot missing on {skc.get_owner().get_actor_label()}!")

    nursery_updated = []
    for actor_lbl, (kid_id, loc, yaw, extra_tag, phase_s) in nursery_stage.items():
        a = mmap.get(actor_lbl)
        require(a is not None, f"Missing Nursery actor {actor_lbl}")
        ka = kid_assets[kid_id]
        a.set_actor_location(V(*loc), False, False)
        a.set_actor_rotation(R(0.0, 0.0, yaw), False)
        tags = [ue.Name(actor_lbl)]
        if extra_tag:
            tags.append(ue.Name(extra_tag))
        a.set_editor_property("tags", tags)

        skc = a.get_component_by_class(ue.SkeletalMeshComponent)
        skc.set_skeletal_mesh_asset(ka["sk"])
        apply_v40_materials(skc, ka)
        skc.set_animation_mode(ue.AnimationMode.ANIMATION_SINGLE_NODE)
        ad = skc.get_editor_property("animation_data")
        ad.set_editor_property("anim_to_play", ka["anim"])
        ad.set_editor_property("saved_looping", True)
        ad.set_editor_property("saved_playing", True)
        ad.set_editor_property("saved_position", float(phase_s))
        skc.set_editor_property("animation_data", ad)
        skc.override_animation_data(ka["anim"], True, True, float(phase_s), 1.0)
        nursery_updated.append({"actor": actor_lbl, "kid": kid_id, "loc": list(loc), "yaw": yaw, "anim": ka["anim"].get_name()})

        # Spawn each Nursery child's Character-Root-aligned handheld narrative prop (matching child's exact Actor Scale -> 0.0mm registration & 0 VSM!)
        if actor_lbl in handheld_props:
            pname, sm_p, m_p = handheld_props[actor_lbl]
            kid_scale = a.get_actor_scale3d()
            pa = ACTORS.spawn_actor_from_class(ue.StaticMeshActor, V(*loc), R(0.0, 0.0, yaw))
            pa.set_actor_scale3d(kid_scale)
            pa.set_actor_label(f"V40_Nursery_Prop_{pname}")
            pa.tags = [ue.Name(f"V40_Nursery_Prop_{pname}"), ue.Name("V40_C3_Nursery")]
            pa.static_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)
            pa.static_mesh_component.set_static_mesh(sm_p)
            pa.static_mesh_component.set_material(0, m_p)
            pa.static_mesh_component.set_cast_shadow(False)
            pa.static_mesh_component.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
            # Attach directly to child Actor so runtime look-at turns (UpdateM3LivingCast) AND hide/show
            # lifecycle (RefreshM3CastVisibility -> GetAttachedActors) stay 100% in 0.0mm lockstep!
            pa.attach_to_actor(
                a,
                ue.Name(),
                ue.AttachmentRule.KEEP_WORLD,
                ue.AttachmentRule.KEEP_WORLD,
                ue.AttachmentRule.KEEP_WORLD,
                False,
            )
            pb_org, pb_ext = pa.get_actor_bounds(False)
            ue.log(
                f"[V40_C3] Spawned handheld prop V40_Nursery_Prop_{pname} at {actor_lbl} "
                f"(actor={loc}, yaw={yaw}, scale=({kid_scale.x:.3f},{kid_scale.y:.3f},{kid_scale.z:.3f}), "
                f"bounds_ctr=({pb_org.x:.1f},{pb_org.y:.1f},{pb_org.z:.1f}), "
                f"ext=({pb_ext.x:.1f},{pb_ext.y:.1f},{pb_ext.z:.1f}))"
            )

    pod_updated = 0
    # Scale-exact Actor Z per child so ALL 6 seated buttocks rest cleanly ON TOP of the leather PodBench
    # (eliminates bench cushion clipping through shorter boys DouZi/AZhao's upper thighs!)
    pod_specs = {
        "Cast_Pod_Kid1": (-7.0, 0.30),  # XiaoSui (girl, 0.893)
        "Cast_Pod_Kid2": (-2.5, 0.90),  # XiaoNan (boy,  0.865)
        "Cast_Pod_Kid3": (-4.0, 1.50),  # YanYan  (girl, 0.823)
        "Cast_Pod_Kid4": ( 2.0, 2.20),  # DouZi   (boy,  0.802)
        "Cast_Pod_Kid5": ( 0.5, 2.80),  # XiaMi   (girl, 0.768)
        "Cast_Pod_Kid6": ( 6.0, 3.40),  # AZhao   (boy,  0.726)
    }
    for actor_lbl, kid_id in pod_kids.items():
        a = mmap.get(actor_lbl)
        if not a:
            continue
        skc = a.get_component_by_class(ue.SkeletalMeshComponent)
        if not skc:
            continue
        pod_z, p_phase = pod_specs.get(actor_lbl, (-4.0, 0.5))
        cur_loc = a.get_actor_location()
        a.set_actor_location(V(cur_loc.x, cur_loc.y, pod_z), False, False)
        # Upgrade to grounded Anim_C3_PodSeat_Kid01..06 (0.0mm palm-on-thigh contact, zero piano hover!)
        ka = kid_assets[kid_id]
        p_anim = ka["pod_anim"]
        skc.set_skeletal_mesh_asset(ka["sk"])
        apply_v40_materials(skc, ka)
        skc.set_animation_mode(ue.AnimationMode.ANIMATION_SINGLE_NODE)
        ad = skc.get_editor_property("animation_data")
        ad.set_editor_property("anim_to_play", p_anim)
        ad.set_editor_property("saved_looping", True)
        ad.set_editor_property("saved_playing", True)
        ad.set_editor_property("saved_position", float(p_phase))
        skc.set_editor_property("animation_data", ad)
        skc.override_animation_data(p_anim, True, True, float(p_phase), 1.0)
        ue.log(f"[V40_C3] Updated Pod seated actor {actor_lbl} ({kid_id}) -> {p_anim.get_name()} phase={p_phase}")
        pod_updated += 1

    # Seventh Nursery Atmospheric Lighting (~32% softer foreground key -> ZERO pure-white sleeve/skin blowout, 0 VSM overflow!)
    tune_light(mmap, "V22_Nursery_ShelfWarmKey", intensity=142.0, color_rgb=(1.0, 0.80, 0.56),
               cast_shadow=True, spec_scale=0.10, source_radius=36.0, radius=440.0)
    tune_light(mmap, "V22_Nursery_CoolDoorRim", intensity=275.0, color_rgb=(0.56, 0.84, 1.0),
               cast_shadow=False, spec_scale=0.12, source_radius=30.0)
    tune_light(mmap, "P0_MoodLight_NurseryNightlightGlow", intensity=72.0, color_rgb=(1.0, 0.78, 0.54),
               cast_shadow=False, spec_scale=0.04, source_radius=54.0, radius=650.0)
    tune_light(mmap, "CinemaSpot_GardenHeroGold", intensity=145.0, color_rgb=(1.0, 0.84, 0.64),
               cast_shadow=False, spec_scale=0.08, source_radius=38.0)

    # Trim non-Nanite shadow-casting on giant outer structural shell meshes & excess shadow lights in L_Medical_Lower -> 0 VSM overflow!
    # Also gently tame overly hot Pod Bay interior point/spot lights so seated Pod kids retain calm contrast (no blown-out white sleeves!).
    m3_shadow_lights_kept = []
    m3_shadow_meshes_trimmed = 0
    for a in ACTORS.get_all_level_actors():
        lbl = a.get_actor_label()
        ll = lbl.lower()
        loc_a = a.get_actor_location()
        for lc in a.get_components_by_class(ue.LightComponent):
            if loc_a.x > 950.0:
                # Escape Pod Bay interior lights: idempotent cap so seated children's matte sleeves/shoes never blow out!
                cur_i = float(lc.get_editor_property("intensity"))
                if cur_i > 340.0:
                    lc.set_intensity(340.0)
                    safe_set(lc, "specular_scale", 0.12)
            if lc.get_editor_property("cast_shadows"):
                # Keep only hero key shadow casters per room (max 3 total in L_Medical_Lower)
                if lbl in ("V22_Nursery_ShelfWarmKey", "V22_PodBay_HeroKey", "CinemaSpot_PodHero", "PodHeroKey"):
                    m3_shadow_lights_kept.append(lbl)
                else:
                    lc.set_cast_shadows(False)
        for smc in a.get_components_by_class(ue.StaticMeshComponent):
            if not smc.cast_shadow or smc.static_mesh is None:
                continue
            if any(k in ll for k in ("shell", "hull", "ceil", "floor", "wall", "bulkhead", "exterior", "earth", "space", "corridor", "deck", "rug", "chalk")):
                smc.set_cast_shadow(False)
                m3_shadow_meshes_trimmed += 1

    # Motivated East bulkhead & wooden door warm/cool wall-wash (eliminates crushed pitch-black rear wall void behind kids!)
    spawn_rect("V40_Nursery_EastWallWash", (585, 85, 195), (705, 85, 125), (1.0, 0.78, 0.52),
               230.0, w=320.0, h=160.0, radius=560.0, cast_shadow=False, spec_scale=0.18)
    spawn_rect("V40_Nursery_DoorCoolWash", (585, -55, 190), (705, -25, 130), (0.64, 0.88, 1.0),
               165.0, w=240.0, h=160.0, radius=500.0, cast_shadow=False, spec_scale=0.20)
    # Soft front-low warm rug bounce + gentle eye catchlight on Xiao Sui & seated rug children (zero blowout!)
    spawn_point("V40_Nursery_RugSoftBounce", (305, 138, 96), (1.0, 0.88, 0.76),
                16.0, radius=360.0, src_rad=38.0, cast_shadow=False, spec_scale=0.35)
    # Soft warm bedside stool accent on south-east bunks/StoolA_2 so seated XiaoNan reads warmly!
    spawn_point("V40_Nursery_StoolWarmBounce", (465, -102, 138), (1.0, 0.82, 0.58),
                44.0, radius=350.0, src_rad=38.0, cast_shadow=False, spec_scale=0.06)
    # Balanced Escape Pod Bay bench fill & steel deck rim (zero VSM cost, zero sleeve/face blowout, crisp bench/floor depth!)
    spawn_rect("V40_Nursery_PodBenchWarmFill", (1140, 20, 185), (1320, -145, 65), (1.0, 0.86, 0.70),
               150.0, w=280.0, h=140.0, radius=560.0, cast_shadow=False, spec_scale=0.12)
    spawn_point("V40_Nursery_PodDeckCoolRim", (1210, -10, 110), (0.58, 0.84, 1.0),
                85.0, radius=480.0, src_rad=36.0, cast_shadow=False, spec_scale=0.16)

    # Soft grounded Contact AO decals under every Nursery child & stool feet (zero VSM cost!)
    ao_specs = [
        ("V40_Nursery_ContactAO_XiaoSui", (358.0, 166.0, 2.0), (14.0, 32.0, 32.0)),
        ("V40_Nursery_ContactAO_XiaoNan", (502.0, -112.0, 2.0), (14.0, 36.0, 36.0)),
        ("V40_Nursery_ContactAO_YanYan",  (525.0, -32.0, 2.0), (14.0, 30.0, 30.0)),
        ("V40_Nursery_ContactAO_DouZi",   (462.0, 198.0, 2.0), (14.0, 30.0, 30.0)),
        ("V40_Nursery_ContactAO_XiaMi",   (471.0, 106.0, 2.0), (14.0, 42.0, 42.0)),
        ("V40_Nursery_ContactAO_AZhao",   (392.0, 50.0, 2.0),  (14.0, 48.0, 48.0)),
    ]
    for lbl, loc, sz in ao_specs:
        d = ACTORS.spawn_actor_from_class(ue.DecalActor, V(*loc), R(0.0, -90.0, 0.0))
        d.set_actor_label(lbl)
        d.tags = [ue.Name(lbl), ue.Name("V40_C3_ContactAO")]
        d.decal.set_decal_material(m_contact_ao)
        d.decal.set_editor_property("decal_size", V(*sz))

    require(LEVELS.save_current_level(), "Save L_Medical_Lower failed")
    require(LIB.save_directory(V40_DIR, only_if_is_dirty=False, recursive=True), f"Save directory {V40_DIR} failed")

    report["nursery"] = {
        "nursery_updated": nursery_updated,
        "pod_updated": pod_updated,
        "contact_ao_decals": len(ao_specs),
    }
    REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    ue.log(f"V40_C3_HERO_POLISH_ALL_OK -> {REPORT}")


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
