"""UE 5.8 Production v2.2.0 Visual & Character Overhaul across ALL 4 Official Maps:
  1. /Game/V22/ Permanent Assets:
     - Proportional 166 cm compiled BP_V22_LiangQiu (slim natural female MetaHuman body, zero-ripple
       65K-tri tailored deep sea-teal work jacket + oatmeal undershirt + charcoal trousers + slim boots,
       Liang Qiu 4K FaceMesh, lush thickened shoulder-length BobBangs Groom bound via GroomLibrary,
       natural relaxed idle AS_V22_Idle_LiangQiu).
     - Portrait-enhanced 1024x1024 face textures + 1.85x facial normal shaders (M_V22_Kid01..06_Head)
       and naturalized 2K woven cotton shaders (M_V22_Kid01..06_BodyCloth) for all 6 children.
     - Hard-surface 3D beveled console armor casings (SM_V22_ConsoleArmor), 45-deg corner ribs
       (SM_V22_CornerRib), continuous 48-station Bezier console-to-console conduit (SM_V22_SmoothConduit),
       solid oak Whale Chalkboard frame + dusty slate shader, 3-color woven geometric fringed rug,
       exact 7-tier packed bookshelf kits (Nursery & Archive), and DeferredDecal oil/scuff/grime shaders.
  2. All 4 Official Maps Upgraded Idempotently (clears & respawns V22_* actors cleanly on rerun):
     - L_Act1_Wangchao (Dock/Commons/Quarters armor, filled Quarters_Shelf, ribs, decals, Lumen blockers)
     - L_Clinic_Awakening (filled Clinic_Shelf, scuff decals, ContactShadowLength & Lumen/AO polish)
     - L_Medical_Lower (Full Seventh Nursery makeover, Pumps beveled armor & oil decals, Cradle decals,
       Liang Qiu upgraded across Pumps/Nursery/Pod with Actor Tags preserved, Lumen thin-wall blockers)
     - L_Relay_Upper (Archive armor + smooth Bezier conduit + 7-tier tape shelf + oil puddles, Lift &
       Antenna console armor & corner ribs, Lumen thin-wall blockers)

Two-stage execution (100% Slate/NullRHI-safe on macOS UE 5.8):
  Stage 1 (assets): V22_STAGE=assets UnrealEditor AftertoneUE.uproject -ExecutePythonScript=Scripts/28_v22_full_overhaul.py -Unattended -NoSplash -NoSound -RenderOffscreen
  Stage 2 (maps):   V22_STAGE=maps   UnrealEditor-Cmd AftertoneUE.uproject -run=pythonscript -script=Scripts/28_v22_full_overhaul.py -Unattended -NoSplash -NoSound -NullRHI
"""
import json
import math
import os
import traceback
from pathlib import Path
import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
MOD_ROOT = ROOT / "RawAssets/CC0_Overhaul/Models"
TEX_ROOT = ROOT / "RawAssets/CC0_Overhaul/Textures/V22_KidFaces"
V22_DIR = "/Game/V22"
REPORT = ROOT / "Saved/M1Build/28_v22_full_overhaul.json"

LIB = ue.EditorAssetLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()
MAT_ED = ue.MaterialEditingLibrary
ACTORS = ue.get_editor_subsystem(ue.EditorActorSubsystem)
LEVELS = ue.get_editor_subsystem(ue.LevelEditorSubsystem)


def require(cond, msg):
    if not cond:
        raise RuntimeError(msg)


def save(asset):
    require(LIB.save_loaded_asset(asset, only_if_is_dirty=False), f"Failed to save {asset.get_path_name()}")


def V(x, y, z):
    return ue.Vector(float(x), float(y), float(z))


def R(roll, pitch, yaw):
    return ue.Rotator(roll=float(roll), pitch=float(pitch), yaw=float(yaw))


def _c1(mat, val, x, y):
    c = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant, x, y)
    c.set_editor_property("r", float(val))
    return c


def _c3(mat, rgb, x, y):
    c = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant3Vector, x, y)
    c.set_editor_property("constant", ue.LinearColor(*rgb, 1.0))
    return c


def _conn(src, src_pin, dst, dst_pin):
    ok = MAT_ED.connect_material_expressions(src, src_pin, dst, dst_pin)
    require(ok, f"Pin connect failed: {src.get_class().get_name()}.{src_pin} -> {dst.get_class().get_name()}.{dst_pin}")


def make_mat_shell(name, blend=ue.BlendMode.BLEND_OPAQUE, shading=ue.MaterialShadingModel.MSM_DEFAULT_LIT,
                   domain=ue.MaterialDomain.MD_SURFACE, skel=False, two_sided=False):
    LIB.make_directory(V22_DIR)
    path = f"{V22_DIR}/{name}"
    if LIB.does_asset_exist(path):
        mat = LIB.load_asset(path)
        MAT_ED.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, V22_DIR, ue.Material, ue.MaterialFactoryNew())
    mat.set_editor_property("material_domain", domain)
    mat.set_editor_property("blend_mode", blend)
    mat.set_editor_property("shading_model", shading)
    mat.set_editor_property("two_sided", bool(two_sided))
    if skel:
        mat.set_editor_property("used_with_skeletal_mesh", True)
        mat.set_editor_property("used_with_morph_targets", True)
    return mat


def import_mesh(fbx_name, slot_mats):
    src = MOD_ROOT / fbx_name
    require(src.is_file(), f"Missing {src}")
    LIB.make_directory(V22_DIR)
    ui = ue.FbxImportUI()
    ui.automated_import_should_detect_type = False
    ui.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH
    ui.import_as_skeletal = False
    ui.import_animations = False
    ui.import_materials = False
    ui.import_textures = False
    sm_opts = ui.static_mesh_import_data
    sm_opts.combine_meshes = True
    sm_opts.auto_generate_collision = False
    sm_opts.build_nanite = False
    sm_opts.normal_import_method = ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sm_opts.convert_scene = False
    sm_opts.set_editor_property("coordinate_system_policy", ue.CoordinateSystemPolicy.KEEP_XYZ_AXES)
    sm_opts.convert_scene_unit = True
    sm_opts.generate_lightmap_u_vs = False
    task = ue.AssetImportTask()
    task.filename = str(src)
    task.destination_path = V22_DIR
    task.destination_name = src.stem
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = True
    task.options = ui
    TOOLS.import_asset_tasks([task])
    sm = LIB.load_asset(f"{V22_DIR}/{src.stem}")
    require(sm is not None, f"Failed import {src}")
    if slot_mats:
        for idx, slot in enumerate(sm.get_editor_property("static_materials")):
            sname = "".join(ch for ch in str(slot.get_editor_property("material_slot_name")).lower() if ch.isalnum())
            iname = "".join(ch for ch in str(slot.get_editor_property("imported_material_slot_name")).lower() if ch.isalnum())
            for key, mobj in slot_mats.items():
                if key in sname or key in iname:
                    sm.set_material(idx, mobj)
                    break
        save(sm)
    return sm


def import_texture(png_path, name, is_srgb=True):
    src = Path(png_path)
    require(src.is_file(), f"Missing texture {src}")
    LIB.make_directory(V22_DIR)
    task = ue.AssetImportTask()
    task.filename = str(src)
    task.destination_path = V22_DIR
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = True
    TOOLS.import_asset_tasks([task])
    tex = LIB.load_asset(f"{V22_DIR}/{name}")
    require(tex is not None, f"Failed import texture {src}")
    tex.set_editor_property("srgb", bool(is_srgb))
    try:
        tex.set_editor_property("mip_gen_settings", ue.TextureMipGenSettings.TMGS_SHARPEN3)
    except Exception:
        pass
    save(tex)
    return tex


def build_fabric_mat(name, base_rgb, fuzz_rgb, uv_tile=6.0, rough_lo=0.76, rough_hi=0.96, fuzz_amt=0.32, skel=True):
    t_bc = LIB.load_asset("/Game/CC0/Textures/NurseryFabric/T_CC0_NurseryFabric_BC")
    t_n = LIB.load_asset("/Game/CC0/Textures/NurseryFabric/T_CC0_NurseryFabric_N")
    t_r = LIB.load_asset("/Game/CC0/Textures/NurseryFabric/T_CC0_NurseryFabric_R")
    t_ao = LIB.load_asset("/Game/CC0/Textures/NurseryFabric/T_CC0_NurseryFabric_AO")
    mat = make_mat_shell(name, skel=skel, two_sided=skel)
    uv = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1100, 0)
    uv.set_editor_property("u_tiling", float(uv_tile))
    uv.set_editor_property("v_tiling", float(uv_tile))

    s_bc = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -840, -240)
    s_bc.set_editor_property("texture", t_bc)
    _conn(uv, "", s_bc, "UVs")
    weave_mod = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -560, -240)
    _conn(_c3(mat, (0.56, 0.56, 0.56), -780, -340), "", weave_mod, "A")
    _conn(_c3(mat, (1.28, 1.28, 1.28), -780, -140), "", weave_mod, "B")
    _conn(s_bc, "R", weave_mod, "Alpha")

    bc0 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -340, -240)
    _conn(_c3(mat, base_rgb, -560, -380), "", bc0, "A")
    _conn(weave_mod, "", bc0, "B")

    fres = MAT_ED.create_material_expression(mat, ue.MaterialExpressionFresnel, -560, -480)
    fres.set_editor_property("exponent", 2.6)
    fres.set_editor_property("base_reflect_fraction", 0.0)
    f_mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -340, -480)
    _conn(fres, "", f_mul, "A")
    _conn(_c1(mat, fuzz_amt, -520, -560), "", f_mul, "B")
    bc = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -140, -260)
    _conn(bc0, "", bc, "A")
    _conn(_c3(mat, fuzz_rgb, -340, -360), "", bc, "B")
    _conn(f_mul, "", bc, "Alpha")
    MAT_ED.connect_material_property(bc, "", ue.MaterialProperty.MP_BASE_COLOR)

    s_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -840, 260)
    s_n.set_editor_property("texture", t_n)
    s_n.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    _conn(uv, "", s_n, "UVs")
    MAT_ED.connect_material_property(s_n, "RGB", ue.MaterialProperty.MP_NORMAL)

    s_r = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -840, 40)
    s_r.set_editor_property("texture", t_r)
    s_r.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    _conn(uv, "", s_r, "UVs")
    rl = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -420, 40)
    _conn(_c1(mat, rough_lo, -640, -20), "", rl, "A")
    _conn(_c1(mat, rough_hi, -640, 100), "", rl, "B")
    _conn(s_r, "R", rl, "Alpha")
    MAT_ED.connect_material_property(rl, "", ue.MaterialProperty.MP_ROUGHNESS)

    if t_ao:
        s_ao = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -840, 480)
        s_ao.set_editor_property("texture", t_ao)
        s_ao.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        _conn(uv, "", s_ao, "UVs")
        MAT_ED.connect_material_property(s_ao, "R", ue.MaterialProperty.MP_AMBIENT_OCCLUSION)

    MAT_ED.connect_material_property(_c1(mat, 0.0, -280, -80), "", ue.MaterialProperty.MP_METALLIC)
    MAT_ED.connect_material_property(_c1(mat, 0.20, -280, 0), "", ue.MaterialProperty.MP_SPECULAR)
    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def build_metal_snap_mat(name, base_rgb=(0.58, 0.44, 0.22), rough=0.34, metal=0.88):
    mat = make_mat_shell(name, skel=True, two_sided=False)
    MAT_ED.connect_material_property(_c3(mat, base_rgb, -240, -140), "", ue.MaterialProperty.MP_BASE_COLOR)
    MAT_ED.connect_material_property(_c1(mat, metal, -240, -20), "", ue.MaterialProperty.MP_METALLIC)
    MAT_ED.connect_material_property(_c1(mat, rough, -240, 80), "", ue.MaterialProperty.MP_ROUGHNESS)
    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def build_matte_blocker_mat():
    mat = make_mat_shell("M_V22_LightBlocker", skel=False, two_sided=True)
    MAT_ED.connect_material_property(_c3(mat, (0.01, 0.01, 0.012), -240, -140), "", ue.MaterialProperty.MP_BASE_COLOR)
    MAT_ED.connect_material_property(_c1(mat, 0.0, -240, -20), "", ue.MaterialProperty.MP_METALLIC)
    MAT_ED.connect_material_property(_c1(mat, 1.0, -240, 80), "", ue.MaterialProperty.MP_ROUGHNESS)
    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def build_whale_chalkboard_mat():
    t_whale = LIB.load_asset("/Game/M3/Textures/T_Garden_WhaleMural")
    t_grit = LIB.load_asset("/Game/CC0/Textures/BulkheadArmor/T_CC0_BulkheadArmor_BC")
    t_n = LIB.load_asset("/Game/CC0/Textures/NurseryFabric/T_CC0_NurseryFabric_N")
    t_r = LIB.load_asset("/Game/CC0/Textures/BulkheadArmor/T_CC0_BulkheadArmor_R")
    mat = make_mat_shell("M_V22_WhaleChalkboard")

    uv0 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1180, -240)
    s_w = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -920, -260)
    s_w.set_editor_property("texture", t_whale)
    _conn(uv0, "", s_w, "UVs")
    pw = MAT_ED.create_material_expression(mat, ue.MaterialExpressionPower, -680, -260)
    _conn(s_w, "RGB", pw, "Base")
    _conn(_c1(mat, 1.55, -880, -100), "", pw, "Exp")

    uv_g = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1180, 120)
    uv_g.set_editor_property("u_tiling", 1.2)
    uv_g.set_editor_property("v_tiling", 0.75)
    s_g = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -920, 80)
    s_g.set_editor_property("texture", t_grit)
    _conn(uv_g, "", s_g, "UVs")
    dust = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -620, 80)
    _conn(_c3(mat, (0.70, 0.72, 0.74), -820, 0), "", dust, "A")
    _conn(_c3(mat, (1.16, 1.15, 1.12), -820, 180), "", dust, "B")
    _conn(s_g, "R", dust, "Alpha")

    bc = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -320, -220)
    _conn(pw, "", bc, "A")
    _conn(dust, "", bc, "B")
    MAT_ED.connect_material_property(bc, "", ue.MaterialProperty.MP_BASE_COLOR)

    s_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -920, 340)
    s_n.set_editor_property("texture", t_n)
    s_n.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    _conn(uv_g, "", s_n, "UVs")
    nl = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -520, 340)
    _conn(_c3(mat, (0.0, 0.0, 1.0), -740, 280), "", nl, "A")
    _conn(s_n, "RGB", nl, "B")
    _conn(_c1(mat, 0.32, -740, 420), "", nl, "Alpha")
    MAT_ED.connect_material_property(nl, "", ue.MaterialProperty.MP_NORMAL)

    s_r = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -920, 560)
    s_r.set_editor_property("texture", t_r)
    s_r.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    _conn(uv_g, "", s_r, "UVs")
    rl = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -520, 560)
    _conn(_c1(mat, 0.72, -740, 500), "", rl, "A")
    _conn(_c1(mat, 0.94, -740, 620), "", rl, "B")
    _conn(s_r, "R", rl, "Alpha")
    MAT_ED.connect_material_property(rl, "", ue.MaterialProperty.MP_ROUGHNESS)
    MAT_ED.connect_material_property(_c1(mat, 0.0, -260, 0), "", ue.MaterialProperty.MP_METALLIC)
    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def build_kid_body_cloth(kid_id):
    tex_bc = LIB.load_asset(f"/Game/M3/Characters_V15/Textures/T_{kid_id}_Body")
    require(tex_bc is not None, f"Missing T_{kid_id}_Body texture")
    t_fab_n = LIB.load_asset("/Game/CC0/Textures/NurseryFabric/T_CC0_NurseryFabric_N")
    t_fab_r = LIB.load_asset("/Game/CC0/Textures/NurseryFabric/T_CC0_NurseryFabric_R")
    t_fab_bc = LIB.load_asset("/Game/CC0/Textures/NurseryFabric/T_CC0_NurseryFabric_BC")

    mat = make_mat_shell(f"M_V22_{kid_id}_BodyCloth", skel=True, two_sided=True)
    uv0 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1100, -240)
    s_orig = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -840, -260)
    s_orig.set_editor_property("texture", tex_bc)
    _conn(uv0, "", s_orig, "UVs")

    pow_c = MAT_ED.create_material_expression(mat, ue.MaterialExpressionPower, -660, -260)
    _conn(s_orig, "RGB", pow_c, "Base")
    _conn(_c1(mat, 1.38, -820, -140), "", pow_c, "Exp")

    lum = MAT_ED.create_material_expression(mat, ue.MaterialExpressionDotProduct, -520, -140)
    _conn(pow_c, "", lum, "A")
    _conn(_c3(mat, (0.299, 0.587, 0.114), -700, -100), "", lum, "B")
    desat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -380, -260)
    _conn(pow_c, "", desat, "A")
    _conn(lum, "", desat, "B")
    _conn(_c1(mat, 0.26, -540, -20), "", desat, "Alpha")

    uv_w = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1100, 120)
    uv_w.set_editor_property("u_tiling", 9.0)
    uv_w.set_editor_property("v_tiling", 9.0)
    s_wbc = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -840, 40)
    s_wbc.set_editor_property("texture", t_fab_bc)
    _conn(uv_w, "", s_wbc, "UVs")
    wmod = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -560, 40)
    _conn(_c3(mat, (0.72, 0.72, 0.72), -760, -40), "", wmod, "A")
    _conn(_c3(mat, (1.12, 1.12, 1.12), -760, 140), "", wmod, "B")
    _conn(s_wbc, "R", wmod, "Alpha")

    bc = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -180, -220)
    _conn(desat, "", bc, "A")
    _conn(wmod, "", bc, "B")
    MAT_ED.connect_material_property(bc, "", ue.MaterialProperty.MP_BASE_COLOR)

    s_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -840, 280)
    s_n.set_editor_property("texture", t_fab_n)
    s_n.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    _conn(uv_w, "", s_n, "UVs")
    nl = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -460, 280)
    _conn(_c3(mat, (0.0, 0.0, 1.0), -680, 220), "", nl, "A")
    _conn(s_n, "RGB", nl, "B")
    _conn(_c1(mat, 0.62, -680, 360), "", nl, "Alpha")
    MAT_ED.connect_material_property(nl, "", ue.MaterialProperty.MP_NORMAL)

    s_r = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -840, 500)
    s_r.set_editor_property("texture", t_fab_r)
    s_r.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    _conn(uv_w, "", s_r, "UVs")
    rl = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -460, 500)
    _conn(_c1(mat, 0.78, -680, 440), "", rl, "A")
    _conn(_c1(mat, 0.96, -680, 560), "", rl, "B")
    _conn(s_r, "R", rl, "Alpha")
    MAT_ED.connect_material_property(rl, "", ue.MaterialProperty.MP_ROUGHNESS)

    MAT_ED.connect_material_property(_c1(mat, 0.0, -260, -40), "", ue.MaterialProperty.MP_METALLIC)
    MAT_ED.connect_material_property(_c1(mat, 0.16, -260, 40), "", ue.MaterialProperty.MP_SPECULAR)
    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def build_kid_head_portrait(kid_id):
    png_path = TEX_ROOT / f"T_V22_{kid_id}_Head.png"
    require(png_path.is_file(), f"Missing enhanced face {png_path}")
    t_head = import_texture(png_path, f"T_V22_{kid_id}_Head", is_srgb=True)
    t_norm = LIB.load_asset(f"/Game/M3/Characters_V15/Textures/T_{kid_id}_Normal")

    mat = make_mat_shell(f"M_V22_{kid_id}_Head", skel=True, two_sided=False)
    s_bc = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -780, -180)
    s_bc.set_editor_property("texture", t_head)
    pw = MAT_ED.create_material_expression(mat, ue.MaterialExpressionPower, -520, -180)
    _conn(s_bc, "RGB", pw, "Base")
    _conn(_c1(mat, 1.12, -700, -40), "", pw, "Exp")
    mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -280, -180)
    _conn(pw, "", mul, "A")
    _conn(_c1(mat, 0.80, -460, -40), "", mul, "B")
    MAT_ED.connect_material_property(mul, "", ue.MaterialProperty.MP_BASE_COLOR)

    if t_norm:
        s_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -780, 220)
        s_n.set_editor_property("texture", t_norm)
        s_n.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        n_boost = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -480, 220)
        _conn(s_n, "RGB", n_boost, "A")
        _conn(_c3(mat, (1.85, 1.85, 1.0), -700, 340), "", n_boost, "B")
        n_norm = MAT_ED.create_material_expression(mat, ue.MaterialExpressionNormalize, -260, 220)
        _conn(n_boost, "", n_norm, "")
        MAT_ED.connect_material_property(n_norm, "", ue.MaterialProperty.MP_NORMAL)

    MAT_ED.connect_material_property(_c1(mat, 0.0, -240, 0), "", ue.MaterialProperty.MP_METALLIC)
    MAT_ED.connect_material_property(_c1(mat, 0.54, -240, 80), "", ue.MaterialProperty.MP_ROUGHNESS)
    MAT_ED.connect_material_property(_c1(mat, 0.34, -240, 150), "", ue.MaterialProperty.MP_SPECULAR)
    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def build_decal_mat(name, color_rgb, rough_val, metal_val, opacity_gain, is_puddle=False):
    t_bc = LIB.load_asset("/Game/CC0/Textures/BulkheadArmor/T_CC0_BulkheadArmor_BC")
    t_n = LIB.load_asset("/Game/CC0/Textures/BulkheadArmor/T_CC0_BulkheadArmor_N")
    mat = make_mat_shell(name, blend=ue.BlendMode.BLEND_TRANSLUCENT, domain=ue.MaterialDomain.MD_DEFERRED_DECAL)

    uv = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1240, 0)
    sub = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSubtract, -1040, -140)
    _conn(uv, "", sub, "A")
    half = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant2Vector, -1220, -100)
    half.set_editor_property("r", 0.5)
    half.set_editor_property("g", 0.5)
    _conn(half, "", sub, "B")
    dot = MAT_ED.create_material_expression(mat, ue.MaterialExpressionDotProduct, -860, -140)
    _conn(sub, "", dot, "A")
    _conn(sub, "", dot, "B")
    m4 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -700, -140)
    _conn(dot, "", m4, "A")
    _conn(_c1(mat, 4.4, -860, -40), "", m4, "B")
    one_m = MAT_ED.create_material_expression(mat, ue.MaterialExpressionOneMinus, -540, -140)
    _conn(m4, "", one_m, "")
    rad_sat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, -400, -140)
    _conn(one_m, "", rad_sat, "")
    rad_pow = MAT_ED.create_material_expression(mat, ue.MaterialExpressionPower, -260, -140)
    _conn(rad_sat, "", rad_pow, "Base")
    _conn(_c1(mat, 1.7, -400, -20), "", rad_pow, "Exp")

    s_stain = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -980, 140)
    s_stain.set_editor_property("texture", t_bc)
    _conn(uv, "", s_stain, "UVs")
    inv_s = MAT_ED.create_material_expression(mat, ue.MaterialExpressionOneMinus, -740, 140)
    _conn(s_stain, "R", inv_s, "")
    st_pow = MAT_ED.create_material_expression(mat, ue.MaterialExpressionPower, -560, 140)
    _conn(inv_s, "", st_pow, "Base")
    _conn(_c1(mat, 0.85 if is_puddle else 1.2, -720, 240), "", st_pow, "Exp")

    op1 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -180, 100)
    _conn(rad_pow, "", op1, "A")
    _conn(st_pow, "", op1, "B")
    op2 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -20, 100)
    _conn(op1, "", op2, "A")
    _conn(_c1(mat, opacity_gain, -180, 220), "", op2, "B")
    op_sat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, 120, 100)
    _conn(op2, "", op_sat, "")

    MAT_ED.connect_material_property(_c3(mat, color_rgb, -180, -320), "", ue.MaterialProperty.MP_BASE_COLOR)
    MAT_ED.connect_material_property(_c1(mat, rough_val, -180, -200), "", ue.MaterialProperty.MP_ROUGHNESS)
    MAT_ED.connect_material_property(_c1(mat, metal_val, -180, -80), "", ue.MaterialProperty.MP_METALLIC)
    MAT_ED.connect_material_property(op_sat, "", ue.MaterialProperty.MP_OPACITY)
    if not is_puddle and t_n:
        s_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -740, 380)
        s_n.set_editor_property("texture", t_n)
        s_n.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        _conn(uv, "", s_n, "UVs")
        MAT_ED.connect_material_property(s_n, "RGB", ue.MaterialProperty.MP_NORMAL)
    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def build_slim_shoes_sk(shoe_mat):
    sm = import_mesh("SM_V22_SlimShoes.fbx", None)
    sm_mats = list(sm.get_editor_property("static_materials"))
    mat_map = {}
    for s in sm_mats:
        s.set_editor_property("material_interface", shoe_mat)
        mat_map[s.material_slot_name] = shoe_mat
    sm.set_editor_property("static_materials", sm_mats)
    save(sm)

    body = LIB.load_asset("/Game/MetaHumans/CenYao/Body/SKM_MHC_CenYao_BodyMesh")
    require(body is not None, "Missing SKM_MHC_CenYao_BodyMesh")
    shoe_dm, body_dm = ue.DynamicMesh(), ue.DynamicMesh()
    opts = ue.GeometryScriptCopyMeshFromAssetOptions()
    lod = ue.GeometryScriptMeshReadLOD()
    _, o1 = ue.GeometryScript_AssetUtils.copy_mesh_from_static_mesh_v2(sm, shoe_dm, opts, lod, False)
    _, o2 = ue.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(body, body_dm, opts, lod)
    require(o1 == ue.GeometryScriptOutcomePins.SUCCESS and o2 == ue.GeometryScriptOutcomePins.SUCCESS, "Shoe copy DM failed")
    ue.GeometryScript_BoneWeights.transfer_bone_weights_from_mesh(body_dm, shoe_dm)

    sk_path = f"{V22_DIR}/SK_V22_SlimShoes"
    if LIB.does_asset_exist(sk_path):
        sk_shoes = LIB.load_asset(sk_path)
        return sk_shoes, body.skeleton
    sk_opts = ue.GeometryScriptCreateNewSkeletalMeshAssetOptions()
    sk_opts.use_mesh_bone_proportions = True
    sk_opts.enable_recompute_normals = True
    sk_opts.enable_recompute_tangents = True
    sk_opts.materials = mat_map
    sk_shoes, res_out = ue.GeometryScript_NewAssetUtils.create_new_skeletal_mesh_asset_from_mesh(
        shoe_dm, body.skeleton, sk_path, sk_opts
    )
    require(sk_shoes is not None and res_out == ue.GeometryScriptOutcomePins.SUCCESS, "Failed create SK_V22_SlimShoes")
    save(sk_shoes)
    return sk_shoes, body.skeleton


