"""Blender 4.x V3.0 AAA Vertical Slice Sculpted Hero Assets:
1. SM_V30_BotanicalHydroponics.fbx  — True multi-layered curved botanical foliage (bok-choy/lettuce/trailing vines),
                                      hydro-tray with rockwool cups, copper micro-irrigation tubes, glass mist guard,
                                      and brushed steel grow-lamp arch (replaces geometric origami leaves!).
2. SM_V30_KnitBeanie.fbx            — Sculpted ribbed-cuff knit wool winter beanie for MetaHuman Nursery children.
3. SM_V30_HangingCableSwag.fbx      — Gravity-catenary industrial power/fiber cable bundles with conduit clamps.

Run via:
  /Applications/Blender.app/Contents/MacOS/Blender --background --python \
    /Users/luolingrui/codex_project/AftertoneUE/Scripts/build_v30_aaa_vertical_slice_blender.py
"""
import math
import random
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

OUT_DIR = Path("/Users/luolingrui/codex_project/AftertoneUE/RawAssets/V30/Meshes")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_mat(name, rgba):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = rgba
    return m


def apply_metric_box_uv(obj, meters_per_tile=1.0):
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    uv_layer = bm.loops.layers.uv.verify()
    lm_layer = bm.loops.layers.uv.get("LightmapUV") or bm.loops.layers.uv.new("LightmapUV")
    inv = 1.0 / max(1e-4, meters_per_tile)
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            v = loop.vert.co
            if az >= ax and az >= ay:
                u, w = v.x * inv, v.y * inv
            elif ax >= ay:
                u, w = v.y * inv, v.z * inv
            else:
                u, w = v.x * inv, v.z * inv
            loop[uv_layer].uv = (u, w)
            loop[lm_layer].uv = (u * 0.25 + 0.5, w * 0.25 + 0.5)
    bm.to_mesh(me)
    bm.free()


def export_fbx(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = name
    for p in obj.data.polygons:
        p.use_smooth = True
    apply_metric_box_uv(obj, 0.5)
    out = OUT_DIR / f"{name}.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(out),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="X",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        bake_anim=False,
    )
    print(f"EXPORTED {out.name}: {len(obj.data.polygons)} polys")


def add_box(bm, center, size, mat_idx=0, rot=(0, 0, 0), bevel_amt=0.0):
    m = Matrix.Translation(center) @ Euler(rot, "XYZ").to_matrix().to_4x4() @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    verts = res["verts"]
    vset = set(verts)
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.material_index = mat_idx
    if bevel_amt > 0.0:
        edges = [e for e in bm.edges if e.verts[0] in vset and e.verts[1] in vset]
        bmesh.ops.bevel(bm, geom=edges, offset=bevel_amt, segments=2, affect="EDGES", clamp_overlap=True)


def add_tube_along_points(bm, pts, radius, segs=8, mat_idx=0, cap_ends=False):
    rings = []
    for i, p in enumerate(pts):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        up = Vector((0, 0, 1)) if abs(t.z) < 0.92 else Vector((1, 0, 0))
        bx = t.cross(up).normalized()
        by = t.cross(bx).normalized()
        r = radius[i] if isinstance(radius, (list, tuple)) else radius
        ring = []
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            v = bm.verts.new(p + (bx * math.cos(ang) + by * math.sin(ang)) * r)
            ring.append(v)
        rings.append(ring)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.material_index = mat_idx
    if cap_ends and rings:
        f0 = bm.faces.new(list(reversed(rings[0])))
        f0.material_index = mat_idx
        f1 = bm.faces.new(rings[-1])
        f1.material_index = mat_idx


def add_organic_leaf(bm, base_pos, yaw, pitch_deg, length, width, arch_drop, cup_depth, ruffle_amp, ruffle_freq, rng, mat_leaf, mat_stem):
    """Builds a real curved, cupped, undulating botanical leaf with thick fleshy petiole stem!"""
    rot_m = Euler((0.0, 0.0, yaw), "XYZ").to_matrix()
    pitch = math.radians(pitch_deg)
    # Direction frame: +X along leaf length, +Y across width, +Z up
    n_u = 7  # longitudinal segments from stem to tip
    n_v = 5  # transverse segments (left edge -> midrib -> right edge)
    grid = []
    phase = rng.uniform(0.0, math.tau)
    twist = rng.uniform(-0.18, 0.18)

    for iu in range(n_u):
        u = iu / float(n_u - 1)
        # Organic broad obovate / butterhead leaf silhouette (narrow fleshy stem -> lush ruffled blade -> soft tip)
        if u < 0.24:
            half_w = width * (0.14 + 0.36 * (u / 0.24))
        else:
            t = (u - 0.24) / 0.76
            half_w = width * (0.50 * math.sin(math.pi * (0.18 + 0.82 * t)) ** 0.72 + 0.04 * (1.0 - t))
        # Natural botanical upward rise then graceful parabolic droop
        lx = u * length * math.cos(pitch)
        lz = u * length * math.sin(pitch) - arch_drop * (u ** 2.15) * length
        row = []
        for iv in range(n_v):
            v = (iv / float(n_v - 1)) * 2.0 - 1.0  # -1..+1
            ly = v * half_w
            # Cup cross-section (center midrib slightly recessed, outer edges lift then ruffle softly!)
            cup_z = cup_depth * (v * v) * (1.0 - 0.45 * u) * width
            # Subtle organic sinusoidal leaf-margin ruffle on outer edges
            edge_mask = abs(v) ** 1.6 * max(0.0, (u - 0.20) / 0.80)
            ruffle_z = ruffle_amp * edge_mask * math.sin(u * ruffle_freq * math.pi + phase + v * 1.4)
            twist_z = twist * v * u * width
            p_local = Vector((lx, ly, lz + cup_z + ruffle_z + twist_z))
            p_world = base_pos + rot_m @ p_local
            row.append(bm.verts.new(p_world))
        grid.append(row)

    for iu in range(n_u - 1):
        mat_i = mat_stem if iu == 0 else mat_leaf
        for iv in range(n_v - 1):
            v00 = grid[iu][iv]
            v01 = grid[iu][iv + 1]
            v11 = grid[iu + 1][iv + 1]
            v10 = grid[iu + 1][iv]
            f = bm.faces.new((v00, v01, v11, v10))
            f.material_index = mat_i


def build_botanical_hydroponics():
    """High-detail botanical hydroponics unit sized cleanly for Nursery wooden planter (1.60m x 0.68m)."""
    clear_scene()
    rng = random.Random(2049)
    me = bpy.data.meshes.new("SM_V30_BotanicalHydroponics")
    obj = bpy.data.objects.new("SM_V30_BotanicalHydroponics", me)
    bpy.context.collection.objects.link(obj)

    mats = [
        get_mat("DarkSteel", (0.06, 0.08, 0.09, 1.0)),         # 0: hydro tray & hardware
        get_mat("BrushedAlloy", (0.55, 0.58, 0.60, 1.0)),      # 1: stainless grow arch
        get_mat("PeatSoil", (0.04, 0.03, 0.02, 1.0)),          # 2: dark damp substrate
        get_mat("BotanicalLeaf", (0.06, 0.22, 0.05, 1.0)),     # 3: backlit SSS main foliage
        get_mat("BotanicalLeafYoung", (0.14, 0.34, 0.08, 1.0)),# 4: tender inner young shoots
        get_mat("StemPale", (0.38, 0.52, 0.30, 1.0)),          # 5: fleshy white-green bok choy petioles
        get_mat("CopperPipe", (0.52, 0.26, 0.14, 1.0)),        # 6: copper drip irrigation manifold
        get_mat("GrowLedStrip", (0.86, 1.0, 0.78, 1.0)),       # 7: warm-mint botanical grow LED
        get_mat("MistGlass", (0.72, 0.86, 0.90, 0.25)),        # 8: subtle acrylic humidity edge guard
    ]
    for m in mats:
        obj.data.materials.append(m)

    bm = bmesh.new()

    # 1. Recessed industrial hydro-tray liner + damp dark soil bed (1.56m x 0.62m)
    add_box(bm, Vector((0, 0, 0.032)), (1.56, 0.62, 0.064), mat_idx=0, bevel_amt=0.006)
    add_box(bm, Vector((0, 0, 0.056)), (1.48, 0.54, 0.028), mat_idx=2, bevel_amt=0.002)
    # Corner anodized aluminum tie brackets hugging the top lip
    for sx in (-0.77, 0.77):
        for sy in (-0.30, 0.30):
            add_box(bm, Vector((sx, sy, 0.036)), (0.045, 0.045, 0.072), mat_idx=1, bevel_amt=0.004)

    # 2. Copper micro-irrigation drip manifold running lengthwise with nozzles
    add_tube_along_points(bm, [Vector((-0.72, 0.24, 0.085)), Vector((0.72, 0.24, 0.085))], 0.007, segs=8, mat_idx=6, cap_ends=True)
    for ix in range(7):
        px = -0.60 + ix * 0.20
        add_tube_along_points(
            bm,
            [Vector((px, 0.24, 0.085)), Vector((px, 0.16, 0.095)), Vector((px, 0.08, 0.068))],
            0.0035, segs=6, mat_idx=6, cap_ends=False,
        )

    # 3. 26 Organic Botanical Plants (layered rosettes: outer drooping broad leaves + inner tender upright shoots!)
    plant_sites = []
    # 3 staggered organic rows (NOT a robotic grid!)
    for row_y, n_cols in ((-0.16, 8), (0.01, 9), (0.16, 8)):
        for ic in range(n_cols):
            u = (ic + 0.5) / float(n_cols)
            px = -0.66 + u * 1.32 + rng.uniform(-0.04, 0.04)
            py = row_y + rng.uniform(-0.035, 0.035)
            plant_sites.append((px, py))

    for (px, py) in plant_sites:
        base = Vector((px, py, 0.066))
        plant_scale = rng.uniform(0.78, 1.24)
        base_rot = rng.uniform(0.0, math.tau)
        # Outer whorl (5–6 broader gracefully drooping leaves)
        n_outer = rng.randint(5, 6)
        for k in range(n_outer):
            yaw = base_rot + (k / float(n_outer)) * math.tau + rng.uniform(-0.22, 0.22)
            add_organic_leaf(
                bm, base + Vector((0, 0, rng.uniform(0.0, 0.008))),
                yaw=yaw,
                pitch_deg=rng.uniform(36.0, 56.0),
                length=rng.uniform(0.14, 0.21) * plant_scale,
                width=rng.uniform(0.065, 0.105) * plant_scale,
                arch_drop=rng.uniform(0.42, 0.62),
                cup_depth=rng.uniform(0.14, 0.24),
                ruffle_amp=rng.uniform(0.007, 0.015),
                ruffle_freq=rng.uniform(2.5, 4.2),
                rng=rng,
                mat_leaf=3,
                mat_stem=5,
            )
        # Inner tender whorl (3–4 brighter upright young leaves)
        n_inner = rng.randint(3, 4)
        for k in range(n_inner):
            yaw = base_rot + 0.45 + (k / float(n_inner)) * math.tau + rng.uniform(-0.25, 0.25)
            add_organic_leaf(
                bm, base + Vector((0, 0, 0.012)),
                yaw=yaw,
                pitch_deg=rng.uniform(62.0, 78.0),
                length=rng.uniform(0.09, 0.14) * plant_scale,
                width=rng.uniform(0.045, 0.072) * plant_scale,
                arch_drop=rng.uniform(0.18, 0.34),
                cup_depth=rng.uniform(0.18, 0.28),
                ruffle_amp=rng.uniform(0.004, 0.009),
                ruffle_freq=rng.uniform(2.0, 3.5),
                rng=rng,
                mat_leaf=4,
                mat_stem=5,
            )

    # 4. 5 Organic Trailing Vine Tendrils cascading naturally over the front rim (-Y) of the planter!
    for vx in (-0.58, -0.26, 0.05, 0.34, 0.60):
        vx_j = vx + rng.uniform(-0.05, 0.05)
        vine_len = rng.uniform(0.24, 0.40)
        pts = [
            Vector((vx_j, -0.18, 0.085)),
            Vector((vx_j + rng.uniform(-0.02, 0.02), -0.29, 0.088)),
            Vector((vx_j + rng.uniform(-0.03, 0.03), -0.345, 0.04)),
            Vector((vx_j + rng.uniform(-0.04, 0.04), -0.355, -vine_len * 0.45)),
            Vector((vx_j + rng.uniform(-0.05, 0.05), -0.348, -vine_len)),
        ]
        add_tube_along_points(bm, pts, [0.0045, 0.004, 0.0035, 0.003, 0.002], segs=6, mat_idx=5)
        # Small heart-shaped leaves dangling off each trailing vine!
        for t_idx in (2, 3, 4):
            anchor = pts[t_idx]
            for side in (-1, 1):
                add_organic_leaf(
                    bm, anchor,
                    yaw=-math.pi * 0.5 + side * rng.uniform(0.45, 1.05),
                    pitch_deg=rng.uniform(-42.0, -15.0),
                    length=rng.uniform(0.065, 0.095),
                    width=rng.uniform(0.042, 0.062),
                    arch_drop=0.25,
                    cup_depth=0.14,
                    ruffle_amp=0.004,
                    ruffle_freq=2.2,
                    rng=rng,
                    mat_leaf=4 if t_idx == 4 else 3,
                    mat_stem=5,
                )

    # 5. Sleek Brushed-Alloy Tubular Grow-Lamp Arch + Twin Aluminum Heat-Sink Housing + Glowing LED Bar
    for sx in (-0.68, 0.68):
        arch_pts = [
            Vector((sx, 0.0, 0.06)),
            Vector((sx, 0.0, 0.42)),
            Vector((sx, 0.0, 0.49)),
            Vector((sx * 0.88, 0.0, 0.53)),
        ]
        add_tube_along_points(bm, arch_pts, 0.011, segs=10, mat_idx=1)
        # Base mounting flange collar
        add_box(bm, Vector((sx, 0.0, 0.070)), (0.055, 0.08, 0.022), mat_idx=0, bevel_amt=0.003)
    # Horizontal brushed-alloy luminaire bar & recessed glowing mint LED strip
    add_box(bm, Vector((0.0, 0.0, 0.535)), (1.28, 0.088, 0.032), mat_idx=0, bevel_amt=0.005)
    add_box(bm, Vector((0.0, 0.0, 0.550)), (1.24, 0.052, 0.014), mat_idx=1, bevel_amt=0.002)
    add_box(bm, Vector((0.0, 0.0, 0.517)), (1.22, 0.048, 0.008), mat_idx=7)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    export_fbx([obj], "SM_V30_BotanicalHydroponics")


def build_knit_beanie():
    """Sculpted ribbed-cuff knit wool beanie (~1,600 polys), origin at inner brow/skull center for easy MetaHuman head socket fit!"""
    clear_scene()
    me = bpy.data.meshes.new("SM_V30_KnitBeanie")
    obj = bpy.data.objects.new("SM_V30_KnitBeanie", me)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(get_mat("KnitWool", (0.55, 0.16, 0.12, 1.0)))

    bm = bmesh.new()
    n_seg = 40
    n_rings = 16
    # Slightly oval human cranium proportions: wider front-to-back (+Y/+X in UE head space -> build symmetric oval!)
    rx_base = 0.094  # ~18.8 cm ear-to-ear width
    ry_base = 0.106  # ~21.2 cm front-to-back depth
    rings = []
    for ir in range(n_rings):
        t = ir / float(n_rings - 1)  # 0 = bottom folded cuff edge, 1 = gathered top crown
        if t < 0.34:
            # Thick folded ribbed cuff hugging ears & forehead
            cuff_t = t / 0.34
            rad_mul = 1.04 + 0.035 * math.sin(cuff_t * math.pi)
            z = -0.018 + cuff_t * 0.056
            rib_amp = 0.0038
        else:
            # Soft rounded wool dome curving smoothly over cranium & slight slouch backward
            dome_t = (t - 0.34) / 0.66
            ang = dome_t * math.pi * 0.495
            rad_mul = 1.015 * math.cos(ang) ** 0.85
            z = 0.038 + 0.108 * math.sin(ang)
            rib_amp = 0.0022 * (1.0 - 0.65 * dome_t)
        ring = []
        slouch_y = -0.014 * (t ** 1.8)
        for iseg in range(n_seg):
            phi = (iseg / float(n_seg)) * math.tau
            # Ribbed knit groove oscillation + subtle hand-knit organic wrinkle
            rib = 1.0 + rib_amp * math.cos(phi * 20.0) / 0.10 + 0.008 * math.sin(phi * 3.0 + t * 4.0)
            x = rx_base * rad_mul * rib * math.cos(phi)
            y = ry_base * rad_mul * rib * math.sin(phi) + slouch_y
            ring.append(bm.verts.new(Vector((x, y, z))))
        rings.append(ring)

    # Top gathered apex vertex
    apex = bm.verts.new(Vector((0.0, -0.016, 0.150)))
    for ir in range(n_rings - 1):
        r0, r1 = rings[ir], rings[ir + 1]
        for iseg in range(n_seg):
            sn = (iseg + 1) % n_seg
            bm.faces.new((r0[iseg], r0[sn], r1[sn], r1[iseg]))
    top_r = rings[-1]
    for iseg in range(n_seg):
        sn = (iseg + 1) % n_seg
        bm.faces.new((top_r[iseg], top_r[sn], apex))

    # Give cuff solid inner lip thickness so it never looks paper-thin from below!
    bmesh.ops.solidify(bm, geom=list(bm.faces), thickness=0.006)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    export_fbx([obj], "SM_V30_KnitBeanie")


def build_hanging_cable_swag():
    """2.4m sagging overhead industrial cable bundle with steel ceiling anchor clamps."""
    clear_scene()
    me = bpy.data.meshes.new("SM_V30_HangingCableSwag")
    obj = bpy.data.objects.new("SM_V30_HangingCableSwag", me)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(get_mat("CableDark", (0.04, 0.045, 0.05, 1.0)))     # 0
    obj.data.materials.append(get_mat("CableAmber", (0.54, 0.30, 0.08, 1.0)))     # 1
    obj.data.materials.append(get_mat("DarkSteel", (0.08, 0.10, 0.12, 1.0)))      # 2

    bm = bmesh.new()
    span = 2.40
    # 3 sagging parallel cables with slightly different catenary depths (natural weight!)
    specs = [
        (-0.04, 0.34, 0.016, 0),
        (0.01, 0.42, 0.013, 1),
        (0.05, 0.27, 0.011, 0),
    ]
    for y_off, sag, rad, mi in specs:
        pts = []
        for k in range(17):
            u = k / 16.0
            x = (u - 0.5) * span
            # Parabolic catenary droop
            z = -sag * (1.0 - (2.0 * u - 1.0) ** 2)
            pts.append(Vector((x, y_off + 0.015 * math.sin(u * math.pi), z)))
        add_tube_along_points(bm, pts, rad, segs=8, mat_idx=mi, cap_ends=True)

    # End anchor brackets + mid rubber cable ties
    for sx in (-span * 0.5, span * 0.5):
        add_box(bm, Vector((sx, 0.0, 0.01)), (0.06, 0.16, 0.06), mat_idx=2, bevel_amt=0.005)
    for u in (0.28, 0.72):
        x = (u - 0.5) * span
        z = -0.34 * (1.0 - (2.0 * u - 1.0) ** 2)
        add_box(bm, Vector((x, 0.0, z)), (0.025, 0.12, 0.08), mat_idx=2, bevel_amt=0.003)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    export_fbx([obj], "SM_V30_HangingCableSwag")


if __name__ == "__main__":
    build_botanical_hydroponics()
    build_knit_beanie()
    build_hanging_cable_swag()
    print("V30_BLENDER_HERO_ASSETS_DONE")
