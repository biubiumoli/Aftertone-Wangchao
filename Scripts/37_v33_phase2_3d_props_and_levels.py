"""
UE 5.8 NullRHI Idempotent Phase 2 (v3.3) Asset Importer, Material Upgrader & Level Prop Placer.
Run TWICE in NullRHI to prove 100% idempotency and 0 errors / 0 warnings!

What it does:
  1. Updates /Game/V30/MPC_V30_Gameplay with ClinicWingPower (1.0) & LiftWingPower (1.0)
     (preserving SteamMistAlpha=0.0 and PaperTiltReveal=0.0).
  2. Imports all 8 procedural textures from RawAssets/V33/Textures -> /Game/V33/Textures.
  3. Upgrades /Game/CinemaPBR/PropMaterials/M_PropSealFace to dynamic graphite rubbing reveal
     driven by MPC_V30_Gameplay.PaperTiltReveal (0% dim bronze -> 50% charcoal smear -> 100% 00:17 relief).
  4. Upgrades /Game/Act1/Materials/M_CableMedicalGreen and M_CableRelayAmber so their emissive
     output multiplies by MPC_V30_Gameplay.ClinicWingPower / LiftWingPower for instant opposite-wing blackout!
  5. Creates v3.3 display/emissive materials in /Game/V33/Materials/ and imports all 13 FBX meshes
     from RawAssets/V33/Meshes -> /Game/V33/Meshes with deterministic slot wiring.
  6. Idempotently places all V33_* 3D interactive prop actors across:
       - /Game/Maps/L_Act1_Wangchao  (Dual-bay cell slot housing, animated cell, lock beacons, tape deck reels)
       - /Game/Maps/L_Medical_Lower  (HYD/04 3D twin-cylinder manifold, 3 fluid columns, 2 gauges+needles, lock beacon)
       - /Game/Maps/L_Relay_Upper    (PWR/06 4-lug copper busbar, 4 knife switches, megohmmeter probe+needle, blue arc)
     All auxiliary beacons/columns/needles/sparks/lights enforce cast_shadow=False (0 VSM overhead!).
"""
import json
import re
from pathlib import Path
import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
TEX_RAW = ROOT / "RawAssets/V33/Textures"
MESH_RAW = ROOT / "RawAssets/V33/Meshes"
V33_TEX = "/Game/V33/Textures"
V33_MAT = "/Game/V33/Materials"
V33_MESH = "/Game/V33/Meshes"
MPC_PATH = "/Game/V30/MPC_V30_Gameplay"
SEAL_MAT_PATH = "/Game/CinemaPBR/PropMaterials/M_PropSealFace"
REPORT = ROOT / "Saved/V33/37_v33_assets_and_levels.json"

LIB = ue.EditorAssetLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()
MAT_ED = ue.MaterialEditingLibrary
LEVELS = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
UNREAL_ED = ue.get_editor_subsystem(ue.UnrealEditorSubsystem)
ACTORS = ue.get_editor_subsystem(ue.EditorActorSubsystem)


def require(cond, msg):
    if not cond:
        raise RuntimeError(msg)


def save(asset):
    path = asset.get_path_name().split(".")[0]
    require(LIB.save_asset(path, False), f"Failed to save {path}")


def token(s):
    return re.sub(r"[^a-z0-9]+", "", str(s).lower())


def _c1(mat, val, x, y):
    c = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant, x, y)
    c.set_editor_property("r", float(val))
    return c


def _c3(mat, rgb, x, y):
    c = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant3Vector, x, y)
    c.set_editor_property("constant", ue.LinearColor(float(rgb[0]), float(rgb[1]), float(rgb[2]), 1.0))
    return c


def _tex(mat, tex_asset, x, y, normal=False):
    n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, x, y)
    n.set_editor_property("texture", tex_asset)
    if normal:
        n.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    return n


def _conn(src, src_pin, dst, dst_pin):
    ok = MAT_ED.connect_material_expressions(src, src_pin, dst, dst_pin)
    require(ok, f"Pin connect failed: {src.get_class().get_name()}.{src_pin} -> {dst.get_class().get_name()}.{dst_pin}")


def _conn_prop(src, src_pin, mat, prop):
    ok = MAT_ED.connect_material_property(src, src_pin, prop)
    require(ok, f"Property connect failed: {src.get_class().get_name()}.{src_pin} -> {prop}")


def update_mpc():
    mpc = LIB.load_asset(MPC_PATH)
    require(mpc is not None, f"Missing {MPC_PATH}")
    existing = {str(p.get_editor_property("parameter_name")): p for p in mpc.get_editor_property("scalar_parameters")}
    desired = [
        ("SteamMistAlpha", 0.0),
        ("PaperTiltReveal", 0.0),
        ("ClinicWingPower", 1.0),
        ("LiftWingPower", 1.0),
    ]
    out = []
    for pname, dval in desired:
        sp = existing.get(pname)
        if sp is None:
            sp = ue.CollectionScalarParameter()
            sp.set_editor_property("parameter_name", ue.Name(pname))
        sp.set_editor_property("default_value", float(dval))
        out.append(sp)
    desired_names = {d[0] for d in desired}
    for pname, sp in existing.items():
        if pname not in desired_names:
            out.append(sp)
    mpc.set_editor_property("scalar_parameters", out)
    save(mpc)
    print(f"  [OK] Updated {MPC_PATH} with {len(out)} scalar params")
    return mpc


def import_texture(src_path: Path, dest_dir: str, srgb: bool, normal: bool = False):
    LIB.make_directory(dest_dir)
    task = ue.AssetImportTask()
    task.filename = str(src_path)
    task.destination_path = dest_dir
    task.destination_name = src_path.stem
    task.replace_existing = True
    task.automated = True
    task.save = False
    TOOLS.import_asset_tasks([task])
    asset_path = f"{dest_dir}/{src_path.stem}"
    t = LIB.load_asset(asset_path)
    require(t is not None, f"Failed to import texture {src_path}")
    t.set_editor_property("srgb", bool(srgb))
    if normal:
        t.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_NORMALMAP)
    elif not srgb:
        t.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_MASKS)
    save(t)
    return t


def import_mesh(src_path: Path, dest_dir: str):
    LIB.make_directory(dest_dir)
    opts = ue.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.auto_generate_collision = False
    opts.static_mesh_import_data.generate_lightmap_u_vs = False

    task = ue.AssetImportTask()
    task.filename = str(src_path)
    task.destination_path = dest_dir
    task.destination_name = src_path.stem
    task.replace_existing = True
    task.automated = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])
    asset_path = f"{dest_dir}/{src_path.stem}"
    sm = LIB.load_asset(asset_path)
    require(sm is not None, f"Failed to import static mesh {src_path}")
    return sm


def get_or_create_mat(mat_path: str):
    folder, name = mat_path.rsplit("/", 1)
    LIB.make_directory(folder)
    if LIB.does_asset_exist(mat_path):
        m = LIB.load_asset(mat_path)
        MAT_ED.delete_all_material_expressions(m)
    else:
        m = TOOLS.create_asset(name, folder, ue.Material, ue.MaterialFactoryNew())
    require(m is not None, f"Failed to create/load material {mat_path}")
    return m


def build_copper_seal_dynamic_material(mpc, tex):
    """Upgrade M_PropSealFace to dynamic graphite rubbing driven by MPC_V30_Gameplay.PaperTiltReveal."""
    mat = get_or_create_mat(SEAL_MAT_PATH)
    mat.set_editor_property("two_sided", False)

    # Read MPC_V30_Gameplay.PaperTiltReveal -> P in [0, 1]
    mpc_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionCollectionParameter, -1420, -260)
    mpc_n.set_editor_property("collection", mpc)
    mpc_n.set_editor_property("parameter_name", ue.Name("PaperTiltReveal"))
    p_sat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, -1180, -260)
    _conn(mpc_n, "", p_sat, "")

    # Sample rub mask (R channel), unrubbed bronze, full charcoal-graphite reveal & normal map
    t_mask = _tex(mat, tex["T_V33_CopperRubMask"], -1420, 40)
    t_unrub = _tex(mat, tex["T_V33_CopperUnrubbed"], -980, -560)
    t_rev = _tex(mat, tex["T_V33_CopperGraphiteReveal"], -980, -340)
    t_norm = _tex(mat, tex["T_V33_CopperGraphite_N"], -620, 440, normal=True)

    # SweepAlpha = saturate((P * 1.18 - RubMask.R) * 6.5) * saturate(P * 12.0)
    p_boost = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -980, -140)
    _conn(p_sat, "", p_boost, "A")
    _conn(_c1(mat, 1.18, -1160, -100), "", p_boost, "B")

    diff = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSubtract, -800, -60)
    _conn(p_boost, "", diff, "A")
    _conn(t_mask, "R", diff, "B")

    sharp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -640, -60)
    _conn(diff, "", sharp, "A")
    _conn(_c1(mat, 6.5, -800, 60), "", sharp, "B")

    sweep_sat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, -480, -60)
    _conn(sharp, "", sweep_sat, "")

    zero_mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -980, 180)
    _conn(p_sat, "", zero_mul, "A")
    _conn(_c1(mat, 12.0, -1160, 220), "", zero_mul, "B")
    zero_gate = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, -780, 180)
    _conn(zero_mul, "", zero_gate, "")

    rub_alpha = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -320, 20)
    _conn(sweep_sat, "", rub_alpha, "A")
    _conn(zero_gate, "", rub_alpha, "B")

    # BaseColor = lerp(Unrubbed, GraphiteReveal, RubAlpha)
    bc_lerp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -140, -420)
    _conn(t_unrub, "", bc_lerp, "A")
    _conn(t_rev, "", bc_lerp, "B")
    _conn(rub_alpha, "", bc_lerp, "Alpha")
    _conn_prop(bc_lerp, "", mat, ue.MaterialProperty.MP_BASE_COLOR)

    # Metallic = lerp(0.88, 0.14, RubAlpha) — bare bronze is metallic; charcoal graphite is matte!
    met_lerp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -140, -180)
    _conn(_c1(mat, 0.88, -320, -240), "", met_lerp, "A")
    _conn(_c1(mat, 0.14, -320, -160), "", met_lerp, "B")
    _conn(rub_alpha, "", met_lerp, "Alpha")
    _conn_prop(met_lerp, "", mat, ue.MaterialProperty.MP_METALLIC)

    # Roughness = lerp(0.30, 0.84, RubAlpha)
    rgh_lerp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -140, 20)
    _conn(_c1(mat, 0.30, -320, -40), "", rgh_lerp, "A")
    _conn(_c1(mat, 0.84, -320, 40), "", rgh_lerp, "B")
    _conn(rub_alpha, "", rgh_lerp, "Alpha")
    _conn_prop(rgh_lerp, "", mat, ue.MaterialProperty.MP_ROUGHNESS)

    # Subtle readability Emissive = lerp(Unrubbed*0.05, GraphiteReveal*0.30, RubAlpha)
    em_un = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -480, -460)
    _conn(t_unrub, "", em_un, "A")
    _conn(_c1(mat, 0.05, -660, -420), "", em_un, "B")
    em_rev = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -480, -300)
    _conn(t_rev, "", em_rev, "A")
    _conn(_c1(mat, 0.30, -660, -260), "", em_rev, "B")
    em_lerp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -140, 240)
    _conn(em_un, "", em_lerp, "A")
    _conn(em_rev, "", em_lerp, "B")
    _conn(rub_alpha, "", em_lerp, "Alpha")
    _conn_prop(em_lerp, "", mat, ue.MaterialProperty.MP_EMISSIVE_COLOR)

    # Tangent Normal map for crisp stamped groove lighting
    _conn_prop(t_norm, "", mat, ue.MaterialProperty.MP_NORMAL)

    MAT_ED.recompile_material(mat)
    save(mat)
    print(f"  [OK] Upgraded {SEAL_MAT_PATH} with MPC_V30_Gameplay.PaperTiltReveal dynamic graphite reveal")
    return mat


def build_wing_cable_material(mat_path: str, mpc, param_name: str, base_rgb, emissive_rgb):
    """Rebuild Act1 floor cable material so emissive scales cleanly by MPC ClinicWingPower / LiftWingPower."""
    mat = get_or_create_mat(mat_path)
    mpc_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionCollectionParameter, -760, 120)
    mpc_n.set_editor_property("collection", mpc)
    mpc_n.set_editor_property("parameter_name", ue.Name(param_name))
    pwr = MAT_ED.create_material_expression(mat, ue.MaterialExpressionClamp, -520, 120)
    pwr.set_editor_property("min_default", 0.0)
    pwr.set_editor_property("max_default", 2.0)
    _conn(mpc_n, "", pwr, "")

    # Darken albedo too when unpowered so dead cable looks genuinely unlit matte rubber/conduit
    bc_lerp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -240, -180)
    _conn(_c3(mat, (0.04, 0.05, 0.06), -520, -240), "", bc_lerp, "A")
    _conn(_c3(mat, base_rgb, -520, -120), "", bc_lerp, "B")
    pwr_sat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, -380, -40)
    _conn(pwr, "", pwr_sat, "")
    _conn(pwr_sat, "", bc_lerp, "Alpha")
    _conn_prop(bc_lerp, "", mat, ue.MaterialProperty.MP_BASE_COLOR)

    _conn_prop(_c1(mat, 0.34, -240, -20), "", mat, ue.MaterialProperty.MP_ROUGHNESS)
    _conn_prop(_c1(mat, 0.18, -240, 60), "", mat, ue.MaterialProperty.MP_METALLIC)

    em_mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -240, 180)
    _conn(_c3(mat, emissive_rgb, -520, 220), "", em_mul, "A")
    _conn(pwr, "", em_mul, "B")
    _conn_prop(em_mul, "", mat, ue.MaterialProperty.MP_EMISSIVE_COLOR)

    MAT_ED.recompile_material(mat)
    save(mat)
    print(f"  [OK] Wired {mat_path} emissive to MPC_V30_Gameplay.{param_name}")
    return mat


def build_simple_display_mat(mat_path: str, tex_asset, rough=0.18, metal=0.05, em_gain=0.95):
    mat = get_or_create_mat(mat_path)
    t = _tex(mat, tex_asset, -520, -80)
    _conn_prop(t, "", mat, ue.MaterialProperty.MP_BASE_COLOR)
    _conn_prop(_c1(mat, rough, -320, 80), "", mat, ue.MaterialProperty.MP_ROUGHNESS)
    _conn_prop(_c1(mat, metal, -320, 160), "", mat, ue.MaterialProperty.MP_METALLIC)
    em = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -280, 260)
    _conn(t, "", em, "A")
    _conn(_c1(mat, em_gain, -480, 300), "", em, "B")
    _conn_prop(em, "", mat, ue.MaterialProperty.MP_EMISSIVE_COLOR)
    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def build_solid_emissive_mat(mat_path: str, base_rgb, em_rgb, rough=0.15, metal=0.05):
    mat = get_or_create_mat(mat_path)
    _conn_prop(_c3(mat, base_rgb, -320, -140), "", mat, ue.MaterialProperty.MP_BASE_COLOR)
    _conn_prop(_c1(mat, rough, -320, -20), "", mat, ue.MaterialProperty.MP_ROUGHNESS)
    _conn_prop(_c1(mat, metal, -320, 60), "", mat, ue.MaterialProperty.MP_METALLIC)
    _conn_prop(_c3(mat, em_rgb, -320, 160), "", mat, ue.MaterialProperty.MP_EMISSIVE_COLOR)
    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def load_verified_level(map_path: str):
    ok = LEVELS.load_level(map_path)
    require(bool(ok), f"LEVELS.load_level failed for {map_path}")
    world = UNREAL_ED.get_editor_world() if UNREAL_ED else None
    require(world is not None, f"Editor world null after loading {map_path}")
    pkg_name = str(world.get_outer().get_path_name())
    require(pkg_name == map_path, f"Loaded world package mismatch: expected {map_path}, got {pkg_name}")


def clear_v33_actors():
    removed = 0
    for a in list(ACTORS.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl.startswith("V33_"):
            require(bool(ACTORS.destroy_actor(a)), f"Failed to destroy existing actor {lbl}")
            removed += 1
    return removed


def spawn_sm(label: str, mesh, loc, rot=(0, 0, 0), scale=(1, 1, 1), movable=False, cast_shadow=False,
             hidden=False, override_mat=None):
    # Explicit roll/pitch/yaw keyword args prevent positional Rotator axis mixups in UE Python!
    ue_rot = ue.Rotator(roll=float(rot[0]), pitch=float(rot[1]), yaw=float(rot[2]))
    a = ACTORS.spawn_actor_from_class(ue.StaticMeshActor, ue.Vector(*loc), ue_rot)
    require(a is not None, f"Failed to spawn {label}")
    a.set_actor_label(label)
    a.tags = [ue.Name(label)]
    a.set_actor_scale3d(ue.Vector(*scale))
    smc = a.static_mesh_component
    smc.set_static_mesh(mesh)
    smc.set_mobility(ue.ComponentMobility.MOVABLE if movable else ue.ComponentMobility.STATIC)
    smc.set_cast_shadow(bool(cast_shadow))
    smc.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
    if override_mat is not None:
        for idx in range(smc.get_num_materials()):
            smc.set_material(idx, override_mat)
    if hidden:
        a.set_actor_hidden_in_game(True)
    return a


def spawn_point_light(label: str, loc, rgb, intensity, atten_radius, cast_shadows=False):
    a = ACTORS.spawn_actor_from_class(ue.PointLight, ue.Vector(*loc), ue.Rotator(roll=0.0, pitch=0.0, yaw=0.0))
    require(a is not None, f"Failed to spawn point light {label}")
    a.set_actor_label(label)
    a.tags = [ue.Name(label)]
    plc = a.point_light_component
    plc.set_mobility(ue.ComponentMobility.MOVABLE)
    plc.set_light_color(ue.LinearColor(float(rgb[0]), float(rgb[1]), float(rgb[2]), 1.0))
    plc.set_intensity(float(intensity))
    plc.set_attenuation_radius(float(atten_radius))
    plc.set_cast_shadows(bool(cast_shadows))
    return a


def main():
    print("=== v3.3 Phase 2 Asset Import, Dynamic Materials & Level Placement ===")
    mpc = update_mpc()

    # 1. Import all 8 textures
    tex = {
        "T_V33_CopperUnrubbed": import_texture(TEX_RAW / "T_V33_CopperUnrubbed.png", V33_TEX, srgb=True),
        "T_V33_CopperGraphiteReveal": import_texture(TEX_RAW / "T_V33_CopperGraphiteReveal.png", V33_TEX, srgb=True),
        "T_V33_CopperRubMask": import_texture(TEX_RAW / "T_V33_CopperRubMask.png", V33_TEX, srgb=False),
        "T_V33_CopperGraphite_N": import_texture(TEX_RAW / "T_V33_CopperGraphite_N.png", V33_TEX, srgb=False, normal=True),
        "T_V33_HydGaugeFace": import_texture(TEX_RAW / "T_V33_HydGaugeFace.png", V33_TEX, srgb=True),
        "T_V33_MegohmDialFace": import_texture(TEX_RAW / "T_V33_MegohmDialFace.png", V33_TEX, srgb=True),
        "T_V33_PwrBusbarPlate": import_texture(TEX_RAW / "T_V33_PwrBusbarPlate.png", V33_TEX, srgb=True),
        "T_V33_DistSlotPlate": import_texture(TEX_RAW / "T_V33_DistSlotPlate.png", V33_TEX, srgb=True),
    }

    # 2. Upgrade M_PropSealFace (CopperSeal dynamic graphite reveal) & Act1 floor cable materials
    build_copper_seal_dynamic_material(mpc, tex)
    for cable_path, pname, brgb, ergb in [
        ("/Game/Act1/Materials/M_CableMedicalGreen", "ClinicWingPower", (0.12, 0.78, 0.56), (0.32, 2.6, 2.2)),
        ("/Game/Act1/Materials/M_CableRelayAmber", "LiftWingPower", (0.94, 0.54, 0.14), (3.2, 1.5, 0.30)),
    ]:
        if LIB.does_asset_exist(cable_path):
            build_wing_cable_material(cable_path, mpc, pname, brgb, ergb)

    # 3. Build v3.3 materials & load shared CinemaPBR prop materials (calibrated PBR emissives -> 0 bloom washout!)
    v33_mats = {
        "v33distslotplate": build_simple_display_mat(f"{V33_MAT}/M_V33_DistSlotPlate", tex["T_V33_DistSlotPlate"], 0.30, 0.15, 0.42),
        "v33hydgaugeface": build_simple_display_mat(f"{V33_MAT}/M_V33_HydGaugeFace", tex["T_V33_HydGaugeFace"], 0.86, 0.04, 0.14),
        "v33megohmdialface": build_simple_display_mat(f"{V33_MAT}/M_V33_MegohmDialFace", tex["T_V33_MegohmDialFace"], 0.76, 0.02, 0.06),
        "v33pwrbusbarplate": build_simple_display_mat(f"{V33_MAT}/M_V33_PwrBusbarPlate", tex["T_V33_PwrBusbarPlate"], 0.54, 0.10, 0.18),
        "v33fluidcyan": build_solid_emissive_mat(f"{V33_MAT}/M_V33_FluidCyan", (0.06, 0.66, 0.84), (0.08, 0.68, 0.96), 0.14, 0.05),
        "v33fluidamber": build_solid_emissive_mat(f"{V33_MAT}/M_V33_FluidAmber", (0.86, 0.48, 0.10), (0.85, 0.42, 0.08), 0.16, 0.05),
        "v33fluidgreen": build_solid_emissive_mat(f"{V33_MAT}/M_V33_FluidGreen", (0.08, 0.78, 0.44), (0.06, 0.56, 0.28), 0.16, 0.05),
        "v33electricarc": build_solid_emissive_mat(f"{V33_MAT}/M_V33_ElectricArc", (0.68, 0.92, 1.0), (0.62, 1.55, 2.90), 0.05, 0.0),
        "v33needlered": build_solid_emissive_mat(f"{V33_MAT}/M_V33_NeedleRed", (0.94, 0.10, 0.06), (0.52, 0.04, 0.02), 0.24, 0.12),
        "v33beaconoff": build_solid_emissive_mat(f"{V33_MAT}/M_V33_BeaconOff", (0.10, 0.12, 0.14), (0.02, 0.02, 0.02), 0.42, 0.35),
        "v33beacongreen": build_solid_emissive_mat(f"{V33_MAT}/M_V33_BeaconGreen", (0.10, 0.88, 0.48), (0.12, 1.45, 0.64), 0.18, 0.05),
    }

    M_PROP = "/Game/CinemaPBR/PropMaterials"
    shared_names = [
        "PropChassis", "PropDark", "PropChrome", "PropBrass", "PropCopper",
        "PropHazard", "PropRedGlow", "PropGreenGlow", "PropAmberGlow", "PropCyanGlow",
        "PropTape", "PropDishWhite", "PropCellMeter", "PropTapeVU",
    ]
    mat_map = dict(v33_mats)
    for sn in shared_names:
        a = LIB.load_asset(f"{M_PROP}/M_{sn}")
        require(a is not None, f"Missing shared prop material {M_PROP}/M_{sn}")
        mat_map[token(sn)] = a

    # 4. Import all 13 FBX meshes and wire material slots deterministically
    meshes = {}
    for fbx in sorted(MESH_RAW.glob("SM_V33_*.fbx")):
        sm = import_mesh(fbx, V33_MESH)
        slots = sm.get_editor_property("static_materials")
        matched = 0
        for idx, sl in enumerate(slots):
            keys = [token(sl.get_editor_property(k)) for k in ("imported_material_slot_name", "material_slot_name")]
            m = next((mat_map[k] for k in keys if k in mat_map), None)
            if m is None:
                m = next((mat_map[k.rstrip("0123456789")] for k in keys if k.rstrip("0123456789") in mat_map), None)
            require(m is not None, f"{fbx.name} slot {idx} unresolved: {keys}")
            sm.set_material(idx, m)
            matched += 1
        save(sm)
        meshes[fbx.stem] = sm
        print(f"  [OK] Imported {fbx.stem:24s} ({matched}/{len(slots)} slots wired)")

    summary = {"meshes": sorted(meshes.keys()), "maps": {}}

    # =========================================================================
    # 5A. L_Act1_Wangchao: Dual-Bay Cell Interlock + Lock Beacons + Tape Deck Reels
    # =========================================================================
    load_verified_level("/Game/Maps/L_Act1_Wangchao")
    rem_a1 = clear_v33_actors()

    # Dual-bay titanium slot housing flush on DistributorBase front face (X=130, Y=20, Z=74, faces -X; cast_shadow=False -> 0 VSM cost)
    spawn_sm("V33_Dist_SlotHousing", meshes["SM_V33_DistSlotHousing"],
             loc=(126.0, 20.0, 74.0), rot=(0.0, 0.0, 0.0), movable=False, cast_shadow=False)
    # Animated 3D maintenance power cell cartridge (starts poised in front of slots; hidden until cell flag or active!)
    spawn_sm("V33_Dist_CellProp", meshes["SM_V33_MaintCell"],
             loc=(96.0, 20.0, 68.0), rot=(0.0, 0.0, 0.0), movable=True, cast_shadow=False, hidden=True)
    # Crimson bulkhead lock beacons above Clinic door (Y=-155) & Lift door (Y=+195) — hidden until opposite wing locks!
    # Explicit (roll=0, pitch=+90, yaw=0) maps local +Z dome straight out toward -X facing the player!
    spawn_sm("V33_Dist_LockBeacon_Clinic", meshes["SM_V33_LockBeacon"],
             loc=(428.0, -155.0, 252.0), rot=(0.0, 90.0, 0.0), scale=(1.15, 1.15, 1.15),
             movable=True, cast_shadow=False, hidden=True)
    spawn_sm("V33_Dist_LockBeacon_Lift", meshes["SM_V33_LockBeacon"],
             loc=(428.0, 195.0, 252.0), rot=(0.0, 90.0, 0.0), scale=(1.15, 1.15, 1.15),
             movable=True, cast_shadow=False, hidden=True)
    spawn_point_light("V33_Dist_LockLight_Clinic", (402.0, -155.0, 246.0), (1.0, 0.14, 0.08), 0.0, 320.0, cast_shadows=False)
    spawn_point_light("V33_Dist_LockLight_Lift", (402.0, 195.0, 246.0), (1.0, 0.14, 0.08), 0.0, 320.0, cast_shadows=False)

    # Quarters bedside rehearsal tape deck detailed faceplate + dual spinning aluminum reels on TapeDeckBody top (Z=96)
    spawn_sm("V33_TapeDeck_Detail", meshes["SM_V33_TapeDeckTop"],
             loc=(235.0, 835.0, 96.0), rot=(0.0, 0.0, 0.0), movable=False, cast_shadow=False)
    spawn_sm("V33_Tape_ReelL", meshes["SM_V33_TapeReelSmall"],
             loc=(226.2, 837.0, 100.2), rot=(0.0, 0.0, 0.0), movable=True, cast_shadow=False)
    spawn_sm("V33_Tape_ReelR", meshes["SM_V33_TapeReelSmall"],
             loc=(243.8, 837.0, 100.2), rot=(0.0, 0.0, 25.0), movable=True, cast_shadow=False)

    # Tag existing Clinic/Lift wing CinemaSpots so Shipping builds resolve them reliably by Actor Tag!
    for a in list(ACTORS.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl in ("CinemaSpot_ClinicPathTeal", "CinemaSpot_LiftPathAmber"):
            tags = list(a.tags)
            if ue.Name(lbl) not in tags:
                tags.append(ue.Name(lbl))
                a.tags = tags

    require(LEVELS.save_current_level(), "Failed to save L_Act1_Wangchao")
    summary["maps"]["L_Act1_Wangchao"] = {"removed_old": rem_a1, "spawned": 9}
    print(f"  [OK] L_Act1_Wangchao saved (replaced {rem_a1}, spawned 9 V33_* actors)")

    # =========================================================================
    # 5B. L_Medical_Lower: HYD/04 3D Twin-Cylinder Rig + Fluid Columns + Gauges + Needles + Lock Beacon
    # =========================================================================
    load_verified_level("/Game/Maps/L_Medical_Lower")
    rem_m3 = clear_v33_actors()

    # Mounted flush on HydBench tabletop (Z=104cm) directly in front of HYD/04 wall (Y=286, faces -Y; cast_shadow=False -> 0 VSM cost)
    spawn_sm("V33_Hyd_TwinRig", meshes["SM_V33_HydTwinRig"],
             loc=(-600.0, 286.0, 104.0), rot=(0.0, 0.0, 0.0), movable=False, cast_shadow=False)

    # 3 Sight-glass glowing fluid columns (pivot at base Z=112.6cm; height scales 0..0.44m!)
    # Screen Left = +X (Main 20L at -566), Center = Sub 60L at -600, Screen Right = -X (Bypass 20L at -634)
    spawn_sm("V33_Hyd_FluidMain", meshes["SM_V33_FluidColumn"],
             loc=(-566.0, 286.0, 112.6), rot=(0.0, 0.0, 0.0), scale=(1.05, 1.05, 0.352),
             movable=True, cast_shadow=False)
    spawn_sm("V33_Hyd_FluidSub", meshes["SM_V33_FluidColumn"],
             loc=(-600.0, 286.0, 112.6), rot=(0.0, 0.0, 0.0), scale=(1.48, 1.48, 0.020),
             movable=True, cast_shadow=False)
    spawn_sm("V33_Hyd_FluidBypass", meshes["SM_V33_FluidColumn"],
             loc=(-634.0, 286.0, 112.6), rot=(0.0, 0.0, 0.0), scale=(0.94, 0.94, 0.088),
             movable=True, cast_shadow=False, override_mat=v33_mats["v33fluidamber"])

    # 2 Brass Bourdon analog pressure gauges (Main left x=-578, Sub right x=-622, z=176, y=282) + rotating crimson needles!
    spawn_sm("V33_Hyd_GaugeMain", meshes["SM_V33_GaugeDial"],
             loc=(-578.0, 282.0, 176.0), rot=(0.0, 0.0, 0.0), movable=False, cast_shadow=False)
    spawn_sm("V33_Hyd_GaugeSub", meshes["SM_V33_GaugeDial"],
             loc=(-622.0, 282.0, 176.0), rot=(0.0, 0.0, 0.0), movable=False, cast_shadow=False)
    spawn_sm("V33_Hyd_NeedleMain", meshes["SM_V33_GaugeNeedle"],
             loc=(-578.0, 281.0, 176.0), rot=(81.0, 0.0, 0.0), movable=True, cast_shadow=False)
    spawn_sm("V33_Hyd_NeedleSub", meshes["SM_V33_GaugeNeedle"],
             loc=(-622.0, 281.0, 176.0), rot=(-135.0, 0.0, 0.0), movable=True, cast_shadow=False)

    # Physical lock beacon on center stalk (switches to glowing emerald green on 4.00 MPa lock!)
    b_hyd = spawn_sm("V33_Hyd_LockBeacon", meshes["SM_V33_LockBeacon"],
                     loc=(-600.0, 285.0, 173.5), rot=(0.0, 0.0, 0.0), scale=(0.76, 0.76, 0.76),
                     movable=True, cast_shadow=False)
    # Set dome slot (index 1 = PropRedGlow) initially to dim off state; C++ switches to M_V33_BeaconGreen on lock!
    if b_hyd.static_mesh_component.get_num_materials() > 1:
        b_hyd.static_mesh_component.set_material(1, v33_mats["v33beaconoff"])
    spawn_point_light("V33_Hyd_LockLight", (-600.0, 272.0, 194.0), (0.12, 0.96, 0.56), 0.0, 220.0, cast_shadows=False)

    require(LEVELS.save_current_level(), "Failed to save L_Medical_Lower")
    summary["maps"]["L_Medical_Lower"] = {"removed_old": rem_m3, "spawned": 10}
    print(f"  [OK] L_Medical_Lower saved (replaced {rem_m3}, spawned 10 V33_* actors)")

    # =========================================================================
    # 5C. L_Relay_Upper: PWR/06 4-Lug Copper Busbar + 4 Knife Switches + Megohmmeter Probe + Blue Arc
    # =========================================================================
    load_verified_level("/Game/Maps/L_Relay_Upper")
    rem_m4 = clear_v33_actors()

    # Open 4-lug copper busbar cabinet centered at (-620, 268, 151), facing -Y (cast_shadow=False -> 0 VSM cost)!
    # Raised +17cm so all 4 knife switches AND the foreground yellow megohmmeter sit 100% ABOVE the bottom HUD bar!
    spawn_sm("V33_Pwr_BusbarRig", meshes["SM_V33_PwrBusbarRig"],
             loc=(-620.0, 268.0, 151.0), rot=(0.0, 0.0, 0.0), movable=False, cast_shadow=False)

    # 4 Pivoting copper knife switches (A/B/C/D left-to-right on screen: X = -586, -608.5, -631.5, -654)
    lug_xs = (-586.0, -608.5, -631.5, -654.0)
    for idx, lx in enumerate(lug_xs):
        spawn_sm(f"V33_Pwr_Knife_{idx}", meshes["SM_V33_KnifeSwitch"],
                 loc=(lx, 264.8, 132.5), rot=(0.0, 0.0, 0.0), movable=True, cast_shadow=False)

    # Foreground held 3D Insulation Megohmmeter Probe + rotating needle (starts hidden until PWR/06 opens!)
    # When positioned at (LugX, 238.4, 140.5), its brass test tip touches copper lug bolt at (LugX, 262.4, 155.5)!
    spawn_sm("V33_Pwr_MegohmProbe", meshes["SM_V33_MegohmProbe"],
             loc=(-586.0, 238.4, 140.5), rot=(0.0, 0.0, 0.0), movable=True, cast_shadow=False, hidden=True)
    spawn_sm("V33_Pwr_ProbeNeedle", meshes["SM_V33_GaugeNeedle"],
             loc=(-586.0, 236.5, 141.6), rot=(50.0, 0.0, 0.0), scale=(0.82, 0.82, 0.82),
             movable=True, cast_shadow=False, hidden=True)

    # Jagged 3D blue-white electric micro-arc spark cluster + local strobe PointLight at Fault Lug C (-631.5, 261, 155.5)
    spawn_sm("V33_Pwr_ArcSpark", meshes["SM_V33_ArcSpark"],
             loc=(-631.5, 261.0, 155.5), rot=(0.0, 0.0, 0.0), movable=True, cast_shadow=False, hidden=True)
    spawn_point_light("V33_Pwr_ProbeArcLight", (-631.5, 250.0, 155.5), (0.48, 0.86, 1.0), 0.0, 260.0, cast_shadows=False)

    require(LEVELS.save_current_level(), "Failed to save L_Relay_Upper")
    summary["maps"]["L_Relay_Upper"] = {"removed_old": rem_m4, "spawned": 9}
    print(f"  [OK] L_Relay_Upper saved (replaced {rem_m4}, spawned 9 V33_* actors)")

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print("=== v3.3 Phase 2 Asset Import & Level Placement COMPLETE ===")


if __name__ == "__main__":
    main()