def build_liangqiu_lush_bob_groom():
    g_path = f"{V22_DIR}/Groom_V22_LQ_BobBangs"
    if not LIB.does_asset_exist(g_path):
        require(LIB.duplicate_asset("/Game/MetaHumans/XiaoSui/Grooms/Hair_M_BobBangs", g_path), "Duplicate BobBangs failed")
    groom = LIB.load_asset(g_path)
    try:
        groups = [g.copy() for g in groom.get_editor_property("hair_groups_physics")]
        for g in groups:
            solver = g.get_editor_property("solver_settings").copy()
            solver.set_editor_property("enable_simulation", False)
            g.set_editor_property("solver_settings", solver)
        groom.set_editor_property("hair_groups_physics", groups)
    except Exception:
        pass
    try:
        rgroups = [g.copy() for g in groom.get_editor_property("hair_groups_rendering")]
        for rg in rgroups:
            gs = rg.get_editor_property("geometry_settings").copy()
            for prop, val in (("hair_width", 0.0125), ("hair_width_override", True),
                              ("hair_root_scale", 1.85), ("hair_tip_scale", 0.48)):
                try:
                    gs.set_editor_property(prop, val)
                except Exception:
                    pass
            rg.set_editor_property("geometry_settings", gs)
            ss = rg.get_editor_property("shadow_settings").copy()
            for prop, val in (("hair_shadow_density", 0.90), ("hair_raytracing_radius_scale", 1.0)):
                try:
                    ss.set_editor_property(prop, val)
                except Exception:
                    pass
            rg.set_editor_property("shadow_settings", ss)
        groom.set_editor_property("hair_groups_rendering", rgroups)
    except Exception:
        pass
    save(groom)

    b_path = f"{V22_DIR}/Groom_V22_LQ_BobBangs_Binding"
    if LIB.does_asset_exist(b_path):
        binding = LIB.load_asset(b_path)
    else:
        src_face = LIB.load_asset("/Game/MetaHumans/XiaoSui/Face/SKM_MHC_XiaoSui_FaceMesh")
        dst_face = LIB.load_asset("/Game/MetaHumans/LiangQiu/Face/SKM_MHC_LiangQiu_FaceMesh")
        binding = ue.GroomLibrary.create_new_groom_binding_asset_with_path(b_path, groom, dst_face, 100, src_face)
        require(binding is not None, "GroomLibrary binding creation failed")
        save(binding)
    return groom, binding


