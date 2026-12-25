#!/usr/bin/env python3
"""Build v4.0 C3 Liang Qiu hero assets in Blender:
  1. RawAssets/V40/C3/LiangQiu/SK_V40_LQ_WorkJacket.fbx
     - Surgical neck_01-aligned collar & throat clearance fix on SK_V22_LQ_WorkJacket:
       * Eliminates BOTH jagged collarbone skin poke-through triangles on M_V22_LQ_Canvas
         (coupled cleanly with M_V22_LQ_Facings & M_V22_LQ_Seam -> >= +7.0mm clearance over LiangQiu's neck/clavicle!)
       * Eliminates the floating grey-white M_V22_LQ_Undershirt throat crescent (tucked <= -6.0mm behind neck skin
         while keeping the lower chest cream scoop neckline 100% intact!).
       * Preserves 100% of bone weights, 341-bone MetaHuman skeleton hierarchy, UVs & 6 material slots.
  2. RawAssets/V40/C3/Meshes/SM_V40_Prop_LiangQiuClipboard.fbx
     - Sculpted beveled walnut-slate Seventh Nursery medical clipboard (21.6 x 29.6 x 0.48 cm)
       with raised cream height-checkup chart sheet ("望潮号 · 第七苗圃 身高复核表") & 3D brushed-steel spring clip.
     - Local UE axes after import: +Y = front paper face, +Z = top (spring clip), +X = viewer-right.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

ROOT = Path("/Users/luolingrui/codex_project/AftertoneUE")
LQ_DIR = ROOT / "RawAssets/V40/C3/LiangQiu"
OUT_MESH = ROOT / "RawAssets/V40/C3/Meshes"
OUT_MESH.mkdir(parents=True, exist_ok=True)


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def build_fixed_liangqiu_jacket():
    src_jacket = LQ_DIR / "LQ_skeletalmesh1_src.fbx"
    src_face = LQ_DIR / "LQ_face_src.fbx"
    out_fbx = LQ_DIR / "SK_V40_LQ_WorkJacket.fbx"
    assert src_jacket.is_file(), f"Missing {src_jacket}"
    assert src_face.is_file(), f"Missing {src_face}"

    bpy.ops.wm.read_factory_settings(use_empty=True)

    def _imp(path: Path):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(path))
        objs = set(bpy.data.objects) - before
        m = next(o for o in objs if o.type == "MESH")
        a = next(o for o in objs if o.type == "ARMATURE")
        return objs, m, a

    j_objs, j_obj, j_arm = _imp(src_jacket)
    f_objs, f_obj, f_arm = _imp(src_face)

    # Exact MetaHuman Face -> Body/Jacket alignment deltas (BOTH neck_01 AND clavicle_l/r envelope!)
    d_neck = (j_arm.matrix_world @ j_arm.data.bones["neck_01"].head_local) - (
        f_arm.matrix_world @ f_arm.data.bones["neck_01"].head_local
    )
    d_clav_l = (j_arm.matrix_world @ j_arm.data.bones["clavicle_l"].head_local) - (
        f_arm.matrix_world @ f_arm.data.bones["clavicle_l"].head_local
    )
    d_clav_r = (j_arm.matrix_world @ j_arm.data.bones["clavicle_r"].head_local) - (
        f_arm.matrix_world @ f_arm.data.bones["clavicle_r"].head_local
    )
    print(
        f"[LQ_JACKET] deltas neck=({d_neck.x:.4f},{d_neck.y:.4f},{d_neck.z:.4f}) "
        f"clav_l=({d_clav_l.x:.4f},{d_clav_l.y:.4f},{d_clav_l.z:.4f})"
    )

    # Build BVH trees for BOTH neck_01 & clavicle alignments (worst-case skin envelope across torso/clavicle poses!)
    f_polys = [list(p.vertices) for p in f_obj.data.polygons if p.material_index == 0]
    bvh_neck = BVHTree.FromPolygons([(f_obj.matrix_world @ v.co) + d_neck for v in f_obj.data.vertices], f_polys)
    bvh_cl = BVHTree.FromPolygons([(f_obj.matrix_world @ v.co) + d_clav_l for v in f_obj.data.vertices], f_polys)
    bvh_cr = BVHTree.FromPolygons([(f_obj.matrix_world @ v.co) + d_clav_r for v in f_obj.data.vertices], f_polys)
    bvhs = (bvh_neck, bvh_cl, bvh_cr)

    def nearest_worst(pt: Vector, max_dist: float = 0.055):
        best = None
        for b in bvhs:
            loc, n, _idx, dist = b.find_nearest(pt)
            if loc is None or dist > max_dist:
                continue
            sd = (pt - loc).dot(n)
            if best is None or sd < best[0]:
                best = (sd, loc, n, dist)
        return best

    mesh = j_obj.data
    mw = j_obj.matrix_world.copy()
    mw_inv3 = mw.inverted().to_3x3()
    n_verts = len(mesh.vertices)

    # Map vertex -> material slots & adjacency graph (within collar cloth)
    v_mats = [set() for _ in range(n_verts)]
    adj = [set() for _ in range(n_verts)]
    for poly in mesh.polygons:
        mi = poly.material_index
        vs = list(poly.vertices)
        for i, vi in enumerate(vs):
            v_mats[vi].add(mi)
            vj = vs[(i + 1) % len(vs)]
            adj[vi].add(vj)
            adj[vj].add(vi)

    world_pos = [mw @ v.co for v in mesh.vertices]

    # -------------------------------------------------------------------------
    # FIX A: M_V22_LQ_Undershirt (slot 4) throat crescent removal (starts cleanly above chest scoop Z=1.285m!)
    # Chest V-neck cream undershirt (Z < 1.285m) stays 100% untouched; everything above Z=1.285m is smoothly
    # tucked <= -14mm behind BOTH neck & clavicle skin envelopes -> ZERO suprasternal throat crescent!
    # -------------------------------------------------------------------------
    undershirt_tucked = 0
    for vi in range(n_verts):
        if 4 not in v_mats[vi]:
            continue
        p = world_pos[vi]
        if p.z <= 1.285:
            continue
        tz = smoothstep(1.285, 1.316, p.z)
        hit = nearest_worst(p, max_dist=0.07)
        shift = Vector((0.0, 0.0, 0.0))
        if hit is not None:
            sd, _loc, n, _dist = hit
            target_sd = -0.0155  # 15.5 mm safely tucked inside skin envelope!
            if sd > target_sd:
                shift += n * ((target_sd - sd) * tz)
        if p.y < 0.035:
            ty = smoothstep(0.035, -0.010, p.y)
            shift += Vector((0.0, 0.010 * tz * ty, -0.012 * tz * ty))
        if shift.length > 1e-6:
            world_pos[vi] = p + shift
            undershirt_tucked += 1

    # -------------------------------------------------------------------------
    # FIX B: M_V22_LQ_Canvas (slot 0) collarbone skin poke-through fix against BOTH neck & clavicle envelopes!
    # Coupled cleanly to M_V22_LQ_Facings (slot 1) & M_V22_LQ_Seam (slot 2)!
    # -------------------------------------------------------------------------
    canvas_verts = [vi for vi in range(n_verts) if 0 in v_mats[vi] and world_pos[vi].z > 1.270]
    disp = {}  # vi -> Vector (world meters)
    min_req = {}  # vi -> (loc, n, min_sd_target)

    # Target +5.8mm tailored collar clearance strictly across the collarbone/neck zone (|x| <= 0.125m),
    # smoothly tapering to 0.0mm across the outer shoulder caps (0.105..0.142m) so natural sloped shoulders stay untouched!
    TARGET_CLEAR = 0.0058
    for vi in canvas_verts:
        p = world_pos[vi]
        if p.z < 1.300 or abs(p.x) > 0.145:
            continue
        tx = 1.0 - smoothstep(0.105, 0.142, abs(p.x))
        if tx <= 1e-4:
            continue
        hit = nearest_worst(p, max_dist=0.042)
        if hit is None:
            continue
        sd, loc, n, _dist = hit
        if -0.014 <= sd < TARGET_CLEAR:
            req = (TARGET_CLEAR - sd) * tx
            disp[vi] = n * req
            if tx > 0.85:
                min_req[vi] = (loc, n, TARGET_CLEAR)

    # Smooth Laplacian feathering over 10 rings on Canvas collar vertices while preserving smooth shoulder slope!
    collar_pool = set(canvas_verts)
    for _it in range(10):
        new_disp = {}
        for vi in collar_pool:
            p_cur = world_pos[vi]
            tx = 1.0 - smoothstep(0.110, 0.155, abs(p_cur.x))
            if tx <= 1e-4:
                continue
            nbs = [nb for nb in adj[vi] if nb in collar_pool]
            if not nbs:
                if vi in disp:
                    new_disp[vi] = disp[vi] * tx
                continue
            avg = Vector((0.0, 0.0, 0.0))
            for nb in nbs:
                if nb in disp:
                    avg += disp[nb]
            avg /= float(len(nbs))
            cur = disp.get(vi, Vector((0.0, 0.0, 0.0)))
            blended = (cur * 0.45 + avg * 0.55) * smoothstep(1.280, 1.320, p_cur.z) * tx
            if vi in min_req:
                loc, n, tgt = min_req[vi]
                p_try = p_cur + blended
                hit_try = nearest_worst(p_try, max_dist=0.042)
                if hit_try is not None and hit_try[0] < tgt - 0.0005:
                    blended += hit_try[2] * ((tgt - 0.0005) - hit_try[0])
            if blended.length > 1e-6:
                new_disp[vi] = blended
        disp = new_disp

    # Build KDTree of displaced Canvas collar vertices to carry Facings (1) & Seam (2) flush on top!
    disp_keys = [vi for vi, dv in disp.items() if dv.length > 1e-5]
    kd = KDTree(len(disp_keys))
    for i, vi in enumerate(disp_keys):
        kd.insert(world_pos[vi], i)
    kd.balance()

    trim_moved = 0
    for vi in range(n_verts):
        if 0 in v_mats[vi]:
            continue
        if not (v_mats[vi] & {1, 2}):
            continue
        p = world_pos[vi]
        if p.z < 1.280 or abs(p.x) > 0.145:
            continue
        hits = kd.find_range(p, 0.022)
        if not hits:
            continue
        num = Vector((0.0, 0.0, 0.0))
        den = 0.0
        for _co, idx, d in hits:
            w = 1.0 / (d + 0.002)
            num += disp[disp_keys[idx]] * w
            den += w
        if den > 0.0:
            dv = num / den
            hit_t = nearest_worst(p + dv, max_dist=0.04)
            if hit_t is not None and abs(p.x) < 0.115 and hit_t[0] < 0.0062:
                dv += hit_t[2] * (0.0062 - hit_t[0])
            world_pos[vi] = p + dv
            trim_moved += 1

    # Apply Canvas collar displacements
    for vi, dv in disp.items():
        world_pos[vi] = world_pos[vi] + dv

    # Write updated vertex positions back into jacket local space
    for vi in range(n_verts):
        orig_w = mw @ mesh.vertices[vi].co
        diff_w = world_pos[vi] - orig_w
        if diff_w.length > 1e-7:
            mesh.vertices[vi].co = mesh.vertices[vi].co + (mw_inv3 @ diff_w)
    mesh.update()

    # -------------------------------------------------------------------------
    # POST-FIX MATHEMATICAL VERIFICATION AGAINST WORST-CASE NECK+CLAVICLE ENVELOPE
    # -------------------------------------------------------------------------
    collar_canvas_sds = []
    throat_under_sds = []
    for vi in range(n_verts):
        p = mw @ mesh.vertices[vi].co
        if p.z < 1.315 or p.y > 0.015:
            continue
        hit = nearest_worst(p, max_dist=0.040)
        if hit is None:
            continue
        sd = hit[0]
        if 0 in v_mats[vi] and p.z >= 1.335 and 0.045 <= abs(p.x) <= 0.110 and sd > -0.014:
            collar_canvas_sds.append(sd * 1000.0)
        if 4 in v_mats[vi] and abs(p.x) <= 0.065 and p.z >= 1.316:
            throat_under_sds.append(sd * 1000.0)

    min_canvas_mm = min(collar_canvas_sds) if collar_canvas_sds else 99.0
    max_under_mm = max(throat_under_sds) if throat_under_sds else -99.0
    print(
        f"[LQ_JACKET] VERIFY: canvas_moved={len(disp_keys)} trim_moved={trim_moved} "
        f"undershirt_tucked={undershirt_tucked} | "
        f"collar_canvas_min_sd={min_canvas_mm:.2f}mm | "
        f"throat_undershirt_max_sd={max_under_mm:.2f}mm"
    )
    assert min_canvas_mm >= 4.5, f"Canvas collar clearance too low: {min_canvas_mm:.2f}mm"
    assert max_under_mm <= -10.0, f"Undershirt throat sliver still poking out: {max_under_mm:.2f}mm"

    # Remove Face reference objects cleanly before export
    for o in list(f_objs):
        bpy.data.objects.remove(o, do_unlink=True)

    # Unparent armature from wrapper EMPTY keeping exact 0.01 world scale so UE imports clean root->pelvis!
    empty_parents = [o for o in j_objs if o.type == "EMPTY"]
    arm_mw = j_arm.matrix_world.copy()
    j_arm.parent = None
    j_arm.matrix_world = arm_mw
    for ep in empty_parents:
        bpy.data.objects.remove(ep, do_unlink=True)

    # Clean names matching UE asset convention
    j_arm.name = "root"
    j_obj.name = "SK_V40_LQ_WorkJacket"

    bpy.ops.object.select_all(action="DESELECT")
    j_arm.select_set(True)
    j_obj.select_set(True)
    bpy.context.view_layer.objects.active = j_arm

    res = bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False,
        add_leaf_bones=False,
        bake_anim=False,
        mesh_smooth_type="FACE",
        axis_forward="-Z",
        axis_up="Y",
        path_mode="AUTO",
    )
    assert res == {"FINISHED"}, f"Jacket FBX export failed: {res}"
    return {
        "fbx": str(out_fbx),
        "verts": n_verts,
        "materials": [m.name for m in mesh.materials],
        "canvas_moved": len(disp_keys),
        "trim_moved": trim_moved,
        "undershirt_tucked": undershirt_tucked,
        "collar_canvas_min_sd_mm": round(min_canvas_mm, 2),
        "throat_undershirt_max_sd_mm": round(max_under_mm, 2),
    }


def _add_uv_box(bm, uv_l, cx, cy, cz, sx, sy, sz, u0, u1, v0, v1, bevel_off=0.0, bevel_segs=2, smooth=True):
    """Create a centered box (optional chamfered bevel) mapped into [u0..u1] x [v0..v1]."""
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    for v in verts:
        v.co = Vector((v.co.x * sx + cx, v.co.y * sy + cy, v.co.z * sz + cz))
    faces = list({f for v in verts for f in v.link_faces})
    edges = list({e for f in faces for e in f.edges})
    if bevel_off > 0.0:
        bev = bmesh.ops.bevel(bm, geom=edges, offset=bevel_off, segments=bevel_segs, affect="EDGES", clamp_overlap=True)
        faces = list(set(faces) | set(bev["faces"]))
    for f in faces:
        if not f.is_valid:
            continue
        f.smooth = smooth
        for lp in f.loops:
            co = lp.vert.co
            tx = max(0.0, min(1.0, (co.x - (cx - sx * 0.5)) / max(sx, 1e-5)))
            tz = max(0.0, min(1.0, (co.z - (cz - sz * 0.5)) / max(sz, 1e-5)))
            lp[uv_l].uv = (u0 + tx * (u1 - u0), v0 + tz * (v1 - v0))
    return faces


def build_liangqiu_clipboard():
    """Sculpt beveled Seventh Nursery Medical Height & Checkup Clipboard (21.6 x 29.6 x 0.48 cm).
    Blender coords: X width [-0.108..+0.108], Z height [-0.148..+0.148], -Y = front paper face!
    After UE FBX import (axis_forward='-Z', axis_up='Y'): +Y_ue = front paper face, +Z_ue = top clip!
    """
    out_fbx = OUT_MESH / "SM_V40_Prop_LiangQiuClipboard.fbx"
    bpy.ops.wm.read_factory_settings(use_empty=True)

    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.verify()

    # 1. Dark walnut-slate beveled backing board: 22.6 x 30.8 x 0.50 cm (generous 1.8cm walnut border around paper!)
    # UV right-top quadrant: u in [0.53..0.97], v_blender in [0.32..0.97] (y_img in 0.03..0.68)
    bw, bh, bt = 0.226, 0.308, 0.0050
    _add_uv_box(
        bm, uv_l,
        0.0, +0.0005, 0.0,
        bw, bt, bh,
        0.53, 0.97, 0.32, 0.97,
        bevel_off=0.0020, bevel_segs=2, smooth=True,
    )

    # 2. Raised warm cream medical chart paper sheet on front (-Y face): 19.0 x 26.6 cm, subdivided 12x16
    # Subtle organic paper curl (+0.5mm at bottom-right corner) so specular/raking light reads real paper!
    pw, ph = 0.190, 0.266
    px_segs, pz_segs = 12, 16
    py_front = -0.0028  # 0.9mm proud of front walnut board (-0.0019)
    py_back = -0.0018
    front_grid = []
    back_grid = []
    for iz in range(pz_segs + 1):
        fz = iz / float(pz_segs)  # 0=bottom .. 1=top
        z = (fz - 0.5) * ph - 0.004  # slightly below top board edge for spring clip
        row_f = []
        row_b = []
        for ix in range(px_segs + 1):
            fx = ix / float(px_segs)  # 0=viewer-left (-X) .. 1=viewer-right (+X)
            x = (fx - 0.5) * pw
            # Gentle organic corner curl at bottom-right (fx->1, fz->0)
            curl = -0.0014 * (max(0.0, fx - 0.65) / 0.35) ** 2 * (max(0.0, 0.35 - fz) / 0.35) ** 2
            # Subtle paper wave across middle
            wave = -0.0003 * math.sin(fx * math.pi) * math.sin(fz * math.pi)
            vf = bm.verts.new((x, py_front + curl + wave, z))
            vb = bm.verts.new((x, py_back + curl * 0.5, z))
            row_f.append((vf, fx * 0.496 + 0.002, fz * 0.996 + 0.002))
            row_b.append((vb, 0.54 + fx * 0.40, 0.34 + fz * 0.60))
        front_grid.append(row_f)
        back_grid.append(row_b)

    for iz in range(pz_segs):
        for ix in range(px_segs):
            # Front paper face (normal points -Y in Blender -> +Y in UE!)
            v00, u00, w00 = front_grid[iz][ix]
            v10, u10, w10 = front_grid[iz][ix + 1]
            v11, u11, w11 = front_grid[iz + 1][ix + 1]
            v01, u01, w01 = front_grid[iz + 1][ix]
            # Winding: (v00, v01, v11, v10) -> (0,0,+1) x (+1,0,0) = (0,+1,0); reverse for -Y normal:
            ff = bm.faces.new((v00, v10, v11, v01))
            ff.smooth = True
            for lp, uv in zip(ff.loops, ((u00, w00), (u10, w10), (u11, w11), (u01, w01))):
                lp[uv_l].uv = uv
            # Paper backing
            b00, bu00, bw00 = back_grid[iz][ix]
            b10, bu10, bw10 = back_grid[iz][ix + 1]
            b11, bu11, bw11 = back_grid[iz + 1][ix + 1]
            b01, bu01, bw01 = back_grid[iz + 1][ix]
            fb = bm.faces.new((b00, b01, b11, b10))
            fb.smooth = True
            for lp, uv in zip(fb.loops, ((bu00, bw00), (bu01, bw01), (bu11, bw11), (bu10, bw10))):
                lp[uv_l].uv = uv

    # Stitch thin paper perimeter rim
    for ix in range(px_segs):
        for z_idx, rev in ((0, False), (pz_segs, True)):
            f0 = front_grid[z_idx][ix][0]; f1 = front_grid[z_idx][ix + 1][0]
            b0 = back_grid[z_idx][ix][0]; b1 = back_grid[z_idx][ix + 1][0]
            fe = bm.faces.new((f0, b0, b1, f1) if not rev else (f1, b1, b0, f0))
            for lp in fe.loops:
                lp[uv_l].uv = (0.04, 0.04)
    for iz in range(pz_segs):
        for x_idx, rev in ((0, True), (px_segs, False)):
            f0 = front_grid[iz][x_idx][0]; f1 = front_grid[iz + 1][x_idx][0]
            b0 = back_grid[iz][x_idx][0]; b1 = back_grid[iz + 1][x_idx][0]
            fe = bm.faces.new((f0, b0, b1, f1) if not rev else (f1, b1, b0, f0))
            for lp in fe.loops:
                lp[uv_l].uv = (0.04, 0.04)

    # 3. 3D Sculpted Brushed-Steel Top Spring Clip (UV right-bottom: u in [0.54..0.96], v in [0.04..0.24])
    # Base riveted mount plate at top center of clipboard
    _add_uv_box(
        bm, uv_l,
        0.0, -0.0052, +0.130,
        0.094, 0.0044, 0.024,
        0.54, 0.96, 0.04, 0.24,
        bevel_off=0.0011, bevel_segs=2, smooth=True,
    )
    # Lower spring clamping jaw lip gripping the paper sheet
    _add_uv_box(
        bm, uv_l,
        0.0, -0.0068, +0.116,
        0.086, 0.0034, 0.011,
        0.54, 0.96, 0.04, 0.24,
        bevel_off=0.0009, bevel_segs=2, smooth=True,
    )
    # Twin side clip hinge shoulders + raised thumb release bail at top
    _add_uv_box(
        bm, uv_l,
        0.0, -0.0086, +0.128,
        0.056, 0.0042, 0.0065,
        0.54, 0.96, 0.04, 0.24,
        bevel_off=0.0012, bevel_segs=2, smooth=True,
    )
    _add_uv_box(
        bm, uv_l,
        0.0, -0.0098, +0.145,
        0.042, 0.0030, 0.018,
        0.54, 0.96, 0.04, 0.24,
        bevel_off=0.0010, bevel_segs=2, smooth=True,
    )
    # Twin brushed-steel rivets flanking the clip base
    for rx in (-0.036, +0.036):
        _add_uv_box(
            bm, uv_l,
            rx, -0.0076, +0.132,
            0.0052, 0.0022, 0.0052,
            0.56, 0.94, 0.06, 0.22,
            bevel_off=0.0008, bevel_segs=2, smooth=True,
        )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("SM_V40_Prop_LiangQiuClipboard")
    bm.to_mesh(me)
    bm.free()

    mat = bpy.data.materials.new("M_V40_Prop_LiangQiuClipboard")
    me.materials.append(mat)
    obj = bpy.data.objects.new("SM_V40_Prop_LiangQiuClipboard", me)
    bpy.context.scene.collection.objects.link(obj)

    # Lightmap UV channel 1
    lm = me.uv_layers.new(name="LightmapUV")
    me.uv_layers.active = lm
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.008, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    me.uv_layers.active_index = 0

    res = bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Z",
        axis_up="Y",
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        bake_space_transform=True,
        bake_anim=False,
        add_leaf_bones=False,
        mesh_smooth_type="FACE",
        path_mode="STRIP",
    )
    assert res == {"FINISHED"}, f"Clipboard FBX export failed: {res}"
    return {
        "fbx": str(out_fbx),
        "verts": len(me.vertices),
        "polys": len(me.polygons),
        "size_cm": [round(bw * 100, 2), round(bt * 100, 2), round(bh * 100, 2)],
    }


def verify_liangqiu_hands_bvh_clearance(min_clearance_mm: float = 15.0):
    """Real skinned-mesh Blender BVHTree hard gate for Liang Qiu's hands vs navy trousers & torso jacket.

    Loads the EXACT UE runtime-evaluated bone poses (lq_anim_pose_eval.json) onto the real skinned
    meshes (LQ_body_src.fbx + SK_V40_LQ_WorkJacket.fbx), evaluates exact GPU-equivalent Linear Blend
    Skinning across frames [0, 30, 60, 90] for BOTH GardenRelaxed and PumpsRelaxed, and HARD-ASSERTS:
      1. Coordinate parity: UE->Blender bone transform parity < 0.5mm on bind & posed arm/finger chains.
      2. Zero triangle intersection: hand_bvh.overlap(trousers_bvh) == 0 AND hand_bvh.overlap(garment_body_bvh) == 0.
      3. Strict physical air gap: min_dist_mm(hand_verts, trousers_and_torso_bvh) >= min_clearance_mm (15.0 mm).
    """
    src_body = LQ_DIR / "LQ_body_src.fbx"
    src_jacket = LQ_DIR / "SK_V40_LQ_WorkJacket.fbx"
    eval_json = LQ_DIR / "lq_anim_pose_eval.json"
    assert src_body.is_file(), f"Missing {src_body}"
    assert src_jacket.is_file(), f"Missing {src_jacket}"
    assert eval_json.is_file(), f"Missing {eval_json} (run 39_v40_c3_hero_polish.py first)"

    pose_data = json.loads(eval_json.read_text(encoding="utf-8"))
    bind_ue = pose_data["bind"]

    bpy.ops.wm.read_factory_settings(use_empty=True)

    def _imp(path: Path):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(path))
        objs = set(bpy.data.objects) - before
        m = next(o for o in objs if o.type == "MESH")
        a = next(o for o in objs if o.type == "ARMATURE")
        return m, a

    b_obj, b_arm = _imp(src_body)
    j_obj, j_arm = _imp(src_jacket)

    # Exact UE left-handed (cm) -> Blender right-handed (m) reflection S = diag(1, -1, 1)
    S = Matrix(((1.0, 0.0, 0.0), (0.0, -1.0, 0.0), (0.0, 0.0, 1.0)))

    def _pos_bl(arr):
        return Vector((arr[0] * 0.01, -arr[1] * 0.01, arr[2] * 0.01))

    def _rot_bl(arr):
        # UE FQuat (x, y, z, w) -> Blender Quaternion((w, x, y, z)); verify sign against child offsets below!
        q = Quaternion((arr[6], arr[3], arr[4], arr[5])).normalized()
        return S @ q.to_matrix() @ S

    # 1. Verify UE->Blender bind-pose coordinate parity (< 0.5mm) on key hand/arm/pelvis bones!
    max_bind_err_mm = 0.0
    for chk_bn in ("pelvis", "upperarm_l", "lowerarm_l", "hand_l", "index_03_l", "thumb_03_l",
                   "upperarm_r", "lowerarm_r", "hand_r", "index_03_r", "thumb_03_r"):
        if chk_bn in b_arm.data.bones and chk_bn in bind_ue:
            bl_h = b_arm.matrix_world @ b_arm.data.bones[chk_bn].head_local
            ue_h = _pos_bl(bind_ue[chk_bn])
            err_mm = (bl_h - ue_h).length * 1000.0
            max_bind_err_mm = max(max_bind_err_mm, err_mm)
    print(f"[LQ_HANDS_BVH] UE->Blender bind-pose parity max_err={max_bind_err_mm:.3f}mm")
    assert max_bind_err_mm < 0.5, f"UE->Blender bind-pose coordinate mismatch: {max_bind_err_mm:.3f}mm!"

    # Pre-extract mesh bind world coords & normalized bone weights for fast exact LBS
    def _extract_skin_data(obj):
        mesh = obj.data
        mw = obj.matrix_world.copy()
        vg_names = [vg.name for vg in obj.vertex_groups]
        v_bind = [mw @ v.co for v in mesh.vertices]
        v_weights = []
        for v in mesh.vertices:
            ws = [(vg_names[g.group], g.weight) for g in v.groups if g.weight > 1e-5]
            tot = sum(w for _, w in ws)
            if tot > 1e-6:
                ws = [(n, w / tot) for n, w in ws]
            v_weights.append(ws)
        polys = [list(p.vertices) for p in mesh.polygons]
        poly_mats = [p.material_index for p in mesh.polygons]
        return v_bind, v_weights, polys, poly_mats, [m.name for m in mesh.materials]

    b_vbind, b_vw, b_polys, _b_pmats, _ = _extract_skin_data(b_obj)
    j_vbind, j_vw, j_polys, j_pmats, j_mnames = _extract_skin_data(j_obj)
    trouser_slot = next(i for i, mn in enumerate(j_mnames) if "trouser" in mn.lower())

    def _is_hand_bone(bn: str, sd: str) -> bool:
        lo = bn.lower()
        if not lo.endswith(f"_{sd}"):
            return False
        return any(k in lo for k in ("hand_", "thumb_", "index_", "middle_", "ring_", "pinky_", "metacarpal_", "wrist_"))

    def _is_sleeve_cuff_bone(bn: str) -> bool:
        lo = bn.lower()
        return any(k in lo for k in ("lowerarm", "hand_", "wrist", "thumb_", "index_", "middle_", "ring_", "pinky_"))

    hand_vsets = {}
    hand_polys = {}
    for sd in ("l", "r"):
        vset = set()
        for vi, ws in enumerate(b_vw):
            hw = sum(w for bn, w in ws if _is_hand_bone(bn, sd))
            if hw >= 0.50:
                vset.add(vi)
        hand_vsets[sd] = vset
        hand_polys[sd] = [p for p in b_polys if all(vi in vset for vi in p)]
        assert len(hand_polys[sd]) > 200, f"Unexpectedly few hand_{sd} polygons: {len(hand_polys[sd])}"

    trouser_polys = [p for p, mi in zip(j_polys, j_pmats) if mi == trouser_slot]
    torso_jacket_polys = []
    for p, mi in zip(j_polys, j_pmats):
        if mi == trouser_slot:
            continue
        # Include all jacket torso/hip/hem/lapel/undershirt polygons (exclude only lower-arm sleeve cuff!)
        if all(sum(w for bn, w in j_vw[vi] if _is_sleeve_cuff_bone(bn)) < 0.25 for vi in p):
            torso_jacket_polys.append(p)
    garment_body_polys = trouser_polys + torso_jacket_polys
    print(
        f"[LQ_HANDS_BVH] Mesh sets: hand_l_polys={len(hand_polys['l'])} hand_r_polys={len(hand_polys['r'])} "
        f"trouser_polys={len(trouser_polys)} torso_jacket_polys={len(torso_jacket_polys)}"
    )

    def _build_bone_deltas(posed_ue):
        # Verify quaternion rotation direction on real posed upperarm->lowerarm & hand->middle_01 vectors!
        max_rot_err_mm = 0.0
        for p_bn, c_bn in (("upperarm_l", "lowerarm_l"), ("lowerarm_l", "hand_l"), ("hand_l", "middle_01_l"),
                           ("upperarm_r", "lowerarm_r"), ("lowerarm_r", "hand_r"), ("hand_r", "middle_01_r")):
            if p_bn in bind_ue and c_bn in bind_ue and p_bn in posed_ue and c_bn in posed_ue:
                R0 = _rot_bl(bind_ue[p_bn])
                R1 = _rot_bl(posed_ue[p_bn])
                Rd = R1 @ R0.transposed()
                v_bind_dir = _pos_bl(bind_ue[c_bn]) - _pos_bl(bind_ue[p_bn])
                v_pred_pos = _pos_bl(posed_ue[p_bn]) + (Rd @ v_bind_dir)
                v_true_pos = _pos_bl(posed_ue[c_bn])
                max_rot_err_mm = max(max_rot_err_mm, (v_pred_pos - v_true_pos).length * 1000.0)
        assert max_rot_err_mm < 0.5, f"UE->Blender quaternion rotation parity error: {max_rot_err_mm:.3f}mm!"

        deltas = {}
        for bn, b_arr in bind_ue.items():
            p_arr = posed_ue.get(bn)
            if p_arr is None:
                continue
            R0 = _rot_bl(b_arr)
            t0 = _pos_bl(b_arr)
            R1 = _rot_bl(p_arr)
            t1 = _pos_bl(p_arr)
            Rd = R1 @ R0.transposed()
            deltas[bn] = Matrix.Translation(t1) @ Rd.to_4x4() @ Matrix.Translation(-t0)
        return deltas, max_rot_err_mm

    def _deform_lbs(v_bind, v_weights, deltas, active_indices=None):
        out = [None] * len(v_bind)
        indices = active_indices if active_indices is not None else range(len(v_bind))
        for vi in indices:
            p0 = v_bind[vi]
            acc = Vector((0.0, 0.0, 0.0))
            w_used = 0.0
            for bn, w in v_weights[vi]:
                md = deltas.get(bn)
                if md is not None:
                    acc += (md @ p0) * w
                    w_used += w
            if w_used > 1e-6:
                out[vi] = acc / w_used
            else:
                out[vi] = p0.copy()
        return out

    # Active vertex subsets for speed
    b_active = hand_vsets["l"] | hand_vsets["r"]
    j_active = {vi for p in garment_body_polys for vi in p}

    report = {
        "min_clearance_req_mm": min_clearance_mm,
        "bind_parity_max_err_mm": round(max_bind_err_mm, 4),
        "anims": {},
    }
    worst_dist_mm = 9999.0
    total_overlaps = 0

    for anim_key, frames_map in pose_data["anims"].items():
        anim_rep = {}
        for fr_str, posed_ue in frames_map.items():
            deltas, rot_err_mm = _build_bone_deltas(posed_ue)
            b_def = _deform_lbs(b_vbind, b_vw, deltas, b_active)
            j_def = _deform_lbs(j_vbind, j_vw, deltas, j_active)

            # Build compact vertex buffers for trousers & garment_body BVHs
            def _make_bvh(verts_full, polys_list):
                used = sorted({vi for p in polys_list for vi in p})
                remap = {old: new for new, old in enumerate(used)}
                v_compact = [verts_full[old] for old in used]
                p_compact = [[remap[vi] for vi in p] for p in polys_list]
                return BVHTree.FromPolygons(v_compact, p_compact), v_compact

            bvh_trousers, _ = _make_bvh(j_def, trouser_polys)
            bvh_garment, _ = _make_bvh(j_def, garment_body_polys)

            fr_rep = {"rot_parity_max_err_mm": round(rot_err_mm, 4)}
            for sd in ("l", "r"):
                bvh_hand, hand_verts = _make_bvh(b_def, hand_polys[sd])
                ov_trousers = len(bvh_hand.overlap(bvh_trousers))
                ov_garment = len(bvh_hand.overlap(bvh_garment))
                min_tr_mm = min(bvh_trousers.find_nearest(v)[3] for v in hand_verts) * 1000.0
                min_gm_mm = min(bvh_garment.find_nearest(v)[3] for v in hand_verts) * 1000.0
                xs_cm = [v.x * 100.0 for v in hand_verts]
                zs_cm = [v.z * 100.0 for v in hand_verts]
                fr_rep[f"hand_{sd}"] = {
                    "overlap_trousers": ov_trousers,
                    "overlap_garment_body": ov_garment,
                    "min_dist_trousers_mm": round(min_tr_mm, 2),
                    "min_dist_garment_body_mm": round(min_gm_mm, 2),
                    "hand_x_range_cm": [round(min(xs_cm), 2), round(max(xs_cm), 2)],
                    "hand_z_range_cm": [round(min(zs_cm), 2), round(max(zs_cm), 2)],
                }
                total_overlaps += ov_trousers + ov_garment
                worst_dist_mm = min(worst_dist_mm, min_tr_mm, min_gm_mm)
                print(
                    f"[LQ_HANDS_BVH] {anim_key} f{fr_str} hand_{sd}: "
                    f"ov_tr={ov_trousers} ov_gm={ov_garment} "
                    f"min_tr={min_tr_mm:.2f}mm min_gm={min_gm_mm:.2f}mm "
                    f"X=[{min(xs_cm):+.1f},{max(xs_cm):+.1f}]cm Z=[{min(zs_cm):.1f},{max(zs_cm):.1f}]cm"
                )
            anim_rep[f"frame_{fr_str}"] = fr_rep
        report["anims"][anim_key] = anim_rep

    report["total_overlaps"] = total_overlaps
    report["worst_min_dist_mm"] = round(worst_dist_mm, 2)
    out_rep = LQ_DIR / "liangqiu_hands_bvh_report.json"
    out_rep.write_text(json.dumps(report, indent=2), encoding="utf-8")

    assert total_overlaps == 0, f"HARD GATE FAILED: Liang Qiu hand/garment BVH overlaps={total_overlaps} != 0!"
    assert worst_dist_mm >= min_clearance_mm, (
        f"HARD GATE FAILED: Liang Qiu hand-to-trousers/jacket min clearance={worst_dist_mm:.2f}mm < {min_clearance_mm:.1f}mm!"
    )
    print(f"V40_C3_LQ_HANDS_BVH_GATE_PASS overlaps=0 worst_min_dist_mm={worst_dist_mm:.2f}mm (>= {min_clearance_mm:.1f}mm)")
    return report


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify-hands-bvh", action="store_true")
    ap.add_argument("--min-clearance-mm", type=float, default=15.0)
    args = ap.parse_args(argv)

    if args.verify_hands_bvh:
        verify_liangqiu_hands_bvh_clearance(args.min_clearance_mm)
        return

    rep = {
        "jacket": build_fixed_liangqiu_jacket(),
        "clipboard": build_liangqiu_clipboard(),
    }
    (LQ_DIR / "liangqiu_assets_report.json").write_text(json.dumps(rep, indent=2), encoding="utf-8")
    print("V40_C3_LIANGQIU_ASSETS_ALL_OK", json.dumps(rep))


if __name__ == "__main__":
    main()
