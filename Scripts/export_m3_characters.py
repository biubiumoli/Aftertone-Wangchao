"""Export & East-Asian-retexture M3 cast (Liang Qiu, Xiao Sui, and nursery children) from Rescue crew.blend.

Run via:
  ./Scripts/blender_local.sh -b \
    "<PROTO_REPO>/art/Rescue crew.blend" \
    --python ./Scripts/export_m3_characters.py
"""
import os
from pathlib import Path
import json
from pathlib import Path
import addon_utils
import bpy
import numpy as np

addon_utils.enable("io_scene_fbx", default_set=True)

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "RawAssets/M3/Characters"
TEX_DIR = OUT_DIR / "Textures"
OUT_DIR.mkdir(parents=True, exist_ok=True)
TEX_DIR.mkdir(parents=True, exist_ok=True)

HERO_MORPHS = [
    "AA_VI_00_Sil", "AA_VI_01_PP", "AA_VI_02_FF", "AA_VI_07_SS",
    "AA_VI_10_aa", "AA_VI_11_E", "AA_VI_12_ih", "AA_VI_13_oh", "AA_VI_14_ou",
    "AK_01_BrowInnerUp", "AK_02_BrowDownLeft", "AK_03_BrowDownRight",
    "AK_09_EyeBlinkLeft", "AK_10_EyeBlinkRight",
    "AK_17_CheekSquintLeft", "AK_18_CheekSquintRight",
    "AK_25_JawOpen", "AK_32_MouthFunnel", "AK_38_MouthPucker",
    "AK_44_MouthSmileLeft", "AK_45_MouthSmileRight",
    "AK_46_MouthFrownLeft", "AK_47_MouthFrownRight",
]

CAST_SPECS = [
    {"scene": "梁秋", "name": "LiangQiu", "hero": True, "hair_darken": True, "damp_teal_knit": True},
    {"scene": "小穗 / 虾米", "name": "XiaoSui", "hero": True, "hair_darken": True, "is_xiaosui": True},
    {"scene": "小南 / 阿照", "name": "Child_M1", "hero": False, "hair_darken": True},
    {"scene": "晏晏", "name": "Child_F2", "hero": False, "hair_darken": True},
    {"scene": "豆子", "name": "Child_M2", "hero": False, "hair_darken": True},
]


def load_image_rgba(img):
    w, h = img.size[0], img.size[1]
    arr = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(arr)
    # Blender stores bottom-to-top; flip vertically for standard top-down (row 0 = top)
    return arr.reshape((h, w, 4))[::-1].copy()


def save_rgba_png(rgba_top_down, out_path):
    h, w, _ = rgba_top_down.shape
    flipped = np.clip(rgba_top_down[::-1], 0.0, 1.0).astype(np.float32)
    tmp = bpy.data.images.new(out_path.stem + "_tmp", width=w, height=h, alpha=True, float_buffer=False)
    tmp.colorspace_settings.name = "sRGB"
    tmp.pixels.foreach_set(flipped.ravel())
    tmp.filepath_raw = str(out_path)
    tmp.file_format = "PNG"
    tmp.save()
    bpy.data.images.remove(tmp)


def box_blur(mask, radius=8, passes=2):
    out = mask.astype(np.float32)
    k = 2 * radius + 1
    for _ in range(passes):
        p = np.pad(out, ((0, 0), (radius, radius)), mode="edge")
        cs = np.cumsum(np.pad(p, ((0, 0), (1, 0))), axis=1)
        out = (cs[:, k:] - cs[:, :-k]) / float(k)
        p = np.pad(out, ((radius, radius), (0, 0)), mode="edge")
        cs = np.cumsum(np.pad(p, ((1, 0), (0, 0))), axis=0)
        out = (cs[k:, :] - cs[:-k, :]) / float(k)
    return np.clip(out, 0.0, 1.0)


def grade_head_east_asian(rgba, spec):
    """Smoothly grade hair to dark black/espresso, iris to deep brown, and skin to warm East Asian tone."""
    out = rgba.copy()
    h, w, _ = out.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u = xx / w
    v = yy / h  # 0 = top, 1 = bottom

    r, g, b = out[:, :, 0], out[:, :, 1], out[:, :, 2]
    luma = 0.299 * r + 0.587 * g + 0.114 * b

    # 1. Eyeball iris (bottom-left UV island centered accurately at u=0.262, v=0.932)
    iris_d = np.hypot((u - 0.262) * w, (v - 0.932) * h)
    # Only grade non-white iris pixels (leave sclera white and pupil black)
    iris_ring = np.clip(1.0 - (iris_d - 0.022 * w) / (0.008 * w), 0.0, 1.0)
    iris_non_sclera = np.clip((0.72 - luma) / 0.16, 0.0, 1.0)
    iris_w = iris_ring * iris_non_sclera * (iris_d > 0.005 * w)
    target_iris = np.stack([
        np.clip(luma * 0.42 + 0.03, 0.02, 0.30),
        np.clip(luma * 0.25 + 0.018, 0.012, 0.18),
        np.clip(luma * 0.15 + 0.012, 0.010, 0.12),
    ], axis=-1)
    out[:, :, :3] = out[:, :, :3] * (1.0 - iris_w[:, :, None]) + target_iris * iris_w[:, :, None]

    # Skin warmth indicator: peach skin has higher (r - b) and smooth pinkish r > g > b
    # Hair strands are yellower/cooler/darker or outside the central face+neck region.
    if spec.get("is_xiaosui"):
        # Female_Child_01: blonde scalp + two pigtails bottom-right + pink scrunchies
        face_r = np.hypot((u - 0.50) / 0.20, (v - 0.35) / 0.18)
        ear_l = np.hypot((u - 0.24) / 0.055, (v - 0.39) / 0.08)
        ear_r = np.hypot((u - 0.76) / 0.055, (v - 0.39) / 0.08)
        neck = (v > 0.43) & (v < 0.70) & (u > 0.05) & (u < 0.95)
        skin_guard = (face_r < 1.05) | (ear_l < 1.10) | (ear_r < 1.10) | neck
        top_hair_raw = (v < 0.44) & (~skin_guard) & (luma > 0.02)
        pigtails_raw = (u > 0.54) & (v > 0.65) & (luma > 0.02)
        scrunchie_raw = pigtails_raw & (((r - g > 0.05) & (r > 0.40) & (b > 0.30)) | ((v > 0.87) & (luma > 0.50)))

        hair_w = box_blur((top_hair_raw | (pigtails_raw & (~scrunchie_raw))).astype(np.float32), radius=10, passes=2)
        hair_w *= (luma > 0.015)
        scrunchie_w = box_blur(scrunchie_raw.astype(np.float32), radius=6, passes=2) * (luma > 0.02)

        dark_hair = np.stack([
            np.clip((luma ** 1.32) * 0.24 + 0.024, 0.015, 0.24),
            np.clip((luma ** 1.38) * 0.20 + 0.020, 0.012, 0.20),
            np.clip((luma ** 1.42) * 0.19 + 0.020, 0.012, 0.19),
        ], axis=-1)
        out[:, :, :3] = out[:, :, :3] * (1.0 - hair_w[:, :, None]) + dark_hair * hair_w[:, :, None]

        tie_col = np.stack([
            np.clip(luma * 0.56, 0.05, 0.50),
            np.clip(luma * 0.24, 0.03, 0.22),
            np.clip(luma * 0.22, 0.03, 0.20),
        ], axis=-1)
        out[:, :, :3] = out[:, :, :3] * (1.0 - scrunchie_w[:, :, None]) + tie_col * scrunchie_w[:, :, None]

    elif spec["name"] == "LiangQiu":
        # Female_Adult_14: protect face, forehead, neck, and right ear smoothly; darken outer bob hair & low bangs
        face_r = np.hypot((u - 0.50) / 0.21, (v - 0.35) / 0.20)
        ear_r = np.hypot((u - 0.765) / 0.045, (v - 0.37) / 0.075)
        neck = (v > 0.43) & (v < 0.72) & (u > 0.04) & (u < 0.96)
        # Also detect warm skin around temples (high saturation peach-pink)
        skin_color = (r > 0.42) & (r - b > 0.16) & (r - g > 0.07) & (v > 0.16) & (v < 0.52) & (u > 0.22) & (u < 0.78)
        skin_guard = (face_r < 1.02) | (ear_r < 1.05) | neck | skin_color
        top_hair_raw = (v < 0.44) & (~skin_guard) & (luma > 0.015)
        low_bangs_raw = (u > 0.58) & (v > 0.78) & (luma > 0.015)
        hair_w = box_blur((top_hair_raw | low_bangs_raw).astype(np.float32), radius=10, passes=2) * (luma > 0.015)

        dark_hair = np.stack([
            np.clip((luma ** 1.22) * 0.25 + 0.022, 0.012, 0.23),
            np.clip((luma ** 1.28) * 0.21 + 0.018, 0.010, 0.20),
            np.clip((luma ** 1.32) * 0.20 + 0.018, 0.010, 0.19),
        ], axis=-1)
        out[:, :, :3] = out[:, :, :3] * (1.0 - hair_w[:, :, None]) + dark_hair * hair_w[:, :, None]

    else:
        face_r = np.hypot((u - 0.50) / 0.22, (v - 0.35) / 0.21)
        neck = (v > 0.43) & (v < 0.72)
        skin_guard = (face_r < 1.05) | neck
        top_hair_raw = (v < 0.44) & (~skin_guard) & (luma > 0.02) & (~((r - b > 0.18) & (luma > 0.45)))
        hair_w = box_blur(top_hair_raw.astype(np.float32), radius=10, passes=2) * (luma > 0.015)
        dark_hair = np.stack([
            np.clip((luma ** 1.25) * 0.26 + 0.02, 0.015, 0.24),
            np.clip((luma ** 1.30) * 0.22 + 0.018, 0.012, 0.21),
            np.clip((luma ** 1.35) * 0.21 + 0.018, 0.012, 0.20),
        ], axis=-1)
        out[:, :, :3] = out[:, :, :3] * (1.0 - hair_w[:, :, None]) + dark_hair * hair_w[:, :, None]

    return out


def grade_body_texture(rgba, spec):
    out = rgba.copy()
    h, w, _ = out.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u = xx / w
    v = yy / h
    r, g, b = out[:, :, 0], out[:, :, 1], out[:, :, 2]

    if spec.get("damp_teal_knit"):
        # Liang Qiu: convert warm-beige knit cardigan into damp deep slate-teal nursery jacket
        # Protect hands (top-left u<0.22, v<0.28 and top-right u>0.78, v<0.28) and jeans (v>0.55 outer)
        hands = ((u < 0.23) | (u > 0.77)) & (v < 0.30)
        jeans = ((u < 0.30) | (u > 0.70)) & (v > 0.54)
        knit = (~hands) & (~jeans) & ((r + g + b) > 0.35)
        luma = 0.299 * r + 0.587 * g + 0.114 * b
        # Slightly darker damp gradient toward lower hem & cuffs
        damp = 0.78 + 0.16 * np.clip(1.0 - v, 0.0, 1.0)
        out[knit, 0] = np.clip(luma[knit] * 0.42 * damp[knit], 0.03, 0.45)
        out[knit, 1] = np.clip(luma[knit] * 0.58 * damp[knit], 0.05, 0.58)
        out[knit, 2] = np.clip(luma[knit] * 0.62 * damp[knit], 0.06, 0.62)
    return out


def grade_hair_card(rgba):
    out = rgba.copy()
    luma = 0.299 * out[:, :, 0] + 0.587 * out[:, :, 1] + 0.114 * out[:, :, 2]
    out[:, :, 0] = np.clip((luma ** 1.25) * 0.22 + 0.02, 0.01, 0.22)
    out[:, :, 1] = np.clip((luma ** 1.30) * 0.19 + 0.018, 0.01, 0.19)
    out[:, :, 2] = np.clip((luma ** 1.35) * 0.18 + 0.018, 0.01, 0.18)
    return out


def duplicate_mesh_object(scene, src_obj, name):
    new_data = src_obj.data.copy()
    new_obj = src_obj.copy()
    new_obj.data = new_data
    new_obj.name = name
    scene.collection.objects.link(new_obj)
    return new_obj


def make_subdivided_hero_mesh(scene, orig_mesh, rig, name):
    """Catmull-Clark Level 1 subdivision preserving Armature skin weights, UVs, and HERO_MORPHS."""
    bpy.ops.object.select_all(action="DESELECT")
    # 1. Create smooth subdivided base mesh (keeps all vertex groups & UVs!)
    base = duplicate_mesh_object(scene, orig_mesh, name + "_Subd")
    bpy.context.view_layer.objects.active = base
    base.select_set(True)
    # Remove armature mod temporarily, clear shape keys, apply Subsurf
    arm_mods = [m for m in base.modifiers if m.type == "ARMATURE"]
    for m in arm_mods:
        base.modifiers.remove(m)
    if base.data.shape_keys:
        base.shape_key_clear()
    sub = base.modifiers.new("Subsurf", "SUBSURF")
    sub.levels = 1
    sub.render_levels = 1
    sub.uv_smooth = "PRESERVE_BOUNDARIES"
    bpy.ops.object.modifier_apply(modifier=sub.name)
    # Smooth shade all polygons
    base.data.polygons.foreach_set("use_smooth", [True] * len(base.data.polygons))
    base.data.update()

    # Add Basis shape key
    base.shape_key_add(name="Basis", from_mix=False)
    n_verts = len(base.data.vertices)
    src_keys = {k.name: k for k in orig_mesh.data.shape_keys.key_blocks} if orig_mesh.data.shape_keys else {}

    # 2. Bake each requested hero morph target through identical Subsurf topology
    baked = []
    for kname in HERO_MORPHS:
        if kname not in src_keys:
            continue
        tmp = duplicate_mesh_object(scene, orig_mesh, "__tmp_morph")
        for m in list(tmp.modifiers):
            tmp.modifiers.remove(m)
        # Bake single shape key into mesh geometry
        for kb in tmp.data.shape_keys.key_blocks:
            kb.value = 1.0 if kb.name == kname else 0.0
        bpy.context.view_layer.objects.active = tmp
        bpy.ops.object.select_all(action="DESELECT")
        tmp.select_set(True)
        # Apply mix to basis by creating a mixed key and clearing
        tmp.shape_key_add(name="__mix", from_mix=True)
        for kb in list(tmp.data.shape_keys.key_blocks):
            if kb.name != "__mix":
                tmp.shape_key_remove(kb)
        tmp.shape_key_remove(tmp.data.shape_keys.key_blocks[0])
        sub_t = tmp.modifiers.new("Subsurf", "SUBSURF")
        sub_t.levels = 1
        sub_t.render_levels = 1
        sub_t.uv_smooth = "PRESERVE_BOUNDARIES"
        bpy.ops.object.modifier_apply(modifier=sub_t.name)
        if len(tmp.data.vertices) == n_verts:
            sk = base.shape_key_add(name=kname, from_mix=False)
            coords = np.empty(n_verts * 3, dtype=np.float32)
            tmp.data.vertices.foreach_get("co", coords)
            sk.data.foreach_set("co", coords)
            baked.append(kname)
        bpy.data.objects.remove(tmp, do_unlink=True)

    # Restore Armature modifier & parent
    base.parent = rig
    base.matrix_parent_inverse = orig_mesh.matrix_parent_inverse.copy()
    am = base.modifiers.new("Armature", "ARMATURE")
    am.object = rig
    return base, baked


def export_character(spec):
    sc = bpy.data.scenes[spec["scene"]]
    bpy.context.window.scene = sc
    model = sc.get("crew_model")
    rig = next(o for o in sc.objects if o.type == "ARMATURE" and o.get("crew_model") == model)
    orig_mesh = next(o for o in sc.objects if o.type == "MESH" and o.get("crew_model") == model)
    rig.hide_set(False)
    orig_mesh.hide_set(False)

    # 1. Extract & East-Asian-grade packed textures
    exported_tex = {}
    for slot in ("head", "body", "normal", "hair", "alt"):
        im = bpy.data.images.get(f"{model} / {slot}")
        if not im or not im.packed_file:
            continue
        rgba = load_image_rgba(im)
        if slot == "head":
            rgba = grade_head_east_asian(rgba, spec)
        elif slot == "body":
            rgba = grade_body_texture(rgba, spec)
        elif slot == "hair":
            rgba = grade_hair_card(rgba)
        out_png = TEX_DIR / f"T_{spec['name']}_{slot.capitalize()}.png"
        save_rgba_png(rgba, out_png)
        exported_tex[slot] = out_png.name

    # 2. Prepare clean export mesh (subdivided + 23 hero morphs for Heroes; smooth-shaded for background kids)
    if spec["hero"]:
        export_mesh, baked_morphs = make_subdivided_hero_mesh(sc, orig_mesh, rig, spec["name"])
    else:
        export_mesh = duplicate_mesh_object(sc, orig_mesh, spec["name"] + "_Mesh")
        export_mesh.data.polygons.foreach_set("use_smooth", [True] * len(export_mesh.data.polygons))
        # Keep blink morphs only for background kids to stay lightweight
        if export_mesh.data.shape_keys:
            keep = {"Basis", "AK_09_EyeBlinkLeft", "AK_10_EyeBlinkRight", "AK_44_MouthSmileLeft", "AK_45_MouthSmileRight"}
            for kb in list(export_mesh.data.shape_keys.key_blocks):
                if kb.name not in keep:
                    export_mesh.shape_key_remove(kb)
        baked_morphs = [k.name for k in export_mesh.data.shape_keys.key_blocks[1:]] if export_mesh.data.shape_keys else []

    # Rename material slots cleanly so UE script maps them deterministically
    for i, mat in enumerate(export_mesh.data.materials):
        surf = mat.get("crew_surface", f"slot{i}")
        new_mat = bpy.data.materials.new(f"M_{spec['name']}_{surf.capitalize()}")
        export_mesh.data.materials[i] = new_mat

    # 3. Export SkeletalMesh + StandIdle animation (single clean action in FBX!)
    stand_act = bpy.data.actions.get(rig.get("crew_stand", ""))
    seat_act = bpy.data.actions.get(rig.get("crew_seat", ""))

    def do_fbx(dst_fbx, action, include_mesh=True):
        if rig.animation_data is None:
            rig.animation_data_create()
        rig.animation_data.action = action
        if action:
            sc.frame_start = int(action.frame_range[0])
            sc.frame_end = int(action.frame_range[1])
            sc.frame_set(sc.frame_start)
        bpy.context.view_layer.update()
        bpy.ops.object.select_all(action="DESELECT")
        rig.select_set(True)
        if include_mesh:
            export_mesh.select_set(True)
        bpy.context.view_layer.objects.active = rig
        bpy.ops.export_scene.fbx(
            filepath=str(dst_fbx),
            use_selection=True,
            object_types={"ARMATURE", "MESH"} if include_mesh else {"ARMATURE"},
            use_mesh_modifiers=False,
            mesh_smooth_type="FACE",
            add_leaf_bones=False,
            primary_bone_axis="Y",
            secondary_bone_axis="X",
            bake_anim=action is not None,
            bake_anim_use_all_bones=True,
            bake_anim_use_nla_strips=False,
            bake_anim_use_all_actions=False,
            bake_anim_force_startend_keying=True,
            bake_anim_step=1.0,
            bake_anim_simplify_factor=0.0,
            path_mode="AUTO",
        )

    sk_path = OUT_DIR / f"SK_{spec['name']}.fbx"
    do_fbx(sk_path, stand_act, include_mesh=True)

    seat_path = OUT_DIR / f"Anim_{spec['name']}_Seat.fbx"
    if seat_act:
        do_fbx(seat_path, seat_act, include_mesh=False)

    verts_out = len(export_mesh.data.vertices)
    bpy.data.objects.remove(export_mesh, do_unlink=True)
    return {
        "name": spec["name"],
        "verts": verts_out,
        "morph_count": len(baked_morphs),
        "textures": exported_tex,
        "sk_fbx": sk_path.name,
        "seat_fbx": seat_path.name if seat_act else None,
    }


results = [export_character(s) for s in CAST_SPECS]
(OUT_DIR / "cast_manifest.json").write_text(json.dumps(results, indent=2, ensure_ascii=False))
print("M3_CAST_EXPORT_OK:", json.dumps(results, ensure_ascii=False))
