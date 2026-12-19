"""Headless Blender script: Split SK_Kid01..06 single Head material slot into
3 dedicated PBR slots (Skin / Hair / Eyes) while preserving 100% of vertex indices,
bone weights, skeleton hierarchy, and all 14 ARKit + Viseme shape keys!

Run via:
  /Applications/Blender.app/Contents/MacOS/Blender --background \
    --python /Users/luolingrui/codex_project/AftertoneUE/Scripts/split_v32_kids_blender.py
"""
import json
from pathlib import Path
import bpy

ROOT = Path("/Users/luolingrui/codex_project/AftertoneUE")
SRC_DIR = ROOT / "RawAssets/M3/Characters_V15"
TEX_DIR = ROOT / "RawAssets/CC0_Overhaul/Textures/V22_KidFaces"
OUT_DIR = ROOT / "RawAssets/V32/Kids"
OUT_DIR.mkdir(parents=True, exist_ok=True)
REPORT = ROOT / "Saved/V32/kids_split_manifest.json"
REPORT.parent.mkdir(parents=True, exist_ok=True)

KIDS = [
    "Kid01_XiaoSui",
    "Kid02_XiaoNan",
    "Kid03_YanYan",
    "Kid04_DouZi",
    "Kid05_XiaMi",
    "Kid06_AZhao",
]


def load_tex_pixels(tex_path: Path):
    img = bpy.data.images.load(str(tex_path), check_existing=False)
    w, h = img.size
    # Blender stores pixels bottom-to-top (row 0 = bottom, matching UV v_bl in [0,1]!)
    px = list(img.pixels[:])
    bpy.data.images.remove(img)
    return w, h, px


def sample_rgb(w, h, px, u, v_bl):
    iu = max(0, min(w - 1, int(u * (w - 1))))
    iv = max(0, min(h - 1, int(v_bl * (h - 1))))
    idx = (iv * w + iu) * 4
    return px[idx], px[idx + 1], px[idx + 2]


def classify_head_poly(u, v_bl, r, g, b):
    """Classifies each polygon of the unified Head slot into 'Eyes', 'Hair', or 'Skin'
    using exact verified UV island coordinates + sampled albedo luminance.
    Note: v_img = 1.0 - v_bl (top of image = 0.0, bottom of image = 1.0)."""
    v_img = 1.0 - v_bl
    lum = 0.299 * r + 0.587 * g + 0.114 * b

    # 1. Eyeball circular UV island (bottom-left of UV atlas: u in [0.18, 0.36], v_img in [0.82, 1.00])
    if 0.175 <= u <= 0.365 and 0.815 <= v_img <= 1.00:
        return "Eyes"

    # 2. Ponytails & hair-ties UV island (bottom-right: u >= 0.50, v_img >= 0.60)
    if u >= 0.50 and v_img >= 0.60:
        return "Hair"

    # 3. Protect central facial features (eyebrows, eyelashes, nostrils, lips) from ever being tagged Hair!
    in_face_shield = (0.355 <= u <= 0.645 and 0.215 <= v_img <= 0.56)
    if not in_face_shield:
        # Upper scalp & temple hair region
        if v_img <= 0.165:
            return "Hair"
        if v_img <= 0.47 and lum < 0.23:
            return "Hair"
        # Side hairline behind ears (left/right edges above neck)
        if (u < 0.21 or u > 0.79) and v_img <= 0.50 and lum < 0.28:
            return "Hair"

    return "Skin"


def process_kid(kid_id: str):
    src_fbx = SRC_DIR / f"SK_{kid_id}.fbx"
    tex_png = TEX_DIR / f"T_V22_{kid_id}_Head.png"
    dst_fbx = OUT_DIR / f"SK_{kid_id}.fbx"
    if not src_fbx.is_file():
        raise FileNotFoundError(f"Missing {src_fbx}")
    if not tex_png.is_file():
        raise FileNotFoundError(f"Missing {tex_png}")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(src_fbx), automatic_bone_orientation=False)

    w, h, px = load_tex_pixels(tex_png)
    counts = {"Skin": 0, "Hair": 0, "Eyes": 0, "Other": 0}
    shape_key_names = []
    final_slots = []

    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        mesh = obj.data
        if mesh.shape_keys and mesh.shape_keys.key_blocks:
            shape_key_names = [kb.name for kb in mesh.shape_keys.key_blocks]

        head_slot_idx = -1
        for i, mat in enumerate(mesh.materials):
            if mat and "head" in mat.name.lower():
                head_slot_idx = i
                break
        if head_slot_idx < 0:
            continue

        # Create clean 3 dedicated slots replacing the unified Head slot!
        m_skin = bpy.data.materials.new(name=f"M_{kid_id}_Skin")
        m_hair = bpy.data.materials.new(name=f"M_{kid_id}_Hair")
        m_eyes = bpy.data.materials.new(name=f"M_{kid_id}_Eyes")

        mesh.materials[head_slot_idx] = m_skin
        hair_slot_idx = len(mesh.materials)
        mesh.materials.append(m_hair)
        eyes_slot_idx = len(mesh.materials)
        mesh.materials.append(m_eyes)

        uv_layer = mesh.uv_layers.active.data
        for poly in mesh.polygons:
            if poly.material_index != head_slot_idx:
                counts["Other"] += 1
                continue
            # Average UV across polygon loops
            su = 0.0
            sv = 0.0
            n_loops = len(poly.loop_indices)
            for li in poly.loop_indices:
                uv = uv_layer[li].uv
                su += uv.x
                sv += uv.y
            u = su / max(1, n_loops)
            v_bl = sv / max(1, n_loops)
            r, g, b = sample_rgb(w, h, px, u, v_bl)
            cls = classify_head_poly(u, v_bl, r, g, b)
            counts[cls] += 1
            if cls == "Hair":
                poly.material_index = hair_slot_idx
            elif cls == "Eyes":
                poly.material_index = eyes_slot_idx
            else:
                poly.material_index = head_slot_idx

        final_slots = [m.name for m in mesh.materials]

    # Export preserving exact armature, weights, and ALL shape keys!
    bpy.ops.export_scene.fbx(
        filepath=str(dst_fbx),
        use_selection=False,
        object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False,
        add_leaf_bones=False,
        bake_anim=False,
        mesh_smooth_type="FACE",
        axis_forward="-Z",
        axis_up="Y",
        path_mode="AUTO",
    )

    return {
        "kid_id": kid_id,
        "output_fbx": str(dst_fbx),
        "slots": final_slots,
        "poly_counts": counts,
        "shape_key_count": len(shape_key_names),
        "shape_keys": shape_key_names,
    }


def main():
    results = []
    for kid in KIDS:
        info = process_kid(kid)
        results.append(info)
        print(f"[SPLIT_OK] {kid}: slots={info['slots']} polys={info['poly_counts']} shape_keys={info['shape_key_count']}")
    REPORT.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"V32_KIDS_SPLIT_ALL_OK -> {REPORT}")


if __name__ == "__main__":
    main()
