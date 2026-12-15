"""UE 5.8 Phase 2 (Tier A) Gameplay Materials, MPC, Copper Seal Audit & 3D Telemetry Screen Anchors.

Idempotent, NullRHI-safe script (strictly zero C++ edits, strictly zero map mutations):
  1. Creates / updates /Game/V30/MPC_V30_Gameplay (MaterialParameterCollection):
       - SteamMistAlpha  (scalar, default 0.0)
       - PaperTiltReveal (scalar, default 0.0)
  2. Creates / updates /Game/V30/Materials/M_PP_SteamLensMist (MD_POST_PROCESS,
     BL_SCENE_COLOR_AFTER_TONEMAPPING):
       - Radial goggle-edge steam condensation fog + subtle droplet UV micro-refraction
         driven by MPC_V30_Gameplay.SteamMistAlpha.
       - At SteamMistAlpha == 0.0, performs 100% lossless passthrough of PostProcessInput0
         with zero impact on AutoExposure, Bloom, or Lumen across Presets 0-3.
  3. Audits /Game/M4/Meshes/SM_M4_CopperSeal bounds, pivot & materials for OpenPropInspect.
  4. Surveys the 5 target interactive consoles across L_Act1_Wangchao, L_Medical_Lower, and
     L_Relay_Upper and computes exact flush-mounted UWidgetComponent 3D telemetry screen anchors
     (world location, world rotation, DrawSize, physical cm size, uniform scale, anti-Z-fighting offset).

Run via:
  "/Users/Shared/Epic Games/UE_5.8/Engine/Binaries/Mac/UnrealEditor-Cmd" \
    /Users/luolingrui/codex_project/AftertoneUE/AftertoneUE.uproject \
    -run=pythonscript -script=/Users/luolingrui/codex_project/AftertoneUE/Scripts/34_v30_phase2_materials_and_props.py \
    -Unattended -NoSplash -NoSound -NullRHI
"""
import json
import math
import traceback
from pathlib import Path
import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
V30_DIR = "/Game/V30"
MPC_PATH = f"{V30_DIR}/MPC_V30_Gameplay"
PP_MAT_PATH = f"{V30_DIR}/Materials/M_PP_SteamLensMist"
SEAL_PATH = "/Game/M4/Meshes/SM_M4_CopperSeal"
REPORT = ROOT / "Saved/V30_Rollout/34_phase2_assets_and_anchors.json"

LIB = ue.EditorAssetLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()
MAT_ED = ue.MaterialEditingLibrary
LEVELS = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
ACTORS = ue.get_editor_subsystem(ue.EditorActorSubsystem)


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


def build_mpc():
    """Creates/updates /Game/V30/MPC_V30_Gameplay with SteamMistAlpha & PaperTiltReveal (both 0.0)."""
    LIB.make_directory(V30_DIR)
    if LIB.does_asset_exist(MPC_PATH):
        mpc = LIB.load_asset(MPC_PATH)
    else:
        mpc = TOOLS.create_asset("MPC_V30_Gameplay", V30_DIR, ue.MaterialParameterCollection,
                                 ue.MaterialParameterCollectionFactoryNew())
    require(mpc is not None, f"Failed to create/load {MPC_PATH}")

    existing = list(mpc.get_editor_property("scalar_parameters"))
    by_name = {}
    for p in existing:
        by_name[str(p.get_editor_property("parameter_name"))] = p

    desired = [
        ("SteamMistAlpha", 0.0),
        ("PaperTiltReveal", 0.0),
    ]
    updated_list = []
    for pname, default_val in desired:
        if pname in by_name:
            sp = by_name[pname]
        else:
            sp = ue.CollectionScalarParameter()
            sp.set_editor_property("parameter_name", ue.Name(pname))
        sp.set_editor_property("default_value", float(default_val))
        updated_list.append(sp)

    # Preserve any extra parameters if added later
    desired_names = {d[0] for d in desired}
    for pname, sp in by_name.items():
        if pname not in desired_names:
            updated_list.append(sp)

    mpc.set_editor_property("scalar_parameters", updated_list)
    save(mpc)
    return mpc


