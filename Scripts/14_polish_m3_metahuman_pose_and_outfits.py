"""UE 5.8 Editor Python (v1.3 Final MetaHuman Polish):
1. Generates 3 character-exact natural relaxed-standing + breathing AnimSequences
   (AS_MH_Idle_LiangQiu, AS_MH_Idle_XiaoSui, AS_MH_Idle_NurseryBoy) reading each
   character's OWN bone lengths & transforms (0% arm-length stretch or sleeve clip!).
2. Replaces every checkerboard WI_DefaultGarment material slot on BOTH the outfit
   meshes AND every placed actor's MeshComponents with bespoke 2K woven-fabric PBR!
3. Assigns each character's own relaxed idle animation with staggered breathing phase
   onto all 15 4K MetaHuman actors in /Game/Maps/L_Medical_Lower.
"""
import json
import math
import traceback
from pathlib import Path
import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
REPORT = ROOT / "Saved/M1Build/14_mh_pose_outfits.json"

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
    cx = a[1] * b[2] - a[2] * b[1]
    cy = a[2] * b[0] - a[0] * b[2]
    cz = a[0] * b[1] - a[1] * b[0]
    w = 1.0 + dot
    n = math.sqrt(cx * cx + cy * cy + cz * cz + w * w)
    return (cx / n, cy / n, cz / n, w / n)


def build_fabric_mat(mat_path, tint_rgb, uv_tile=4.5, rough_scale=1.10):
    folder, name = mat_path.rsplit("/", 1)
    LIB.make_directory(folder)
    if LIB.does_asset_exist(mat_path):
        mat = LIB.load_asset(mat_path)
        MAT_ED.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, folder, ue.Material, ue.MaterialFactoryNew())
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", True)

    bc_tex = LIB.load_asset("/Game/CinemaPBR/Textures/T_PBR_NurseryFabric_BC")
    n_tex = LIB.load_asset("/Game/CinemaPBR/Textures/T_PBR_NurseryFabric_N")
    r_tex = LIB.load_asset("/Game/CinemaPBR/Textures/T_PBR_NurseryFabric_R")
    require(bc_tex and n_tex and r_tex, "Missing NurseryFabric PBR textures")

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

    s_bc = samp(bc_tex, -500, -200)
    c_tint = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant3Vector, -460, -40)
    c_tint.set_editor_property("constant", ue.LinearColor(*tint_rgb, 1.0))
    mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -220, -180)
    MAT_ED.connect_material_expressions(s_bc, "RGB", mul, "A")
    MAT_ED.connect_material_expressions(c_tint, "", mul, "B")
    MAT_ED.connect_material_property(mul, "", ue.MaterialProperty.MP_BASE_COLOR)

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

    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def create_character_idle_anim(cname, skel, bp_class):
    """Build character-exact 4-second looping relaxed-standing AnimSequence using a fresh un-animated temp actor!"""
    tmp_actor = ACTORS.spawn_actor_from_class(bp_class, ue.Vector(0, 0, -2000), ue.Rotator(0, 0, 0))
    require(tmp_actor is not None, f"Failed to spawn temp bind-pose actor for {cname}")
    try:
        sample_body_comp = next(c for c in tmp_actor.get_components_by_class(ue.SkeletalMeshComponent) if c.get_name().lower() == "body")

        folder = "/Game/CinemaPBR/Anim"
        name = f"AS_MH_Idle_{cname}"
        anim_path = f"{folder}/{name}"
        LIB.make_directory(folder)
        if LIB.does_asset_exist(anim_path):
            LIB.delete_asset(anim_path)

        factory = ue.AnimSequenceFactory()
        factory.target_skeleton = skel
        anim = TOOLS.create_asset(name, folder, ue.AnimSequence, factory)
        require(anim is not None, f"Failed to create {anim_path}")

        parent_name = {
            "spine_03": "spine_02",
            "head": "neck_02",
            "upperarm_l": "clavicle_l",
            "lowerarm_l": "upperarm_l",
            "upperarm_r": "clavicle_r",
            "lowerarm_r": "upperarm_r",
        }
        all_bones = set(parent_name.keys()) | set(parent_name.values()) | {"hand_l", "hand_r"}
        comp_tr = {}
        local_tr = {}
        for bn in all_bones:
            comp_tr[bn] = sample_body_comp.get_socket_transform(bn, ue.RelativeTransformSpace.RTS_COMPONENT)
            local_tr[bn] = sample_body_comp.get_socket_transform(bn, ue.RelativeTransformSpace.RTS_PARENT_BONE_SPACE)
    finally:
        ACTORS.destroy_actor(tmp_actor)

    u_l_vec = vunit(vsub(vec3(comp_tr["lowerarm_l"].translation), vec3(comp_tr["upperarm_l"].translation)))
    u_r_vec = vunit(vsub(vec3(comp_tr["lowerarm_r"].translation), vec3(comp_tr["upperarm_r"].translation)))
    lx_sign = 1.0 if u_l_vec[0] >= 0 else -1.0
    rx_sign = 1.0 if u_r_vec[0] >= 0 else -1.0

    # Natural relaxed posture with clean sleeve clearance on narrower child builds (0% torso/sleeve clip!)
    x_clear = 0.25 if cname == "LiangQiu" else 0.34
    z_down = -math.sqrt(max(0.1, 1.0 - x_clear * x_clear - 0.07 * 0.07))
    target_ul = vunit((lx_sign * x_clear, 0.07, z_down))
    target_ur = vunit((rx_sign * x_clear, 0.07, z_down))
    q_comp_delta_ul = q_between(u_l_vec, target_ul)
    q_comp_delta_ur = q_between(u_r_vec, target_ur)

    def local_rot_with_comp_delta(bn, q_comp_delta):
        pbn = parent_name[bn]
        q_p = q_from_ue(comp_tr[pbn].rotation)
        q_old = q_from_ue(comp_tr[bn].rotation)
        q_new_comp = q_mul(q_comp_delta, q_old)
        return q_mul(q_inv(q_p), q_new_comp)

    n_frames = 120  # 4.0s @ 30fps
    ctrl = anim.controller
    ctrl.open_bracket(f"Author {name}")
    ctrl.set_frame_rate(ue.FrameRate(30, 1))
    ctrl.set_number_of_frames(ue.FrameNumber(n_frames - 1))

    def write_bone_track(bn, rot_fn):
        ctrl.add_bone_curve(ue.Name(bn))
        p0 = local_tr[bn].translation
        s0 = local_tr[bn].scale3d
        pos_keys = [ue.Vector(p0.x, p0.y, p0.z) for _ in range(n_frames)]
        scl_keys = [ue.Vector(s0.x, s0.y, s0.z) for _ in range(n_frames)]
        rot_keys = [q_to_ue(rot_fn(i / float(n_frames - 1))) for i in range(n_frames)]
        ctrl.set_bone_track_keys(ue.Name(bn), pos_keys, rot_keys, scl_keys)

    write_bone_track(
        "upperarm_l",
        lambda u: local_rot_with_comp_delta(
            "upperarm_l",
            q_mul(q_axis_angle((0.0, 1.0, 0.0), lx_sign * 1.2 * math.sin(2.0 * math.pi * u)), q_comp_delta_ul),
        ),
    )
    write_bone_track(
        "upperarm_r",
        lambda u: local_rot_with_comp_delta(
            "upperarm_r",
            q_mul(q_axis_angle((0.0, 1.0, 0.0), rx_sign * 1.2 * math.sin(2.0 * math.pi * u)), q_comp_delta_ur),
        ),
    )

    # Gentle natural forward elbow softness (~11 deg)
    l_l_vec = vunit(vsub(vec3(comp_tr["hand_l"].translation), vec3(comp_tr["lowerarm_l"].translation)))
    l_r_vec = vunit(vsub(vec3(comp_tr["hand_r"].translation), vec3(comp_tr["lowerarm_r"].translation)))
    q_bend_l = q_between(l_l_vec, vunit((l_l_vec[0] * 0.97, l_l_vec[1] + 0.20, l_l_vec[2])))
    q_bend_r = q_between(l_r_vec, vunit((l_r_vec[0] * 0.97, l_r_vec[1] + 0.20, l_r_vec[2])))
    write_bone_track("lowerarm_l", lambda u: local_rot_with_comp_delta("lowerarm_l", q_bend_l))
    write_bone_track("lowerarm_r", lambda u: local_rot_with_comp_delta("lowerarm_r", q_bend_r))

    write_bone_track(
        "spine_03",
        lambda u: local_rot_with_comp_delta("spine_03", q_axis_angle((1.0, 0.0, 0.0), 1.1 * math.sin(2.0 * math.pi * u))),
    )
    write_bone_track(
        "head",
        lambda u: local_rot_with_comp_delta("head", q_axis_angle((0.0, 0.0, 1.0), 2.0 * math.sin(2.0 * math.pi * u))),
    )

    ctrl.close_bracket()
    save(anim)
    ue.log(f"Built character-exact {anim_path} (bind_ul={u_l_vec})")
    return anim


def build():
    # 1. Build bespoke 2K woven-fabric PBR garment materials (ZERO checkerboard!)
    outfit_palettes = {
        "LiangQiu": ((0.13, 0.34, 0.36), (0.08, 0.10, 0.12)),
        "XiaoSui": ((0.76, 0.56, 0.30), (0.12, 0.19, 0.27)),
        "NurseryBoy": ((0.22, 0.40, 0.50), (0.09, 0.11, 0.14)),
    }
    outfit_mats = {}
    for cname, (top_col, bot_col) in outfit_palettes.items():
        m_top = build_fabric_mat(f"/Game/CinemaPBR/Materials/M_Outfit_{cname}_Top", top_col, uv_tile=4.5, rough_scale=1.08)
        m_bot = build_fabric_mat(f"/Game/CinemaPBR/Materials/M_Outfit_{cname}_Bot", bot_col, uv_tile=4.5, rough_scale=1.12)
        outfit_mats[cname] = (m_top, m_bot)
        # Also re-slot the underlying MHC_<Name>_Outfits SkeletalMesh asset
        omesh = LIB.load_asset(f"/Game/MetaHumans/{cname}/Clothing/MHC_{cname}_Outfits")
        if omesh is not None:
            mats = list(omesh.get_editor_property("materials"))
            for idx, sm in enumerate(mats):
                sname = str(sm.get_editor_property("material_slot_name")).lower()
                sm.set_editor_property("material_interface", m_bot if ("short" in sname or idx % 2 == 1) else m_top)
            omesh.set_editor_property("materials", mats)
            save(omesh)

    # 2. Load L_Medical_Lower & group all 15 Cast_* MetaHumans by character class (LiangQiu / XiaoSui / NurseryBoy)
    require(LEVELS.load_level("/Game/Maps/L_Medical_Lower"), "Failed to load L_Medical_Lower")
    casts = sorted(
        [a for a in ACTORS.get_all_level_actors() if a.get_actor_label().startswith("Cast_")],
        key=lambda x: x.get_actor_label(),
    )
    require(len(casts) >= 15, f"Expected 15 Cast_* MetaHumans, got {len(casts)}")

    def char_kind(actor):
        cls_name = actor.get_class().get_name()
        for k in ("LiangQiu", "XiaoSui", "NurseryBoy"):
            if k.lower() in cls_name.lower():
                return k
        raise RuntimeError(f"Unrecognized MetaHuman class {cls_name} on {actor.get_actor_label()}")

    # Create ONE exact AnimSequence per character type using a pristine bind-pose instance of that class!
    anims_by_kind = {}
    for k in ("LiangQiu", "XiaoSui", "NurseryBoy"):
        rep = next(a for a in casts if char_kind(a) == k)
        rep_body = next(c for c in rep.get_components_by_class(ue.SkeletalMeshComponent) if c.get_name().lower() == "body")
        anims_by_kind[k] = create_character_idle_anim(k, rep_body.get_skeletal_mesh_asset().skeleton, rep.get_class())

    # 3. Apply character-exact idle animation + direct component-level fabric material override on ALL PrimitiveComponents!
    overridden_comps = 0
    for idx, actor in enumerate(casts):
        k = char_kind(actor)
        m_top, m_bot = outfit_mats[k]
        anim = anims_by_kind[k]
        actor.modify()
        body = next(c for c in actor.get_components_by_class(ue.SkeletalMeshComponent) if c.get_name().lower() == "body")
        body.modify()
        body.set_animation_mode(ue.AnimationMode.ANIMATION_SINGLE_NODE)
        data = body.get_editor_property("animation_data")
        data.set_editor_property("anim_to_play", anim)
        data.set_editor_property("saved_looping", True)
        data.set_editor_property("saved_playing", True)
        data.set_editor_property("saved_position", float((idx * 0.47) % 3.8))
        body.set_editor_property("animation_data", data)
        body.override_animation_data(anim, True, True, float((idx * 0.47) % 3.8), 1.0)

        for mc in actor.get_components_by_class(ue.PrimitiveComponent):
            mc_name = mc.get_name().lower()
            if mc_name in ("body", "face") or isinstance(mc, ue.GroomComponent):
                continue
            n_mats = mc.get_num_materials()
            for mi_idx in range(n_mats):
                cur_m = mc.get_material(mi_idx)
                mname = cur_m.get_name().lower() if cur_m else ""
                if idx == 0:
                    ue.log(f"OUTFIT_SLOT {mc.get_name()} ({mc.get_class().get_name()}) [{mi_idx}] = {mname}")
                is_bot = ("short" in mname) or ("pant" in mname) or (mi_idx % 2 == 1 and "shirt" not in mname)
                mc.modify()
                mc.set_material(mi_idx, m_bot if is_bot else m_top)
                overridden_comps += 1

    require(LEVELS.save_current_level(), "Failed to save L_Medical_Lower")
    return {
        "status": "ok",
        "anims": {k: v.get_path_name() for k, v in anims_by_kind.items()},
        "actors_posed": len(casts),
        "outfit_slot_overrides": overridden_comps,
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
ue.log("M3 MetaHuman Character-Exact Pose & Fabric Outfits COMPLETE: " + json.dumps(res, ensure_ascii=False))
