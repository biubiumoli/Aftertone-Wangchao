"""UE 5.8 Editor Python: v1.3 Cinema Environment, Aerospace Spacecraft, Zero-Clipping Architecture & Audio Overhaul!
1. Re-imports all 8 v1.3 Cinema Audio WAV stems (zero AI watermark, real character voices, orchestral score)
2. Re-imports brand-new aerospace SM_Dock_Lifeboat & SM_ChaoXun_Tender with 9 dedicated 2K PBR/emissive materials
3. Re-imports zero-clipping SM_CinemaGreeble_M2/M3/M4 (recessed ceiling coffers, lamp louvers, crown moldings)
4. Upgrades remaining flat materials (M_QuartersWall, M_PodHull, M_PodOrange, M_DishWhite, M_DishFrame) to 2K PBR
5. Hero-frames exterior spacecraft in viewports + adds orbital sunlight rim keys + volumetric shafts across M2/M3/M4!
"""
import json
import traceback
from pathlib import Path

import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
PBR_RAW = ROOT / "RawAssets/CinemaPBR"
ACT1_RAW = ROOT / "RawAssets/Act1"
WAV_RAW = ROOT / "RawAssets/CinemaAudio"
REPORT = ROOT / "Saved/M1Build/12_cinema_overhaul.json"

LIB = ue.EditorAssetLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()
MAT_ED = ue.MaterialEditingLibrary
MESH_ED = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
LEVELS = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
ACTORS = ue.get_editor_subsystem(ue.EditorActorSubsystem)
V = lambda x, y, z: ue.Vector(float(x), float(y), float(z))


def require(cond, msg):
    if not cond:
        raise RuntimeError(msg)


def save(obj):
    require(LIB.save_loaded_asset(obj, only_if_is_dirty=False), f"Failed to save {obj.get_path_name()}")


def token(s):
    return "".join(ch for ch in str(s).lower() if ch.isalnum())


def import_asset(src_path, dest_dir, options=None):
    LIB.make_directory(dest_dir)
    task = ue.AssetImportTask()
    task.filename = str(src_path)
    task.destination_path = dest_dir
    task.destination_name = src_path.stem
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = True
    if options is not None:
        task.options = options
    TOOLS.import_asset_tasks([task])
    asset = LIB.load_asset(f"{dest_dir}/{src_path.stem}")
    require(asset is not None, f"Failed to import {src_path}")
    return asset


def import_static_mesh(src_path, dest_dir):
    ui = ue.FbxImportUI()
    ui.automated_import_should_detect_type = False
    ui.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH
    ui.import_as_skeletal = False
    ui.import_animations = False
    ui.import_materials = False
    ui.import_textures = False
    sm = ui.static_mesh_import_data
    sm.combine_meshes = True
    sm.auto_generate_collision = False
    sm.build_nanite = False
    sm.normal_import_method = ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sm.convert_scene = False
    sm.force_front_x_axis = False
    sm.set_editor_property("coordinate_system_policy", ue.CoordinateSystemPolicy.KEEP_XYZ_AXES)
    sm.convert_scene_unit = True
    sm.generate_lightmap_u_vs = False
    return import_asset(src_path, dest_dir, options=ui)


def reimport_mesh_preserving_materials(fbx_path, asset_path, complex_col=False):
    """Re-import an existing StaticMesh FBX while preserving every material slot binding & collision flag."""
    old_sm = LIB.load_asset(asset_path)
    saved_mats = {}
    if old_sm is not None:
        for slot in old_sm.get_editor_property("static_materials"):
            k = token(slot.get_editor_property("material_slot_name"))
            m = slot.get_editor_property("material_interface")
            if m is not None:
                saved_mats[k] = m
    dest_dir = asset_path.rsplit("/", 1)[0]
    sm = import_static_mesh(fbx_path, dest_dir)
    for idx, slot in enumerate(sm.get_editor_property("static_materials")):
        keys = [token(slot.get_editor_property(k)) for k in ("imported_material_slot_name", "material_slot_name")]
        m = next((saved_mats[k] for k in keys if k in saved_mats), None)
        if m is not None:
            sm.set_material(idx, m)
    if MESH_ED.get_num_uv_channels(sm, 0) >= 2:
        sm.set_editor_property("light_map_coordinate_index", 1)
    if complex_col:
        body = sm.get_editor_property("body_setup")
        body.set_editor_property("collision_trace_flag", ue.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    save(sm)
    return sm


def build_pbr_mat(mat_path, bc_tex, n_tex=None, r_tex=None, m_tex=None,
                  tint=(1.0, 1.0, 1.0), uv_tile=1.0, rough_scale=1.0, rough_const=0.42,
                  metal_const=0.0, emissive_rgb=None, two_sided=False):
    folder, name = mat_path.rsplit("/", 1)
    LIB.make_directory(folder)
    if LIB.does_asset_exist(mat_path):
        mat = LIB.load_asset(mat_path)
        MAT_ED.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, folder, ue.Material, ue.MaterialFactoryNew())
    mat.set_editor_property("two_sided", bool(two_sided))
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)

    uv_node = None
    if abs(uv_tile - 1.0) > 1e-4:
        uv_node = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -820, 0)
        uv_node.set_editor_property("u_tiling", float(uv_tile))
        uv_node.set_editor_property("v_tiling", float(uv_tile))

    def sample(tex, x, y, sampler_type=None):
        s = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, x, y)
        s.set_editor_property("texture", tex)
        if sampler_type is not None:
            s.set_editor_property("sampler_type", sampler_type)
        if uv_node is not None:
            MAT_ED.connect_material_expressions(uv_node, "", s, "UVs")
        return s

    def c1(v, x, y):
        n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant, x, y)
        n.set_editor_property("r", float(v))
        return n

    def c3(rgb, x, y):
        n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant3Vector, x, y)
        n.set_editor_property("constant", ue.LinearColor(*rgb, 1.0))
        return n

    if bc_tex is not None:
        s_bc = sample(bc_tex, -540, -260)
        if any(abs(t - 1.0) > 1e-3 for t in tint):
            mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -240, -260)
            MAT_ED.connect_material_expressions(s_bc, "RGB", mul, "A")
            MAT_ED.connect_material_expressions(c3(tint, -440, -140), "", mul, "B")
            MAT_ED.connect_material_property(mul, "", ue.MaterialProperty.MP_BASE_COLOR)
        else:
            MAT_ED.connect_material_property(s_bc, "RGB", ue.MaterialProperty.MP_BASE_COLOR)
    else:
        MAT_ED.connect_material_property(c3(tint, -320, -240), "", ue.MaterialProperty.MP_BASE_COLOR)

    if n_tex is not None:
        s_n = sample(n_tex, -540, 260, ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        MAT_ED.connect_material_property(s_n, "RGB", ue.MaterialProperty.MP_NORMAL)

    if r_tex is not None:
        s_r = sample(r_tex, -540, 60, ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        if abs(rough_scale - 1.0) > 1e-3:
            mul_r = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -240, 60)
            MAT_ED.connect_material_expressions(s_r, "R", mul_r, "A")
            MAT_ED.connect_material_expressions(c1(rough_scale, -420, 140), "", mul_r, "B")
            MAT_ED.connect_material_property(mul_r, "", ue.MaterialProperty.MP_ROUGHNESS)
        else:
            MAT_ED.connect_material_property(s_r, "R", ue.MaterialProperty.MP_ROUGHNESS)
    else:
        MAT_ED.connect_material_property(c1(rough_const, -260, 60), "", ue.MaterialProperty.MP_ROUGHNESS)

    if m_tex is not None:
        s_m = sample(m_tex, -540, -80, ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        MAT_ED.connect_material_property(s_m, "R", ue.MaterialProperty.MP_METALLIC)
    else:
        MAT_ED.connect_material_property(c1(metal_const, -260, -80), "", ue.MaterialProperty.MP_METALLIC)

    if emissive_rgb is not None:
        MAT_ED.connect_material_property(c3(emissive_rgb, -260, -380), "", ue.MaterialProperty.MP_EMISSIVE_COLOR)

    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def upgrade_sky_material(sky_tex):
    mat_path = "/Game/Environment/C07/Materials/M_OrbitalSky"
    require(LIB.does_asset_exist(mat_path), f"Missing {mat_path}")
    mat = LIB.load_asset(mat_path)
    MAT_ED.delete_all_material_expressions(mat)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
    s = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -420, 0)
    s.set_editor_property("texture", sky_tex)
    gain = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant, -360, 180)
    gain.set_editor_property("r", 1.55)
    mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -180, 0)
    MAT_ED.connect_material_expressions(s, "RGB", mul, "A")
    MAT_ED.connect_material_expressions(gain, "", mul, "B")
    MAT_ED.connect_material_property(mul, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
    MAT_ED.recompile_material(mat)
    save(mat)
    return mat_path


def dress_level(map_path, greeble_mesh, spotlights, fog_color,
                fog_density=0.0075, sky_intensity=0.105, exposure_bias=-0.68,
                ship_transforms=None, rim_lights=None):
    require(LEVELS.load_level(map_path), f"Failed to load {map_path}")

    for a in list(ACTORS.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl.startswith(("CinemaGreeble_", "CinemaSpot_", "CinemaRim_")):
            ACTORS.destroy_actor(a)

    # 1. Spawn zero-clipping architectural greeble shell at (0,0,0) with NO_COLLISION
    g_actor = ACTORS.spawn_actor_from_class(ue.StaticMeshActor, V(0, 0, 0), ue.Rotator(0, 0, 0))
    g_actor.set_actor_label("CinemaGreeble_Shell")
    gc = g_actor.static_mesh_component
    gc.set_mobility(ue.ComponentMobility.STATIC)
    gc.set_static_mesh(greeble_mesh)
    gc.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)

    # 2. Hero-frame exterior spacecraft in viewports + tune SkyLight, Volumetric Fog, ACES PostProcess
    for a in ACTORS.get_all_level_actors():
        lbl = a.get_actor_label()
        if ship_transforms and lbl in ship_transforms:
            loc, rot = ship_transforms[lbl]
            a.set_actor_location(V(*loc), False, False)
            a.set_actor_rotation(ue.Rotator(roll=rot[0], pitch=rot[1], yaw=rot[2]), False)
        if isinstance(a, ue.SkyLight):
            sc = a.get_component_by_class(ue.SkyLightComponent)
            if sc:
                sc.set_intensity(sky_intensity)
        elif isinstance(a, ue.ExponentialHeightFog):
            fc = a.get_component_by_class(ue.ExponentialHeightFogComponent)
            if fc:
                fc.set_fog_density(fog_density)
                fc.set_volumetric_fog(True)
                fc.set_volumetric_fog_distance(2200.0)
                fc.set_volumetric_fog_scattering_distribution(0.62)
                fc.set_volumetric_fog_extinction_scale(1.45)
                fc.set_fog_inscattering_color(ue.LinearColor(*fog_color, 1.0))
        elif isinstance(a, ue.PostProcessVolume):
            pp = a.get_editor_property("settings")
            for k, val in dict(
                vignette_intensity=0.30,
                bloom_intensity=0.38,
                scene_fringe_intensity=0.18,
                film_grain_intensity=0.07,
                auto_exposure_min_brightness=5.2,
                auto_exposure_max_brightness=5.2,
                auto_exposure_bias=exposure_bias,
            ).items():
                try:
                    pp.set_editor_property("override_" + k, True)
                    pp.set_editor_property(k, val)
                except Exception:
                    pass
            for k, vec in dict(
                color_saturation=ue.Vector4(1.06, 1.06, 1.06, 1.0),
                color_contrast=ue.Vector4(1.08, 1.08, 1.08, 1.0),
            ).items():
                try:
                    pp.set_editor_property("override_" + k, True)
                    pp.set_editor_property(k, vec)
                except Exception:
                    pass
            a.set_editor_property("settings", pp)

    # 3. Spawn dramatic Volumetric SpotLights inside interiors
    placed_spots = []
    for name, loc, aim, color, lumens, outer_cone, vol_scatter, radius in spotlights:
        rot = ue.MathLibrary.find_look_at_rotation(V(*loc), V(*aim))
        sa = ACTORS.spawn_actor_from_class(ue.SpotLight, V(*loc), rot)
        sa.set_actor_label(f"CinemaSpot_{name}")
        sl = sa.get_component_by_class(ue.SpotLightComponent)
        sl.set_mobility(ue.ComponentMobility.MOVABLE)
        sl.set_light_color(ue.LinearColor(*color, 1.0))
        sl.set_intensity_units(ue.LightUnits.LUMENS)
        sl.set_intensity(float(lumens))
        sl.set_inner_cone_angle(float(outer_cone) * 0.48)
        sl.set_outer_cone_angle(float(outer_cone))
        sl.set_attenuation_radius(float(radius))
        sl.set_volumetric_scattering_intensity(float(vol_scatter))
        sl.set_cast_shadows(True)
        placed_spots.append(sa.get_actor_label())

    # 4. Spawn Orbital Sunlight Rim Key Lights on exterior spacecraft so metallic/Kapton surfaces gleam!
    for name, loc, aim, temp, lumens, w, h, radius in (rim_lights or []):
        rot = ue.MathLibrary.find_look_at_rotation(V(*loc), V(*aim))
        ra = ACTORS.spawn_actor_from_class(ue.RectLight, V(*loc), rot)
        ra.set_actor_label(f"CinemaRim_{name}")
        rl = ra.get_component_by_class(ue.RectLightComponent)
        rl.set_mobility(ue.ComponentMobility.MOVABLE)
        rl.set_use_temperature(True)
        rl.set_temperature(float(temp))
        rl.set_intensity_units(ue.LightUnits.LUMENS)
        rl.set_intensity(float(lumens))
        rl.set_source_width(float(w))
        rl.set_source_height(float(h))
        rl.set_attenuation_radius(float(radius))
        rl.set_cast_shadows(False)

    require(LEVELS.save_current_level(), f"Failed to save {map_path}")
    return {"map": map_path, "greeble": greeble_mesh.get_name(), "volumetric_spots": placed_spots}


def build():
    # 1. Re-import all 8 v1.3 Cinema Audio WAV stems (zero AI watermark, real character voices!)
    audio_list = []
    for p in sorted(WAV_RAW.glob("cinema_*.wav")):
        a = import_asset(p, "/Game/Audio/Cinema")
        save(a)
        audio_list.append(p.stem)
    require(len(audio_list) >= 8, f"Expected 8 cinema WAVs, got {audio_list}")

    # 2. Load/re-import 26 Cinema PBR textures + 4K Orbital Earth Skybox
    tex = {}
    for p in sorted(PBR_RAW.glob("T_*.png")):
        t = import_asset(p, "/Game/CinemaPBR/Textures")
        if p.stem.endswith("_N"):
            t.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_NORMALMAP)
            t.set_editor_property("srgb", False)
        elif p.stem.endswith(("_R", "_M")):
            t.set_editor_property("srgb", False)
        else:
            t.set_editor_property("srgb", True)
        if p.stem == "T_Sky_OrbitalEarth4K":
            t.set_editor_property("never_stream", True)
            try:
                t.set_editor_property("lod_group", ue.TextureGroup.TEXTUREGROUP_SKYBOX)
            except Exception:
                pass
        save(t)
        tex[p.stem] = t

    # 3. Globally verify M_OrbitalSky
    upgrade_sky_material(tex["T_Sky_OrbitalEarth4K"])

    # 4. Upgrade ALL architectural & prop materials across M2, M3, M4 to full 2K PBR!
    upgraded_mats = []

    def up(path, family, tint=(1.0, 1.0, 1.0), uv_tile=1.0, rough_scale=1.0, metal_const=0.0):
        bc = tex.get(f"T_PBR_{family}_BC")
        nm = tex.get(f"T_PBR_{family}_N")
        rg = tex.get(f"T_PBR_{family}_R")
        mt = tex.get(f"T_PBR_{family}_M")
        build_pbr_mat(path, bc, nm, rg, mt, tint=tint, uv_tile=uv_tile, rough_scale=rough_scale, metal_const=metal_const)
        upgraded_mats.append(path)

    # M2 Act 1 materials
    up("/Game/Act1/Materials/M_Act1Deck", "DeckGrating", tint=(0.95, 1.0, 1.04), uv_tile=1.15, rough_scale=0.92)
    up("/Game/Act1/Materials/M_Act1Bulkhead", "BulkheadArmor", tint=(0.92, 0.98, 1.02), uv_tile=0.85, rough_scale=0.95)
    up("/Game/Act1/Materials/M_QuartersWall", "NurseryFabric", tint=(1.28, 1.18, 1.04), uv_tile=0.95, metal_const=0.0)
    up("/Game/Act1/Materials/M_Act1Console", "ConsoleAlloy", tint=(0.92, 0.96, 1.0), uv_tile=1.3)
    up("/Game/Act1/Materials/M_Act1Steel", "ConsoleAlloy", tint=(1.15, 1.20, 1.24), uv_tile=1.2)

    # M3 Medical Lower materials
    up("/Game/M3/Materials/M_PumpDeck", "DeckGrating", tint=(0.86, 0.98, 1.06), uv_tile=1.15, rough_scale=0.82)
    up("/Game/M3/Materials/M_PumpBulkhead", "BulkheadArmor", tint=(0.84, 0.94, 1.00), uv_tile=0.85, rough_scale=0.90)
    up("/Game/M3/Materials/M_M3Steel", "ConsoleAlloy", tint=(1.05, 1.12, 1.16), uv_tile=1.2)
    up("/Game/M3/Materials/M_WinchSteel", "ConsoleAlloy", tint=(1.08, 1.14, 1.18), uv_tile=1.4)
    up("/Game/M3/Materials/M_M3HazardYellow", "HazardStripe", tint=(1.0, 1.0, 1.0), uv_tile=1.6, metal_const=0.25)
    up("/Game/M3/Materials/M_WinchYellow", "HazardStripe", tint=(1.05, 1.02, 0.96), uv_tile=1.8, metal_const=0.28)
    up("/Game/M3/Materials/M_PipeBlue", "PipeThermal", tint=(0.45, 0.92, 1.12), uv_tile=1.5)
    up("/Game/M3/Materials/M_PipeAmber", "PipeThermal", tint=(1.25, 0.85, 0.36), uv_tile=1.5)
    up("/Game/M3/Materials/M_GardenFloor", "NurseryWood", tint=(1.02, 0.98, 0.92), uv_tile=1.1, metal_const=0.02)
    up("/Game/M3/Materials/M_NurseryWood", "NurseryWood", tint=(1.08, 0.96, 0.84), uv_tile=1.4, metal_const=0.02)
    up("/Game/M3/Materials/M_GardenWall", "NurseryFabric", tint=(1.02, 0.99, 0.94), uv_tile=0.9, metal_const=0.0)
    up("/Game/M3/Materials/M_CradleDeck", "DeckGrating", tint=(0.94, 0.98, 1.04), uv_tile=1.15, rough_scale=0.88)
    up("/Game/M3/Materials/M_PodHull", "BulkheadArmor", tint=(1.28, 1.25, 1.18), uv_tile=1.1, rough_scale=0.78)
    up("/Game/M3/Materials/M_PodOrange", "ConsoleAlloy", tint=(1.55, 0.68, 0.28), uv_tile=1.3, rough_scale=0.82)

    # M4 Relay Upper materials
    up("/Game/M4/Materials/M_LiftDeck", "DeckGrating", tint=(0.92, 0.94, 0.96), uv_tile=1.15, rough_scale=0.86)
    up("/Game/M4/Materials/M_LiftBulkhead", "BulkheadArmor", tint=(0.95, 0.96, 0.98), uv_tile=0.85, rough_scale=0.92)
    up("/Game/M4/Materials/M_M4Steel", "ConsoleAlloy", tint=(1.06, 1.12, 1.15), uv_tile=1.2)
    up("/Game/M4/Materials/M_PlatSteel", "DeckGrating", tint=(1.15, 1.18, 1.20), uv_tile=1.4)
    up("/Game/M4/Materials/M_M4HazardAmber", "HazardStripe", tint=(1.05, 0.96, 0.85), uv_tile=1.6, metal_const=0.25)
    up("/Game/M4/Materials/M_PlatAmber", "HazardStripe", tint=(1.08, 0.98, 0.86), uv_tile=1.6, metal_const=0.28)
    up("/Game/M4/Materials/M_ArchiveFloor", "DeckGrating", tint=(0.98, 0.96, 0.92), uv_tile=1.2, rough_scale=0.84)
    up("/Game/M4/Materials/M_ArchiveWall", "BulkheadArmor", tint=(1.04, 1.00, 0.94), uv_tile=0.85, rough_scale=0.96)
    up("/Game/M4/Materials/M_TapeRackDark", "ConsoleAlloy", tint=(0.76, 0.80, 0.84), uv_tile=1.5)
    up("/Game/M4/Materials/M_DeckChassis", "ConsoleAlloy", tint=(0.88, 0.94, 0.98), uv_tile=1.6)
    up("/Game/M4/Materials/M_AntennaDeck", "DeckGrating", tint=(0.88, 0.98, 1.08), uv_tile=1.15, rough_scale=0.80)
    up("/Game/M4/Materials/M_DishWhite", "BulkheadArmor", tint=(1.42, 1.44, 1.46), uv_tile=1.0, rough_scale=0.72)
    up("/Game/M4/Materials/M_DishFrame", "ConsoleAlloy", tint=(0.86, 0.92, 0.96), uv_tile=1.4)

    # 5. Build 9 dedicated 2K PBR Aerospace Spacecraft Materials & re-import SM_Dock_Lifeboat & SM_ChaoXun_Tender!
    ship_mats = {
        "shiphullceramic": build_pbr_mat(
            "/Game/CinemaPBR/Materials/M_ShipHullCeramic",
            tex["T_PBR_BulkheadArmor_BC"], tex["T_PBR_BulkheadArmor_N"], tex["T_PBR_BulkheadArmor_R"],
            tint=(1.42, 1.46, 1.50), uv_tile=1.1, rough_scale=0.74, metal_const=0.28),
        "shipalloy": build_pbr_mat(
            "/Game/CinemaPBR/Materials/M_ShipAlloy",
            tex["T_PBR_ConsoleAlloy_BC"], tex["T_PBR_ConsoleAlloy_N"], tex["T_PBR_ConsoleAlloy_R"], tex["T_PBR_ConsoleAlloy_M"],
            tint=(1.22, 1.28, 1.34), uv_tile=1.4, rough_scale=0.72),
        "shipdarksteel": build_pbr_mat(
            "/Game/CinemaPBR/Materials/M_ShipDarkSteel",
            tex["T_PBR_ConsoleAlloy_BC"], tex["T_PBR_ConsoleAlloy_N"], tex["T_PBR_ConsoleAlloy_R"], tex["T_PBR_ConsoleAlloy_M"],
            tint=(0.56, 0.62, 0.68), uv_tile=1.6, rough_scale=0.85),
        "shipgoldfoil": build_pbr_mat(
            "/Game/CinemaPBR/Materials/M_ShipGoldFoil",
            tex["T_PBR_PipeThermal_BC"], tex["T_PBR_PipeThermal_N"], tex["T_PBR_PipeThermal_R"],
            tint=(1.95, 1.24, 0.24), uv_tile=2.2, rough_scale=0.45, metal_const=0.96),
        "shipsolarblue": build_pbr_mat(
            "/Game/CinemaPBR/Materials/M_ShipSolarBlue",
            tex["T_PBR_DeckGrating_BC"], tex["T_PBR_DeckGrating_N"],
            tint=(0.08, 0.24, 0.72), uv_tile=2.6, rough_const=0.18, metal_const=0.72, emissive_rgb=(0.02, 0.06, 0.16)),
        "shiphazard": build_pbr_mat(
            "/Game/CinemaPBR/Materials/M_ShipHazard",
            tex["T_PBR_HazardStripe_BC"], tex["T_PBR_HazardStripe_N"], tex["T_PBR_HazardStripe_R"],
            tint=(1.08, 1.04, 0.96), uv_tile=1.8, metal_const=0.28),
        "shipnavgreen": build_pbr_mat(
            "/Game/CinemaPBR/Materials/M_ShipNavGreen",
            None, tint=(0.06, 0.96, 0.42), rough_const=0.15, emissive_rgb=(0.08, 5.8, 2.0)),
        "shipcabinamber": build_pbr_mat(
            "/Game/CinemaPBR/Materials/M_ShipCabinAmber",
            None, tint=(1.0, 0.68, 0.18), rough_const=0.18, emissive_rgb=(5.8, 2.5, 0.32)),
        "shipengineglow": build_pbr_mat(
            "/Game/CinemaPBR/Materials/M_ShipEngineGlow",
            None, tint=(0.22, 0.82, 1.0), rough_const=0.14, emissive_rgb=(1.4, 7.2, 12.0)),
    }

    # Re-import updated SM_M3_Deck.fbx (flanked Pumps tanks so HYD/04 & Diverter panels are 100% readable!)
    reimport_mesh_preserving_materials(ROOT / "RawAssets/M3/Meshes/SM_M3_Deck.fbx", "/Game/M3/Meshes/SM_M3_Deck", complex_col=True)

    reimported_ships = []
    for fname in ("SM_Dock_Lifeboat.fbx", "SM_ChaoXun_Tender.fbx"):
        sm = import_static_mesh(ACT1_RAW / fname, "/Game/Act1/Meshes")
        for idx, slot in enumerate(sm.get_editor_property("static_materials")):
            keys = [token(slot.get_editor_property(k)) for k in ("imported_material_slot_name", "material_slot_name")]
            m = next((ship_mats[k] for k in keys if k in ship_mats), None)
            if m is None:
                m = next((ship_mats[k.rstrip("0123456789")] for k in keys if k.rstrip("0123456789") in ship_mats), None)
            require(m is not None, f"{fname}: unmatched aerospace ship material slot {keys}")
            sm.set_material(idx, m)
        if MESH_ED.get_num_uv_channels(sm, 0) >= 2:
            sm.set_editor_property("light_map_coordinate_index", 1)
        save(sm)
        reimported_ships.append(sm.get_name())

    # 6. Build dedicated Greeble PBR Materials & re-import zero-clipping SM_CinemaGreeble_M2/M3/M4
    g_mats = {
        "greeblesteel": build_pbr_mat("/Game/CinemaPBR/Materials/M_GreebleSteel",
            tex["T_PBR_ConsoleAlloy_BC"], tex["T_PBR_ConsoleAlloy_N"], tex["T_PBR_ConsoleAlloy_R"], tex["T_PBR_ConsoleAlloy_M"],
            tint=(0.86, 0.92, 0.96), uv_tile=1.2),
        "greeblepipe": build_pbr_mat("/Game/CinemaPBR/Materials/M_GreeblePipe",
            tex["T_PBR_PipeThermal_BC"], tex["T_PBR_PipeThermal_N"], tex["T_PBR_PipeThermal_R"], tex["T_PBR_PipeThermal_M"],
            tint=(0.95, 1.02, 1.06), uv_tile=1.4),
        "greeblehazard": build_pbr_mat("/Game/CinemaPBR/Materials/M_GreebleHazard",
            tex["T_PBR_HazardStripe_BC"], tex["T_PBR_HazardStripe_N"], tex["T_PBR_HazardStripe_R"],
            tint=(1.0, 1.0, 1.0), uv_tile=1.6, metal_const=0.25),
        "greeblewarmwood": build_pbr_mat("/Game/CinemaPBR/Materials/M_GreebleWarmWood",
            tex["T_PBR_NurseryWood_BC"], tex["T_PBR_NurseryWood_N"], tex["T_PBR_NurseryWood_R"],
            tint=(0.96, 0.88, 0.78), uv_tile=1.2, metal_const=0.02),
        "greebleamberled": build_pbr_mat("/Game/CinemaPBR/Materials/M_GreebleAmberLED",
            None, tint=(0.98, 0.64, 0.16), emissive_rgb=(6.2, 3.4, 0.6)),
        "greebletealled": build_pbr_mat("/Game/CinemaPBR/Materials/M_GreebleTealLED",
            None, tint=(0.24, 0.92, 0.88), emissive_rgb=(1.4, 5.6, 5.2)),
    }

    greebles = {}
    for p in sorted((PBR_RAW / "Meshes").glob("SM_CinemaGreeble_*.fbx")):
        sm = import_static_mesh(p, "/Game/CinemaPBR/Meshes")
        for idx, slot in enumerate(sm.get_editor_property("static_materials")):
            keys = [token(slot.get_editor_property(k)) for k in ("imported_material_slot_name", "material_slot_name")]
            m = next((g_mats[k] for k in keys if k in g_mats), None)
            if m is None:
                m = next((g_mats[k.rstrip("0123456789")] for k in keys if k.rstrip("0123456789") in g_mats), None)
            require(m is not None, f"{p.name}: unmatched greeble slot {keys}")
            sm.set_material(idx, m)
        save(sm)
        greebles[p.stem] = sm

    # 7. Dress, Hero-Frame Ships, and Cinema-Relight ALL 3 Main Gameplay Levels!
    levels_out = [
        dress_level(
            "/Game/Maps/L_Act1_Wangchao",
            greebles["SM_CinemaGreeble_M2"],
            spotlights=[
                ("DockAmberBeam", (-820, 40, 305), (-650, -40, 10), (1.0, 0.68, 0.24), 4600, 44, 6.8, 950),
                ("DockTealEntry", (-510, 0, 300), (-440, 0, 60), (0.28, 0.90, 0.88), 3400, 38, 5.8, 780),
                ("CommonsEarthShaft", (0, -320, 290), (0, 60, 40), (0.42, 0.78, 1.0), 5400, 54, 5.5, 1250),
                ("ClinicPathTeal", (340, -155, 330), (430, -155, 90), (0.22, 0.94, 0.78), 3200, 34, 6.4, 750),
                ("LiftPathAmber", (340, 195, 330), (430, 195, 90), (1.0, 0.66, 0.20), 3200, 34, 6.4, 750),
                ("QuartersWarmPool", (0, 720, 298), (0, 760, 40), (1.0, 0.82, 0.56), 4200, 62, 3.2, 950),
                ("QuartersWallFill", (0, 560, 180), (0, 1020, 175), (1.0, 0.84, 0.60), 2600, 68, 1.5, 950),
            ],
            fog_color=(0.07, 0.16, 0.22),
            fog_density=0.0072,
            sky_intensity=0.105,
            exposure_bias=-0.68,
            ship_transforms={
                # Dock Lifeboat rotated +180 deg so COAXIAL DOCKING RING, 6 petals, emerald lock beacons & cockpit face Dock window!
                "DockedRecoveryLifeboat": ((-1630, 25, 76), (0, -6, 236)),
                # Chao Xun shifted cleanly right of center mullion for unobstructed full broadside view!
                "ChaoXunTenderShip": ((230, -1420, 75), (0, 5, 58)),
            },
            rim_lights=[
                ("LifeboatOrbitalSun", (-1280, -360, 460), (-1630, 25, 180), 6200, 8500, 360, 240, 2000),
                ("LifeboatEarthFill", (-1500, 220, -240), (-1630, 25, 180), 7800, 3600, 360, 220, 1600),
                ("ChaoXunOrbitalKey", (-320, -980, 480), (95, -1420, 190), 6000, 11000, 440, 280, 2400),
                ("ChaoXunEarthFill", (320, -1200, -320), (95, -1420, 190), 7800, 4200, 440, 260, 2000),
            ],
        ),
        dress_level(
            "/Game/Maps/L_Medical_Lower",
            greebles["SM_CinemaGreeble_M3"],
            spotlights=[
                ("PumpsWellShaft", (-480, -40, 325), (-480, -90, -40), (0.24, 0.86, 0.94), 5000, 44, 7.2, 1050),
                ("PumpsHydAmber", (-580, 210, 310), (-600, 295, 110), (1.0, 0.68, 0.24), 3200, 38, 5.5, 750),
                ("GardenHeroGold", (230, -10, 315), (265, 60, 110), (1.0, 0.86, 0.62), 4600, 48, 4.5, 950),
                ("GardenMuralWarm", (420, 120, 310), (420, 320, 130), (1.0, 0.82, 0.54), 3600, 46, 3.8, 900),
                ("CradleEarthBeam", (1020, -280, 280), (1120, 40, 60), (0.38, 0.78, 1.0), 5200, 52, 5.8, 1200),
                ("CradlePodBeacon", (1280, 10, 315), (1300, 10, 40), (1.0, 0.74, 0.36), 4000, 44, 5.0, 900),
            ],
            fog_color=(0.07, 0.16, 0.20),
            fog_density=0.0070,
            sky_intensity=0.11,
            exposure_bias=-0.68,
            ship_transforms={
                "ChaoXunTenderShip": ((1020, -1420, 70), (0, 5, 56)),
            },
            rim_lights=[
                ("ChaoXunOrbitalKey", (640, -980, 460), (1020, -1420, 185), 6000, 11000, 440, 280, 2400),
                ("ChaoXunEarthFill", (1240, -1200, -300), (1020, -1420, 185), 7800, 4200, 440, 260, 2000),
            ],
        ),
        dress_level(
            "/Game/Maps/L_Relay_Upper",
            greebles["SM_CinemaGreeble_M4"],
            spotlights=[
                ("LiftShaftSodium", (-480, -50, 360), (-480, -90, -20), (1.0, 0.64, 0.18), 5400, 46, 7.6, 1150),
                ("LiftBreakerCyan", (-620, 200, 340), (-620, 290, 140), (0.32, 0.88, 0.96), 3000, 36, 5.0, 750),
                ("ArchiveSpoolAmber", (120, -160, 310), (120, -245, 110), (1.0, 0.72, 0.28), 3400, 40, 5.8, 820),
                ("ArchiveReelTeal", (480, -160, 310), (480, -245, 110), (0.24, 0.90, 0.86), 3400, 40, 5.8, 820),
                ("AntennaHelmCyan", (1020, 0, 335), (1020, 0, 70), (0.34, 0.84, 1.0), 5000, 48, 6.5, 1150),
                ("AntennaDawnRim", (1340, -280, 280), (1220, 120, 90), (0.58, 0.82, 1.0), 4600, 56, 4.5, 1250),
            ],
            fog_color=(0.06, 0.15, 0.22),
            fog_density=0.0070,
            sky_intensity=0.105,
            exposure_bias=-0.68,
            ship_transforms={
                "ChaoXunTenderShip": ((1260, -1380, 80), (0, 6, 54)),
                # Place CopperSeal solidly on top of ArchiveCrate inside the lift platform instead of floating by the guardrail!
                "Interact_Seal": ((-480, -55, 96), (0, 0, 0)),
            },
            rim_lights=[
                ("ChaoXunOrbitalKey", (880, -960, 480), (1260, -1380, 195), 6000, 11000, 440, 280, 2400),
                ("ChaoXunEarthFill", (1480, -1180, -300), (1260, -1380, 195), 7800, 4200, 440, 260, 2000),
                ("DishOrbitalSun", (1660, -360, 520), (1860, 0, 180), 6200, 8500, 380, 260, 2000),
            ],
        ),
    ]

    return {
        "status": "v13_cinema_overhaul_complete",
        "cinema_audio_reimported": audio_list,
        "aerospace_ships_reimported": reimported_ships,
        "pbr_textures_imported": len(tex),
        "materials_upgraded": len(upgraded_mats) + 1 + len(ship_mats),
        "levels_overhauled": levels_out,
    }


REPORT.parent.mkdir(parents=True, exist_ok=True)
try:
    res = build()
except Exception:
    err = traceback.format_exc()
    REPORT.write_text(json.dumps({"status": "failed", "error": err}, indent=2, ensure_ascii=False))
    ue.log_error(err)
    raise

REPORT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
ue.log("V1.3 Cinema Overhaul COMPLETE: " + json.dumps({
    "audio": len(res["cinema_audio_reimported"]),
    "ships": res["aerospace_ships_reimported"],
    "mats": res["materials_upgraded"],
}))
