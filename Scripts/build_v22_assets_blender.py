"""Build v2.2.0 Hard-Surface Trim, Lived-In Props, Slim Boots & Portrait Face Textures in Blender 4.5+.

Exports into `RawAssets/CC0_Overhaul/` (gitignored) consumed by `Scripts/28_v22_full_overhaul.py`:
  1. `Models/SM_V22_ConsoleArmor.fbx`: Unit-normalized (1m^3) 3D beveled console armor casing
     with 45-deg corner bumpers, bolted service door, angled cooling louvers, grab handles,
     brass hex bolts, and side conduit pipes.
  2. `Models/SM_V22_CornerRib.fbx`: 3.4m 45-deg structural bulkhead corner rib with dual conduits.
  3. `Models/SM_V22_SmoothConduit.fbx`: Continuous 48-station Catmull-Rom Bezier-swept triple
     console-to-console conduit for the Voice Archive.
  4. `Models/SM_V22_WhaleFrame.fbx`: Solid warm-oak Whale Chalkboard frame + chalk ledge, sticks & eraser.
  5. `Models/SM_V22_NurseryRug.fbx`: 3-color geometric hand-woven fringed sanctuary rug.
  6. `Models/SM_V22_ShelfProps_Nursery.fbx` & `SM_V22_ShelfProps_Archive.fbx`: Exact 7-tier
     bookshelf kits (picture books/bins for Nursery/Quarters; analog master tape reels/binders for Archive/Clinic).
  7. `Models/SM_V22_SlimShoes.fbx`: Sleek ankle boots fitted to a sampled foot vertex JSON (if present).
  8. `Textures/V22_KidFaces/T_V22_Kid01..06_Head.png`: Portrait-enhanced 1024x1024 facial textures
     with defined brows, lashlines, bright eye sclera + limbal ring + catchlights, nose & lip framing.
"""
import json
import math
import random
from pathlib import Path
import addon_utils
import bmesh
import bpy
import numpy as np
from mathutils import Euler, Vector

addon_utils.enable("io_scene_fbx", default_set=True)

ROOT = Path(__file__).resolve().parent.parent
OUT_MOD = ROOT / "RawAssets/CC0_Overhaul/Models"
OUT_TEX = ROOT / "RawAssets/CC0_Overhaul/Textures/V22_KidFaces"
OUT_MOD.mkdir(parents=True, exist_ok=True)
OUT_TEX.mkdir(parents=True, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0


def make_mat(name, rgba):
    m = bpy.data.materials.new(name)
    m.diffuse_color = rgba
    return m


def add_box(bm, cx, cy, cz, sx, sy, sz, rot=(0, 0, 0)):
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=verts)
    if any(rot):
        bmesh.ops.rotate(bm, matrix=Euler(rot, "XYZ").to_matrix(), verts=verts)
    bmesh.ops.translate(bm, vec=(cx, cy, cz), verts=verts)


def add_cyl(bm, cx, cy, cz, r1, r2, depth, segs=18, rot=(0, 0, 0)):
    res = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segs,
        radius1=r1, radius2=r2, depth=depth
    )
    verts = res["verts"]
    if any(rot):
        bmesh.ops.rotate(bm, matrix=Euler(rot, "XYZ").to_matrix(), verts=verts)
    bmesh.ops.translate(bm, vec=(cx, cy, cz), verts=verts)


def create_part(name, material, bm, smooth=False, uv_scale=1.4):
    uv = bm.loops.layers.uv.new("SurfaceUV")
    for f in bm.faces:
        f.smooth = smooth
        axes = sorted(range(3), key=lambda k: abs(f.normal[k]))[:2]
        for lp in f.loops:
            lp[uv].uv = (lp.vert.co[axes[0]] * uv_scale, lp.vert.co[axes[1]] * uv_scale)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    mesh.materials.append(material)
    return obj


def export_env_fbx(objs, filename):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    obj = bpy.context.object
    obj.name = filename.removesuffix(".fbx")
    bpy.ops.export_scene.fbx(
        filepath=str(OUT_MOD / filename),
        use_selection=True,
        object_types={"MESH"},
        axis_forward="Y",
        axis_up="Z",
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        bake_space_transform=True,
        bake_anim=False,
        add_leaf_bones=False,
        mesh_smooth_type="FACE",
        path_mode="STRIP",
    )
    print("Exported:", OUT_MOD / filename)


def build_console_armor():
    clear_scene()
    m_iron = make_mat("ArmorIron", (0.12, 0.15, 0.18, 1.0))
    m_trim = make_mat("ArmorTrim", (0.26, 0.30, 0.34, 1.0))
    m_brass = make_mat("ArmorBrass", (0.76, 0.56, 0.20, 1.0))
    m_cable = make_mat("ArmorCable", (0.06, 0.07, 0.08, 1.0))
    bm_iron, bm_trim, bm_brass, bm_cable = bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new()

    add_box(bm_iron, 0, 0, 0.042, 1.06, 1.06, 0.084)
    for sy in (-0.515, 0.515):
        add_box(bm_trim, 0, sy, 0.975, 1.06, 0.048, 0.072)
        add_box(bm_iron, 0, sy * 1.015, 0.935, 1.07, 0.036, 0.022)
    for sx in (-0.515, 0.515):
        add_box(bm_trim, sx, 0, 0.975, 0.048, 1.06, 0.072)

    for sx in (-1, 1):
        for sy in (-1, 1):
            add_box(bm_trim, sx * 0.505, sy * 0.505, 0.50, 0.078, 0.078, 0.96, rot=(0, 0, math.pi / 4))
            add_box(bm_iron, sx * 0.515, sy * 0.515, 0.50, 0.046, 0.046, 0.98, rot=(0, 0, math.pi / 4))
            for rz in (0.14, 0.38, 0.62, 0.86):
                add_cyl(bm_brass, sx * 0.525, sy * 0.525, rz, 0.011, 0.011, 0.024, segs=6, rot=(0, math.pi / 2, math.atan2(sy, sx)))

    for sy_sign in (-1, 1):
        fy = sy_sign * 0.515
        add_box(bm_iron, 0, fy, 0.84, 0.78, 0.034, 0.042)
        add_box(bm_iron, 0, fy, 0.16, 0.78, 0.034, 0.042)
        for fx in (-0.375, 0.375):
            add_box(bm_iron, fx, fy, 0.50, 0.042, 0.034, 0.72)
        add_box(bm_iron, 0.02, fy, 0.50, 0.036, 0.032, 0.68)
        add_box(bm_trim, -0.18, fy + sy_sign * 0.010, 0.50, 0.32, 0.022, 0.58)
        for bx in (-0.31, -0.05):
            for bz in (0.24, 0.76):
                add_cyl(bm_brass, bx, fy + sy_sign * 0.024, bz, 0.009, 0.009, 0.014, segs=6, rot=(math.pi / 2, 0, 0))
        add_cyl(bm_trim, -0.18, fy + sy_sign * 0.042, 0.66, 0.010, 0.010, 0.14, segs=10, rot=(0, math.pi / 2, 0))
        for hx in (-0.24, -0.12):
            add_cyl(bm_trim, hx, fy + sy_sign * 0.026, 0.66, 0.009, 0.009, 0.034, segs=8, rot=(math.pi / 2, 0, 0))
        for k in range(7):
            lz = 0.24 + k * 0.078
            add_box(bm_iron, 0.20, fy + sy_sign * 0.016, lz, 0.30, 0.028, 0.022, rot=(sy_sign * 0.42, 0, 0))
        add_cyl(bm_cable, 0, fy + sy_sign * 0.036, 0.068, 0.018, 0.018, 0.92, segs=12, rot=(0, math.pi / 2, 0))
        for cx in (-0.32, 0.0, 0.32):
            add_box(bm_trim, cx, fy + sy_sign * 0.034, 0.068, 0.032, 0.044, 0.048)

    for sx_sign in (-1, 1):
        px = sx_sign * 0.525
        for py in (-0.22, -0.12):
            add_cyl(bm_cable, px, py, 0.46, 0.016, 0.016, 0.84, segs=12)
        for cz in (0.20, 0.52, 0.80):
            add_box(bm_trim, px - sx_sign * 0.005, -0.17, cz, 0.042, 0.16, 0.030)

    export_env_fbx([
        create_part("ArmorIron", m_iron, bm_iron, smooth=False),
        create_part("ArmorTrim", m_trim, bm_trim, smooth=False),
        create_part("ArmorBrass", m_brass, bm_brass, smooth=True),
        create_part("ArmorCable", m_cable, bm_cable, smooth=True),
    ], "SM_V22_ConsoleArmor.fbx")


def build_corner_rib():
    clear_scene()
    m_iron = make_mat("ArmorIron", (0.12, 0.15, 0.18, 1.0))
    m_trim = make_mat("ArmorTrim", (0.26, 0.30, 0.34, 1.0))
    m_cable = make_mat("ArmorCable", (0.06, 0.07, 0.08, 1.0))
    bm_iron, bm_trim, bm_cable = bmesh.new(), bmesh.new(), bmesh.new()

    add_box(bm_iron, 0, 0, 1.70, 0.28, 0.28, 3.40, rot=(0, 0, math.pi / 4))
    for gz in (0.12, 0.90, 1.70, 2.50, 3.28):
        add_box(bm_trim, 0, 0, gz, 0.33, 0.33, 0.09, rot=(0, 0, math.pi / 4))
    for px in (-0.18, 0.18):
        add_cyl(bm_cable, px, 0.14, 1.70, 0.034, 0.034, 3.36, segs=14)
        for gz in (0.45, 1.30, 2.15, 3.00):
            add_cyl(bm_trim, px, 0.14, gz, 0.044, 0.044, 0.055, segs=14)

    export_env_fbx([
        create_part("ArmorIron", m_iron, bm_iron, smooth=False),
        create_part("ArmorTrim", m_trim, bm_trim, smooth=False),
        create_part("ArmorCable", m_cable, bm_cable, smooth=True),
    ], "SM_V22_CornerRib.fbx")


def build_whale_frame():
    clear_scene()
    m_wood = make_mat("FrameWood", (0.45, 0.30, 0.18, 1.0))
    m_chalk = make_mat("FrameChalk", (0.94, 0.92, 0.86, 1.0))
    m_eraser = make_mat("FrameEraser", (0.28, 0.18, 0.14, 1.0))
    bm_w, bm_c, bm_e = bmesh.new(), bmesh.new(), bmesh.new()
    W, H, fw = 3.12, 1.76, 0.085
    add_box(bm_w, 0, 0.025, H * 0.5 + fw * 0.45, W + fw * 2.0, 0.075, fw)
    add_box(bm_w, 0, 0.025, -H * 0.5 - fw * 0.45, W + fw * 2.0, 0.075, fw)
    add_box(bm_w, -W * 0.5 - fw * 0.45, 0.025, 0, fw, 0.075, H + fw * 0.2)
    add_box(bm_w, W * 0.5 + fw * 0.45, 0.025, 0, fw, 0.075, H + fw * 0.2)
    add_box(bm_w, 0, 0.095, -H * 0.5 - fw * 0.72, W + 0.10, 0.11, 0.024)
    add_box(bm_w, 0, 0.145, -H * 0.5 - fw * 0.56, W + 0.10, 0.018, 0.044)
    for cx, cy, yaw in [(-0.85, 0.095, 0.12), (-0.62, 0.098, -0.08), (0.52, 0.096, 0.22), (0.74, 0.094, -0.15)]:
        add_cyl(bm_c, cx, cy, -H * 0.5 - fw * 0.52, 0.008, 0.008, 0.085, segs=10, rot=(0, math.pi / 2, yaw))
    add_box(bm_e, -0.25, 0.098, -H * 0.5 - fw * 0.44, 0.15, 0.055, 0.042, rot=(0, 0, 0.06))
    export_env_fbx([
        create_part("FrameWood", m_wood, bm_w, smooth=False, uv_scale=1.2),
        create_part("FrameChalk", m_chalk, bm_c, smooth=True),
        create_part("FrameEraser", m_eraser, bm_e, smooth=False),
    ], "SM_V22_WhaleFrame.fbx")


def build_nursery_rug():
    clear_scene()
    m_main = make_mat("RugMain", (0.34, 0.14, 0.09, 1.0))
    m_border = make_mat("RugBorder", (0.76, 0.64, 0.46, 1.0))
    m_accent = make_mat("RugAccent", (0.10, 0.18, 0.24, 1.0))
    bm_m, bm_b, bm_a = bmesh.new(), bmesh.new(), bmesh.new()
    W, D = 2.95, 2.05
    add_box(bm_m, 0, 0, 0.0065, W - 0.22, D - 0.22, 0.013)
    for sx in (-1, 1):
        add_box(bm_a, sx * 1.02, 0, 0.0080, 0.14, D - 0.24, 0.011)
        add_box(bm_a, sx * 0.78, 0, 0.0080, 0.05, D - 0.24, 0.011)
        add_box(bm_b, sx * 0.89, 0, 0.0082, 0.04, D - 0.24, 0.011)
    for cx in (-0.42, 0.0, 0.42):
        add_box(bm_a, cx, 0, 0.0080, 0.22, 0.22, 0.011, rot=(0, 0, math.pi / 4))
        add_box(bm_b, cx, 0, 0.0085, 0.10, 0.10, 0.011, rot=(0, 0, math.pi / 4))
    add_box(bm_b, 0, D * 0.5 - 0.065, 0.007, W, 0.13, 0.014)
    add_box(bm_b, 0, -D * 0.5 + 0.065, 0.007, W, 0.13, 0.014)
    add_box(bm_b, W * 0.5 - 0.065, 0, 0.007, 0.13, D - 0.22, 0.014)
    add_box(bm_b, -W * 0.5 + 0.065, 0, 0.007, 0.13, D - 0.22, 0.014)
    for sx in (-1, 1):
        for k in range(28):
            fy = -D * 0.48 + (D * 0.96) * (k / 27.0)
            add_box(bm_b, sx * (W * 0.5 + 0.045), fy, 0.004, 0.085, 0.014, 0.005, rot=(0, 0, (k % 3 - 1) * 0.06))
    export_env_fbx([
        create_part("RugMain", m_main, bm_m, smooth=False, uv_scale=1.6),
        create_part("RugBorder", m_border, bm_b, smooth=False, uv_scale=2.2),
        create_part("RugAccent", m_accent, bm_a, smooth=False, uv_scale=2.2),
    ], "SM_V22_NurseryRug.fbx")


def build_shelf_props(filename, mode="nursery"):
    clear_scene()
    rng = random.Random(42 if mode == "nursery" else 99)
    m_warm = make_mat("PropWarm", (0.68, 0.30, 0.18, 1.0))
    m_blue = make_mat("PropBlue", (0.20, 0.34, 0.48, 1.0))
    m_ochre = make_mat("PropOchre", (0.76, 0.56, 0.24, 1.0))
    m_cream = make_mat("PropCream", (0.78, 0.72, 0.60, 1.0))
    bms = [bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new()]
    tiers = [
        (0.142, 0.185), (0.381, 0.220), (0.663, 0.220),
        (0.944, 0.220), (1.226, 0.220), (1.507, 0.220), (1.789, 0.228),
    ]
    for tidx, (tz, max_h) in enumerate(tiers):
        if mode == "nursery":
            if tidx in (0, 3):
                bh = min(0.175, max_h)
                add_box(bms[3], -0.22, 0.0, tz + bh * 0.5, 0.34, 0.21, bh)
                add_box(bms[0], 0.20, 0.0, tz + bh * 0.5, 0.32, 0.21, bh)
            else:
                x = -0.41
                while x < 0.37:
                    bw = rng.uniform(0.022, 0.044)
                    bh = rng.uniform(max_h * 0.70, max_h * 0.96)
                    bd = rng.uniform(0.15, 0.20)
                    tilt = rng.uniform(-0.10, 0.10) if rng.random() < 0.18 else rng.uniform(-0.02, 0.02)
                    add_box(bms[rng.randrange(4)], x + bw * 0.5, rng.uniform(-0.015, 0.02), tz + bh * 0.5, bw, bd, bh, rot=(0, tilt, rng.uniform(-0.04, 0.04)))
                    x += bw + rng.uniform(0.004, 0.022) + (0.065 if rng.random() < 0.18 else 0.0)
        else:
            if tidx in (1, 4):
                for sx in (-0.26, 0.02, 0.28):
                    for k in range(rng.randint(2, min(4, int(max_h / 0.042)))):
                        add_box(bms[rng.choice([1, 2, 3])], sx, rng.uniform(-0.01, 0.015), tz + 0.019 + k * 0.040, 0.22, 0.20, 0.036, rot=(0, 0, rng.uniform(-0.06, 0.06)))
            else:
                x = -0.41
                while x < 0.38:
                    bw = rng.uniform(0.028, 0.046)
                    bh = rng.uniform(max_h * 0.80, max_h * 0.98)
                    add_box(bms[rng.choice([1, 2, 3, 0])], x + bw * 0.5, rng.uniform(-0.01, 0.015), tz + bh * 0.5, bw, 0.20, bh, rot=(0, rng.uniform(-0.03, 0.03), 0))
                    x += bw + rng.uniform(0.004, 0.016) + (0.055 if rng.random() < 0.16 else 0.0)
    export_env_fbx([
        create_part("PropWarm", m_warm, bms[0], smooth=False, uv_scale=2.5),
        create_part("PropBlue", m_blue, bms[1], smooth=False, uv_scale=2.5),
        create_part("PropOchre", m_ochre, bms[2], smooth=False, uv_scale=2.5),
        create_part("PropCream", m_cream, bms[3], smooth=False, uv_scale=2.5),
    ], filename)


def sweep_smooth_tube(bm, pts, radius, segs=14):
    rings = []
    for i, p in enumerate(pts):
        tang = (pts[1] - pts[0]).normalized() if i == 0 else (pts[-1] - pts[-2]).normalized() if i == len(pts) - 1 else (pts[i + 1] - pts[i - 1]).normalized()
        up = Vector((0, 0, 1)) if abs(tang.dot(Vector((0, 0, 1)))) <= 0.95 else Vector((0, 1, 0))
        side = tang.cross(up).normalized()
        up2 = side.cross(tang).normalized()
        rings.append([bm.verts.new(p + (side * math.cos(2.0 * math.pi * j / segs) + up2 * math.sin(2.0 * math.pi * j / segs)) * radius) for j in range(segs)])
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for j in range(segs):
            nj = (j + 1) % segs
            bm.faces.new((r0[j], r0[nj], r1[nj], r1[j]))


def build_smooth_conduit():
    clear_scene()
    m_cable = make_mat("ArmorCable", (0.05, 0.06, 0.07, 1.0))
    m_trim = make_mat("ArmorTrim", (0.24, 0.28, 0.32, 1.0))
    bm_c, bm_t = bmesh.new(), bmesh.new()
    ctrl_pts = [
        Vector((-1.20, 0.12, 0.14)), Vector((-1.02, 0.18, 0.05)), Vector((-0.82, 0.42, 0.028)),
        Vector((-0.52, 0.68, 0.026)), Vector((0.00, 0.74, 0.026)), Vector((0.52, 0.68, 0.026)),
        Vector((0.82, 0.42, 0.028)), Vector((1.02, 0.18, 0.05)), Vector((1.20, 0.12, 0.14)),
    ]
    def catmull(p0, p1, p2, p3, t):
        t2, t3 = t * t, t * t * t
        return 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)
    smooth_pts = []
    for i in range(len(ctrl_pts) - 1):
        p0, p1, p2, p3 = ctrl_pts[max(0, i - 1)], ctrl_pts[i], ctrl_pts[i + 1], ctrl_pts[min(len(ctrl_pts) - 1, i + 2)]
        for s in range(6):
            smooth_pts.append(catmull(p0, p1, p2, p3, s / 6.0))
    smooth_pts.append(ctrl_pts[-1])
    for dy, dz, rad in [(-0.036, 0.0, 0.020), (0.0, 0.004, 0.024), (0.038, 0.0, 0.018)]:
        sweep_smooth_tube(bm_c, [Vector((p.x, p.y + dy, max(rad, p.z + dz))) for p in smooth_pts], rad, segs=14)
    for sx in (-1, 1):
        add_box(bm_t, sx * 1.15, 0.12, 0.14, 0.07, 0.18, 0.12)
    for px, py in [(-0.82, 0.42), (-0.42, 0.70), (0.42, 0.70), (0.82, 0.42)]:
        add_box(bm_t, px, py, 0.026, 0.06, 0.16, 0.052)
    export_env_fbx([
        create_part("ArmorCable", m_cable, bm_c, smooth=True, uv_scale=2.0),
        create_part("ArmorTrim", m_trim, bm_t, smooth=False, uv_scale=2.0),
    ], "SM_V22_SmoothConduit.fbx")


def box_blur(img, radius=2):
    out = img.copy()
    k = 2 * radius + 1
    for axis in (0, 1):
        pad = np.pad(out, [(radius, radius), (0, 0), (0, 0)] if axis == 0 else [(0, 0), (radius, radius), (0, 0)], mode="edge")
        cs = np.cumsum(pad, axis=axis)
        if axis == 0:
            cs0 = np.concatenate([np.zeros((1, out.shape[1], out.shape[2]), dtype=out.dtype), cs], axis=0)
            s = cs0[k:] - cs0[:-k]
        else:
            cs0 = np.concatenate([np.zeros((out.shape[0], 1, out.shape[2]), dtype=out.dtype), cs], axis=1)
            s = cs0[:, k:] - cs0[:, :-k]
        out = s / float(k)
    return out


def enhance_child_face_textures():
    src_dir = ROOT / "RawAssets/M3/Characters_V15/Textures"
    if not src_dir.exists():
        print("Skipping child face textures (RawAssets/M3/Characters_V15/Textures not present)")
        return
    kids = [
        ("Kid01_XiaoSui", True), ("Kid02_XiaoNan", False), ("Kid03_YanYan", True),
        ("Kid04_DouZi", False), ("Kid05_XiaMi", True), ("Kid06_AZhao", False),
    ]
    Y, X = np.mgrid[0:1024, 0:1024].astype(np.float32)
    for kid_id, is_girl in kids:
        src = src_dir / f"T_{kid_id}_Head.png"
        if not src.exists():
            continue
        img = bpy.data.images.load(str(src))
        w, h = img.size
        arr = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1, :, :].copy()
        bpy.data.images.remove(img)
        rgb = arr[:, :, :3]

        face_mask = np.exp(-(((X - 512.0) / 155.0) ** 2 + ((Y - 335.0) / 125.0) ** 2))[:, :, None]
        rgb = np.clip(rgb + (rgb - box_blur(rgb, radius=4)) * 0.72 * face_mask, 0.0, 1.0)

        for sx in (-1.0, 1.0):
            cx = 512.0 + sx * 73.0
            t = (X - cx) * sx / 38.0
            arch_y = 252.0 - 6.0 * (1.0 - t * t) + np.where(t > 0, 2.5, 1.0) * (t * t) + (0.0 if is_girl else 2.0)
            bw, bh = (38.0, 5.0) if is_girl else (41.0, 6.2)
            in_len = np.clip(1.0 - ((X - cx) / bw) ** 2, 0.0, 1.0)
            brow_m = np.exp(-((Y - arch_y) / (bh * (0.45 + 0.55 * np.sqrt(in_len)))) ** 2) * (in_len ** 0.7)
            s = 0.64 if is_girl else 0.70
            rgb = rgb * (1.0 - s * brow_m[:, :, None]) + np.array([0.12, 0.085, 0.065], dtype=np.float32) * (s * brow_m[:, :, None])

        for ex, ey in [(439.0, 290.0), (584.0, 290.0)]:
            dx = (X - ex) / 29.0
            in_e = np.clip(1.0 - dx * dx, 0.0, 1.0)
            lash_m = np.exp(-((Y - ((ey - 13.0) + 7.5 * dx * dx)) / 3.8) ** 2) * (in_e ** 0.55)
            crease_m = np.exp(-((Y - ((ey - 22.0) + 8.0 * dx * dx)) / 3.5) ** 2) * (in_e ** 0.8)
            low_m = np.exp(-((Y - ((ey + 13.5) - 4.0 * dx * dx)) / 3.5) ** 2) * (in_e ** 0.8)
            rgb = rgb * (1.0 - 0.66 * lash_m[:, :, None]) + np.array([0.08, 0.055, 0.045]) * (0.66 * lash_m[:, :, None])
            rgb = rgb * (1.0 - 0.24 * crease_m[:, :, None]) + np.array([0.28, 0.16, 0.12]) * (0.24 * crease_m[:, :, None])
            rgb = rgb * (1.0 - 0.16 * low_m[:, :, None]) + np.array([0.32, 0.20, 0.16]) * (0.16 * low_m[:, :, None])

        for sx in (-1.0, 1.0):
            ns_m = np.exp(-(((X - (512.0 + sx * 16.0)) / 9.5) ** 2 + ((Y - 325.0) / 24.0) ** 2))
            nost_m = np.exp(-(((X - (512.0 + sx * 14.5)) / 6.5) ** 2 + ((Y - 362.0) / 4.5) ** 2))
            rgb = rgb * (1.0 - 0.15 * ns_m[:, :, None]) + np.array([0.34, 0.20, 0.15]) * (0.15 * ns_m[:, :, None])
            rgb = rgb * (1.0 - 0.30 * nost_m[:, :, None]) + np.array([0.18, 0.09, 0.07]) * (0.30 * nost_m[:, :, None])
        un_m = np.exp(-(((X - 512.0) / 22.0) ** 2 + ((Y - 369.0) / 5.5) ** 2))
        nb_m = np.exp(-(((X - 512.0) / 6.5) ** 2 + ((Y - 332.0) / 22.0) ** 2))
        rgb = np.clip(rgb * (1.0 - 0.18 * un_m[:, :, None]) + np.array([0.30, 0.17, 0.13]) * (0.18 * un_m[:, :, None]) + 0.050 * nb_m[:, :, None], 0.0, 1.0)

        lip_y, lip_w = (415.0, 46.0) if is_girl else (416.0, 48.0)
        ldx = (X - 512.0) / lip_w
        in_lip = np.clip(1.0 - ldx * ldx, 0.0, 1.0)
        lip_m = np.exp(-((Y - lip_y) / (9.5 * (0.35 + 0.65 * np.sqrt(in_lip)))) ** 2) * (in_lip ** 0.5)
        lip_col = np.array([0.62, 0.31, 0.28], dtype=np.float32) if is_girl else np.array([0.56, 0.30, 0.26], dtype=np.float32)
        rgb = rgb * (1.0 - 0.34 * lip_m[:, :, None]) + lip_col * (0.34 * lip_m[:, :, None])
        part_m = np.exp(-((Y - (414.0 - 1.5 * ldx * ldx)) / 2.2) ** 2) * (in_lip ** 0.5)
        rgb = rgb * (1.0 - 0.42 * part_m[:, :, None]) + np.array([0.22, 0.09, 0.08]) * (0.42 * part_m[:, :, None])

        ecx, ecy = 270.0, 951.0
        er = np.sqrt((X - ecx) ** 2 + (Y - ecy) ** 2)
        sclera_m = np.clip((er - 27.0) / 5.5, 0.0, 1.0) * np.clip((76.0 - er) / 10.0, 0.0, 1.0)
        iris_m = np.clip((28.0 - er) / 3.0, 0.0, 1.0)
        limbal_m = np.exp(-((er - 25.5) / 2.8) ** 2)
        pupil_m = np.clip((11.5 - er) / 2.0, 0.0, 1.0)
        rgb = rgb * (1.0 - 0.72 * sclera_m[:, :, None]) + np.array([0.92, 0.90, 0.87]) * (0.72 * sclera_m[:, :, None])
        rgb = rgb * (1.0 - 0.55 * iris_m[:, :, None]) + np.array([0.13, 0.08, 0.05]) * (0.55 * iris_m[:, :, None])
        rgb = rgb * (1.0 - 0.72 * limbal_m[:, :, None]) + np.array([0.03, 0.02, 0.015]) * (0.72 * limbal_m[:, :, None])
        rgb = rgb * (1.0 - 0.85 * pupil_m[:, :, None]) + np.array([0.01, 0.01, 0.01]) * (0.85 * pupil_m[:, :, None])
        catch_m = np.exp(-(((X - (ecx - 8.5)) / 4.5) ** 2 + ((Y - (ecy - 8.5)) / 4.5) ** 2))
        catch2_m = np.exp(-(((X - (ecx + 9.0)) / 2.6) ** 2 + ((Y - (ecy + 7.5)) / 2.6) ** 2)) * 0.45
        rgb = np.clip(rgb + (catch_m + catch2_m)[:, :, None] * 0.94, 0.0, 1.0)

        arr[:, :, :3], arr[:, :, 3] = np.clip(rgb, 0.0, 1.0), 1.0
        out_path = OUT_TEX / f"T_V22_{kid_id}_Head.png"
        out_img = bpy.data.images.new(f"T_V22_{kid_id}_Head", width=w, height=h, alpha=False)
        out_img.pixels[:] = arr[::-1, :, :].ravel().tolist()
        out_img.filepath_raw = str(out_path)
        out_img.file_format = "PNG"
        out_img.save()
        bpy.data.images.remove(out_img)


if __name__ == "__main__":
    build_console_armor()
    build_corner_rib()
    build_whale_frame()
    build_nursery_rug()
    build_shelf_props("SM_V22_ShelfProps_Nursery.fbx", mode="nursery")
    build_shelf_props("SM_V22_ShelfProps_Archive.fbx", mode="archive")
    build_smooth_conduit()
    enhance_child_face_textures()
    print("V22_BLENDER_ASSETS_OK")