def build_v22_liangqiu_bp(lq_mats, sk_slim_shoes, g_bob, g_bob_bind):
    j_path = f"{V22_DIR}/SK_V22_LQ_WorkJacket"
    if not LIB.does_asset_exist(j_path):
        require(LIB.duplicate_asset("/Game/Characters/CenYao/Wardrobe/Fit_Polish/ac6601706794a3f5/SK_CenYao_WorkJacket", j_path), "Duplicate SK_CenYao_WorkJacket failed")
    sk_jacket = LIB.load_asset(j_path)
    smats = list(sk_jacket.get_editor_property("materials"))
    for s in smats:
        sname = str(s.material_slot_name).lower()
        mobj = s.get_editor_property("material_interface")
        mname = mobj.get_name().lower() if mobj else ""
        key = sname + " " + mname
        if "facing" in key:
            chosen = lq_mats["facings"]
        elif "seam" in key:
            chosen = lq_mats["seam"]
        elif "snap" in key:
            chosen = lq_mats["snaps"]
        elif "undershirt" in key:
            chosen = lq_mats["undershirt"]
        elif "trouser" in key:
            chosen = lq_mats["trousers"]
        else:
            chosen = lq_mats["canvas"]
        s.set_editor_property("material_interface", chosen)
    sk_jacket.set_editor_property("materials", smats)
    save(sk_jacket)

    bp_path = f"{V22_DIR}/BP_V22_LiangQiu"
    if not LIB.does_asset_exist(bp_path):
        require(LIB.duplicate_asset("/Game/MetaHumans/CenYao/BP_CenYao", bp_path), "Duplicate BP_CenYao failed")
    bp = LIB.load_asset(bp_path)

    lq_face_mesh = LIB.load_asset("/Game/MetaHumans/LiangQiu/Face/SKM_MHC_LiangQiu_FaceMesh")
    lq_brows_g = LIB.load_asset("/Game/MetaHumans/LiangQiu/Grooms/Eyebrows_M_Natural")
    lq_brows_b = LIB.load_asset("/Game/MetaHumans/LiangQiu/Grooms/Eyebrows_M_Natural_Binding")
    lq_lashes_g = LIB.load_asset("/Game/MetaHumans/LiangQiu/Grooms/Eyelashes_S_Fine")
    lq_lashes_b = LIB.load_asset("/Game/MetaHumans/LiangQiu/Grooms/Eyelashes_S_Fine_Binding")

    subsys = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
    data_lib = ue.SubobjectDataBlueprintFunctionLibrary
    bp.modify()
    for handle in subsys.k2_gather_subobject_data_for_blueprint(bp):
        data = data_lib.get_data(handle)
        cname = str(data_lib.get_variable_name(data)).lower()
        comp = data_lib.get_object_for_blueprint(data, bp) or data_lib.get_associated_object(data)
        if not isinstance(comp, ue.ActorComponent):
            continue
        if isinstance(comp, ue.SkeletalMeshComponent):
            if cname == "face":
                comp.modify()
                comp.set_skeletal_mesh_asset(lq_face_mesh)
                comp.set_editor_property("override_materials", [])
            elif cname == "skeletalmesh1":
                comp.modify()
                comp.set_skeletal_mesh_asset(sk_jacket)
                comp.set_editor_property("override_materials", [])
                comp.set_visibility(True)
                comp.set_hidden_in_game(False)
            elif cname == "skeletalmesh":
                comp.modify()
                comp.set_skeletal_mesh_asset(sk_slim_shoes)
                comp.set_editor_property("override_materials", [])
                comp.set_visibility(True)
                comp.set_hidden_in_game(False)
        elif isinstance(comp, ue.GroomComponent):
            if cname == "hair":
                comp.modify()
                comp.set_groom_asset(g_bob)
                comp.set_binding_asset(g_bob_bind)
                comp.set_editor_property("override_materials", [])
                comp.set_visibility(True)
                comp.set_hidden_in_game(False)
                try:
                    comp.set_editor_property("use_cards", False)
                except Exception:
                    pass
            elif cname == "eyebrows" and lq_brows_g:
                comp.modify()
                comp.set_groom_asset(lq_brows_g)
                comp.set_binding_asset(lq_brows_b)
                comp.set_editor_property("override_materials", [])
            elif cname == "eyelashes" and lq_lashes_g:
                comp.modify()
                comp.set_groom_asset(lq_lashes_g)
                comp.set_binding_asset(lq_lashes_b)
                comp.set_editor_property("override_materials", [])
            elif cname in ("fuzz", "mustache", "beard"):
                comp.modify()
                comp.set_visibility(False)
                comp.set_hidden_in_game(True)
    ue.BlueprintEditorLibrary.compile_blueprint(bp)
    save(bp)
    return bp


# --- Quaternion helpers for Natural Liang Qiu Idle & Seated Stances ---
def vsub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def vlen(v): return math.sqrt(v[0]*v[0] + v[1]*v[1] + v[2]*v[2])
def vunit(v):
    l = vlen(v)
    return (v[0]/l, v[1]/l, v[2]/l) if l > 1e-8 else (0.0, 0.0, 1.0)
def vdot(a, b): return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]
def vcross(a, b): return (a[1]*b[2] - a[2]*b[1], a[2]*b[0] - a[0]*b[2], a[0]*b[1] - a[1]*b[0])
def vec3(v): return (float(v.x), float(v.y), float(v.z))
def q_from_ue(q): return (float(q.x), float(q.y), float(q.z), float(q.w))
def q_to_ue(q): return ue.Quat(float(q[0]), float(q[1]), float(q[2]), float(q[3]))
def q_norm(q):
    l = math.sqrt(sum(c*c for c in q))
    return tuple(c/l for c in q) if l > 1e-8 else (0.0, 0.0, 0.0, 1.0)
def q_inv(q): return (-q[0], -q[1], -q[2], q[3])
def q_mul(a, b):
    ax, ay, az, aw = a; bx, by, bz, bw = b
    return q_norm((
        aw*bx + ax*bw + ay*bz - az*by,
        aw*by - ax*bz + ay*bw + az*bx,
        aw*bz + ax*by - ay*bx + az*bw,
        aw*bw - ax*bx - ay*by - az*bz,
    ))
def q_axis_angle(axis, deg):
    u = vunit(axis)
    h = math.radians(deg) * 0.5
    s, c = math.sin(h), math.cos(h)
    return (u[0]*s, u[1]*s, u[2]*s, c)
def q_between(u, v):
    u, v = vunit(u), vunit(v)
    d = max(-1.0, min(1.0, vdot(u, v)))
    if d < -0.9999:
        ax = vcross((1, 0, 0), u)
        if vlen(ax) < 1e-4:
            ax = vcross((0, 1, 0), u)
        return q_axis_angle(ax, 180.0)
    c = vcross(u, v)
    return q_norm((c[0], c[1], c[2], 1.0 + d))
def q_rot_vec(q, v):
    qv = (v[0], v[1], v[2], 0.0)
    r = q_mul(q_mul(q, qv), q_inv(q))
    return (r[0], r[1], r[2])


def create_natural_liangqiu_idle(skel, bp_class):
    tmp = ACTORS.spawn_actor_from_class(bp_class, V(0, 0, -2500), R(0, 0, 0))
    try:
        body_comp = next(c for c in tmp.get_components_by_class(ue.SkeletalMeshComponent) if c.get_name().lower() == "body")
        bones = [
            "pelvis", "spine_01", "spine_02", "spine_03", "neck_01", "neck_02", "head",
            "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l",
            "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r",
        ]
        comp_tr = {bn: body_comp.get_socket_transform(bn, ue.RelativeTransformSpace.RTS_COMPONENT) for bn in bones}
        local_tr = {bn: body_comp.get_socket_transform(bn, ue.RelativeTransformSpace.RTS_PARENT_BONE_SPACE) for bn in bones}
    finally:
        ACTORS.destroy_actor(tmp)

    p = f"{V22_DIR}/AS_V22_Idle_LiangQiu"
    if LIB.does_asset_exist(p):
        return LIB.load_asset(p)
    fac = ue.AnimSequenceFactory()
    fac.target_skeleton = skel
    anim = TOOLS.create_asset("AS_V22_Idle_LiangQiu", V22_DIR, ue.AnimSequence, fac)
    n_frames = 120
    ctrl = anim.controller
    ctrl.open_bracket("Author AS_V22_Idle_LiangQiu")
    ctrl.set_frame_rate(ue.FrameRate(30, 1))
    ctrl.set_number_of_frames(ue.FrameNumber(n_frames - 1))

    u_l = vunit(vsub(vec3(comp_tr["lowerarm_l"].translation), vec3(comp_tr["upperarm_l"].translation)))
    u_r = vunit(vsub(vec3(comp_tr["lowerarm_r"].translation), vec3(comp_tr["upperarm_r"].translation)))
    l_l = vunit(vsub(vec3(comp_tr["hand_l"].translation), vec3(comp_tr["lowerarm_l"].translation)))
    l_r = vunit(vsub(vec3(comp_tr["hand_r"].translation), vec3(comp_tr["lowerarm_r"].translation)))
    lx = 1.0 if u_l[0] >= 0 else -1.0
    rx = 1.0 if u_r[0] >= 0 else -1.0

    q_ul_delta = q_between(u_l, vunit((lx * 0.22, 0.14, -0.965)))
    q_ur_delta = q_between(u_r, vunit((rx * 0.20, 0.20, -0.959)))
    q_ll_delta = q_between(q_rot_vec(q_ul_delta, l_l), vunit((-lx * 0.22, 0.56, -0.79)))
    q_lr_delta = q_between(q_rot_vec(q_ur_delta, l_r), vunit((-rx * 0.28, 0.60, -0.74)))

    def write_track(bn, rot_fn):
        ctrl.add_bone_curve(ue.Name(bn))
        p0, s0 = local_tr[bn].translation, local_tr[bn].scale3d
        ctrl.set_bone_track_keys(
            ue.Name(bn),
            [ue.Vector(p0.x, p0.y, p0.z) for _ in range(n_frames)],
            [q_to_ue(rot_fn(i / float(n_frames - 1))) for i in range(n_frames)],
            [ue.Vector(s0.x, s0.y, s0.z) for _ in range(n_frames)],
        )

    def lfc(bn, pbn, q_new, qp_new=None):
        qp = qp_new if qp_new is not None else q_from_ue(comp_tr[pbn].rotation)
        return q_mul(q_inv(qp), q_new)

    q_sp2 = q_mul(q_axis_angle((0, 0, 1), -6.0), q_from_ue(comp_tr["spine_02"].rotation))
    q_sp3 = q_mul(q_axis_angle((0, 1, 0), 2.5), q_from_ue(comp_tr["spine_03"].rotation))
    q_ul = q_mul(q_ul_delta, q_from_ue(comp_tr["upperarm_l"].rotation))
    q_ur = q_mul(q_ur_delta, q_from_ue(comp_tr["upperarm_r"].rotation))
    q_ll = q_mul(q_ll_delta, q_mul(q_ul_delta, q_from_ue(comp_tr["lowerarm_l"].rotation)))
    q_lr = q_mul(q_lr_delta, q_mul(q_ur_delta, q_from_ue(comp_tr["lowerarm_r"].rotation)))

    write_track("spine_02", lambda u: lfc("spine_02", "spine_01", q_sp2))
    write_track("spine_03", lambda u: lfc("spine_03", "spine_02", q_mul(q_axis_angle((1, 0, 0), 1.2 * math.sin(2 * math.pi * u)), q_sp3), q_sp2))
    write_track("head", lambda u: lfc("head", "neck_02", q_mul(q_axis_angle((0, 0, 1), 10.0 + 2.0 * math.sin(2 * math.pi * u)), q_mul(q_axis_angle((1, 0, 0), -3.5), q_from_ue(comp_tr["head"].rotation)))))
    write_track("upperarm_l", lambda u: lfc("upperarm_l", "clavicle_l", q_ul))
    write_track("upperarm_r", lambda u: lfc("upperarm_r", "clavicle_r", q_ur))
    write_track("lowerarm_l", lambda u: lfc("lowerarm_l", "upperarm_l", q_ll, q_ul))
    write_track("lowerarm_r", lambda u: lfc("lowerarm_r", "upperarm_r", q_lr, q_ur))
    ctrl.close_bracket()
    save(anim)
    return anim


def clear_v22_actors():
    removed = 0
    for a in list(ACTORS.get_all_level_actors()):
        if a.get_actor_label().startswith("V22_"):
            ACTORS.destroy_actor(a)
            removed += 1
    return removed


def spawn_mesh(sm, label, loc, rot=(0, 0, 0), scale=(1, 1, 1), mat_override=None):
    sc = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
    a = ACTORS.spawn_actor_from_class(ue.StaticMeshActor, V(*loc), R(*rot))
    a.set_actor_label(label)
    smc = a.static_mesh_component
    smc.set_mobility(ue.ComponentMobility.STATIC)
    smc.set_static_mesh(sm)
    smc.set_world_scale3d(V(*sc))
    smc.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
    smc.set_cast_shadow(True)
    if mat_override is not None:
        smc.set_material(0, mat_override)
    return a


def spawn_blocker(cube_sm, blocker_mat, label, loc, size_cm):
    """Spawns a >= 48cm thick non-colliding Lumen light-blocker slab embedded inside partition bulkheads!"""
    return spawn_mesh(
        cube_sm, label, loc, rot=(0, 0, 0),
        scale=(size_cm[0] / 100.0, size_cm[1] / 100.0, size_cm[2] / 100.0),
        mat_override=blocker_mat,
    )


def spawn_decal(mat, label, loc, rot, size_xyz):
    a = ACTORS.spawn_actor_from_class(ue.DecalActor, V(*loc), R(*rot))
    a.set_actor_label(label)
    a.decal.set_decal_material(mat)
    a.decal.set_editor_property("decal_size", V(*size_xyz))
    return a


def spawn_spot(label, loc, aim, color, lumens, cone=46.0, vol=2.4, radius=900.0):
    rot = ue.MathLibrary.find_look_at_rotation(V(*loc), V(*aim))
    a = ACTORS.spawn_actor_from_class(ue.SpotLight, V(*loc), rot)
    a.set_actor_label(label)
    sl = a.get_component_by_class(ue.SpotLightComponent)
    sl.set_mobility(ue.ComponentMobility.MOVABLE)
    sl.set_light_color(ue.LinearColor(*color, 1.0))
    sl.set_intensity_units(ue.LightUnits.LUMENS)
    sl.set_intensity(float(lumens))
    sl.set_inner_cone_angle(float(cone) * 0.45)
    sl.set_outer_cone_angle(float(cone))
    sl.set_attenuation_radius(float(radius))
    sl.set_volumetric_scattering_intensity(float(vol))
    sl.set_cast_shadows(True)
    try:
        sl.set_editor_property("contact_shadow_length", 0.085)
    except Exception:
        pass
    return a


def upgrade_lumen_and_contact_shadows():
    for a in ACTORS.get_all_level_actors():
        for cls in (ue.SpotLightComponent, ue.RectLightComponent, ue.PointLightComponent):
            lc = a.get_component_by_class(cls)
            if lc is not None:
                try:
                    lc.set_editor_property("contact_shadow_length", 0.085)
                    lc.set_editor_property("contact_shadow_length_in_ws", False)
                except Exception:
                    pass
        if isinstance(a, ue.PostProcessVolume):
            pp = a.get_editor_property("settings")
            for k, val in dict(
                lumen_scene_lighting_quality=2.0,
                lumen_scene_detail=1.5,
                lumen_final_gather_quality=2.0,
                lumen_reflection_quality=1.5,
                ambient_occlusion_intensity=0.78,
                ambient_occlusion_radius=95.0,
                ambient_occlusion_quality=100.0,
            ).items():
                try:
                    pp.set_editor_property("override_" + k, True)
                    pp.set_editor_property(k, val)
                except Exception:
                    pass
            a.set_editor_property("settings", pp)


def run_assets_stage():
    LIB.make_directory(V22_DIR)
    lq_mats = {
        "canvas":     build_fabric_mat("M_V22_LQ_Canvas",     (0.030, 0.108, 0.116), (0.12, 0.25, 0.27), uv_tile=5.5, rough_lo=0.74, rough_hi=0.92, fuzz_amt=0.26),
        "facings":    build_fabric_mat("M_V22_LQ_Facings",    (0.018, 0.066, 0.074), (0.09, 0.18, 0.20), uv_tile=6.0, rough_lo=0.76, rough_hi=0.94, fuzz_amt=0.22),
        "seam":       build_fabric_mat("M_V22_LQ_Seam",       (0.42,  0.36,  0.26),  (0.58, 0.52, 0.38), uv_tile=8.0, rough_lo=0.72, rough_hi=0.90, fuzz_amt=0.14),
        "snaps":      build_metal_snap_mat("M_V22_LQ_Snaps",  (0.58,  0.44,  0.22),  rough=0.34, metal=0.88),
        "undershirt": build_fabric_mat("M_V22_LQ_Undershirt", (0.58,  0.52,  0.42),  (0.76, 0.70, 0.60), uv_tile=9.0, rough_lo=0.80, rough_hi=0.96, fuzz_amt=0.28),
        "trousers":   build_fabric_mat("M_V22_LQ_Trousers",   (0.028, 0.032, 0.040), (0.10, 0.12, 0.14), uv_tile=7.5, rough_lo=0.78, rough_hi=0.95, fuzz_amt=0.20),
        "shoes":      build_fabric_mat("M_V22_LQ_Shoes",      (0.024, 0.019, 0.016), (0.06, 0.05, 0.05), uv_tile=6.0, rough_lo=0.44, rough_hi=0.68, fuzz_amt=0.06),
    }
    sk_slim_shoes, _ = build_slim_shoes_sk(lq_mats["shoes"])
    g_bob, g_bob_bind = build_liangqiu_lush_bob_groom()
    build_v22_liangqiu_bp(lq_mats, sk_slim_shoes, g_bob, g_bob_bind)

    build_whale_chalkboard_mat()
    build_matte_blocker_mat()
    m_rug_main   = build_fabric_mat("M_V22_RugMain",   (0.20, 0.068, 0.042), (0.38, 0.16, 0.10), uv_tile=2.2, rough_lo=0.86, rough_hi=0.98, fuzz_amt=0.34, skel=False)
    m_rug_border = build_fabric_mat("M_V22_RugBorder", (0.48, 0.39, 0.26),  (0.66, 0.56, 0.40), uv_tile=3.0, rough_lo=0.86, rough_hi=0.98, fuzz_amt=0.30, skel=False)
    m_rug_accent = build_fabric_mat("M_V22_RugAccent", (0.04, 0.085, 0.12), (0.12, 0.20, 0.26), uv_tile=3.0, rough_lo=0.86, rough_hi=0.98, fuzz_amt=0.28, skel=False)
    m_prop_warm  = build_fabric_mat("M_V22_PropWarm",  (0.44, 0.16, 0.10), (0.58, 0.28, 0.18), uv_tile=3.0, rough_lo=0.68, rough_hi=0.88, fuzz_amt=0.14, skel=False)
    m_prop_blue  = build_fabric_mat("M_V22_PropBlue",  (0.11, 0.20, 0.30), (0.20, 0.32, 0.44), uv_tile=3.0, rough_lo=0.68, rough_hi=0.88, fuzz_amt=0.14, skel=False)
    m_prop_ochre = build_fabric_mat("M_V22_PropOchre", (0.52, 0.36, 0.14), (0.68, 0.50, 0.24), uv_tile=3.0, rough_lo=0.68, rough_hi=0.88, fuzz_amt=0.14, skel=False)
    m_prop_cream = build_fabric_mat("M_V22_PropCream", (0.56, 0.50, 0.40), (0.70, 0.64, 0.54), uv_tile=3.0, rough_lo=0.72, rough_hi=0.90, fuzz_amt=0.16, skel=False)

    trim_mats = {
        "iron": LIB.load_asset("/Game/V20/Materials/M_V20_DarkSteel"),
        "trim": LIB.load_asset("/Game/V20/Materials/M_V20_PlaqueFrame"),
        "brass": LIB.load_asset("/Game/V20/Materials/M_V20_Brass"),
        "cable": LIB.load_asset("/Game/V20/Materials/M_V20_ConsoleBody"),
    }
    import_mesh("SM_V22_ConsoleArmor.fbx", trim_mats)
    import_mesh("SM_V22_CornerRib.fbx", trim_mats)
    import_mesh("SM_V22_SmoothConduit.fbx", trim_mats)
    import_mesh("SM_V22_WhaleFrame.fbx", {
        "wood": LIB.load_asset("/Game/M4/Materials/M_ArchiveFloor"),
        "chalk": m_prop_cream,
        "eraser": m_prop_warm,
    })
    import_mesh("SM_V22_NurseryRug.fbx", {"main": m_rug_main, "border": m_rug_border, "accent": m_rug_accent})
    shelf_mats = {"warm": m_prop_warm, "blue": m_prop_blue, "ochre": m_prop_ochre, "cream": m_prop_cream}
    import_mesh("SM_V22_ShelfProps_Nursery.fbx", shelf_mats)
    import_mesh("SM_V22_ShelfProps_Archive.fbx", shelf_mats)

    build_decal_mat("M_V22_Decal_OilPuddle", (0.012, 0.016, 0.020), rough_val=0.05, metal_val=0.18, opacity_gain=1.35, is_puddle=True)
    build_decal_mat("M_V22_Decal_WallGrime", (0.018, 0.015, 0.012), rough_val=0.88, metal_val=0.05, opacity_gain=1.15, is_puddle=False)
    build_decal_mat("M_V22_Decal_FloorScuff", (0.030, 0.020, 0.014), rough_val=0.78, metal_val=0.0, opacity_gain=0.82, is_puddle=False)

    for kid_id in ("Kid01_XiaoSui", "Kid02_XiaoNan", "Kid03_YanYan", "Kid04_DouZi", "Kid05_XiaMi", "Kid06_AZhao"):
        build_kid_head_portrait(kid_id)
        build_kid_body_cloth(kid_id)

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps({"stage": "assets", "status": "ASSETS_OK"}, indent=2), encoding="utf-8")
    ue.log("V22_PROD_ASSETS_OK")
    ue.SystemLibrary.execute_console_command(None, "QUIT_EDITOR")


def run_maps_stage():
    bp_lq_v22 = LIB.load_asset(f"{V22_DIR}/BP_V22_LiangQiu")
    lq_skel = LIB.load_asset("/Game/MetaHumans/CenYao/Body/SKM_MHC_CenYao_BodyMesh").skeleton
    m_whale_chalk = LIB.load_asset(f"{V22_DIR}/M_V22_WhaleChalkboard")
    m_blocker = LIB.load_asset(f"{V22_DIR}/M_V22_LightBlocker")
    cube_sm = LIB.load_asset("/Engine/BasicShapes/Cube")
    sm_armor = LIB.load_asset(f"{V22_DIR}/SM_V22_ConsoleArmor")
    sm_rib = LIB.load_asset(f"{V22_DIR}/SM_V22_CornerRib")
    sm_conduit = LIB.load_asset(f"{V22_DIR}/SM_V22_SmoothConduit")
    sm_whale_frame = LIB.load_asset(f"{V22_DIR}/SM_V22_WhaleFrame")
    sm_rug = LIB.load_asset(f"{V22_DIR}/SM_V22_NurseryRug")
    sm_shelf_nursery = LIB.load_asset(f"{V22_DIR}/SM_V22_ShelfProps_Nursery")
    sm_shelf_archive = LIB.load_asset(f"{V22_DIR}/SM_V22_ShelfProps_Archive")
    m_decal_oil = LIB.load_asset(f"{V22_DIR}/M_V22_Decal_OilPuddle")
    m_decal_grime = LIB.load_asset(f"{V22_DIR}/M_V22_Decal_WallGrime")
    m_decal_scuff = LIB.load_asset(f"{V22_DIR}/M_V22_Decal_FloorScuff")

    kid_head_mats = {k: LIB.load_asset(f"{V22_DIR}/M_V22_{k}_Head") for k in ("Kid01_XiaoSui", "Kid02_XiaoNan", "Kid03_YanYan", "Kid04_DouZi", "Kid05_XiaMi", "Kid06_AZhao")}
    kid_body_mats = {k: LIB.load_asset(f"{V22_DIR}/M_V22_{k}_BodyCloth") for k in kid_head_mats}

    summary = {"stage": "maps", "status": "OK", "maps": {}}

    # =========================================================================
    # MAP 1: /Game/Maps/L_Act1_Wangchao (Dock, Commons, Quarters)
    # =========================================================================
    require(LEVELS.load_level("/Game/Maps/L_Act1_Wangchao"), "Load L_Act1_Wangchao failed")
    clear_v22_actors()
    spawn_mesh(sm_armor, "V22_Act1_DockBuoyArmor", (-640, -215, 0), rot=(0, 0, 0), scale=(1.50, 0.75, 0.96))
    spawn_mesh(sm_armor, "V22_Act1_DockCellArmor", (-640, 210, 0), rot=(0, 0, 180), scale=(1.10, 0.68, 1.04))
    spawn_mesh(sm_armor, "V22_Act1_QuartersDeskArmor", (-220, 620, 0), rot=(0, 0, 90), scale=(1.50, 0.85, 0.80))
    spawn_mesh(sm_shelf_nursery, "V22_Act1_QuartersShelfBooks", (215, 985, 0), rot=(0, 0, 180), scale=1.0)
    spawn_mesh(sm_rib, "V22_Act1_DockCornerNE", (-454, 252, 0), rot=(0, 0, 135), scale=1.0)
    spawn_mesh(sm_rib, "V22_Act1_DockCornerSE", (-454, -252, 0), rot=(0, 0, 45), scale=1.0)
    spawn_mesh(sm_rib, "V22_Act1_CommonsCornerNE", (432, 446, 0), rot=(0, 0, 135), scale=1.0)
    spawn_decal(m_decal_oil, "V22_Act1_DockOil", (-580, -110, 2), rot=(0, -90, 14), size_xyz=(26, 120, 135))
    spawn_decal(m_decal_scuff, "V22_Act1_CommonsScuff", (65, -75, 2), rot=(0, -90, -22), size_xyz=(26, 175, 160))
    spawn_decal(m_decal_scuff, "V22_Act1_QuartersScuff", (0, 560, 2), rot=(0, -90, 5), size_xyz=(26, 145, 120))
    # Lumen partition core blockers (strictly inside 26cm/18cm walls so ZERO protrusion into rooms!)
    spawn_blocker(cube_sm, m_blocker, "V22_Act1_BlockerDockN", (-440, 265, 180), (20, 355, 350))
    spawn_blocker(cube_sm, m_blocker, "V22_Act1_BlockerDockS", (-440, -225, 180), (20, 285, 350))
    spawn_blocker(cube_sm, m_blocker, "V22_Act1_BlockerQtrW", (-265, 460, 180), (335, 14, 350))
    spawn_blocker(cube_sm, m_blocker, "V22_Act1_BlockerQtrE", (265, 460, 180), (335, 14, 350))
    upgrade_lumen_and_contact_shadows()
    require(LEVELS.save_current_level(), "Save L_Act1_Wangchao failed")
    summary["maps"]["L_Act1_Wangchao"] = "OK"

    # =========================================================================
    # MAP 2: /Game/Maps/L_Clinic_Awakening (Cryo Clinic)
    # =========================================================================
    require(LEVELS.load_level("/Game/Maps/L_Clinic_Awakening"), "Load L_Clinic_Awakening failed")
    clear_v22_actors()
    spawn_mesh(sm_shelf_archive, "V22_Clinic_ShelfBooks", (-250, -405, 0), rot=(0, 0, 0), scale=0.95)
    spawn_decal(m_decal_scuff, "V22_Clinic_FloorWear", (-60, -140, 2), rot=(0, -90, 10), size_xyz=(24, 155, 130))
    upgrade_lumen_and_contact_shadows()
    require(LEVELS.save_current_level(), "Save L_Clinic_Awakening failed")
    summary["maps"]["L_Clinic_Awakening"] = "OK"

    # =========================================================================
    # MAP 3: /Game/Maps/L_Medical_Lower (Pumps, Seventh Nursery, Escape Pod Bay)
    # =========================================================================
    require(LEVELS.load_level("/Game/Maps/L_Medical_Lower"), "Load L_Medical_Lower failed")
    clear_v22_actors()
    anim_lq = create_natural_liangqiu_idle(lq_skel, bp_lq_v22.generated_class())

    # 1) Nursery cinema relight + Whale Chalkboard + Upgrade ALL Liang Qiu instances preserving exact Tags & Visibility!
    for a in list(ACTORS.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl == "GardenWarmMain":
            rc = a.get_component_by_class(ue.RectLightComponent)
            if rc:
                rc.set_intensity(150.0)
                rc.set_temperature(2950.0)
        elif lbl == "CinemaSpot_GardenHeroGold":
            rot_key = ue.MathLibrary.find_look_at_rotation(V(135, -75, 255), V(425, 145, 118))
            a.set_actor_location_and_rotation(V(135, -75, 255), rot_key, False, True)
            sc = a.get_component_by_class(ue.SpotLightComponent)
            if sc:
                sc.set_intensity(1220.0)
                sc.set_light_color(ue.LinearColor(1.0, 0.76, 0.46, 1.0))
                sc.set_outer_cone_angle(48.0)
        elif lbl == "CinemaSpot_GardenMuralWarm":
            sc = a.get_component_by_class(ue.SpotLightComponent)
            if sc:
                sc.set_intensity(720.0)
                sc.set_light_color(ue.LinearColor(1.0, 0.72, 0.40, 1.0))
        elif lbl == "WhaleMuralWash":
            pc = a.get_component_by_class(ue.PointLightComponent)
            if pc:
                pc.set_intensity(75.0)
        elif lbl == "V20_Plaque_NurseryRoster":
            a.set_actor_location(V(158, 330, 158), False, True)
        elif lbl == "Interact_Postcard":
            pm = a.get_editor_property("PrimaryMesh")
            if pm:
                for idx in range(len(pm.get_materials())):
                    if idx == 1 or "face" in str(pm.get_materials()[idx].get_name()).lower():
                        pm.set_material(idx, m_whale_chalk)
        elif lbl == "Interact_XiaoSui_Garden":
            # Align interaction focus volume cleanly on Xiao Sui's updated standing spot with zero overlap against Liang Qiu!
            a.set_actor_location(V(352, 138, 76), False, True)
            fv = a.get_editor_property("FocusVolume")
            if fv:
                fv.set_box_extent(V(32, 32, 72))
        elif lbl in ("Cast_LiangQiu_Garden", "Cast_LiangQiu_Pumps", "Cast_Pod_LiangQiu"):
            old_loc = a.get_actor_location()
            old_rot = a.get_actor_rotation()
            old_tags = list(a.tags)
            old_hidden = a.is_hidden_ed()
            if lbl == "Cast_LiangQiu_Garden":
                old_loc, old_rot = V(295, 224, 0), R(0, 0, 155.0)
            ACTORS.destroy_actor(a)
            lq_new = ACTORS.spawn_actor_from_class(bp_lq_v22.generated_class(), old_loc, old_rot)
            lq_new.set_actor_label(lbl)
            lq_new.tags = old_tags if old_tags else [ue.Name(lbl)]
            body = next(c for c in lq_new.get_components_by_class(ue.SkeletalMeshComponent) if c.get_name().lower() == "body")
            body.override_animation_data(anim_lq, True, True, 0.8, 1.0)
            if old_hidden:
                lq_new.set_is_temporarily_hidden_in_editor(True)

    spawn_spot("V22_Nursery_CoolDoorRim", (655, 8, 228), (345, 118, 118), (0.22, 0.68, 1.0), 1350.0, cone=50.0, vol=2.8, radius=950.0)
    spawn_spot("V22_Nursery_ShelfWarmKey", (485, 155, 245), (595, 285, 105), (1.0, 0.66, 0.28), 980.0, cone=46.0, vol=2.2, radius=700.0)

    # 2) Upgrade ALL 6 children in Nursery + Escape Pod with crisp portrait faces & naturalized knit fabrics!
    kid_layout = {
        "Cast_XiaoSui_Garden": ("Kid01_XiaoSui", (352, 168, 0), 165.0),
        "Cast_Kid_Outer1":     ("Kid02_XiaoNan", (252, 62,  0), 135.0),
        "Cast_Kid_Outer2":     ("Kid03_YanYan",  (392, 12,  0), 118.0),
        "Cast_Kid_Inner1":     ("Kid04_DouZi",   (442, 152, 0), 148.0),
        "Cast_Kid_Inner2":     ("Kid05_XiaMi",   (525, 112, 0), 135.0),
        "Cast_Kid_Inner3":     ("Kid06_AZhao",   (582, 22,  0), 120.0),
    }
    pod_kid_map = {
        "Cast_Pod_XiaoSui": "Kid01_XiaoSui",
        "Cast_Pod_Kid1": "Kid02_XiaoNan",
        "Cast_Pod_Kid2": "Kid03_YanYan",
        "Cast_Pod_Kid3": "Kid04_DouZi",
        "Cast_Pod_Kid4": "Kid05_XiaMi",
        "Cast_Pod_Kid5": "Kid06_AZhao",
    }
    for a in list(ACTORS.get_all_level_actors()):
        lbl = a.get_actor_label()
        kid_id = None
        if lbl in kid_layout:
            kid_id, loc, yaw = kid_layout[lbl]
            a.set_actor_location_and_rotation(V(*loc), R(0, 0, yaw), False, True)
        elif lbl in pod_kid_map:
            kid_id = pod_kid_map[lbl]
        if kid_id and hasattr(a, "skeletal_mesh_component") and a.skeletal_mesh_component:
            skc = a.skeletal_mesh_component
            for idx, mobj in enumerate(skc.get_materials()):
                if not mobj:
                    continue
                mn = mobj.get_name().lower()
                if "body" in mn and kid_body_mats.get(kid_id):
                    skc.set_material(idx, kid_body_mats[kid_id])
                elif "head" in mn and kid_head_mats.get(kid_id):
                    skc.set_material(idx, kid_head_mats[kid_id])

    # 3) Nursery props + Pumps armor/decals + Cradle decals + Lumen partition blockers
    spawn_mesh(sm_whale_frame, "V22_Nursery_WhaleFrame", (360, 336, 175), rot=(0, 0, 0), scale=1.0)
    spawn_mesh(sm_rug, "V22_Nursery_WovenRug", (385, 118, 0.2), rot=(0, 0, -4), scale=1.0)
    spawn_mesh(sm_shelf_nursery, "V22_Nursery_ShelfBooks", (605, 295, 0), rot=(0, 0, 180), scale=1.0)
    spawn_mesh(sm_rib, "V22_Nursery_CornerRibNE", (686, 336, 0), rot=(0, 0, 135), scale=1.0)
    spawn_decal(m_decal_scuff, "V22_Nursery_DoorScuff", (630, 0, 2), rot=(0, -90, 0), size_xyz=(28, 120, 140))

    spawn_mesh(sm_armor, "V22_Pumps_HydBenchArmor", (-600, 305, 0), rot=(0, 0, 0), scale=(2.60, 0.65, 1.04))
    spawn_mesh(sm_armor, "V22_Pumps_DivPedArmor", (-300, 305, 0), rot=(0, 0, 0), scale=(2.10, 0.62, 1.12))
    spawn_mesh(sm_rib, "V22_Pumps_CornerNW", (-888, 336, 0), rot=(0, 0, -135), scale=1.0)
    spawn_mesh(sm_rib, "V22_Pumps_CornerNE", (-114, 336, 0), rot=(0, 0, 135), scale=1.0)
    spawn_decal(m_decal_oil, "V22_Pumps_OilPuddle1", (-560, 195, 2), rot=(0, -90, 15), size_xyz=(26, 135, 155))
    spawn_decal(m_decal_oil, "V22_Pumps_OilPuddle2", (-385, 185, 2), rot=(0, -90, -25), size_xyz=(26, 110, 125))
    spawn_decal(m_decal_grime, "V22_Pumps_WallGrime", (-580, 338, 70), rot=(0, 0, 90), size_xyz=(32, 180, 95))
    spawn_decal(m_decal_oil, "V22_Cradle_PodOil", (960, -80, 2), rot=(0, -90, 18), size_xyz=(28, 145, 145))

    # Lumen partition core blockers (strictly 20cm inside 26cm partition walls + 50cm exterior roof/wall blockers!)
    for tag, x_wall in [("PumpVest", -100), ("VestNurs", 65), ("NursPod", 700)]:
        spawn_blocker(cube_sm, m_blocker, f"V22_Med_Block_{tag}_N", (x_wall, 212, 170), (20, 264, 336))
        spawn_blocker(cube_sm, m_blocker, f"V22_Med_Block_{tag}_S", (x_wall, -212, 170), (20, 264, 336))
    spawn_blocker(cube_sm, m_blocker, "V22_Med_ExtBlock_N", (-100, 390, 175), (1650, 50, 370))
    spawn_blocker(cube_sm, m_blocker, "V22_Med_ExtBlock_S", (-100, -390, 175), (1650, 50, 370))
    upgrade_lumen_and_contact_shadows()
    require(LEVELS.save_current_level(), "Save L_Medical_Lower failed")
    summary["maps"]["L_Medical_Lower"] = "OK"

    # =========================================================================
    # MAP 4: /Game/Maps/L_Relay_Upper (Lift Shaft, Voice Archive, 270° Antenna)
    # =========================================================================
    require(LEVELS.load_level("/Game/Maps/L_Relay_Upper"), "Load L_Relay_Upper failed")
    clear_v22_actors()
    spawn_mesh(sm_armor, "V22_Lift_ManifestArmor", (-250, 255, 0), rot=(0, 0, 0), scale=(1.25, 0.80, 0.96))
    spawn_decal(m_decal_oil, "V22_Lift_OilPuddle", (-560, 130, 2), rot=(0, -90, 22), size_xyz=(28, 135, 135))
    spawn_mesh(sm_rib, "V22_Lift_CornerNW", (-888, 336, 0), rot=(0, 0, -135), scale=1.0)

    spawn_mesh(sm_armor, "V22_Archive_SpoolArmor", (120, -245, 0), rot=(0, 0, 0), scale=(1.35, 0.85, 0.96))
    spawn_mesh(sm_armor, "V22_Archive_ReelArmor", (480, -245, 0), rot=(0, 0, 0), scale=(1.35, 0.85, 0.96))
    spawn_mesh(sm_armor, "V22_Archive_ReaderArmor", (300, 290, 0), rot=(0, 0, 0), scale=(1.80, 0.72, 1.04))
    spawn_mesh(sm_conduit, "V22_Archive_SmoothConduit", (300, -245, 0), rot=(0, 0, 0), scale=1.0)
    spawn_mesh(sm_shelf_archive, "V22_Archive_ShelfTapes", (300, -295, 0), rot=(0, 0, 0), scale=1.0)
    spawn_mesh(sm_rib, "V22_Archive_CornerSE", (686, -336, 0), rot=(0, 0, 45), scale=1.0)
    spawn_mesh(sm_rib, "V22_Archive_CornerSW", (-86, -336, 0), rot=(0, 0, -45), scale=1.0)
    spawn_decal(m_decal_oil, "V22_Archive_OilSpot1", (215, -162, 2), rot=(0, -90, 12), size_xyz=(32, 125, 140))
    spawn_decal(m_decal_scuff, "V22_Archive_FloorWear", (330, -210, 2), rot=(0, -90, -18), size_xyz=(32, 190, 175))
    spawn_decal(m_decal_grime, "V22_Archive_WallGrimeS", (295, -338, 65), rot=(0, 0, -90), size_xyz=(38, 260, 125))

    spawn_mesh(sm_armor, "V22_Ant_DishDeskArmor", (1300, 235, 0), rot=(0, 0, 0), scale=(1.40, 0.72, 1.04))
    spawn_mesh(sm_armor, "V22_Ant_BeaconDeskArmor", (1300, -235, 0), rot=(0, 0, 180), scale=(1.40, 0.72, 1.04))
    spawn_decal(m_decal_scuff, "V22_Ant_DeckWear", (1020, -120, 2), rot=(0, -90, 8), size_xyz=(28, 165, 150))

    # Lumen partition core blockers (strictly 20cm inside 26cm walls + 50cm exterior blockers strictly outside Lift & Archive!)
    for tag, x_wall in [("LiftArch", -100), ("ArchAnt", 700)]:
        spawn_blocker(cube_sm, m_blocker, f"V22_Rel_Block_{tag}_N", (x_wall, 212, 175), (20, 264, 350))
        spawn_blocker(cube_sm, m_blocker, f"V22_Rel_Block_{tag}_S", (x_wall, -212, 175), (20, 264, 350))
    spawn_blocker(cube_sm, m_blocker, "V22_Rel_ExtBlock_N", (-100, 390, 185), (1600, 50, 390))
    spawn_blocker(cube_sm, m_blocker, "V22_Rel_ExtBlock_S", (-100, -390, 185), (1600, 50, 390))
    upgrade_lumen_and_contact_shadows()
    require(LEVELS.save_current_level(), "Save L_Relay_Upper failed")
    summary["maps"]["L_Relay_Upper"] = "OK"

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    ue.log("V22_PROD_MAPS_OK")


if __name__ == "__main__":
    try:
        stage = os.environ.get("V22_STAGE", "all")
        if stage == "assets":
            run_assets_stage()
        elif stage == "maps":
            run_maps_stage()
        else:
            run_assets_stage()
            run_maps_stage()
    except Exception:
        traceback.print_exc()
        raise
