#!/usr/bin/env python3
"""Procedural high-craft Blender builders for the 5 Seventh Nursery narrative handheld props:
  1. SM_V40_Prop_ClothWhale   (Kid01_XiaoSui — handmade indigo/oatmeal stuffed cloth whale plushie)
  2. SM_V40_Prop_PictureBook  (Kid02_XiaoNan — open illustrated marine/constellation hardcover storybook)
  3. SM_V40_Prop_OrigamiStar  (Kid03_YanYan  — 3D puffed five-pointed lucky paper star)
  4. SM_V40_Prop_WoodBlock    (Kid05_XiaMi   — chamfered honey-birch nursery toy block with star emblem)
  5. SM_V40_Prop_Crayon       (Kid06_AZhao   — vermilion wax crayon with classic twin-stripe paper wrapper)

Each builder creates a clean local-space Blender mesh centered near origin (meters) so it can be
positioned with 0.0mm precision against real evaluated MetaHuman hands inside each child's scene,
baked into exact Character-Root space, and exported with identical UE FBX conventions.
"""
import math
import bpy
import bmesh
from mathutils import Vector, Matrix


def build_cloth_whale_mesh(name: str = "SM_V40_Prop_ClothWhale"):
    """Handmade stuffed cloth beluga/whale plushie (~21.5 cm long along +X, ~10.8 cm wide Y, ~10.2 cm tall Z).
    +X = cute rounded whale forehead/melon, -X = tapered tail + upturned twin flukes, +Z = indigo back, -Z = oatmeal belly.
    """
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.verify()

    # 1. Plump sculpted lofted whale body (22 longitudinal rings x 24 radial segs)
    n_u, n_v = 22, 24
    # Profile along u in [0..1] (0 = snout/forehead at +0.105m, 1 = tail tip base at -0.105m)
    rings = []
    for iu in range(n_u + 1):
        u = iu / float(n_u)
        # x runs from +0.102 (rounded nose) down to -0.095 (slender tail peduncle)
        x = 0.102 - u * 0.197
        # Smooth organic whale profile: plump melon dome at u~0.24, tapering gracefully toward tail!
        if u < 0.28:
            t = u / 0.28
            s = math.sin(t * math.pi * 0.5) ** 0.72
            rx = 0.056 * s
            rz_top = 0.054 * s
            rz_bot = 0.044 * s
            z_ctr = 0.002 * (1.0 - t)
        else:
            t = (u - 0.28) / 0.72
            s = (1.0 - t * 0.84) ** 1.15
            rx = 0.056 * s
            rz_top = 0.054 * s * (1.0 - 0.15 * t)
            rz_bot = 0.044 * s * (1.0 - 0.18 * t)
            # Gentle cute upward curve of the tail peduncle!
            z_ctr = 0.024 * (t ** 1.8)

        row = []
        for iv in range(n_v):
            a = (iv / float(n_v)) * 2.0 * math.pi  # 0 = +Y right flank, pi/2 = +Z back, pi = -Y left flank, 3pi/2 = -Z belly
            ca, sa = math.cos(a), math.sin(a)
            py = ca * max(rx, 0.004)
            pz = z_ctr + (sa * rz_top if sa >= 0.0 else sa * rz_bot)
            # Flatten belly very slightly so plushie feels stuffed & huggable
            if sa < -0.5:
                pz += 0.004 * (-sa - 0.5)
            vtx = bm.verts.new((x, py, pz))
            # UV: v_img = 0.52 right at equator (sa=0), 0.10 at top back (sa=+1), 0.92 at belly bottom (sa=-1)!
            v_img = 0.52 - 0.42 * sa
            u_tex = 0.08 + u * 0.84
            row.append((vtx, u_tex, 1.0 - v_img))
        rings.append(row)

    for iu in range(n_u):
        for iv in range(n_v):
            niv = (iv + 1) % n_v
            v00, u00, w00 = rings[iu][iv]
            v01, u01, w01 = rings[iu][niv]
            v11, u11, w11 = rings[iu + 1][niv]
            v10, u10, w10 = rings[iu + 1][iv]
            f = bm.faces.new((v00, v01, v11, v10))
            f.smooth = True
            for lp, uv in zip(f.loops, ((u00, w00), (u01, w01), (u11, w11), (u10, w10))):
                lp[uv_l].uv = uv

    # Cap snout (+X) and tail peduncle (-X) cleanly
    nose_c = bm.verts.new((0.106, 0.0, 0.002))
    tail_c = bm.verts.new((-0.098, 0.0, 0.025))
    for iv in range(n_v):
        niv = (iv + 1) % n_v
        fn = bm.faces.new((rings[0][niv][0], rings[0][iv][0], nose_c))
        fn.smooth = True
        for lp in fn.loops:
            lp[uv_l].uv = (0.10, 0.52)
        ft = bm.faces.new((rings[-1][iv][0], rings[-1][niv][0], tail_c))
        ft.smooth = True
        for lp in ft.loops:
            lp[uv_l].uv = (0.90, 0.72)

    # 2. Cute side flippers (left & right indigo fabric fins) + forked upturned tail flukes!
    def add_stuffed_fin(pts_center, widths, thicks, v_uv_center=0.78):
        n_s = len(pts_center)
        f_rings = []
        for i in range(n_s):
            p = pts_center[i]
            tan = (pts_center[min(n_s - 1, i + 1)] - pts_center[max(0, i - 1)]).normalized()
            up = Vector((0.0, 0.0, 1.0))
            side = tan.cross(up)
            if side.length < 1e-4:
                side = Vector((1.0, 0.0, 0.0))
            else:
                side.normalize()
            up_o = side.cross(tan).normalized()
            w, th = widths[i], thicks[i]
            r = []
            for k in range(8):
                ang = (k / 8.0) * 2.0 * math.pi
                pt = p + side * (math.cos(ang) * w) + up_o * (math.sin(ang) * th)
                r.append(bm.verts.new(pt))
            f_rings.append(r)
        for i in range(n_s - 1):
            for k in range(8):
                nk = (k + 1) % 8
                f = bm.faces.new((f_rings[i][k], f_rings[i][nk], f_rings[i + 1][nk], f_rings[i + 1][k]))
                f.smooth = True
                for lp in f.loops:
                    lp[uv_l].uv = (0.35, v_uv_center)
        # End cap
        tip_v = bm.verts.new(pts_center[-1] + (pts_center[-1] - pts_center[-2]).normalized() * 0.004)
        for k in range(8):
            nk = (k + 1) % 8
            f = bm.faces.new((f_rings[-1][k], f_rings[-1][nk], tip_v))
            f.smooth = True
            for lp in f.loops:
                lp[uv_l].uv = (0.35, v_uv_center)

    for sgn in (-1.0, 1.0):
        # Side pectoral flipper (softly swept back & hugged close along upper-mid flank so hands cradling belly have 0 fin clipping!)
        add_stuffed_fin(
            [
                Vector((0.022, sgn * 0.044, 0.002)),
                Vector((0.002, sgn * 0.058, 0.001)),
                Vector((-0.020, sgn * 0.062, 0.003)),
                Vector((-0.036, sgn * 0.058, 0.005)),
            ],
            [0.015, 0.014, 0.010, 0.004],
            [0.007, 0.006, 0.0045, 0.002],
            v_uv_center=0.78,
        )
        # Forked tail fluke
        add_stuffed_fin(
            [
                Vector((-0.088, sgn * 0.005, 0.023)),
                Vector((-0.104, sgn * 0.026, 0.032)),
                Vector((-0.116, sgn * 0.046, 0.038)),
                Vector((-0.121, sgn * 0.056, 0.040)),
            ],
            [0.015, 0.016, 0.011, 0.005],
            [0.006, 0.006, 0.004, 0.002],
            v_uv_center=0.80,
        )

    # 3. Two adorable matte button eyes (slight dark stitched buttons on both sides of the melon!)
    for sgn in (-1.0, 1.0):
        m_eye = Matrix.Translation(Vector((0.064, sgn * 0.045, 0.008))) @ Matrix.Diagonal((0.006, 0.0035, 0.006, 1.0))
        res = bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=1.0, matrix=m_eye)
        eye_v = set(res["verts"])
        for f in bm.faces:
            if all(v in eye_v for v in f.verts):
                f.smooth = True
                for lp in f.loops:
                    lp[uv_l].uv = (0.04, 0.94)  # dark deep indigo corner

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    mat = bpy.data.materials.new("M_V40_Prop_ClothWhale")
    me.materials.append(mat)
    return me


def build_picture_book_mesh(name: str = "SM_V40_Prop_PictureBook"):
    """Open illustrated children's hardcover storybook (~25.5 cm open width X, ~18.0 cm height Y).
    Origin sits at the center of the spine underside; +Z faces up toward the reader's eyes!
    """
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.verify()

    half_w = 0.108
    half_h = 0.078
    n_x, n_y = 28, 12

    def page_z(u_norm: float) -> float:
        # u_norm in [-1..+1]: gentle realistic open-book V + convex paper arch dipping into spine at 0!
        ax = abs(u_norm)
        v_open = 0.018 * ax
        arch = 0.011 * math.sin(ax * math.pi) * (0.4 + 0.6 * ax)
        return v_open + arch

    # 1. Arched paper block (top illustrated spread + bottom underside + 4 clean page-stack edges!)
    top_grid, bot_grid = [], []
    for iy in range(n_y + 1):
        vy = iy / float(n_y)  # 0 = bottom edge (-Y), 1 = top edge (+Y)
        py = (vy * 2.0 - 1.0) * half_h
        t_row, b_row = [], []
        for ix in range(n_x + 1):
            ux = ix / float(n_x)  # 0 = left page outer edge, 1 = right page outer edge
            u_n = ux * 2.0 - 1.0
            px = u_n * half_w
            zt = page_z(u_n) + 0.009
            zb = 0.018 * abs(u_n) + 0.002
            vt = bm.verts.new((px, py, zt))
            vb = bm.verts.new((px, py, zb))
            # Top spread UV maps directly to v_img in [0.02..0.78] (illustration + story lines!)
            v_img_top = 0.78 - vy * 0.76
            t_row.append((vt, ux, 1.0 - v_img_top))
            b_row.append((vb, 0.5, 0.08))
        top_grid.append(t_row)
        bot_grid.append(b_row)

    for iy in range(n_y):
        for ix in range(n_x):
            # Top open spread face
            v00, u00, w00 = top_grid[iy][ix]
            v10, u10, w10 = top_grid[iy][ix + 1]
            v11, u11, w11 = top_grid[iy + 1][ix + 1]
            v01, u01, w01 = top_grid[iy + 1][ix]
            ft = bm.faces.new((v00, v10, v11, v01))
            ft.smooth = True
            for lp, uv in zip(ft.loops, ((u00, w00), (u10, w10), (u11, w11), (u01, w01))):
                lp[uv_l].uv = uv
            # Bottom face (non-degenerate planar UV inside dark hardcover slate-teal region)
            b00 = bot_grid[iy][ix][0]
            b10 = bot_grid[iy][ix + 1][0]
            b11 = bot_grid[iy + 1][ix + 1][0]
            b01 = bot_grid[iy + 1][ix][0]
            fb = bm.faces.new((b00, b01, b11, b10))
            fb.smooth = True
            for lp in fb.loops:
                co = lp.vert.co
                lp[uv_l].uv = (0.35 + (co.x / (2.0 * half_w) + 0.5) * 0.30, 0.02 + (co.y / (2.0 * half_h) + 0.5) * 0.10)

    # Page-stack perimeter edges (warm cream paper edge with non-degenerate UVs!)
    for ix in range(n_x):
        for iy, rev in ((0, False), (n_y, True)):
            a0, a1 = top_grid[iy][ix][0], top_grid[iy][ix + 1][0]
            b0, b1 = bot_grid[iy][ix][0], bot_grid[iy][ix + 1][0]
            quad = (b0, b1, a1, a0) if not rev else (a0, a1, b1, b0)
            f = bm.faces.new(quad)
            for lp, uv in zip(f.loops, ((0.02, 0.62), (0.06, 0.62), (0.06, 0.68), (0.02, 0.68))):
                lp[uv_l].uv = uv
    for iy in range(n_y):
        for ix, rev in ((0, True), (n_x, False)):
            a0, a1 = top_grid[iy][ix][0], top_grid[iy + 1][ix][0]
            b0, b1 = bot_grid[iy][ix][0], bot_grid[iy + 1][ix][0]
            quad = (b0, b1, a1, a0) if not rev else (a0, a1, b1, b0)
            f = bm.faces.new(quad)
            for lp, uv in zip(f.loops, ((0.02, 0.62), (0.06, 0.62), (0.06, 0.68), (0.02, 0.68))):
                lp[uv_l].uv = uv

    # 2. Rigid linen hardcover backing boards (+5 mm overhang around all 4 edges, UV v_img > 0.85 = slate-teal cloth!)
    cw, ch, cth = half_w + 0.006, half_h + 0.005, 0.0035
    c_top, c_bot = [], []
    for iy in range(3):
        py = (iy - 1) * ch
        tr, br = [], []
        for ix in range(5):
            u_n = (ix / 4.0) * 2.0 - 1.0
            px = u_n * cw
            z0 = 0.018 * abs(u_n)
            tr.append(bm.verts.new((px, py, z0 + 0.001)))
            br.append(bm.verts.new((px, py, z0 - cth)))
        c_top.append(tr)
        c_bot.append(br)
    for iy in range(2):
        for ix in range(4):
            f1 = bm.faces.new((c_top[iy][ix], c_top[iy][ix + 1], c_top[iy + 1][ix + 1], c_top[iy + 1][ix]))
            f2 = bm.faces.new((c_bot[iy][ix], c_bot[iy + 1][ix], c_bot[iy + 1][ix + 1], c_bot[iy][ix + 1]))
            for f in (f1, f2):
                for lp in f.loops:
                    co = lp.vert.co
                    lp[uv_l].uv = (0.30 + (co.x / (2.0 * cw) + 0.5) * 0.40, 0.01 + (co.y / (2.0 * ch) + 0.5) * 0.11)
    for ix in range(4):
        for iy, rev in ((0, False), (2, True)):
            q = (c_bot[iy][ix], c_bot[iy][ix + 1], c_top[iy][ix + 1], c_top[iy][ix])
            f = bm.faces.new(q if not rev else tuple(reversed(q)))
            for lp, uv in zip(f.loops, ((0.35, 0.02), (0.65, 0.02), (0.65, 0.08), (0.35, 0.08))):
                lp[uv_l].uv = uv
    for iy in range(2):
        for ix, rev in ((0, True), (4, False)):
            q = (c_bot[iy][ix], c_bot[iy + 1][ix], c_top[iy + 1][ix], c_top[iy][ix])
            f = bm.faces.new(q if not rev else tuple(reversed(q)))
            for lp, uv in zip(f.loops, ((0.35, 0.02), (0.65, 0.02), (0.65, 0.08), (0.35, 0.08))):
                lp[uv_l].uv = uv

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    mat = bpy.data.materials.new("M_V40_Prop_PictureBook")
    me.materials.append(mat)
    return me


def build_origami_star_mesh(name: str = "SM_V40_Prop_OrigamiStar"):
    """Authentic 3D puffed five-pointed lucky paper origami star (~4.8 cm diameter in XY, ~1.9 cm thick Z)."""
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.verify()

    r_out = 0.0245   # 4.9 cm tip-to-tip diameter -> reads crisply in both macro & ensemble!
    r_in = 0.0115    # pinched origami waist valleys
    z_puff = 0.0095  # plump puffed center

    c_front = bm.verts.new((0.0, 0.0, z_puff))
    c_back = bm.verts.new((0.0, 0.0, -z_puff))
    ring = []
    for i in range(10):
        ang = (i / 10.0) * 2.0 * math.pi + math.pi * 0.5
        r = r_out if (i % 2 == 0) else r_in
        ring.append(bm.verts.new((math.cos(ang) * r, math.sin(ang) * r, 0.0)))

    # Mid-ridge pentagon ring so the puffed origami faces curve softly like folded paper!
    mid_f, mid_b = [], []
    for i in range(10):
        ang = (i / 10.0) * 2.0 * math.pi + math.pi * 0.5
        r = (r_out * 0.52) if (i % 2 == 0) else (r_in * 0.68)
        z_m = z_puff * (0.62 if (i % 2 == 0) else 0.78)
        mid_f.append(bm.verts.new((math.cos(ang) * r, math.sin(ang) * r, z_m)))
        mid_b.append(bm.verts.new((math.cos(ang) * r, math.sin(ang) * r, -z_m)))

    for i in range(10):
        ni = (i + 1) % 10
        # Front puffed facets
        for tri in ((c_front, mid_f[i], mid_f[ni]), (mid_f[i], ring[i], ring[ni], mid_f[ni])):
            f = bm.faces.new(tri)
            f.smooth = False  # crisp authentic origami paper creases!
            for lp in f.loops:
                co = lp.vert.co
                lp[uv_l].uv = (co.x / (2.2 * r_out) + 0.5, co.y / (2.2 * r_out) + 0.5)
        # Back puffed facets
        for tri in ((c_back, mid_b[ni], mid_b[i]), (mid_b[ni], ring[ni], ring[i], mid_b[i])):
            f = bm.faces.new(tri)
            f.smooth = False
            for lp in f.loops:
                co = lp.vert.co
                lp[uv_l].uv = (co.x / (2.2 * r_out) + 0.5, co.y / (2.2 * r_out) + 0.5)

    # Slight crisp micro-bevel on crease edges so paper catches realistic specular light
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.0007, segments=1, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    mat = bpy.data.materials.new("M_V40_Prop_OrigamiStar")
    me.materials.append(mat)
    return me


def build_wood_block_mesh(name: str = "SM_V40_Prop_WoodBlock"):
    """Smoothly chamfered 6.2 cm child-safe birch wooden toy block with painted marine star emblem on every face."""
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.verify()
    size = 0.062
    bmesh.ops.create_cube(bm, size=size)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.0055, segments=3, affect="EDGES", clamp_overlap=True)
    for f in bm.faces:
        f.smooth = True
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            co = lp.vert.co
            if az >= ax and az >= ay:
                lp[uv_l].uv = (co.x / size + 0.5, co.y / size + 0.5)
            elif ax >= ay:
                lp[uv_l].uv = (co.y / size + 0.5, co.z / size + 0.5)
            else:
                lp[uv_l].uv = (co.x / size + 0.5, co.z / size + 0.5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    mat = bpy.data.materials.new("M_V40_Prop_WoodBlock")
    me.materials.append(mat)
    return me


def build_crayon_mesh(name: str = "SM_V40_Prop_Crayon"):
    """Child-sized vermilion wax crayon (~9.6 cm long along +Z, tip at z=0.0, radius 0.58 cm)."""
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.verify()

    segs = 20
    # (z_m, radius_m, v_img) -> z=0.0 is worn conical wax writing tip!
    profile = [
        (0.000, 0.0014, 0.96),  # slightly worn rounded wax point
        (0.003, 0.0026, 0.92),
        (0.015, 0.0056, 0.80),  # wax taper meets cylindrical shaft
        (0.018, 0.0057, 0.77),
        (0.019, 0.0061, 0.75),  # crisp raised paper wrapper edge!
        (0.048, 0.0061, 0.47),  # wrapper center
        (0.077, 0.0061, 0.19),  # top edge of paper wrapper
        (0.078, 0.0057, 0.17),
        (0.094, 0.0056, 0.04),  # exposed flat wax butt
        (0.096, 0.0046, 0.02),
    ]
    rings = []
    for z, rad, v_img in profile:
        row = []
        for s in range(segs):
            a = (s / float(segs)) * 2.0 * math.pi
            vtx = bm.verts.new((math.cos(a) * rad, math.sin(a) * rad, z))
            row.append((vtx, s / float(segs), 1.0 - v_img))
        rings.append(row)

    for ri in range(len(rings) - 1):
        for s in range(segs):
            ns = (s + 1) % segs
            v00, u00, w00 = rings[ri][s]
            v01, u01, w01 = rings[ri][ns]
            v11, u11, w11 = rings[ri + 1][ns]
            v10, u10, w10 = rings[ri + 1][s]
            f = bm.faces.new((v00, v01, v11, v10))
            f.smooth = True
            for lp, uv in zip(f.loops, ((u00, w00), (u01, w01), (u11, w11), (u10, w10))):
                lp[uv_l].uv = uv

    tip_c = bm.verts.new((0.0, 0.0, -0.0004))
    butt_c = bm.verts.new((0.0, 0.0, 0.0964))
    for s in range(segs):
        ns = (s + 1) % segs
        f1 = bm.faces.new((rings[0][ns][0], rings[0][s][0], tip_c))
        f1.smooth = True
        for lp in f1.loops:
            lp[uv_l].uv = (0.5, 0.04)
        f2 = bm.faces.new((rings[-1][s][0], rings[-1][ns][0], butt_c))
        f2.smooth = True
        for lp in f2.loops:
            lp[uv_l].uv = (0.5, 0.98)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    mat = bpy.data.materials.new("M_V40_Prop_Crayon")
    me.materials.append(mat)
    return me
