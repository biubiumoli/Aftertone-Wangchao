"""Build /Game/Maps/L_Act1_Wangchao (M2 Act 1: Dock + Commons + Quarters) in UE 5.8."""
import json
import re
import shutil
import traceback
from pathlib import Path
import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
ACT1_RAW = ROOT / "RawAssets/Act1"
MAP = "/Game/Maps/L_Act1_Wangchao"
REPORT = ROOT / "Saved/M1Build/07_m2_act1.json"

LIB = ue.EditorAssetLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()
ACTORS = ue.get_editor_subsystem(ue.EditorActorSubsystem)
LEVELS = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
MESH_ED = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
MEL = ue.MaterialEditingLibrary
V = ue.Vector


def require(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def save(asset):
    require(LIB.save_loaded_asset(asset, False), f"Save failed: {asset.get_path_name()}")


def import_file(path: Path, dest_dir: str, dest_name: str = None, complex_col: bool = False):
    LIB.make_directory(dest_dir)
    name = dest_name or path.stem
    task = ue.AssetImportTask()
    task.filename = str(path)
    task.destination_path = dest_dir
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = True
    if path.suffix.lower() == ".fbx":
        opt = ue.FbxImportUI()
        opt.set_editor_property("automated_import_should_detect_type", False)
        opt.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH
        opt.import_as_skeletal = False
        opt.import_mesh = True
        opt.override_full_name = True
        opt.import_materials = False
        opt.import_textures = False
        sm_data = opt.static_mesh_import_data
        for k, v in dict(
            combine_meshes=True,
            generate_lightmap_u_vs=False,
            auto_generate_collision=not complex_col,
            convert_scene=False,
            convert_scene_unit=True,
            force_front_x_axis=False,
            coordinate_system_policy=ue.CoordinateSystemPolicy.KEEP_XYZ_AXES,
            normal_import_method=ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS,
        ).items():
            sm_data.set_editor_property(k, v)
        task.options = opt
        task.factory = ue.FbxFactory()
    TOOLS.import_asset_tasks([task])
    asset = LIB.load_asset(f"{dest_dir}/{name}")
    require(asset is not None, f"Import failed: {path} -> {dest_dir}/{name}")
    return asset


def make_mat(name, folder, color=(0.5, 0.5, 0.5), rough=0.5, metal=0.0, texture=None, emissive=0.0):
    LIB.make_directory(folder)
    full = f"{folder}/{name}"
    m = LIB.load_asset(full) if LIB.does_asset_exist(full) else TOOLS.create_asset(
        name, folder, ue.Material, ue.MaterialFactoryNew()
    )
    MEL.delete_all_material_expressions(m)

    def node(cls, x=0, y=0):
        return MEL.create_material_expression(m, cls, x, y)

    def plug(expr, slot, out=""):
        require(
            MEL.connect_material_property(expr, out, getattr(ue.MaterialProperty, "MP_" + slot)),
            f"{name}: connect {out} -> {slot}",
        )

    def scalar(val, x=-240, y=140):
        c = node(ue.MaterialExpressionConstant, x, y)
        c.set_editor_property("r", float(val))
        return c

    if texture is not None:
        ts = node(ue.MaterialExpressionTextureSample, -340, -60)
        ts.set_editor_property("texture", texture)
        ts.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_COLOR)
        plug(ts, "BASE_COLOR", "RGB")
        if emissive > 0.0:
            mul = node(ue.MaterialExpressionMultiply, -140, 20)
            mul.set_editor_property("const_b", float(emissive))
            MEL.connect_material_expressions(ts, "RGB", mul, "A")
            plug(mul, "EMISSIVE_COLOR")
    else:
        col = node(ue.MaterialExpressionConstant3Vector, -320, -60)
        col.set_editor_property("constant", ue.LinearColor(color[0], color[1], color[2], 1.0))
        plug(col, "BASE_COLOR")
        if emissive > 0.0:
            mul = node(ue.MaterialExpressionMultiply, -140, 20)
            mul.set_editor_property("const_b", float(emissive))
            MEL.connect_material_expressions(col, "", mul, "A")
            plug(mul, "EMISSIVE_COLOR")

    plug(scalar(rough, -240, 120), "ROUGHNESS")
    plug(scalar(metal, -240, 220), "METALLIC")
    MEL.recompile_material(m)
    save(m)
    return m


