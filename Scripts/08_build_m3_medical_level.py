"""UE 5.8 editor Python: Import all M3 Medical Lower assets (audio, textures, 3-room deck, props,
East Asian retextured Liang Qiu, Xiao Sui, and nursery children with morph targets + stand/seat animations)
and build /Game/Maps/L_Medical_Lower cleanly.
"""
import json
import traceback
from pathlib import Path
import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
M3_RAW = ROOT / "RawAssets/M3"
REPORT = ROOT / "Saved/M1Build/08_m3_medical.json"
MAP = "/Game/Maps/L_Medical_Lower"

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


def import_skeletal_mesh(src_path, dest_dir):
    ui = ue.FbxImportUI()
    ui.automated_import_should_detect_type = False
    ui.mesh_type_to_import = ue.FBXImportType.FBXIT_SKELETAL_MESH
    ui.import_as_skeletal = True
    ui.import_animations = True
    ui.import_materials = False
    ui.import_textures = False
    skd = ui.skeletal_mesh_import_data
    skd.set_editor_property("import_morph_targets", True)
    skd.set_editor_property("update_skeleton_reference_pose", False)
    skd.set_editor_property("convert_scene", True)
    skd.set_editor_property("convert_scene_unit", True)
    return import_generic(src_path, dest_dir, options=ui)


def import_anim_only(src_path, dest_dir, skeleton):
    ui = ue.FbxImportUI()
    ui.automated_import_should_detect_type = False
    ui.mesh_type_to_import = ue.FBXImportType.FBXIT_ANIMATION
    ui.import_as_skeletal = True
    ui.set_editor_property("import_mesh", False)
    ui.import_animations = True
    ui.import_materials = False
    ui.import_textures = False
    ui.skeleton = skeleton
    ad = ui.anim_sequence_import_data
    ad.set_editor_property("convert_scene", True)
    ad.set_editor_property("convert_scene_unit", True)
    return import_generic(src_path, dest_dir, options=ui)


def make_mat(name, folder, color=(0.5, 0.5, 0.5), rough=0.55, metal=0.1, texture=None, normal=None,
             emissive=0.0, two_sided=False, alpha_mask=False):
    LIB.make_directory(folder)
    path = f"{folder}/{name}"
    if LIB.does_asset_exist(path):
        mat = LIB.load_asset(path)
        MAT_ED.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, folder, ue.Material, ue.MaterialFactoryNew())
    mat.set_editor_property("two_sided", bool(two_sided))
    if alpha_mask:
        mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_MASKED)
        mat.set_editor_property("opacity_mask_clip_value", 0.35)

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
        if alpha_mask:
            MAT_ED.connect_material_property(tex, "A", ue.MaterialProperty.MP_OPACITY_MASK)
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

    if normal is not None:
        ntex = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -420, 240)
        ntex.set_editor_property("texture", normal)
        ntex.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        MAT_ED.connect_material_property(ntex, "RGB", ue.MaterialProperty.MP_NORMAL)

    MAT_ED.connect_material_property(c1(metal, -260, 100), "", ue.MaterialProperty.MP_METALLIC)
    MAT_ED.connect_material_property(c1(rough, -260, 180), "", ue.MaterialProperty.MP_ROUGHNESS)
    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def build():
    # 1. Import M3 Audio (Voices, Radio, Looping & One-Shot SFX)
    for p in sorted((M3_RAW / "Audio/Voices").glob("*.wav")):
        import_generic(p, "/Game/Audio/M3/Voices")
    for p in sorted((M3_RAW / "Audio/Radio").glob("*.wav")):
        snd = import_generic(p, "/Game/Audio/M3/Radio")
        snd.set_editor_property("looping", True)
        save(snd)
    loop_sfx = {"sfx_pipe_cough_wrench", "sfx_pipe_child_taps", "sfx_hyd_hiss"}
    for p in sorted((M3_RAW / "Audio/SFX").glob("*.wav")):
        snd = import_generic(p, "/Game/Audio/M3/SFX")
        if p.stem in loop_sfx:
            snd.set_editor_property("looping", True)
            save(snd)

    # 2. Import M3 Graphic Textures & Materials
    textures = {}
    for p in sorted((M3_RAW / "Textures").glob("*.png")):
        t = import_generic(p, "/Game/M3/Textures")
        t.set_editor_property("srgb", True)
        save(t)
        textures[p.stem] = t

    mat_dir = "/Game/M3/Materials"
    mats = {
        "pumpdeck": make_mat("M_PumpDeck", mat_dir, (0.055, 0.072, 0.082), 0.60, 0.58),
        "pumpbulkhead": make_mat("M_PumpBulkhead", mat_dir, (0.12, 0.16, 0.18), 0.66, 0.45),
        "m3steel": make_mat("M_M3Steel", mat_dir, (0.28, 0.33, 0.35), 0.36, 0.80),
        "m3hazardyellow": make_mat("M_M3HazardYellow", mat_dir, (0.86, 0.64, 0.12), 0.38, 0.22),
        "pumpwellwater": make_mat("M_PumpWellWater", mat_dir, (0.04, 0.16, 0.19), 0.08, 0.15, emissive=0.06),
        "pipeblue": make_mat("M_PipeBlue", mat_dir, (0.14, 0.40, 0.50), 0.36, 0.72),
        "pipeamber": make_mat("M_PipeAmber", mat_dir, (0.78, 0.48, 0.14), 0.36, 0.68),
        "gardenfloor": make_mat("M_GardenFloor", mat_dir, (0.18, 0.17, 0.15), 0.78, 0.06),
        "gardenwall": make_mat("M_GardenWall", mat_dir, (0.22, 0.21, 0.19), 0.80, 0.06),
        "chalkriver": make_mat("M_ChalkRiver", mat_dir, (0.94, 0.96, 0.96), 0.85, 0.0, emissive=0.18),
        "nurserywood": make_mat("M_NurseryWood", mat_dir, (0.42, 0.30, 0.19), 0.66, 0.0),
        "nurseryblanket": make_mat("M_NurseryBlanket", mat_dir, (0.24, 0.40, 0.44), 0.86, 0.0),
        "nurserygreens": make_mat("M_NurseryGreens", mat_dir, (0.18, 0.48, 0.22), 0.72, 0.0),
        "cradledeck": make_mat("M_CradleDeck", mat_dir, (0.09, 0.11, 0.13), 0.58, 0.55),
        "podhull": make_mat("M_PodHull", mat_dir, (0.74, 0.72, 0.67), 0.40, 0.38),
        "podorange": make_mat("M_PodOrange", mat_dir, (0.78, 0.34, 0.14), 0.36, 0.28),
        "m3cooldiffuser": make_mat("M_M3CoolDiffuser", mat_dir, (0.45, 0.82, 0.86), 0.25, 0.0, emissive=3.2),
        "m3warmdiffuser": make_mat("M_M3WarmDiffuser", mat_dir, (0.98, 0.84, 0.56), 0.25, 0.0, emissive=3.4),
        "hydface": make_mat("M_HydFace", mat_dir, rough=0.38, metal=0.05, texture=textures["T_Pumps_Hydraulics"], emissive=0.22),
        "hydedge": make_mat("M_HydEdge", mat_dir, (0.16, 0.20, 0.22), 0.42, 0.70),
        "divface": make_mat("M_DivFace", mat_dir, rough=0.38, metal=0.05, texture=textures["T_Pumps_Diverter"], emissive=0.22),
        "divedge": make_mat("M_DivEdge", mat_dir, (0.86, 0.64, 0.12), 0.38, 0.30),
        "winchsteel": make_mat("M_WinchSteel", mat_dir, (0.28, 0.33, 0.35), 0.38, 0.82),
        "winchyellow": make_mat("M_WinchYellow", mat_dir, (0.88, 0.66, 0.14), 0.36, 0.28),
        "whaleface": make_mat("M_WhaleFace", mat_dir, rough=0.72, metal=0.0, texture=textures["T_Garden_WhaleMural"], emissive=0.14),
        "whaleedge": make_mat("M_WhaleEdge", mat_dir, (0.22, 0.21, 0.19), 0.72, 0.05),
        "resface": make_mat("M_ResFace", mat_dir, rough=0.32, metal=0.08, texture=textures["T_Garden_ResonancePanel"], emissive=0.36),
        "resedge": make_mat("M_ResEdge", mat_dir, (0.12, 0.18, 0.15), 0.44, 0.68),
        "manifestface": make_mat("M_ManifestFace", mat_dir, rough=0.62, metal=0.0, texture=textures["T_Cradle_Manifest"], emissive=0.08),
        "manifestedge": make_mat("M_ManifestEdge", mat_dir, (0.20, 0.24, 0.26), 0.48, 0.50),
        "launchface": make_mat("M_LaunchFace", mat_dir, rough=0.34, metal=0.08, texture=textures["T_Cradle_LaunchPanel"], emissive=0.38),
        "launchedge": make_mat("M_LaunchEdge", mat_dir, (0.14, 0.22, 0.20), 0.42, 0.70),
        "lampbrass": make_mat("M_LampBrass", mat_dir, (0.78, 0.60, 0.22), 0.26, 0.88),
        "lampdark": make_mat("M_LampDark", mat_dir, (0.14, 0.17, 0.19), 0.45, 0.72),
        "lamplens": make_mat("M_LampLens", mat_dir, (0.98, 0.94, 0.78), 0.10, 0.0, emissive=2.8),
    }

    # 3. Import M3 Static Meshes & Wire Materials
    meshes = {}
    for p in sorted((M3_RAW / "Meshes").glob("SM_*.fbx")):
        is_deck = (p.stem == "SM_M3_Deck")
        sm = import_static_mesh(p, "/Game/M3/Meshes", complex_col=is_deck)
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

    # 4. Import M3 East Asian Characters (SkeletalMeshes + MorphTargets + Stand/Seat Anims + Materials)
    char_tex = {}
    for p in sorted((M3_RAW / "Characters/Textures").glob("T_*.png")):
        t = import_generic(p, "/Game/M3/Characters/Textures")
        if p.stem.endswith("_Normal"):
            t.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_NORMALMAP)
            t.set_editor_property("srgb", False)
        else:
            t.set_editor_property("srgb", True)
        save(t)
        char_tex[p.stem] = t

    cast_assets = {}
    cast_info = {}
    for cname in ("LiangQiu", "XiaoSui", "Child_M1", "Child_F2", "Child_M2"):
        cdir = f"/Game/M3/Characters/{cname}"
        sk = import_skeletal_mesh(M3_RAW / f"Characters/SK_{cname}.fbx", cdir)
        skel = sk.get_editor_property("skeleton")
        require(skel is not None, f"{cname}: imported SkeletalMesh has no Skeleton!")
        save(skel)
        phys = sk.get_editor_property("physics_asset")
        if phys is not None:
            save(phys)

        # Find imported stand anim sequence next to SK (excluding any Seat anim)
        stand_anim = None
        for ap in LIB.list_assets(cdir, recursive=False):
            if "_Seat" in ap:
                continue
            a = LIB.load_asset(ap)
            if isinstance(a, ue.AnimSequence):
                stand_anim = a
                save(stand_anim)
                break
        seat_fbx = M3_RAW / f"Characters/Anim_{cname}_Seat.fbx"
        seat_anim = import_anim_only(seat_fbx, cdir, skel) if seat_fbx.exists() else stand_anim
        if seat_anim is not None:
            if seat_anim.get_editor_property("skeleton") is None:
                seat_anim.set_skeleton(skel)
            require(seat_anim.get_editor_property("skeleton") is not None, f"{cname}: seat_anim has null skeleton!")
            save(seat_anim)

        # Build PBR skin/cloth/hair materials for this character
        nrm = char_tex.get(f"T_{cname}_Normal")
        m_head = make_mat(f"M_{cname}_Head", cdir, rough=0.48, metal=0.0, texture=char_tex.get(f"T_{cname}_Head"), normal=nrm)
        m_body = make_mat(f"M_{cname}_Body", cdir, rough=0.72, metal=0.0, texture=char_tex.get(f"T_{cname}_Body"), normal=nrm)
        m_hair = make_mat(f"M_{cname}_Hair", cdir, rough=0.45, metal=0.0, texture=char_tex.get(f"T_{cname}_Hair"), two_sided=True, alpha_mask=True) if f"T_{cname}_Hair" in char_tex else None
        m_alt = make_mat(f"M_{cname}_Alt", cdir, rough=0.72, metal=0.0, texture=char_tex.get(f"T_{cname}_Alt"), normal=nrm) if f"T_{cname}_Alt" in char_tex else None

        s_mats = list(sk.get_editor_property("materials"))
        for idx, smat in enumerate(s_mats):
            sname = str(smat.get_editor_property("material_slot_name")).lower()
            if "head" in sname:
                smat.set_editor_property("material_interface", m_head)
            elif "hair" in sname and m_hair is not None:
                smat.set_editor_property("material_interface", m_hair)
            else:
                smat.set_editor_property("material_interface", m_body)
        sk.set_editor_property("materials", s_mats)
        save(sk)
        LIB.save_directory(cdir, only_if_is_dirty=False, recursive=True)

        b = sk.get_bounds()
        try:
            morph_count = len(sk.get_editor_property("morph_targets"))
        except Exception:
            morph_count = -1
        cast_assets[cname] = {"sk": sk, "stand": stand_anim, "seat": seat_anim, "alt_mat": m_alt}
        cast_info[cname] = {
            "height_cm": round(float(b.box_extent.z * 2.0), 1),
            "origin_z": round(float(b.origin.z), 1),
            "morphs": morph_count,
            "has_stand": stand_anim is not None,
            "has_seat": seat_anim is not None,
        }

    # Reusable assets from M1 / M1.5 / M2
    sky_mesh = LIB.load_asset("/Game/Environment/C07/Meshes/SM_OrbitalSky")
    door_mesh = LIB.load_asset("/Game/Props/M15/SM_Prop_BulkheadDoor")
    chao_mesh = LIB.load_asset("/Game/Act1/Meshes/SM_ChaoXun_Tender")
    vent_snd = LIB.load_asset("/Game/Audio/clinic_ambience")
    require(sky_mesh and door_mesh and chao_mesh and vent_snd, "Missing reusable M1/M1.5/M2 assets")

    # 5. Build fresh /Game/Maps/L_Medical_Lower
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

    def spawn_mesh(sm, label, loc, rot=(0, 0, 0), movable=False, collision=True):
        a = spawn_actor(ue.StaticMeshActor, label, loc, rot)
        c = a.static_mesh_component
        c.set_mobility(ue.ComponentMobility.MOVABLE if movable else ue.ComponentMobility.STATIC)
        c.set_static_mesh(sm)
        if not collision:
            c.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        return a, c

    # Unified 3-room architecture + Orbital Sky + Hovering Chao Xun outside Cradle South Porthole
    spawn_mesh(meshes["SM_M3_Deck"], "MedicalLowerDeck", (0, 0, 0))
    _, dome_c = spawn_mesh(sky_mesh, "OrbitHorizon", (1050, 0, 0), collision=False)
    dome_c.set_cast_shadow(False)

    # Invisible collision glass pane across Cradle South panoramic porthole
    cube = LIB.load_asset("/Engine/BasicShapes/Cube")
    _, wglass = spawn_mesh(cube, "CradleViewportGlassCol", (1020, -345, 180))
    wglass.set_world_scale3d(V(5.2, 0.08, 2.2))
    wglass.set_visibility(False); wglass.set_cast_shadow(False); wglass.set_collision_profile_name("BlockAll")

    # Chao Xun freighter hovering outside Cradle South Porthole (target of SIG/10 brass signal lamp!)
    chao, _ = spawn_mesh(chao_mesh, "ChaoXunTenderShip", (1040, -1480, 155), rot=(0, 5, 18), movable=True, collision=False)
    chao.set_editor_property("tags", [ue.Name("ChaoXunHover")])

    # 6. Atmospheric 3-Zone Lighting (Cold Blue Industrial Pumps -> Warm Golden Seventh Nursery -> Cool Orbital Cradle)
    def add_rect(label, loc, aim, temp, lumens, w, h, radius=1050, shadows=True):
        a = spawn_actor(ue.RectLight, label, loc, aim=aim)
        l = a.get_component_by_class(ue.RectLightComponent)
        l.set_mobility(ue.ComponentMobility.MOVABLE)
        l.set_use_temperature(True); l.set_temperature(temp)
        l.set_intensity_units(ue.LightUnits.LUMENS); l.set_intensity(lumens)
        l.set_source_width(w); l.set_source_height(h)
        l.set_attenuation_radius(radius); l.set_cast_shadows(shadows)
        return l

    def add_point(label, loc, color, lumens, radius=420, tag=None):
        a = spawn_actor(ue.PointLight, label, loc)
        if tag:
            a.set_editor_property("tags", [ue.Name(tag)])
        l = a.get_component_by_class(ue.PointLightComponent)
        l.set_mobility(ue.ComponentMobility.MOVABLE)
        l.set_light_color(ue.LinearColor(*color, 1.0))
        l.set_intensity_units(ue.LightUnits.LUMENS); l.set_intensity(lumens)
        l.set_attenuation_radius(radius); l.set_cast_shadows(False)
        return l

    # Pumps: cool blue-steel industrial lighting + glowing well rim + amber diverter accent
    add_rect("PumpsOverhead", (-500, 0, 320), (-500, 0, 60), 5800, 1450, 360, 90, 1250, True)
    add_point("PumpWellGlow", (-480, -90, -40), (0.14, 0.72, 0.80), 220, 420)
    add_point("PumpHydGlow", (-600, 260, 165), (0.36, 0.90, 0.80), 140, 290)
    add_point("PumpDivGlow", (-300, 260, 165), (0.95, 0.72, 0.20), 150, 290)

    # Seventh Nursery: warm golden 3200K domestic grow-light glow over the whale mural & kids!
    add_rect("GardenVestibuleLight", (-15, 0, 315), (-15, 0, 80), 5200, 680, 110, 70, 650, False)
    add_rect("GardenWarmMain", (360, 20, 320), (360, 20, 60), 3150, 1750, 360, 140, 1250, True)
    add_point("WhaleMuralWash", (360, 240, 210), (1.0, 0.88, 0.68), 260, 480)
    add_point("NurseryBunksWarm", (380, -170, 155), (1.0, 0.78, 0.48), 180, 420)

    # Escape Pod Bay: dramatic cool orbital Earth-bounce + warm pod cabin interior + real signal flash lights!
    add_rect("CradleEarthBounce", (1020, -290, 195), (1020, 140, 110), 7400, 1950, 460, 140, 1450, True)
    add_rect("CradlePodCabinKey", (1300, 20, 295), (1300, 20, 60), 4200, 1300, 240, 140, 1050, False)
    add_rect("ChaoXunRimLight", (1220, -1080, 480), (1040, -1480, 155), 6200, 5200, 320, 220, 1900, False)
    add_point("SignalLampBeam", (980, -440, 145), (1.0, 0.94, 0.76), 0.0, 1600, tag="SignalLampBeam")
    add_point("ChaoXunReplyLight", (1040, -1310, 180), (0.92, 0.98, 1.0), 0.0, 1800, tag="ChaoXunReplyLight")

    sky = spawn_actor(ue.SkyLight, "OrbitalSkylight", (300, 0, 260)).get_component_by_class(ue.SkyLightComponent)
    sky.set_mobility(ue.ComponentMobility.MOVABLE); sky.set_intensity(0.24)
    sky.set_light_color(ue.LinearColor(0.74, 0.88, 1.0, 1.0))
    sky.set_editor_property("sky_distance_threshold", 18000)

    fog = spawn_actor(ue.ExponentialHeightFog, "MedicalAir", (300, 0, 60)).get_component_by_class(ue.ExponentialHeightFogComponent)
    fog.set_fog_density(0.0045); fog.set_volumetric_fog(True); fog.set_volumetric_fog_distance(1800)
    fog.set_fog_cutoff_distance(15000); fog.set_fog_inscattering_color(ue.LinearColor(0.10, 0.20, 0.24, 1.0))

    post = spawn_actor(ue.PostProcessVolume, "MedicalColorGrade", (300, 0, 180))
    post.set_editor_property("unbound", True)
    pp = post.get_editor_property("settings")
    for k, val in dict(vignette_intensity=0.22, bloom_intensity=0.14, auto_exposure_min_brightness=5.4,
                       auto_exposure_max_brightness=5.4, auto_exposure_bias=-0.95).items():
        pp.set_editor_property("override_" + k, True); pp.set_editor_property(k, val)
    post.set_editor_property("settings", pp)

    vent = spawn_actor(ue.AmbientSound, "StationVent", (300, 0, 300)).get_component_by_class(ue.AudioComponent)
    vent.set_sound(vent_snd)

    # PlayerStart in Pumps West entrance facing +X
    spawn_actor(ue.PlayerStart, "MedicalEntry", (-780, 0, 92), rot=(0, 0, 0))

    # 7. Spawn Living M3 Cast Actors (Liang Qiu, Xiao Sui, and 5 Nursery Children + Escape Pod Crew!)
    def spawn_cast(tag, cname, loc, yaw_deg, seated=False, use_alt=False):
        info = cast_assets[cname]
        a = spawn_actor(ue.SkeletalMeshActor, tag, loc, rot=(0, 0, yaw_deg))
        a.set_editor_property("tags", [ue.Name(tag)])
        skc = a.skeletal_mesh_component
        skc.set_skeletal_mesh_asset(info["sk"])
        anim = info["seat"] if seated else info["stand"]
        if anim is not None:
            skc.set_animation_mode(ue.AnimationMode.ANIMATION_SINGLE_NODE)
            ad = skc.get_editor_property("animation_data")
            ad.set_editor_property("anim_to_play", anim)
            ad.set_editor_property("saved_looping", True)
            ad.set_editor_property("saved_playing", True)
            skc.set_editor_property("animation_data", ad)
        if use_alt and info["alt_mat"] is not None:
            s_mats = list(info["sk"].get_editor_property("materials"))
            for idx, smat in enumerate(s_mats):
                if "body" in str(smat.get_editor_property("material_slot_name")).lower():
                    skc.set_material(idx, info["alt_mat"])
        skc.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        return a.get_actor_label()

    placed_cast = [
        # Pumps: Liang Qiu standing beside the winch after hoist (faces West toward player: Yaw=90)
        spawn_cast("Cast_LiangQiu_Pumps", "LiangQiu", (-325, -45, 0), yaw_deg=90),
        # Seventh Nursery: Xiao Sui front-center hero (faces West toward entering player: Yaw=90)
        spawn_cast("Cast_XiaoSui_Garden", "XiaoSui", (255, 25, 0), yaw_deg=90),
        # Seventh Nursery: Liang Qiu standing beside Whale Mural (faces South-West: Yaw=145)
        spawn_cast("Cast_LiangQiu_Garden", "LiangQiu", (295, 215, 0), yaw_deg=145),
        # Outer ring children in Nursery (standing/sitting near bunks)
        spawn_cast("Cast_Kid_Outer1", "Child_M1", (360, -90, 0), yaw_deg=65),
        spawn_cast("Cast_Kid_Outer2", "Child_F2", (425, -40, 0), yaw_deg=95),
        # Inner ring 3 children (visible when nursery pressured OR slingBag brought)
        spawn_cast("Cast_Kid_Inner1", "Child_M2", (495, -135, 0), yaw_deg=70),
        spawn_cast("Cast_Kid_Inner2", "XiaoSui", (535, -55, 0), yaw_deg=95, use_alt=True),
        spawn_cast("Cast_Kid_Inner3", "Child_M1", (560, 40, 0), yaw_deg=110, use_alt=True),
        # Escape Pod Bay seated/boarding crew (exact survivor count visible when boarded!)
        spawn_cast("Cast_Pod_LiangQiu", "LiangQiu", (1235, 195, 10), yaw_deg=180, seated=True),
        spawn_cast("Cast_Pod_Kid1", "XiaoSui", (1305, 195, 14), yaw_deg=180, seated=True),
        spawn_cast("Cast_Pod_Kid2", "Child_M1", (1365, 195, 14), yaw_deg=180, seated=True),
        spawn_cast("Cast_Pod_Kid3", "Child_F2", (1235, -165, 14), yaw_deg=0, seated=True),
        spawn_cast("Cast_Pod_Kid4", "Child_M2", (1295, -165, 14), yaw_deg=0, seated=True),
        spawn_cast("Cast_Pod_Kid5", "XiaoSui", (1355, -165, 14), yaw_deg=0, seated=True, use_alt=True),
        spawn_cast("Cast_Pod_Kid6", "Child_M1", (1410, -165, 14), yaw_deg=0, seated=True, use_alt=True),
    ]

    # 8. Place all M3 Interactive Actors (AAftertoneInteractableActor) — ALL wall panels verified upright!
    interact_cls = ue.load_class(None, "/Script/AftertoneUE.AftertoneInteractableActor")
    require(interact_cls is not None, "AftertoneInteractableActor missing; compile C++ first!")

    def spawn_interact(label, iid, display, loc, rot=(0, 0, 0), mesh=None, box_extent=(46, 46, 46),
                       box_offset=(0, 0, 0), dist=320.0, is_door=False, slide_open=False,
                       unlock_flag="", unlock_flag_alt="", light_offset=(0, -32, 226)):
        a = spawn_actor(interact_cls, label, loc, rot)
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

    placed_interact = [
        # --- PUMPS ---
        spawn_interact(
            "Interact_Door_ClinicReturn", "door_clinic_return", "气密内门 · 返回低温诊疗室 C-07",
            loc=(-894, 0, 0), rot=(0, 0, 90), mesh=door_mesh,
            box_extent=(74, 24, 120), box_offset=(0, 0, 118), is_door=True,
        ),
        spawn_interact(
            "Interact_Hydraulics", "hydraulics", "HYD/04 双缸均压台",
            loc=(-600, 316, 152), rot=(90, 0, 180), mesh=meshes["SM_M3_HydraulicsPanel"],
            box_extent=(72, 52, 30),
        ),
        spawn_interact(
            "Interact_Diverter", "diverter", "储气分流阀（开舱转运专用）",
            loc=(-300, 316, 152), rot=(90, 0, 180), mesh=meshes["SM_M3_DiverterPanel"],
            box_extent=(66, 48, 30),
        ),
        spawn_interact(
            "Interact_Gauge", "gauge", "左右回压拾音管",
            loc=(-260, -295, 130), box_extent=(66, 36, 56),
        ),
        spawn_interact(
            "Interact_Winch", "winch", "检修井口绞盘",
            loc=(-480, -90, 0), mesh=meshes["SM_M3_WinchGantry"],
            box_extent=(135, 135, 125), box_offset=(0, 0, 110), dist=380.0,
        ),
        spawn_interact(
            "Interact_LiangQiu_Pumps", "liang_pumps", "与梁秋交谈",
            loc=(-325, -45, 95), box_extent=(36, 36, 85),
        ),
        spawn_interact(
            "Interact_Door_Garden", "door_garden", "气密内门 · 第七苗圃",
            loc=(-100, 0, 0), rot=(0, 0, -90), mesh=door_mesh,
            box_extent=(74, 24, 120), box_offset=(0, 0, 118),
            is_door=True, slide_open=True, unlock_flag="nursery", unlock_flag_alt="rescuedLiang",
        ),
        # --- SEVENTH NURSERY (GARDEN) ---
        spawn_interact(
            "Interact_Knock", "knock", "ACU/12 声纹耦合器",
            loc=(50, -145, 148), rot=(90, 0, 90), mesh=meshes["SM_M3_ResonancePanel"],
            box_extent=(56, 42, 28),
        ),
        spawn_interact(
            "Interact_NurseryGate", "nursery_gate", "第七苗圃内隔门",
            loc=(65, 0, 0), rot=(0, 0, -90), mesh=door_mesh,
            box_extent=(74, 24, 120), box_offset=(0, 0, 118),
            is_door=True, slide_open=True, unlock_flag="resonance",
        ),
        spawn_interact(
            "Interact_Postcard", "postcard", "白鲸壁画与三年身高刻度",
            loc=(360, 336, 175), rot=(90, 0, 180), mesh=meshes["SM_M3_WhaleMural"],
            box_extent=(160, 92, 28), dist=380.0,
        ),
        spawn_interact(
            "Interact_XiaoSui_Garden", "xiaosui_garden", "与领头女孩小穗交谈",
            loc=(255, 25, 76), box_extent=(38, 38, 72),
        ),
        spawn_interact(
            "Interact_LiangQiu_Garden", "liang_garden", "与白鲸壁画旁的梁秋交谈",
            loc=(295, 215, 95), box_extent=(38, 38, 86),
        ),
        spawn_interact(
            "Interact_Bunks", "bunks", "第七苗圃避难铺位",
            loc=(385, -195, 80), box_extent=(180, 90, 68), dist=360.0,
        ),
        spawn_interact(
            "Interact_Door_Cradle", "door_cradle", "气密内门 · 逃生艇坞",
            loc=(700, 0, 0), rot=(0, 0, -90), mesh=door_mesh,
            box_extent=(74, 24, 120), box_offset=(0, 0, 118),
            is_door=True, slide_open=True, unlock_flag="boarded",
        ),
        # --- ESCAPE POD BAY (CRADLE) ---
        spawn_interact(
            "Interact_Seats", "seats", "乘员舱核对与港务更正单",
            loc=(1040, 165, 106), rot=(0, 0, 180), mesh=meshes["SM_M3_ManifestBoard"],
            box_extent=(42, 42, 28),
        ),
        spawn_interact(
            "Interact_Porthole", "porthole", "艇坞南舷窗",
            loc=(845, -305, 138), box_extent=(72, 34, 62),
        ),
        spawn_interact(
            "Interact_Lamp", "lamp", "SIG/10 舷侧黄铜信号灯",
            loc=(985, -285, 0), mesh=meshes["SM_M3_SignalLamp"],
            box_extent=(42, 42, 72), box_offset=(0, 0, 96),
        ),
        spawn_interact(
            "Interact_Launch", "launch", "POD-04 逃生艇离港闭锁终端",
            loc=(1260, 125, 152), rot=(90, 0, 180), mesh=meshes["SM_M3_LaunchPanel"],
            box_extent=(62, 42, 30),
        ),
    ]

    require(LEVELS.save_current_level(), f"Failed to save {MAP}")
    return {
        "status": "built_m3_medical",
        "map": MAP,
        "meshes_imported": sorted(meshes.keys()),
        "textures_imported": sorted(textures.keys()),
        "cast_info": cast_info,
        "placed_cast": placed_cast,
        "placed_interactables": placed_interact,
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
ue.log("M3 Medical Lower map built cleanly: " + json.dumps(res, ensure_ascii=False))
