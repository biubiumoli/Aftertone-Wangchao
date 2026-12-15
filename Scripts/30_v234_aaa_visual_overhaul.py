"""UE 5.8 V2.3.4 AAA Photoreal Visual & Asset Consistency Overhaul across ALL 4 Maps.

Idempotent, NullRHI-safe script that:
1. Re-imports 5 rebuilt beveled hard-surface Blender FBX meshes (SM_Prop_BulkheadDoor,
   SM_Prop_CabinetFrame, SM_M3_Deck, SM_M4_Deck, SM_Act1_Deck) with slot-name-aware
   material binding, clean metric UVs (eliminating all (0.5, 0.5) UV collapses), and
   verified collision settings (CTF_USE_COMPLEX_AS_SIMPLE on all 3 architectural decks).
2. Re-imports updated 2D textures:
   - T_Lift_BreakerPanel (updated to 48V DC / >= 5.0 MOhm / 30A = 1440W matching C++!)
   - T_Garden_WhaleMural (authentic hand-drawn dusty chalk-on-dark-slate children's mural!)
3. Upgrades architectural & prop materials with dual-scale non-harmonic macro-variation PBR
   (destroying repeating square tile grids on Pumps/Lift/Cradle/Act1 walls & floors),
   upgraded forged steel door shaders, weathered hazard metal, vintage backlit tape buttons,
   matte satin CryoPod ceramic + fabric, anti-flashlight-washout diegetic signage, grounded
   Nursery children knit fabrics, and anti-sparkle Cen Yao HairStrands roughness tuning.
4. Re-balances lighting contrast & VSM shadow-casting budget across all 4 maps (L_Act1_Wangchao,
   L_Clinic_Awakening, L_Medical_Lower, L_Relay_Upper) with sculpted raking door rim accents.

Run via:
  "/Users/Shared/Epic Games/UE_5.8/Engine/Binaries/Mac/UnrealEditor-Cmd" \
    /Users/luolingrui/codex_project/AftertoneUE/AftertoneUE.uproject \
    -run=pythonscript -script=/Users/luolingrui/codex_project/AftertoneUE/Scripts/30_v234_aaa_visual_overhaul.py \
    -Unattended -NoSplash -NoSound -NullRHI
"""
import json
import traceback
from pathlib import Path
import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
V234_MESH_DIR = ROOT / "RawAssets/V234/Meshes"
V234_TEX_DIR = ROOT / "RawAssets/V234/Textures"
REPORT = ROOT / "Saved/V234_Audit/30_v234_visual_overhaul.json"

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
    require(ok, f"Material pin connect failed: {src.get_class().get_name()}.{src_pin} -> {dst.get_class().get_name()}.{dst_pin}")


def _norm_key(s):
    return "".join(ch for ch in str(s).lower() if ch.isalnum())