def token(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def build():
    # 1. Import M2 audio (voices, looping radio + dedicated buoy_loop, Foley SFX)
    for name in ("buoy", "lu_confession", "lu_cargo", "port_witness"):
        import_file(ROOT / f"RawAssets/Audio/Voices/{name}.wav", "/Game/Audio/Voices")

    buoy_loop_wav = ROOT / "RawAssets/Audio/Radio/buoy_loop.wav"
    shutil.copy2(ROOT / "RawAssets/Audio/Voices/buoy.wav", buoy_loop_wav)
    for p in sorted((ROOT / "RawAssets/Audio/Radio").glob("*.wav")):
        snd = import_file(p, "/Game/Audio/Radio")
        snd.set_editor_property("looping", True)
        save(snd)

    for p in sorted((ROOT / "RawAssets/Audio/SFX").glob("*.wav")):
        snd = import_file(p, "/Game/Audio/SFX")
        if p.stem == "sfx_contact_heartbeat":
            snd.set_editor_property("looping", True)
            save(snd)

    # 2. Import M2 Chinese textures & create materials
    tex_dir = "/Game/Act1/Textures"
    mat_dir = "/Game/Act1/Materials"
    textures = {p.stem: import_file(p, tex_dir) for p in sorted((ACT1_RAW / "Textures").glob("*.png"))}

    mats = {
        "act1deck": make_mat("M_Act1Deck", mat_dir, (0.055, 0.075, 0.082), 0.68, 0.58),
        "act1bulkhead": make_mat("M_Act1Bulkhead", mat_dir, (0.14, 0.18, 0.19), 0.66, 0.45),
        "quarterswall": make_mat("M_QuartersWall", mat_dir, (0.20, 0.21, 0.19), 0.74, 0.20),
        "act1steel": make_mat("M_Act1Steel", mat_dir, (0.28, 0.33, 0.34), 0.36, 0.80),
        "act1diffuser": make_mat("M_Act1Diffuser", mat_dir, (0.58, 0.82, 0.85), 0.30, 0.0, emissive=3.2),
        "quartersdiffuser": make_mat("M_QuartersDiffuser", mat_dir, (0.96, 0.78, 0.48), 0.30, 0.0, emissive=2.8),
        "cablemedicalgreen": make_mat("M_CableMedicalGreen", mat_dir, (0.12, 0.76, 0.54), 0.32, 0.15, emissive=1.8),
        "cablerelayamber": make_mat("M_CableRelayAmber", mat_dir, (0.92, 0.52, 0.14), 0.32, 0.15, emissive=1.6),
        "quartersbunk": make_mat("M_QuartersBunk", mat_dir, (0.24, 0.28, 0.30), 0.78, 0.15),
        "quartersblanket": make_mat("M_QuartersBlanket", mat_dir, (0.34, 0.42, 0.44), 0.88, 0.0),
        "act1console": make_mat("M_Act1Console", mat_dir, (0.11, 0.15, 0.16), 0.46, 0.64),
        "cellbody": make_mat("M_CellBody", mat_dir, (0.14, 0.22, 0.24), 0.38, 0.75),
        "cellhandle": make_mat("M_CellHandle", mat_dir, (0.92, 0.70, 0.14), 0.32, 0.22),
        "cellchargeled": make_mat("M_CellChargeLED", mat_dir, (0.16, 0.94, 0.70), 0.18, 0.0, emissive=4.8),
        "buoychassis": make_mat("M_BuoyChassis", mat_dir, (0.12, 0.16, 0.17), 0.44, 0.68),
        "buoyscreen": make_mat("M_BuoyScreen", mat_dir, (0.08, 0.34, 0.30), 0.22, 0.05, emissive=2.2),
        "buoyredbtn": make_mat("M_BuoyRedBtn", mat_dir, (0.94, 0.20, 0.14), 0.26, 0.10, emissive=3.2),
        "buoypaper": make_mat("M_BuoyPaper", mat_dir, (0.90, 0.88, 0.80), 0.76, 0.0),
        "evacboardface": make_mat("M_EvacBoardFace", mat_dir, rough=0.52, metal=0.0, texture=textures["T_Commons_EvacBoard"], emissive=0.14),
        "evacboardedge": make_mat("M_EvacBoardEdge", mat_dir, (0.18, 0.22, 0.23), 0.44, 0.72),
        "rosterfront": make_mat("M_RosterFront", mat_dir, rough=0.62, metal=0.0, texture=textures["T_Quarters_Roster"], emissive=0.08),
        "rosteredge": make_mat("M_RosterEdge", mat_dir, (0.82, 0.80, 0.74), 0.80, 0.0),
        "distributorface": make_mat("M_DistributorFace", mat_dir, rough=0.34, metal=0.10, texture=textures["T_Commons_Distributor"], emissive=0.45),
        "distributoredge": make_mat("M_DistributorEdge", mat_dir, (0.14, 0.18, 0.19), 0.44, 0.70),
        "lockertagface": make_mat("M_LockerTagFace", mat_dir, rough=0.56, metal=0.0, texture=textures["T_Dock_LockerTag"], emissive=0.10),
        "lockertagedge": make_mat("M_LockerTagEdge", mat_dir, (0.20, 0.24, 0.25), 0.50, 0.50),
        "shiphull": make_mat("M_ShipHull", mat_dir, (0.36, 0.40, 0.42), 0.44, 0.62),
        "shipdark": make_mat("M_ShipDark", mat_dir, (0.10, 0.13, 0.14), 0.54, 0.72),
        "shipnavlight": make_mat("M_ShipNavLight", mat_dir, (0.24, 0.94, 0.70), 0.18, 0.0, emissive=6.5),
    }

    # 3. Import M2 meshes & wire materials
    meshes = {}
    for p in sorted(ACT1_RAW.glob("SM_*.fbx")):
        is_deck = (p.stem == "SM_Act1_Deck")
        sm = import_file(p, "/Game/Act1/Meshes", complex_col=is_deck)
        for idx, slot in enumerate(sm.get_editor_property("static_materials")):
            keys = [token(slot.get_editor_property(k)) for k in ("imported_material_slot_name", "material_slot_name")]
            mat = next((mats[k] for k in keys if k in mats), None)
            require(mat is not None, f"{p.name}: unmatched material slot {keys}")
            sm.set_material(idx, mat)
        if MESH_ED.get_num_uv_channels(sm, 0) >= 2:
            sm.set_editor_property("light_map_coordinate_index", 1)
        if is_deck:
            body = sm.get_editor_property("body_setup")
            body.set_editor_property("collision_trace_flag", ue.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        save(sm)
        meshes[p.stem] = sm

    # Reuse Clinic's orbital sky dome, ambient vent sound, and M1.5 bulkhead door mesh!
    sky_mesh = LIB.load_asset("/Game/Environment/C07/Meshes/SM_OrbitalSky")
    door_mesh = LIB.load_asset("/Game/Props/M15/SM_Prop_BulkheadDoor")
    vent_snd = LIB.load_asset("/Game/Audio/clinic_ambience")
    require(sky_mesh and door_mesh and vent_snd, "Missing reusable M1/M1.5 assets")

    # 4. Create fresh /Game/Maps/L_Act1_Wangchao
    if LIB.does_asset_exist(MAP):
        require(LEVELS.load_level(MAP), f"Failed to load existing {MAP}")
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

    def spawn_mesh(sm, label, loc, rot=(0, 0, 0), movable=False, collision=True):
        a = spawn_actor(ue.StaticMeshActor, label, loc, rot)
        c = a.static_mesh_component
        c.set_mobility(ue.ComponentMobility.MOVABLE if movable else ue.ComponentMobility.STATIC)
        c.set_static_mesh(sm)
        if not collision:
            c.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        return a, c

    # Architecture + Orbital Sky + Viewport Ships
    spawn_mesh(meshes["SM_Act1_Deck"], "Act1StationDeck", (0, 0, 0))
    _, dome_c = spawn_mesh(sky_mesh, "OrbitHorizon", (0, 0, 0), collision=False)
    dome_c.set_cast_shadow(False)

    # Invisible pressure window collision panes (West Airlock & South Commons panoramic)
    cube = LIB.load_asset("/Engine/BasicShapes/Cube")
    _, w1 = spawn_mesh(cube, "DockViewportGlassCol", (-1066, 0, 180))
    w1.set_world_scale3d(V(0.08, 5.4, 2.6))
    w1.set_visibility(False); w1.set_cast_shadow(False); w1.set_collision_profile_name("BlockAll")
    _, w2 = spawn_mesh(cube, "CommonsViewportGlassCol", (0, -386, 186))
    w2.set_world_scale3d(V(9.0, 0.08, 2.6))
    w2.set_visibility(False); w2.set_cast_shadow(False); w2.set_collision_profile_name("BlockAll")

    # Real 3D Chao Xun freighter hovering outside Commons south viewport + Docked Lifeboat outside Airlock west viewport!
    chao, _ = spawn_mesh(meshes["SM_ChaoXun_Tender"], "ChaoXunTenderShip", (120, -1450, 145), rot=(0, 6, 26), movable=True, collision=False)
    chao.set_editor_property("tags", [ue.Name("ChaoXunHover")])
    spawn_mesh(meshes["SM_Dock_Lifeboat"], "DockedRecoveryLifeboat", (-1560, 10, 115), rot=(0, 0, 90), collision=False)

    # 5. Atmospheric 3-Zone Lighting & Post-Process
    def add_rect(label, loc, aim, temp, lumens, w, h, radius=900, shadows=True):
        a = spawn_actor(ue.RectLight, label, loc, aim=aim)
        l = a.get_component_by_class(ue.RectLightComponent)
        l.set_mobility(ue.ComponentMobility.MOVABLE)
        l.set_use_temperature(True); l.set_temperature(temp)
        l.set_intensity_units(ue.LightUnits.LUMENS); l.set_intensity(lumens)
        l.set_source_width(w); l.set_source_height(h)
        l.set_attenuation_radius(radius); l.set_cast_shadows(shadows)
        return l

    def add_point(label, loc, color, lumens, radius=420, shadows=False):
        a = spawn_actor(ue.PointLight, label, loc)
        l = a.get_component_by_class(ue.PointLightComponent)
        l.set_mobility(ue.ComponentMobility.MOVABLE)
        l.set_light_color(ue.LinearColor(*color, 1.0))
        l.set_intensity_units(ue.LightUnits.LUMENS); l.set_intensity(lumens)
        l.set_attenuation_radius(radius); l.set_cast_shadows(shadows)
        return l

    # Dock lighting (cool orbital cyan + red buoy accent + teal cell pedestal)
    add_rect("DockOverhead", (-740, 0, 310), (-720, 0, 80), 5600, 1150, 240, 80, 950, True)
    add_point("DockBuoyGlow", (-640, -195, 130), (0.95, 0.28, 0.22), 120, 260)
    add_point("DockCellGlow", (-640, 195, 132), (0.18, 0.92, 0.72), 140, 260)

    # Commons lighting (dramatic cool Earth bounce from south window + warm service fill + Chao Xun rim!)
    add_rect("CommonsEarthBounce", (0, -320, 210), (0, 120, 110), 7600, 1850, 560, 130, 1450, True)
    add_rect("CommonsServiceKey", (40, 120, 330), (140, 20, 90), 4200, 1100, 240, 240, 1250, False)
    add_rect("ChaoXunSunRim", (320, -1080, 460), (120, -1450, 145), 6200, 4800, 320, 220, 1800, False)
    add_point("CommonsShortwaveLED", (0, -320, 128), (0.20, 0.90, 0.70), 90, 220)

    # Quarters lighting (warm lived-in 3100 K domestic glow!)
    add_rect("QuartersWarmCeiling", (0, 740, 305), (0, 740, 60), 3200, 1050, 220, 90, 1000, True)
    add_point("QuartersDeskLamp", (-205, 620, 138), (1.0, 0.80, 0.50), 180, 340)
    add_point("QuartersBedsideLamp", (225, 835, 130), (1.0, 0.76, 0.45), 140, 300)

    sky = spawn_actor(ue.SkyLight, "OrbitalSkylight", (0, 0, 260)).get_component_by_class(ue.SkyLightComponent)
    sky.set_mobility(ue.ComponentMobility.MOVABLE); sky.set_intensity(0.22)
    sky.set_light_color(ue.LinearColor(0.70, 0.88, 1.0, 1.0))
    sky.set_editor_property("sky_distance_threshold", 18000)

    fog = spawn_actor(ue.ExponentialHeightFog, "StationAir", (0, 0, 60)).get_component_by_class(ue.ExponentialHeightFogComponent)
    fog.set_fog_density(0.005); fog.set_volumetric_fog(True); fog.set_volumetric_fog_distance(1800)
    fog.set_fog_cutoff_distance(15000); fog.set_fog_inscattering_color(ue.LinearColor(0.11, 0.22, 0.26, 1.0))

    post = spawn_actor(ue.PostProcessVolume, "Act1ColorGrade", (0, 0, 180))
    post.set_editor_property("unbound", True)
    pp = post.get_editor_property("settings")
    for k, val in dict(vignette_intensity=0.22, bloom_intensity=0.14, auto_exposure_min_brightness=5.4,
                       auto_exposure_max_brightness=5.4, auto_exposure_bias=-0.95).items():
        pp.set_editor_property("override_" + k, True); pp.set_editor_property(k, val)
    post.set_editor_property("settings", pp)

    vent = spawn_actor(ue.AmbientSound, "StationVent", (0, 0, 300)).get_component_by_class(ue.AudioComponent)
    vent.set_sound(vent_snd)

    # PlayerStart in Dock facing +X toward Airlock Inner Door
    spawn_actor(ue.PlayerStart, "Act1Entry", (-860, 0, 92), rot=(0, 0, 0))

    # 6. Place all 12 Act 1 Interactive Actors (AAftertoneInteractableActor)
    interact_cls = ue.load_class(None, "/Script/AftertoneUE.AftertoneInteractableActor")
    require(interact_cls is not None, "AftertoneInteractableActor missing; compile C++ first!")

    def spawn_interact(label, iid, display, loc, rot=(0, 0, 0), mesh=None, box_extent=(46, 46, 46),
                       box_offset=(0, 0, 0), dist=320.0, is_door=False, slide_open=False,
                       unlock_flag="", unlock_route="", hide_flag="", light_offset=(0, -32, 226)):
        a = spawn_actor(interact_cls, label, loc, rot)
        a.set_editor_property("InteractId", ue.Name(iid))
        a.set_editor_property("DisplayName", display)
        a.set_editor_property("InteractDistanceCm", float(dist))
        a.set_editor_property("bIsDoor", bool(is_door))
        a.set_editor_property("bSlideOpenWhenUnlocked", bool(slide_open))
        if unlock_flag:
            a.set_editor_property("UnlockRequiredFlag", ue.Name(unlock_flag))
        if unlock_route:
            a.set_editor_property("UnlockRequiredRoute", ue.Name(unlock_route))
        if hide_flag:
            a.set_editor_property("HidePrimaryWhenFlagSet", ue.Name(hide_flag))

        pm = a.get_editor_property("PrimaryMesh")
        sm_c = a.get_editor_property("SecondaryMesh")
        fv = a.get_editor_property("FocusVolume")
        sl = a.get_editor_property("StatusLight")
        sm_c.set_visibility(False)
        if mesh is not None:
            pm.set_static_mesh(mesh); pm.set_visibility(True)
        else:
            pm.set_visibility(False); pm.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        fv.set_box_extent(V(*box_extent))
        fv.set_relative_location(V(*box_offset), False, True)
        if is_door:
            sl.set_relative_location(V(*light_offset), False, True)
            sl.set_intensity(220.0)
        return a.get_actor_label()

    placed = [
        # DOCK
        spawn_interact(
            "Interact_Cell", "cell", "拔出检修电芯",
            loc=(-640, 208, 104), mesh=meshes["SM_Act1_Cell"],
            box_extent=(28, 28, 32), box_offset=(0, 0, 20), hide_flag="cell",
        ),
        spawn_interact(
            "Interact_Buoy", "buoy", "COM/02 浮标回线校验台",
            loc=(-640, -215, 96), rot=(0, 0, 180), mesh=meshes["SM_Act1_BuoyConsole"],
            box_extent=(56, 36, 36), box_offset=(0, 0, 22),
        ),
        spawn_interact(
            "Interact_Locker", "locker", "旧物柜与检修工单",
            loc=(-820, 203, 138), rot=(90, 0, 180), mesh=meshes["SM_Act1_LockerTag"],
            box_extent=(36, 36, 24),
        ),
        spawn_interact(
            "Interact_Door_DockIn", "door_dock_in", "气闸内门",
            loc=(-440, 0, 0), rot=(0, 0, -90), mesh=door_mesh,
            box_extent=(74, 24, 120), box_offset=(0, 0, 118),
            is_door=True, slide_open=True, unlock_flag="cell",
        ),
        # COMMONS
        spawn_interact(
            "Interact_EvacBoard", "board", "疏散名单与物资领用格",
            loc=(-260, 447, 162), rot=(90, 0, 180), mesh=meshes["SM_Act1_EvacBoard"],
            box_extent=(95, 65, 24),
        ),
        spawn_interact(
            "Interact_Shortwave", "window", "大厅短波台（潮汛号）",
            loc=(0, -335, 115), box_extent=(75, 45, 42),
        ),
        spawn_interact(
            "Interact_Distributor", "distributor", "主配电台（单保险电芯座）",
            loc=(128, 20, 148), rot=(90, 0, 90), mesh=meshes["SM_Act1_DistributorPanel"],
            box_extent=(56, 48, 36),
        ),
        spawn_interact(
            "Interact_Door_Clinic", "door_clinic", "气密内门 · 低温诊疗室 C-07",
            loc=(434, -155, 0), rot=(0, 0, -90), mesh=door_mesh,
            box_extent=(74, 24, 120), box_offset=(0, 0, 118),
            is_door=True, unlock_route="medical",
        ),
        spawn_interact(
            "Interact_Door_Lift", "door_lift", "气密内门 · 货运升降井 PWR-06",
            loc=(434, 195, 0), rot=(0, 0, -90), mesh=door_mesh,
            box_extent=(74, 24, 120), box_offset=(0, 0, 118),
            is_door=True, unlock_route="relay",
        ),
        # QUARTERS
        spawn_interact(
            "Interact_Roster", "roster", "六个孩子身高册",
            loc=(-215, 620, 81), rot=(0, 0, -90), mesh=meshes["SM_Act1_Roster"],
            box_extent=(32, 32, 18),
        ),
        spawn_interact(
            "Interact_Tape", "tape", "床头演习原带",
            loc=(235, 835, 92), box_extent=(36, 36, 28),
        ),
        spawn_interact(
            "Interact_Kit", "kit", "宿舍工具柜（折叠气囊）",
            loc=(-165, 942, 118), box_extent=(62, 32, 86),
        ),
    ]

    require(LEVELS.save_current_level(), f"Failed to save {MAP}")
    return {
        "status": "built_m2_act1",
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
ue.log("M2 Act 1 map built cleanly: " + json.dumps(res, ensure_ascii=False))
