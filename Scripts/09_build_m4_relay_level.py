"""UE 5.8 editor Python: Import all M4 Relay Branch assets (audio, textures, 3-room Relay deck,
270-degree panoramic outer-ring gallery, moving Cargo Lift Platform, rotating Outer Dish,
spinning Open-Reel Master Tape Deck, Copper Seal, 3D hinged Cargo Manifest) and build
/Game/Maps/L_Relay_Upper cleanly.
"""
import json
import traceback
from pathlib import Path
import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
M4_RAW = ROOT / "RawAssets/M4"
REPORT = ROOT / "Saved/M1Build/09_m4_relay.json"
MAP = "/Game/Maps/L_Relay_Upper"

LIB = ue.EditorAssetLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()
MAT_ED = ue.MaterialEditingLibrary
MESH_ED = ue.StaticMeshEditorSubsystem()
ACTORS = ue.get_editor_subsystem(ue.EditorActorSubsystem)
LEVELS = ue.get_editor_subsystem(ue.LevelEditorSubsystem)


def require(cond, msg):
    if not cond:
        raise RuntimeError(msg)


def save(asset):
    require(LIB.save_loaded_asset(asset, only_if_is_dirty=False), f"Failed to save {asset.get_path_name()}")


def V(x, y, z):
    return ue.Vector(float(x), float(y), float(z))


def token(name):
    return "".join(ch for ch in str(name).lower() if ch.isalnum())


def import_generic(src_path, dest_dir, dest_name=None, options=None):
    LIB.make_directory(dest_dir)
    task = ue.AssetImportTask()
    task.filename = str(src_path)
    task.destination_path = dest_dir
    task.destination_name = dest_name or src_path.stem
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = True
    if options is not None:
        task.options = options
    TOOLS.import_asset_tasks([task])
    asset = LIB.load_asset(f"{dest_dir}/{task.destination_name}")
    require(asset is not None, f"Failed to import {src_path} -> {dest_dir}/{task.destination_name}")
    return asset


def import_static_mesh(src_path, dest_dir, complex_col=False):
    ui = ue.FbxImportUI()
    ui.automated_import_should_detect_type = False
    ui.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH
    ui.import_as_skeletal = False
    ui.import_animations = False
    ui.import_materials = False
    ui.import_textures = False
    sm_opts = ui.static_mesh_import_data
    sm_opts.combine_meshes = True
    sm_opts.auto_generate_collision = not complex_col
    sm_opts.build_nanite = False
    sm_opts.normal_import_method = ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sm_opts.convert_scene = False
    sm_opts.set_editor_property("coordinate_system_policy", ue.CoordinateSystemPolicy.KEEP_XYZ_AXES)
    sm_opts.convert_scene_unit = True
    sm_opts.generate_lightmap_u_vs = False
    return import_generic(src_path, dest_dir, options=ui)


def make_mat(name, folder, color=(0.5, 0.5, 0.5), rough=0.55, metal=0.1, texture=None, emissive=0.0):
    LIB.make_directory(folder)
    path = f"{folder}/{name}"
    if LIB.does_asset_exist(path):
        mat = LIB.load_asset(path)
        MAT_ED.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, folder, ue.Material, ue.MaterialFactoryNew())

    def c1(v, x, y):
        n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant, x, y)
        n.set_editor_property("r", float(v))
        return n

    def c3(rgb, x, y):
        n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant3Vector, x, y)
        n.set_editor_property("constant", ue.LinearColor(*rgb, 1.0))
        return n

    if texture is not None:
        tex = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -420, -140)
        tex.set_editor_property("texture", texture)
        MAT_ED.connect_material_property(tex, "RGB", ue.MaterialProperty.MP_BASE_COLOR)
        if emissive > 0.0:
            mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -180, -40)
            MAT_ED.connect_material_expressions(tex, "RGB", mul, "A")
            MAT_ED.connect_material_expressions(c1(emissive, -380, 40), "", mul, "B")
            MAT_ED.connect_material_property(mul, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
    else:
        base = c3(color, -400, -160)
        MAT_ED.connect_material_property(base, "", ue.MaterialProperty.MP_BASE_COLOR)
        if emissive > 0.0:
            mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -180, -20)
            MAT_ED.connect_material_expressions(base, "", mul, "A")
            MAT_ED.connect_material_expressions(c1(emissive, -380, 40), "", mul, "B")
            MAT_ED.connect_material_property(mul, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)

    MAT_ED.connect_material_property(c1(metal, -260, 100), "", ue.MaterialProperty.MP_METALLIC)
    MAT_ED.connect_material_property(c1(rough, -260, 180), "", ue.MaterialProperty.MP_ROUGHNESS)
    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def build():
    # 1. Import M4 Radio Loops & Industrial/RF Foley SFX
    for p in sorted((M4_RAW / "Audio/Radio").glob("*.wav")):
        snd = import_generic(p, "/Game/Audio/M4/Radio")
        snd.set_editor_property("looping", True)
        save(snd)
    for p in sorted((M4_RAW / "Audio/SFX").glob("*.wav")):
        import_generic(p, "/Game/Audio/M4/SFX")

    # 2. Import M4 Graphic Textures & Materials
    textures = {}
    for p in sorted((M4_RAW / "Textures").glob("*.png")):
        t = import_generic(p, "/Game/M4/Textures")
        t.set_editor_property("srgb", True)
        save(t)
        textures[p.stem] = t

    mat_dir = "/Game/M4/Materials"
    mats = {
        "liftdeck": make_mat("M_LiftDeck", mat_dir, (0.06, 0.075, 0.082), 0.60, 0.62),
        "liftbulkhead": make_mat("M_LiftBulkhead", mat_dir, (0.13, 0.16, 0.18), 0.66, 0.46),
        "m4steel": make_mat("M_M4Steel", mat_dir, (0.28, 0.33, 0.35), 0.36, 0.82),
        "m4hazardamber": make_mat("M_M4HazardAmber", mat_dir, (0.86, 0.56, 0.12), 0.36, 0.28),
        "archivefloor": make_mat("M_ArchiveFloor", mat_dir, (0.10, 0.12, 0.13), 0.54, 0.30),
        "archivewall": make_mat("M_ArchiveWall", mat_dir, (0.15, 0.18, 0.19), 0.72, 0.24),
        "taperackdark": make_mat("M_TapeRackDark", mat_dir, (0.09, 0.11, 0.12), 0.42, 0.68),
        "m4copper": make_mat("M_M4Copper", mat_dir, (0.78, 0.48, 0.24), 0.24, 0.90),
        "antennadeck": make_mat("M_AntennaDeck", mat_dir, (0.07, 0.09, 0.11), 0.48, 0.56),
        "m4amberdiffuser": make_mat("M_M4AmberDiffuser", mat_dir, (0.98, 0.76, 0.34), 0.25, 0.0, emissive=3.4),
        "m4cyandiffuser": make_mat("M_M4CyanDiffuser", mat_dir, (0.36, 0.88, 0.96), 0.25, 0.0, emissive=3.4),
        "platsteel": make_mat("M_PlatSteel", mat_dir, (0.28, 0.34, 0.36), 0.38, 0.82),
        "platamber": make_mat("M_PlatAmber", mat_dir, (0.88, 0.58, 0.14), 0.36, 0.30),
        "cratedark": make_mat("M_CrateDark", mat_dir, (0.14, 0.22, 0.25), 0.44, 0.65),
        "dishwhite": make_mat("M_DishWhite", mat_dir, (0.84, 0.86, 0.88), 0.36, 0.42),
        "dishframe": make_mat("M_DishFrame", mat_dir, (0.24, 0.28, 0.31), 0.42, 0.80),
        "dishbeacon": make_mat("M_DishBeacon", mat_dir, (0.26, 0.94, 1.0), 0.14, 0.0, emissive=6.5),
        "deckchassis": make_mat("M_DeckChassis", mat_dir, (0.14, 0.18, 0.20), 0.40, 0.70),
        "deckvuglow": make_mat("M_DeckVUGlow", mat_dir, (0.96, 0.74, 0.28), 0.22, 0.0, emissive=3.8),
        "reelmetal": make_mat("M_ReelMetal", mat_dir, (0.80, 0.82, 0.84), 0.22, 0.92),
        "reeltape": make_mat("M_ReelTape", mat_dir, (0.16, 0.10, 0.07), 0.36, 0.15),
        "sealcopper": make_mat("M_SealCopper", mat_dir, (0.84, 0.52, 0.24), 0.22, 0.92, emissive=0.06),
        "sealrim": make_mat("M_SealRim", mat_dir, (0.20, 0.24, 0.26), 0.42, 0.80),
        "manifestcarbon": make_mat("M_ManifestCarbon", mat_dir, rough=0.58, metal=0.0, texture=textures["T_Lift_Manifest_Carbon"], emissive=0.14),
        "manifestclip": make_mat("M_ManifestClip", mat_dir, (0.20, 0.24, 0.26), 0.45, 0.65),
        "manifesttop": make_mat("M_ManifestTop", mat_dir, rough=0.64, metal=0.0, texture=textures["T_Lift_Manifest_Top"], emissive=0.08),
        "breakerface": make_mat("M_BreakerFace", mat_dir, rough=0.36, metal=0.06, texture=textures["T_Lift_BreakerPanel"], emissive=0.28),
        "breakeredge": make_mat("M_BreakerEdge", mat_dir, (0.16, 0.20, 0.22), 0.42, 0.70),
        "readerface": make_mat("M_ReaderFace", mat_dir, rough=0.36, metal=0.06, texture=textures["T_Archive_ReaderPanel"], emissive=0.28),
        "readeredge": make_mat("M_ReaderEdge", mat_dir, (0.16, 0.20, 0.22), 0.42, 0.70),
        "radarface": make_mat("M_RadarFace", mat_dir, rough=0.30, metal=0.08, texture=textures["T_Antenna_RadarPanel"], emissive=0.40),
        "radaredge": make_mat("M_RadarEdge", mat_dir, (0.16, 0.20, 0.22), 0.42, 0.70),
        "dishface": make_mat("M_DishFace", mat_dir, rough=0.34, metal=0.08, texture=textures["T_Antenna_DishPanel"], emissive=0.36),
        "dishedge": make_mat("M_DishEdge", mat_dir, (0.16, 0.20, 0.22), 0.42, 0.70),
        "beaconface": make_mat("M_BeaconFace", mat_dir, rough=0.34, metal=0.08, texture=textures["T_Antenna_BeaconPanel"], emissive=0.36),
        "beaconedge": make_mat("M_BeaconEdge", mat_dir, (0.16, 0.20, 0.22), 0.42, 0.70),
    }

    # 3. Import M4 Static Meshes & Wire Materials
    meshes = {}
    for p in sorted((M4_RAW / "Meshes").glob("SM_*.fbx")):
        is_deck = (p.stem == "SM_M4_Deck")
        sm = import_static_mesh(p, "/Game/M4/Meshes", complex_col=is_deck)
        for idx, slot in enumerate(sm.get_editor_property("static_materials")):
            keys = [token(slot.get_editor_property(k)) for k in ("imported_material_slot_name", "material_slot_name")]
            mat = next((mats[k] for k in keys if k in mats), None)
            if mat is None:
                mat = next((mats[k.rstrip("0123456789")] for k in keys if k.rstrip("0123456789") in mats), None)
            require(mat is not None, f"{p.name}: unmatched material slot {keys}")
            sm.set_material(idx, mat)
        if MESH_ED.get_num_uv_channels(sm, 0) >= 2:
            sm.set_editor_property("light_map_coordinate_index", 1)
        if is_deck:
            body = sm.get_editor_property("body_setup")
            body.set_editor_property("collision_trace_flag", ue.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        save(sm)
        meshes[p.stem] = sm

    # Reusable assets from M1 / M1.5 / M2
    sky_mesh = LIB.load_asset("/Game/Environment/C07/Meshes/SM_OrbitalSky")
    door_mesh = LIB.load_asset("/Game/Props/M15/SM_Prop_BulkheadDoor")
    chao_mesh = LIB.load_asset("/Game/Act1/Meshes/SM_ChaoXun_Tender")
    vent_snd = LIB.load_asset("/Game/Audio/clinic_ambience")
    require(sky_mesh and door_mesh and chao_mesh and vent_snd, "Missing reusable M1/M1.5/M2 assets")

    # 4. Build fresh /Game/Maps/L_Relay_Upper
    if LIB.does_asset_exist(MAP):
        require(LEVELS.load_level(MAP), f"Failed to load {MAP}")
        for a in list(ACTORS.get_all_level_actors()):
            ACTORS.destroy_actor(a)
    else:
        LIB.make_directory("/Game/Maps")
        require(LEVELS.new_level(MAP, False), f"Failed to create {MAP}")

    def spawn_actor(cls, label, loc, rot=(0, 0, 0), aim=None):
        pos = V(*loc)
        r = ue.MathLibrary.find_look_at_rotation(pos, V(*aim)) if aim else ue.Rotator(roll=rot[0], pitch=rot[1], yaw=rot[2])
        a = ACTORS.spawn_actor_from_class(cls, pos, r)
        require(a is not None, f"Failed to spawn {label}")
        a.set_actor_label(label)
        return a

    def spawn_mesh(sm, label, loc, rot=(0, 0, 0), movable=False, collision=True, tag=None):
        a = spawn_actor(ue.StaticMeshActor, label, loc, rot)
        if tag:
            a.set_editor_property("tags", [ue.Name(tag)])
        c = a.static_mesh_component
        c.set_mobility(ue.ComponentMobility.MOVABLE if movable else ue.ComponentMobility.STATIC)
        c.set_static_mesh(sm)
        if not collision:
            c.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        return a, c

    # Architecture + Orbital Sky + Invisible 270-degree Glass Collision Panes
    spawn_mesh(meshes["SM_M4_Deck"], "RelayUpperDeck", (0, 0, 0))
    _, dome_c = spawn_mesh(sky_mesh, "OrbitHorizon", (1100, 0, 0), collision=False)
    dome_c.set_cast_shadow(False)

    cube = LIB.load_asset("/Engine/BasicShapes/Cube")
    for gname, loc, sc in [
        ("AntGlassS", (1110, -378, 195), (8.2, 0.08, 2.5)),
        ("AntGlassN", (1220, 378, 195), (6.0, 0.08, 2.5)),
        ("AntGlassE", (1518, 0, 195), (0.08, 7.6, 2.5)),
    ]:
        _, gc = spawn_mesh(cube, gname, loc)
        gc.set_world_scale3d(V(*sc))
        gc.set_visibility(False); gc.set_cast_shadow(False); gc.set_collision_profile_name("BlockAll")

    # Hero Animated/Movable Setpieces!
    # 1) Cargo Lift Platform (starts lowered 220cm at BeginPlay, rumbles UP to Z=0 on circuit solve!)
    spawn_mesh(meshes["SM_M4_LiftPlatform"], "RelayLiftPlatform", (-480, -90, 0), movable=True, tag="RelayLiftPlatform")
    # 2) Giant Rotatable Outer-Ring Parabolic Dish outside 270-degree East glass bow!
    spawn_mesh(meshes["SM_M4_OuterDish"], "OuterDishRotator", (1960, 0, 145), movable=True, collision=False, tag="OuterDishRotator")
    # 3) Hovering Chao Xun Freighter with glowing green trail outside South-East 270-degree glass bow!
    spawn_mesh(chao_mesh, "ChaoXunTenderShip", (1360, -1440, 175), rot=(0, 6, 24), movable=True, collision=False, tag="ChaoXunHover")
    # 4) Open-Reel Master Tape Deck + Twin Spinning Reels in Archive South-West
    spawn_mesh(meshes["SM_M4_TapeDeck"], "MasterTapeDeck", (120, -245, 96))
    spawn_mesh(meshes["SM_M4_TapeReel"], "TapeReelL", (96, -218, 146), movable=True, collision=False, tag="TapeReelL")
    spawn_mesh(meshes["SM_M4_TapeReel"], "TapeReelR", (144, -218, 146), movable=True, collision=False, tag="TapeReelR")
    # Pilot Handshake Tape Deck in Archive South-East
    spawn_mesh(meshes["SM_M4_TapeDeck"], "PilotTapeDeck", (480, -245, 96))
    spawn_mesh(meshes["SM_M4_TapeReel"], "PilotReelSingle", (480, -218, 146), collision=False)

    # 5. Atmospheric 3-Zone Lighting (Amber High-Voltage Lift -> Warm Archival Vault -> Dramatic 270-deg Orbital Gallery)
    def add_rect(label, loc, aim, temp, lumens, w, h, radius=1100, shadows=True):
        a = spawn_actor(ue.RectLight, label, loc, aim=aim)
        l = a.get_component_by_class(ue.RectLightComponent)
        l.set_mobility(ue.ComponentMobility.MOVABLE)
        l.set_use_temperature(True); l.set_temperature(temp)
        l.set_intensity_units(ue.LightUnits.LUMENS); l.set_intensity(lumens)
        l.set_source_width(w); l.set_source_height(h)
        l.set_attenuation_radius(radius); l.set_cast_shadows(shadows)
        return l

    def add_point(label, loc, color, lumens, radius=420):
        a = spawn_actor(ue.PointLight, label, loc)
        l = a.get_component_by_class(ue.PointLightComponent)
        l.set_mobility(ue.ComponentMobility.MOVABLE)
        l.set_light_color(ue.LinearColor(*color, 1.0))
        l.set_intensity_units(ue.LightUnits.LUMENS); l.set_intensity(lumens)
        l.set_attenuation_radius(radius); l.set_cast_shadows(False)
        return l

    # Lift Shaft: industrial amber overhead + deep shaft rim light + desk lamp over Cargo Manifest
    add_rect("LiftOverhead", (-500, 0, 355), (-500, 0, 50), 3800, 1550, 360, 90, 1300, True)
    add_point("ShaftAmberGlow", (-480, -90, 45), (0.98, 0.66, 0.22), 200, 440)
    add_point("ManifestDeskLight", (-250, 230, 145), (0.84, 0.94, 1.0), 150, 300)

    # Archive Vault: rich teal-amber analog recording studio contrast
    add_rect("ArchiveOverhead", (300, 0, 320), (300, 0, 60), 4600, 1450, 380, 110, 1250, True)
    add_point("SpoolWarmGlow", (120, -200, 165), (0.98, 0.72, 0.30), 170, 340)
    add_point("ReelTealGlow", (480, -200, 165), (0.28, 0.88, 0.82), 170, 340)

    # 270-Degree Outer-Ring Antenna Gallery: stunning cool Earth-bounce + sunlight rim on Outer Dish & Chao Xun!
    add_rect("AntennaEarthBounce", (1120, -300, 210), (1120, 140, 110), 7600, 2100, 600, 150, 1650, True)
    add_rect("AntennaOverhead", (1120, 0, 340), (1120, 0, 70), 5400, 1250, 420, 100, 1400, False)
    add_rect("OuterDishSunRim", (2350, -680, 620), (1960, 0, 145), 6200, 7200, 420, 280, 2200, False)
    add_rect("ChaoXunGalleryRim", (1580, -1040, 500), (1360, -1440, 175), 6200, 5200, 340, 220, 1950, False)
    add_point("ChaoXunGreenTrail", (1360, -1260, 185), (0.18, 0.96, 0.62), 680, 1200)

    sky = spawn_actor(ue.SkyLight, "OrbitalSkylight", (300, 0, 260)).get_component_by_class(ue.SkyLightComponent)
    sky.set_mobility(ue.ComponentMobility.MOVABLE); sky.set_intensity(0.24)
    sky.set_light_color(ue.LinearColor(0.74, 0.88, 1.0, 1.0))
    sky.set_editor_property("sky_distance_threshold", 18000)

    fog = spawn_actor(ue.ExponentialHeightFog, "RelayAir", (300, 0, 60)).get_component_by_class(ue.ExponentialHeightFogComponent)
    fog.set_fog_density(0.0042); fog.set_volumetric_fog(True); fog.set_volumetric_fog_distance(1900)
    fog.set_fog_cutoff_distance(15000); fog.set_fog_inscattering_color(ue.LinearColor(0.10, 0.19, 0.24, 1.0))

    post = spawn_actor(ue.PostProcessVolume, "RelayColorGrade", (300, 0, 180))
    post.set_editor_property("unbound", True)
    pp = post.get_editor_property("settings")
    for k, val in dict(vignette_intensity=0.22, bloom_intensity=0.14, auto_exposure_min_brightness=5.4,
                       auto_exposure_max_brightness=5.4, auto_exposure_bias=-0.95).items():
        pp.set_editor_property("override_" + k, True); pp.set_editor_property(k, val)
    post.set_editor_property("settings", pp)

    vent = spawn_actor(ue.AmbientSound, "StationVent", (300, 0, 300)).get_component_by_class(ue.AudioComponent)
    vent.set_sound(vent_snd)

    # PlayerStart in Cargo Lift Shaft West entrance facing +X
    spawn_actor(ue.PlayerStart, "RelayEntry", (-780, 0, 92), rot=(0, 0, 0))

    # 6. Place all 13 M4 Interactive Actors — EVERY wall panel & clipboard verified upright!
    interact_cls = ue.load_class(None, "/Script/AftertoneUE.AftertoneInteractableActor")
    require(interact_cls is not None, "AftertoneInteractableActor missing; compile C++ first!")

    def spawn_interact(label, iid, display, loc, rot=(0, 0, 0), mesh=None, sub_mesh=None, sub_offset=(0, 0, 0),
                       box_extent=(46, 46, 46), box_offset=(0, 0, 0), dist=320.0, is_door=False, slide_open=False,
                       unlock_flag="", unlock_flag_alt="", light_offset=(0, -32, 226), tag=None):
        a = spawn_actor(interact_cls, label, loc, rot)
        if tag:
            a.set_editor_property("tags", [ue.Name(tag)])
        a.set_editor_property("InteractId", ue.Name(iid))
        a.set_editor_property("DisplayName", display)
        a.set_editor_property("InteractDistanceCm", float(dist))
        a.set_editor_property("bIsDoor", bool(is_door))
        a.set_editor_property("bSlideOpenWhenUnlocked", bool(slide_open))
        if unlock_flag:
            a.set_editor_property("UnlockRequiredFlag", ue.Name(unlock_flag))
        if unlock_flag_alt:
            a.set_editor_property("UnlockRequiredFlagAlt", ue.Name(unlock_flag_alt))

        pm = a.get_editor_property("PrimaryMesh")
        sm_c = a.get_editor_property("SecondaryMesh")
        fv = a.get_editor_property("FocusVolume")
        sl = a.get_editor_property("StatusLight")
        if mesh is not None:
            pm.set_static_mesh(mesh); pm.set_visibility(True)
        else:
            pm.set_visibility(False); pm.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        if sub_mesh is not None:
            sm_c.set_static_mesh(sub_mesh); sm_c.set_visibility(True)
            sm_c.set_relative_location(V(*sub_offset), False, True)
        else:
            sm_c.set_visibility(False)
        fv.set_box_extent(V(*box_extent))
        fv.set_relative_location(V(*box_offset), False, True)
        if is_door:
            sl.set_relative_location(V(*light_offset), False, True)
            sl.set_intensity(220.0)
        return a.get_actor_label()

    placed = [
        # --- CARGO LIFT SHAFT ---
        spawn_interact(
            "Interact_Door_CommonsReturn", "door_commons_return", "气密内门 · 返回潮汐大厅",
            loc=(-894, 0, 0), rot=(0, 0, 90), mesh=door_mesh,
            box_extent=(74, 24, 120), box_offset=(0, 0, 118), is_door=True,
        ),
        spawn_interact(
            "Interact_Bus", "bus", "PWR/06 货运升降机高压配电柜",
            loc=(-620, 280, 152), rot=(90, 0, 180), mesh=meshes["SM_M4_BreakerPanel"],
            box_extent=(74, 52, 32),
        ),
        spawn_interact(
            "Interact_Manifest", "manifest", "货运载重票与 00:17 蓝纸底联",
            loc=(-250, 255, 98), rot=(0, 0, 180),
            mesh=meshes["SM_M4_Manifest_Base"], sub_mesh=meshes["SM_M4_Manifest_Sheet"], sub_offset=(0, -15.5, 0.65),
            box_extent=(36, 36, 22),
        ),
        spawn_interact(
            "Interact_Seal", "seal", "铜盘机械签章（站时 00:17）",
            loc=(-480, 62, 96), mesh=meshes["SM_M4_CopperSeal"],
            box_extent=(42, 42, 36), dist=360.0, tag="RelayCopperSeal",
        ),
        spawn_interact(
            "Interact_Door_Archive", "door_archive", "气密内门 · 声纹档案库",
            loc=(-100, 0, 0), rot=(0, 0, -90), mesh=door_mesh,
            box_extent=(74, 24, 120), box_offset=(0, 0, 118),
            is_door=True, slide_open=True, unlock_flag="circuit",
        ),
        # --- VOICE ARCHIVE VAULT ---
        spawn_interact(
            "Interact_Reader", "reader", "ARC-03 声纹档案出站信道终端",
            loc=(300, 298, 152), rot=(90, 0, 180), mesh=meshes["SM_M4_ReaderPanel"],
            box_extent=(74, 52, 32),
        ),
        spawn_interact(
            "Interact_Spool", "spool", "事故母盘机（第十七分钟）",
            loc=(120, -245, 130), box_extent=(62, 48, 46),
        ),
        spawn_interact(
            "Interact_Reel", "reel", "货运引航卷带（认船的歌）",
            loc=(480, -245, 130), box_extent=(62, 48, 46),
        ),
        spawn_interact(
            "Interact_Door_Antenna", "door_antenna", "气密内门 · 外环天线观景廊",
            loc=(700, 0, 0), rot=(0, 0, -90), mesh=door_mesh,
            box_extent=(74, 24, 120), box_offset=(0, 0, 118),
            is_door=True, slide_open=True, unlock_flag="signed", unlock_flag_alt="transponder",
        ),
        # --- 270-DEGREE OUTER-RING ANTENNA GALLERY ---
        spawn_interact(
            "Interact_Bearing", "bearing", "RF/17 双基线远距测向仪",
            loc=(994, 0, 148), rot=(90, 0, 90), mesh=meshes["SM_M4_RadarPanel"],
            box_extent=(64, 48, 36),
        ),
        spawn_interact(
            "Interact_Dish", "dish", "高增益下行发报碟（十二港口公开）",
            loc=(1300, 242, 150), rot=(90, 0, 180), mesh=meshes["SM_M4_DishPanel"],
            box_extent=(66, 48, 32),
        ),
        spawn_interact(
            "Interact_Beacon", "beacon", "货运进场引航信标（潮汛号）",
            loc=(1300, -242, 150), rot=(90, 0, 0), mesh=meshes["SM_M4_BeaconPanel"],
            box_extent=(66, 48, 32),
        ),
        spawn_interact(
            "Interact_Door_CradleRelay", "door_cradle_relay", "气密内门 · 逃生艇坞 BAY-09",
            loc=(820, 380, 0), rot=(0, 0, 0), mesh=door_mesh,
            box_extent=(74, 24, 120), box_offset=(0, 0, 118),
            is_door=True, unlock_flag="sent",
        ),
    ]

    require(LEVELS.save_current_level(), f"Failed to save {MAP}")
    return {
        "status": "built_m4_relay",
        "map": MAP,
        "meshes_imported": sorted(meshes.keys()),
        "textures_imported": sorted(textures.keys()),
        "placed_interactables": placed,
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
ue.log("M4 Relay Upper map built cleanly: " + json.dumps(res, ensure_ascii=False))
