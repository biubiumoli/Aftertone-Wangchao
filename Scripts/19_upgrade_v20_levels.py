"""UE 5.8 Editor Python: Non-destructively upgrade /Game/Maps/L_Medical_Lower and /Game/Maps/L_Relay_Upper
for AFTERTONE v2.0 (preserving ALL v1.5 cast, MetaHuman Liang Qiu, 6 clothed children, and hero props!):
  - Imports V20 static meshes & 5 diegetic engineering/physics reference plaques
  - L_Medical_Lower:
      * 4 physical 3D Red Wheel Valves (valve_0..3) in Pumps + 2 translucent Steam Plumes & warning beacons on leaking valves 0 & 2
      * Brand-new playable 3D Upper Maintenance Vent Tunnel (Z=380..525, X=-500..+180) with 4 flickering crimson lights + 2 periodic steam jet plumes
      * Emergency Vent Ladder Hatch (vent_entry) in Pumps NE + Vent Drop Hatch (vent_exit) in Vent East end
      * 3 crisp diegetic Reference Plaques (Boyle's Law in Pumps, Life-Support Gas in Nursery Vestibule, Nursery Roster/Weight card in Nursery)
  - L_Relay_Upper:
      * Replaces eye-blocking giant RadarPanel wall with sleek waist-high SM_V20_LowPedestalConsole (100% unobstructed 270° panoramic glass!)
      * Lowers Dish & Beacon panels to clean waist-height angled stands
      * Moves 3D Chao Xun ship visibly right outside the South-East 270° glass + adds live Morse flash & Dock Nav lights
      * Spawns real 3D Brass Signal Lamp (relay_lamp) beside the 270° panoramic glass + SignalLampBeam
      * Mounts Ohm's Law 48V/30A Plaque in Lift Shaft + Morse & Kepler Orbital Plaque in Antenna Gallery
"""
import json
import traceback
from pathlib import Path
import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
V20_RAW = ROOT / "RawAssets/V20"
REPORT = ROOT / "Saved/M1Build/19_v20_levels.json"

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


def R(roll, pitch, yaw):
    return ue.Rotator(roll=float(roll), pitch=float(pitch), yaw=float(yaw))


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
    sm = import_generic(src_path, dest_dir, options=ui)
    if complex_col:
        body = sm.get_editor_property("body_setup")
        body.set_editor_property("collision_trace_flag", ue.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        save(sm)
    return sm


def make_mat(name, folder, color=(0.5, 0.5, 0.5), rough=0.5, metal=0.2, texture=None,
             emissive=0.0, translucent=False, opacity=0.35, two_sided=False):
    LIB.make_directory(folder)
    path = f"{folder}/{name}"
    if LIB.does_asset_exist(path):
        mat = LIB.load_asset(path)
        MAT_ED.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, folder, ue.Material, ue.MaterialFactoryNew())
    mat.set_editor_property("two_sided", bool(two_sided))
    if translucent:
        mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_TRANSLUCENT)
        mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)

    def c1(v, x, y):
        n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant, x, y)
        n.set_editor_property("r", float(v))
        return n

    def c3(rgb, x, y):
        n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant3Vector, x, y)
        n.set_editor_property("constant", ue.LinearColor(*rgb, 1.0))
        return n

    if translucent:
        base = c3(color, -400, -120)
        mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -200, -100)
        MAT_ED.connect_material_expressions(base, "", mul, "A")
        MAT_ED.connect_material_expressions(c1(max(0.8, emissive), -380, 0), "", mul, "B")
        MAT_ED.connect_material_property(mul, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
        MAT_ED.connect_material_property(c1(opacity, -260, 120), "", ue.MaterialProperty.MP_OPACITY)
    else:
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


def remove_actors_by_prefix(prefixes):
    removed = 0
    for a in list(ACTORS.get_all_level_actors()):
        lbl = a.get_actor_label()
        if any(lbl.startswith(p) for p in prefixes):
            ACTORS.destroy_actor(a)
            removed += 1
    return removed


def build():
    # 1. Import all 5 engineering reference plaque textures
    texs = {}
    for p in sorted((V20_RAW / "Textures").glob("T_V20_*.png")):
        t = import_generic(p, "/Game/V20/Textures")
        t.set_editor_property("srgb", True)
        save(t)
        texs[p.stem] = t

    # 2. Build clean PBR materials for V20 meshes & plaques
    mdir = "/Game/V20/Materials"
    mats = {
        "v20valvered": make_mat("M_V20_ValveRed", mdir, (0.78, 0.09, 0.07), 0.34, 0.45),
        "v20brass": make_mat("M_V20_Brass", mdir, (0.80, 0.60, 0.22), 0.28, 0.88),
        "v20darksteel": make_mat("M_V20_DarkSteel", mdir, (0.16, 0.20, 0.23), 0.44, 0.78),
        "v20steamglow": make_mat("M_V20_SteamGlow", mdir, (0.88, 0.95, 1.0), emissive=1.35, translucent=True, opacity=0.34, two_sided=True),
        "v20ventwall": make_mat("M_V20_VentWall", mdir, (0.13, 0.16, 0.18), 0.56, 0.65),
        "v20ventrib": make_mat("M_V20_VentRib", mdir, (0.24, 0.28, 0.31), 0.42, 0.78),
        "v20ventgrate": make_mat("M_V20_VentGrate", mdir, (0.09, 0.11, 0.13), 0.50, 0.72),
        "v20hazardamber": make_mat("M_V20_HazardAmber", mdir, (0.88, 0.56, 0.10), 0.36, 0.26),
        "v20piperust": make_mat("M_V20_PipeRust", mdir, (0.40, 0.22, 0.14), 0.52, 0.68),
        "v20ventlampglow": make_mat("M_V20_VentLampGlow", mdir, (1.0, 0.28, 0.12), 0.20, 0.0, emissive=4.8),
        "v20hatchglow": make_mat("M_V20_HatchGlow", mdir, (1.0, 0.42, 0.12), 0.20, 0.0, emissive=4.2),
        "v20consolebody": make_mat("M_V20_ConsoleBody", mdir, (0.11, 0.14, 0.17), 0.44, 0.74),
        "v20consoletrim": make_mat("M_V20_ConsoleTrim", mdir, (0.28, 0.34, 0.38), 0.36, 0.80),
        "v20consoleholo": make_mat("M_V20_ConsoleHolo", mdir, (0.06, 0.36, 0.44), 0.16, 0.08, emissive=0.38),
        "v20consoleamber": make_mat("M_V20_ConsoleAmber", mdir, (0.96, 0.68, 0.18), 0.30, 0.35, emissive=0.55),
        "v20plaqueframe": make_mat("M_V20_PlaqueFrame", mdir, (0.18, 0.22, 0.25), 0.40, 0.76),
        "v20plaqueface": make_mat("M_V20_PlaqueDefault", mdir, (0.3, 0.35, 0.38), 0.40, 0.05),
    }

    plaque_mats = {}
    for pname, t in texs.items():
        plaque_mats[pname] = make_mat(f"M_{pname}", mdir, rough=0.35, metal=0.04, texture=t, emissive=0.32)

    # 3. Import all 6 V20 Static Meshes & wire materials
    meshes = {}
    for p in sorted((V20_RAW / "Meshes").glob("SM_V20_*.fbx")):
        is_complex = (p.stem == "SM_V20_VentTunnel")
        sm = import_static_mesh(p, "/Game/V20/Meshes", complex_col=is_complex)
        for idx, slot in enumerate(sm.get_editor_property("static_materials")):
            keys = [token(slot.get_editor_property(k)) for k in ("imported_material_slot_name", "material_slot_name")]
            mat = next((mats[k] for k in keys if k in mats), None)
            require(mat is not None, f"{p.name}: unmatched material slot {keys}")
            sm.set_material(idx, mat)
        save(sm)
        meshes[p.stem] = sm

    interact_cls = ue.load_class(None, "/Script/AftertoneUE.AftertoneInteractableActor")
    require(interact_cls is not None, "AftertoneInteractableActor class missing")

    def spawn_mesh(sm, label, loc, rot=(0, 0, 0), scale=(1, 1, 1), movable=False, collision=True, tag=None, mat_override=None):
        a = ACTORS.spawn_actor_from_class(ue.StaticMeshActor, V(*loc), R(*rot))
        a.set_actor_label(label)
        if tag:
            a.set_editor_property("tags", [ue.Name(tag)])
        c = a.static_mesh_component
        c.set_mobility(ue.ComponentMobility.MOVABLE if movable else ue.ComponentMobility.STATIC)
        c.set_static_mesh(sm)
        c.set_world_scale3d(V(*scale))
        if not collision:
            c.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        if mat_override is not None:
            for slot_idx, slot in enumerate(sm.get_editor_property("static_materials")):
                if "face" in str(slot.get_editor_property("material_slot_name")).lower():
                    c.set_material(slot_idx, mat_override)
        return a, c

    def spawn_point(label, loc, color, lumens, radius=420, tag=None):
        a = ACTORS.spawn_actor_from_class(ue.PointLight, V(*loc), R(0, 0, 0))
        a.set_actor_label(label)
        if tag:
            a.set_editor_property("tags", [ue.Name(tag)])
        l = a.get_component_by_class(ue.PointLightComponent)
        l.set_mobility(ue.ComponentMobility.MOVABLE)
        l.set_light_color(ue.LinearColor(*color, 1.0))
        l.set_intensity_units(ue.LightUnits.LUMENS)
        l.set_intensity(float(lumens))
        l.set_attenuation_radius(float(radius))
        l.set_cast_shadows(False)
        return a, l

    def spawn_interact(label, iid, display, loc, rot=(0, 0, 0), mesh=None, box_extent=(42, 42, 42),
                       box_offset=(0, 0, 0), dist=320.0, tag=None, movable_mesh=True):
        a = ACTORS.spawn_actor_from_class(interact_cls, V(*loc), R(*rot))
        a.set_actor_label(label)
        if tag:
            a.set_editor_property("tags", [ue.Name(tag)])
        a.set_editor_property("InteractId", ue.Name(iid))
        a.set_editor_property("DisplayName", display)
        a.set_editor_property("InteractDistanceCm", float(dist))
        pm = a.get_editor_property("PrimaryMesh")
        sm_c = a.get_editor_property("SecondaryMesh")
        fv = a.get_editor_property("FocusVolume")
        sm_c.set_visibility(False)
        if mesh is not None:
            pm.set_mobility(ue.ComponentMobility.MOVABLE if movable_mesh else ue.ComponentMobility.STATIC)
            pm.set_static_mesh(mesh)
            pm.set_visibility(True)
        else:
            pm.set_visibility(False)
            pm.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        fv.set_box_extent(V(*box_extent))
        fv.set_relative_location(V(*box_offset), False, True)
        return a

    # =========================================================================
    # MAP 1: /Game/Maps/L_Medical_Lower (Preserve ALL v1.5 cast & add V2.0!)
    # =========================================================================
    require(LEVELS.load_level("/Game/Maps/L_Medical_Lower"), "Failed to load L_Medical_Lower")
    remove_actors_by_prefix(["V20_", "Interact_Valve_", "Interact_Vent"])

    # 1) 4 physical 3D Red Handwheel Valves in Pumps (Valves 0 & 2 are faulty/leaking steam!)
    # Cleanly wall-mounted with ZERO clipping into HydTankA / AirCanister and ZERO overlap with Interact_Gauge / VentEntry!
    valve_specs = [
        (0, "V20_Valve_NW", "valve_0", "北西高压蒸汽阀 V-01", (-775, 312, 134), (0, 0, 180), True),
        (1, "V20_Valve_SW", "valve_1", "南西回流管手轮阀 V-02", (-755, -312, 134), (0, 0, 0), False),
        (2, "V20_Valve_SE", "valve_2", "南东高压蒸汽阀 V-03", (-150, -312, 134), (0, 0, 0), True),
        (3, "V20_Valve_NE", "valve_3", "东壁回流管手轮阀 V-04", (-130, -165, 134), (0, 0, 90), False),
    ]
    for idx, lbl, iid, disp, loc, rot, leaky in valve_specs:
        spawn_interact(
            f"Interact_Valve_{idx}", iid, disp, loc=loc, rot=rot,
            mesh=meshes["SM_V20_RedValveWheel"], box_extent=(26, 18, 26), box_offset=(0, 0, 0), dist=320.0, tag=f"PumpValve_{idx}"
        )
        if leaky:
            # Translucent billowing steam jet spraying into Pumps room + crimson warning light!
            sx, sy, sz = loc
            plume_y = sy - 16 if sy > 0 else sy + 16
            plume_yaw = 180 if sy > 0 else 0
            spawn_mesh(
                meshes["SM_V20_SteamPlume"], f"V20_SteamValve_{idx}", (sx, plume_y, sz),
                rot=(0, 0, plume_yaw), scale=(1.0, 1.15, 1.0), movable=True, collision=False, tag=f"SteamValve_{idx}"
            )
            spawn_point(f"V20_ValveAlertLight_{idx}", (sx, plume_y, sz + 24), (1.0, 0.24, 0.12), 260, 320, tag=f"ValveAlertLight_{idx}")

    # Tighten existing Interact_Gauge & Interact_Winch FocusVolumes so they NEVER overlap V-03 or LiangQiu!
    for a in list(ACTORS.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl == "Interact_Gauge":
            fv = a.get_editor_property("FocusVolume")
            fv.set_box_extent(V(54, 28, 56))
        elif lbl == "Interact_Winch":
            fv = a.get_editor_property("FocusVolume")
            fv.set_box_extent(V(112, 110, 120))

    # 2) Brand-new playable 3D Upper Maintenance Vent Tunnel (Z=380..525, X=-500..+180)
    spawn_mesh(meshes["SM_V20_VentTunnel"], "V20_UpperVentTunnel", (-160, 0, 380), rot=(0, 0, 0), movable=False, collision=True)
    for k, lx in enumerate((-400, -240, -80, 80)):
        spawn_point(f"V20_VentLight_{k}", (lx, 0, 502), (1.0, 0.30, 0.12), 185, 360, tag=f"VentLight_{k}")
    # 2 Periodic Steam Jet Hazards spraying South across the crouched vent tunnel (X=-260 and X=-60)!
    spawn_mesh(meshes["SM_V20_SteamPlume"], "V20_VentJet_0", (-260, 74, 452), rot=(0, 0, 180), scale=(0.85, 1.10, 0.85), movable=True, collision=False, tag="VentJet_0")
    spawn_mesh(meshes["SM_V20_SteamPlume"], "V20_VentJet_1", (-60, 74, 452), rot=(0, 0, 180), scale=(0.85, 1.10, 0.85), movable=True, collision=False, tag="VentJet_1")

    # 3) Emergency Vent Ladder Hatch mounted flush on Pumps NE bulkhead + properly scaled Drop Hatch inside Vent East End
    spawn_interact(
        "Interact_VentEntry", "vent_entry", "上层应急维修通风管入口（梯口盖板）",
        loc=(-126, 175, 0), rot=(0, 0, -90), mesh=meshes["SM_V20_VentHatch"],
        box_extent=(48, 30, 120), box_offset=(0, 0, 120), dist=320.0, tag="VentEntryHatch"
    )
    vent_exit_actor = spawn_interact(
        "Interact_VentExit", "vent_exit", "通风管末端检修天窗（落入第七苗圃前厅）",
        loc=(148, 0, 380), rot=(0, 0, -90), mesh=meshes["SM_V20_VentHatch"],
        box_extent=(48, 36, 68), box_offset=(0, 0, 68), dist=280.0, tag="VentExitHatch"
    )
    vent_exit_pm = vent_exit_actor.get_editor_property("PrimaryMesh")
    vent_exit_pm.set_relative_scale3d(V(1.0, 1.0, 0.48))

    # 4) 3 Diegetic Engineering Reference Plaques in L_Medical_Lower (ZERO solution spoilers!)
    # Boyle's Law plaque cleanly centered in the clear gap between HYD/04 and Diverter on Pumps North wall
    spawn_mesh(meshes["SM_V20_PlaqueBoard"], "V20_Plaque_Boyle", (-416, 314, 158), rot=(0, 0, 0),
               scale=(0.74, 1.0, 0.74), collision=False, mat_override=plaque_mats["T_V20_Plaque_Boyle"])
    # Life-Support Gas Mixing chart in Nursery Vestibule North wall
    spawn_mesh(meshes["SM_V20_PlaqueBoard"], "V20_Plaque_LifeSupport", (-15, 168, 152), rot=(0, 0, 0),
               scale=(0.86, 1.0, 0.86), collision=False, mat_override=plaque_mats["T_V20_Plaque_LifeSupport"])
    # Nursery Roster & Sling Weight Spec plaque in Seventh Nursery West-North wall
    spawn_mesh(meshes["SM_V20_PlaqueBoard"], "V20_Plaque_NurseryRoster", (185, 330, 158), rot=(0, 0, 0),
               scale=(0.90, 1.0, 0.90), collision=False, mat_override=plaque_mats["T_V20_Plaque_NurseryRoster"])

    require(LEVELS.save_current_level(), "Failed to save upgraded L_Medical_Lower")

    # =========================================================================
    # MAP 2: /Game/Maps/L_Relay_Upper (CLEAR 270° PANORAMA + LIVE CHAO XUN!)
    # =========================================================================
    require(LEVELS.load_level("/Game/Maps/L_Relay_Upper"), "Failed to load L_Relay_Upper")
    remove_actors_by_prefix(["V20_", "Interact_RelayLamp"])

    # 1) Replace eye-blocking giant SM_M4_RadarPanel on Interact_Bearing with sleek waist-high pedestal console!
    for a in list(ACTORS.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl == "Interact_Bearing":
            a.set_actor_location_and_rotation(V(1080, 0, 0), R(0, 0, 0), False, True)
            pm = a.get_editor_property("PrimaryMesh")
            pm.set_static_mesh(meshes["SM_V20_LowPedestalConsole"])
            pm.set_visibility(True)
            fv = a.get_editor_property("FocusVolume")
            fv.set_box_extent(V(52, 72, 62))
            fv.set_relative_location(V(0, 0, 64), False, True)
        elif lbl == "Interact_Dish":
            # Keep Dish console cleanly on North side below sightline (unobstructed glass above!)
            a.set_actor_location_and_rotation(V(1290, 290, 118), R(90, 0, 180), False, True)
            a.set_actor_scale3d(V(0.76, 0.76, 0.76))
        elif lbl == "Interact_Beacon":
            # Keep Beacon console cleanly on South side below sightline!
            a.set_actor_location_and_rotation(V(1290, -290, 118), R(90, 0, 0), False, True)
            a.set_actor_scale3d(V(0.76, 0.76, 0.76))
        elif lbl == "ChaoXunTenderShip":
            # Position 3D Chao Xun clearly visible RIGHT OUTSIDE the unobstructed 270° East-South glass!
            a.set_actor_location_and_rotation(V(2280, -760, 195), R(0, 4, 155), False, True)
            a.set_actor_scale3d(V(1.25, 1.25, 1.25))
        elif lbl == "ChaoXunGalleryRim":
            a.set_actor_location(V(2120, -440, 480), False, True)
            l = a.get_component_by_class(ue.RectLightComponent)
            if l:
                l.set_intensity(7800.0)
                l.set_attenuation_radius(2600.0)
        elif lbl == "ChaoXunGreenTrail":
            a.set_actor_location(V(2180, -680, 200), False, True)
            a.set_editor_property("tags", [ue.Name("ChaoXunDockNavLight")])
            l = a.get_component_by_class(ue.PointLightComponent)
            if l:
                l.set_light_color(ue.LinearColor(1.0, 0.65, 0.16, 1.0))  # Starts Amber until orbital dock locks -> Emerald!
                l.set_intensity(1400.0)
                l.set_attenuation_radius(1600.0)

    # 2) Spawn real 3D Brass Signal Lamp cleanly by the East-South 270° glass (zero obstruction to Interact_Beacon!)
    lamp_mesh = LIB.load_asset("/Game/M3/Meshes/SM_M3_SignalLamp")
    require(lamp_mesh is not None, "Missing SM_M3_SignalLamp")
    spawn_interact(
        "Interact_RelayLamp", "relay_lamp", "270° 舷窗黄铜光信号灯（向潮汛号手打摩斯应答）",
        loc=(1415, -165, 0), rot=(0, 0, -28), mesh=lamp_mesh,
        box_extent=(36, 36, 74), box_offset=(0, 0, 74), dist=320.0, tag="RelaySignalLamp"
    )
    spawn_point("V20_SignalLampBeam", (1480, -210, 150), (1.0, 0.94, 0.72), 0.0, 1800, tag="SignalLampBeam")
    spawn_point("V20_ChaoXunMorseLight", (2060, -680, 205), (0.94, 0.98, 1.0), 0.0, 2400, tag="ChaoXunReplyLight")

    # 3) Mount 2 Crisp Diegetic Engineering Reference Plaques in L_Relay_Upper!
    # Ohm's Law 48V / 30A breaker spec plaque right next to PWR/06 in Lift Shaft
    spawn_mesh(meshes["SM_V20_PlaqueBoard"], "V20_Plaque_Ohm", (-450, 298, 152), rot=(0, 0, 0),
               scale=(0.88, 1.0, 0.88), collision=False, mat_override=plaque_mats["T_V20_Plaque_OhmBreaker"])
    # International Morse Code & Kepler Orbital Rendezvous plaque on Antenna West-South inner bulkhead facing +X into gallery!
    spawn_mesh(meshes["SM_V20_PlaqueBoard"], "V20_Plaque_MorseOrbital", (718, -220, 158), rot=(0, 0, 90),
               scale=(0.94, 1.0, 0.94), collision=False, mat_override=plaque_mats["T_V20_Plaque_MorseOrbital"])

    require(LEVELS.save_current_level(), "Failed to save upgraded L_Relay_Upper")

    return {
        "status": "v20_levels_upgraded",
        "meshes": sorted(meshes.keys()),
        "plaques": sorted(texs.keys()),
        "maps": ["/Game/Maps/L_Medical_Lower", "/Game/Maps/L_Relay_Upper"],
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
ue.log("V2.0 LEVELS UPGRADED CLEANLY: " + json.dumps(res, ensure_ascii=False))