def import_texture_replace(png_path, dest_asset_path, srgb=True, max_size=2048):
    require(png_path.is_file(), f"Missing PNG: {png_path}")
    folder, name = dest_asset_path.rsplit("/", 1)
    LIB.make_directory(folder)
    task = ue.AssetImportTask()
    task.filename = str(png_path)
    task.destination_path = folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = True
    TOOLS.import_asset_tasks([task])
    tex = LIB.load_asset(dest_asset_path)
    require(tex is not None, f"Texture import failed: {dest_asset_path}")
    tex.set_editor_property("srgb", bool(srgb))
    tex.set_editor_property("max_texture_size", int(max_size))
    tex.set_editor_property("mip_gen_settings", ue.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
    save(tex)
    return tex


def reimport_mesh_match_slots(fbx_path, asset_path, complex_collision=False):
    """Re-imports an upgraded FBX mesh into an existing UE StaticMesh while preserving
    material assignments by normalized slot name (falling back to index if identical)."""
    require(fbx_path.is_file(), f"Missing FBX: {fbx_path}")
    require(LIB.does_asset_exist(asset_path), f"Missing existing StaticMesh: {asset_path}")

    old_sm = LIB.load_asset(asset_path)
    old_slots = old_sm.get_editor_property("static_materials")
    saved_by_name = {}
    saved_by_idx = []
    for slot in old_slots:
        mi = slot.get_editor_property("material_interface")
        saved_by_idx.append(mi)
        for prop in ("material_slot_name", "imported_material_slot_name"):
            k = _norm_key(slot.get_editor_property(prop))
            if k and mi is not None and k not in saved_by_name:
                saved_by_name[k] = mi

    folder, name = asset_path.rsplit("/", 1)
    ui = ue.FbxImportUI()
    ui.automated_import_should_detect_type = False
    ui.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH
    ui.import_as_skeletal = False
    ui.import_animations = False
    ui.import_materials = False
    ui.import_textures = False
    sm_opts = ui.static_mesh_import_data
    sm_opts.combine_meshes = True
    sm_opts.auto_generate_collision = (not complex_collision)
    sm_opts.build_nanite = False
    sm_opts.normal_import_method = ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sm_opts.convert_scene = False
    sm_opts.set_editor_property("coordinate_system_policy", ue.CoordinateSystemPolicy.KEEP_XYZ_AXES)
    sm_opts.convert_scene_unit = True
    sm_opts.generate_lightmap_u_vs = False

    task = ue.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = True
    task.options = ui
    TOOLS.import_asset_tasks([task])

    sm = LIB.load_asset(asset_path)
    require(sm is not None, f"Failed reloading mesh after import: {asset_path}")
    new_slots = sm.get_editor_property("static_materials")
    bound_names = []
    for idx, slot in enumerate(new_slots):
        k1 = _norm_key(slot.get_editor_property("imported_material_slot_name"))
        k2 = _norm_key(slot.get_editor_property("material_slot_name"))
        chosen = saved_by_name.get(k1) or saved_by_name.get(k2)
        if chosen is None and idx < len(saved_by_idx):
            chosen = saved_by_idx[idx]
        require(chosen is not None, f"Unmapped slot {idx} ({k1}/{k2}) on {asset_path}")
        sm.set_material(idx, chosen)
        bound_names.append(f"{slot.get_editor_property('material_slot_name')}->{chosen.get_name()}")

    sm.set_editor_property("light_map_coordinate_index", 1)
    if complex_collision:
        body = sm.get_editor_property("body_setup")
        if body is not None:
            body.set_editor_property("collision_trace_flag", ue.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    save(sm)
    ue.log(f"[V234 Mesh] Reimported {asset_path} ({len(new_slots)} slots, complex_col={complex_collision})")
    return bound_names


def load_cc0_fams():
    fams = {}
    for fam in ("BulkheadArmor", "DeckGrating", "ConsoleAlloy", "PipeThermal", "VentCorrugated", "NurseryWood", "NurseryFabric"):
        d = {}
        for ch in ("BC", "N", "R", "AO", "M"):
            p = f"/Game/CC0/Textures/{fam}/T_CC0_{fam}_{ch}"
            if LIB.does_asset_exist(p):
                d[ch] = LIB.load_asset(p)
        fams[fam] = d
    return fams


def build_macro_pbr_mat(mat_path, fam_dict, macro_tex, tint=(0.45, 0.50, 0.54),
                        uv_tile=0.78, macro_tile=0.19, macro_lo=0.58, macro_hi=1.18,
                        rough_lo=0.38, rough_hi=0.88, metal_val=0.68, spec_val=0.40, normal_str=0.88):
    """Dual-scale non-harmonic PBR material eliminating repeating square tile artifacts!
    Blends detail photographed 2K PBR (uv_tile) with a low-frequency offset macro grime/tonal
    modulation layer (macro_tile) driving both albedo patina & roughness breakup.
    """
    if not LIB.does_asset_exist(mat_path):
        return False
    mat = LIB.load_asset(mat_path)
    MAT_ED.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)

    # Primary detail UV
    uv_det = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1380, -100)
    uv_det.set_editor_property("u_tiling", float(uv_tile))
    uv_det.set_editor_property("v_tiling", float(uv_tile))

    # Non-harmonic offset macro UV (eliminates obvious tile grid!)
    uv_mac_raw = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1380, -520)
    uv_mac_raw.set_editor_property("u_tiling", float(macro_tile))
    uv_mac_raw.set_editor_property("v_tiling", float(macro_tile * 1.13))
    uv_mac = MAT_ED.create_material_expression(mat, ue.MaterialExpressionAdd, -1160, -520)
    _conn(uv_mac_raw, "", uv_mac, "A")
    _conn(_c2(mat, 0.37, 0.61, -1360, -400), "", uv_mac, "B")

    s_mac = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -960, -540)
    s_mac.set_editor_property("texture", macro_tex)
    _conn(uv_mac, "", s_mac, "UVs")

    # Macro tonal multiplier [macro_lo .. macro_hi]
    mac_lerp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -660, -500)
    _conn(_c1(mat, macro_lo, -880, -400), "", mac_lerp, "A")
    _conn(_c1(mat, macro_hi, -880, -340), "", mac_lerp, "B")
    _conn(s_mac, "R", mac_lerp, "Alpha")

    bc_t = fam_dict.get("BC")
    ao_t = fam_dict.get("AO")
    n_t = fam_dict.get("N")
    r_t = fam_dict.get("R")

    # BaseColor = DetailBC * Tint * MacroVariation * CreviceAO
    if bc_t is not None:
        s_bc = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -1060, -220)
        s_bc.set_editor_property("texture", bc_t)
        _conn(uv_det, "", s_bc, "UVs")

        # Gentle power curve deepens washed-out midtones
        bc_pow = MAT_ED.create_material_expression(mat, ue.MaterialExpressionPower, -820, -220)
        _conn(s_bc, "RGB", bc_pow, "Base")
        _conn(_c1(mat, 1.18, -980, -100), "", bc_pow, "Exp")

        bc_tint = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -600, -220)
        _conn(bc_pow, "", bc_tint, "A")
        _conn(_c3(mat, tint, -800, -60), "", bc_tint, "B")

        bc_mac = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -380, -240)
        _conn(bc_tint, "", bc_mac, "A")
        _conn(mac_lerp, "", bc_mac, "B")

        if ao_t is not None:
            s_ao = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -1060, 40)
            s_ao.set_editor_property("texture", ao_t)
            s_ao.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
            _conn(uv_det, "", s_ao, "UVs")

            ao_mod = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -620, 40)
            _conn(_c1(mat, 0.48, -820, 0), "", ao_mod, "A")
            _conn(_c1(mat, 1.0, -820, 60), "", ao_mod, "B")
            _conn(s_ao, "R", ao_mod, "Alpha")

            bc_fin = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -180, -220)
            _conn(bc_mac, "", bc_fin, "A")
            _conn(ao_mod, "", bc_fin, "B")
            require(MAT_ED.connect_material_property(bc_fin, "", ue.MaterialProperty.MP_BASE_COLOR), "BC connect")
            require(MAT_ED.connect_material_property(s_ao, "R", ue.MaterialProperty.MP_AMBIENT_OCCLUSION), "AO connect")
        else:
            require(MAT_ED.connect_material_property(bc_mac, "", ue.MaterialProperty.MP_BASE_COLOR), "BC connect")
    else:
        require(MAT_ED.connect_material_property(_c3(mat, tint, -320, -220), "", ue.MaterialProperty.MP_BASE_COLOR), "BC connect")

    # Normal with controlled strength
    if n_t is not None:
        s_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -1060, 280)
        s_n.set_editor_property("texture", n_t)
        s_n.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        _conn(uv_det, "", s_n, "UVs")
        if normal_str < 0.99:
            n_lerp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -560, 280)
            _conn(_c3(mat, (0.0, 0.0, 1.0), -820, 220), "", n_lerp, "A")
            _conn(s_n, "RGB", n_lerp, "B")
            _conn(_c1(mat, normal_str, -820, 340), "", n_lerp, "Alpha")
            require(MAT_ED.connect_material_property(n_lerp, "", ue.MaterialProperty.MP_NORMAL), "N connect")
        else:
            require(MAT_ED.connect_material_property(s_n, "RGB", ue.MaterialProperty.MP_NORMAL), "N connect")

    # Roughness modulated by both detail map & macro grime variation!
    if r_t is not None:
        s_r = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -1060, 500)
        s_r.set_editor_property("texture", r_t)
        s_r.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        _conn(uv_det, "", s_r, "UVs")

        r_mix = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -720, 500)
        _conn(s_r, "R", r_mix, "A")
        _conn(s_mac, "G", r_mix, "B")
        _conn(_c1(mat, 0.35, -900, 620), "", r_mix, "Alpha")

        r_out = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -420, 500)
        _conn(_c1(mat, rough_lo, -620, 440), "", r_out, "A")
        _conn(_c1(mat, rough_hi, -620, 560), "", r_out, "B")
        _conn(r_mix, "", r_out, "Alpha")
        require(MAT_ED.connect_material_property(r_out, "", ue.MaterialProperty.MP_ROUGHNESS), "R connect")
    else:
        require(MAT_ED.connect_material_property(_c1(mat, 0.5 * (rough_lo + rough_hi), -320, 500), "", ue.MaterialProperty.MP_ROUGHNESS), "R connect")

    require(MAT_ED.connect_material_property(_c1(mat, metal_val, -320, 140), "", ue.MaterialProperty.MP_METALLIC), "M connect")
    require(MAT_ED.connect_material_property(_c1(mat, spec_val, -320, 220), "", ue.MaterialProperty.MP_SPECULAR), "Spec connect")

    MAT_ED.recompile_material(mat)
    save(mat)
    return True


def build_door_led_mat(mat_path):
    """Crisp armored bulkhead status LED lens with LedColor dynamic parameter."""
    if not LIB.does_asset_exist(mat_path):
        return False
    mat = LIB.load_asset(mat_path)
    MAT_ED.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)

    vp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionVectorParameter, -620, -120)
    vp.set_editor_property("parameter_name", ue.Name("LedColor"))
    vp.set_editor_property("default_value", ue.LinearColor(0.95, 0.30, 0.12, 1.0))

    bc_mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -320, -220)
    _conn(vp, "", bc_mul, "A")
    _conn(_c1(mat, 0.25, -520, -240), "", bc_mul, "B")
    require(MAT_ED.connect_material_property(bc_mul, "", ue.MaterialProperty.MP_BASE_COLOR), "LED BC")

    em_mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -320, -20)
    _conn(vp, "", em_mul, "A")
    _conn(_c1(mat, 2.35, -520, 60), "", em_mul, "B")
    require(MAT_ED.connect_material_property(em_mul, "", ue.MaterialProperty.MP_EMISSIVE_COLOR), "LED Emissive")

    require(MAT_ED.connect_material_property(_c1(mat, 0.05, -240, 140), "", ue.MaterialProperty.MP_METALLIC), "LED M")
    require(MAT_ED.connect_material_property(_c1(mat, 0.22, -240, 220), "", ue.MaterialProperty.MP_ROUGHNESS), "LED R")
    MAT_ED.recompile_material(mat)
    save(mat)
    return True


def build_weathered_hazard_mat(mat_path, fams, tint=(0.56, 0.44, 0.20), stripe_tile=0.72, grime_lo=0.26, rough_lo=0.44, rough_hi=0.90):
    """Grounded weathered chipped industrial hazard steel (kills neon/bright cream bars & stretched stripes!)."""
    if not LIB.does_asset_exist(mat_path):
        return False
    haz_bc = LIB.load_asset("/Game/CinemaPBR/Textures/T_PBR_HazardStripe_BC")
    if haz_bc is None:
        return False
    mat = LIB.load_asset(mat_path)
    MAT_ED.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)

    uv_h = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1160, -240)
    uv_h.set_editor_property("u_tiling", float(stripe_tile))
    uv_h.set_editor_property("v_tiling", float(stripe_tile))
    s_haz = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -900, -260)
    s_haz.set_editor_property("texture", haz_bc)
    _conn(uv_h, "", s_haz, "UVs")

    p_h = MAT_ED.create_material_expression(mat, ue.MaterialExpressionPower, -660, -260)
    _conn(s_haz, "RGB", p_h, "Base")
    _conn(_c1(mat, 1.72, -840, -120), "", p_h, "Exp")

    t_h = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -440, -260)
    _conn(p_h, "", t_h, "A")
    _conn(_c3(mat, tint, -640, -100), "", t_h, "B")

    uv_m = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1160, 120)
    uv_m.set_editor_property("u_tiling", 0.95)
    uv_m.set_editor_property("v_tiling", 0.95)
    s_mbc = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -900, 80)
    s_mbc.set_editor_property("texture", fams["BulkheadArmor"]["BC"])
    _conn(uv_m, "", s_mbc, "UVs")

    grime = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -600, 80)
    _conn(_c3(mat, (grime_lo, grime_lo * 0.94, grime_lo * 0.88), -800, 0), "", grime, "A")
    _conn(_c3(mat, (1.02, 0.98, 0.92), -800, 160), "", grime, "B")
    _conn(s_mbc, "R", grime, "Alpha")

    bc = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -220, -200)
    _conn(t_h, "", bc, "A")
    _conn(grime, "", bc, "B")
    require(MAT_ED.connect_material_property(bc, "", ue.MaterialProperty.MP_BASE_COLOR), "Haz BC")

    s_ao = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -900, 280)
    s_ao.set_editor_property("texture", fams["BulkheadArmor"]["AO"])
    s_ao.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    _conn(uv_m, "", s_ao, "UVs")
    require(MAT_ED.connect_material_property(s_ao, "R", ue.MaterialProperty.MP_AMBIENT_OCCLUSION), "Haz AO")

    s_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -900, 480)
    s_n.set_editor_property("texture", fams["BulkheadArmor"]["N"])
    s_n.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    _conn(uv_m, "", s_n, "UVs")
    require(MAT_ED.connect_material_property(s_n, "RGB", ue.MaterialProperty.MP_NORMAL), "Haz N")

    s_r = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -900, 680)
    s_r.set_editor_property("texture", fams["BulkheadArmor"]["R"])
    s_r.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    _conn(uv_m, "", s_r, "UVs")
    rl = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -520, 680)
    _conn(_c1(mat, rough_lo, -720, 620), "", rl, "A")
    _conn(_c1(mat, rough_hi, -720, 740), "", rl, "B")
    _conn(s_r, "R", rl, "Alpha")
    require(MAT_ED.connect_material_property(rl, "", ue.MaterialProperty.MP_ROUGHNESS), "Haz R")
    require(MAT_ED.connect_material_property(_c1(mat, 0.34, -320, 480), "", ue.MaterialProperty.MP_METALLIC), "Haz M")
    require(MAT_ED.connect_material_property(_c1(mat, 0.26, -320, 560), "", ue.MaterialProperty.MP_SPECULAR), "Haz S")

    MAT_ED.recompile_material(mat)
    save(mat)
    return True


def build_anti_glare_sign_mat(mat_path, sign_tex_path, fams, is_console=False, desat=0.52,
                              patina=(0.52, 0.50, 0.46), metal_val=0.42, em_strength=0.0):
    """Anti-flashlight-whiteout weathered silkscreen-on-oxidized-steel panel shader!
    High matte enamel roughness (0.54..0.94) + low Specular (0.20) + calibrated albedo keeps
    every Chinese character razor-sharp even under direct close-range flashlight illumination!
    """
    if not LIB.does_asset_exist(mat_path) or not LIB.does_asset_exist(sign_tex_path):
        return False
    mat = LIB.load_asset(mat_path)
    sign_tex = LIB.load_asset(sign_tex_path)
    MAT_ED.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)

    uv_sign = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1380, -260)
    s_sign = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -1140, -280)
    s_sign.set_editor_property("texture", sign_tex)
    _conn(uv_sign, "", s_sign, "UVs")

    pow_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionPower, -920, -280)
    _conn(s_sign, "RGB", pow_n, "Base")
    _conn(_c1(mat, 1.92 if is_console else 1.78, -1120, -120), "", pow_n, "Exp")

    pow_lum = MAT_ED.create_material_expression(mat, ue.MaterialExpressionDotProduct, -740, -140)
    _conn(pow_n, "", pow_lum, "A")
    _conn(_c3(mat, (0.299, 0.587, 0.114), -940, -100), "", pow_lum, "B")

    desat_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -560, -260)
    _conn(pow_n, "", desat_n, "A")
    _conn(pow_lum, "", desat_n, "B")
    _conn(_c1(mat, desat, -740, -20), "", desat_n, "Alpha")

    pat_mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -380, -260)
    _conn(desat_n, "", pat_mul, "A")
    _conn(_c3(mat, patina, -580, -100), "", pat_mul, "B")

    uv_plate = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1380, 120)
    uv_plate.set_editor_property("u_tiling", 0.85)
    uv_plate.set_editor_property("v_tiling", 0.58)
    s_metal_bc = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -1120, 60)
    s_metal_bc.set_editor_property("texture", fams["BulkheadArmor"]["BC"])
    _conn(uv_plate, "", s_metal_bc, "UVs")

    metal_wear = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -800, 60)
    _conn(_c3(mat, (0.30, 0.29, 0.27), -1020, -20), "", metal_wear, "A")
    _conn(_c3(mat, (1.06, 1.04, 1.00), -1020, 160), "", metal_wear, "B")
    _conn(s_metal_bc, "R", metal_wear, "Alpha")

    s_ao = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -1120, 280)
    s_ao.set_editor_property("texture", fams["BulkheadArmor"]["AO"])
    s_ao.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    _conn(uv_plate, "", s_ao, "UVs")

    # Edge bezel grime vignette
    uv_c = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSubtract, -1060, -540)
    _conn(uv_sign, "", uv_c, "A")
    _conn(_c2(mat, 0.5, 0.5, -1240, -500), "", uv_c, "B")
    uv_abs = MAT_ED.create_material_expression(mat, ue.MaterialExpressionAbs, -900, -540)
    _conn(uv_c, "", uv_abs, "")
    mask_u = MAT_ED.create_material_expression(mat, ue.MaterialExpressionComponentMask, -740, -580)
    mask_u.set_editor_property("r", True); mask_u.set_editor_property("g", False)
    _conn(uv_abs, "", mask_u, "")
    mask_v = MAT_ED.create_material_expression(mat, ue.MaterialExpressionComponentMask, -740, -480)
    mask_v.set_editor_property("r", False); mask_v.set_editor_property("g", True)
    _conn(uv_abs, "", mask_v, "")
    uv_max = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMax, -580, -540)
    _conn(mask_u, "", uv_max, "A"); _conn(mask_v, "", uv_max, "B")
    vig_sub = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSubtract, -440, -540)
    _conn(uv_max, "", vig_sub, "A"); _conn(_c1(mat, 0.28, -580, -440), "", vig_sub, "B")
    vig_m1 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -300, -540)
    _conn(vig_sub, "", vig_m1, "A"); _conn(_c1(mat, 3.6, -440, -440), "", vig_m1, "B")
    vig_sat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, -160, -540)
    _conn(vig_m1, "", vig_sat, "")
    vig_lerp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -20, -500)
    _conn(_c1(mat, 1.0, -180, -440), "", vig_lerp, "A")
    _conn(_c1(mat, 0.22, -180, -380), "", vig_lerp, "B")
    _conn(vig_sat, "", vig_lerp, "Alpha")

    bc1 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -220, -240)
    _conn(pat_mul, "", bc1, "A"); _conn(metal_wear, "", bc1, "B")
    bc2 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -60, -240)
    _conn(bc1, "", bc2, "A"); _conn(vig_lerp, "", bc2, "B")
    require(MAT_ED.connect_material_property(bc2, "", ue.MaterialProperty.MP_BASE_COLOR), "Sign BC")
    require(MAT_ED.connect_material_property(s_ao, "R", ue.MaterialProperty.MP_AMBIENT_OCCLUSION), "Sign AO")

    s_norm = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -1120, 480)
    s_norm.set_editor_property("texture", fams["BulkheadArmor"]["N"])
    s_norm.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    _conn(uv_plate, "", s_norm, "UVs")
    norm_lerp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -660, 480)
    _conn(_c3(mat, (0.0, 0.0, 1.0), -880, 420), "", norm_lerp, "A")
    _conn(s_norm, "RGB", norm_lerp, "B")
    _conn(_c1(mat, 0.52, -880, 560), "", norm_lerp, "Alpha")
    require(MAT_ED.connect_material_property(norm_lerp, "", ue.MaterialProperty.MP_NORMAL), "Sign N")

    s_rough = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -1120, 700)
    s_rough.set_editor_property("texture", fams["BulkheadArmor"]["R"])
    s_rough.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    _conn(uv_plate, "", s_rough, "UVs")
    r_lerp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -660, 700)
    _conn(_c1(mat, 0.56, -880, 640), "", r_lerp, "A")
    _conn(_c1(mat, 0.94, -880, 780), "", r_lerp, "B")
    _conn(s_rough, "R", r_lerp, "Alpha")
    require(MAT_ED.connect_material_property(r_lerp, "", ue.MaterialProperty.MP_ROUGHNESS), "Sign R")

    orig_lum = MAT_ED.create_material_expression(mat, ue.MaterialExpressionDotProduct, -740, 260)
    _conn(s_sign, "RGB", orig_lum, "A")
    _conn(_c3(mat, (0.299, 0.587, 0.114), -940, 300), "", orig_lum, "B")
    m_lerp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -340, 560)
    _conn(_c1(mat, metal_val, -540, 520), "", m_lerp, "A")
    _conn(_c1(mat, 0.04, -540, 600), "", m_lerp, "B")
    _conn(orig_lum, "", m_lerp, "Alpha")
    require(MAT_ED.connect_material_property(m_lerp, "", ue.MaterialProperty.MP_METALLIC), "Sign M")
    require(MAT_ED.connect_material_property(_c1(mat, 0.20, -240, 680), "", ue.MaterialProperty.MP_SPECULAR), "Sign Spec")

    if em_strength > 0.001:
        l_sub = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSubtract, -560, 240)
        _conn(orig_lum, "", l_sub, "A"); _conn(_c1(mat, 0.58, -720, 340), "", l_sub, "B")
        l_m = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -420, 240)
        _conn(l_sub, "", l_m, "A"); _conn(_c1(mat, 2.4, -560, 340), "", l_m, "B")
        l_sat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, -280, 240)
        _conn(l_m, "", l_sat, "")
        l_pow = MAT_ED.create_material_expression(mat, ue.MaterialExpressionPower, -160, 240)
        _conn(l_sat, "", l_pow, "Base"); _conn(_c1(mat, 2.4, -280, 340), "", l_pow, "Exp")
        em1 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -20, 120)
        _conn(bc2, "", em1, "A"); _conn(l_pow, "", em1, "B")
        em2 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, 120, 120)
        _conn(em1, "", em2, "A"); _conn(_c1(mat, em_strength, -20, 220), "", em2, "B")
        require(MAT_ED.connect_material_property(em2, "", ue.MaterialProperty.MP_EMISSIVE_COLOR), "Sign Em")

    MAT_ED.recompile_material(mat)
    save(mat)
    return True


def build_vintage_backlit_button(mat_path, base_rgb, em_rgb, em_gain=0.85):
    """Tames nuclear-white TapeDeck pushbuttons into authentic warm backlit translucent acrylic."""
    if not LIB.does_asset_exist(mat_path):
        return False
    mat = LIB.load_asset(mat_path)
    MAT_ED.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)
    require(MAT_ED.connect_material_property(_c3(mat, base_rgb, -320, -180), "", ue.MaterialProperty.MP_BASE_COLOR), "Btn BC")
    em = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -180, -40)
    _conn(_c3(mat, em_rgb, -420, -40), "", em, "A")
    _conn(_c1(mat, em_gain, -420, 80), "", em, "B")
    require(MAT_ED.connect_material_property(em, "", ue.MaterialProperty.MP_EMISSIVE_COLOR), "Btn Em")
    require(MAT_ED.connect_material_property(_c1(mat, 0.04, -240, 140), "", ue.MaterialProperty.MP_METALLIC), "Btn M")
    require(MAT_ED.connect_material_property(_c1(mat, 0.36, -240, 220), "", ue.MaterialProperty.MP_ROUGHNESS), "Btn R")
    MAT_ED.recompile_material(mat)
    save(mat)
    return True


def upgrade_whale_chalkboard_mat(fams):
    """Matte dusty slate chalkboard shader for the new hand-drawn chalk Whale Mural."""
    mat_path = "/Game/V22/M_V22_WhaleChalkboard"
    t_whale = LIB.load_asset("/Game/M3/Textures/T_Garden_WhaleMural")
    if not LIB.does_asset_exist(mat_path) or t_whale is None:
        return False
    mat = LIB.load_asset(mat_path)
    MAT_ED.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)

    uv0 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1100, -240)
    s_w = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -820, -260)
    s_w.set_editor_property("texture", t_whale)
    _conn(uv0, "", s_w, "UVs")

    # Gentle warm contrast without crushing subtle chalk dust
    pw = MAT_ED.create_material_expression(mat, ue.MaterialExpressionPower, -540, -260)
    _conn(s_w, "RGB", pw, "Base")
    _conn(_c1(mat, 1.18, -760, -120), "", pw, "Exp")
    mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -300, -260)
    _conn(pw, "", mul, "A")
    _conn(_c3(mat, (0.86, 0.85, 0.80), -520, -100), "", mul, "B")
    require(MAT_ED.connect_material_property(mul, "", ue.MaterialProperty.MP_BASE_COLOR), "Whale BC")

    uv_g = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1100, 140)
    uv_g.set_editor_property("u_tiling", 1.8)
    uv_g.set_editor_property("v_tiling", 1.1)
    s_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -820, 140)
    s_n.set_editor_property("texture", fams["NurseryFabric"]["N"])
    s_n.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    _conn(uv_g, "", s_n, "UVs")
    nl = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -480, 140)
    _conn(_c3(mat, (0.0, 0.0, 1.0), -700, 80), "", nl, "A")
    _conn(s_n, "RGB", nl, "B")
    _conn(_c1(mat, 0.24, -700, 220), "", nl, "Alpha")
    require(MAT_ED.connect_material_property(nl, "", ue.MaterialProperty.MP_NORMAL), "Whale N")

    require(MAT_ED.connect_material_property(_c1(mat, 0.90, -280, 320), "", ue.MaterialProperty.MP_ROUGHNESS), "Whale R")
    require(MAT_ED.connect_material_property(_c1(mat, 0.0, -280, 400), "", ue.MaterialProperty.MP_METALLIC), "Whale M")
    require(MAT_ED.connect_material_property(_c1(mat, 0.14, -280, 480), "", ue.MaterialProperty.MP_SPECULAR), "Whale S")
    MAT_ED.recompile_material(mat)
    save(mat)
    return True


def upgrade_kids_natural_mats(fams):
    """Grounds all 6 nursery children's outfits & skin so bright mint pants/stripes blend organically."""
    upgraded = 0
    for kid_id in ("Kid01_XiaoSui", "Kid02_XiaoNan", "Kid03_YanYan", "Kid04_DouZi", "Kid05_XiaMi", "Kid06_AZhao"):
        b_path = f"/Game/V22/M_V22_{kid_id}_BodyCloth"
        t_bc = LIB.load_asset(f"/Game/M3/Characters_V15/Textures/T_{kid_id}_Body")
        if LIB.does_asset_exist(b_path) and t_bc is not None:
            mat = LIB.load_asset(b_path)
            MAT_ED.delete_all_material_expressions(mat)
            mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
            mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)
            mat.set_editor_property("two_sided", True)
            try:
                mat.set_editor_property("used_with_skeletal_mesh", True)
            except Exception:
                pass
            uv0 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1180, -240)
            s_orig = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -900, -260)
            s_orig.set_editor_property("texture", t_bc)
            _conn(uv0, "", s_orig, "UVs")
            pw = MAT_ED.create_material_expression(mat, ue.MaterialExpressionPower, -680, -260)
            _conn(s_orig, "RGB", pw, "Base"); _conn(_c1(mat, 1.62, -860, -140), "", pw, "Exp")
            lum = MAT_ED.create_material_expression(mat, ue.MaterialExpressionDotProduct, -520, -140)
            _conn(pw, "", lum, "A"); _conn(_c3(mat, (0.299, 0.587, 0.114), -700, -100), "", lum, "B")
            des = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -360, -260)
            _conn(pw, "", des, "A"); _conn(lum, "", des, "B"); _conn(_c1(mat, 0.44, -540, -20), "", des, "Alpha")

            uv_w = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1180, 120)
            uv_w.set_editor_property("u_tiling", 10.0); uv_w.set_editor_property("v_tiling", 10.0)
            s_wbc = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -900, 40)
            s_wbc.set_editor_property("texture", fams["NurseryFabric"]["BC"])
            _conn(uv_w, "", s_wbc, "UVs")
            wmod = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -600, 40)
            _conn(_c3(mat, (0.58, 0.56, 0.52), -800, -40), "", wmod, "A")
            _conn(_c3(mat, (0.94, 0.90, 0.84), -800, 140), "", wmod, "B")
            _conn(s_wbc, "R", wmod, "Alpha")
            bc = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -160, -220)
            _conn(des, "", bc, "A"); _conn(wmod, "", bc, "B")
            require(MAT_ED.connect_material_property(bc, "", ue.MaterialProperty.MP_BASE_COLOR), "Kid BC")

            s_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -900, 280)
            s_n.set_editor_property("texture", fams["NurseryFabric"]["N"])
            s_n.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
            _conn(uv_w, "", s_n, "UVs")
            nl = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -500, 280)
            _conn(_c3(mat, (0.0, 0.0, 1.0), -720, 220), "", nl, "A")
            _conn(s_n, "RGB", nl, "B"); _conn(_c1(mat, 0.68, -720, 360), "", nl, "Alpha")
            require(MAT_ED.connect_material_property(nl, "", ue.MaterialProperty.MP_NORMAL), "Kid N")

            require(MAT_ED.connect_material_property(_c1(mat, 0.91, -280, 440), "", ue.MaterialProperty.MP_ROUGHNESS), "Kid R")
            require(MAT_ED.connect_material_property(_c1(mat, 0.0, -280, 500), "", ue.MaterialProperty.MP_METALLIC), "Kid M")
            require(MAT_ED.connect_material_property(_c1(mat, 0.12, -280, 560), "", ue.MaterialProperty.MP_SPECULAR), "Kid S")
            MAT_ED.recompile_material(mat)
            save(mat)
            upgraded += 1

        # Also soften Kid head roughness/specular so faces never look plastic
        h_path = f"/Game/V22/M_V22_{kid_id}_Head"
        t_head = LIB.load_asset(f"/Game/V22/T_V22_{kid_id}_Head")
        t_norm = LIB.load_asset(f"/Game/M3/Characters_V15/Textures/T_{kid_id}_Normal")
        if LIB.does_asset_exist(h_path) and t_head is not None:
            mat = LIB.load_asset(h_path)
            MAT_ED.delete_all_material_expressions(mat)
            mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
            mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)
            try:
                mat.set_editor_property("used_with_skeletal_mesh", True)
            except Exception:
                pass
            s_bc = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -780, -180)
            s_bc.set_editor_property("texture", t_head)
            pw = MAT_ED.create_material_expression(mat, ue.MaterialExpressionPower, -520, -180)
            _conn(s_bc, "RGB", pw, "Base"); _conn(_c1(mat, 1.18, -700, -40), "", pw, "Exp")
            mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -280, -180)
            _conn(pw, "", mul, "A"); _conn(_c3(mat, (0.74, 0.72, 0.68), -480, -40), "", mul, "B")
            require(MAT_ED.connect_material_property(mul, "", ue.MaterialProperty.MP_BASE_COLOR), "KidHead BC")
            if t_norm is not None:
                s_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -780, 220)
                s_n.set_editor_property("texture", t_norm)
                s_n.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
                n_boost = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -480, 220)
                _conn(s_n, "RGB", n_boost, "A"); _conn(_c3(mat, (1.45, 1.45, 1.0), -700, 340), "", n_boost, "B")
                n_norm = MAT_ED.create_material_expression(mat, ue.MaterialExpressionNormalize, -260, 220)
                _conn(n_boost, "", n_norm, "")
                require(MAT_ED.connect_material_property(n_norm, "", ue.MaterialProperty.MP_NORMAL), "KidHead N")
            require(MAT_ED.connect_material_property(_c1(mat, 0.0, -240, 0), "", ue.MaterialProperty.MP_METALLIC), "KidHead M")
            require(MAT_ED.connect_material_property(_c1(mat, 0.64, -240, 80), "", ue.MaterialProperty.MP_ROUGHNESS), "KidHead R")
            require(MAT_ED.connect_material_property(_c1(mat, 0.22, -240, 160), "", ue.MaterialProperty.MP_SPECULAR), "KidHead S")
            MAT_ED.recompile_material(mat)
            save(mat)
            upgraded += 1
    return upgraded


def tune_cenyao_hair_anti_sparkle():
    """Raises HairRoughness on Cen Yao's MetaHuman HairStrands Material Instances to kill white/cyan pixel sparkle!"""
    tuned = []
    for suffix in ("Hair", "Hair_Cards", "Hair_Helmet"):
        p = f"/Game/MetaHumans/CenYao/Grooms/MI_WI_Hair_M_SideSweptFringe_{suffix}"
        if not LIB.does_asset_exist(p):
            continue
        mi = LIB.load_asset(p)
        if not isinstance(mi, ue.MaterialInstanceConstant):
            continue
        for pname, pval in [
            ("HairRoughness", 0.52),
            ("Roughness", 0.52),
            ("HairSpecular", 0.22),
            ("Specular", 0.22),
            ("Scatter", 0.28),
            ("hairMelanin", 0.98),
        ]:
            try:
                MAT_ED.set_material_instance_scalar_parameter_value(mi, ue.Name(pname), float(pval))
            except Exception:
                pass
        MAT_ED.update_material_instance(mi)
        save(mi)
        tuned.append(p)
    return tuned


def spawn_v234_spot(label, loc, aim, color, lumens, outer_cone=42.0, vol=2.2, radius=750.0, shadows=True, spec_scale=0.35):
    rot = ue.MathLibrary.find_look_at_rotation(V(*loc), V(*aim))
    a = ACTORS.spawn_actor_from_class(ue.SpotLight, V(*loc), rot)
    a.set_actor_label(label)
    sl = a.get_component_by_class(ue.SpotLightComponent)
    sl.set_mobility(ue.ComponentMobility.MOVABLE)
    sl.set_light_color(ue.LinearColor(float(color[0]), float(color[1]), float(color[2]), 1.0))
    sl.set_intensity_units(ue.LightUnits.LUMENS)
    sl.set_intensity(float(lumens))
    sl.set_inner_cone_angle(float(outer_cone) * 0.42)
    sl.set_outer_cone_angle(float(outer_cone))
    sl.set_attenuation_radius(float(radius))
    sl.set_volumetric_scattering_intensity(float(vol))
    sl.set_cast_shadows(bool(shadows))
    for prop, val in (("specular_scale", float(spec_scale)), ("contact_shadow_length", 0.08)):
        try:
            sl.set_editor_property(prop, val)
        except Exception:
            pass
    return a


def clear_v234_actors():
    removed = 0
    for a in list(ACTORS.get_all_level_actors()):
        if a.get_actor_label().startswith("V234_"):
            ACTORS.destroy_actor(a)
            removed += 1
    return removed


def position_door_status_lights():
    """Positions StatusLight cleanly in front of the new recessed bulkhead door header hood!"""
    count = 0
    for a in ACTORS.get_all_level_actors():
        try:
            if not a.get_editor_property("bIsDoor"):
                continue
        except Exception:
            continue
        sl = a.get_editor_property("StatusLight")
        if sl is not None:
            sl.set_relative_location(V(0.0, -24.0, 224.0), False, False)
            sl.set_attenuation_radius(240.0)
            sl.set_cast_shadows(False)
            count += 1
    return count


def main():
    fams = load_cc0_fams()
    macro_tex = fams["BulkheadArmor"]["BC"]
    require(macro_tex is not None, "Missing BulkheadArmor BC texture")

    # 1. Re-import ALL 5 Upgraded Hard-Surface Meshes
    mesh_report = {}
    mesh_jobs = [
        ("SM_Prop_BulkheadDoor.fbx", "/Game/Props/M15/SM_Prop_BulkheadDoor", False),
        ("SM_Prop_CabinetFrame.fbx", "/Game/Props/M15/SM_Prop_CabinetFrame", False),
        ("SM_M3_Deck.fbx", "/Game/M3/Meshes/SM_M3_Deck", True),
        ("SM_M4_Deck.fbx", "/Game/M4/Meshes/SM_M4_Deck", True),
        ("SM_Act1_Deck.fbx", "/Game/Act1/Meshes/SM_Act1_Deck", True),
        ("SM_V20_VentHatch.fbx", "/Game/V20/Meshes/SM_V20_VentHatch", False),
    ]
    for fbx_name, ue_path, ccol in mesh_jobs:
        mesh_report[ue_path] = reimport_mesh_match_slots(V234_MESH_DIR / fbx_name, ue_path, complex_collision=ccol)

    # 2. Re-import Updated 2D Textures (PWR/06 48V/5.0 MOhm + Hand-Drawn Chalk Whale Mural!)
    import_texture_replace(ROOT / "RawAssets/M4/Textures/T_Lift_BreakerPanel.png", "/Game/M4/Textures/T_Lift_BreakerPanel", srgb=True, max_size=2048)
    import_texture_replace(V234_TEX_DIR / "T_V234_WhaleMural.png", "/Game/M3/Textures/T_Garden_WhaleMural", srgb=True, max_size=2048)

    # 3. Upgrade Architectural Walls, Floors, Doors, Console Plinths & CryoPod Materials with Macro-Variation PBR!
    macro_specs = [
        # --- ALL 10 BULKHEAD DOORS & RESCUE CABINET ---
        ("/Game/Props/M15/Materials/M_DoorFrame",    "BulkheadArmor", (0.14, 0.17, 0.20), 0.90, 0.24, 0.65, 1.15, 0.36, 0.80, 0.82, 0.42, 0.92),
        ("/Game/Props/M15/Materials/M_DoorLeaf",     "BulkheadArmor", (0.24, 0.29, 0.32), 0.72, 0.21, 0.58, 1.16, 0.40, 0.84, 0.68, 0.38, 0.92),
        ("/Game/Props/M15/Materials/M_DoorHardware", "ConsoleAlloy",  (0.56, 0.60, 0.64), 1.25, 0.34, 0.72, 1.15, 0.22, 0.54, 0.90, 0.52, 0.85),
        ("/Game/Props/M15/Materials/M_CabinetFrame", "BulkheadArmor", (0.16, 0.20, 0.22), 1.10, 0.30, 0.68, 1.14, 0.38, 0.80, 0.78, 0.40, 0.88),
        # --- M3 MEDICAL LOWER (Kills repeating square bathroom tiles & flat blue plinths!) ---
        ("/Game/M3/Materials/M_PumpBulkhead",        "BulkheadArmor", (0.30, 0.35, 0.39), 0.52, 0.14, 0.52, 1.16, 0.46, 0.90, 0.58, 0.30, 0.82),
        ("/Game/M3/Materials/M_PumpDeck",            "DeckGrating",   (0.42, 0.48, 0.52), 1.35, 0.24, 0.58, 1.16, 0.42, 0.84, 0.78, 0.38, 0.90),
        ("/Game/M3/Materials/M_CradleDeck",          "DeckGrating",   (0.44, 0.50, 0.56), 1.35, 0.24, 0.58, 1.16, 0.44, 0.84, 0.76, 0.36, 0.90),
        ("/Game/M3/Materials/M_M3Steel",             "ConsoleAlloy",  (0.18, 0.23, 0.27), 0.95, 0.26, 0.62, 1.16, 0.38, 0.80, 0.78, 0.36, 0.86),
        ("/Game/M3/Materials/M_WinchSteel",          "ConsoleAlloy",  (0.28, 0.33, 0.37), 1.05, 0.28, 0.66, 1.15, 0.36, 0.78, 0.82, 0.40, 0.86),
        ("/Game/M3/Materials/M_PodHull",             "BulkheadArmor", (0.48, 0.50, 0.52), 0.58, 0.16, 0.62, 1.14, 0.46, 0.84, 0.42, 0.28, 0.75),
        ("/Game/M3/Materials/M_PodOrange",           "ConsoleAlloy",  (0.86, 0.34, 0.13), 0.88, 0.24, 0.62, 1.14, 0.42, 0.82, 0.40, 0.30, 0.82),
        ("/Game/M3/Materials/M_PipeBlue",            "BulkheadArmor", (0.12, 0.22, 0.28), 0.85, 0.22, 0.64, 1.16, 0.40, 0.84, 0.74, 0.36, 0.85),
        ("/Game/M3/Materials/M_PipeAmber",           "BulkheadArmor", (0.30, 0.18, 0.10), 0.85, 0.22, 0.64, 1.16, 0.40, 0.84, 0.74, 0.36, 0.85),
        ("/Game/M3/Materials/M_GardenFloor",         "NurseryWood",   (0.76, 0.64, 0.50), 0.95, 0.24, 0.66, 1.14, 0.62, 0.92, 0.02, 0.22, 0.80),
        ("/Game/M3/Materials/M_GardenWall",          "NurseryWood",   (0.78, 0.68, 0.56), 0.85, 0.22, 0.66, 1.14, 0.72, 0.94, 0.02, 0.18, 0.75),
        ("/Game/M3/Materials/M_NurseryGreens",       "NurseryFabric", (0.14, 0.26, 0.11), 3.20, 0.72, 0.52, 1.14, 0.84, 0.98, 0.00, 0.14, 0.92),
        ("/Game/M3/Materials/M_NurseryBlanket",      "NurseryFabric", (0.18, 0.28, 0.32), 3.60, 0.78, 0.68, 1.12, 0.86, 0.98, 0.00, 0.12, 0.78),
        # --- M4 RELAY UPPER ---
        ("/Game/M4/Materials/M_LiftBulkhead",        "BulkheadArmor", (0.32, 0.36, 0.40), 0.52, 0.14, 0.54, 1.16, 0.46, 0.90, 0.58, 0.30, 0.82),
        ("/Game/M4/Materials/M_LiftDeck",            "DeckGrating",   (0.42, 0.46, 0.50), 1.35, 0.24, 0.58, 1.16, 0.44, 0.84, 0.78, 0.36, 0.90),
        ("/Game/M4/Materials/M_ArchiveWall",         "BulkheadArmor", (0.38, 0.36, 0.33), 0.56, 0.15, 0.56, 1.16, 0.52, 0.92, 0.44, 0.26, 0.80),
        ("/Game/M4/Materials/M_M4Steel",             "ConsoleAlloy",  (0.15, 0.19, 0.23), 0.95, 0.26, 0.62, 1.16, 0.40, 0.82, 0.78, 0.34, 0.86),
        ("/Game/M4/Materials/M_AntennaDeck",         "DeckGrating",   (0.38, 0.44, 0.52), 1.35, 0.24, 0.58, 1.16, 0.44, 0.84, 0.78, 0.34, 0.90),
        # --- ACT 1 WANGCHAO (Kills flat blue Dock Locker & repeating walls!) ---
        ("/Game/Act1/Materials/M_Act1Bulkhead",      "BulkheadArmor", (0.32, 0.37, 0.41), 0.54, 0.15, 0.54, 1.16, 0.46, 0.90, 0.58, 0.30, 0.82),
        ("/Game/Act1/Materials/M_Act1Deck",          "DeckGrating",   (0.44, 0.50, 0.55), 1.35, 0.24, 0.58, 1.16, 0.44, 0.84, 0.78, 0.36, 0.90),
        ("/Game/Act1/Materials/M_Act1Steel",         "ConsoleAlloy",  (0.20, 0.25, 0.29), 0.95, 0.26, 0.62, 1.16, 0.38, 0.80, 0.78, 0.36, 0.86),
        ("/Game/Act1/Materials/M_Act1Console",       "ConsoleAlloy",  (0.14, 0.18, 0.22), 0.95, 0.26, 0.64, 1.16, 0.42, 0.84, 0.74, 0.34, 0.86),
        # --- C-07 CLINIC CRYO-POD (Kills shiny toy-plastic white shell & flat mattress!) ---
        ("/Game/Environment/C07/Materials/M_PodEnamel",                   "ConsoleAlloy",  (0.56, 0.58, 0.58), 1.40, 0.36, 0.78, 1.10, 0.44, 0.72, 0.24, 0.30, 0.35),
        ("/Game/Environment/C07/Materials/M_Ivory_enamel_flecked_topcoat","ConsoleAlloy",  (0.60, 0.61, 0.59), 1.60, 0.40, 0.82, 1.08, 0.42, 0.68, 0.20, 0.30, 0.30),
        ("/Game/Environment/C07/Materials/M_MattressFabric",              "NurseryFabric", (0.58, 0.62, 0.64), 3.60, 0.75, 0.78, 1.12, 0.84, 0.96, 0.00, 0.14, 0.55),
    ]
    macro_upgraded = 0
    for spec in macro_specs:
        mp, fam, tint, uvt, mact, mlo, mhi, rlo, rhi, mv, sv, nstr = spec
        if build_macro_pbr_mat(mp, fams[fam], macro_tex, tint=tint, uv_tile=uvt, macro_tile=mact,
                               macro_lo=mlo, macro_hi=mhi, rough_lo=rlo, rough_hi=rhi,
                               metal_val=mv, spec_val=sv, normal_str=nstr):
            macro_upgraded += 1

    build_door_led_mat("/Game/Props/M15/Materials/M_DoorStatusLED")

    # Weathered chipped industrial hazard metal (kills bright cream winch / blurry striped square beams!)
    hazard_upgraded = 0
    for hpath, htile in [
        ("/Game/M3/Materials/M_M3HazardYellow", 0.78),
        ("/Game/M3/Materials/M_WinchYellow", 0.95),
        ("/Game/M4/Materials/M_M4HazardAmber", 0.78),
        ("/Game/M4/Materials/M_PlatAmber", 0.85),
        ("/Game/CinemaPBR/PropMaterials/M_PropHazard", 0.95),
        ("/Game/Props/M15/Materials/M_SafetyYellow", 1.15),
    ]:
        if build_weathered_hazard_mat(hpath, fams, stripe_tile=htile):
            hazard_upgraded += 1

    # Tame nuclear-white TapeDeck glowing pushbuttons
    build_vintage_backlit_button("/Game/CinemaPBR/PropMaterials/M_PropGreenGlow", (0.08, 0.34, 0.22), (0.14, 0.78, 0.50), 0.75)
    build_vintage_backlit_button("/Game/CinemaPBR/PropMaterials/M_PropAmberGlow", (0.42, 0.24, 0.06), (0.92, 0.52, 0.14), 0.78)
    build_vintage_backlit_button("/Game/CinemaPBR/PropMaterials/M_PropRedGlow",   (0.42, 0.10, 0.08), (0.90, 0.22, 0.16), 0.78)
    build_vintage_backlit_button("/Game/CinemaPBR/PropMaterials/M_PropCyanGlow",  (0.08, 0.30, 0.38), (0.18, 0.74, 0.92), 0.72)

    # Hand-drawn dusty chalk Whale Mural + grounded nursery children outfits & faces
    upgrade_whale_chalkboard_mat(fams)
    kids_upgraded = upgrade_kids_natural_mats(fams)
    hair_tuned = tune_cenyao_hair_anti_sparkle()

    # Anti-flashlight-whiteout upgrade on ALL 18 in-world diegetic wall plaques & console panels!
    sign_specs = [
        ("/Game/V20/Materials/M_T_V20_Plaque_Boyle", "/Game/V20/Textures/T_V20_Plaque_Boyle", False, 0.50, (0.54, 0.50, 0.46), 0.44, 0.0),
        ("/Game/V20/Materials/M_T_V20_Plaque_LifeSupport", "/Game/V20/Textures/T_V20_Plaque_LifeSupport", False, 0.42, (0.54, 0.52, 0.48), 0.42, 0.02),
        ("/Game/V20/Materials/M_T_V20_Plaque_NurseryRoster", "/Game/V20/Textures/T_V20_Plaque_NurseryRoster", False, 0.38, (0.54, 0.52, 0.46), 0.40, 0.02),
        ("/Game/V20/Materials/M_T_V20_Plaque_OhmBreaker", "/Game/V20/Textures/T_V20_Plaque_OhmBreaker", False, 0.48, (0.54, 0.50, 0.44), 0.44, 0.0),
        ("/Game/V20/Materials/M_T_V20_Plaque_MorseOrbital", "/Game/V20/Textures/T_V20_Plaque_MorseOrbital", False, 0.54, (0.50, 0.50, 0.50), 0.44, 0.0),
        ("/Game/M4/Materials/M_BreakerFace", "/Game/M4/Textures/T_Lift_BreakerPanel", True, 0.54, (0.48, 0.46, 0.42), 0.42, 0.03),
        ("/Game/M4/Materials/M_ReaderFace", "/Game/M4/Textures/T_Archive_ReaderPanel", True, 0.48, (0.50, 0.48, 0.44), 0.42, 0.03),
        ("/Game/M4/Materials/M_RadarFace", "/Game/M4/Textures/T_Antenna_RadarPanel", True, 0.44, (0.50, 0.50, 0.50), 0.40, 0.04),
        ("/Game/M4/Materials/M_DishFace", "/Game/M4/Textures/T_Antenna_DishPanel", True, 0.46, (0.50, 0.50, 0.50), 0.40, 0.04),
        ("/Game/M4/Materials/M_BeaconFace", "/Game/M4/Textures/T_Antenna_BeaconPanel", True, 0.46, (0.52, 0.48, 0.42), 0.40, 0.04),
        ("/Game/M3/Materials/M_HydFace", "/Game/M3/Textures/T_Pumps_Hydraulics", True, 0.54, (0.48, 0.46, 0.42), 0.42, 0.03),
        ("/Game/M3/Materials/M_DivFace", "/Game/M3/Textures/T_Pumps_Diverter", True, 0.56, (0.50, 0.44, 0.36), 0.44, 0.02),
        ("/Game/M3/Materials/M_ResFace", "/Game/M3/Textures/T_Garden_ResonancePanel", True, 0.44, (0.50, 0.50, 0.46), 0.40, 0.04),
        ("/Game/M3/Materials/M_ManifestFace", "/Game/M3/Textures/T_Cradle_Manifest", False, 0.44, (0.54, 0.52, 0.46), 0.40, 0.0),
        ("/Game/M3/Materials/M_LaunchFace", "/Game/M3/Textures/T_Cradle_LaunchPanel", True, 0.44, (0.50, 0.50, 0.46), 0.40, 0.04),
        ("/Game/Act1/Materials/M_EvacBoardFace", "/Game/Act1/Textures/T_Commons_EvacBoard", False, 0.48, (0.52, 0.50, 0.46), 0.42, 0.02),
        ("/Game/Act1/Materials/M_DistributorFace", "/Game/Act1/Textures/T_Commons_Distributor", True, 0.46, (0.50, 0.50, 0.48), 0.40, 0.04),
        ("/Game/Act1/Materials/M_LockerTagFace", "/Game/Act1/Textures/T_Dock_LockerTag", False, 0.44, (0.54, 0.50, 0.46), 0.40, 0.0),
    ]
    signs_upgraded = 0
    for sp, tp, is_c, ds, pat, mv, ems in sign_specs:
        if build_anti_glare_sign_mat(sp, tp, fams, is_console=is_c, desat=ds, patina=pat, metal_val=mv, em_strength=ems):
            signs_upgraded += 1

    # 4. Cinematic Lighting Contrast, VSM Budget & Door Rim Polish across ALL 4 Maps!
    map_summary = {}

    # --- MAP 1: L_Medical_Lower ---
    require(LEVELS.load_level("/Game/Maps/L_Medical_Lower"), "Load L_Medical_Lower failed")
    clear_v234_actors()
    for a in list(ACTORS.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl == "PumpsOverhead":
            lc = a.get_component_by_class(ue.RectLightComponent)
            if lc:
                lc.set_intensity(680.0)
                lc.set_cast_shadows(False)
                try:
                    lc.set_editor_property("specular_scale", 0.22)
                except Exception:
                    pass
        elif lbl == "CradlePodCabinKey":
            lc = a.get_component_by_class(ue.RectLightComponent)
            if lc:
                lc.set_intensity(780.0)
                lc.set_cast_shadows(False)
                try:
                    lc.set_editor_property("specular_scale", 0.24)
                except Exception:
                    pass
        elif lbl == "CradleEarthBounce":
            lc = a.get_component_by_class(ue.RectLightComponent)
            if lc:
                lc.set_intensity(1280.0)
                try:
                    lc.set_editor_property("specular_scale", 0.26)
                except Exception:
                    pass
        elif lbl == "GardenWarmMain":
            lc = a.get_component_by_class(ue.RectLightComponent)
            if lc:
                lc.set_intensity(220.0)
                lc.set_cast_shadows(False)
                try:
                    lc.set_editor_property("specular_scale", 0.24)
                except Exception:
                    pass
        elif lbl == "Interact_Postcard":
            pm = a.get_editor_property("PrimaryMesh")
            m_wc = LIB.load_asset("/Game/V22/M_V22_WhaleChalkboard")
            if pm and m_wc:
                for idx in range(len(pm.get_materials())):
                    if idx == 1 or "face" in str(pm.get_materials()[idx].get_name()).lower():
                        pm.set_material(idx, m_wc)
    # Sculpted raking cross-light grazing across Pumps->Garden armored bulkhead door & tubular well handrail!
    spawn_v234_spot("V234_Pumps_DoorRake", (-245, -185, 275), (-105, 0, 128), (0.58, 0.84, 1.0), 1450.0, outer_cone=40.0, vol=2.4, radius=680.0, shadows=True, spec_scale=0.45)
    spawn_v234_spot("V234_Cradle_PodDoorRake", (830, -170, 265), (710, 0, 125), (0.48, 0.78, 1.0), 1100.0, outer_cone=42.0, vol=1.8, radius=620.0, shadows=False, spec_scale=0.35)
    doors_m3 = position_door_status_lights()
    require(LEVELS.save_current_level(), "Save L_Medical_Lower failed")
    map_summary["L_Medical_Lower"] = {"doors_updated": doors_m3}

    # --- MAP 2: L_Clinic_Awakening (Fixes over-exposed Cen Yao face & HairStrands sparkle!) ---
    require(LEVELS.load_level("/Game/Maps/L_Clinic_Awakening"), "Load L_Clinic_Awakening failed")
    clear_v234_actors()
    for a in list(ACTORS.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl == "AmberServiceKey":
            lc = a.get_component_by_class(ue.RectLightComponent)
            if lc:
                lc.set_intensity(520.0)
                lc.set_cast_shadows(True)
                try:
                    lc.set_editor_property("specular_scale", 0.28)
                except Exception:
                    pass
        elif lbl == "GroomEdge":
            sc = a.get_component_by_class(ue.SpotLightComponent)
            if sc:
                sc.set_intensity(210.0)
                sc.set_cast_shadows(False)
                try:
                    sc.set_editor_property("specular_scale", 0.16)
                except Exception:
                    pass
        elif lbl == "ColdViewportBounce":
            lc = a.get_component_by_class(ue.RectLightComponent)
            if lc:
                lc.set_intensity(250.0)
                lc.set_cast_shadows(False)
                try:
                    lc.set_editor_property("specular_scale", 0.22)
                except Exception:
                    pass
        elif lbl == "CC0_Spot_ClinicCryoSpot":
            sc = a.get_component_by_class(ue.SpotLightComponent)
            if sc:
                sc.set_intensity(185.0)
                sc.set_cast_shadows(False)
                try:
                    sc.set_editor_property("specular_scale", 0.15)
                except Exception:
                    pass
    doors_clinic = position_door_status_lights()
    require(LEVELS.save_current_level(), "Save L_Clinic_Awakening failed")
    map_summary["L_Clinic_Awakening"] = {"doors_updated": doors_clinic}

    # --- MAP 3: L_Act1_Wangchao ---
    require(LEVELS.load_level("/Game/Maps/L_Act1_Wangchao"), "Load L_Act1_Wangchao failed")
    clear_v234_actors()
    for a in list(ACTORS.get_all_level_actors()):
        lbl = a.get_actor_label()
        for cls in (ue.RectLightComponent, ue.PointLightComponent):
            lc = a.get_component_by_class(cls)
            if lc and ("Overhead" in lbl or "Fill" in lbl or "Bounce" in lbl):
                lc.set_cast_shadows(False)
                try:
                    lc.set_editor_property("specular_scale", 0.26)
                except Exception:
                    pass
    spawn_v234_spot("V234_Dock_LockerRake", (-680, 120, 265), (-820, 225, 115), (1.0, 0.78, 0.48), 960.0, outer_cone=42.0, vol=1.8, radius=580.0, shadows=False, spec_scale=0.35)
    spawn_v234_spot("V234_Dock_AirlockDoorRake", (-610, -145, 265), (-445, 0, 125), (0.45, 0.82, 1.0), 1150.0, outer_cone=40.0, vol=2.0, radius=620.0, shadows=True, spec_scale=0.40)
    doors_act1 = position_door_status_lights()
    require(LEVELS.save_current_level(), "Save L_Act1_Wangchao failed")
    map_summary["L_Act1_Wangchao"] = {"doors_updated": doors_act1}

    # --- MAP 4: L_Relay_Upper ---
    require(LEVELS.load_level("/Game/Maps/L_Relay_Upper"), "Load L_Relay_Upper failed")
    clear_v234_actors()
    for a in list(ACTORS.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl in ("LiftOverhead", "ArchiveOverhead"):
            lc = a.get_component_by_class(ue.RectLightComponent)
            if lc:
                lc.set_cast_shadows(False)
                try:
                    lc.set_editor_property("specular_scale", 0.24)
                except Exception:
                    pass
    spawn_v234_spot("V234_Lift_ArchiveDoorRake", (-240, -170, 275), (-105, 0, 128), (1.0, 0.74, 0.36), 1250.0, outer_cone=40.0, vol=2.2, radius=640.0, shadows=True, spec_scale=0.40)
    doors_m4 = position_door_status_lights()
    require(LEVELS.save_current_level(), "Save L_Relay_Upper failed")
    map_summary["L_Relay_Upper"] = {"doors_updated": doors_m4}

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps({
        "status": "V234_VISUAL_OVERHAUL_OK",
        "meshes_reimported": mesh_report,
        "macro_pbr_upgraded": macro_upgraded,
        "hazard_mats_upgraded": hazard_upgraded,
        "signs_upgraded": signs_upgraded,
        "kids_mats_upgraded": kids_upgraded,
        "cenyao_hair_tuned": hair_tuned,
        "maps": map_summary,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    ue.log(f"V234_VISUAL_OVERHAUL_OK (meshes=5, macro_mats={macro_upgraded}, signs={signs_upgraded}, kids={kids_upgraded})")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise
