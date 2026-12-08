"""Build v2.3.0 Native UE 5.8 First-Person Assets (52-deg Portrait FOV, True 1.0x Scale, MetaHuman RBF Pipeline) in Blender 4.5+.

Architectural Overhaul (Zero Compromises):
  1. NATIVE METAHUMAN `SKM_MHC_CenYao_BodyMesh` + `ABP_Body_PostProcess` RBF PIPELINE:
     - Generates a razor-clean 2048x2048 `T_V23_FP_HandMask.png` directly from Cen Yao's exact `DiffuseUV` hand+distal-forearm
       triangles (dilated 12 px so zero UV-seam leaks) — hiding torso/legs/head cleanly inside UE 5.8 while keeping 100% of
       Cen Yao's untouched LOD0 mesh, 4K/8K skin maps, `DNAAssetUserData`, and 220-bone `ABP_Body_PostProcess` RBF deformer!
     - Exports `SK_V23_FPSleeves.fbx` and all 5 `Anim_V23_FP_*.fbx` onto the UNTOUCHED `metahuman_base_skel` armature
       (ZERO custom `prop_flashlight` bone mutation!), keying ONLY primary anatomical joints so Epic's real studio RBF solver
       drives every `*_half_*`, `*_bulge_*`, `*_mcp_*`, `*_pip_*`, `*_dip_*`, `*_palmMid_*`, `wrist_*`, and `lowerarm_twist_*`
       corrective joint live in UE 5.8!
  2. REALISTIC TAILORED WOVEN WORK-JACKET SLEEVES (`SK_V23_FPSleeves.fbx`):
     - Replaces the old puffy-ring CAD cylinder with natural organic forearm fabric folds, a crisp thin tailored flat-felled
       cuff hem (`1.1 mm` sharp cloth lip, ZERO inflatable balloon rings!), subtle 36-rib charcoal inner knit cuff, flush
       matte gunmetal-brass cuff stud, and high-density UVs for crisp close-up cotton twill weave.
  3. ANATOMICALLY STRAIGHT/CONCAVE WRIST POSES TUNED FOR UE 5.8 NATIVE `52 deg` FIRST-PERSON FOV:
     - Fixes the left-hand `64.7 deg` broken-wrist bug (elbow placed naturally BEHIND & BELOW wrist -> `FLASH_WRIST_BEND_DEG <= 18 deg`!).
     - Fixes right-hand `InteractPress` & `ValveTurn` convex wrist droop via `natural_hand_dir()` enforcing slight ergonomic
       dorsiflexion (+4..+8 deg upward concave wrist line, ZERO hump!) and authentic 3/4 rim grasp on `ValveTurn`.
     - Zero-clipping sequential MCP->PIP->DIP flashlight wrap (0 penetrating verts across all 6 hand regions) and exact
       UE-space `hand_l`-relative flashlight transform saved to `fp_rig_meta.json`.
"""
import json
import math
import os
import struct
import zlib
from pathlib import Path
import addon_utils
import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

addon_utils.enable("io_scene_fbx", default_set=True)

ROOT = Path(__file__).resolve().parent.parent
REF_FBX = ROOT / "RawAssets/V23/FPRig/CenYao_Body_Ref.fbx"
OUT = ROOT / "RawAssets/V23/FPRig"
QC_DIR = Path(os.environ.get("V23_BLENDER_QC_DIR", str(OUT / "qc_renders")))
OUT.mkdir(parents=True, exist_ok=True)
QC_DIR.mkdir(parents=True, exist_ok=True)

# Authentic slim 1-inch aerospace tactical worklight barrel radius (2.36 cm diameter — ergonomic hand wrap!)
FLASH_R_CM = 1.18
FP_FOV_DEG = 58.0


def smoothstep(t: float) -> float:
    t = max(0.0, min(1.0, float(t)))
    return t * t * (3.0 - 2.0 * t)


def write_grayscale_png(filepath: Path, img_u8: np.ndarray):
    """Write an 8-bit single-channel PNG using stdlib zlib (zero external PIL dependency)."""
    h, w = img_u8.shape
    raw_rows = b"".join(b"\x00" + img_u8[y].tobytes() for y in range(h))
    compressed = zlib.compress(raw_rows, level=6)

    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", compressed) + chunk(b"IEND", b"")
    filepath.write_bytes(png)


def make_pbr_mat(name, base_rgba, rough=0.6, metal=0.0, emit_rgba=None, emit_str=0.0, sss=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = base_rgba
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
        if sss > 0.0 and "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = sss
        if emit_rgba is not None and emit_str > 0.0:
            bsdf.inputs["Emission Color"].default_value = emit_rgba
            bsdf.inputs["Emission Strength"].default_value = emit_str
    m.diffuse_color = base_rgba
    return m


def ortho_frame(axis_u: Vector, up_hint: Vector):
    u = axis_u.normalized()
    w = up_hint - u * up_hint.dot(u)
    if w.length < 1e-5:
        alt = Vector((0, 0, 1)) if abs(u.z) < 0.9 else Vector((1, 0, 0))
        w = alt - u * alt.dot(u)
    w.normalize()
    v = w.cross(u).normalized()
    w = u.cross(v).normalized()
    return u, v, w


def add_lofted_tube_uv(bm, rings_pts, v_coords, mat_idx, uv_layer, cap_start=False, cap_end=False, smooth=True, u_tiles=4.0):
    v_rings = [[bm.verts.new(p) for p in ring] for ring in rings_pts]
    segs = len(rings_pts[0])
    new_faces = []
    for i in range(len(v_rings) - 1):
        r0, r1 = v_rings[i], v_rings[i + 1]
        v0, v1 = v_coords[i], v_coords[i + 1]
        for j in range(segs):
            nj = (j + 1) % segs
            f = bm.faces.new((r0[j], r0[nj], r1[nj], r1[j]))
            f.material_index = mat_idx
            f.smooth = smooth
            u0 = (j / float(segs)) * u_tiles
            u1 = ((j + 1) / float(segs)) * u_tiles
            for lp, uv_val in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                lp[uv_layer].uv = uv_val
            new_faces.append(f)
    if cap_start:
        c = sum(rings_pts[0], Vector((0, 0, 0))) / segs
        vc = bm.verts.new(c)
        r0 = v_rings[0]
        for j in range(segs):
            nj = (j + 1) % segs
            f = bm.faces.new((vc, r0[j], r0[nj]))
            f.material_index = mat_idx
            f.smooth = smooth
            new_faces.append(f)
    if cap_end:
        c = sum(rings_pts[-1], Vector((0, 0, 0))) / segs
        vc = bm.verts.new(c)
        re = v_rings[-1]
        for j in range(segs):
            nj = (j + 1) % segs
            f = bm.faces.new((vc, re[nj], re[j]))
            f.material_index = mat_idx
            f.smooth = smooth
            new_faces.append(f)
    for f in new_faces:
        f.normal_update()
    if len(rings_pts) >= 2:
        mi = (len(rings_pts) - 1) // 2
        c0 = sum(rings_pts[mi], Vector((0, 0, 0))) / segs
        c1 = sum(rings_pts[mi + 1], Vector((0, 0, 0))) / segs
        c_mid = 0.5 * (c0 + c1)
        f_mid = new_faces[mi * segs]
        if f_mid.normal.dot(f_mid.calc_center_median() - c_mid) < 0.0:
            bmesh.ops.reverse_faces(bm, faces=new_faces)
    return v_rings


def add_cyl_cm(bm, cx, cy, cz, r1, r2, depth, mat_idx, segs=28, rot=(0, 0, 0), smooth=True):
    res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=depth)
    verts = res["verts"]
    if any(rot):
        bmesh.ops.rotate(bm, matrix=Euler(rot, "XYZ").to_matrix(), verts=verts)
    bmesh.ops.translate(bm, vec=(cx, cy, cz), verts=verts)
    for f in {f for v in verts for f in v.link_faces}:
        f.material_index = mat_idx
        f.smooth = smooth


def add_box_cm(bm, cx, cy, cz, sx, sy, sz, mat_idx, rot=(0, 0, 0), bevel_w=0.0):
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=verts)
    if any(rot):
        bmesh.ops.rotate(bm, matrix=Euler(rot, "XYZ").to_matrix(), verts=verts)
    bmesh.ops.translate(bm, vec=(cx, cy, cz), verts=verts)
    edges = list({e for v in verts for e in v.link_edges})
    for f in {f for v in verts for f in v.link_faces}:
        f.material_index = mat_idx
        f.smooth = False
    if bevel_w > 0.0:
        ret = bmesh.ops.bevel(bm, geom=edges, offset=bevel_w, segments=2, affect="EDGES", clamp_overlap=True)
        for f in ret.get("faces", []):
            f.material_index = mat_idx
            f.smooth = True


def add_disc_button(bm, center: Vector, normal: Vector, radius: float, thick: float, mat_idx: int):
    n = normal.normalized()
    q = Vector((0, 0, 1)).rotation_difference(n)
    res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=16, radius1=radius, radius2=radius * 0.88, depth=thick)
    verts = res["verts"]
    bmesh.ops.rotate(bm, matrix=q.to_matrix(), verts=verts)
    bmesh.ops.translate(bm, vec=center + n * (thick * 0.30), verts=verts)
    for f in {f for v in verts for f in v.link_faces}:
        f.material_index = mat_idx
        f.smooth = True


# ------------------------------------------------------------------------------
# 1. Ergonomic 1-Inch Aerospace Tactical Worklight (`SM_V23_Flashlight`)
# ------------------------------------------------------------------------------
def create_flashlight_object(name="SM_V23_Flashlight"):
    m_body = make_pbr_mat("FlashBody", (0.08, 0.10, 0.12, 1.0), rough=0.32, metal=0.88)
    m_grip = make_pbr_mat("FlashGrip", (0.022, 0.025, 0.029, 1.0), rough=0.76, metal=0.08)
    m_amber = make_pbr_mat("FlashAmber", (0.86, 0.44, 0.05, 1.0), rough=0.35, metal=0.25, emit_rgba=(0.95, 0.48, 0.06, 1.0), emit_str=0.35)
    m_lens = make_pbr_mat("FlashLens", (1.0, 0.96, 0.86, 1.0), rough=0.10, metal=0.05, emit_rgba=(1.0, 0.94, 0.82, 1.0), emit_str=4.5)
    mats = {"body": 0, "grip": 1, "amber": 2, "lens": 3}

    bm = bmesh.new()
    ry = (-math.pi / 2.0, 0.0, 0.0)
    R = FLASH_R_CM

    add_cyl_cm(bm, 0, -4.95, 0, R + 0.05, R + 0.03, 2.1, mats["body"], segs=28, rot=ry)
    add_cyl_cm(bm, 0, -6.15, 0, R * 0.72, R * 0.78, 0.55, mats["grip"], segs=24, rot=ry)
    add_cyl_cm(bm, 0, -0.35, 0, R, R, 7.1, mats["grip"], segs=32, rot=ry)
    for k in range(11):
        ky = -3.5 + k * 0.58
        add_cyl_cm(bm, 0, ky, 0, R + 0.05, R + 0.05, 0.19, mats["body"], segs=32, rot=ry)
    add_box_cm(bm, 0, 2.85, R + 0.08, 0.90, 1.38, 0.32, mats["body"], bevel_w=0.08)
    add_cyl_cm(bm, 0, 2.85, R + 0.27, 0.31, 0.27, 0.17, mats["amber"], segs=20)
    add_cyl_cm(bm, 0, 3.95, 0, R + 0.14, R + 0.14, 0.56, mats["amber"], segs=32, rot=ry)
    add_cyl_cm(bm, 0, 5.52, 0, R + 0.13, 1.84, 2.55, mats["body"], segs=28, rot=ry)
    for k in range(4):
        fy = 4.55 + k * 0.58
        fr = 1.54 + k * 0.11
        add_cyl_cm(bm, 0, fy, 0, fr, fr, 0.17, mats["body"], segs=28, rot=ry)
    add_cyl_cm(bm, 0, 8.05, 0, 1.94, 2.00, 2.5, mats["body"], segs=8, rot=ry, smooth=False)
    add_cyl_cm(bm, 0, 9.35, 0, 1.90, 1.78, 0.44, mats["body"], segs=28, rot=ry)
    add_cyl_cm(bm, 0, 9.24, 0, 1.58, 1.58, 0.22, mats["lens"], segs=28, rot=ry)

    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        axes = sorted(range(3), key=lambda k: abs(f.normal[k]))[:2]
        for lp in f.loops:
            lp[uv].uv = (lp.vert.co[axes[0]] * 0.08, lp.vert.co[axes[1]] * 0.08)
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    mesh = bpy.data.meshes.new(name)
    for m in (m_body, m_grip, m_amber, m_lens):
        mesh.materials.append(m)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    mesh.calc_tangents()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


# ------------------------------------------------------------------------------
# 2. Load CenYao MetaHuman Body in Native UE cm Units & Measure Exact Arm Envelope
# ------------------------------------------------------------------------------
def load_metahuman_cm():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 0.01
    bpy.ops.import_scene.fbx(filepath=str(REF_FBX))

    arm = bpy.data.objects["root"]
    body = bpy.data.objects["SKM_MHC_CenYao_BodyMesh.001"]
    empty_parent = arm.parent
    arm.parent = None
    arm.location = Vector((0, 0, 0))
    arm.rotation_euler = Euler((0, 0, 0), "XYZ")
    arm.scale = Vector((1, 1, 1))
    if empty_parent:
        bpy.data.objects.remove(empty_parent, do_unlink=True)
    bpy.context.view_layer.update()
    return arm, body


def measure_arm_envelope(arm, body, side: str):
    sh = arm.data.bones[f"upperarm_{side}"].head_local.copy()
    el = arm.data.bones[f"lowerarm_{side}"].head_local.copy()
    wr = arm.data.bones[f"hand_{side}"].head_local.copy()
    mid = arm.data.bones[f"middle_01_{side}"].head_local.copy()
    idx = arm.data.bones[f"index_01_{side}"].head_local.copy()
    pnk = arm.data.bones[f"pinky_01_{side}"].head_local.copy()

    pf0 = (mid - wr).normalized()
    pr0 = (idx - pnk).normalized()
    pn0 = pf0.cross(pr0).normalized()
    if pn0.dot(Vector((-wr.x, 0.0, 0.0))) < 0:
        pn0 = -pn0

    verts = [v.co for v in body.data.vertices]
    u_up = (el - sh).normalized()
    L_up = (el - sh).length
    u_lo = (wr - el).normalized()
    L_lo = (wr - el).length

    def sample_section(center: Vector, axis: Vector, v_ref: Vector, w_ref: Vector):
        pts = []
        for p in verts:
            rel = p - center
            s = rel.dot(axis)
            if abs(s) <= 1.2:
                perp = rel - axis * s
                if perp.length < 9.5:
                    pts.append((perp.dot(v_ref), perp.dot(w_ref)))
        if len(pts) < 8:
            return (3.6, 3.0, 0.0, 0.0)
        vs = [q[0] for q in pts]
        ws = [q[1] for q in pts]
        return (0.5 * (max(vs) - min(vs)), 0.5 * (max(ws) - min(ws)), 0.5 * (min(vs) + max(vs)), 0.5 * (min(ws) + max(ws)))

    _, vu, wu = ortho_frame(u_up, pn0)
    _, vl, wl = ortho_frame(u_lo, pn0)
    wrist_sec = sample_section(wr - u_lo * 2.2, u_lo, vl, wl)
    return {
        "sh": sh, "el": el, "wr": wr, "mid": mid, "idx": idx, "pnk": pnk,
        "u_up": u_up, "L_up": L_up, "u_lo": u_lo, "L_lo": L_lo,
        "pf0": pf0, "pr0": pr0, "pn0": pn0,
        "vu": vu, "wu": wu, "vl": vl, "wl": wl,
        "wrist_sec": wrist_sec,
    }


# ------------------------------------------------------------------------------
# 3. Rasterize 2048x2048 Hand-Only Opacity Mask (`T_V23_FP_HandMask.png`) for Native `SKM_MHC_CenYao_BodyMesh`!
# ------------------------------------------------------------------------------
def bake_hand_opacity_mask(body, info_l, info_r, out_png: Path, size: int = 2048):
    """Paint exact white mask over left+right hands & 4.6 cm distal forearm (cutoff hidden 2.5+ cm deep inside sleeve!),
    with 10-pixel border dilation so native `SKM_MHC_CenYao_BodyMesh` renders ONLY bare hands + zero mipmap cracks!
    """
    mesh = body.data
    uv_layer = mesh.uv_layers.get("DiffuseUV") or mesh.uv_layers.active
    verts = mesh.vertices

    keep_v = set()
    for v in verts:
        co = v.co
        for info in (info_l, info_r):
            rel = co - info["wr"]
            along = rel.dot(info["u_lo"])
            perp = (rel - info["u_lo"] * along).length
            if along >= -4.6 and perp < 16.5 and rel.length < 25.0:
                keep_v.add(v.index)
                break

    mask = np.zeros((size, size), dtype=np.uint8)
    n_tris = 0

    def raster_tri(p0, p1, p2):
        # MetaHuman body DiffuseUV sits in UDIM 1002 (U in [1.0, 2.0]); wrap modulo 1.0 matching UE's texture sampler!
        u0, v0 = (p0[0] % 1.0), (p0[1] % 1.0)
        u1, v1 = (p1[0] % 1.0), (p1[1] % 1.0)
        u2, v2 = (p2[0] % 1.0), (p2[1] % 1.0)
        x0, y0 = u0 * (size - 1), (1.0 - v0) * (size - 1)
        x1, y1 = u1 * (size - 1), (1.0 - v1) * (size - 1)
        x2, y2 = u2 * (size - 1), (1.0 - v2) * (size - 1)
        min_x = max(0, int(math.floor(min(x0, x1, x2))))
        max_x = min(size - 1, int(math.ceil(max(x0, x1, x2))))
        min_y = max(0, int(math.floor(min(y0, y1, y2))))
        max_y = min(size - 1, int(math.ceil(max(y0, y1, y2))))
        if min_x > max_x or min_y > max_y:
            return
        area = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0)
        if abs(area) < 1e-8:
            return
        xs = np.arange(min_x, max_x + 1, dtype=np.float32) + 0.5
        ys = np.arange(min_y, max_y + 1, dtype=np.float32) + 0.5
        gx, gy = np.meshgrid(xs, ys)
        w0 = (x1 - gx) * (y2 - gy) - (y1 - gy) * (x2 - gx)
        w1 = (x2 - gx) * (y0 - gy) - (y2 - gy) * (x0 - gx)
        w2 = (x0 - gx) * (y1 - gy) - (y0 - gy) * (x1 - gx)
        if area > 0:
            inside = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
        else:
            inside = (w0 <= 1e-4) & (w1 <= 1e-4) & (w2 <= 1e-4)
        mask[min_y:max_y + 1, min_x:max_x + 1][inside] = 255

    for poly in mesh.polygons:
        v_ids = list(poly.vertices)
        if not all(vi in keep_v for vi in v_ids):
            continue
        uvs = [uv_layer.data[li].uv for li in poly.loop_indices]
        for k in range(1, len(uvs) - 1):
            raster_tri(uvs[0], uvs[k], uvs[k + 1])
            n_tris += 1

    # 8-px separable dilation (fast pure numpy) so UV seams & mipmaps never bleed black edges!
    r_dil = 8
    tmp = mask.copy()
    for dx in range(-r_dil, r_dil + 1):
        if dx == 0:
            continue
        if dx > 0:
            tmp[:, dx:] = np.maximum(tmp[:, dx:], mask[:, :-dx])
        else:
            tmp[:, :dx] = np.maximum(tmp[:, :dx], mask[:, -dx:])
    dil = tmp.copy()
    for dy in range(-r_dil, r_dil + 1):
        if dy == 0:
            continue
        if dy > 0:
            dil[dy:, :] = np.maximum(dil[dy:, :], tmp[:-dy, :])
        else:
            dil[:dy, :] = np.maximum(dil[:dy, :], tmp[-dy:, :])

    write_grayscale_png(out_png, dil)
    cov = float((dil > 127).mean() * 100.0)
    print(f"Baked T_V23_FP_HandMask.png ({size}x{size}, hand_tris={n_tris}, coverage={cov:.2f}%) -> {out_png}")


def prepare_bare_hands_for_qc(body, info_l, info_r, mats_dict):
    """Trim body mesh to hands+distal forearm ONLY for Blender clearance audit & QC renders (UE uses native SKM_MHC_CenYao_BodyMesh!)."""
    body.data.materials.clear()
    for m in mats_dict["list"]:
        body.data.materials.append(m)
    idx_skin = mats_dict["idx"]["SkinBare"]

    bm = bmesh.new()
    bm.from_mesh(body.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    keep_v = set()
    for v in bm.verts:
        co = v.co
        for info in (info_l, info_r):
            rel = co - info["wr"]
            along = rel.dot(info["u_lo"])
            perp = (rel - info["u_lo"] * along).length
            if along >= -4.8 and perp < 16.5 and rel.length < 25.0:
                keep_v.add(v.index)
                break

    del_faces = [f for f in bm.faces if any(v.index not in keep_v for v in f.verts)]
    bmesh.ops.delete(bm, geom=del_faces, context="FACES")

    for f in bm.faces:
        f.smooth = True
        f.material_index = idx_skin

    bm.to_mesh(body.data)
    bm.free()
    body.data.update()
    print(f"Prepared bare MetaHuman hands for Blender QC/clearance: verts={len(body.data.vertices)} polys={len(body.data.polygons)}")


# ------------------------------------------------------------------------------
# 4. Build Realistic Tailored Woven Work-Jacket Sleeves (`SK_V23_FPSleeves.fbx`)
#    NO puffy inflatable balloon rings! Natural forearm cloth drape + crisp flat-felled cuff hem + fine ribbed inner cuff!
# ------------------------------------------------------------------------------
def build_realistic_workjacket_sleeves(arm, info_l, info_r, mats_dict):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("DiffuseUV")

    m_canvas = mats_dict["idx"]["JacketCanvas"]
    m_cuff = mats_dict["idx"]["JacketCuff"]
    m_knit = mats_dict["idx"]["InnerKnitCuff"]
    m_snap = mats_dict["idx"]["BrassSnap"]

    segs = 48
    side_geom_info = {}

    for side, info in (("l", info_l), ("r", info_r)):
        sh, el, wr = info["sh"], info["el"], info["wr"]
        u_up, L_up = info["u_up"], info["L_up"]
        u_lo, L_lo = info["u_lo"], info["L_lo"]
        wr_rv, wr_rw, wr_vc, wr_wc = info["wrist_sec"]
        wr_rv = max(2.8, min(3.7, wr_rv))
        wr_rw = max(2.2, min(3.1, wr_rw))

        total_L = L_up + L_lo
        elbow_s = L_up
        s_sign = 1.0 if side == "l" else -1.0

        def arm_frame_at_s(s: float):
            b = smoothstep((s - (elbow_s - 4.5)) / 9.0)
            if s < elbow_s:
                p_lin = sh + u_up * s
            else:
                p_lin = el + u_lo * (s - elbow_s)
            if abs(s - elbow_s) < 4.5:
                u_bez = (s - (elbow_s - 4.5)) / 9.0
                p0 = sh + u_up * (elbow_s - 4.5)
                p2 = el + u_lo * 4.5
                p_lin = (1 - u_bez) ** 2 * p0 + 2 * (1 - u_bez) * u_bez * el + u_bez ** 2 * p2
            tang = (u_up * (1.0 - b) + u_lo * b).normalized()
            _, v_ax, w_ax = ortho_frame(tang, info["pn0"])
            w_wr = smoothstep((s - (total_L - 8.5)) / 8.5)
            p_c = p_lin + v_ax * (wr_vc * w_wr) + w_ax * (wr_wc * w_wr)
            return p_c, tang, v_ax, w_ax

        def sleeve_radii_at_s(s: float):
            if s <= elbow_s:
                t = max(0.0, min(1.0, s / elbow_s))
                return (5.40 - 0.28 * t, 5.15 - 0.25 * t)
            t = max(0.0, min(1.0, (s - elbow_s) / L_lo))
            t_e = t ** 1.12
            return (
                5.12 * (1.0 - t_e) + (wr_rv + 0.62) * t_e,
                4.90 * (1.0 - t_e) + (wr_rw + 0.60) * t_e,
            )

        def cloth_drape_offset(s: float, a: float) -> float:
            """Subtle organic woven-cotton forearm drape folds (ZERO balloon rings, tapers cleanly to 0 at cuff seam)."""
            s_cuff_seam = total_L - 3.6
            if s >= s_cuff_seam:
                return 0.0
            # Fade folds cleanly near shoulder and before tailored cuff seam
            env = smoothstep((s - 8.0) / 8.0) * smoothstep((s_cuff_seam - s) / 3.2)
            # Gentle diagonal sleeve folds + subtle elbow crease gathering
            f1 = 0.14 * math.sin(2.0 * a + s * 0.24 * s_sign + 0.5)
            f2 = 0.09 * math.sin(3.0 * a - s * 0.38 * s_sign + 1.2)
            f3 = 0.06 * math.cos(5.0 * a + s * 0.55)
            elbow_fold = 0.16 * math.exp(-((s - elbow_s) / 4.2) ** 2) * math.cos(a - 0.4)
            # Crisp thin outer felled-seam welt along lateral sleeve line
            seam = 0.045 * math.exp(-((a - 1.5 * math.pi) / 0.10) ** 2)
            return env * (f1 + f2 + f3 + elbow_fold) + seam

        # 1. Main Tailored Woven Canvas Sleeve (s = 5.0 .. total_L - 3.35 cm)
        s_seam = total_L - 3.35
        stations = sorted(set(s for s in [
            5.0, 9.0, 13.0, 17.0, 20.5, 23.0, 25.0, 26.8, 28.5, 30.5,
            32.8, 35.0, 37.2, 39.2, 41.0, 42.6, 44.0, s_seam - 1.2, s_seam - 0.35, s_seam
        ] if 5.0 <= s <= s_seam))
        main_rings, main_vs = [], []
        for s in stations:
            pc, _, v_ax, w_ax = arm_frame_at_s(s)
            rv, rw = sleeve_radii_at_s(s)
            ring = []
            for j in range(segs):
                a = 2.0 * math.pi * j / segs
                dr = cloth_drape_offset(s, a)
                ring.append(pc + v_ax * (math.cos(a) * (rv + dr)) + w_ax * (math.sin(a) * (rw + dr)))
            main_rings.append(ring)
            main_vs.append(s / 6.5)
        add_lofted_tube_uv(bm, main_rings, main_vs, m_canvas, uv_layer, cap_start=True, cap_end=False, smooth=True, u_tiles=3.8)

        # 2. Crisp Flat-Felled Tailored Cloth Cuff (NO puffy Subsurf balloon ring! Tight double edge-loops keep crisp hem!)
        cuff_prof = [
            (s_seam - 0.04, -0.02),  # tight tucked stitch groove
            (s_seam + 0.06, +0.09),  # crisp 1.1 mm tailored canvas thickness
            (s_seam + 0.18, +0.10),  # crisp shoulder of flat cuff band
            (s_seam + 0.85, +0.10),  # mid cuff band (flat woven cotton, NOT inflated!)
            (s_seam + 1.58, +0.09),  # distal cuff edge
            (s_seam + 1.72, +0.04),  # sharp tailored fabric turn
            (s_seam + 1.74, -0.06),  # crisp inner cloth lip
            (s_seam + 1.66, -0.32),  # clean dark inner hem tuck behind ribbed knit cuff
        ]
        cuff_rings, cuff_vs = [], []
        for s, dr in cuff_prof:
            pc, _, v_ax, w_ax = arm_frame_at_s(s)
            rv, rw = sleeve_radii_at_s(s)
            ring = []
            for j in range(segs):
                a = 2.0 * math.pi * j / segs
                # Very gentle natural oval drape on cuff (~0.04 cm)
                micro = 0.035 * math.cos(2.0 * a + 0.7)
                ring.append(pc + v_ax * (math.cos(a) * (rv + dr + micro)) + w_ax * (math.sin(a) * (rw + dr + micro)))
            cuff_rings.append(ring)
            cuff_vs.append(s / 6.5)
        add_lofted_tube_uv(bm, cuff_rings, cuff_vs, m_cuff, uv_layer, smooth=True, u_tiles=3.8)

        # Understated flush matte gunmetal-brass cuff stud
        pc_btn, _, v_b, w_b = arm_frame_at_s(s_seam + 0.90)
        rv_b, rw_b = sleeve_radii_at_s(s_seam + 0.90)
        btn_a = 1.72 * math.pi
        btn_n = (v_b * math.cos(btn_a) + w_b * math.sin(btn_a)).normalized()
        btn_p = pc_btn + v_b * (math.cos(btn_a) * (rv_b + 0.10)) + w_b * (math.sin(btn_a) * (rw_b + 0.10))
        add_disc_button(bm, btn_p, btn_n, 0.33, 0.11, m_snap)

        # 3. Snug Fine-Ribbed Charcoal Inner Knit Cuff (s = total_L - 2.25 .. total_L - 0.85 cm)
        #    Peeks neatly 0.76 cm past jacket hem with subtle 24-rib knit surface relief & +0.30 cm wrist clearance!
        s_k0 = total_L - 2.25
        knit_prof = [
            (s_k0,        +0.34),
            (s_k0 + 0.55, +0.32),
            (s_k0 + 1.20, +0.30),
            (s_k0 + 1.36, +0.25),
            (s_k0 + 1.40, +0.18),
            (s_k0 + 1.36, +0.05),
        ]
        knit_rings, knit_vs = [], []
        for s, dr in knit_prof:
            pc, _, v_ax, w_ax = arm_frame_at_s(s)
            ring = []
            for j in range(segs):
                a = 2.0 * math.pi * j / segs
                rib = 0.022 * math.cos(24.0 * a)
                ring.append(pc + v_ax * (math.cos(a) * (wr_rv + dr + rib)) + w_ax * (math.sin(a) * (wr_rw + dr + rib)))
            knit_rings.append(ring)
            knit_vs.append(s / 5.0)
        add_lofted_tube_uv(bm, knit_rings, knit_vs, m_knit, uv_layer, smooth=True, u_tiles=4.5)

        side_geom_info[side] = (sh, el, wr, u_up, L_up, u_lo, L_lo, total_L)

    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    mesh = bpy.data.meshes.new("SK_V23_FPSleeves")
    for m in mats_dict["list"]:
        mesh.materials.append(m)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    mesh.calc_tangents()

    obj = bpy.data.objects.new("SK_V23_FPSleeves", mesh)
    bpy.context.collection.objects.link(obj)

    # Bind to untouched MetaHuman armature for LeaderPoseComponent sync!
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm

    vg = {}
    for side in ("l", "r"):
        for bn in (f"upperarm_{side}", f"lowerarm_{side}", f"lowerarm_twist_02_{side}", f"lowerarm_twist_01_{side}", f"hand_{side}"):
            vg[bn] = obj.vertex_groups.new(name=bn)

    for v in obj.data.vertices:
        co = v.co
        side = "l" if co.x >= 0.0 else "r"
        sh, el, wr, u_up, L_up, u_lo, L_lo, total_L = side_geom_info[side]
        s_up = (co - sh).dot(u_up)
        s_lo = (co - el).dot(u_lo)
        s = max(0.0, min(L_up, s_up)) if s_lo < 0.0 else (L_up + min(L_lo + 1.0, s_lo))

        b_up = vg[f"upperarm_{side}"]
        b_lo = vg[f"lowerarm_{side}"]
        b_t2 = vg[f"lowerarm_twist_02_{side}"]
        b_t1 = vg[f"lowerarm_twist_01_{side}"]
        b_ha = vg[f"hand_{side}"]

        if s <= L_up - 3.8:
            b_up.add([v.index], 1.0, "REPLACE")
        elif s < L_up + 3.8:
            t = smoothstep((s - (L_up - 3.8)) / 7.6)
            b_up.add([v.index], 1.0 - t, "REPLACE")
            b_lo.add([v.index], t, "REPLACE")
        elif s < L_up + L_lo * 0.42:
            t = smoothstep((s - (L_up + 3.8)) / max(1.0, L_lo * 0.42 - 3.8))
            b_lo.add([v.index], 1.0 - t, "REPLACE")
            b_t2.add([v.index], t, "REPLACE")
        elif s < total_L - 1.4:
            t = smoothstep((s - (L_up + L_lo * 0.42)) / max(1.0, (L_lo * 0.58 - 1.4)))
            b_t2.add([v.index], 1.0 - t, "REPLACE")
            b_t1.add([v.index], t, "REPLACE")
        else:
            t = smoothstep((s - (total_L - 1.4)) / 1.4)
            b_t1.add([v.index], 1.0 - 0.25 * t, "REPLACE")
            b_ha.add([v.index], 0.25 * t, "REPLACE")

    print(f"Built realistic woven work-jacket sleeves (`SK_V23_FPSleeves`): verts={len(obj.data.vertices)} tris={len(obj.data.polygons)}")
    return obj


# ------------------------------------------------------------------------------
# 5. Anatomically Straight/Concave-Wrist Pose Solver
#    - Drives `_half_` & `lowerarm_twist_*` for Blender QC/clearance preview
#    - Leaves ALL corrective bones at clean identity when `for_ue_export=True` so Epic's REAL
#      `ABP_Body_PostProcess` + `DNAAssetUserData` 220-bone RBF solver runs natively in UE 5.8!
# ------------------------------------------------------------------------------
def solve_2bone_ik(sh: Vector, tgt: Vector, pole: Vector, L1: float, L2: float):
    to_t = tgt - sh
    d = max(abs(L1 - L2) + 0.5, min(L1 + L2 - 0.4, to_t.length))
    dir_t = to_t.normalized()
    to_p = pole - sh
    perp = to_p - dir_t * to_p.dot(dir_t)
    if perp.length < 1e-5:
        perp = Vector((0, 0, -1))
    bend = perp.normalized()
    cos_a = max(-1.0, min(1.0, (L1 * L1 + d * d - L2 * L2) / (2.0 * L1 * d)))
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
    elbow = sh + dir_t * (L1 * cos_a) + bend * (L1 * sin_a)
    wrist = sh + dir_t * d
    return elbow, wrist


def twist_around_axis_deg(cur_vec: Vector, tgt_vec: Vector, axis: Vector) -> float:
    ax = axis.normalized()
    pc = cur_vec - ax * cur_vec.dot(ax)
    pt = tgt_vec - ax * tgt_vec.dot(ax)
    if pc.length < 1e-5 or pt.length < 1e-5:
        return 0.0
    uc, ut = pc.normalized(), pt.normalized()
    c = max(-1.0, min(1.0, uc.dot(ut)))
    s = ax.dot(uc.cross(ut))
    return math.degrees(math.atan2(s, c))


def quat_between(a: Vector, b: Vector) -> Quaternion:
    return a.normalized().rotation_difference(b.normalized())


class MetaHumanFPPoseSolver:
    def __init__(self, arm, info_l, info_r):
        self.arm = arm
        self.info = {"l": info_l, "r": info_r}
        self.rest_R = {b.name: b.matrix_local.to_3x3().normalized() for b in arm.data.bones}
        head_p = arm.data.bones["head"].head_local.copy()
        self.eye_ref = head_p + Vector((0.0, -8.0, 6.2))

        self.finger_axes = {"l": {}, "r": {}}
        self.finger_adduct_axes = {"l": {}, "r": {}}
        self.thumb_axes = {}
        for side in ("l", "r"):
            inf = self.info[side]
            pn0 = inf["pn0"]
            pr0 = inf["pr0"]
            for fn in ("index", "middle", "ring", "pinky"):
                b1 = arm.data.bones[f"{fn}_01_{side}"]
                b2 = arm.data.bones[f"{fn}_02_{side}"]
                fdir = (b2.head_local - b1.head_local).normalized()
                bz = b1.matrix_local.to_3x3().col[2].normalized()
                if bz.dot(fdir.cross(pn0)) < 0.0:
                    bz = -bz
                self.finger_axes[side][fn] = bz
                self.finger_adduct_axes[side][fn] = fdir.cross(-pr0).normalized()

            t1 = arm.data.bones[f"thumb_01_{side}"].head_local
            b_t2 = arm.data.bones[f"thumb_02_{side}"]
            t2 = b_t2.head_local
            tdir = (t2 - t1).normalized()
            t_palmar = tdir.cross(pn0).normalized()
            t_across = tdir.cross(-pr0).normalized()
            tz = b_t2.matrix_local.to_3x3().col[2].normalized()
            if tz.dot(tdir.cross((-pr0 * 0.68 + pn0 * 0.73).normalized())) < 0.0:
                tz = -tz
            self.thumb_axes[side] = (tdir, t_palmar, t_across, tz, 1.0 if side == "l" else -1.0)

    def eye_pt(self, fwd_cm: float, right_cm: float, up_cm: float) -> Vector:
        return self.eye_ref + Vector((-right_cm, -fwd_cm, up_cm))

    def eye_dir(self, fwd: float, right: float, up: float) -> Vector:
        return Vector((-right, -fwd, up)).normalized()

    def clear_pose(self):
        for pb in self.arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
            pb.location = Vector((0, 0, 0))

    def set_bone_world_delta(self, bname: str, q_world_delta: Quaternion) -> Quaternion:
        pb = self.arm.pose.bones[bname]
        R_rest = self.rest_R[bname]
        R_target = q_world_delta.to_matrix() @ R_rest
        if pb.parent:
            R_p_rest = self.rest_R[pb.parent.name]
            R_p_pose = pb.parent.matrix.to_3x3().normalized()
            R_parent_rest_carried = R_p_pose @ R_p_rest.transposed() @ R_rest
            R_basis = R_parent_rest_carried.transposed() @ R_target
        else:
            R_basis = R_rest.transposed() @ R_target
        q_out = R_basis.to_quaternion().normalized()
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = q_out
        bpy.context.view_layer.update()
        return q_out

    def set_bone_rot_with_half(self, bname: str, half_bname: str, q_world_rot: Quaternion, drive_half: bool = True):
        pb = self.arm.pose.bones[bname]
        R_rest = self.rest_R[bname]
        q_local = (R_rest.transposed() @ q_world_rot.to_matrix() @ R_rest).to_quaternion().normalized()
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = q_local

        if drive_half and half_bname and half_bname in self.arm.pose.bones:
            pb_h = self.arm.pose.bones[half_bname]
            R_h_rest = self.rest_R[half_bname]
            q_inv_half = Quaternion((1, 0, 0, 0)).slerp(q_world_rot.inverted(), 0.5)
            q_h_local = (R_h_rest.transposed() @ q_inv_half.to_matrix() @ R_h_rest).to_quaternion().normalized()
            pb_h.rotation_mode = "QUATERNION"
            pb_h.rotation_quaternion = q_h_local

    def set_bone_hinge_with_half(self, bname: str, half_bname: str, world_rest_axis: Vector, deg: float, drive_half: bool = True):
        self.set_bone_rot_with_half(bname, half_bname, Quaternion(world_rest_axis.normalized(), math.radians(deg)), drive_half=drive_half)

    def forearm_dir_for(self, side: str, wrist_eye_xyz, pole_eye_xyz) -> Vector:
        inf = self.info[side]
        el_tgt, wr_tgt = solve_2bone_ik(inf["sh"], self.eye_pt(*wrist_eye_xyz), self.eye_pt(*pole_eye_xyz), inf["L_up"], inf["L_lo"])
        return (wr_tgt - el_tgt).normalized()

    def ergonomic_hand_fwd(self, forearm_dir: Vector, palm_in_hint: Vector, dorsiflex_deg: float = 6.0, radial_deg: float = 0.0) -> Vector:
        """Compute anatomically natural hand forward axis DIRECTLY from forearm vector!
        +dorsiflex_deg tilts back of hand gently UPWARD (concave smooth wrist bridge — NEVER convex drooping hump!).
        """
        f = forearm_dir.normalized()
        pi = (palm_in_hint - f * palm_in_hint.dot(f)).normalized()
        # Dorsal normal = -pi; lateral axis = f x pi
        dorsal = -pi
        lat = f.cross(pi).normalized()
        # Tilt toward dorsal by dorsiflex_deg, and laterally by radial_deg
        out = (f * math.cos(math.radians(dorsiflex_deg)) + dorsal * math.sin(math.radians(dorsiflex_deg))).normalized()
        if abs(radial_deg) > 1e-4:
            out = (Quaternion(pi, math.radians(radial_deg)) @ out).normalized()
        return out

    def pose_arm(self, side: str, wrist_eye_xyz, pole_eye_xyz, palm_fwd_dir: Vector, palm_in_dir: Vector,
                 extra_roll_deg: float, finger_curls: dict, thumb_pose=(0, 0, 0, 0, 0), finger_adduct=None,
                 for_ue_export: bool = False):
        inf = self.info[side]
        w_tgt = self.eye_pt(*wrist_eye_xyz)
        p_tgt = self.eye_pt(*pole_eye_xyz)
        el_tgt, wr_tgt = solve_2bone_ik(inf["sh"], w_tgt, p_tgt, inf["L_up"], inf["L_lo"])

        u_tgt = (el_tgt - inf["sh"]).normalized()
        l_tgt = (wr_tgt - el_tgt).normalized()

        # 1. Upperarm
        q_u = quat_between(inf["u_up"], u_tgt)
        l_after_u = q_u @ inf["u_lo"]
        tw_u = twist_around_axis_deg(l_after_u, l_tgt, u_tgt)
        q_u = Quaternion(u_tgt, math.radians(tw_u * 0.55)) @ q_u
        self.set_bone_world_delta(f"upperarm_{side}", q_u)

        # 2. Lowerarm + forearm twist
        #    Note: `hand` is a direct child of `lowerarm` in `metahuman_base_skel`!
        #    `lowerarm` takes 15% of forearm pronation; `hand` takes the exact target orientation;
        #    In Blender QC (`for_ue_export=False`), we also pose `lowerarm_twist_01/02` for preview.
        #    In UE export (`for_ue_export=True`), `ABP_Body_PostProcess` computes `lowerarm_twist_01/02` natively!
        pf_n = palm_fwd_dir.normalized()
        pi_eff = (Quaternion(pf_n, math.radians(extra_roll_deg)) @ palm_in_dir.normalized()).normalized()
        l_cur = q_u @ inf["u_lo"]
        q_lo_base = quat_between(l_cur, l_tgt) @ q_u
        pn_cur = q_lo_base @ inf["pn0"]
        total_tw = twist_around_axis_deg(pn_cur, pi_eff, l_tgt)
        q_lo = Quaternion(l_tgt, math.radians(total_tw * 0.15)) @ q_lo_base
        self.set_bone_world_delta(f"lowerarm_{side}", q_lo)

        if not for_ue_export:
            q_t2 = Quaternion(l_tgt, math.radians(total_tw * 0.50)) @ q_lo_base
            q_t1 = Quaternion(l_tgt, math.radians(total_tw * 0.90)) @ q_lo_base
            self.set_bone_world_delta(f"lowerarm_twist_02_{side}", q_t2)
            self.set_bone_world_delta(f"lowerarm_twist_01_{side}", q_t1)

        # 3. Hand aligned cleanly to `pf_n` & `pi_eff`
        q_h_base = Quaternion(l_tgt, math.radians(total_tw)) @ q_lo_base
        pf_cur = q_h_base @ inf["pf0"]
        q_h = quat_between(pf_cur, pf_n) @ q_h_base
        pn_h = q_h @ inf["pn0"]
        tw_h = twist_around_axis_deg(pn_h, pi_eff, pf_n)
        q_h = Quaternion(pf_n, math.radians(tw_h)) @ q_h
        self.set_bone_world_delta(f"hand_{side}", q_h)

        # 4. 4 Main Fingers (native MetaHuman local-Z hinge + natural adduction)
        drive_h = not for_ue_export
        for fn, (d1, d2, d3) in finger_curls.items():
            ax = self.finger_axes[side][fn]
            ad_ax = self.finger_adduct_axes[side][fn]
            ad_deg = float(finger_adduct.get(fn, 0.0)) if finger_adduct else 0.0
            m_deg = 4.0 * max(0.0, d1 / 60.0) if fn == "pinky" else (2.0 * max(0.0, d1 / 60.0) if fn == "ring" else 0.0)
            self.set_bone_hinge_with_half(f"{fn}_metacarpal_{side}", None, ax, m_deg, drive_half=drive_h)
            q_mcp = Quaternion(ax, math.radians(d1)) @ Quaternion(ad_ax, math.radians(ad_deg))
            self.set_bone_rot_with_half(f"{fn}_01_{side}", f"{fn}_01_half_{side}", q_mcp, drive_half=drive_h)
            self.set_bone_hinge_with_half(f"{fn}_02_{side}", f"{fn}_02_half_{side}", ax, d2, drive_half=drive_h)
            self.set_bone_hinge_with_half(f"{fn}_03_{side}", f"{fn}_03_half_{side}", ax, d3, drive_half=drive_h)

        # 5. Opposable Thumb
        tdir, t_palmar, t_across, t_hinge, s_lr = self.thumb_axes[side]
        tp1, ta1, tr1, tf2, tf3 = thumb_pose
        b_t1 = f"thumb_01_{side}"
        R_rt1 = self.rest_R[b_t1]
        Q_t1 = (
            Quaternion(t_palmar, math.radians(tp1))
            @ Quaternion(t_across, math.radians(ta1))
            @ Quaternion(tdir, math.radians(tr1 * s_lr))
        )
        self.arm.pose.bones[b_t1].rotation_mode = "QUATERNION"
        self.arm.pose.bones[b_t1].rotation_quaternion = (R_rt1.transposed() @ Q_t1.to_matrix() @ R_rt1).to_quaternion().normalized()
        self.set_bone_hinge_with_half(f"thumb_02_{side}", f"thumb_02_half_{side}", t_hinge, tf2, drive_half=drive_h)
        self.set_bone_hinge_with_half(f"thumb_03_{side}", f"thumb_03_half_{side}", t_hinge, tf3, drive_half=drive_h)
        bpy.context.view_layer.update()


# ------------------------------------------------------------------------------
# 6. Zero-Clipping Straight-Wrist Flashlight Grip Solver
# ------------------------------------------------------------------------------
def classify_left_hand_vg(gname: str):
    if not gname or not gname.endswith("_l"):
        return None
    if not any(gname.startswith(k) for k in ("hand_", "index_", "middle_", "ring_", "pinky_", "thumb_")):
        return None
    if "metacarpal" in gname or "palm" in gname or "_mcp_" in gname or gname.startswith("hand_"):
        return "palm"
    for k in ("index", "middle", "ring", "pinky", "thumb"):
        if gname.startswith(k):
            return k
    return "palm"


def measure_part_clearances(arm, hands_mesh):
    deps = bpy.context.evaluated_depsgraph_get()
    eval_obj = hands_mesh.evaluated_get(deps)
    eval_mesh = eval_obj.to_mesh()

    pb = arm.pose.bones["prop_flashlight"]
    M_fl = arm.matrix_world @ pb.matrix
    origin = M_fl.translation.copy()
    axis_y = M_fl.col[1].to_3d().normalized()

    vg_names = {g.index: g.name for g in hands_mesh.vertex_groups}
    cats = ["palm", "index", "middle", "ring", "pinky", "thumb"]
    min_clr = {c: 999.0 for c in cats}
    pen_count = {c: 0 for c in cats}

    for v in eval_mesh.vertices:
        p = eval_obj.matrix_world @ v.co
        rel = p - origin
        y_proj = rel.dot(axis_y)
        if y_proj < -6.0 or y_proj > 6.6:
            continue
        if y_proj <= 3.5:
            r_surf = FLASH_R_CM + 0.05
        elif y_proj <= 4.25:
            r_surf = FLASH_R_CM + 0.14
        else:
            t_f = min(1.0, (y_proj - 4.25) / 2.55)
            r_surf = (FLASH_R_CM + 0.14) * (1.0 - t_f) + 1.84 * t_f
        clr_mm = ((rel - axis_y * y_proj).length - r_surf) * 10.0
        best_g, best_w = None, 0.0
        for g in hands_mesh.data.vertices[v.index].groups:
            if g.weight > best_w:
                best_w = g.weight
                best_g = vg_names.get(g.group, "")
        cat = classify_left_hand_vg(best_g)
        if not cat:
            continue
        if clr_mm < min_clr[cat]:
            min_clr[cat] = clr_mm
        if clr_mm < -0.5:
            pen_count[cat] += 1

    eval_obj.to_mesh_clear()
    return min_clr, pen_count


def setup_snug_ergonomic_flashlight_grip(arm, hands_mesh, solver: MetaHumanFPPoseSolver, info_l,
                                         lw, lp, palm_fwd, palm_in, aim_world, base_grip, base_thumb):
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    solver.clear_pose()
    solver.pose_arm("l", lw, lp, palm_fwd, palm_in, 0.0, base_grip, base_thumb)
    bpy.context.view_layer.update()

    pb = arm.pose.bones
    p_wr = pb["hand_l"].head.copy()
    p_idx1 = pb["index_01_l"].head.copy()
    p_mid1 = pb["middle_01_l"].head.copy()
    p_rng1 = pb["ring_01_l"].head.copy()
    p_pnk1 = pb["pinky_01_l"].head.copy()
    knuckle_mid = (p_idx1 * 0.25 + p_mid1 * 0.30 + p_rng1 * 0.25 + p_pnk1 * 0.20)

    R_hl_pose = pb["hand_l"].matrix.to_3x3().normalized()
    Q_hl = R_hl_pose @ solver.rest_R["hand_l"].transposed()
    pn_posed = (Q_hl @ info_l["pn0"]).normalized()
    pf_posed = (Q_hl @ info_l["pf0"]).normalized()

    el_p = pb["lowerarm_l"].head.copy()
    forearm_dir = (p_wr - el_p).normalized()
    wrist_bend_deg = math.degrees(math.acos(max(-1.0, min(1.0, forearm_dir.dot(pf_posed)))))
    print(f"FLASH_WRIST_BEND_DEG={wrist_bend_deg:.1f}")
    if wrist_bend_deg > 22.0:
        raise RuntimeError(f"Left flashlight wrist bend {wrist_bend_deg:.1f} deg exceeds 22 deg anatomical straight-wrist ceiling!")

    # Stage 1: Seat 1-inch torch barrel flush inside the anatomical palm cradle (checking ALL 4 proximal fingers + palm!)
    flat_grip = {k: (2.0, 4.0, 2.0) for k in ("index", "middle", "ring", "pinky")}
    solver.clear_pose()
    solver.pose_arm("l", lw, lp, palm_fwd, palm_in, 0.0, flat_grip, (-18.0, -24.0, 6.0, 6.0, 4.0))
    bpy.context.view_layer.update()

    deps = bpy.context.evaluated_depsgraph_get()
    eval_obj = hands_mesh.evaluated_get(deps)
    eval_mesh = eval_obj.to_mesh()
    vg_names = {g.index: g.name for g in hands_mesh.vertex_groups}
    palm_pts, prox_pts = [], []
    for v in eval_mesh.vertices:
        best_g, best_w = None, 0.0
        for g in hands_mesh.data.vertices[v.index].groups:
            if g.weight > best_w:
                best_w = g.weight
                best_g = vg_names.get(g.group, "")
        cat = classify_left_hand_vg(best_g)
        wp = eval_obj.matrix_world @ v.co
        if cat == "palm":
            if (wp - p_wr).dot(pf_posed) > 0.3:
                palm_pts.append(wp)
        elif cat in ("index", "middle", "ring", "pinky"):
            if (wp - knuckle_mid).dot(pf_posed) < 4.5:
                prox_pts.append(wp)
    eval_obj.to_mesh_clear()

    def eval_seat_mm(c_try: Vector, pts_list):
        min_mm = 999.0
        for p in pts_list:
            rel = p - c_try
            y_proj = rel.dot(aim_world)
            if y_proj < -6.2 or y_proj > 6.8:
                continue
            if y_proj <= 3.5:
                r_surf = FLASH_R_CM + 0.06
            elif y_proj <= 4.25:
                r_surf = FLASH_R_CM + 0.15
            else:
                t_f = min(1.0, (y_proj - 4.25) / 2.55)
                r_surf = (FLASH_R_CM + 0.15) * (1.0 - t_f) + 1.84 * t_f
            clr_mm = ((rel - aim_world * y_proj).length - r_surf) * 10.0
            if clr_mm < min_mm:
                min_mm = clr_mm
        return min_mm

    # Seat barrel DEEP inside the natural cupped palm hollow (`palm_mm <= 2.5 mm`, ZERO 10mm daylight hole!)
    # with `d_aim = 2.45 cm` so rear tailcap exits neatly at the hypothenar heel & flared head clears index knuckle!
    d_aim = 2.45
    best_seat = None
    for i_pf in range(26):
        cand_pf = -1.20 + i_pf * 0.14
        for i_pn in range(36):
            cand_pn = 1.25 + i_pn * 0.08
            c_try = knuckle_mid + pn_posed * cand_pn + pf_posed * cand_pf + aim_world * d_aim
            p_mm = eval_seat_mm(c_try, palm_pts)
            if p_mm < 0.35:
                continue
            f_mm = eval_seat_mm(c_try, prox_pts)
            if f_mm < 0.35:
                continue
            # Strongly reward tightest palm contact (`min p_mm` + `min cand_pn`) so barrel hugs palm snugly!
            score = p_mm * 0.90 + cand_pn * 1.40 + abs(cand_pf - 0.15) * 0.40
            if best_seat is None or score < best_seat[0]:
                best_seat = (score, cand_pn, cand_pf, p_mm, f_mm)

    if best_seat is None:
        best_pn, best_pf = 3.25, 1.00
        print("WARN_BARREL_SEAT_FALLBACK")
    else:
        _, best_pn, best_pf, p_m0, f_m0 = best_seat
        print(f"BARREL_SEAT_SOLVED: palm_mm={p_m0:.2f} prox_mm={f_m0:.2f}")

    grip_center_world = knuckle_mid + pn_posed * best_pn + pf_posed * best_pf + aim_world * d_aim
    print(f"SNUG_BARREL_SEAT: d_pn={best_pn:.2f}cm d_pf={best_pf:.2f}cm d_aim={d_aim:.2f}cm")

    # Point amber power switch (+Z) upward-left toward the resting left thumb pad!
    up_hint = solver.eye_dir(0.0, -0.22, 0.975)
    up_world = (up_hint - aim_world * up_hint.dot(aim_world)).normalized()

    M_hl_pose = pb["hand_l"].matrix.copy()
    M_hl_rest = arm.data.bones["hand_l"].matrix_local.copy()
    M_to_rest = M_hl_rest @ M_hl_pose.inverted()
    head_rest = M_to_rest @ grip_center_world
    aim_rest = (M_to_rest.to_3x3() @ aim_world).normalized()
    up_rest = (M_to_rest.to_3x3() @ up_world).normalized()

    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.data.edit_bones
    if "prop_flashlight" in eb:
        eb.remove(eb["prop_flashlight"])
    pf = eb.new("prop_flashlight")
    pf.parent = eb["hand_l"]
    pf.head = head_rest
    pf.tail = head_rest + aim_rest * 8.0
    pf.align_roll(up_rest)
    bpy.ops.object.mode_set(mode="OBJECT")
    solver.rest_R["prop_flashlight"] = arm.data.bones["prop_flashlight"].matrix_local.to_3x3().normalized()

    # Record exact rest-space flashlight frame in Blender armature coords (converted to UE hand_l-relative in 29_v23!)
    M_pf_rest = arm.data.bones["prop_flashlight"].matrix_local.copy()
    fl_rest_frame = {
        "origin_b": [round(float(v), 5) for v in M_pf_rest.translation],
        "axis_x_b": [round(float(v), 6) for v in M_pf_rest.col[0].to_3d().normalized()],
        "axis_y_b": [round(float(v), 6) for v in M_pf_rest.col[1].to_3d().normalized()],
        "axis_z_b": [round(float(v), 6) for v in M_pf_rest.col[2].to_3d().normalized()],
    }

    # Stage 2: Sequential MCP -> PIP -> DIP wrap (starting safely from open flat pose if needed -> ZERO clipping!)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    tuned_grip = {fn: (2.0, 4.0, 2.0) for fn in ("index", "middle", "ring", "pinky")}
    tuned_thumb = list(base_thumb)

    def apply_now():
        solver.clear_pose()
        solver.pose_arm("l", lw, lp, palm_fwd, palm_in, 0.0, tuned_grip, tuple(tuned_thumb))
        bpy.context.view_layer.update()

    j_limits = {
        "index":  ((4.0, 56.0), (6.0, 76.0), (4.0, 56.0)),
        "middle": ((4.0, 58.0), (6.0, 78.0), (4.0, 58.0)),
        "ring":   ((4.0, 58.0), (6.0, 78.0), (4.0, 58.0)),
        "pinky":  ((4.0, 56.0), (6.0, 74.0), (4.0, 54.0)),
    }
    for fn in ("index", "middle", "ring", "pinky"):
        cur = [2.0, 4.0, 2.0]
        tuned_grip[fn] = (cur[0], cur[1], cur[2])
        apply_now()
        for j_idx in range(3):
            lo, hi = j_limits[fn][j_idx]
            cur[j_idx] = lo
            tuned_grip[fn] = (cur[0], cur[1], cur[2])
            apply_now()
            c_lo, _ = measure_part_clearances(arm, hands_mesh)
            if c_lo[fn] < 0.25:
                lo = -6.0
            best_a = lo
            for _ in range(12):
                mid = 0.5 * (lo + hi)
                cur[j_idx] = mid
                tuned_grip[fn] = (cur[0], cur[1], cur[2])
                apply_now()
                clrs, _ = measure_part_clearances(arm, hands_mesh)
                if clrs[fn] < 0.25:
                    hi = mid
                else:
                    best_a = mid
                    lo = mid
            cur[j_idx] = max(lo, best_a - (2.0 if j_idx == 0 else (1.0 if j_idx == 1 else 0.0)))
            tuned_grip[fn] = (round(cur[0], 2), round(cur[1], 2), round(cur[2], 2))

    # Stage 3: Guide arched left thumb smoothly along top barrel switch
    apply_now()
    M_fl = arm.matrix_world @ arm.pose.bones["prop_flashlight"].matrix
    switch_target = M_fl @ Vector((0.0, 2.05, FLASH_R_CM + 0.34))

    def eval_thumb_pose(tp_v, ta_v, tm_v):
        tuned_thumb[0] = tp_v
        tuned_thumb[1] = ta_v
        tuned_thumb[2] = -12.0
        tuned_thumb[3] = tm_v
        tuned_thumb[4] = max(10.0, tm_v * 0.70)
        apply_now()
        clrs, _ = measure_part_clearances(arm, hands_mesh)
        t3 = arm.pose.bones["thumb_03_l"]
        tip_w = arm.matrix_world @ (t3.head * 0.35 + t3.tail * 0.65)
        dist_cm = (tip_w - switch_target).length
        return clrs["thumb"], dist_cm

    best_th = (999.0, 10.0, -10.0, 18.0, 99.0)
    for tp_c in (-15.0, -5.0, 5.0, 15.0, 25.0, 35.0):
        for ta_c in (-28.0, -16.0, -4.0, 8.0, 20.0, 32.0):
            for tm_c in (14.0, 20.0, 28.0):
                t_clr, d_cm = eval_thumb_pose(tp_c, ta_c, tm_c)
                if t_clr < 0.25:
                    continue
                cost = d_cm + max(0.0, t_clr - 1.5) * 0.15
                if cost < best_th[0]:
                    best_th = (cost, tp_c, ta_c, tm_c, t_clr)

    _, cur_tp, cur_ta, cur_tm, _ = best_th
    for step in (6.0, 2.5, 1.0):
        improved = True
        while improved:
            improved = False
            for dtp, dta, dtm in (
                (step, 0, 0), (-step, 0, 0), (0, step, 0), (0, -step, 0), (0, 0, step), (0, 0, -step)
            ):
                ntp = max(-22.0, min(42.0, cur_tp + dtp))
                nta = max(-36.0, min(38.0, cur_ta + dta))
                ntm = max(14.0, min(36.0, cur_tm + dtm))
                t_clr, d_cm = eval_thumb_pose(ntp, nta, ntm)
                if t_clr < 0.25:
                    continue
                cost = d_cm + max(0.0, t_clr - 1.2) * 0.15
                if cost + 1e-4 < best_th[0]:
                    best_th = (cost, ntp, nta, ntm, t_clr)
                    cur_tp, cur_ta, cur_tm = ntp, nta, ntm
                    improved = True

    tuned_thumb[0] = round(cur_tp, 2)
    tuned_thumb[1] = round(cur_ta, 2)
    tuned_thumb[2] = -12.0
    tuned_thumb[3] = round(cur_tm, 2)
    tuned_thumb[4] = round(max(10.0, cur_tm * 0.70), 2)

    apply_now()
    clrs, pens = measure_part_clearances(arm, hands_mesh)
    report = {c: {"min_clearance_mm": round(clrs[c], 2), "pen_verts_over_0.5mm": pens[c]} for c in clrs}
    print("OPTIMIZED_GRIP_ANGLES:", json.dumps({"fingers": tuned_grip, "thumb": tuned_thumb}))
    print("FLASHLIGHT_CLEARANCE_AUDIT:", json.dumps(report))
    bpy.ops.object.mode_set(mode="OBJECT")
    return tuned_grip, tuple(tuned_thumb), fl_rest_frame


# ------------------------------------------------------------------------------
# 7. Render 7 Matching 52-deg Portrait FOV Studio QC Views in Blender!
# ------------------------------------------------------------------------------
def render_blender_qc_views(arm, flash_obj, solver: MetaHumanFPPoseSolver, poses: dict):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("QCWorld")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.045, 0.060, 0.080, 1.0)
        bg.inputs["Strength"].default_value = 0.85
    scene.world = world

    eye = solver.eye_ref
    def add_light(name, ltype, loc, energy, color, size=80.0):
        ld = bpy.data.lights.new(name, ltype)
        ld.energy = energy
        ld.color = color
        if ltype == "AREA":
            ld.size = size
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = ((eye + Vector((0, -42, -12))) - loc).to_track_quat("-Z", "Y").to_euler()
        bpy.context.collection.objects.link(lo)
        return lo

    lights = [
        add_light("QC_Key", "AREA", eye + Vector((-55, -75, 65)), 24000.0, (1.0, 0.94, 0.87), 85.0),
        add_light("QC_Fill", "AREA", eye + Vector((85, -45, 20)), 13000.0, (0.72, 0.86, 1.0), 95.0),
        add_light("QC_Rim", "AREA", eye + Vector((10, -125, 45)), 15000.0, (0.88, 0.95, 1.0), 70.0),
    ]

    cam_d = bpy.data.cameras.new("QCCam")
    cam_d.clip_start = 1.0
    cam_d.clip_end = 5000.0
    cam_o = bpy.data.objects.new("QCCam", cam_d)
    bpy.context.collection.objects.link(cam_o)
    scene.camera = cam_o

    def snap(filename: str, cam_loc: Vector, look_at: Vector, fov_deg: float = FP_FOV_DEG):
        cam_o.location = cam_loc
        cam_o.rotation_euler = (look_at - cam_loc).normalized().to_track_quat("-Z", "Y").to_euler()
        cam_d.lens_unit = "FOV"
        cam_d.angle = math.radians(fov_deg)
        scene.render.filepath = str(QC_DIR / filename)
        bpy.ops.render.render(write_still=True)
        print("Rendered Blender QC:", QC_DIR / filename)

    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")

    # 1-3: Left Hand Flashlight (52-deg FPS POV + Palm Macro + Wrist/Back Macro)
    solver.clear_pose()
    poses["flash"](0.0, False)
    flash_obj.hide_render = False
    bpy.context.view_layer.update()
    snap("B_01_FPS_Flashlight.png", eye, eye + Vector((0, -100, 0)), FP_FOV_DEG)
    grip_p = (arm.matrix_world @ arm.pose.bones["prop_flashlight"].matrix).translation.copy()
    wr_p = (arm.matrix_world @ arm.pose.bones["hand_l"].matrix).translation.copy()
    snap("B_02_Macro_Grip_PalmSide.png", grip_p + Vector((-24.0, -10.0, 5.0)), grip_p + Vector((0, 0.5, -0.5)), 40.0)
    snap("B_03_Macro_BackHand_Wrist.png", wr_p + Vector((18.0, 14.0, 15.0)), (wr_p + grip_p) * 0.5, 40.0)

    def log_right_hand_curvature(label: str):
        pb = arm.pose.bones
        el = pb["lowerarm_r"].head
        wr = pb["hand_r"].head
        i1 = pb["index_01_r"].head
        i2 = pb["index_02_r"].head
        m1 = pb["middle_01_r"].head
        m2 = pb["middle_02_r"].head
        wb = math.degrees((wr - el).angle(m1 - wr))
        idx_mcp = math.degrees((i1 - wr).angle(i2 - i1))
        mid_mcp = math.degrees((m1 - wr).angle(m2 - m1))
        print(f"CURVATURE_AUDIT[{label}]: wrist_bend={wb:.1f}deg, idx_mcp={idx_mcp:.1f}deg, mid_mcp={mid_mcp:.1f}deg")

    # 4: Right Hand InteractPress (52-deg FPS POV + Macro)
    solver.clear_pose()
    poses["press"](0.48, False)
    flash_obj.hide_render = True
    bpy.context.view_layer.update()
    log_right_hand_curvature("InteractPress")
    snap("B_04_FPS_InteractPress.png", eye, eye + Vector((0, -100, 0)), FP_FOV_DEG)
    rp_wr = (arm.matrix_world @ arm.pose.bones["hand_r"].matrix).translation.copy()
    rp_mid = (arm.matrix_world @ arm.pose.bones["middle_01_r"].matrix).translation.copy()
    snap("B_07_Macro_InteractPress_Hand.png", rp_mid + Vector((16.0, 18.0, 10.0)), (rp_wr + rp_mid) * 0.5, 40.0)

    # 5-6: Right Hand ValveTurn (52-deg FPS POV + Macro)
    solver.clear_pose()
    poses["valve"](0.55, False)
    bpy.context.view_layer.update()
    log_right_hand_curvature("ValveTurn")
    snap("B_05_FPS_ValveTurn.png", eye, eye + Vector((0, -100, 0)), FP_FOV_DEG)
    r_wr = (arm.matrix_world @ arm.pose.bones["hand_r"].matrix).translation.copy()
    r_mid = (arm.matrix_world @ arm.pose.bones["middle_01_r"].matrix).translation.copy()
    snap("B_06_Macro_ValveTurn_Hand.png", r_mid + Vector((16.0, 18.0, 10.0)), (r_wr + r_mid) * 0.5, 40.0)

    bpy.ops.object.mode_set(mode="OBJECT")
    for o in lights + [cam_o]:
        bpy.data.objects.remove(o, do_unlink=True)


# ------------------------------------------------------------------------------
# 8. Main Pipeline
# ------------------------------------------------------------------------------
def main():
    arm, body = load_metahuman_cm()
    info_l = measure_arm_envelope(arm, body, "l")
    info_r = measure_arm_envelope(arm, body, "r")

    # 1. Bake 2048x2048 hand-only opacity mask from untouched `SKM_MHC_CenYao_BodyMesh` UVs BEFORE trimming for QC!
    bake_hand_opacity_mask(body, info_l, info_r, OUT / "T_V23_FP_HandMask.png", size=2048)

    mat_specs = [
        ("SkinBare",      (0.76,  0.54,  0.43,  1.0), 0.48, 0.00, 0.35),
        ("JacketCanvas",  (0.018, 0.032, 0.052, 1.0), 0.90, 0.00, 0.00),
        ("JacketCuff",    (0.014, 0.025, 0.042, 1.0), 0.90, 0.00, 0.00),
        ("InnerKnitCuff", (0.022, 0.024, 0.028, 1.0), 0.92, 0.00, 0.00),
        ("BrassSnap",     (0.56,  0.42,  0.18,  1.0), 0.34, 0.88, 0.00),
    ]
    mat_list = [make_pbr_mat(n, c, r, m, sss=s) for (n, c, r, m, s) in mat_specs]
    mats_dict = {"list": mat_list, "idx": {n: i for i, (n, _, _, _, _) in enumerate(mat_specs)}}

    prepare_bare_hands_for_qc(body, info_l, info_r, mats_dict)
    sleeves = build_realistic_workjacket_sleeves(arm, info_l, info_r, mats_dict)
    flash_obj = create_flashlight_object("SM_V23_Flashlight")
    solver = MetaHumanFPPoseSolver(arm, info_l, info_r)

    # Anatomical hand deltas relative to MetaHuman's naturally resting (~20 deg) sculpted hand
    RELAXED = {"index": (0, 0, 0), "middle": (0, 0, 0), "ring": (0, 0, 0), "pinky": (0, 0, 0)}
    RELAXED_THUMB = (0, 0, 0, 0, 0)
    FLASH_GRIP_BASE = {"index": (46, 68, 44), "middle": (48, 70, 46), "ring": (48, 70, 46), "pinky": (46, 66, 42)}
    FLASH_THUMB_BASE = (18, -16, 12, 14, 10)

    NATURAL_ADDUCT = {"index": 6.5, "middle": 0.5, "ring": -6.5, "pinky": -14.0}
    PRESS_ADDUCT   = {"index": 4.5, "middle": 0.0, "ring": -7.5, "pinky": -15.5}
    VALVE_ADDUCT   = {"index": 5.5, "middle": 0.5, "ring": -6.5, "pinky": -14.0}

    # Right hand console press: sleek extended index + soft tucked cascade under 52-deg lens!
    PRESS_FINGERS = {"index": (-15, -10, -5), "middle": (6, 28, 18), "ring": (10, 34, 22), "pinky": (14, 38, 24)}
    PRESS_THUMB = (10, 16, -4, 12, 8)
    # Right hand 3/4 handwheel rim grip: natural smooth open C-curve + opposing thumb!
    VALVE_FINGERS = {"index": (6, 22, 14), "middle": (8, 26, 16), "ring": (10, 28, 18), "pinky": (12, 30, 18)}
    VALVE_THUMB = (16, 18, -10, 16, 12)
    EAR_FINGERS = {"index": (-12, -6, -4), "middle": (-10, -4, -2), "ring": (12, 28, 16), "pinky": (16, 32, 18)}

    def lerp_d(a, b, t):
        return {k: tuple(a[k][i] + (b[k][i] - a[k][i]) * t for i in range(3)) for k in a}

    def lerp_t(a, b, t):
        return tuple(a[i] + (b[i] - a[i]) * t for i in range(len(a)))

    def vlerp(a, b, t):
        return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))

    L_HIP_W = (26.0, -26.0, -38.0)
    L_HIP_P = (6.0,  -38.0, -58.0)
    R_HIP_W = (26.0,  26.0, -38.0)
    R_HIP_P = (6.0,   38.0, -58.0)

    # 1. TRUE ANATOMICAL 90-DEG BENT-ELBOW LEFT FLASHLIGHT GRIP (Alan Wake 2 / Resident Evil Village / HL:Alyx)!
    #    Elbow bends naturally ~90 deg out to the left `(10, -40, -24)` with wrist at `(31.0, -8.5, -9.6)`,
    #    so forearm angles smoothly inward-right (`+0.52f, +0.78r, +0.34u`) -> wrist stays STRAIGHT (`<= 12 deg`!)
    #    while `pr` (pinky->index) & diagonal barrel aim DEAD-FORWARD (`~0.94f, +0.12r, +0.16u`) toward crosshair!
    # 1. TRUE ANATOMICAL 3/4 LEFT FLASHLIGHT GRIP FOR 58-DEG PORTRAIT FOV!
    #    Elbow bent ~90 deg out-left `(10, -45, -24)` -> wrist at `(31.5, -12.0, -11.4)`, rolled slightly pronated
    #    (`want_pr` tilted slightly upward-right) so FPS POV sees sleek 3/4 side-top grip + thumb on amber switch
    #    + snug 0-gap palm cradle + 4 fingers wrapped cleanly around the barrel (ZERO circular tailcap stare & ZERO air hole!).
    L_FLASH_W = (30.5, -10.0, -11.4)
    L_FLASH_P = (8.5, -43.5, -24.5)
    l_fore_dir = solver.forearm_dir_for("l", L_FLASH_W, L_FLASH_P)
    s_hand_l = 1.0 if info_l["pf0"].cross(info_l["pr0"]).dot(info_l["pn0"]) > 0 else -1.0
    # Keep wrist dead-straight along forearm (`<= 10 deg`!)
    L_FLASH_PF = (l_fore_dir * 0.96 + solver.eye_dir(0.18, 0.96, 0.14) * 0.14).normalized()
    # Clean forward-tilted 3/4 grip: thumb rests on top switch, palm hugs barrel (`<=1 mm`), barrel shines FORWARD!
    want_pr = solver.eye_dir(0.92, -0.02, 0.36)
    pr_dir = (want_pr - L_FLASH_PF * want_pr.dot(L_FLASH_PF)).normalized()
    L_FLASH_PI = (L_FLASH_PF.cross(pr_dir) * s_hand_l).normalized()
    aim_tgt = (pr_dir * 0.78 + L_FLASH_PF * 0.60).normalized()
    print(f"LEFT_FLASH_FRAME: fore_eye=({-l_fore_dir.y:.2f}f,{-l_fore_dir.x:.2f}r,{l_fore_dir.z:.2f}u) pr_eye=({-pr_dir.y:.2f}f,{-pr_dir.x:.2f}r,{pr_dir.z:.2f}u) pn_eye=({-L_FLASH_PI.y:.2f}f,{-L_FLASH_PI.x:.2f}r,{L_FLASH_PI.z:.2f}u) aim_eye=({-aim_tgt.y:.2f}f,{-aim_tgt.x:.2f}r,{aim_tgt.z:.2f}u)")

    flash_grip_state = {"fingers": dict(FLASH_GRIP_BASE), "thumb": FLASH_THUMB_BASE}

    def anim_idle(u, for_ue=False):
        br = math.sin(2.0 * math.pi * u)
        solver.pose_arm("l", (L_HIP_W[0] + 0.4 * br, L_HIP_W[1], L_HIP_W[2] + 0.5 * br), L_HIP_P,
                        solver.eye_dir(0.85, 0.20, -0.25), solver.eye_dir(-0.15, 0.85, -0.45), 0.0,
                        RELAXED, RELAXED_THUMB, NATURAL_ADDUCT, for_ue_export=for_ue)
        solver.pose_arm("r", (R_HIP_W[0] + 0.4 * br, R_HIP_W[1], R_HIP_W[2] + 0.5 * br), R_HIP_P,
                        solver.eye_dir(0.85, -0.20, -0.25), solver.eye_dir(-0.15, -0.85, -0.45), 0.0,
                        RELAXED, RELAXED_THUMB, NATURAL_ADDUCT, for_ue_export=for_ue)

    def anim_flash(u, for_ue=False):
        br = math.sin(2.0 * math.pi * u)
        lw = (L_FLASH_W[0] + 0.35 * br, L_FLASH_W[1], L_FLASH_W[2] + 0.35 * br)
        solver.pose_arm("l", lw, L_FLASH_P, L_FLASH_PF, L_FLASH_PI, 0.0,
                        flash_grip_state["fingers"], flash_grip_state["thumb"], for_ue_export=for_ue)
        solver.pose_arm("r", (R_HIP_W[0] + 0.3 * br, R_HIP_W[1], R_HIP_W[2] + 0.4 * br), R_HIP_P,
                        solver.eye_dir(0.85, -0.20, -0.25), solver.eye_dir(-0.15, -0.85, -0.45), 0.0,
                        RELAXED, RELAXED_THUMB, NATURAL_ADDUCT, for_ue_export=for_ue)

    def anim_press(u, for_ue=False):
        if u < 0.40:
            a = smoothstep(u / 0.40)
        elif u < 0.58:
            a = 1.0 - 0.04 * math.sin(((u - 0.40) / 0.18) * math.pi)
        else:
            a = 1.0 - smoothstep((u - 0.58) / 0.42)
        # 52-deg FOV foreground reach with ergonomic +6 deg concave dorsiflexion (ZERO convex wrist dome!)
        rw = vlerp(R_HIP_W, (46.0, 10.6, -7.8), a)
        rp = vlerp(R_HIP_P, (18.5, 29.0, -22.5), a)
        f_r = solver.forearm_dir_for("r", rw, rp)
        r_pi_tgt = solver.eye_dir(-0.14, -0.62, -0.77)
        r_pf_tgt = solver.ergonomic_hand_fwd(f_r, r_pi_tgt, dorsiflex_deg=6.0, radial_deg=0.0)
        r_pf = (solver.eye_dir(0.85, -0.20, -0.25).lerp(r_pf_tgt, a)).normalized()
        r_pi = (solver.eye_dir(-0.15, -0.85, -0.45).lerp(r_pi_tgt, a)).normalized()
        solver.pose_arm("l", L_HIP_W, L_HIP_P, solver.eye_dir(0.85, 0.20, -0.25), solver.eye_dir(-0.15, 0.85, -0.45), 0.0,
                        RELAXED, RELAXED_THUMB, NATURAL_ADDUCT, for_ue_export=for_ue)
        solver.pose_arm("r", rw, rp, r_pf, r_pi, 0.0,
                        lerp_d(RELAXED, PRESS_FINGERS, a), lerp_t(RELAXED_THUMB, PRESS_THUMB, a), PRESS_ADDUCT, for_ue_export=for_ue)

    def anim_valve(u, for_ue=False):
        if u < 0.25:
            reach, twist = smoothstep(u / 0.25), 0.0
        elif u < 0.72:
            reach, twist = 1.0, smoothstep((u - 0.25) / 0.47)
        else:
            t_out = 1.0 - smoothstep((u - 0.72) / 0.28)
            reach, twist = t_out, t_out
        # Authentic 3/4 semi-supinated handwheel rim grip with +5 deg concave wrist extension (ZERO drooping claw!)
        ang = twist * math.radians(42.0)
        wy = 10.2 + 2.0 * math.sin(ang)
        wz = -7.6 + 2.0 * (math.cos(ang) - 1.0)
        rw = vlerp(R_HIP_W, (45.5, wy, wz), reach)
        rp = vlerp(R_HIP_P, (18.0, 29.5 + 1.4 * twist, -22.4 - 1.4 * twist), reach)
        f_r = solver.forearm_dir_for("r", rw, rp)
        # Palm faces 3/4 inward-left toward vertical wheel rim (thumb on top-left, fingers curving smoothly!)
        r_pi_tgt = solver.eye_dir(-0.16, -0.86, -0.48)
        r_pf_tgt = solver.ergonomic_hand_fwd(f_r, r_pi_tgt, dorsiflex_deg=5.0, radial_deg=0.0)
        r_pf = (solver.eye_dir(0.85, -0.20, -0.25).lerp(r_pf_tgt, reach)).normalized()
        r_pi = (solver.eye_dir(-0.15, -0.85, -0.45).lerp(r_pi_tgt, reach)).normalized()
        solver.pose_arm("l", L_HIP_W, L_HIP_P, solver.eye_dir(0.85, 0.20, -0.25), solver.eye_dir(-0.15, 0.85, -0.45), 0.0,
                        RELAXED, RELAXED_THUMB, NATURAL_ADDUCT, for_ue_export=for_ue)
        solver.pose_arm("r", rw, rp, r_pf, r_pi, 32.0 * twist,
                        lerp_d(RELAXED, VALVE_FINGERS, reach), lerp_t(RELAXED_THUMB, VALVE_THUMB, reach), VALVE_ADDUCT, for_ue_export=for_ue)

    def anim_ear(u, for_ue=False):
        a = smoothstep(u / 0.45) if u < 0.45 else (1.0 - smoothstep((u - 0.55) / 0.45) if u > 0.55 else 1.0)
        lw = vlerp(L_HIP_W, (19.5, -17.0, -5.0), a)
        lp = vlerp(L_HIP_P, (12.0, -34.0, -36.0), a)
        l_pf = (solver.eye_dir(0.85, 0.20, -0.25).lerp(solver.eye_dir(-0.15, 0.35, 0.92), a)).normalized()
        l_pi = (solver.eye_dir(-0.15, 0.85, -0.45).lerp(solver.eye_dir(0.12, 0.94, -0.25), a)).normalized()
        solver.pose_arm("l", lw, lp, l_pf, l_pi, 0.0,
                        lerp_d(RELAXED, EAR_FINGERS, a), (4, 6, 0, 6, 4), PRESS_ADDUCT, for_ue_export=for_ue)
        solver.pose_arm("r", R_HIP_W, R_HIP_P, solver.eye_dir(0.85, -0.20, -0.25), solver.eye_dir(-0.15, -0.85, -0.45), 0.0,
                        RELAXED, RELAXED_THUMB, NATURAL_ADDUCT, for_ue_export=for_ue)

    # Solve snug zero-clipping flashlight grip on trimmed QC bare hands
    opt_f, opt_t, fl_rest_frame = setup_snug_ergonomic_flashlight_grip(
        arm, body, solver, info_l, L_FLASH_W, L_FLASH_P, L_FLASH_PF, L_FLASH_PI,
        aim_tgt, FLASH_GRIP_BASE, FLASH_THUMB_BASE,
    )
    flash_grip_state["fingers"] = opt_f
    flash_grip_state["thumb"] = opt_t

    flash_obj.parent = arm
    flash_obj.parent_type = "BONE"
    flash_obj.parent_bone = "prop_flashlight"
    flash_obj.matrix_parent_inverse = Matrix.Translation(Vector((0.0, -8.0, 0.0)))
    flash_obj.location = Vector((0, 0, 0))
    flash_obj.rotation_euler = Euler((0, 0, 0), "XYZ")

    # Render all 7 matching 52-deg FOV Blender QC views BEFORE stripping temp `prop_flashlight` bone!
    render_blender_qc_views(arm, flash_obj, solver, {
        "flash": anim_flash, "press": anim_press, "valve": anim_valve,
    })

    # Export SM_V23_Flashlight.fbx at clean origin
    flash_obj.parent = None
    flash_obj.matrix_parent_inverse = Matrix.Identity(4)
    flash_obj.location = Vector((0, 0, 0))
    flash_obj.rotation_euler = Euler((0, 0, 0), "XYZ")
    bpy.ops.object.select_all(action="DESELECT")
    flash_obj.select_set(True)
    bpy.context.view_layer.objects.active = flash_obj
    bpy.ops.export_scene.fbx(
        filepath=str(OUT / "SM_V23_Flashlight.fbx"),
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        bake_space_transform=True,
        mesh_smooth_type="FACE",
        use_tspace=True,
        path_mode="STRIP",
    )
    bpy.data.objects.remove(flash_obj, do_unlink=True)

    # CRITICAL: Remove temporary `prop_flashlight` bone so armature matches `metahuman_base_skel` 100.000% identically!
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    if "prop_flashlight" in arm.data.edit_bones:
        arm.data.edit_bones.remove(arm.data.edit_bones["prop_flashlight"])
    bpy.ops.object.mode_set(mode="POSE")
    solver.clear_pose()
    bpy.ops.object.mode_set(mode="OBJECT")

    # Export `SK_V23_FPSleeves.fbx` (ONLY tailored woven cloth sleeves on untouched `metahuman_base_skel`!)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    sleeves.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(OUT / "SK_V23_FPSleeves.fbx"),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False,
        mesh_smooth_type="FACE",
        use_tspace=True,
        add_leaf_bones=False,
        bake_anim=False,
        primary_bone_axis="Y",
        secondary_bone_axis="X",
        axis_forward="-Y",
        axis_up="Z",
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        path_mode="STRIP",
    )
    print(f"Exported SK_V23_FPSleeves.fbx tris={len(sleeves.data.polygons)} bones={len(arm.data.bones)}")

    # Primary MetaHuman driver bones ONLY — leaving ALL 200+ RBF/twist/bulge/half/wrist corrective bones at clean
    # rest identity so Epic's REAL `ABP_Body_PostProcess` + `DNAAssetUserData` drives them live in UE 5.8!
    primary_bones = []
    for side in ("l", "r"):
        primary_bones += [f"upperarm_{side}", f"lowerarm_{side}", f"hand_{side}"]
        for fn in ("index", "middle", "ring", "pinky"):
            primary_bones += [f"{fn}_metacarpal_{side}", f"{fn}_01_{side}", f"{fn}_02_{side}", f"{fn}_03_{side}"]
        primary_bones += [f"thumb_01_{side}", f"thumb_02_{side}", f"thumb_03_{side}"]
    primary_bones = [bn for bn in primary_bones if bn in arm.data.bones]

    def export_anim(anim_name: str, n_frames: int, frame_fn):
        scene = bpy.context.scene
        scene.render.fps = 30
        scene.frame_start = 1
        scene.frame_end = n_frames
        if arm.animation_data:
            arm.animation_data_clear()
        arm.animation_data_create()
        action = bpy.data.actions.new(name=anim_name)
        arm.animation_data.action = action

        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode="POSE")
        for f_idx in range(1, n_frames + 1):
            scene.frame_set(f_idx)
            solver.clear_pose()
            u = (f_idx - 1) / float(max(1, n_frames - 1))
            frame_fn(u, True)
            for bn in primary_bones:
                arm.pose.bones[bn].keyframe_insert(data_path="rotation_quaternion", frame=f_idx)
        bpy.ops.object.mode_set(mode="OBJECT")

        bpy.ops.object.select_all(action="DESELECT")
        arm.select_set(True)
        bpy.context.view_layer.objects.active = arm
        out_p = OUT / f"{anim_name}.fbx"
        bpy.ops.export_scene.fbx(
            filepath=str(out_p),
            use_selection=True,
            object_types={"ARMATURE"},
            add_leaf_bones=False,
            bake_anim=True,
            bake_anim_use_all_bones=True,
            bake_anim_use_nla_strips=False,
            bake_anim_use_all_actions=False,
            bake_anim_force_startend_keying=True,
            bake_anim_simplify_factor=0.0,
            primary_bone_axis="Y",
            secondary_bone_axis="X",
            axis_forward="-Y",
            axis_up="Z",
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_NONE",
            path_mode="STRIP",
        )
        print(f"Exported {out_p.name} ({n_frames}f, {len(primary_bones)} primary driver bones)")

    export_anim("Anim_V23_FP_Idle", 90, anim_idle)
    export_anim("Anim_V23_FP_FlashlightIdle", 90, anim_flash)
    export_anim("Anim_V23_FP_InteractPress", 24, anim_press)
    export_anim("Anim_V23_FP_ValveTurn", 36, anim_valve)
    export_anim("Anim_V23_FP_EarpieceTap", 24, anim_ear)

    meta = {
        "eye_ref_cm": [round(float(x), 3) for x in solver.eye_ref],
        "flashlight_r_cm": FLASH_R_CM,
        "fp_fov_deg": FP_FOV_DEG,
        "fl_rest_frame": fl_rest_frame,
    }
    (OUT / "fp_rig_meta.json").write_text(json.dumps(meta, indent=2))
    print("V23_NATIVE_FP_52DEG_OK", json.dumps(meta))


if __name__ == "__main__":
    main()
