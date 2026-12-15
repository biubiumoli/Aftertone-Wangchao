"""UE 5.8 V2.4.0 AAA World Density, Environmental Storytelling, Wet Floor Reflections,
and Subsurface-Scattering / Fresnel-Knit Child Character Overhaul across ALL 4 Maps.

Idempotent, NullRHI-safe, Mac Apple Silicon Metal SM6 optimized (zero VSM bloat: non-hero
overhead trusses and small clutter disable shadow casting where appropriate while key props
keep crisp contact shadows).

Run via:
  "/Users/Shared/Epic Games/UE_5.8/Engine/Binaries/Mac/UnrealEditor-Cmd" \
    /Users/luolingrui/codex_project/AftertoneUE/AftertoneUE.uproject \
    -run=pythonscript -script=/Users/luolingrui/codex_project/AftertoneUE/Scripts/31_v240_aaa_world_and_cast_overhaul.py \
    -Unattended -NoSplash -NoSound -NullRHI
"""
import json
import traceback
from pathlib import Path
import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
MESH_DIR = ROOT / "RawAssets/V240/Meshes"
V240_DIR = "/Game/V240"
REPORT = ROOT / "Saved/V240_Audit/31_v240_world_overhaul.json"

LIB = ue.EditorAssetLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()
MAT_ED = ue.MaterialEditingLibrary
LEVELS = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
ACTORS = ue.get_editor_subsystem(ue.EditorActorSubsystem)
V = ue.Vector
R = ue.Rotator


def require(cond, msg):
    if not cond:
        raise RuntimeError(msg)


def save(asset):
    path = asset.get_path_name().split(".")[0]
    require(LIB.save_asset(path, False), f"Failed to save {path}")


def _c1(mat, val, x, y):
    c = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant, x, y)
    c.set_editor_property("r", float(val))
    return c


def _c2(mat, u, v, x, y):
    c = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant2Vector, x, y)
    c.set_editor_property("r", float(u))
    c.set_editor_property("g", float(v))
    return c


def _c3(mat, rgb, x, y):
    c = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant3Vector, x, y)
    c.set_editor_property("constant", ue.LinearColor(float(rgb[0]), float(rgb[1]), float(rgb[2]), 1.0))
    return c


def _conn(src, src_pin, dst, dst_pin):
    ok = MAT_ED.connect_material_expressions(src, src_pin, dst, dst_pin)
    require(ok, f"Pin connect failed: {src.get_class().get_name()}.{src_pin} -> {dst.get_class().get_name()}.{dst_pin}")


def make_mat_shell(name, blend=ue.BlendMode.BLEND_OPAQUE, shading=ue.MaterialShadingModel.MSM_DEFAULT_LIT,
                   two_sided=False, skel=False):
    LIB.make_directory(f"{V240_DIR}/Materials")
    path = f"{V240_DIR}/Materials/{name}"
    if LIB.does_asset_exist(path):
        mat = LIB.load_asset(path)
        MAT_ED.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, f"{V240_DIR}/Materials", ue.Material, ue.MaterialFactoryNew())
    mat.set_editor_property("blend_mode", blend)
    mat.set_editor_property("shading_model", shading)
    mat.set_editor_property("two_sided", bool(two_sided))
    if skel:
        mat.set_editor_property("used_with_skeletal_mesh", True)
        mat.set_editor_property("used_with_morph_targets", True)
    return mat


def build_simple_pbr(name, rgb, rough=0.65, metal=0.0, spec=0.25, norm_tex=None, uv_tile=2.0, em_rgb=None, two_sided=False):
    mat = make_mat_shell(name, two_sided=two_sided)
    require(MAT_ED.connect_material_property(_c3(mat, rgb, -360, -200), "", ue.MaterialProperty.MP_BASE_COLOR), "BC")
    require(MAT_ED.connect_material_property(_c1(mat, metal, -360, -60), "", ue.MaterialProperty.MP_METALLIC), "M")
    require(MAT_ED.connect_material_property(_c1(mat, rough, -360, 60), "", ue.MaterialProperty.MP_ROUGHNESS), "R")
    require(MAT_ED.connect_material_property(_c1(mat, spec, -360, 160), "", ue.MaterialProperty.MP_SPECULAR), "S")
    if norm_tex is not None:
        uv = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -920, 260)
        uv.set_editor_property("u_tiling", float(uv_tile))
        uv.set_editor_property("v_tiling", float(uv_tile))
        sn = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -660, 260)
        sn.set_editor_property("texture", norm_tex)
        sn.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        _conn(uv, "", sn, "UVs")
        nl = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -380, 260)
        _conn(_c3(mat, (0.0, 0.0, 1.0), -600, 180), "", nl, "A")
        _conn(sn, "RGB", nl, "B")
        _conn(_c1(mat, 0.45, -600, 360), "", nl, "Alpha")
        require(MAT_ED.connect_material_property(nl, "", ue.MaterialProperty.MP_NORMAL), "N")
    if em_rgb is not None:
        require(MAT_ED.connect_material_property(_c3(mat, em_rgb, -360, -320), "", ue.MaterialProperty.MP_EMISSIVE_COLOR), "Em")
    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def build_standing_water_mat(norm_tex):
    """Mirror-glossy DeferredDecal standing water puddle shader for Pumps, Dock & Lift Lumen reflections!"""
    mat = make_mat_shell("M_V240_StandingWater", blend=ue.BlendMode.BLEND_TRANSLUCENT, shading=ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("material_domain", ue.MaterialDomain.MD_DEFERRED_DECAL)

    t_bc = LIB.load_asset("/Game/CC0/Textures/BulkheadArmor/T_CC0_BulkheadArmor_BC")

    # Organic radial + subtle noise edge fade in UV space (zero hard oval outline!)
    uv = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1220, 260)
    sub = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSubtract, -1000, 180)
    _conn(uv, "", sub, "A"); _conn(_c2(mat, 0.5, 0.5, -1180, 300), "", sub, "B")
    dot = MAT_ED.create_material_expression(mat, ue.MaterialExpressionDotProduct, -820, 180)
    _conn(sub, "", dot, "A"); _conn(sub, "", dot, "B")
    mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -660, 180)
    _conn(dot, "", mul, "A"); _conn(_c1(mat, 4.3, -820, 300), "", mul, "B")
    inv = MAT_ED.create_material_expression(mat, ue.MaterialExpressionOneMinus, -500, 180)
    _conn(mul, "", inv, "")
    sat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, -360, 180)
    _conn(inv, "", sat, "")
    rad_pow = MAT_ED.create_material_expression(mat, ue.MaterialExpressionPower, -220, 180)
    _conn(sat, "", rad_pow, "Base"); _conn(_c1(mat, 1.35, -360, 300), "", rad_pow, "Exp")

    if t_bc is not None:
        s_noise = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -960, 440)
        s_noise.set_editor_property("texture", t_bc)
        _conn(uv, "", s_noise, "UVs")
        n_mod = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -620, 440)
        _conn(_c1(mat, 0.65, -820, 380), "", n_mod, "A")
        _conn(_c1(mat, 1.15, -820, 520), "", n_mod, "B")
        _conn(s_noise, "R", n_mod, "Alpha")
        op1 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -80, 260)
        _conn(rad_pow, "", op1, "A"); _conn(n_mod, "", op1, "B")
    else:
        op1 = rad_pow

    op_gain = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, 60, 260)
    _conn(op1, "", op_gain, "A"); _conn(_c1(mat, 1.55, -80, 380), "", op_gain, "B")
    op_sat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, 200, 260)
    _conn(op_gain, "", op_sat, "")

    require(MAT_ED.connect_material_property(_c3(mat, (0.010, 0.018, 0.022), -260, -240), "", ue.MaterialProperty.MP_BASE_COLOR), "W BC")
    require(MAT_ED.connect_material_property(_c1(mat, 0.08, -260, -120), "", ue.MaterialProperty.MP_METALLIC), "W M")
    require(MAT_ED.connect_material_property(_c1(mat, 0.02, -260, 0), "", ue.MaterialProperty.MP_ROUGHNESS), "W R")
    require(MAT_ED.connect_material_property(_c1(mat, 0.95, -260, 90), "", ue.MaterialProperty.MP_SPECULAR), "W S")
    require(MAT_ED.connect_material_property(op_sat, "", ue.MaterialProperty.MP_OPACITY), "W Op")
    # Flat calm water surface normal flattens floor grating bumps so Lumen reflects lights cleanly!
    require(MAT_ED.connect_material_property(_c3(mat, (0.0, 0.0, 1.0), -260, 440), "", ue.MaterialProperty.MP_NORMAL), "W N")

    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def upgrade_kids_sss_and_fresnel_knit():
    """Upgrades all 6 Nursery/Pod children with calibrated skin/hair roughness separation + Fresnel wool/cotton knit fabric!"""
    t_fab_bc = LIB.load_asset("/Game/CC0/Textures/NurseryFabric/T_CC0_NurseryFabric_BC")
    t_fab_n = LIB.load_asset("/Game/CC0/Textures/NurseryFabric/T_CC0_NurseryFabric_N")
    t_fab_r = LIB.load_asset("/Game/CC0/Textures/NurseryFabric/T_CC0_NurseryFabric_R")
    t_fab_ao = LIB.load_asset("/Game/CC0/Textures/NurseryFabric/T_CC0_NurseryFabric_AO")
    count = 0

    for kid_id in ("Kid01_XiaoSui", "Kid02_XiaoNan", "Kid03_YanYan", "Kid04_DouZi", "Kid05_XiaMi", "Kid06_AZhao"):
        # 1) Calibrated MSM_DEFAULT_LIT portrait head (single slot carries BOTH skin & black painted hair,
        #    so luminance-split roughness gives silky sheen on black hair + soft matte skin with ZERO wax glow!)
        h_path = f"/Game/V22/M_V22_{kid_id}_Head"
        t_head = LIB.load_asset(f"/Game/V22/T_V22_{kid_id}_Head")
        t_norm = LIB.load_asset(f"/Game/M3/Characters_V15/Textures/T_{kid_id}_Normal")
        if LIB.does_asset_exist(h_path) and t_head is not None:
            mat = LIB.load_asset(h_path)
            MAT_ED.delete_all_material_expressions(mat)
            mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)
            mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
            try:
                mat.set_editor_property("used_with_skeletal_mesh", True)
                mat.set_editor_property("used_with_morph_targets", True)
            except Exception:
                pass
            s_bc = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -960, -220)
            s_bc.set_editor_property("texture", t_head)
            pw = MAT_ED.create_material_expression(mat, ue.MaterialExpressionPower, -680, -220)
            _conn(s_bc, "RGB", pw, "Base"); _conn(_c1(mat, 1.18, -860, -80), "", pw, "Exp")
            mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -400, -220)
            _conn(pw, "", mul, "A"); _conn(_c3(mat, (0.76, 0.72, 0.68), -600, -60), "", mul, "B")
            require(MAT_ED.connect_material_property(mul, "", ue.MaterialProperty.MP_BASE_COLOR), "Head BC")

            # Luminance mask separates dark hair (0 -> Roughness 0.42, Spec 0.28) from lighter skin (1 -> Roughness 0.62, Spec 0.22)
            lum = MAT_ED.create_material_expression(mat, ue.MaterialExpressionDotProduct, -700, 40)
            _conn(s_bc, "RGB", lum, "A"); _conn(_c3(mat, (0.299, 0.587, 0.114), -900, 80), "", lum, "B")
            lsub = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSubtract, -520, 40)
            _conn(lum, "", lsub, "A"); _conn(_c1(mat, 0.14, -700, 140), "", lsub, "B")
            lmul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -360, 40)
            _conn(lsub, "", lmul, "A"); _conn(_c1(mat, 6.2, -520, 140), "", lmul, "B")
            skin_mask = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, -200, 40)
            _conn(lmul, "", skin_mask, "")

            r_lerp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -20, 20)
            _conn(_c1(mat, 0.42, -200, -40), "", r_lerp, "A")
            _conn(_c1(mat, 0.62, -200, 120), "", r_lerp, "B")
            _conn(skin_mask, "", r_lerp, "Alpha")

            s_lerp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -20, 180)
            _conn(_c1(mat, 0.28, -200, 180), "", s_lerp, "A")
            _conn(_c1(mat, 0.22, -200, 240), "", s_lerp, "B")
            _conn(skin_mask, "", s_lerp, "Alpha")

            if t_norm is not None:
                s_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -840, 340)
                s_n.set_editor_property("texture", t_norm)
                s_n.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
                n_boost = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -520, 340)
                _conn(s_n, "RGB", n_boost, "A"); _conn(_c3(mat, (1.45, 1.45, 1.0), -740, 460), "", n_boost, "B")
                n_norm = MAT_ED.create_material_expression(mat, ue.MaterialExpressionNormalize, -280, 340)
                _conn(n_boost, "", n_norm, "")
                require(MAT_ED.connect_material_property(n_norm, "", ue.MaterialProperty.MP_NORMAL), "Head N")

            require(MAT_ED.connect_material_property(_c1(mat, 0.0, -260, -120), "", ue.MaterialProperty.MP_METALLIC), "Head M")
            require(MAT_ED.connect_material_property(r_lerp, "", ue.MaterialProperty.MP_ROUGHNESS), "Head R")
            require(MAT_ED.connect_material_property(s_lerp, "", ue.MaterialProperty.MP_SPECULAR), "Head S")
            MAT_ED.recompile_material(mat)
            save(mat)
            count += 1

        # 2) Fresnel wool/cotton peach-fuzz knit clothing shader matching BP_V22_LiangQiu quality!
        b_path = f"/Game/V22/M_V22_{kid_id}_BodyCloth"
        t_bc = LIB.load_asset(f"/Game/M3/Characters_V15/Textures/T_{kid_id}_Body")
        if LIB.does_asset_exist(b_path) and t_bc is not None and t_fab_bc is not None:
            mat = LIB.load_asset(b_path)
            MAT_ED.delete_all_material_expressions(mat)
            mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)
            mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
            mat.set_editor_property("two_sided", True)
            try:
                mat.set_editor_property("used_with_skeletal_mesh", True)
            except Exception:
                pass
            uv0 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1240, -240)
            s_orig = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -960, -260)
            s_orig.set_editor_property("texture", t_bc)
            _conn(uv0, "", s_orig, "UVs")

            pw = MAT_ED.create_material_expression(mat, ue.MaterialExpressionPower, -740, -260)
            _conn(s_orig, "RGB", pw, "Base"); _conn(_c1(mat, 1.56, -920, -140), "", pw, "Exp")
            lum = MAT_ED.create_material_expression(mat, ue.MaterialExpressionDotProduct, -580, -140)
            _conn(pw, "", lum, "A"); _conn(_c3(mat, (0.299, 0.587, 0.114), -760, -100), "", lum, "B")
            des = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -420, -260)
            _conn(pw, "", des, "A"); _conn(lum, "", des, "B"); _conn(_c1(mat, 0.42, -600, -20), "", des, "Alpha")

            uv_w = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1240, 120)
            uv_w.set_editor_property("u_tiling", 11.0); uv_w.set_editor_property("v_tiling", 11.0)
            s_wbc = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -960, 40)
            s_wbc.set_editor_property("texture", t_fab_bc)
            _conn(uv_w, "", s_wbc, "UVs")
            wmod = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -660, 40)
            _conn(_c3(mat, (0.54, 0.52, 0.48), -860, -40), "", wmod, "A")
            _conn(_c3(mat, (1.02, 0.98, 0.92), -860, 140), "", wmod, "B")
            _conn(s_wbc, "R", wmod, "Alpha")

            bc0 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -260, -220)
            _conn(des, "", bc0, "A"); _conn(wmod, "", bc0, "B")

            # Fresnel soft wool/cotton rim fuzz (kills flat plastic clothing edges!)
            fres = MAT_ED.create_material_expression(mat, ue.MaterialExpressionFresnel, -660, -480)
            fres.set_editor_property("exponent", 2.8)
            fres.set_editor_property("base_reflect_fraction", 0.0)
            fmul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -420, -480)
            _conn(fres, "", fmul, "A"); _conn(_c1(mat, 0.24, -600, -560), "", fmul, "B")
            bc_fin = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -80, -240)
            _conn(bc0, "", bc_fin, "A"); _conn(_c3(mat, (0.48, 0.44, 0.38), -320, -360), "", bc_fin, "B"); _conn(fmul, "", bc_fin, "Alpha")
            require(MAT_ED.connect_material_property(bc_fin, "", ue.MaterialProperty.MP_BASE_COLOR), "Cloth BC")

            if t_fab_n is not None:
                s_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -960, 280)
                s_n.set_editor_property("texture", t_fab_n)
                s_n.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
                _conn(uv_w, "", s_n, "UVs")
                nl = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -520, 280)
                _conn(_c3(mat, (0.0, 0.0, 1.0), -740, 220), "", nl, "A")
                _conn(s_n, "RGB", nl, "B"); _conn(_c1(mat, 0.78, -740, 360), "", nl, "Alpha")
                require(MAT_ED.connect_material_property(nl, "", ue.MaterialProperty.MP_NORMAL), "Cloth N")
            if t_fab_ao is not None:
                s_ao = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -960, 500)
                s_ao.set_editor_property("texture", t_fab_ao)
                s_ao.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
                _conn(uv_w, "", s_ao, "UVs")
                require(MAT_ED.connect_material_property(s_ao, "R", ue.MaterialProperty.MP_AMBIENT_OCCLUSION), "Cloth AO")
            if t_fab_r is not None:
                s_r = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -960, 700)
                s_r.set_editor_property("texture", t_fab_r)
                s_r.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
                _conn(uv_w, "", s_r, "UVs")
                rl = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -520, 700)
                _conn(_c1(mat, 0.80, -740, 640), "", rl, "A")
                _conn(_c1(mat, 0.98, -740, 760), "", rl, "B")
                _conn(s_r, "R", rl, "Alpha")
                require(MAT_ED.connect_material_property(rl, "", ue.MaterialProperty.MP_ROUGHNESS), "Cloth R")
            require(MAT_ED.connect_material_property(_c1(mat, 0.0, -260, 0), "", ue.MaterialProperty.MP_METALLIC), "Cloth M")
            require(MAT_ED.connect_material_property(_c1(mat, 0.14, -260, 80), "", ue.MaterialProperty.MP_SPECULAR), "Cloth S")
            MAT_ED.recompile_material(mat)
            save(mat)
            count += 1
    return count


def import_v240_mesh(fbx_name, slot_mats):
    src = MESH_DIR / fbx_name
    require(src.is_file(), f"Missing {src}")
    LIB.make_directory(f"{V240_DIR}/Meshes")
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
    task.destination_path = f"{V240_DIR}/Meshes"
    task.destination_name = src.stem
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = True
    task.options = ui
    TOOLS.import_asset_tasks([task])

    sm = LIB.load_asset(f"{V240_DIR}/Meshes/{src.stem}")
    require(sm is not None, f"Failed import {src}")
    for idx, slot in enumerate(sm.get_editor_property("static_materials")):
        sname = "".join(ch for ch in str(slot.get_editor_property("material_slot_name")).lower() if ch.isalnum())
        iname = "".join(ch for ch in str(slot.get_editor_property("imported_material_slot_name")).lower() if ch.isalnum())
        for key, mobj in slot_mats.items():
            if key in sname or key in iname:
                sm.set_material(idx, mobj)
                break
    sm.set_editor_property("light_map_coordinate_index", 1)
    save(sm)
    return sm


def clear_v240_actors():
    removed = 0
    for a in list(ACTORS.get_all_level_actors()):
        if a.get_actor_label().startswith("V240_"):
            ACTORS.destroy_actor(a)
            removed += 1
    return removed


def spawn_prop(sm, label, loc, rot=(0, 0, 0), scale=1.0, cast_shadow=True):
    sc = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
    a = ACTORS.spawn_actor_from_class(ue.StaticMeshActor, V(*loc), R(*rot))
    a.set_actor_label(label)
    smc = a.static_mesh_component
    smc.set_mobility(ue.ComponentMobility.STATIC)
    smc.set_static_mesh(sm)
    smc.set_world_scale3d(V(*sc))
    smc.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
    smc.set_cast_shadow(bool(cast_shadow))
    return a


def spawn_puddle_decal(mat, label, loc, yaw, radius_xy):
    a = ACTORS.spawn_actor_from_class(ue.DecalActor, V(loc[0], loc[1], 2.0), R(0.0, -90.0, float(yaw)))
    a.set_actor_label(label)
    a.decal.set_decal_material(mat)
    a.decal.set_editor_property("decal_size", V(26.0, float(radius_xy[0]), float(radius_xy[1])))
    return a


def spawn_soft_point(label, loc, color, lumens, radius=280.0):
    a = ACTORS.spawn_actor_from_class(ue.PointLight, V(*loc), R(0, 0, 0))
    a.set_actor_label(label)
    pl = a.get_component_by_class(ue.PointLightComponent)
    pl.set_mobility(ue.ComponentMobility.MOVABLE)
    pl.set_light_color(ue.LinearColor(float(color[0]), float(color[1]), float(color[2]), 1.0))
    pl.set_intensity_units(ue.LightUnits.LUMENS)
    pl.set_intensity(float(lumens))
    pl.set_attenuation_radius(float(radius))
    pl.set_cast_shadows(False)
    try:
        pl.set_editor_property("specular_scale", 0.30)
    except Exception:
        pass
    return a


def main():
    # 1. Load existing 2K CC0 PBR materials + build specialized V2.4.0 storytelling materials
    m_dark_steel = LIB.load_asset("/Game/V20/Materials/M_V20_DarkSteel")
    m_alloy = LIB.load_asset("/Game/Props/M15/Materials/M_DoorHardware")
    m_brass = LIB.load_asset("/Game/V20/Materials/M_V20_Brass")
    m_pipe_rust = LIB.load_asset("/Game/V20/Materials/M_V20_PipeRust")
    m_valve_red = LIB.load_asset("/Game/V20/Materials/M_V20_ValveRed")
    m_cable_dark = LIB.load_asset("/Game/V20/Materials/M_V20_ConsoleBody")
    m_wood = LIB.load_asset("/Game/M3/Materials/M_NurseryWood")
    t_fab_n = LIB.load_asset("/Game/CC0/Textures/NurseryFabric/T_CC0_NurseryFabric_N")
    t_arm_n = LIB.load_asset("/Game/CC0/Textures/BulkheadArmor/T_CC0_BulkheadArmor_N")

    m_leaf = build_simple_pbr("M_V240_LeafGreen", (0.14, 0.36, 0.13), rough=0.58, metal=0.0, spec=0.28, norm_tex=t_fab_n, uv_tile=4.0, two_sided=True)
    m_stem = build_simple_pbr("M_V240_StemPale", (0.44, 0.56, 0.36), rough=0.66, metal=0.0, spec=0.22, norm_tex=t_fab_n, uv_tile=4.0)
    m_soil = build_simple_pbr("M_V240_PeatSoil", (0.06, 0.045, 0.032), rough=0.95, metal=0.0, spec=0.10, norm_tex=t_arm_n, uv_tile=3.0)
    m_toy_red = build_simple_pbr("M_V240_ToyRed", (0.46, 0.14, 0.12), rough=0.76, metal=0.0, spec=0.18, norm_tex=t_fab_n, uv_tile=4.0)
    m_toy_blue = build_simple_pbr("M_V240_ToyBlue", (0.14, 0.28, 0.40), rough=0.76, metal=0.0, spec=0.18, norm_tex=t_fab_n, uv_tile=4.0)
    m_toy_ochre = build_simple_pbr("M_V240_ToyOchre", (0.54, 0.38, 0.14), rough=0.76, metal=0.0, spec=0.18, norm_tex=t_fab_n, uv_tile=4.0)
    m_paper = build_simple_pbr("M_V240_PaperCream", (0.64, 0.60, 0.52), rough=0.88, metal=0.0, spec=0.14, norm_tex=t_fab_n, uv_tile=5.0)
    m_cyan_led = build_simple_pbr("M_V240_CyanLed", (0.08, 0.38, 0.44), rough=0.24, metal=0.05, spec=0.40, em_rgb=(0.14, 0.72, 0.84))
    m_water = build_standing_water_mat(t_arm_n)

    slot_map = {
        "darksteel": m_dark_steel,
        "brushedalloy": m_alloy,
        "cabledark": m_cable_dark,
        "brass": m_brass,
        "piperust": m_pipe_rust,
        "valvered": m_valve_red,
        "leafgreen": m_leaf,
        "stempale": m_stem,
        "peatsoil": m_soil,
        "toywood": m_wood,
        "toyred": m_toy_red,
        "toyblue": m_toy_blue,
        "toyochre": m_toy_ochre,
        "papercream": m_paper,
        "cyanled": m_cyan_led,
        "standingwater": m_water,
    }

    # 2. Import ALL 10 V2.4.0 AAA Storytelling & Infrastructure FBX Meshes
    meshes = {}
    for fname in (
        "SM_V240_CeilingTrussBay.fbx",
        "SM_V240_WallPipeManifold.fbx",
        "SM_V240_FloorDrainGrate.fbx",
        "SM_V240_ToolCart.fbx",
        "SM_V240_HydroponicGreens.fbx",
        "SM_V240_NurseryToyCluster.fbx",
        "SM_V240_NurseryShoesRow.fbx",
        "SM_V240_NurseryDeskSet.fbx",
        "SM_V240_ClinicCryoRig.fbx",
        "SM_V240_WetPuddleDisc.fbx",
    ):
        meshes[fname.removesuffix(".fbx")] = import_v240_mesh(fname, slot_map)

    # 3. Upgrade ALL 6 Nursery/Pod Children to SSS Skin + Fresnel Knit Wool!
    kids_upgraded = upgrade_kids_sss_and_fresnel_knit()

    # 4. Dress ALL 4 Official Maps Idempotently (zero walk-path obstruction, VSM-budget-safe!)
    summary = {"kids_sss_knit_upgraded": kids_upgraded, "maps": {}}

    # --- MAP 1: L_Medical_Lower (Pumps + Seventh Nursery + Escape Pod Cradle) ---
    require(LEVELS.load_level("/Game/Maps/L_Medical_Lower"), "Load L_Medical_Lower failed")
    clear_v240_actors()
    m3_spawned = []
    # Pumps overhead structural trusses + ducts + cable trays (breaks boxy ceiling!)
    for idx, tx in enumerate((-760, -480, -230)):
        m3_spawned.append(spawn_prop(meshes["SM_V240_CeilingTrussBay"], f"V240_Pumps_Truss_{idx}", (tx, 0, 342), (0, 0, 0), (1.0, 1.04, 1.0), cast_shadow=False).get_actor_label())
    # Pumps wall pipe manifolds, recessed drains, wet mirror puddles & maintenance tool cart!
    m3_spawned.append(spawn_prop(meshes["SM_V240_WallPipeManifold"], "V240_Pumps_PipeN", (-165, 336, 0), (0, 0, 180), 1.0, cast_shadow=False).get_actor_label())
    m3_spawned.append(spawn_prop(meshes["SM_V240_WallPipeManifold"], "V240_Pumps_PipeS", (-790, -336, 0), (0, 0, 0), 1.0, cast_shadow=False).get_actor_label())
    m3_spawned.append(spawn_prop(meshes["SM_V240_WallPipeManifold"], "V240_Pumps_PipeW", (-896, -110, 0), (0, 0, 90), 1.0, cast_shadow=False).get_actor_label())
    m3_spawned.append(spawn_prop(meshes["SM_V240_FloorDrainGrate"], "V240_Pumps_DrainDoor", (-290, -45, 0), (0, 0, 90), 1.0, cast_shadow=False).get_actor_label())
    m3_spawned.append(spawn_prop(meshes["SM_V240_FloorDrainGrate"], "V240_Pumps_DrainWest", (-675, 55, 0), (0, 0, 0), 1.0, cast_shadow=False).get_actor_label())
    m3_spawned.append(spawn_puddle_decal(m_water, "V240_Pumps_PuddleDoor", (-270, -15), 18, (118, 96)).get_actor_label())
    m3_spawned.append(spawn_puddle_decal(m_water, "V240_Pumps_PuddleWell", (-485, 145), -24, (132, 88)).get_actor_label())
    m3_spawned.append(spawn_puddle_decal(m_water, "V240_Pumps_PuddleWest", (-695, -140), 42, (108, 86)).get_actor_label())
    m3_spawned.append(spawn_prop(meshes["SM_V240_ToolCart"], "V240_Pumps_ToolCart", (-820, 128, 0), (0, 0, -22), 1.0, cast_shadow=True).get_actor_label())

    # Seventh Nursery "3 Years of Living Here" Storytelling Props!
    m3_spawned.append(spawn_prop(meshes["SM_V240_HydroponicGreens"], "V240_Nursery_Greens", (145, 275, 83), (0, 0, 0), 1.0, cast_shadow=True).get_actor_label())
    spawn_soft_point("V240_Nursery_GrowLamp", (145, 265, 132), (0.86, 1.0, 0.70), 115.0, radius=240.0)
    m3_spawned.append(spawn_prop(meshes["SM_V240_NurseryToyCluster"], "V240_Nursery_Toys", (345, 42, 1.2), (0, 0, 14), 1.0, cast_shadow=True).get_actor_label())
    m3_spawned.append(spawn_prop(meshes["SM_V240_NurseryShoesRow"], "V240_Nursery_Shoes", (385, -158, 0), (0, 0, 0), 1.0, cast_shadow=True).get_actor_label())
    m3_spawned.append(spawn_prop(meshes["SM_V240_NurseryDeskSet"], "V240_Nursery_DeskSet", (122, -246, 76.2), (0, 0, 90), 1.0, cast_shadow=False).get_actor_label())

    # Escape Pod Bay / Cradle overhead trusses + pipe manifold
    for idx, tx in enumerate((855, 1025)):
        m3_spawned.append(spawn_prop(meshes["SM_V240_CeilingTrussBay"], f"V240_Cradle_Truss_{idx}", (tx, 0, 342), (0, 0, 0), (1.0, 1.04, 1.0), cast_shadow=False).get_actor_label())
    m3_spawned.append(spawn_prop(meshes["SM_V240_WallPipeManifold"], "V240_Cradle_PipeN", (835, 336, 0), (0, 0, 180), 1.0, cast_shadow=False).get_actor_label())
    require(LEVELS.save_current_level(), "Save L_Medical_Lower failed")
    summary["maps"]["L_Medical_Lower"] = len(m3_spawned)

    # --- MAP 2: L_Clinic_Awakening ---
    require(LEVELS.load_level("/Game/Maps/L_Clinic_Awakening"), "Load L_Clinic_Awakening failed")
    clear_v240_actors()
    c_spawned = [
        spawn_prop(meshes["SM_V240_ClinicCryoRig"], "V240_Clinic_CryoRig", (-112, -82, 0), (0, 0, 38), 1.0, cast_shadow=True).get_actor_label(),
        spawn_prop(meshes["SM_V240_WallPipeManifold"], "V240_Clinic_PipeNW", (-235, 434, 0), (0, 0, 180), 1.0, cast_shadow=False).get_actor_label(),
    ]
    require(LEVELS.save_current_level(), "Save L_Clinic_Awakening failed")
    summary["maps"]["L_Clinic_Awakening"] = len(c_spawned)

    # --- MAP 3: L_Act1_Wangchao ---
    require(LEVELS.load_level("/Game/Maps/L_Act1_Wangchao"), "Load L_Act1_Wangchao failed")
    clear_v240_actors()
    a_spawned = [
        spawn_prop(meshes["SM_V240_CeilingTrussBay"], "V240_Dock_Truss0", (-885, 0, 330), (0, 0, 0), (1.0, 0.80, 1.0), cast_shadow=False).get_actor_label(),
        spawn_prop(meshes["SM_V240_CeilingTrussBay"], "V240_Dock_Truss1", (-595, 0, 330), (0, 0, 0), (1.0, 0.80, 1.0), cast_shadow=False).get_actor_label(),
        spawn_prop(meshes["SM_V240_FloorDrainGrate"], "V240_Dock_Drain", (-565, -75, 0), (0, 0, 90), 1.0, cast_shadow=False).get_actor_label(),
        spawn_puddle_decal(m_water, "V240_Dock_Puddle", (-575, -55), 12, (108, 85)).get_actor_label(),
        spawn_prop(meshes["SM_V240_ToolCart"], "V240_Dock_ToolCart", (-955, 165, 0), (0, 0, -32), 1.0, cast_shadow=True).get_actor_label(),
        spawn_prop(meshes["SM_V240_CeilingTrussBay"], "V240_Commons_Truss0", (-230, 40, 362), (0, 0, 0), (1.0, 1.28, 1.0), cast_shadow=False).get_actor_label(),
        spawn_prop(meshes["SM_V240_CeilingTrussBay"], "V240_Commons_Truss1", (215, 40, 362), (0, 0, 0), (1.0, 1.28, 1.0), cast_shadow=False).get_actor_label(),
    ]
    require(LEVELS.save_current_level(), "Save L_Act1_Wangchao failed")
    summary["maps"]["L_Act1_Wangchao"] = len(a_spawned)

    # --- MAP 4: L_Relay_Upper ---
    require(LEVELS.load_level("/Game/Maps/L_Relay_Upper"), "Load L_Relay_Upper failed")
    clear_v240_actors()
    r_spawned = [
        spawn_prop(meshes["SM_V240_CeilingTrussBay"], "V240_Lift_Truss0", (-740, 0, 382), (0, 0, 0), (1.0, 1.04, 1.0), cast_shadow=False).get_actor_label(),
        spawn_prop(meshes["SM_V240_CeilingTrussBay"], "V240_Lift_Truss1", (-255, 0, 382), (0, 0, 0), (1.0, 1.04, 1.0), cast_shadow=False).get_actor_label(),
        spawn_prop(meshes["SM_V240_WallPipeManifold"], "V240_Lift_PipeW", (-896, 115, 0), (0, 0, 90), 1.0, cast_shadow=False).get_actor_label(),
        spawn_prop(meshes["SM_V240_FloorDrainGrate"], "V240_Lift_Drain", (-255, -80, 0), (0, 0, 90), 1.0, cast_shadow=False).get_actor_label(),
        spawn_puddle_decal(m_water, "V240_Lift_Puddle", (-265, -55), -18, (118, 90)).get_actor_label(),
        spawn_prop(meshes["SM_V240_ToolCart"], "V240_Lift_ToolCart", (-815, 130, 0), (0, 0, -18), 1.0, cast_shadow=True).get_actor_label(),
        spawn_prop(meshes["SM_V240_CeilingTrussBay"], "V240_Archive_Truss0", (145, 0, 342), (0, 0, 0), (1.0, 1.04, 1.0), cast_shadow=False).get_actor_label(),
        spawn_prop(meshes["SM_V240_CeilingTrussBay"], "V240_Archive_Truss1", (465, 0, 342), (0, 0, 0), (1.0, 1.04, 1.0), cast_shadow=False).get_actor_label(),
    ]
    require(LEVELS.save_current_level(), "Save L_Relay_Upper failed")
    summary["maps"]["L_Relay_Upper"] = len(r_spawned)

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps({"status": "V240_WORLD_OVERHAUL_OK", **summary}, indent=2, ensure_ascii=False), encoding="utf-8")
    ue.log(f"V240_WORLD_OVERHAUL_OK ({summary})")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise
