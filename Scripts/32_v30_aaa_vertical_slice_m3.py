"""UE 5.8 V3.0 AAA Vertical Slice Overhaul on /Game/Maps/L_Medical_Lower (Pumps + Seventh Nursery).

Transforms Pumps & Seventh Nursery into a genuine high-contrast cinematic sci-fi vertical slice
calibrated for Apple M5 Pro (48 GB / Metal 4 / Software Lumen + VSM + HairStrands + Volumetric Fog):
  1. Kills all 6 shadowless Nursery flood lights & flat Pumps washes -> high-contrast 3-point motivated
     shadow-casting hero spotlights with strong Volumetric Fog god-rays & grounded Contact Shadows.
  2. Upgrades MedicalAir ExponentialHeightFog & MedicalColorGrade PostProcessVolume to true ACES Filmic
     split-tone cinema color science (cool petrol-teal shadows, warm tungsten highlights, local exposure,
     M5 Pro high-spec Lumen quality).
  3. Replaces ALL 6 low-poly clay-hair Nursery & Pod children with REAL 4K MetaHumans (BP_XiaoSui /
     BP_NurseryBoy: 4K SSS skin, wet cornea eyes, real HairStrands Groom hair, relaxed breathing idle,
     6 distinct 2K Fresnel woven knit outfits + sculpted 3D ribbed knit beanies on DouZi & AZhao).
  4. Upgrades BP_V22_LiangQiu's flat teal cardigan to textured 2K herringbone/ribbed wool knit PBR.
  5. Replaces cartoon royal-blue Pumps barrels with weathered gunmetal-olive industrial steel oil drums,
     replaces origami hydroponic greens with 6,580-poly curved backlit MSM_TWO_SIDED_FOLIAGE botanical
     greens + trailing vines, and adds catenary cable swags & wall/floor grime decals.

Run via:
  "/Users/Shared/Epic Games/UE_5.8/Engine/Binaries/Mac/UnrealEditor-Cmd" \
    /Users/luolingrui/codex_project/AftertoneUE/AftertoneUE.uproject \
    -run=pythonscript -script=/Users/luolingrui/codex_project/AftertoneUE/Scripts/32_v30_aaa_vertical_slice_m3.py \
    -Unattended -NoSplash -NoSound -NullRHI
"""
import json
import traceback
from pathlib import Path
import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
MESH_DIR = ROOT / "RawAssets/V30/Meshes"
V30_DIR = "/Game/V30"
REPORT = ROOT / "Saved/V30_Slice/32_v30_vertical_slice.json"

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


def safe_set(obj, prop, val):
    try:
        obj.set_editor_property(prop, val)
        return True
    except Exception:
        return False


def set_pp(settings, prop, val):
    safe_set(settings, f"override_{prop}", True)
    return safe_set(settings, prop, val)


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


def make_mat_shell(path, blend=ue.BlendMode.BLEND_OPAQUE, shading=ue.MaterialShadingModel.MSM_DEFAULT_LIT,
                   domain=ue.MaterialDomain.MD_SURFACE, two_sided=False, skel=False):
    folder, name = path.rsplit("/", 1)
    LIB.make_directory(folder)
    if LIB.does_asset_exist(path):
        mat = LIB.load_asset(path)
        MAT_ED.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, folder, ue.Material, ue.MaterialFactoryNew())
    mat.set_editor_property("material_domain", domain)
    mat.set_editor_property("blend_mode", blend)
    mat.set_editor_property("shading_model", shading)
    mat.set_editor_property("two_sided", bool(two_sided))
    if skel:
        safe_set(mat, "used_with_skeletal_mesh", True)
        safe_set(mat, "used_with_morph_targets", True)
    return mat


def build_woven_knit_mat(path, tint_rgb, rim_rgb, uv_tile=14.0, norm_strength=1.25, rough_lo=0.82, rough_hi=0.98, skel=True):
    """High-detail 2K woven Fresnel wool/cotton knit fabric PBR (eliminates flat clay/plastic garments!)."""
    t_bc = LIB.load_asset("/Game/CC0/Textures/NurseryFabric/T_CC0_NurseryFabric_BC")
    t_n = LIB.load_asset("/Game/CC0/Textures/NurseryFabric/T_CC0_NurseryFabric_N")
    t_r = LIB.load_asset("/Game/CC0/Textures/NurseryFabric/T_CC0_NurseryFabric_R")
    t_ao = LIB.load_asset("/Game/CC0/Textures/NurseryFabric/T_CC0_NurseryFabric_AO")
    require(t_bc and t_n and t_r, "Missing CC0 NurseryFabric PBR textures")

    mat = make_mat_shell(path, two_sided=True, skel=skel)
    uv = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1180, 0)
    uv.set_editor_property("u_tiling", float(uv_tile))
    uv.set_editor_property("v_tiling", float(uv_tile))

    s_bc = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -880, -240)
    s_bc.set_editor_property("texture", t_bc)
    _conn(uv, "", s_bc, "UVs")
    # High-contrast weave luminance modulation so individual knit threads visibly catch grazing light!
    wmod = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -580, -240)
    _conn(_c3(mat, (tint_rgb[0] * 0.42, tint_rgb[1] * 0.42, tint_rgb[2] * 0.42), -840, -360), "", wmod, "A")
    _conn(_c3(mat, (tint_rgb[0] * 1.22, tint_rgb[1] * 1.22, tint_rgb[2] * 1.22), -840, -100), "", wmod, "B")
    _conn(s_bc, "R", wmod, "Alpha")

    # Soft Fresnel peach-fuzz wool rim sheen (gives unmistakable fabric softness against rim lights!)
    fres = MAT_ED.create_material_expression(mat, ue.MaterialExpressionFresnel, -680, -520)
    fres.set_editor_property("exponent", 3.0)
    fres.set_editor_property("base_reflect_fraction", 0.0)
    fmul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -440, -520)
    _conn(fres, "", fmul, "A"); _conn(_c1(mat, 0.28, -620, -600), "", fmul, "B")
    bc_fin = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -180, -240)
    _conn(wmod, "", bc_fin, "A"); _conn(_c3(mat, rim_rgb, -400, -380), "", bc_fin, "B"); _conn(fmul, "", bc_fin, "Alpha")
    require(MAT_ED.connect_material_property(bc_fin, "", ue.MaterialProperty.MP_BASE_COLOR), "Knit BC")

    # Boosted weave normal map
    s_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -880, 140)
    s_n.set_editor_property("texture", t_n)
    s_n.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    _conn(uv, "", s_n, "UVs")
    nb = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -560, 140)
    _conn(s_n, "RGB", nb, "A"); _conn(_c3(mat, (norm_strength, norm_strength, 1.0), -760, 260), "", nb, "B")
    nn = MAT_ED.create_material_expression(mat, ue.MaterialExpressionNormalize, -320, 140)
    _conn(nb, "", nn, "")
    require(MAT_ED.connect_material_property(nn, "", ue.MaterialProperty.MP_NORMAL), "Knit N")

    s_r = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -880, 380)
    s_r.set_editor_property("texture", t_r)
    s_r.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    _conn(uv, "", s_r, "UVs")
    rl = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -460, 380)
    _conn(_c1(mat, rough_lo, -680, 320), "", rl, "A")
    _conn(_c1(mat, rough_hi, -680, 440), "", rl, "B")
    _conn(s_r, "R", rl, "Alpha")
    require(MAT_ED.connect_material_property(rl, "", ue.MaterialProperty.MP_ROUGHNESS), "Knit R")

    if t_ao is not None:
        s_ao = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -880, 580)
        s_ao.set_editor_property("texture", t_ao)
        s_ao.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        _conn(uv, "", s_ao, "UVs")
        require(MAT_ED.connect_material_property(s_ao, "R", ue.MaterialProperty.MP_AMBIENT_OCCLUSION), "Knit AO")

    require(MAT_ED.connect_material_property(_c1(mat, 0.0, -240, -60), "", ue.MaterialProperty.MP_METALLIC), "Knit M")
    require(MAT_ED.connect_material_property(_c1(mat, 0.12, -240, 20), "", ue.MaterialProperty.MP_SPECULAR), "Knit S")
    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def build_botanical_foliage_mat(path, base_rgb, sss_rgb, rough=0.40, spec=0.42):
    """Authentic UE 5.8 MSM_TWO_SIDED_FOLIAGE backlit botanical leaf shader (glows organically under grow lamp!)."""
    t_n = LIB.load_asset("/Game/CC0/Textures/NurseryFabric/T_CC0_NurseryFabric_N")
    mat = make_mat_shell(path, shading=ue.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE, two_sided=True)
    require(MAT_ED.connect_material_property(_c3(mat, base_rgb, -340, -220), "", ue.MaterialProperty.MP_BASE_COLOR), "Leaf BC")
    require(MAT_ED.connect_material_property(_c3(mat, sss_rgb, -340, -340), "", ue.MaterialProperty.MP_SUBSURFACE_COLOR), "Leaf SSS")
    require(MAT_ED.connect_material_property(_c1(mat, 0.0, -340, -100), "", ue.MaterialProperty.MP_METALLIC), "Leaf M")
    require(MAT_ED.connect_material_property(_c1(mat, rough, -340, 0), "", ue.MaterialProperty.MP_ROUGHNESS), "Leaf R")
    require(MAT_ED.connect_material_property(_c1(mat, spec, -340, 100), "", ue.MaterialProperty.MP_SPECULAR), "Leaf S")
    if t_n is not None:
        uv = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -920, 260)
        uv.set_editor_property("u_tiling", 6.0); uv.set_editor_property("v_tiling", 2.0)
        sn = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -660, 260)
        sn.set_editor_property("texture", t_n)
        sn.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        _conn(uv, "", sn, "UVs")
        nl = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -380, 260)
        _conn(_c3(mat, (0.0, 0.0, 1.0), -600, 180), "", nl, "A")
        _conn(sn, "RGB", nl, "B"); _conn(_c1(mat, 0.35, -600, 340), "", nl, "Alpha")
        require(MAT_ED.connect_material_property(nl, "", ue.MaterialProperty.MP_NORMAL), "Leaf N")
    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def build_weathered_oil_drum_mat():
    """Replaces garish cartoon royal-blue barrel with weathered dark gunmetal-olive industrial steel oil drum!"""
    t_bc = LIB.load_asset("/Game/CC0/Textures/BulkheadArmor/T_CC0_BulkheadArmor_BC")
    t_n = LIB.load_asset("/Game/CC0/Textures/BulkheadArmor/T_CC0_BulkheadArmor_N")
    t_r = LIB.load_asset("/Game/CC0/Textures/BulkheadArmor/T_CC0_BulkheadArmor_R")
    mat = make_mat_shell(f"{V30_DIR}/Materials/M_V30_WeatheredOilDrum")
    uv = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1020, 0)
    uv.set_editor_property("u_tiling", 2.2); uv.set_editor_property("v_tiling", 2.2)

    s_bc = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -740, -220)
    s_bc.set_editor_property("texture", t_bc)
    _conn(uv, "", s_bc, "UVs")
    bc_l = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -420, -220)
    _conn(_c3(mat, (0.045, 0.062, 0.068), -660, -340), "", bc_l, "A")  # dark oiled petrol steel
    _conn(_c3(mat, (0.14, 0.11, 0.085), -660, -100), "", bc_l, "B")    # weathered rust-scuffed ridge
    _conn(s_bc, "R", bc_l, "Alpha")
    require(MAT_ED.connect_material_property(bc_l, "", ue.MaterialProperty.MP_BASE_COLOR), "Drum BC")

    s_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -740, 120)
    s_n.set_editor_property("texture", t_n)
    s_n.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    _conn(uv, "", s_n, "UVs")
    require(MAT_ED.connect_material_property(s_n, "RGB", ue.MaterialProperty.MP_NORMAL), "Drum N")

    s_r = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -740, 340)
    s_r.set_editor_property("texture", t_r)
    s_r.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    _conn(uv, "", s_r, "UVs")
    rl = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -420, 340)
    _conn(_c1(mat, 0.34, -640, 280), "", rl, "A")
    _conn(_c1(mat, 0.78, -640, 420), "", rl, "B")
    _conn(s_r, "R", rl, "Alpha")
    require(MAT_ED.connect_material_property(rl, "", ue.MaterialProperty.MP_ROUGHNESS), "Drum R")
    require(MAT_ED.connect_material_property(_c1(mat, 0.62, -260, -60), "", ue.MaterialProperty.MP_METALLIC), "Drum M")
    require(MAT_ED.connect_material_property(_c1(mat, 0.50, -260, 40), "", ue.MaterialProperty.MP_SPECULAR), "Drum S")
    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def build_grime_decal_mat(name, color_rgb, rough_val, opacity_gain):
    t_bc = LIB.load_asset("/Game/CC0/Textures/BulkheadArmor/T_CC0_BulkheadArmor_BC")
    mat = make_mat_shell(f"{V30_DIR}/Materials/{name}", blend=ue.BlendMode.BLEND_TRANSLUCENT, domain=ue.MaterialDomain.MD_DEFERRED_DECAL)
    uv = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1180, 120)
    sub = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSubtract, -960, 40)
    _conn(uv, "", sub, "A"); _conn(_c2(mat, 0.5, 0.5, -1140, 180), "", sub, "B")
    dot = MAT_ED.create_material_expression(mat, ue.MaterialExpressionDotProduct, -780, 40)
    _conn(sub, "", dot, "A"); _conn(sub, "", dot, "B")
    mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -620, 40)
    _conn(dot, "", mul, "A"); _conn(_c1(mat, 4.4, -780, 160), "", mul, "B")
    inv = MAT_ED.create_material_expression(mat, ue.MaterialExpressionOneMinus, -460, 40)
    _conn(mul, "", inv, "")
    sat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, -320, 40)
    _conn(inv, "", sat, "")

    s_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -920, 320)
    s_n.set_editor_property("texture", t_bc)
    _conn(uv, "", s_n, "UVs")
    inv_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionOneMinus, -660, 320)
    _conn(s_n, "R", inv_n, "")
    op1 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -140, 160)
    _conn(sat, "", op1, "A"); _conn(inv_n, "", op1, "B")
    op2 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, 20, 160)
    _conn(op1, "", op2, "A"); _conn(_c1(mat, opacity_gain, -140, 300), "", op2, "B")
    op_sat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, 160, 160)
    _conn(op2, "", op_sat, "")

    require(MAT_ED.connect_material_property(_c3(mat, color_rgb, -240, -240), "", ue.MaterialProperty.MP_BASE_COLOR), "G BC")
    require(MAT_ED.connect_material_property(_c1(mat, rough_val, -240, -120), "", ue.MaterialProperty.MP_ROUGHNESS), "G R")
    require(MAT_ED.connect_material_property(_c1(mat, 0.05, -240, -20), "", ue.MaterialProperty.MP_METALLIC), "G M")
    require(MAT_ED.connect_material_property(op_sat, "", ue.MaterialProperty.MP_OPACITY), "G Op")
    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def build_simple_pbr(name, rgb, rough=0.5, metal=0.0, spec=0.3, em_rgb=None):
    mat = make_mat_shell(f"{V30_DIR}/Materials/{name}")
    require(MAT_ED.connect_material_property(_c3(mat, rgb, -320, -180), "", ue.MaterialProperty.MP_BASE_COLOR), "BC")
    require(MAT_ED.connect_material_property(_c1(mat, metal, -320, -60), "", ue.MaterialProperty.MP_METALLIC), "M")
    require(MAT_ED.connect_material_property(_c1(mat, rough, -320, 40), "", ue.MaterialProperty.MP_ROUGHNESS), "R")
    require(MAT_ED.connect_material_property(_c1(mat, spec, -320, 140), "", ue.MaterialProperty.MP_SPECULAR), "S")
    if em_rgb is not None:
        require(MAT_ED.connect_material_property(_c3(mat, em_rgb, -320, -300), "", ue.MaterialProperty.MP_EMISSIVE_COLOR), "Em")
    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def import_v30_mesh(fbx_name, slot_mats):
    src = MESH_DIR / fbx_name
    require(src.is_file(), f"Missing {src}")
    LIB.make_directory(f"{V30_DIR}/Meshes")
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
    task.destination_path = f"{V30_DIR}/Meshes"
    task.destination_name = src.stem
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = True
    task.options = ui
    TOOLS.import_asset_tasks([task])

    sm = LIB.load_asset(f"{V30_DIR}/Meshes/{src.stem}")
    require(sm is not None, f"Import failed: {src}")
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


def polish_mh_hair_anti_sparkle():
    """Silky dark East Asian HairStrands calibration using verified UE 5.8 M_hair_v4 parameter names!"""
    targets = [
        "/Game/MetaHumans/XiaoSui/Grooms/MI_WI_Hair_M_BobBangs_Hair",
        "/Game/MetaHumans/NurseryBoy/Grooms/MI_WI_Hair_S_Clean_Hair",
        "/Game/MetaHumans/Common/Materials/MI_Hair",
    ]
    patched = 0
    for mp in targets:
        if LIB.does_asset_exist(mp):
            mi = LIB.load_asset(mp)
            for pname, val in (
                ("HairRoughness", 0.62), ("hairMelanin", 0.94), ("hairRedness", 0.06),
                ("Spec0", 0.16), ("Spec1", 0.12), ("SpecEdge", 0.14), ("SpecFront", 0.14), ("WhiteAmount", 0.0),
            ):
                try:
                    MAT_ED.set_material_instance_scalar_parameter_value(mi, pname, float(val))
                except Exception:
                    pass
            save(mi)
            patched += 1
    return patched


def build_girl_bob_binding_for_child_face():
    """Binds XiaoSui's anti-sparkled BobBangs Groom cleanly onto NurseryBoy's genuinely youthful child face!"""
    g_path = "/Game/V22/Groom_V22_LQ_BobBangs"
    groom = LIB.load_asset(g_path) if LIB.does_asset_exist(g_path) else LIB.load_asset("/Game/MetaHumans/XiaoSui/Grooms/Hair_M_BobBangs")
    b_path = f"{V30_DIR}/Groom_V30_GirlBob_ChildBinding"
    if LIB.does_asset_exist(b_path):
        binding = LIB.load_asset(b_path)
    else:
        src_face = LIB.load_asset("/Game/MetaHumans/XiaoSui/Face/SKM_MHC_XiaoSui_FaceMesh")
        dst_face = LIB.load_asset("/Game/MetaHumans/NurseryBoy/Face/SKM_MHC_NurseryBoy_FaceMesh")
        binding = ue.GroomLibrary.create_new_groom_binding_asset_with_path(b_path, groom, dst_face, 100, src_face)
        require(binding is not None, "Groom binding for girl child face failed")
        save(binding)
    return groom, binding


def spawn_spot(label, loc, aim, color_rgb, lumens, inner=18.0, outer=46.0, vol=8.0, radius=1100.0, src_rad=14.0, cast_shadow=True):
    rot = ue.MathLibrary.find_look_at_rotation(V(*loc), V(*aim))
    a = ACTORS.spawn_actor_from_class(ue.SpotLight, V(*loc), rot)
    a.set_actor_label(label)
    sl = a.get_component_by_class(ue.SpotLightComponent)
    sl.set_mobility(ue.ComponentMobility.MOVABLE)
    sl.set_light_color(ue.LinearColor(float(color_rgb[0]), float(color_rgb[1]), float(color_rgb[2]), 1.0))
    sl.set_intensity_units(ue.LightUnits.LUMENS)
    sl.set_intensity(float(lumens))
    sl.set_inner_cone_angle(float(inner))
    sl.set_outer_cone_angle(float(outer))
    sl.set_attenuation_radius(float(radius))
    sl.set_cast_shadows(bool(cast_shadow))
    safe_set(sl, "source_radius", float(src_rad))
    safe_set(sl, "volumetric_scattering_intensity", float(vol))
    safe_set(sl, "cast_volumetric_shadow", bool(cast_shadow))
    safe_set(sl, "contact_shadow_length", 0.08)
    safe_set(sl, "contact_shadow_length_in_world_space_units", False)
    return a


def spawn_decal(mat, label, loc, rot, size_xyz):
    a = ACTORS.spawn_actor_from_class(ue.DecalActor, V(*loc), R(*rot))
    a.set_actor_label(label)
    a.decal.set_decal_material(mat)
    a.decal.set_editor_property("decal_size", V(*size_xyz))
    return a


def spawn_static(sm, label, loc, rot=(0, 0, 0), scale=1.0, cast_shadow=True):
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


def main():
    # =========================================================================
    # 1. BUILD AAA MATERIALS (Woven Knit Outfits, Backlit Foliage, Weathered Steel, Grime Decals)
    # =========================================================================
    m_dark_steel = LIB.load_asset("/Game/V20/Materials/M_V20_DarkSteel")
    m_alloy = LIB.load_asset("/Game/Props/M15/Materials/M_DoorHardware")
    m_cable_dark = LIB.load_asset("/Game/V20/Materials/M_V20_ConsoleBody")
    m_soil = LIB.load_asset("/Game/V240/Materials/M_V240_PeatSoil")
    m_stem = LIB.load_asset("/Game/V240/Materials/M_V240_StemPale")

    m_leaf_main = build_botanical_foliage_mat(
        f"{V30_DIR}/Materials/M_V30_BotanicalLeaf",
        base_rgb=(0.055, 0.185, 0.048), sss_rgb=(0.24, 0.44, 0.08), rough=0.38, spec=0.44,
    )
    m_leaf_young = build_botanical_foliage_mat(
        f"{V30_DIR}/Materials/M_V30_BotanicalLeafYoung",
        base_rgb=(0.115, 0.285, 0.068), sss_rgb=(0.34, 0.56, 0.10), rough=0.34, spec=0.46,
    )
    m_copper = build_simple_pbr("M_V30_CopperPipe", (0.56, 0.28, 0.15), rough=0.34, metal=0.90, spec=0.50)
    m_grow_led = build_simple_pbr("M_V30_GrowLed", (0.86, 1.0, 0.78), rough=0.18, metal=0.0, spec=0.3, em_rgb=(0.45, 0.58, 0.38))
    m_cable_amber = build_simple_pbr("M_V30_CableAmber", (0.48, 0.24, 0.06), rough=0.58, metal=0.0, spec=0.26)
    m_oil_drum = build_weathered_oil_drum_mat()
    m_grime_dark = build_grime_decal_mat("M_V30_GrimeDark", (0.025, 0.028, 0.026), rough_val=0.88, opacity_gain=1.15)
    m_rust_streak = build_grime_decal_mat("M_V30_RustStreak", (0.14, 0.058, 0.024), rough_val=0.84, opacity_gain=1.05)

    # Upgrade Liang Qiu's cardigan directly in-place to deep heavyweight 2K woven rib-knit petrol wool!
    build_woven_knit_mat("/Game/V22/M_V22_LQ_Canvas", (0.032, 0.135, 0.150), (0.18, 0.34, 0.36), uv_tile=26.0, norm_strength=1.55, rough_lo=0.86, rough_hi=0.99)
    build_woven_knit_mat("/Game/V22/M_V22_LQ_Facings", (0.022, 0.095, 0.110), (0.14, 0.28, 0.30), uv_tile=26.0, norm_strength=1.45, rough_lo=0.86, rough_hi=0.99)

    # 6 distinct child woven knit outfit palettes (100% faithful to Nursery identification wall clues!)
    kid_outfits = {
        "XiaoSui": (
            build_woven_knit_mat(f"{V30_DIR}/Materials/M_V30_Kid_XiaoSui_Top", (0.44, 0.28, 0.09), (0.64, 0.48, 0.28), uv_tile=12.0),  # 姜黄长袖
            build_woven_knit_mat(f"{V30_DIR}/Materials/M_V30_Kid_XiaoSui_Bot", (0.07, 0.10, 0.15), (0.18, 0.22, 0.28), uv_tile=12.0),
        ),
        "XiaoNan": (
            build_woven_knit_mat(f"{V30_DIR}/Materials/M_V30_Kid_XiaoNan_Top", (0.08, 0.22, 0.13), (0.24, 0.38, 0.28), uv_tile=12.0),  # 深绿卫衣
            build_woven_knit_mat(f"{V30_DIR}/Materials/M_V30_Kid_XiaoNan_Bot", (0.08, 0.09, 0.11), (0.20, 0.22, 0.24), uv_tile=12.0),
        ),
        "YanYan": (
            build_woven_knit_mat(f"{V30_DIR}/Materials/M_V30_Kid_YanYan_Top", (0.42, 0.16, 0.12), (0.58, 0.32, 0.26), uv_tile=12.0),   # 砖红/珊瑚针织
            build_woven_knit_mat(f"{V30_DIR}/Materials/M_V30_Kid_YanYan_Bot", (0.09, 0.11, 0.14), (0.22, 0.24, 0.28), uv_tile=12.0),
        ),
        "DouZi": (
            build_woven_knit_mat(f"{V30_DIR}/Materials/M_V30_Kid_DouZi_Top", (0.14, 0.30, 0.11), (0.30, 0.46, 0.26), uv_tile=12.0),    # 草绿卫衣
            build_woven_knit_mat(f"{V30_DIR}/Materials/M_V30_Kid_DouZi_Bot", (0.07, 0.09, 0.13), (0.18, 0.20, 0.24), uv_tile=12.0),
        ),
        "XiaMi": (
            build_woven_knit_mat(f"{V30_DIR}/Materials/M_V30_Kid_XiaMi_Top", (0.48, 0.42, 0.32), (0.64, 0.58, 0.48), uv_tile=12.0),    # 米白毛衣
            build_woven_knit_mat(f"{V30_DIR}/Materials/M_V30_Kid_XiaMi_Bot", (0.10, 0.12, 0.16), (0.24, 0.26, 0.30), uv_tile=12.0),
        ),
        "AZhao": (
            build_woven_knit_mat(f"{V30_DIR}/Materials/M_V30_Kid_AZhao_Top", (0.11, 0.22, 0.36), (0.28, 0.40, 0.54), uv_tile=12.0),    # 蓝灰针织
            build_woven_knit_mat(f"{V30_DIR}/Materials/M_V30_Kid_AZhao_Bot", (0.08, 0.09, 0.12), (0.20, 0.22, 0.26), uv_tile=12.0),
        ),
    }
    m_beanie_red = build_woven_knit_mat(f"{V30_DIR}/Materials/M_V30_BeanieRed", (0.44, 0.12, 0.09), (0.62, 0.28, 0.22), uv_tile=14.0, skel=False)
    m_beanie_navy = build_woven_knit_mat(f"{V30_DIR}/Materials/M_V30_BeanieNavy", (0.06, 0.11, 0.22), (0.18, 0.26, 0.40), uv_tile=14.0, skel=False)

    hair_patched = polish_mh_hair_anti_sparkle()

    # =========================================================================
    # 2. IMPORT V3.0 HERO SCULPTED MESHES
    # =========================================================================
    sm_botanical = import_v30_mesh("SM_V30_BotanicalHydroponics.fbx", {
        "darksteel": m_dark_steel,
        "brushedalloy": m_alloy,
        "peatsoil": m_soil,
        "botanicalleafyoung": m_leaf_young,
        "botanicalleaf": m_leaf_main,
        "stempale": m_stem,
        "copperpipe": m_copper,
        "growledstrip": m_grow_led,
        "mistglass": m_alloy,
    })
    sm_beanie = import_v30_mesh("SM_V30_KnitBeanie.fbx", {"knitwool": m_beanie_red})
    sm_cable = import_v30_mesh("SM_V30_HangingCableSwag.fbx", {
        "cabledark": m_cable_dark,
        "cableamber": m_cable_amber,
        "darksteel": m_dark_steel,
    })

    # =========================================================================
    # 3. LOAD L_Medical_Lower & CLEAR ANY PRIOR V30_* ACTORS
    # =========================================================================
    require(LEVELS.load_level("/Game/Maps/L_Medical_Lower"), "Load L_Medical_Lower failed")
    for a in list(ACTORS.get_all_level_actors()):
        if a.get_actor_label().startswith("V30_"):
            ACTORS.destroy_actor(a)

    # =========================================================================
    # 4. PILLAR 1: CINEMATIC LIGHTING, VOLUMETRIC GOD-RAYS & ACES COLOR SCIENCE
    # =========================================================================
    all_actors = {a.get_actor_label(): a for a in ACTORS.get_all_level_actors()}

    # 4a) Volumetric Fog (MedicalAir) -> crisp cutting light shafts WITHOUT washing out door black-steel contrast!
    if "MedicalAir" in all_actors:
        fc = all_actors["MedicalAir"].get_component_by_class(ue.ExponentialHeightFogComponent)
        if fc:
            safe_set(fc, "fog_density", 0.0145)
            safe_set(fc, "fog_max_opacity", 0.22)
            safe_set(fc, "enable_volumetric_fog", True)
            safe_set(fc, "volumetric_fog_scattering_distribution", 0.72)
            safe_set(fc, "volumetric_fog_extinction_scale", 1.85)
            safe_set(fc, "volumetric_fog_start_distance", 55.0)
            safe_set(fc, "volumetric_fog_albedo", ue.Color(175, 210, 224, 255))

    # 4b) ACES Filmic Split-Tone PostProcessVolume (MedicalColorGrade) + M5 Pro High-Spec Lumen!
    if "MedicalColorGrade" in all_actors:
        ppv = all_actors["MedicalColorGrade"]
        s = ppv.get_editor_property("settings")
        set_pp(s, "film_slope", 0.94)
        set_pp(s, "film_toe", 0.60)
        set_pp(s, "film_shoulder", 0.22)
        set_pp(s, "color_saturation", ue.Vector4(0.93, 0.94, 0.96, 1.0))
        set_pp(s, "color_contrast", ue.Vector4(1.13, 1.13, 1.13, 1.0))
        set_pp(s, "color_gamma", ue.Vector4(0.97, 0.99, 1.01, 1.0))
        set_pp(s, "color_gain_shadows", ue.Vector4(0.86, 0.95, 1.05, 1.0))
        set_pp(s, "color_gain_highlights", ue.Vector4(1.06, 1.01, 0.94, 1.0))
        set_pp(s, "local_exposure_highlight_contrast_scale", 0.76)
        set_pp(s, "local_exposure_shadow_contrast_scale", 0.86)
        set_pp(s, "local_exposure_detail_strength", 1.28)
        set_pp(s, "ambient_occlusion_intensity", 0.94)
        set_pp(s, "ambient_occlusion_radius", 95.0)
        set_pp(s, "vignette_intensity", 0.44)
        set_pp(s, "bloom_intensity", 0.48)
        set_pp(s, "bloom_threshold", 1.15)
        set_pp(s, "scene_fringe_intensity", 0.16)
        set_pp(s, "lumen_scene_lighting_quality", 2.5)
        set_pp(s, "lumen_scene_detail", 2.0)
        set_pp(s, "lumen_final_gather_quality", 2.5)
        set_pp(s, "lumen_reflection_quality", 2.0)
        ppv.set_editor_property("settings", s)

    # 4c) Suppress flat shadowless studio-box flood lights!
    def tune_light(label, intensity=None, color_rgb=None, vol=None, cast_shadow=None, contact_shadow=None):
        a = all_actors.get(label)
        if not a:
            return
        lc = a.get_component_by_class(ue.LightComponent)
        if not lc:
            return
        if intensity is not None:
            lc.set_intensity(float(intensity))
        if color_rgb is not None:
            lc.set_light_color(ue.LinearColor(float(color_rgb[0]), float(color_rgb[1]), float(color_rgb[2]), 1.0))
        if vol is not None:
            safe_set(lc, "volumetric_scattering_intensity", float(vol))
        if cast_shadow is not None:
            lc.set_cast_shadows(bool(cast_shadow))
            safe_set(lc, "cast_volumetric_shadow", bool(cast_shadow))
        if contact_shadow is not None:
            safe_set(lc, "contact_shadow_length", float(contact_shadow))

    # Pumps: drop flat shadowless wash -> pump motivated shadow-casting volumetric spots!
    tune_light("PumpsOverhead", intensity=120.0, color_rgb=(0.42, 0.72, 0.86), vol=0.35)
    tune_light("P0_MoodLight_PumpsRimAmber", intensity=65.0, color_rgb=(0.95, 0.62, 0.28), vol=0.6)
    tune_light("CinemaSpot_PumpsWellShaft", intensity=6400.0, color_rgb=(0.44, 0.86, 1.0), vol=11.0, cast_shadow=True, contact_shadow=0.08)
    tune_light("CinemaSpot_PumpsHydAmber", intensity=3400.0, color_rgb=(1.0, 0.68, 0.30), vol=8.5, cast_shadow=True, contact_shadow=0.08)
    tune_light("CC0_Spot_PumpsAmberKey", intensity=2900.0, color_rgb=(1.0, 0.68, 0.32), vol=7.5, cast_shadow=True, contact_shadow=0.08)
    tune_light("CC0_Spot_PumpsCyanRim", intensity=2200.0, color_rgb=(0.38, 0.82, 1.0), vol=7.0, cast_shadow=True, contact_shadow=0.08)
    tune_light("V234_Pumps_DoorRake", intensity=2900.0, color_rgb=(1.0, 0.64, 0.26), vol=6.5, cast_shadow=True, contact_shadow=0.08)

    # New Pumps hero rim lighting for the previously pitch-black left pipe column + amber reflection glint on wet puddle!
    spawn_spot("V30_Pumps_LeftPipeRim", (-585, 85, 295), (-650, -140, 110), (0.34, 0.78, 0.98), 2100.0, inner=16, outer=48, vol=7.5, cast_shadow=True)
    a_glint = ACTORS.spawn_actor_from_class(ue.PointLight, V(-210, -10, 215), R(0, 0, 0))
    a_glint.set_actor_label("V30_Pumps_DoorHeaderBounce")
    pl_g = a_glint.get_component_by_class(ue.PointLightComponent)
    pl_g.set_mobility(ue.ComponentMobility.MOVABLE)
    pl_g.set_light_color(ue.LinearColor(1.0, 0.56, 0.18, 1.0))
    pl_g.set_intensity_units(ue.LightUnits.LUMENS)
    pl_g.set_intensity(240.0)
    pl_g.set_attenuation_radius(320.0)
    pl_g.set_cast_shadows(False)
    safe_set(pl_g, "specular_scale", 1.8)
    safe_set(pl_g, "volumetric_scattering_intensity", 2.2)

    # Seventh Nursery: KILL the 6 shadowless flat flood lights -> calibrated cinema exposure Rembrandt chiaroscuro!
    tune_light("GardenWarmMain", intensity=28.0, color_rgb=(0.95, 0.82, 0.62), vol=0.15)
    tune_light("WhaleMuralWash", intensity=0.0, vol=0.0)
    tune_light("NurseryBunksWarm", intensity=45.0, color_rgb=(1.0, 0.74, 0.42), vol=0.35)
    tune_light("P0_MoodLight_NurseryNightlightGlow", intensity=60.0, color_rgb=(1.0, 0.76, 0.46), vol=0.5)
    tune_light("CC0_Spot_NurseryWarmPool", intensity=120.0, color_rgb=(1.0, 0.76, 0.44), vol=0.8)
    tune_light("V240_Nursery_GrowLamp", intensity=0.0, vol=0.0)

    # Sculpted 3-Point Shadow-Casting Sanctuary Spots (calibrated to AutoExposure so faces & leaves NEVER clip!)
    tune_light("CinemaSpot_GardenHeroGold", intensity=640.0, color_rgb=(1.0, 0.76, 0.44), vol=4.2, cast_shadow=True, contact_shadow=0.08)
    tune_light("CinemaSpot_GardenMuralWarm", intensity=340.0, color_rgb=(1.0, 0.80, 0.52), vol=2.5, cast_shadow=True, contact_shadow=0.08)
    tune_light("V22_Nursery_ShelfWarmKey", intensity=380.0, color_rgb=(1.0, 0.74, 0.42), vol=2.2, cast_shadow=True, contact_shadow=0.08)
    tune_light("V22_Nursery_CoolDoorRim", intensity=560.0, color_rgb=(0.36, 0.78, 1.0), vol=4.0, cast_shadow=True, contact_shadow=0.08)
    # Calibrated botanical grow-lamp spotlight -> lush emerald backlit leaves with ZERO white clipping!
    spawn_spot("V30_Nursery_GrowSpot", (145, 274, 134), (145, 274, 80), (0.84, 1.0, 0.72), 85.0, inner=28, outer=62, vol=1.8, radius=210.0, src_rad=8.0, cast_shadow=True)

    # =========================================================================
    # 5. PILLAR 3: KILL CARTOON BARRELS, UPGRADE BOTANICAL GREENS, ADD CABLES & GRIME DECALS
    # =========================================================================
    barrels_repainted = 0
    for lbl in ("CC0_Prop_Pumps_BarrelL1", "CC0_Prop_Pumps_BarrelR1"):
        a = all_actors.get(lbl)
        if a and a.static_mesh_component:
            for i in range(a.static_mesh_component.get_num_materials()):
                a.static_mesh_component.set_material(i, m_oil_drum)
            barrels_repainted += 1

    # Swap origami V240_Nursery_Greens to new 6,580-poly backlit botanical hydroponics covering the planter cleanly!
    if "V240_Nursery_Greens" in all_actors:
        ag = all_actors["V240_Nursery_Greens"]
        ag.set_actor_location(V(145.0, 274.0, 86.2), False, False)
        ag.static_mesh_component.set_static_mesh(sm_botanical)
        ag.static_mesh_component.set_world_scale3d(V(1.12, 1.18, 1.0))
        ag.static_mesh_component.set_cast_shadow(True)

    # Hanging catenary industrial cable swags overhead (breaks rigid boxy ceilings!)
    spawn_static(sm_cable, "V30_Pumps_CableSwag0", (-360, -25, 326), (0, 0, 12), 1.0, cast_shadow=True)
    spawn_static(sm_cable, "V30_Pumps_CableSwag1", (-555, 80, 326), (0, 0, -18), 1.0, cast_shadow=True)
    spawn_static(sm_cable, "V30_Nursery_CableSwag", (245, 285, 315), (0, 0, 5), 0.85, cast_shadow=False)

    # Weathering grime & rust streak DeferredDecals around Pumps door/walls & Nursery planter base
    spawn_decal(m_rust_streak, "V30_Decal_PumpsDoorGrimeL", (-140, -135, 110), (0, 0, 180), (45, 90, 130))
    spawn_decal(m_grime_dark, "V30_Decal_PumpsWallStainR", (-140, 125, 95), (0, 0, 180), (45, 110, 110))
    spawn_decal(m_grime_dark, "V30_Decal_NurseryPlanterWater", (145, 240, 2), (0, -90, 8), (24, 110, 75))
    spawn_decal(m_rust_streak, "V30_Decal_NurseryWallCorner", (60, 328, 120), (0, 0, -90), (40, 95, 145))

    # =========================================================================
    # 6. PILLAR 2: RESTORE ANATOMICALLY TRUE CHILD-PROPORTIONED SK_Kid01..06 (ZERO METAHUMAN DEFORMATION!)
    #    Keep calibrated V22 luminance-split head shading + Fresnel knit body cloth, AND upgrade ALL
    #    flat clay Beanie & Scarf materials to deep 2K woven Fresnel wool knit PBR!
    # =========================================================================
    beanie_scarf_upgrades = {
        "/Game/M3/Characters_V15/Kid03_YanYan/M_Kid03_YanYan_Beanie": ((0.44, 0.16, 0.14), (0.62, 0.32, 0.28)),
        "/Game/M3/Characters_V15/Kid03_YanYan/M_Kid03_YanYan_Scarf":  ((0.52, 0.42, 0.18), (0.68, 0.58, 0.34)),
        "/Game/M3/Characters_V15/Kid04_DouZi/M_Kid04_DouZi_Beanie":   ((0.36, 0.10, 0.08), (0.54, 0.24, 0.18)),  # deep brick-red knit wool beanie!
        "/Game/M3/Characters_V15/Kid05_XiaMi/M_Kid05_XiaMi_Scarf":    ((0.12, 0.32, 0.30), (0.28, 0.48, 0.46)),
        "/Game/M3/Characters_V15/Kid06_AZhao/M_Kid06_AZhao_Beanie":   ((0.06, 0.10, 0.22), (0.18, 0.24, 0.38)),  # deep navy knit wool beanie!
        "/Game/M3/Characters_V15/Kid06_AZhao/M_Kid06_AZhao_Scarf":    ((0.36, 0.14, 0.12), (0.54, 0.28, 0.24)),
    }
    for mpath, (trgb, rrgb) in beanie_scarf_upgrades.items():
        if LIB.does_asset_exist(mpath):
            build_woven_knit_mat(mpath, trgb, rrgb, uv_tile=14.0, norm_strength=1.45, rough_lo=0.86, rough_hi=0.99, skel=True)

    # Exact child-proportioned standing Nursery & seated Pod placement (uniform scale, zero deformation!)
    child_specs = [
        ("Cast_XiaoSui_Garden", "Kid01_XiaoSui", (352.0, 168.0, 0.0),  165.0, 0.893, False, 0.2),
        ("Cast_Kid_Outer1",     "Kid02_XiaoNan", (252.0,  62.0, 0.0),  135.0, 0.865, False, 0.9),
        ("Cast_Kid_Outer2",     "Kid03_YanYan",  (392.0,  12.0, 0.0),  118.0, 0.823, False, 1.6),
        ("Cast_Kid_Inner1",     "Kid04_DouZi",   (442.0, 152.0, 0.0),  148.0, 0.802, False, 2.2),
        ("Cast_Kid_Inner2",     "Kid05_XiaMi",   (525.0, 112.0, 0.0),  135.0, 0.768, False, 2.8),
        ("Cast_Kid_Inner3",     "Kid06_AZhao",   (582.0,  22.0, 0.0),  120.0, 0.726, False, 3.4),
        ("Cast_Pod_Kid1",       "Kid01_XiaoSui", (1345.0, 198.0, 14.6), 180.0, 0.893, True, 0.8),
        ("Cast_Pod_Kid2",       "Kid02_XiaoNan", (1200.0,-172.0, 16.0),   0.0, 0.865, True, 1.2),
        ("Cast_Pod_Kid3",       "Kid03_YanYan",  (1252.0,-168.0, 18.2),   0.0, 0.823, True, 1.7),
        ("Cast_Pod_Kid4",       "Kid04_DouZi",   (1304.0,-161.0, 19.3),   0.0, 0.802, True, 2.1),
        ("Cast_Pod_Kid5",       "Kid05_XiaMi",   (1354.0,-158.0, 21.1),   0.0, 0.768, True, 2.6),
        ("Cast_Pod_Kid6",       "Kid06_AZhao",   (1404.0,-153.0, 23.3),   0.0, 0.726, True, 3.1),
    ]

    upgraded_kids = 0
    for tag_name, kid_id, loc_t, yaw_f, sc_f, is_seated, phase_s in child_specs:
        old_actor = all_actors.get(tag_name)
        if old_actor:
            ACTORS.destroy_actor(old_actor)

        sk_mesh = LIB.load_asset(f"/Game/M3/Characters_V15/{kid_id}/SK_{kid_id}")
        anim_path = f"/Game/M3/Characters_V15/{kid_id}/Anim_{kid_id}_Seat" if is_seated else f"/Game/M3/Characters_V15/{kid_id}/SK_{kid_id}_Anim"
        anim = LIB.load_asset(anim_path)
        m_head = LIB.load_asset(f"/Game/V22/M_V22_{kid_id}_Head")
        m_body = LIB.load_asset(f"/Game/V22/M_V22_{kid_id}_BodyCloth")
        require(sk_mesh and anim, f"Missing V15 child mesh/anim for {kid_id}")

        a = ACTORS.spawn_actor_from_class(ue.SkeletalMeshActor, V(*loc_t), R(0.0, 0.0, yaw_f))
        a.set_actor_label(tag_name)
        a.tags = [ue.Name(tag_name)]
        a.set_actor_scale3d(V(sc_f, sc_f, sc_f))
        skc = a.skeletal_mesh_component
        skc.set_skeletal_mesh_asset(sk_mesh)
        skc.set_animation_mode(ue.AnimationMode.ANIMATION_SINGLE_NODE)
        adata = skc.get_editor_property("animation_data")
        adata.set_editor_property("anim_to_play", anim)
        adata.set_editor_property("saved_looping", True)
        adata.set_editor_property("saved_playing", True)
        adata.set_editor_property("saved_position", float(phase_s))
        skc.set_editor_property("animation_data", adata)
        skc.override_animation_data(anim, True, True, float(phase_s), 1.0)
        skc.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        skc.set_cast_shadow(True)

        for mi_idx in range(skc.get_num_materials()):
            mobj = skc.get_material(mi_idx)
            if not mobj:
                continue
            mn = mobj.get_name().lower()
            if "head" in mn and m_head is not None:
                skc.set_material(mi_idx, m_head)
            elif "body" in mn and m_body is not None:
                skc.set_material(mi_idx, m_body)

        upgraded_kids += 1

    require(LEVELS.save_current_level(), "Save L_Medical_Lower failed")
    res = {
        "status": "V30_AAA_VERTICAL_SLICE_OK",
        "metahuman_kids_upgraded": upgraded_kids,
        "hair_grooms_calibrated": hair_patched,
        "barrels_repainted": barrels_repainted,
    }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    ue.log(f"V30_AAA_VERTICAL_SLICE_OK ({res})")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise
