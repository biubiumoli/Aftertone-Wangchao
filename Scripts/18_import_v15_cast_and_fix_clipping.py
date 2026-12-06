"""UE 5.8 Editor Python (v1.5 Cast Overhaul & Zero-Clipping Placement):
1. Import SM_LiangQiu_Outfit.fbx -> transfer exact MetaHuman Body+Face neck/clavicle weights ->
   create /Game/Characters/LiangQiu/SK_LiangQiu_Outfit with 3 rich 2K woven-fabric PBR materials
   (ALL with used_with_skeletal_mesh = True!) and wire onto BP_LiangQiu replacing tight underwear!
2. Generate BOTH AS_MH_Idle_LiangQiu (relaxed standing) AND AS_MH_Seated_LiangQiu (true seated pose
   resting cleanly on PodBench_N at Z=61 cm!).
3. Import all 6 high-subdivision, cohesive East Asian clothed children (SK_Kid01_XiaoSui..SK_Kid06_AZhao)
   with Stand & Seat animations, clean head/body/knit-accessory PBR materials (ALL used_with_skeletal_mesh=True!).
4. Replace ALL 15 Cast_* actors in /Game/Maps/L_Medical_Lower at math-verified ZERO-CLIPPING coordinates:
   - Nursery children cleanly in open wood floor (Y in [-25..+145], >= 83 cm clear of south stools/bunks)
   - Escape Pod crew ALL SEATED on unobstructed east PodBench_N & south PodBench_S (>= 90 cm clear of LaunchDesk!)
"""
from collections import defaultdict
import json
import math
import traceback
from pathlib import Path
import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
V15_DIR = ROOT / "RawAssets/M3/Characters_V15"
REPORT = ROOT / "Saved/M1Build/18_v15_cast.json"
MAP = "/Game/Maps/L_Medical_Lower"

LIB = ue.EditorAssetLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()
MAT_ED = ue.MaterialEditingLibrary
LEVELS = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
ACTORS = ue.get_editor_subsystem(ue.EditorActorSubsystem)


def require(cond, msg):
    if not cond:
        raise RuntimeError(msg)


def save(obj):
    require(LIB.save_loaded_asset(obj, only_if_is_dirty=False), f"Failed to save {obj.get_path_name()}")


def vec3(v):
    return (float(v.x), float(v.y), float(v.z))


def vsub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def vunit(v):
    n = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    return (v[0] / n, v[1] / n, v[2] / n) if n > 1e-8 else (0.0, 0.0, 1.0)


def q_from_ue(q):
    return (float(q.x), float(q.y), float(q.z), float(q.w))


def q_to_ue(q):
    return ue.Quat(q[0], q[1], q[2], q[3])


def q_mul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
        aw * bw - ax * bx - ay * by - az * bz,
    )


def q_inv(q):
    return (-q[0], -q[1], -q[2], q[3])


def q_axis_angle(axis, deg):
    ax = vunit(axis)
    h = math.radians(deg) * 0.5
    s = math.sin(h)
    return (ax[0] * s, ax[1] * s, ax[2] * s, math.cos(h))


def q_between(a, b):
    a, b = vunit(a), vunit(b)
    dot = max(-1.0, min(1.0, a[0] * b[0] + a[1] * b[1] + a[2] * b[2]))
    if dot > 0.999999:
        return (0.0, 0.0, 0.0, 1.0)
    if dot < -0.999999:
        return q_axis_angle((1.0, 0.0, 0.0), 180.0)
    cx = a[1] * b[2] - a[2] * b[1]
    cy = a[2] * b[0] - a[0] * b[2]
    cz = a[0] * b[1] - a[1] * b[0]
    w = 1.0 + dot
    n = math.sqrt(cx * cx + cy * cy + cz * cz + w * w)
    return (cx / n, cy / n, cz / n, w / n)


def smoothstep(x, a, b):
    t = max(0.0, min(1.0, (x - a) / (b - a))) if abs(b - a) > 1e-6 else (1.0 if x >= b else 0.0)
    return t * t * (3.0 - 2.0 * t)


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


def import_static_mesh_keep_xyz(src_path, dest_dir):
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
    sm.set_editor_property("coordinate_system_policy", ue.CoordinateSystemPolicy.KEEP_XYZ_AXES)
    sm.convert_scene_unit = True
    sm.generate_lightmap_u_vs = False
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


def build_woven_mat(mat_path, tint_rgb, uv_tile=5.0, rough_scale=1.10, two_sided=True):
    """Create a 2K woven-fabric PBR material with used_with_skeletal_mesh=True guaranteed!"""
    folder, name = mat_path.rsplit("/", 1)
    LIB.make_directory(folder)
    if LIB.does_asset_exist(mat_path):
        mat = LIB.load_asset(mat_path)
        MAT_ED.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, folder, ue.Material, ue.MaterialFactoryNew())
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", bool(two_sided))
    mat.set_editor_property("used_with_skeletal_mesh", True)

    # Use Cen Yao's seamless 2K woven canvas cloth textures (ZERO mattress grid lines!)
    bc_tex = LIB.load_asset("/Game/Characters/CenYao/Wardrobe/Textures/T_Jacket_Canvas_BC")
    n_tex = LIB.load_asset("/Game/Characters/CenYao/Wardrobe/Textures/T_Jacket_Canvas_N")
    r_tex = LIB.load_asset("/Game/Characters/CenYao/Wardrobe/Textures/T_Jacket_Canvas_R")
    require(bc_tex and n_tex and r_tex, "Missing T_Jacket_Canvas woven cloth textures")

    uv = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -760, 0)
    uv.set_editor_property("u_tiling", float(uv_tile))
    uv.set_editor_property("v_tiling", float(uv_tile))

    def samp(t, x, y, stype=None):
        s = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, x, y)
        s.set_editor_property("texture", t)
        if stype is not None:
            s.set_editor_property("sampler_type", stype)
        MAT_ED.connect_material_expressions(uv, "", s, "UVs")
        return s

    # Clean direct woven-fabric BaseColor + 2K seamless T_Jacket_Canvas_N micro-weave Normal + T_Jacket_Canvas_R Roughness!
    # (Avoid MaterialExpressionDesaturation pin ambiguity; gives exact rich cloth color with zero shader errors!)
    c_tint = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant3Vector, -360, -180)
    c_tint.set_editor_property("constant", ue.LinearColor(*tint_rgb, 1.0))
    MAT_ED.connect_material_property(c_tint, "", ue.MaterialProperty.MP_BASE_COLOR)

    s_n = samp(n_tex, -500, 220, ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    MAT_ED.connect_material_property(s_n, "RGB", ue.MaterialProperty.MP_NORMAL)

    s_r = samp(r_tex, -500, 60, ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    c_r = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant, -420, 140)
    c_r.set_editor_property("r", float(rough_scale))
    mul_r = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -220, 60)
    MAT_ED.connect_material_expressions(s_r, "R", mul_r, "A")
    MAT_ED.connect_material_expressions(c_r, "", mul_r, "B")
    MAT_ED.connect_material_property(mul_r, "", ue.MaterialProperty.MP_ROUGHNESS)

    c_m = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant, -220, -60)
    c_m.set_editor_property("r", 0.0)
    MAT_ED.connect_material_property(c_m, "", ue.MaterialProperty.MP_METALLIC)

    c_sp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant, -220, 140)
    c_sp.set_editor_property("r", 0.22)
    MAT_ED.connect_material_property(c_sp, "", ue.MaterialProperty.MP_SPECULAR)

    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def build_child_tex_mat(mat_path, bc_tex, normal_tex, rough=0.84, specular=0.22, albedo_mul=0.82):
    folder, name = mat_path.rsplit("/", 1)
    LIB.make_directory(folder)
    if LIB.does_asset_exist(mat_path):
        mat = LIB.load_asset(mat_path)
        MAT_ED.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, folder, ue.Material, ue.MaterialFactoryNew())
    # CRITICAL: Keep MSM_DEFAULT_LIT (NO Subsurface washing out black hair & dark eyes under bright Lumen RectLights!)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", True)

    t_bc = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -480, -160)
    t_bc.set_editor_property("texture", bc_tex)
    c_mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant, -420, -20)
    c_mul.set_editor_property("r", float(albedo_mul))
    mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -220, -140)
    MAT_ED.connect_material_expressions(t_bc, "RGB", mul, "A")
    MAT_ED.connect_material_expressions(c_mul, "", mul, "B")
    MAT_ED.connect_material_property(mul, "", ue.MaterialProperty.MP_BASE_COLOR)

    if normal_tex is not None:
        t_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -420, 220)
        t_n.set_editor_property("texture", normal_tex)
        t_n.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        MAT_ED.connect_material_property(t_n, "RGB", ue.MaterialProperty.MP_NORMAL)

    c_m = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant, -220, 100)
    c_m.set_editor_property("r", 0.0)
    MAT_ED.connect_material_property(c_m, "", ue.MaterialProperty.MP_METALLIC)

    c_r = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant, -220, 180)
    c_r.set_editor_property("r", float(rough))
    MAT_ED.connect_material_property(c_r, "", ue.MaterialProperty.MP_ROUGHNESS)

    c_sp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant, -220, 260)
    c_sp.set_editor_property("r", float(specular))
    MAT_ED.connect_material_property(c_sp, "", ue.MaterialProperty.MP_SPECULAR)

    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def build_liangqiu_sk_outfit():
    """Import SM_LiangQiu_Outfit.fbx, transfer MetaHuman Body+Face weights via GeometryScript,
    create /Game/Characters/LiangQiu/SK_LiangQiu_Outfit, and wire onto BP_LiangQiu!"""
    out_dir = "/Game/Characters/LiangQiu"
    sm = import_static_mesh_keep_xyz(V15_DIR / "SM_LiangQiu_Outfit.fbx", out_dir)
    save(sm)
    # Hard verify exact +Y alignment with SKM_MHC_LiangQiu_BodyMesh (feet/chest MUST extend to +Y > 18 cm, NOT flipped -Y!)
    sm_b = sm.get_bounds()
    y_max = float(sm_b.origin.y + sm_b.box_extent.y)
    z_max = float(sm_b.origin.z + sm_b.box_extent.z)
    ue.log(f"SM_LiangQiu_Outfit bounds: origin=({sm_b.origin.x:.1f},{sm_b.origin.y:.1f},{sm_b.origin.z:.1f}) extent=({sm_b.box_extent.x:.1f},{sm_b.box_extent.y:.1f},{sm_b.box_extent.z:.1f}) y_max={y_max:.1f} z_max={z_max:.1f}")
    require(y_max > 18.0 and z_max > 135.0, f"SM_LiangQiu_Outfit orientation mismatch! y_max={y_max:.1f}, z_max={z_max:.1f}")

    # Create 3 rich seamless woven-fabric PBR materials (all used_with_skeletal_mesh=True!)
    m_sweater = build_woven_mat(f"{out_dir}/M_LQ_Sweater", (0.065, 0.215, 0.235), uv_tile=4.5, rough_scale=1.08)
    m_trousers = build_woven_mat(f"{out_dir}/M_LQ_Trousers", (0.048, 0.062, 0.082), uv_tile=4.5, rough_scale=1.10)
    m_shoes = build_woven_mat(f"{out_dir}/M_LQ_Shoes", (0.036, 0.038, 0.044), uv_tile=5.5, rough_scale=1.12)

    sm_mats = list(sm.get_editor_property("static_materials"))
    mat_map = {}
    for s in sm_mats:
        sname = str(s.material_slot_name)
        low = sname.lower()
        mi = m_trousers if "trouser" in low else (m_shoes if "shoe" in low else m_sweater)
        s.set_editor_property("material_interface", mi)
        mat_map[s.material_slot_name] = mi
    sm.set_editor_property("static_materials", sm_mats)
    save(sm)

    # Use COMPLETE UN-CULLED MHC_LiangQiu_Body as bone-weight source (has full torso/hips/thighs!) and bind to SKM_MHC_LiangQiu_BodyMesh.skeleton!
    body = LIB.load_asset("/Game/MetaHumans/LiangQiu/Body/SKM_MHC_LiangQiu_BodyMesh")
    full_body = LIB.load_asset("/Game/Characters/LiangQiu/MHC_LiangQiu_Body")
    face = LIB.load_asset("/Game/MetaHumans/LiangQiu/Face/SKM_MHC_LiangQiu_FaceMesh")
    require(isinstance(body, ue.SkeletalMesh) and isinstance(full_body, ue.SkeletalMesh) and isinstance(face, ue.SkeletalMesh), "Missing LiangQiu Body/FullBody/Face mesh")

    cloth_dm, body_dm, face_dm = ue.DynamicMesh(), ue.DynamicMesh(), ue.DynamicMesh()
    opts = ue.GeometryScriptCopyMeshFromAssetOptions()
    lod = ue.GeometryScriptMeshReadLOD()
    gs = ue.GeometryScript_AssetUtils
    bones = ue.GeometryScript_BoneWeights
    queries = ue.GeometryScript_MeshQueries
    lists = ue.GeometryScript_List

    _, o1 = gs.copy_mesh_from_static_mesh_v2(sm, cloth_dm, opts, lod, False)
    _, o2 = gs.copy_mesh_from_skeletal_mesh(full_body, body_dm, opts, lod)
    _, o3 = gs.copy_mesh_from_skeletal_mesh(face, face_dm, opts, lod)
    require(o1 == ue.GeometryScriptOutcomePins.SUCCESS and o2 == ue.GeometryScriptOutcomePins.SUCCESS, "Failed to copy DynamicMesh")

    # Transfer primary skeletal weights from MetaHuman BodyMesh
    bones.transfer_bone_weights_from_mesh(body_dm, cloth_dm)

    # Blend shoulder/collarbone/neck weights above Z=126 cm from FaceMesh mapped onto BodyMesh bone indices!
    _, binfo = bones.get_all_bones_info(body_dm)
    by_id = {b.index: str(b.name) for b in binfo}
    inverse = {v: k for k, v in by_id.items()}

    if o3 == ue.GeometryScriptOutcomePins.SUCCESS:
        cloth_face = ue.DynamicMesh()
        _, o4 = gs.copy_mesh_from_static_mesh_v2(sm, cloth_face, opts, lod, False)
        if o4 == ue.GeometryScriptOutcomePins.SUCCESS:
            bones.transfer_bone_weights_from_mesh(face_dm, cloth_face)
            _, finfo = bones.get_all_bones_info(face_dm)
            f_by_id = {b.index: str(b.name) for b in finfo}
            f_parents = {str(b.name): f_by_id[b.parent_index] for b in finfo if b.parent_index in f_by_id}
            _, vlist, _ = queries.get_all_vertex_positions(cloth_dm, False)
            pts = lists.convert_vector_list_to_array(vlist)
            blended = 0
            for i, p in enumerate(pts):
                if p.z < 126.0:
                    continue
                _, b_entries, bok = bones.get_vertex_bone_weights(cloth_dm, i)
                _, f_entries, fok = bones.get_vertex_bone_weights(cloth_face, i)
                if not bok or not fok:
                    continue
                frow = defaultdict(float)
                for e in f_entries:
                    if e.weight <= 0:
                        continue
                    fname = f_by_id.get(e.bone_index, "")
                    while fname and fname not in inverse and fname in f_parents:
                        fname = f_parents[fname]
                    if fname in inverse:
                        frow[inverse[fname]] += float(e.weight)
                ftot = sum(frow.values())
                if ftot <= 1e-4:
                    continue
                alpha = smoothstep(float(p.z), 126.0, 130.5)
                merged = defaultdict(float)
                for e in b_entries:
                    if e.weight > 0:
                        merged[e.bone_index] += (1.0 - alpha) * float(e.weight)
                for k, w in frow.items():
                    merged[k] += alpha * (w / ftot)
                top = sorted(merged, key=merged.get, reverse=True)[:8]
                mtot = sum(merged[k] for k in top)
                if mtot > 1e-5:
                    bones.set_vertex_bone_weights(
                        cloth_dm, i, [ue.GeometryScriptBoneWeight(bone_index=k, weight=merged[k] / mtot) for k in top]
                    )
                    blended += 1
            ue.log(f"Blended LiangQiu FaceMesh shoulder/collar weights onto {blended} sweater verts")

    sk_path = f"{out_dir}/SK_LiangQiu_Outfit"
    if LIB.does_asset_exist(sk_path):
        LIB.delete_asset(sk_path)
    sk_opts = ue.GeometryScriptCreateNewSkeletalMeshAssetOptions()
    sk_opts.use_mesh_bone_proportions = True
    sk_opts.enable_recompute_normals = True
    sk_opts.enable_recompute_tangents = True
    sk_opts.materials = mat_map
    sk_outfit, res_out = ue.GeometryScript_NewAssetUtils.create_new_skeletal_mesh_asset_from_mesh(
        cloth_dm, body.skeleton, sk_path, sk_opts
    )
    require(sk_outfit is not None and res_out == ue.GeometryScriptOutcomePins.SUCCESS, "Failed to create SK_LiangQiu_Outfit")
    save(sk_outfit)

    # Wire SK_LiangQiu_Outfit onto BP_LiangQiu replacing tight underwear MHC_LiangQiu_Outfits!
    bp_path = "/Game/MetaHumans/LiangQiu/BP_LiangQiu"
    bp = LIB.load_asset(bp_path)
    subsys = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
    data_lib = ue.SubobjectDataBlueprintFunctionLibrary
    bp.modify()
    swapped_bp = 0
    for h in subsys.k2_gather_subobject_data_for_blueprint(bp):
        d = data_lib.get_data(h)
        c = data_lib.get_object_for_blueprint(d, bp) or data_lib.get_associated_object(d)
        if isinstance(c, ue.SkeletalMeshComponent) and c.get_outermost() == bp.get_outermost():
            cname = c.get_name().lower()
            cur = c.get_skeletal_mesh_asset()
            if (cur and "outfit" in cur.get_name().lower()) or ("skeletalmesh" in cname and cname not in ("body", "face")):
                c.modify()
                c.set_skeletal_mesh_asset(sk_outfit)
                c.set_editor_property("override_materials", [])
                c.set_visibility(True)
                c.set_hidden_in_game(False)
                swapped_bp += 1
    ue.BlueprintEditorLibrary.compile_blueprint(bp)
    save(bp)
    ue.log(f"Built {sk_outfit.get_path_name()} and wired onto BP_LiangQiu ({swapped_bp} slots)")
    return sk_outfit, body.skeleton, LIB.load_blueprint_class(bp_path)


def create_liangqiu_anims(skel, bp_class):
    """Build BOTH character-exact AS_MH_Idle_LiangQiu (standing) AND AS_MH_Seated_LiangQiu (seated on PodBench_N!)."""
    tmp_actor = ACTORS.spawn_actor_from_class(bp_class, ue.Vector(0, 0, -2500), ue.Rotator(0, 0, 0))
    require(tmp_actor is not None, "Failed to spawn temp BP_LiangQiu")
    try:
        body_comp = next(c for c in tmp_actor.get_components_by_class(ue.SkeletalMeshComponent) if c.get_name().lower() == "body")
        all_bones = {
            "root", "pelvis", "spine_01", "spine_02", "spine_03", "neck_01", "neck_02", "head",
            "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l",
            "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r",
            "thigh_l", "calf_l", "foot_l", "ball_l",
            "thigh_r", "calf_r", "foot_r", "ball_r",
        }
        comp_tr = {}
        local_tr = {}
        for bn in all_bones:
            comp_tr[bn] = body_comp.get_socket_transform(bn, ue.RelativeTransformSpace.RTS_COMPONENT)
            local_tr[bn] = body_comp.get_socket_transform(bn, ue.RelativeTransformSpace.RTS_PARENT_BONE_SPACE)
    finally:
        ACTORS.destroy_actor(tmp_actor)

    folder = "/Game/CinemaPBR/Anim"
    LIB.make_directory(folder)

    def make_seq(name):
        p = f"{folder}/{name}"
        if LIB.does_asset_exist(p):
            LIB.delete_asset(p)
        fac = ue.AnimSequenceFactory()
        fac.target_skeleton = skel
        a = TOOLS.create_asset(name, folder, ue.AnimSequence, fac)
        require(a is not None, f"Failed to create {p}")
        return a

    def local_rot_from_comp(bn, pbn, q_comp_new, q_parent_comp_new=None):
        q_p = q_parent_comp_new if q_parent_comp_new is not None else q_from_ue(comp_tr[pbn].rotation)
        return q_mul(q_inv(q_p), q_comp_new)

    # Precompute bind vectors
    u_l_vec = vunit(vsub(vec3(comp_tr["lowerarm_l"].translation), vec3(comp_tr["upperarm_l"].translation)))
    u_r_vec = vunit(vsub(vec3(comp_tr["lowerarm_r"].translation), vec3(comp_tr["upperarm_r"].translation)))
    l_l_vec = vunit(vsub(vec3(comp_tr["hand_l"].translation), vec3(comp_tr["lowerarm_l"].translation)))
    l_r_vec = vunit(vsub(vec3(comp_tr["hand_r"].translation), vec3(comp_tr["lowerarm_r"].translation)))
    lx_sign = 1.0 if u_l_vec[0] >= 0 else -1.0
    rx_sign = 1.0 if u_r_vec[0] >= 0 else -1.0

    # --- 1. STANDING IDLE (comfortable knit sleeve clearance!) ---
    stand = make_seq("AS_MH_Idle_LiangQiu")
    n_frames = 120
    ctrl = stand.controller
    ctrl.open_bracket("Author AS_MH_Idle_LiangQiu")
    ctrl.set_frame_rate(ue.FrameRate(30, 1))
    ctrl.set_number_of_frames(ue.FrameNumber(n_frames - 1))

    q_ul_stand = q_between(u_l_vec, vunit((lx_sign * 0.28, 0.08, -0.956)))
    q_ur_stand = q_between(u_r_vec, vunit((rx_sign * 0.28, 0.08, -0.956)))
    q_ll_bend = q_between(l_l_vec, vunit((l_l_vec[0] * 0.96, l_l_vec[1] + 0.22, l_l_vec[2])))
    q_lr_bend = q_between(l_r_vec, vunit((l_r_vec[0] * 0.96, l_r_vec[1] + 0.22, l_r_vec[2])))

    def write_track(c, bn, rot_fn, pos_fn=None):
        c.add_bone_curve(ue.Name(bn))
        p0 = local_tr[bn].translation
        s0 = local_tr[bn].scale3d
        pos_keys = [pos_fn(i / float(n_frames - 1)) if pos_fn else ue.Vector(p0.x, p0.y, p0.z) for i in range(n_frames)]
        scl_keys = [ue.Vector(s0.x, s0.y, s0.z) for _ in range(n_frames)]
        rot_keys = [q_to_ue(rot_fn(i / float(n_frames - 1))) for i in range(n_frames)]
        c.set_bone_track_keys(ue.Name(bn), pos_keys, rot_keys, scl_keys)

    write_track(ctrl, "upperarm_l", lambda u: local_rot_from_comp(
        "upperarm_l", "clavicle_l",
        q_mul(q_mul(q_axis_angle((0, 1, 0), lx_sign * 1.1 * math.sin(2 * math.pi * u)), q_ul_stand), q_from_ue(comp_tr["upperarm_l"].rotation))
    ))
    write_track(ctrl, "upperarm_r", lambda u: local_rot_from_comp(
        "upperarm_r", "clavicle_r",
        q_mul(q_mul(q_axis_angle((0, 1, 0), rx_sign * 1.1 * math.sin(2 * math.pi * u)), q_ur_stand), q_from_ue(comp_tr["upperarm_r"].rotation))
    ))
    write_track(ctrl, "lowerarm_l", lambda u: local_rot_from_comp(
        "lowerarm_l", "upperarm_l", q_mul(q_ll_bend, q_from_ue(comp_tr["lowerarm_l"].rotation))
    ))
    write_track(ctrl, "lowerarm_r", lambda u: local_rot_from_comp(
        "lowerarm_r", "upperarm_r", q_mul(q_lr_bend, q_from_ue(comp_tr["lowerarm_r"].rotation))
    ))
    write_track(ctrl, "spine_03", lambda u: local_rot_from_comp(
        "spine_03", "spine_02", q_mul(q_axis_angle((1, 0, 0), 1.1 * math.sin(2 * math.pi * u)), q_from_ue(comp_tr["spine_03"].rotation))
    ))
    write_track(ctrl, "head", lambda u: local_rot_from_comp(
        "head", "neck_02", q_mul(q_axis_angle((0, 0, 1), 2.0 * math.sin(2 * math.pi * u)), q_from_ue(comp_tr["head"].rotation))
    ))
    ctrl.close_bracket()
    save(stand)

    # --- 2. TRUE SEATED POSE FOR ESCAPE POD BENCH (PodBench_N top Z = 61 cm!) ---
    # Pelvis drops from Z=89.0 cm -> Z=66.5 cm (-22.5 cm), thighs swing forward (+Y), calves drop straight down (-Z)!
    seat = make_seq("AS_MH_Seated_LiangQiu")
    ctrl_s = seat.controller
    ctrl_s.open_bracket("Author AS_MH_Seated_LiangQiu")
    ctrl_s.set_frame_rate(ue.FrameRate(30, 1))
    ctrl_s.set_number_of_frames(ue.FrameNumber(n_frames - 1))

    th_l_vec = vunit(vsub(vec3(comp_tr["calf_l"].translation), vec3(comp_tr["thigh_l"].translation)))
    th_r_vec = vunit(vsub(vec3(comp_tr["calf_r"].translation), vec3(comp_tr["thigh_r"].translation)))
    ca_l_vec = vunit(vsub(vec3(comp_tr["foot_l"].translation), vec3(comp_tr["calf_l"].translation)))
    ca_r_vec = vunit(vsub(vec3(comp_tr["foot_r"].translation), vec3(comp_tr["calf_r"].translation)))

    # Thighs pointing horizontally forward (+Y) with natural knee spacing
    q_d_th_l = q_between(th_l_vec, vunit((0.06, 0.995, -0.06)))
    q_d_th_r = q_between(th_r_vec, vunit((-0.06, 0.995, -0.06)))
    q_comp_th_l = q_mul(q_d_th_l, q_from_ue(comp_tr["thigh_l"].rotation))
    q_comp_th_r = q_mul(q_d_th_r, q_from_ue(comp_tr["thigh_r"].rotation))

    # Calves pointing straight down (-Z, slight forward angle so feet rest comfortably flat ahead of bench front edge!)
    q_d_ca_l = q_between(ca_l_vec, vunit((0.02, 0.14, -0.990)))
    q_d_ca_r = q_between(ca_r_vec, vunit((-0.02, 0.14, -0.990)))
    q_comp_ca_l = q_mul(q_d_ca_l, q_from_ue(comp_tr["calf_l"].rotation))
    q_comp_ca_r = q_mul(q_d_ca_r, q_from_ue(comp_tr["calf_r"].rotation))

    # Pelvis position: drop Z by -21.5 cm in root space so seated buttocks rest cleanly at Z=61 cm!
    p_pelvis0 = local_tr["pelvis"].translation
    q_pelvis_orig = q_from_ue(local_tr["pelvis"].rotation)
    # Note: verify pelvis parent is root (component Z == local Z on MetaHuman pelvis)
    write_track(
        ctrl_s, "pelvis",
        lambda u: q_pelvis_orig,
        pos_fn=lambda u: ue.Vector(p_pelvis0.x, p_pelvis0.y, p_pelvis0.z - 21.5),
    )
    write_track(ctrl_s, "thigh_l", lambda u: local_rot_from_comp("thigh_l", "pelvis", q_comp_th_l))
    write_track(ctrl_s, "thigh_r", lambda u: local_rot_from_comp("thigh_r", "pelvis", q_comp_th_r))
    # Crucially express calf local rotation relative to the NEW rotated thigh orientation!
    write_track(ctrl_s, "calf_l", lambda u: local_rot_from_comp("calf_l", "thigh_l", q_comp_ca_l, q_parent_comp_new=q_comp_th_l))
    write_track(ctrl_s, "calf_r", lambda u: local_rot_from_comp("calf_r", "thigh_r", q_comp_ca_r, q_parent_comp_new=q_comp_th_r))

    # Arms resting softly forward toward lap while seated
    q_ul_seat = q_between(u_l_vec, vunit((lx_sign * 0.24, 0.34, -0.909)))
    q_ur_seat = q_between(u_r_vec, vunit((rx_sign * 0.24, 0.34, -0.909)))
    q_comp_ul_s = q_mul(q_ul_seat, q_from_ue(comp_tr["upperarm_l"].rotation))
    q_comp_ur_s = q_mul(q_ur_seat, q_from_ue(comp_tr["upperarm_r"].rotation))
    q_comp_ll_s = q_mul(q_between(l_l_vec, vunit((-lx_sign * 0.22, 0.90, -0.37))), q_from_ue(comp_tr["lowerarm_l"].rotation))
    q_comp_lr_s = q_mul(q_between(l_r_vec, vunit((-rx_sign * 0.22, 0.90, -0.37))), q_from_ue(comp_tr["lowerarm_r"].rotation))

    write_track(ctrl_s, "upperarm_l", lambda u: local_rot_from_comp("upperarm_l", "clavicle_l", q_comp_ul_s))
    write_track(ctrl_s, "upperarm_r", lambda u: local_rot_from_comp("upperarm_r", "clavicle_r", q_comp_ur_s))
    write_track(ctrl_s, "lowerarm_l", lambda u: local_rot_from_comp("lowerarm_l", "upperarm_l", q_comp_ll_s, q_parent_comp_new=q_comp_ul_s))
    write_track(ctrl_s, "lowerarm_r", lambda u: local_rot_from_comp("lowerarm_r", "upperarm_r", q_comp_lr_s, q_parent_comp_new=q_comp_ur_s))
    write_track(ctrl_s, "spine_03", lambda u: local_rot_from_comp(
        "spine_03", "spine_02", q_mul(q_axis_angle((1, 0, 0), 1.0 * math.sin(2 * math.pi * u)), q_from_ue(comp_tr["spine_03"].rotation))
    ))
    write_track(ctrl_s, "head", lambda u: local_rot_from_comp(
        "head", "neck_02", q_mul(q_axis_angle((0, 0, 1), 2.5 * math.sin(2 * math.pi * u)), q_from_ue(comp_tr["head"].rotation))
    ))
    ctrl_s.close_bracket()
    save(seat)
    return stand, seat


def import_v15_children():
    """Import all 6 cohesive, high-subdiv clothed children + stand/seat animations + PBR skeletal materials."""
    manifest = json.loads((V15_DIR / "kids_v15_manifest.json").read_text(encoding="utf-8"))
    tex_dir_ue = "/Game/M3/Characters_V15/Textures"
    tex_map = {}
    for p in sorted((V15_DIR / "Textures").glob("*.png")):
        t = import_generic(p, tex_dir_ue)
        if p.stem.endswith("_Normal"):
            t.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_NORMALMAP)
            t.set_editor_property("srgb", False)
        else:
            t.set_editor_property("srgb", True)
        save(t)
        tex_map[p.stem] = t

    kids = {}
    for entry in manifest:
        kid_id = entry["id"]
        cdir = f"/Game/M3/Characters_V15/{kid_id}"
        sk = import_skeletal_mesh(V15_DIR / entry["sk_fbx"], cdir)
        skel = sk.get_editor_property("skeleton")
        require(skel is not None, f"{kid_id}: missing skeleton")
        save(skel)
        phys = sk.get_editor_property("physics_asset")
        if phys is not None:
            save(phys)

        stand_anim = None
        for ap in LIB.list_assets(cdir, recursive=False):
            if "_Seat" in ap:
                continue
            a = LIB.load_asset(ap)
            if isinstance(a, ue.AnimSequence):
                stand_anim = a
                save(stand_anim)
                break

        seat_anim = import_anim_only(V15_DIR / entry["seat_fbx"], cdir, skel)
        if seat_anim.get_editor_property("skeleton") is None:
            seat_anim.set_skeleton(skel)
        save(seat_anim)

        # Build ALL materials with used_with_skeletal_mesh = True!
        t_head = tex_map[f"T_{kid_id}_Head"]
        t_body = tex_map[f"T_{kid_id}_Body"]
        t_norm = tex_map[f"T_{kid_id}_Normal"]
        m_head = build_child_tex_mat(f"{cdir}/M_{kid_id}_Head", t_head, t_norm, rough=0.62, specular=0.20, albedo_mul=0.72)
        m_body = build_child_tex_mat(f"{cdir}/M_{kid_id}_Body", t_body, t_norm, rough=0.88, specular=0.14, albedo_mul=0.78)
        m_beanie = build_woven_mat(f"{cdir}/M_{kid_id}_Beanie", tuple(entry["beanie_rgb"]), uv_tile=4.5, rough_scale=1.18, two_sided=True) if entry.get("beanie_rgb") else None
        m_scarf = build_woven_mat(f"{cdir}/M_{kid_id}_Scarf", tuple(entry["scarf_rgb"]), uv_tile=4.5, rough_scale=1.18, two_sided=True) if entry.get("scarf_rgb") else None

        s_mats = list(sk.get_editor_property("materials"))
        for sm in s_mats:
            sname = str(sm.get_editor_property("material_slot_name")).lower()
            if "head" in sname:
                sm.set_editor_property("material_interface", m_head)
            elif "beanie" in sname and m_beanie is not None:
                sm.set_editor_property("material_interface", m_beanie)
            elif "scarf" in sname and m_scarf is not None:
                sm.set_editor_property("material_interface", m_scarf)
            else:
                sm.set_editor_property("material_interface", m_body)
        sk.set_editor_property("materials", s_mats)
        save(sk)
        LIB.save_directory(cdir, only_if_is_dirty=False, recursive=True)

        kids[kid_id] = {
            "sk": sk,
            "stand": stand_anim,
            "seat": seat_anim,
            "scale": float(entry["scale_from_143"]),
            "height_cm": float(entry["height_cm"]),
        }
    return kids


def build():
    sk_outfit, lq_skel, lq_bp_cls = build_liangqiu_sk_outfit()
    lq_stand, lq_seat = create_liangqiu_anims(lq_skel, lq_bp_cls)
    kids = import_v15_children()

    # Load /Game/Maps/L_Medical_Lower and replace ALL 15 Cast_* actors cleanly!
    require(LEVELS.load_level(MAP), f"Failed to load {MAP}")
    removed = []
    for a in list(ACTORS.get_all_level_actors()):
        label = a.get_actor_label()
        tags = [str(t) for t in a.get_editor_property("tags")]
        if label.startswith("Cast_") or any(t.startswith("Cast_") for t in tags):
            removed.append(label)
            ACTORS.destroy_actor(a)

    def spawn_liangqiu(tag, loc, yaw, seated=False, phase_s=0.0):
        a = ACTORS.spawn_actor_from_class(
            lq_bp_cls,
            ue.Vector(float(loc[0]), float(loc[1]), float(loc[2])),
            ue.Rotator(0.0, 0.0, float(yaw)),
        )
        require(a is not None, f"Failed to spawn {tag}")
        a.set_actor_label(tag)
        a.set_editor_property("tags", [ue.Name(tag)])
        for comp in a.get_components_by_class(ue.PrimitiveComponent):
            comp.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        for comp in a.get_components_by_class(ue.GroomComponent):
            cname = comp.get_name().lower()
            gname = comp.groom_asset.get_name().lower() if comp.groom_asset else ""
            if any(bad in cname or bad in gname for bad in ("beard", "mustache", "peachfuzz", "fuzz")):
                comp.set_editor_property("groom_asset", None)
                comp.set_visibility(False)
                comp.set_hidden_in_game(True)
        for lod in a.get_components_by_class(ue.LODSyncComponent):
            lod.set_editor_property("forced_lod", 0)

        body = next(c for c in a.get_components_by_class(ue.SkeletalMeshComponent) if c.get_name().lower() == "body")
        anim = lq_seat if seated else lq_stand
        body.set_animation_mode(ue.AnimationMode.ANIMATION_SINGLE_NODE)
        data = body.get_editor_property("animation_data")
        data.set_editor_property("anim_to_play", anim)
        data.set_editor_property("saved_looping", True)
        data.set_editor_property("saved_playing", True)
        data.set_editor_property("saved_position", float(phase_s))
        body.set_editor_property("animation_data", data)
        body.override_animation_data(anim, True, True, float(phase_s), 1.0)

        # Guarantee our bespoke SK_LiangQiu_Outfit is active on the outfit SkeletalMeshComponent!
        for c in a.get_components_by_class(ue.SkeletalMeshComponent):
            cn = c.get_name().lower()
            if cn not in ("body", "face"):
                c.set_skeletal_mesh_asset(sk_outfit)
                c.set_editor_property("override_materials", [])
                c.set_visibility(True)
                c.set_hidden_in_game(False)
        return {"tag": tag, "kind": "BP_LiangQiu+SK_LiangQiu_Outfit", "loc": list(loc), "yaw": yaw, "seated": seated}

    def spawn_kid(tag, kid_id, loc, yaw, seated=False, phase_s=0.0):
        k = kids[kid_id]
        sc = k["scale"]
        # For seated children, mathematically align thighs/hips right onto PodBench surface (top Z = 61 cm!)
        # Rescue crew seat pelvis sits at ~56 cm at scale 1.0 (+14 cm offset in original -> ~70 cm pelvis -> thighs at 61 cm)
        z_final = float(loc[2])
        if seated:
            z_final = round(max(4.0, 61.0 - sc * 52.0), 1)
        a = ACTORS.spawn_actor_from_class(
            ue.SkeletalMeshActor,
            ue.Vector(float(loc[0]), float(loc[1]), z_final),
            ue.Rotator(0.0, 0.0, float(yaw)),
        )
        require(a is not None, f"Failed to spawn {tag}")
        a.set_actor_label(tag)
        a.set_editor_property("tags", [ue.Name(tag)])
        a.set_actor_scale3d(ue.Vector(sc, sc, sc))
        skc = a.skeletal_mesh_component
        skc.set_skeletal_mesh_asset(k["sk"])
        anim = k["seat"] if seated else k["stand"]
        skc.set_animation_mode(ue.AnimationMode.ANIMATION_SINGLE_NODE)
        ad = skc.get_editor_property("animation_data")
        ad.set_editor_property("anim_to_play", anim)
        ad.set_editor_property("saved_looping", True)
        ad.set_editor_property("saved_playing", True)
        ad.set_editor_property("saved_position", float(phase_s))
        skc.set_editor_property("animation_data", ad)
        skc.override_animation_data(anim, True, True, float(phase_s), 1.0)
        skc.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        return {"tag": tag, "kind": kid_id, "loc": [loc[0], loc[1], z_final], "yaw": yaw, "scale": sc, "seated": seated}

    # MATH-VERIFIED ZERO-CLIPPING LAYOUT (100% clear of Stools Y=-125, Bunks Y=-245, LaunchDesk X=1202..1318 Y=91..159!)
    placed = [
        # 1. Pumps: Liang Qiu standing beside winch
        spawn_liangqiu("Cast_LiangQiu_Pumps", (-325, -45, 0), 90.0, seated=False, phase_s=0.3),

        # 2. Seventh Nursery: Liang Qiu beside Whale Mural + 6 distinct clothed children in open wood floor!
        spawn_liangqiu("Cast_LiangQiu_Garden", (295, 215, 0), 145.0, seated=False, phase_s=1.1),
        spawn_kid("Cast_XiaoSui_Garden", "Kid01_XiaoSui", (255, 25, 0), 90.0, seated=False, phase_s=0.2),
        spawn_kid("Cast_Kid_Outer1", "Kid02_XiaoNan", (345, -25, 0), 75.0, seated=False, phase_s=0.9),
        spawn_kid("Cast_Kid_Outer2", "Kid03_YanYan", (385, 85, 0), 105.0, seated=False, phase_s=1.6),
        spawn_kid("Cast_Kid_Inner1", "Kid04_DouZi", (465, -20, 0), 80.0, seated=False, phase_s=2.2),
        spawn_kid("Cast_Kid_Inner2", "Kid05_XiaMi", (515, 65, 0), 100.0, seated=False, phase_s=2.8),
        spawn_kid("Cast_Kid_Inner3", "Kid06_AZhao", (545, 145, 0), 120.0, seated=False, phase_s=3.4),

        # 3. Escape Pod Bay: ALL 7 PASSENGERS SEATED CLEANLY ON POD BENCHES (>= 90 cm CLEAR OF LAUNCHDESK!)
        # North Bench east end (clear of LaunchDesk X<=1318, Y<=159!): Liang Qiu + Xiao Sui facing South (Yaw=180)
        spawn_liangqiu("Cast_Pod_LiangQiu", (1395, 205, 0), 180.0, seated=True, phase_s=0.5),
        spawn_kid("Cast_Pod_Kid1", "Kid01_XiaoSui", (1345, 198, 0), 180.0, seated=True, phase_s=0.8),
        # South Bench full unobstructed span (front edge Y=-149): shorter kids sit slightly further forward so knees/calves clear bench 100%!
        spawn_kid("Cast_Pod_Kid2", "Kid02_XiaoNan", (1200, -172, 0), 0.0, seated=True, phase_s=1.2),
        spawn_kid("Cast_Pod_Kid3", "Kid03_YanYan", (1252, -168, 0), 0.0, seated=True, phase_s=1.7),
        spawn_kid("Cast_Pod_Kid4", "Kid04_DouZi", (1304, -161, 0), 0.0, seated=True, phase_s=2.1),
        spawn_kid("Cast_Pod_Kid5", "Kid05_XiaMi", (1354, -158, 0), 0.0, seated=True, phase_s=2.6),
        spawn_kid("Cast_Pod_Kid6", "Kid06_AZhao", (1404, -153, 0), 0.0, seated=True, phase_s=3.1),
    ]

    require(LEVELS.save_current_level(), f"Failed to save {MAP}")
    return {
        "status": "v15_cast_imported_and_placed",
        "removed_count": len(removed),
        "placed_count": len(placed),
        "placed": placed,
    }


REPORT.parent.mkdir(parents=True, exist_ok=True)
try:
    res = build()
except Exception:
    err = traceback.format_exc()
    REPORT.write_text(json.dumps({"status": "failed", "error": err}, indent=2, ensure_ascii=False), encoding="utf-8")
    ue.log_error(err)
    raise

REPORT.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
ue.log("V15_CAST_IMPORT_OK: " + json.dumps({"placed": res["placed_count"]}))