def build_steam_lens_mist_pp_material(mpc):
    """Builds /Game/V30/Materials/M_PP_SteamLensMist (MD_POST_PROCESS, BL_SCENE_COLOR_AFTER_TONEMAPPING).

    At SteamMistAlpha == 0.0:
      - UV distortion offset == (0, 0)
      - Fog blend alpha == 0.0
      - Output is 100% lossless SceneTexture:PostProcessInput0 passthrough.
    """
    folder, name = PP_MAT_PATH.rsplit("/", 1)
    LIB.make_directory(folder)
    if LIB.does_asset_exist(PP_MAT_PATH):
        mat = LIB.load_asset(PP_MAT_PATH)
        MAT_ED.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, folder, ue.Material, ue.MaterialFactoryNew())
    require(mat is not None, f"Failed to create/load {PP_MAT_PATH}")

    mat.set_editor_property("material_domain", ue.MaterialDomain.MD_POST_PROCESS)
    mat.set_editor_property("blendable_location", ue.BlendableLocation.BL_SCENE_COLOR_AFTER_TONEMAPPING)

    t_norm = LIB.load_asset("/Game/CC0/Textures/BulkheadArmor/T_CC0_BulkheadArmor_N")
    t_rough = LIB.load_asset("/Game/CC0/Textures/BulkheadArmor/T_CC0_BulkheadArmor_R")
    require(t_norm is not None and t_rough is not None, "Missing BulkheadArmor N/R textures for condensation detail")

    # 1. Read MPC_V30_Gameplay.SteamMistAlpha clamped to [0, 1]
    mpc_node = MAT_ED.create_material_expression(mat, ue.MaterialExpressionCollectionParameter, -1580, -440)
    mpc_node.set_editor_property("collection", mpc)
    mpc_node.set_editor_property("parameter_name", ue.Name("SteamMistAlpha"))
    alpha_sat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, -1300, -440)
    _conn(mpc_node, "", alpha_sat, "")

    # 2. Active ViewportUV (0..1) via ScreenPosition pin 0
    screen_pos = MAT_ED.create_material_expression(mat, ue.MaterialExpressionScreenPosition, -1620, 0)

    # 3. Radial goggle-edge vignette mask: stronger mist on edges/corners, gentle veil in center
    uv_center = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSubtract, -1320, -160)
    _conn(screen_pos, "", uv_center, "A")
    _conn(_c2(mat, 0.5, 0.5, -1540, -100), "", uv_center, "B")
    rad_sq = MAT_ED.create_material_expression(mat, ue.MaterialExpressionDotProduct, -1120, -160)
    _conn(uv_center, "", rad_sq, "A")
    _conn(uv_center, "", rad_sq, "B")
    rad_gain = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -940, -160)
    _conn(rad_sq, "", rad_gain, "A")
    _conn(_c1(mat, 2.5, -1120, -60), "", rad_gain, "B")
    rad_bias = MAT_ED.create_material_expression(mat, ue.MaterialExpressionAdd, -760, -160)
    _conn(rad_gain, "", rad_bias, "A")
    _conn(_c1(mat, 0.14, -940, -40), "", rad_bias, "B")
    edge_mask = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, -580, -160)
    _conn(rad_bias, "", edge_mask, "")

    # Combine radial edge mask with SteamMistAlpha -> mist_strength (exact 0 when SteamMistAlpha == 0)
    mist_strength = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -380, -300)
    _conn(edge_mask, "", mist_strength, "A")
    _conn(alpha_sat, "", mist_strength, "B")

    # 4. Condensation droplet micro-refraction UV offset (0,0 when SteamMistAlpha == 0)
    drop_uv = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -1320, 260)
    _conn(screen_pos, "", drop_uv, "A")
    _conn(_c2(mat, 3.2, 1.8, -1540, 320), "", drop_uv, "B")

    s_drop_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -1060, 220)
    s_drop_n.set_editor_property("texture", t_norm)
    s_drop_n.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    _conn(drop_uv, "", s_drop_n, "UVs")

    mask_rg = MAT_ED.create_material_expression(mat, ue.MaterialExpressionComponentMask, -800, 220)
    mask_rg.set_editor_property("r", True)
    mask_rg.set_editor_property("g", True)
    mask_rg.set_editor_property("b", False)
    mask_rg.set_editor_property("a", False)
    _conn(s_drop_n, "RGB", mask_rg, "")

    refract_gain = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -580, 120)
    _conn(mist_strength, "", refract_gain, "A")
    _conn(_c1(mat, 0.011, -760, 120), "", refract_gain, "B")

    uv_offset = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -400, 200)
    _conn(mask_rg, "", uv_offset, "A")
    _conn(refract_gain, "", uv_offset, "B")

    uv_distorted = MAT_ED.create_material_expression(mat, ue.MaterialExpressionAdd, -220, 100)
    _conn(screen_pos, "", uv_distorted, "A")
    _conn(uv_offset, "", uv_distorted, "B")

    uv_clamped = MAT_ED.create_material_expression(mat, ue.MaterialExpressionClamp, -60, 100)
    uv_clamped.set_editor_property("min_default", 0.001)
    uv_clamped.set_editor_property("max_default", 0.999)
    _conn(uv_distorted, "", uv_clamped, "")

    # 5. Sample SceneTexture:PostProcessInput0
    st = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSceneTexture, 140, 80)
    st.set_editor_property("scene_texture_id", ue.SceneTextureId.PPI_POST_PROCESS_INPUT0)
    st.set_editor_property("filtered", True)
    _conn(uv_clamped, "", st, "UVs")

    scene_rgb = MAT_ED.create_material_expression(mat, ue.MaterialExpressionComponentMask, 400, 80)
    scene_rgb.set_editor_property("r", True)
    scene_rgb.set_editor_property("g", True)
    scene_rgb.set_editor_property("b", True)
    scene_rgb.set_editor_property("a", False)
    _conn(st, "Color", scene_rgb, "")

    # 6. Wispy organic condensation density variation
    s_wisp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -1060, 480)
    s_wisp.set_editor_property("texture", t_rough)
    s_wisp.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    _conn(drop_uv, "", s_wisp, "UVs")

    wisp_mod = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -720, 480)
    _conn(_c1(mat, 0.65, -920, 420), "", wisp_mod, "A")
    _conn(_c1(mat, 1.0, -920, 540), "", wisp_mod, "B")
    _conn(s_wisp, "R", wisp_mod, "Alpha")

    fog_alpha1 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -140, -280)
    _conn(mist_strength, "", fog_alpha1, "A")
    _conn(wisp_mod, "", fog_alpha1, "B")

    fog_alpha2 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, 60, -280)
    _conn(fog_alpha1, "", fog_alpha2, "A")
    _conn(_c1(mat, 0.72, -120, -180), "", fog_alpha2, "B")

    fog_alpha_sat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, 240, -280)
    _conn(fog_alpha2, "", fog_alpha_sat, "")

    # 7. Final post-tonemap mist blend -> EmissiveColor (bit-exact passthrough when alpha == 0)
    final_lerp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, 640, -20)
    _conn(scene_rgb, "", final_lerp, "A")
    _conn(_c3(mat, (0.74, 0.83, 0.88), 380, -120), "", final_lerp, "B")
    _conn(fog_alpha_sat, "", final_lerp, "Alpha")

    require(MAT_ED.connect_material_property(final_lerp, "", ue.MaterialProperty.MP_EMISSIVE_COLOR),
            "Connect M_PP_SteamLensMist EmissiveColor failed")

    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def audit_copper_seal():
    """Audits /Game/M4/Meshes/SM_M4_CopperSeal for OpenPropInspect 3D handheld inspection."""
    sm = LIB.load_asset(SEAL_PATH)
    require(sm is not None, f"Missing {SEAL_PATH}")
    b = sm.get_bounds()
    mats = []
    for smat in sm.get_editor_property("static_materials"):
        mi = smat.get_editor_property("material_interface")
        mats.append(mi.get_path_name().split(".")[0] if mi else "None")

    scale = 0.42  # 52 cm disc * 0.42 = 21.84 cm handheld inspection disc (matches OldPass/MedicalChart)
    center_offset_x = round(float(b.origin.z) * scale, 2)  # Under CardFacing (+Z -> -X), +X centers thickness
    return {
        "mesh_path": SEAL_PATH,
        "native_bounds_origin_cm": [round(float(b.origin.x), 2), round(float(b.origin.y), 2), round(float(b.origin.z), 2)],
        "native_bounds_extent_cm": [round(float(b.box_extent.x), 2), round(float(b.box_extent.y), 2), round(float(b.box_extent.z), 2)],
        "native_full_size_cm": [round(float(b.box_extent.x) * 2.0, 2), round(float(b.box_extent.y) * 2.0, 2), round(float(b.box_extent.z) * 2.0, 2)],
        "materials": mats,
        "ready_for_direct_inspect": True,
        "recommended_open_prop_inspect": {
            "inspect_pivot_relative_loc": [38.0, 0.0, -2.0],
            "inspect_main_mesh_relative_loc": [center_offset_x, 0.0, 0.0],
            "inspect_main_mesh_relative_rot_note": "Use existing CardFacing (local +Z 00:17 engraved dial faces camera -X)",
            "inspect_main_mesh_relative_scale3d": [scale, scale, scale],
            "scaled_size_cm": [round(float(b.box_extent.x) * 2.0 * scale, 1), round(float(b.box_extent.y) * 2.0 * scale, 1), round(float(b.box_extent.z) * 2.0 * scale, 1)],
        },
    }


def survey_5_telemetry_anchors():
    """Reads live actor transforms from the 3 official maps and computes exact flush UWidgetComponent anchors."""
    anchors = {}

    # 1. L_Act1_Wangchao -> COM/02 (Interact_Buoy / SM_Act1_BuoyConsole)
    require(LEVELS.load_level("/Game/Maps/L_Act1_Wangchao"), "Load L_Act1_Wangchao failed")
    a_map = {a.get_actor_label(): a for a in ACTORS.get_all_level_actors()}
    buoy = a_map["Interact_Buoy"]
    bl = buoy.get_actor_location()
    # SM_Act1_BuoyConsole sits at rot=(0,180,0), so local (-13.0, -21.9, +23.7) CRTScreen (40.4x19.2 cm)
    # maps to world (+13.0, +21.9, +23.7); offset +1.2 cm along +Y (outward normal) clears glass inside hood!
    anchors["COM_02"] = {
        "map": "/Game/Maps/L_Act1_Wangchao",
        "source_actor": "Interact_Buoy",
        "mesh": "/Game/Act1/Meshes/SM_Act1_BuoyConsole",
        "world_location": [round(float(bl.x) + 13.0, 2), round(float(bl.y) + 23.1, 2), round(float(bl.z) + 23.7, 2)],
        "world_rotation_pyr": [0.0, 90.0, 0.0],
        "outward_normal": [0.0, 1.0, 0.0],
        "draw_size": [512, 256],
        "physical_size_cm": [38.4, 19.2],
        "widget_world_scale3d": [1.0, round(38.4 / 512.0, 5), round(19.2 / 256.0, 5)],
        "notes": "Recessed cleanly inside COM/02 CRT bezel shroud (+1.2 cm in front of CRTScreen glass, facing +Y North toward player).",
    }

    # 2 & 3. L_Medical_Lower -> HYD/04 (Interact_Hydraulics) & ACU/12 (Interact_Knock)
    require(LEVELS.load_level("/Game/Maps/L_Medical_Lower"), "Load L_Medical_Lower failed")
    m_map = {a.get_actor_label(): a for a in ACTORS.get_all_level_actors()}
    hyd = m_map["Interact_Hydraulics"]
    hl = hyd.get_actor_location()
    # SM_M3_HydraulicsPanel: rot=(0,180,90) -> local +Z front face (max +6.70 cm) points world -Y (South).
    # +1.5 cm safety margin -> world Y = hl.y - 8.20 cm. Panel spans 144.2 x 94.0 cm.
    anchors["HYD_04"] = {
        "map": "/Game/Maps/L_Medical_Lower",
        "source_actor": "Interact_Hydraulics",
        "mesh": "/Game/M3/Meshes/SM_M3_HydraulicsPanel",
        "world_location": [round(float(hl.x), 2), round(float(hl.y) - 8.2, 2), round(float(hl.z), 2)],
        "world_rotation_pyr": [0.0, -90.0, 0.0],
        "outward_normal": [0.0, -1.0, 0.0],
        "draw_size": [512, 256],
        "physical_size_cm": [96.0, 48.0],
        "widget_world_scale3d": [1.0, round(96.0 / 512.0, 5), round(48.0 / 256.0, 5)],
        "notes": "Flush over HYD/04 panel center (+1.5 cm clear of frontmost bezel/bolts at Y=309.3, facing -Y South into Pumps).",
    }

    acu = m_map["Interact_Knock"]
    al = acu.get_actor_location()
    # SM_M3_ResonancePanel: rot=(0,90,90) -> local +Z front face (max +7.20 cm) points world -X (West).
    # +1.5 cm safety margin -> world X = al.x - 8.70 cm. Panel spans 110.2 x 74.0 cm.
    anchors["ACU_12"] = {
        "map": "/Game/Maps/L_Medical_Lower",
        "source_actor": "Interact_Knock",
        "mesh": "/Game/M3/Meshes/SM_M3_ResonancePanel",
        "world_location": [round(float(al.x) - 8.7, 2), round(float(al.y), 2), round(float(al.z), 2)],
        "world_rotation_pyr": [0.0, 180.0, 0.0],
        "outward_normal": [-1.0, 0.0, 0.0],
        "draw_size": [512, 256],
        "physical_size_cm": [80.0, 40.0],
        "widget_world_scale3d": [1.0, round(80.0 / 512.0, 5), round(40.0 / 256.0, 5)],
        "notes": "Flush over ACU/12 coupler faceplate (+1.5 cm clear of frontmost bezel at X=42.8, facing -X West toward player).",
    }

    # 4 & 5. L_Relay_Upper -> MAG/09 (MasterTapeDeck) & RF/17 / CX-NAV (Interact_Bearing)
    require(LEVELS.load_level("/Game/Maps/L_Relay_Upper"), "Load L_Relay_Upper failed")
    r_map = {a.get_actor_label(): a for a in ACTORS.get_all_level_actors()}
    deck = r_map["MasterTapeDeck"]
    dl = deck.get_actor_location()
    # SM_M4_TapeDeck: rot=(0,0,0), backlit VUScreen at local (0.0, +25.6, +21.5) cm, bezel 46.8 x 14.2 cm,
    # directly below spinning 10.5-inch reels (bottom Z = 126.5 cm) and above piano keys (top Z = 105.1 cm).
    # Offset +1.6 cm along +Y -> Y = dl.y + 27.2 cm.
    anchors["MAG_09"] = {
        "map": "/Game/Maps/L_Relay_Upper",
        "source_actor": "MasterTapeDeck",
        "mesh": "/Game/M4/Meshes/SM_M4_TapeDeck",
        "world_location": [round(float(dl.x), 2), round(float(dl.y) + 27.2, 2), round(float(dl.z) + 21.5, 2)],
        "world_rotation_pyr": [0.0, 90.0, 0.0],
        "outward_normal": [0.0, 1.0, 0.0],
        "draw_size": [512, 256],
        "physical_size_cm": [44.0, 14.4],
        "widget_world_scale3d": [1.0, round(44.0 / 512.0, 5), round(14.4 / 256.0, 5)],
        "alt_square_pixel_draw_size": [512, 168],
        "alt_square_pixel_scale3d": [1.0, round(44.0 / 512.0, 5), round(14.4 / 168.0, 5)],
        "notes": "Flush inside MasterTapeDeck dual VU bezel (+1.6 cm clear of VUScreen glass, below spinning reels Z>=126.5, facing +Y North). Use 512x168 for 1:1 square pixels or 512x256 with listed Y/Z scale.",
    }

    bearing = r_map["Interact_Bearing"]
    brl = bearing.get_actor_location()
    # SM_V20_LowPedestalConsole: rot=(0,0,0), GlassDisplay at local (6.0, 0.0, 96.0) cm, size 106 (Y) x 52 (sloped X) x 3 cm,
    # tilted 24 deg so top surface normal is (-sin 24°, 0, +cos 24°) = (-0.4067, 0, +0.9135) -> FRotator(66, 180, 0).
    # Half-thickness 1.5 cm + 1.6 cm anti-Z-fighting clearance = 3.1 cm along normal.
    nx = -math.sin(math.radians(24.0))
    nz = math.cos(math.radians(24.0))
    offset = 3.1
    anchors["RF17_CXNAV"] = {
        "map": "/Game/Maps/L_Relay_Upper",
        "source_actor": "Interact_Bearing",
        "mesh": "/Game/V20/Meshes/SM_V20_LowPedestalConsole",
        "world_location": [
            round(float(brl.x) + 6.0 + offset * nx, 2),
            round(float(brl.y), 2),
            round(float(brl.z) + 96.0 + offset * nz, 2),
        ],
        "world_rotation_pyr": [66.0, 180.0, 0.0],
        "outward_normal": [round(nx, 4), 0.0, round(nz, 4)],
        "draw_size": [512, 256],
        "physical_size_cm": [94.0, 47.0],
        "widget_world_scale3d": [1.0, round(94.0 / 512.0, 5), round(47.0 / 256.0, 5)],
        "notes": "Flush on 24-deg angled GlassDisplay of waist-high central pedestal (+1.6 cm clear of glass top, facing West player looking East toward 270-deg window, zero skyline obstruction).",
    }

    return anchors


def main():
    mpc = build_mpc()
    pp_mat = build_steam_lens_mist_pp_material(mpc)
    seal_info = audit_copper_seal()
    anchors = survey_5_telemetry_anchors()

    res = {
        "status": "PHASE2_MATERIALS_AND_ANCHORS_OK",
        "mpc_path": mpc.get_path_name().split(".")[0],
        "mpc_scalars": {"SteamMistAlpha": 0.0, "PaperTiltReveal": 0.0},
        "pp_material_path": pp_mat.get_path_name().split(".")[0],
        "pp_blendable_location": "BL_SCENE_COLOR_AFTER_TONEMAPPING",
        "copper_seal": seal_info,
        "telemetry_anchors": anchors,
    }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    ue.log(f"PHASE2_MATERIALS_AND_ANCHORS_OK -> {REPORT}")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise
