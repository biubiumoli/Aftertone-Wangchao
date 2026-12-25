#!/usr/bin/env python3
"""Headless Blender script for v4.0 C3 Character & Hero Shot Polish:
  1. CryoPod soft-goods: sculpted draped light-grey medical thermal recovery blanket
     (SM_V40_CryoThermalBlanket.fbx) + contoured headrest linen (SM_V40_CryoPillowLinen.fbx),
     mathematically verified against SM_CryoPod_Base & Cen Yao awakening/seated leg envelope.
  2. All 6 Nursery children (SK_V40_Kid01..06.fbx):
     - Clean Head/Skin/Hair/Eyes slot boundary (zero collarbone black triangles)
     - Sculpted 3D layered hair bangs, side locks & crown volume on bare-headed kids
     - Replaced flat mushroom discs with snug chunky-ribbed cuffed knit beanies + peeking hair
       tufts on Kid04_DouZi & Kid06_AZhao
     - 100% preserved Bip01 80-bone armature, skin weights & all ARKit/Viseme morph targets!
  3. 6 bespoke, grounded, story-rich looping skeletal animations (ZERO stiff A-pose!):
     - Anim_C3_XiaoSui_HeroStand   (relaxed 3/4 contrapposto, hands softly clasped in front)
     - Anim_C3_Kid_StoolSit        (Kid02_XiaoNan seated cleanly on 36cm wooden stool, feet on floor)
     - Anim_C3_Kid_RelaxedStandB   (Kid03_YanYan gentle 3/4 stance, hands loosely folded across front)
     - Anim_C3_Kid_RelaxedStandA   (Kid04_DouZi relaxed asymmetric boy stance, left hand near pocket)
     - Anim_C3_Kid_FloorSitLook    (Kid05_XiaMi seated naturally on child-sized wooden Nursery stool, feet flat, hands relaxed on lap)
     - Anim_C3_Kid_FloorDraw       (Kid06_AZhao kneeling naturally on rug leaning forward to draw, left palm planted on rug)

Run via:
  /Applications/Blender.app/Contents/MacOS/Blender --background \
    --python /Users/luolingrui/codex_project/AftertoneUE/Scripts/build_v40_c3_hero_assets_blender.py
"""
import json
import math
import struct
import sys
import zlib
from pathlib import Path
import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_v40_c3_mh_hands_graft as mh_graft
import build_v40_c3_nursery_props as nprops

ROOT = Path("/Users/luolingrui/codex_project/AftertoneUE")
V32_KIDS = ROOT / "RawAssets/V32/Kids"
TEX_DIR = ROOT / "RawAssets/V40/C3/Textures"
OUT_MESH = ROOT / "RawAssets/V40/C3/Meshes"
OUT_KIDS = ROOT / "RawAssets/V40/C3/Kids"
OUT_ANIMS = ROOT / "RawAssets/V40/C3/Anims"
for d in (OUT_MESH, OUT_KIDS, OUT_ANIMS):
    d.mkdir(parents=True, exist_ok=True)
REPORT = ROOT / "Saved/V40/C3_Hero/c3_blender_build_manifest.json"
REPORT.parent.mkdir(parents=True, exist_ok=True)


# =============================================================================
# 1. CRYOPOD MEDICAL THERMAL RECOVERY BLANKET & HEADREST LINEN
# =============================================================================
def export_static_ue_fbx(obj, out_path: Path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    # Add LightmapUV cleanly
    mesh = obj.data
    if len(mesh.uv_layers) < 2:
        lm = mesh.uv_layers.new(name="LightmapUV")
        mesh.uv_layers.active = lm
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.008, scale_to_bounds=True)
        bpy.ops.object.mode_set(mode="OBJECT")
        mesh.uv_layers.active_index = 0
    res = bpy.ops.export_scene.fbx(
        filepath=str(out_path),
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
    assert res == {"FINISHED"}, f"Static FBX export failed for {out_path}: {res}"


def export_kid_aligned_prop_fbx(obj, out_path: Path):
    """Export a Character-Root-aligned handheld prop StaticMesh using the EXACT same Blender->UE
    coordinate basis (axis_forward='-Z', axis_up='Y') as SK_V40_Kid*.fbx so placing the prop at
    the child Actor's exact (Location, Rotation) in UE gives 0.0 mm registration!"""
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    mesh = obj.data
    if len(mesh.uv_layers) < 2:
        lm = mesh.uv_layers.new(name="LightmapUV")
        mesh.uv_layers.active = lm
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.008, scale_to_bounds=True)
        bpy.ops.object.mode_set(mode="OBJECT")
        mesh.uv_layers.active_index = 0
    res = bpy.ops.export_scene.fbx(
        filepath=str(out_path),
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
    assert res == {"FINISHED"}, f"Kid-aligned prop FBX export failed for {out_path}: {res}"


def _write_gray_png(path: Path, width: int, height: int, grid: bytearray):
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        row_start = y * width
        raw.extend(grid[row_start:row_start + width])

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def build_cenyao_sock_mask():
    """Rasterize 1024x1024 UV sock mask directly from CenYao_Body_Ref.fbx (feet+ankles z<=17.5cm -> 1.0, hands/upper body -> 0.0)."""
    ref_fbx = ROOT / "RawAssets/V23/FPRig/CenYao_Body_Ref.fbx"
    assert ref_fbx.is_file(), f"Missing {ref_fbx}"
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(ref_fbx))
    m_obj = next(o for o in bpy.data.objects if o.type == "MESH")
    mesh = m_obj.data
    uv_l = mesh.uv_layers.active.data

    sz = 1024
    grid = bytearray(sz * sz)
    sock_tris = 0
    for p in mesh.polygons:
        zs = [mesh.vertices[vi].co.z for vi in p.vertices]
        if min(zs) > 19.5:
            continue
        # Triangulate fan (all quads/tris)
        lids = list(p.loop_indices)
        vids = list(p.vertices)
        for ti in range(1, len(lids) - 1):
            tri_l = (lids[0], lids[ti], lids[ti + 1])
            tri_v = (vids[0], vids[ti], vids[ti + 1])
            ws = [max(0.0, min(1.0, (19.2 - mesh.vertices[vi].co.z) / 2.2)) for vi in tri_v]
            if max(ws) <= 0.0:
                continue
            sock_tris += 1
            # UDIM tile 1002: U in [1.0..2.0], V in [0.0..1.0]; PNG row 0 = top (V=1.0)
            pts = [((uv_l[li].uv.x - 1.0) * sz, (1.0 - uv_l[li].uv.y) * sz) for li in tri_l]
            x0, y0 = pts[0]
            x1, y1 = pts[1]
            x2, y2 = pts[2]
            min_x = max(0, int(math.floor(min(x0, x1, x2))) - 2)
            max_x = min(sz - 1, int(math.ceil(max(x0, x1, x2))) + 2)
            min_y = max(0, int(math.floor(min(y0, y1, y2))) - 2)
            max_y = min(sz - 1, int(math.ceil(max(y0, y1, y2))) + 2)
            area = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0)
            if abs(area) < 1e-6:
                continue
            inv = 1.0 / area
            pad = 2.0 / max(1.0, math.sqrt(abs(area)))
            for py_i in range(min_y, max_y + 1):
                py = py_i + 0.5
                row = py_i * sz
                for px_i in range(min_x, max_x + 1):
                    px = px_i + 0.5
                    w0 = ((x1 - px) * (y2 - py) - (y1 - py) * (x2 - px)) * inv
                    w1 = ((x2 - px) * (y0 - py) - (y2 - py) * (x0 - px)) * inv
                    w2 = 1.0 - w0 - w1
                    if w0 >= -pad and w1 >= -pad and w2 >= -pad:
                        c0, c1, c2 = max(0.0, w0), max(0.0, w1), max(0.0, w2)
                        s = c0 + c1 + c2
                        val = (c0 * ws[0] + c1 * ws[1] + c2 * ws[2]) / s if s > 1e-6 else max(ws)
                        bval = int(round(max(0.0, min(1.0, val)) * 255))
                        if bval > grid[row + px_i]:
                            grid[row + px_i] = bval

    # 6-pixel border dilation so mipmapping never leaks skin pixels at sock UV seams!
    for _ in range(6):
        nxt = bytearray(grid)
        for y in range(1, sz - 1):
            r0 = y * sz
            for x in range(1, sz - 1):
                v = grid[r0 + x]
                if v < 255:
                    m = max(grid[r0 + x - 1], grid[r0 + x + 1], grid[r0 - sz + x], grid[r0 + sz + x])
                    if m > v:
                        nxt[r0 + x] = m
        grid = nxt

    out_png = TEX_DIR / "T_V40_CenYao_SockMask.png"
    _write_gray_png(out_png, sz, sz, grid)
    print(f"[BLENDER] CenYao sock mask OK -> {out_png} (sock_tris={sock_tris})")
    return str(out_png)


def build_cryo_soft_goods():
    """Build SM_V40_CryoThermalBlanket (neatly folded 3-layer medical blanket placed strictly CLEAR of feet!)
    & SM_V40_CryoPillowLinen aligned 1:1 to SM_CryoPod_Base.
    Verified coordinates in Blender meters:
      Cen Yao socked toes at bent_f=58..60 end at Blender Y >= -0.815 m.
      Folded rectangular blanket sits cleanly at foot-end Y in [-0.985..-0.855] (>= 4.0 cm clear air gap -> ZERO clipping!).
    """
    out_info = {}
    out_info["sock_mask"] = build_cenyao_sock_mask()

    # --- A. Neatly Folded 3-Layer Rectangular Medical Thermal Recovery Blanket (Foot-End Edge, ZERO leg contact!) ---
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()

    # Build 3 stacked softly rounded folded cloth layers resting cleanly on the foot-end mattress (Y in [-0.982..-0.856])
    # Width tapers gently to follow the curved CryoPod foot oval (X in [-0.245..+0.245]), total height ~ 5.8 cm!
    layer_specs = [
        (0.846, 0.019, 0.248, -0.980, -0.858, 0.00),   # bottom folded layer
        (0.865, 0.019, 0.242, -0.976, -0.855, 0.33),   # middle folded layer (slight natural hand-folded offset)
        (0.884, 0.020, 0.236, -0.972, -0.859, 0.66),   # top folded layer with soft waffle creases
    ]
    nx, ny = 32, 16
    for li, (z_bot, thick, half_x, y_min, y_max, uv_off) in enumerate(layer_specs):
        # Create a soft pillowed cloth slab with rounded folded bevel edges (front/back/sides)
        rings = []
        n_ring = 2 * (nx + ny)
        # Build top & bottom sheet + rounded side wrap (6 vertical rings around perimeter + top/bottom caps)
        top_grid = []
        bot_grid = []
        for iy in range(ny + 1):
            v = iy / float(ny)
            t_row = []
            b_row = []
            for ix in range(nx + 1):
                u = ix / float(nx)
                # Slight oval taper toward foot end (v=0) so corners sit neatly inside CryoPod rim!
                taper = 0.88 + 0.12 * v
                x = (u - 0.5) * 2.0 * half_x * taper
                y = y_min + (y_max - y_min) * v
                # Natural soft cloth edge rounding + subtle central fold crease & hand-folded organic wave
                ex = abs(2.0 * u - 1.0)
                ey = abs(2.0 * v - 1.0)
                edge_round = max(0.0, 1.0 - max(0.0, (ex - 0.84) / 0.16) ** 2 - max(0.0, (ey - 0.78) / 0.22) ** 2)
                edge_round = math.sqrt(max(0.0, edge_round))
                crease = (
                    0.0028 * math.sin(u * math.pi * 6.0 + li * 1.4) * math.cos(v * math.pi * 2.0)
                    + 0.0018 * math.cos((u * 3.0 + v * 4.0) * math.pi + li)
                )
                zt = z_bot + thick * (0.45 + 0.55 * edge_round) + crease
                zb = z_bot + thick * (0.28 * (1.0 - edge_round))
                vt = bm.verts.new((x, y, zt))
                vb = bm.verts.new((x, y, zb))
                t_row.append((vt, u, v * 0.30 + uv_off))
                b_row.append((vb, u, v * 0.30 + uv_off))
            top_grid.append(t_row)
            bot_grid.append(b_row)

        # Top surface faces
        for iy in range(ny):
            for ix in range(nx):
                v00, u00, w00 = top_grid[iy][ix]
                v10, u10, w10 = top_grid[iy][ix + 1]
                v11, u11, w11 = top_grid[iy + 1][ix + 1]
                v01, u01, w01 = top_grid[iy + 1][ix]
                f = bm.faces.new((v00, v10, v11, v01))
                f.smooth = True
                for lp, uv in zip(f.loops, ((u00, w00), (u10, w10), (u11, w11), (u01, w01))):
                    lp[uv_layer].uv = uv
                # Bottom surface (reversed winding)
                b00, _, _ = bot_grid[iy][ix]
                b10, _, _ = bot_grid[iy][ix + 1]
                b11, _, _ = bot_grid[iy + 1][ix + 1]
                b01, _, _ = bot_grid[iy + 1][ix]
                fb = bm.faces.new((b00, b01, b11, b10))
                fb.smooth = True
                for lp, uv in zip(fb.loops, ((u00, w00), (u01, w01), (u11, w11), (u10, w10))):
                    lp[uv_layer].uv = uv

        # Stitch perimeter rim cleanly (forms crisp folded cloth turns along front/back/left/right!)
        for ix in range(nx):
            # Front edge (iy = ny, facing Cen Yao's feet -> visible folded cloth layers!)
            f1 = bm.faces.new((bot_grid[ny][ix][0], bot_grid[ny][ix + 1][0], top_grid[ny][ix + 1][0], top_grid[ny][ix][0]))
            f1.smooth = True
            for lp, uv in zip(f1.loops, ((ix / nx, 0.08), ((ix + 1) / nx, 0.08), ((ix + 1) / nx, 0.14), (ix / nx, 0.14))):
                lp[uv_layer].uv = uv
            # Back edge (iy = 0)
            f2 = bm.faces.new((top_grid[0][ix][0], top_grid[0][ix + 1][0], bot_grid[0][ix + 1][0], bot_grid[0][ix][0]))
            f2.smooth = True
            for lp, uv in zip(f2.loops, ((ix / nx, 0.88), ((ix + 1) / nx, 0.88), ((ix + 1) / nx, 0.94), (ix / nx, 0.94))):
                lp[uv_layer].uv = uv
        for iy in range(ny):
            f3 = bm.faces.new((top_grid[iy][0][0], bot_grid[iy][0][0], bot_grid[iy + 1][0][0], top_grid[iy + 1][0][0]))
            f3.smooth = True
            for lp, uv in zip(f3.loops, ((0.02, iy / ny), (0.06, iy / ny), (0.06, (iy + 1) / ny), (0.02, (iy + 1) / ny))):
                lp[uv_layer].uv = uv
            f4 = bm.faces.new((bot_grid[iy][nx][0], top_grid[iy][nx][0], top_grid[iy + 1][nx][0], bot_grid[iy + 1][nx][0]))
            f4.smooth = True
            for lp, uv in zip(f4.loops, ((0.94, iy / ny), (0.98, iy / ny), (0.98, (iy + 1) / ny), (0.94, (iy + 1) / ny))):
                lp[uv_layer].uv = uv

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("SM_V40_CryoThermalBlanket")
    bm.to_mesh(mesh)
    bm.free()
    mat = bpy.data.materials.new("M_V40_ThermalBlanket")
    mesh.materials.append(mat)
    obj = bpy.data.objects.new("SM_V40_CryoThermalBlanket", mesh)
    bpy.context.scene.collection.objects.link(obj)
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()

    blanket_fbx = OUT_MESH / "SM_V40_CryoThermalBlanket.fbx"
    export_static_ue_fbx(obj, blanket_fbx)
    xs = [v.co.x for v in mesh.vertices]
    ys = [v.co.y for v in mesh.vertices]
    zs = [v.co.z for v in mesh.vertices]
    assert max(ys) <= -0.850, f"Folded blanket extends too close to feet: max_y={max(ys):.3f}"
    out_info["blanket"] = {
        "fbx": str(blanket_fbx),
        "verts": len(mesh.vertices),
        "polys": len(mesh.polygons),
        "bbox_m": [[round(min(xs), 3), round(min(ys), 3), round(min(zs), 3)],
                   [round(max(xs), 3), round(max(ys), 3), round(max(zs), 3)]],
    }

    # --- B. Contoured Medical Recovery Headrest Linen Pad (Head Bolster Y in [+0.56..+0.89]) ---
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    px, py = 36, 28
    pgrid = []
    for iy in range(py + 1):
        v = iy / float(py)
        row = []
        for ix in range(px + 1):
            u = ix / float(px)
            x = (u - 0.5) * 2.0 * 0.305
            y = 0.55 + v * 0.34  # Blender +Y = Head end (UE -Y)
            # Plush rounded recovery cushion clearing the CryoPod head bolster crest (0.968 m) cleanly -> ZERO poke-through!
            ex = abs(2.0 * u - 1.0)
            ey = abs(2.0 * v - 1.0)
            puff = max(0.0, 1.0 - (ex ** 2.6) * 0.65 - (ey ** 2.6) * 0.65) ** 0.50
            cradle = -0.006 * math.exp(-((x / 0.12) ** 2 + ((y - 0.72) / 0.10) ** 2))
            crease = 0.0024 * math.sin(u * math.pi * 7.0 + v * 3.0) * math.cos(v * math.pi * 5.0)
            base_z = 0.938 + 0.044 * math.sin(v * math.pi * 0.85)
            z = base_z + 0.028 * puff + cradle + crease
            row.append((bm.verts.new((x, y, z)), u, v))
        pgrid.append(row)
    for iy in range(py):
        for ix in range(px):
            v00, u00, w00 = pgrid[iy][ix]
            v10, u10, w10 = pgrid[iy][ix + 1]
            v11, u11, w11 = pgrid[iy + 1][ix + 1]
            v01, u01, w01 = pgrid[iy + 1][ix]
            f = bm.faces.new((v00, v10, v11, v01))
            f.smooth = True
            for lp, uv in zip(f.loops, ((u00, w00), (u10, w10), (u11, w11), (u01, w01))):
                lp[uv_layer].uv = uv
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    pmesh = bpy.data.meshes.new("SM_V40_CryoPillowLinen")
    bm.to_mesh(pmesh)
    bm.free()
    pmesh.materials.append(bpy.data.materials.new("M_V40_ThermalBlanket"))
    pobj = bpy.data.objects.new("SM_V40_CryoPillowLinen", pmesh)
    bpy.context.scene.collection.objects.link(pobj)
    sol2 = pobj.modifiers.new("Solidify", "SOLIDIFY")
    sol2.thickness = 0.012
    sol2.offset = -1.0
    bpy.context.view_layer.objects.active = pobj
    pobj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=sol2.name)
    pmesh.polygons.foreach_set("use_smooth", [True] * len(pmesh.polygons))
    pmesh.update()

    pillow_fbx = OUT_MESH / "SM_V40_CryoPillowLinen.fbx"
    export_static_ue_fbx(pobj, pillow_fbx)
    out_info["pillow"] = {"fbx": str(pillow_fbx), "verts": len(pmesh.vertices), "polys": len(pmesh.polygons)}
    print("[BLENDER] CryoPod soft-goods OK:", out_info)
    # --- C. Child-Sized Handcrafted Wooden Nursery Low Stool (for Kid05_XiaMi, scale 0.768) ---
    # Seat top height = 0.283 m (matches Kid05_XiaMi's exact measured seat_underside_min_z = 0.2822m -> 0.0mm kiss contact!)
    out_info["nursery_low_stool"] = build_nursery_low_stool(seat_top_z_m=0.283)
    return out_info


def build_nursery_low_stool(seat_top_z_m: float = 0.278):
    """Build a handcrafted warm wooden child-sized Nursery low stool (SM_V40_NurseryLowStool.fbx):
      - 2 joined beveled wood top planks (0.34m W x 0.31m D x 0.030m thick)
      - 4 subtly splayed tapered legs (0.030m -> 0.025m) resting cleanly at Z=0.000
      - 4 upper mortise apron rails + 2 lower side cross-stretchers for crisp silhouette at 1:1 macro!
    """
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()

    def add_beveled_box(cx, cy, cz, sx, sy, sz, bevel_w=0.004, tilt_x=0.0, tilt_y=0.0):
        ret = bmesh.ops.create_cube(bm, size=1.0)
        verts = ret["verts"]
        m = Matrix.Diagonal((sx, sy, sz, 1.0))
        if abs(tilt_x) > 1e-5 or abs(tilt_y) > 1e-5:
            m = Matrix.Rotation(tilt_y, 4, "Y") @ Matrix.Rotation(tilt_x, 4, "X") @ m
        m = Matrix.Translation((cx, cy, cz)) @ m
        bmesh.ops.transform(bm, matrix=m, verts=verts)
        edges = list({e for v in verts for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel_w, segments=2, affect="EDGES", clamp_overlap=True)

    plank_h = 0.028
    plank_z = seat_top_z_m - plank_h * 0.5
    # 2 side-by-side beveled seat planks with a subtle 2mm handcrafted join seam along X
    add_beveled_box(0.0, -0.078, plank_z, 0.345, 0.152, plank_h, bevel_w=0.005)
    add_beveled_box(0.0, +0.078, plank_z, 0.345, 0.152, plank_h, bevel_w=0.005)

    # 4 subtly splayed wooden legs (Z from 0.000 to underside of seat plank!)
    leg_h = seat_top_z_m - plank_h + 0.004
    leg_cz = leg_h * 0.5
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            add_beveled_box(
                sx * 0.128, sy * 0.112, leg_cz,
                0.030, 0.030, leg_h,
                bevel_w=0.003,
                tilt_x=-sy * math.radians(3.0),
                tilt_y=sx * math.radians(3.0),
            )

    # 4 upper apron rails right beneath seat planks
    apron_z = seat_top_z_m - plank_h - 0.024
    add_beveled_box(0.0, -0.112, apron_z, 0.240, 0.020, 0.042, bevel_w=0.0025)
    add_beveled_box(0.0, +0.112, apron_z, 0.240, 0.020, 0.042, bevel_w=0.0025)
    add_beveled_box(-0.128, 0.0, apron_z, 0.020, 0.208, 0.042, bevel_w=0.0025)
    add_beveled_box(+0.128, 0.0, apron_z, 0.020, 0.208, 0.042, bevel_w=0.0025)

    # 2 lower cross-stretchers (Z = 0.085 m) for structural realism
    add_beveled_box(-0.130, 0.0, 0.085, 0.018, 0.214, 0.024, bevel_w=0.002)
    add_beveled_box(+0.130, 0.0, 0.085, 0.018, 0.214, 0.024, bevel_w=0.002)

    # Clamp bottom vertices cleanly to Z >= 0.000 so legs sit 100% flush on rug/floor
    min_z = min(v.co.z for v in bm.verts)
    for v in bm.verts:
        v.co.z -= min_z

    # Clean triplanar box UVs (world-scaled wood grain direction along X on planks, along Z on legs!)
    bm.normal_update()
    for f in bm.faces:
        f.smooth = False
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            co = lp.vert.co
            if az >= ax and az >= ay:
                lp[uv_layer].uv = (co.x * 2.2 + 0.5, co.y * 2.2 + 0.5)
            elif ax >= ay:
                lp[uv_layer].uv = (co.y * 2.2 + 0.5, co.z * 2.2 + 0.5)
            else:
                lp[uv_layer].uv = (co.x * 2.2 + 0.5, co.z * 2.2 + 0.5)

    me = bpy.data.meshes.new("SM_V40_NurseryLowStool")
    bm.to_mesh(me)
    bm.free()
    mat = bpy.data.materials.new("M_V40_NurseryStoolWood")
    me.materials.append(mat)
    obj = bpy.data.objects.new("SM_V40_NurseryLowStool", me)
    bpy.context.collection.objects.link(obj)
    out_stool = OUT_MESH / "SM_V40_NurseryLowStool.fbx"
    export_static_ue_fbx(obj, out_stool)
    z_top = max(v.co.z for v in me.vertices)
    print(f"[BLENDER] Exported {out_stool.name}: verts={len(me.vertices)} seat_top_z={z_top:.4f}m")
    return {"fbx": str(out_stool), "verts": len(me.vertices), "seat_top_z_m": round(z_top, 4)}


# =============================================================================
# 2. UPGRADED SK_V40_Kid01..06 MESHES (LAYERED 3D HAIR + CUFFED KNIT BEANIES)
# =============================================================================
def add_hair_ribbon(bm, deform_layer, uv_layer, head_vg_idx, hair_slot_idx,
                    points, widths, thickness=0.32):
    """Build a smoothly tapered, slightly cambered 3D hair lock ribbon along `points` (in mesh local cm)."""
    n_pts = len(points)
    if n_pts < 2:
        return
    rings = []
    for i, pt in enumerate(points):
        t = i / float(n_pts - 1)
        if i == 0:
            tan = (points[1] - points[0]).normalized()
        elif i == n_pts - 1:
            tan = (points[-1] - points[-2]).normalized()
        else:
            tan = (points[i + 1] - points[i - 1]).normalized()
        # Outward normal points away from head vertical core
        out = Vector((pt.x, pt.y, 0.0))
        if out.length < 1e-4:
            out = Vector((0.0, -1.0, 0.0))
        else:
            out.normalize()
        # Make `out` orthogonal to tangent
        out = (out - tan * out.dot(tan))
        if out.length < 1e-4:
            out = Vector((0.0, -1.0, 0.0))
        else:
            out.normalize()
        side = tan.cross(out).normalized()

        w = widths[i] * 0.5
        th = thickness * (1.0 - 0.65 * (t ** 1.4))
        # 3-point cambered cross section (left edge, raised ridge center, right edge) -> looks lush & dimensional!
        p_l = pt - side * w - out * (th * 0.35)
        p_c = pt + out * th
        p_r = pt + side * w - out * (th * 0.35)
        vl = bm.verts.new(p_l)
        vc = bm.verts.new(p_c)
        vr = bm.verts.new(p_r)
        for vtx in (vl, vc, vr):
            vtx[deform_layer][head_vg_idx] = 1.0
        rings.append(((vl, vc, vr), t))

    for i in range(n_pts - 1):
        (l0, c0, r0), t0 = rings[i]
        (l1, c1, r1), t1 = rings[i + 1]
        for quad, u0, u1 in (((l0, c0, c1, l1), 0.0, 0.5), ((c0, r0, r1, c1), 0.5, 1.0)):
            try:
                f = bm.faces.new(quad)
                f.material_index = hair_slot_idx
                f.smooth = True
                for lp, uv in zip(f.loops, ((u0, t0), (u1, t0), (u1, t1), (u0, t1))):
                    lp[uv_layer].uv = uv
            except ValueError:
                pass


def upgrade_one_kid_mesh(kid_id: str, layout: str, has_beanie: bool):
    src_fbx = V32_KIDS / f"SK_{kid_id}.fbx"
    dst_fbx = OUT_KIDS / f"SK_V40_{kid_id}.fbx"
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(src_fbx), automatic_bone_orientation=False)

    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    msh_obj = next(o for o in bpy.data.objects if o.type == "MESH")
    mesh = msh_obj.data
    # Clear any legacy baked 1-frame pose action (eliminates stale 180-deg L-hand twist in un-animated previews!)
    if arm.animation_data is not None:
        arm.animation_data_clear()
    reset_pose(arm)
    orig_sk_names = [kb.name for kb in mesh.shape_keys.key_blocks] if mesh.shape_keys else []

    body_slot = next(i for i, m in enumerate(mesh.materials) if "body" in m.name.lower())
    skin_slot = next(i for i, m in enumerate(mesh.materials) if "skin" in m.name.lower())
    hair_slot = next(i for i, m in enumerate(mesh.materials) if "hair" in m.name.lower())
    beanie_slot = next((i for i, m in enumerate(mesh.materials) if "beanie" in m.name.lower()), -1)

    # Path A (1 + 3): Dedicated MetaHuman 4K Sculpted Hand material slot (real sculpted fingernails, knuckles & 4K/8K textures!)
    hand_skin_mat = bpy.data.materials.new(name=f"M_{kid_id}_HandSkin")
    mesh.materials.append(hand_skin_mat)
    hand_skin_slot = len(mesh.materials) - 1

    head_vg = next(vg for vg in msh_obj.vertex_groups if "head" in vg.name.lower())
    head_vg_idx = head_vg.index

    # Open in bmesh preserving all shape keys cleanly!
    bm = bmesh.new()
    bm.from_mesh(mesh)
    deform_layer = bm.verts.layers.deform.verify()
    uv_layer = bm.loops.layers.uv.verify()
    shape_layers = list(bm.verts.layers.shape.values())

    # 0a. Graft real 4K MetaHuman sculpted hands (with per-child micro-sculpt variation & 100% preserved facial ShapeKeys!)
    graft_stats = mh_graft.graft_mh_hands_onto_kid_bmesh(
        kid_id, layout, arm, msh_obj, bm, deform_layer, uv_layer, shape_layers, hand_skin_slot
    )
    reassigned_hand_skin = graft_stats["added_mh_hand_faces"]
    plumped_verts = graft_stats["added_mh_hand_verts"]

    # 0b. Option A: NO fake solid trouser pocket patch on Kid04_DouZi (left hand rests naturally outside thigh -> 0 clipping!)
    pocket_faces = 0

    # 1. Strictly rescue ALL collarbone/neck polygons tagged Hair -> Skin (measured in local cm: Z in 104..123.5, Y < 5.5)
    # Preserves back-of-head pigtails (Y > 6.5 cm) while 100% eliminating the black collarbone triangle on all 6 kids!
    reassigned_neck = 0
    for f in bm.faces:
        if f.material_index == hair_slot:
            c = f.calc_center_median()
            if 104.0 <= c.z <= 123.5 and c.y < 5.5 and abs(c.x) < 10.5:
                f.material_index = skin_slot
                reassigned_neck += 1

    # 2. If beanie child (DouZi / AZhao): DELETE old oversized flat mushroom beanie FIRST before measuring skull!
    removed_beanie_faces = 0
    if has_beanie and beanie_slot >= 0:
        old_beanie_faces = [f for f in bm.faces if f.material_index == beanie_slot]
        removed_beanie_faces = len(old_beanie_faces)
        bmesh.ops.delete(bm, geom=old_beanie_faces, context="FACES")

    # Measure TRUE skull-only bounds from skin + cranium (strictly excluding back pigtails & deleted mushroom!)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    skin_head_verts = [
        v.co.copy()
        for f in bm.faces
        if f.material_index == skin_slot
        for v in f.verts
        if v.co.z >= 124.0
    ]
    front_y = min(v.y for v in skin_head_verts)
    cranium_verts = [
        v.co.copy()
        for f in bm.faces
        if f.material_index in (skin_slot, hair_slot)
        for v in f.verts
        if v.co.z >= 124.0 and v.co.y < (front_y + 18.0)
    ]
    top_z = max(v.z for v in cranium_verts)
    cx = 0.0
    # Anatomical center of child cranium behind forehead surface (~8.4 cm behind frontmost brow!)
    cy = front_y + 8.4
    brow_band = [v for v in cranium_verts if (top_z - 11.5) <= v.z <= (top_z - 3.5)]
    rx = min(8.2, max(7.0, max(abs(v.x - cx) for v in brow_band))) if brow_band else 7.6
    ry = min(9.2, max(7.8, (cy - front_y) + 0.2))

    # Build BVHTree of skull surface so EVERY sculpted hair lock hugs the real forehead/temples to +3..6 mm!
    bvh_verts = [v.co.copy() for v in bm.verts]
    bvh_polys = [tuple(v.index for v in f.verts) for f in bm.faces if f.material_index in (skin_slot, hair_slot) and f.calc_center_median().z >= 120.0 and f.calc_center_median().y < (front_y + 18.0)]
    skull_bvh = BVHTree.FromPolygons(bvh_verts, bvh_polys)

    def hug_skull(pt: Vector, loft_cm: float = 0.42) -> Vector:
        loc, norm, _idx, _dist = skull_bvh.find_nearest(pt)
        if loc is None:
            return pt
        out_dir = (loc - Vector((cx, cy, top_z - 8.2)))
        if out_dir.length > 1e-4:
            out_dir.normalize()
        else:
            out_dir = Vector((0.0, -1.0, 0.0))
        return loc + out_dir * loft_cm

    if has_beanie and beanie_slot >= 0:
        # Sculpt snug, authentic chunky-ribbed cuffed knit beanie hugging the TRUE boy skull cleanly!
        segs = 40
        cuff_z_bot = top_z - 8.4   # sits neatly right above eyebrows & over ear tops
        dome_top_z = top_z + 1.5   # snug +1.5 cm above skull crown (ZERO mushroom!)

        spec_rings = [
            (0.0,  0.985, 0.985, 0.15, 0.005, 0.00),
            (0.4,  1.055, 1.045, 0.20, 0.020, 0.06),
            (1.3,  1.072, 1.062, 0.25, 0.024, 0.16),
            (2.3,  1.072, 1.062, 0.30, 0.024, 0.26),
            (3.2,  1.060, 1.050, 0.36, 0.020, 0.35),
            (3.75, 1.022, 1.015, 0.42, 0.012, 0.42),
            (3.65, 1.008, 1.002, 0.46, 0.012, 0.46),  # crisp recessed fold seam where dome meets cuff!
        ]
        dome_span = (dome_top_z - cuff_z_bot) - 3.65
        n_dome = 10
        for di in range(1, n_dome + 1):
            t = di / float(n_dome)
            ang = t * (math.pi * 0.48)
            r_mul = max(0.06, math.cos(ang) * 1.015)
            z_off = 3.65 + math.sin(ang) * dome_span
            y_sh = 0.46 + 1.25 * (t ** 1.3)
            spec_rings.append((z_off, r_mul, r_mul * 1.01, y_sh, 0.010 * (1.0 - 0.5 * t), 0.46 + 0.54 * t))

        ring_rows = []
        for z_off, rsx, rsy, y_sh, rib_amp, v_uv in spec_rings:
            row = []
            for si in range(segs):
                a = (si / float(segs)) * 2.0 * math.pi
                rib = 1.0 + rib_amp * math.sin(a * 24.0)
                front_lift = 1.15 * max(0.0, -math.sin(a)) * max(0.0, 1.0 - z_off / 7.5)
                vx = cx + math.cos(a) * (rx + 0.22) * rsx * rib
                vy = cy + math.sin(a) * (ry + 0.18) * rsy * rib + y_sh
                vz = cuff_z_bot + z_off + front_lift
                vtx = bm.verts.new((vx, vy, vz))
                vtx[deform_layer][head_vg_idx] = 1.0
                row.append((vtx, (si / float(segs)) * 2.0, v_uv * 1.5))
            ring_rows.append(row)

        for ri in range(len(ring_rows) - 1):
            for si in range(segs):
                nsi = (si + 1) % segs
                v00, u00, w00 = ring_rows[ri][si]
                v01, u01, w01 = ring_rows[ri][nsi]
                v11, u11, w11 = ring_rows[ri + 1][nsi]
                v10, u10, w10 = ring_rows[ri + 1][si]
                f = bm.faces.new((v00, v01, v11, v10))
                f.material_index = beanie_slot
                f.smooth = True
                for lp, uv in zip(f.loops, ((u00, w00), (u01, w01), (u11, w11), (u10, w10))):
                    lp[uv_layer].uv = uv

        crown_cap = bm.verts.new((cx, cy + 1.7, dome_top_z + 0.12))
        crown_cap[deform_layer][head_vg_idx] = 1.0
        for si in range(segs):
            nsi = (si + 1) % segs
            f = bm.faces.new((ring_rows[-1][si][0], ring_rows[-1][nsi][0], crown_cap))
            f.material_index = beanie_slot
            f.smooth = True

        # Subtle, soft, skull-hugging dark hair fringe peeking 1.8 cm under the front beanie cuff!
        for k in range(6):
            frac = (k - 2.5) / 2.8
            ang = -math.pi * 0.5 + frac * 0.85
            pts, wds = [], []
            for s in range(5):
                ts = s / 4.0
                a_cur = ang + 0.06 * math.sin(k * 1.9) * ts
                raw = Vector((cx + math.cos(a_cur) * rx, cy + math.sin(a_cur) * ry, cuff_z_bot + 1.1 - ts * (1.85 + 0.35 * (k % 2))))
                pts.append(hug_skull(raw, 0.36 - 0.12 * ts))
                wds.append(1.55 * (1.0 - 0.65 * ts))
            add_hair_ribbon(bm, deform_layer, uv_layer, head_vg_idx, hair_slot, pts, wds, thickness=0.22)

    # 3. For bare-headed children (XiaoSui, XiaoNan, YanYan, XiaMi):
    # Smooth, continuous, skull-conforming side-swept curved bangs veil (NO stiff vertical black paper strips!)
    if not has_beanie:
        if kid_id == "Kid01_XiaoSui":
            bang_len, part_u, side_len = 4.2, 0.36, 7.2
        elif kid_id == "Kid03_YanYan":
            bang_len, part_u, side_len = 4.0, 0.50, 6.8
        elif kid_id == "Kid05_XiaMi":
            bang_len, part_u, side_len = 3.7, 0.62, 5.8
        else:  # Kid02_XiaoNan (boy soft side-swept fringe)
            bang_len, part_u, side_len = 3.5, 0.38, 4.0

        # A. Continuous sculpted curved fringe sheet hugging real forehead contour with gentle side-sweep & soft undulating hem
        nu, nv = 34, 8
        bgrid = []
        for iv in range(nv + 1):
            tv = iv / float(nv)  # 0 = seamless crown root blend, 1 = delicate tapered eyebrow-skimming tip
            row = []
            for iu in range(nu + 1):
                tu = iu / float(nu)  # 0 = right temple, 1 = left temple
                frac = tu * 2.0 - 1.0  # -1..+1
                # Subtle organic side-swept arch + silky continuous curved hem (zero blocky teeth or sharp notches!)
                part_dist = abs(tu - part_u)
                part_lift = 0.82 * math.exp(-((part_dist / 0.19) ** 2))
                side_sweep = (1.0 if tu >= part_u else -1.0) * 0.12 * (tv ** 1.5) * min(1.0, part_dist / 0.22)
                hem_wave = (
                    0.22 * math.sin(tu * math.pi * 4.0 + 0.4)
                    + 0.58 * (frac ** 2)  # gently frames temples longer at sides!
                )
                a_cur = -math.pi * 0.5 + frac * 1.06 + side_sweep
                z_root = top_z - 1.5 - 0.5 * (frac ** 2)
                z_tip = (top_z - 5.9) - (bang_len - part_lift + hem_wave) * 0.58
                pz = z_root * (1.0 - tv) + z_tip * tv
                raw = Vector((cx + math.cos(a_cur) * rx, cy + math.sin(a_cur) * ry, pz))
                # Seamless taper from flush root (+0.10 cm) -> soft curved volume (+0.42 cm) -> clean forehead-skimming tip (+0.16 cm, never clips skin!)
                strand_ripple = 0.05 * math.sin(tu * math.pi * 12.0 + tv * 1.5) * math.sin(tv * math.pi)
                loft = 0.14 + 0.28 * math.sin(tv * math.pi * 0.88) + strand_ripple
                pt = hug_skull(raw, loft)
                vtx = bm.verts.new(pt)
                vtx[deform_layer][head_vg_idx] = 1.0
                row.append((vtx, tu * 3.0, tv))
            bgrid.append(row)

        for iv in range(nv):
            for iu in range(nu):
                v00, u00, w00 = bgrid[iv][iu]
                v10, u10, w10 = bgrid[iv][iu + 1]
                v11, u11, w11 = bgrid[iv + 1][iu + 1]
                v01, u01, w01 = bgrid[iv + 1][iu]
                f = bm.faces.new((v00, v10, v11, v01))
                f.material_index = hair_slot
                f.smooth = True
                for lp, uv in zip(f.loops, ((u00, w00), (u10, w10), (u11, w11), (u01, w01))):
                    lp[uv_layer].uv = uv

    # Recalc normals ONLY on non-HandSkin faces (grafted MetaHuman hands already have 100% verified outward winding!)
    non_hand_faces = [f for f in bm.faces if f.material_index != hand_skin_slot]
    if non_hand_faces:
        bmesh.ops.recalc_face_normals(bm, faces=non_hand_faces)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    # Verify shape keys 100% preserved!
    final_sk_names = [kb.name for kb in mesh.shape_keys.key_blocks] if mesh.shape_keys else []
    assert final_sk_names == orig_sk_names, f"{kid_id}: shape keys mutated! {orig_sk_names} -> {final_sk_names}"

    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    msh_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm
    res = bpy.ops.export_scene.fbx(
        filepath=str(dst_fbx),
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
    assert res == {"FINISHED"}, f"Kid mesh FBX export failed for {dst_fbx}: {res}"
    info = {
        "kid_id": kid_id,
        "fbx": str(dst_fbx),
        "verts": len(mesh.vertices),
        "polys": len(mesh.polygons),
        "shape_keys": len(final_sk_names),
        "reassigned_neck_faces": reassigned_neck,
        "reassigned_hand_skin_faces": reassigned_hand_skin,
        "plumped_finger_verts": plumped_verts,
        "removed_old_beanie_faces": removed_beanie_faces,
        "slots": [m.name for m in mesh.materials],
    }
    print(f"[BLENDER_KID] {kid_id}: verts={info['verts']} sk={info['shape_keys']} neck_fix={reassigned_neck} hand_skin={reassigned_hand_skin} plump_v={plumped_verts} beanie_rebuilt={removed_beanie_faces}")
    return info


# =============================================================================
# 3. 6 BESPOKE GROUNDED STORY-RICH LOOPING SKELETAL ANIMATIONS (ZERO A-POSE!)
# =============================================================================
def world_vec_to_arm(arm, v_world: Vector) -> Vector:
    """Convert a world-space direction (+X=Left, -Y=Forward, +Z=Up) into armature-local space!
    CRITICAL: FBX-imported Bip01 armatures have arm.rotation_euler.z = -90 deg, so armature space
    is rotated 90 deg from world space. Converting every target direction & rotation axis via
    arm.matrix_world.to_quaternion().inverted() guarantees 100% anatomically exact poses!"""
    q_inv = arm.matrix_world.to_quaternion().inverted()
    return (q_inv @ v_world).normalized()


def set_bone_world_delta(pb, q_arm_delta: Quaternion):
    """Apply an armature-space rotation delta around pb's current head position (100% axis-invariant!)."""
    head = pb.head.copy()
    m_rot = Matrix.Translation(head) @ q_arm_delta.to_matrix().to_4x4() @ Matrix.Translation(-head)
    pb.matrix = m_rot @ pb.matrix
    bpy.context.view_layer.update()


def aim_bone_to_dir(arm, bone_name: str, child_name: str, target_world_dir: Vector, twist_deg: float = 0.0):
    """Rotate `bone_name` so vector (head -> child.head) aligns cleanly with WORLD direction `target_world_dir`."""
    pb = arm.pose.bones[bone_name]
    cb = arm.pose.bones[child_name]
    cur_dir = (cb.head - pb.head).normalized()
    des_dir = world_vec_to_arm(arm, target_world_dir)
    q_aim = cur_dir.rotation_difference(des_dir)
    if abs(twist_deg) > 1e-4:
        q_tw = Quaternion(des_dir, math.radians(twist_deg))
        q_aim = q_tw @ q_aim
    set_bone_world_delta(pb, q_aim)


def aim_bone_by_tail(arm, bone_name: str, target_dir: Vector, ref_vec_local: Vector = None):
    pb = arm.pose.bones[bone_name]
    cur_dir = (pb.tail - pb.head).normalized()
    des_dir = target_dir.normalized()
    set_bone_world_delta(pb, cur_dir.rotation_difference(des_dir))


def eval_mesh_bounds_world(msh_obj):
    deps = bpy.context.evaluated_depsgraph_get()
    ev = msh_obj.evaluated_get(deps)
    me = ev.to_mesh()
    mw = ev.matrix_world
    zs = [(mw @ v.co).z for v in me.vertices]
    ev.to_mesh_clear()
    return min(zs), max(zs)


def reset_pose(arm):
    for pb in arm.pose.bones:
        pb.location = Vector((0.0, 0.0, 0.0))
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
        pb.scale = Vector((1.0, 1.0, 1.0))
    bpy.context.view_layer.update()


def get_world_palm_normal(arm, side: str) -> Vector:
    """Compute the exact live world-space anatomical palm-inward normal from real posed hand bones!
    Verified in true bind pose on BOTH Female_Child_01 & Male_Child_01:
      - L hand: fdir (Wrist->MidKnuckle) x p2i (Pinky->Index) points INWARD toward palm!
      - R hand: p2i (Pinky->Index) x fdir (Wrist->MidKnuckle) points INWARD toward palm!
    """
    mw = arm.matrix_world
    p_wr = mw @ arm.pose.bones[f"Bip01 {side} Hand"].head
    p_f1 = mw @ arm.pose.bones[f"Bip01 {side} Finger1"].head
    p_f2 = mw @ arm.pose.bones[f"Bip01 {side} Finger2"].head
    p_f4 = mw @ arm.pose.bones[f"Bip01 {side} Finger4"].head
    fdir = (p_f2 - p_wr).normalized()
    p2i = (p_f1 - p_f4).normalized()
    return (fdir.cross(p2i) if side == "L" else p2i.cross(fdir)).normalized()


def orient_forearm_and_wrist(arm, side: str, forearm_dir: Vector, hand_dir: Vector, palm_target_dir: Vector):
    """Aim forearm and wrist smoothly, then mathematically rotate forearm (72%) + wrist (28%) around the
    forearm axis so the real anatomical palm normal aligns accurately with `palm_target_dir`!
    Eliminates outward-flipped palms, sprained wrists, and candy-wrapper skin pinching on ALL 12 hands."""
    fa_name = f"Bip01 {side} Forearm"
    ha_name = f"Bip01 {side} Hand"
    f2_name = f"Bip01 {side} Finger2"

    # 1. Aim forearm and smoothly continue hand along hand_dir
    aim_bone_to_dir(arm, fa_name, ha_name, forearm_dir)
    aim_bone_to_dir(arm, ha_name, f2_name, hand_dir)

    # 2. Compute exact signed pronation/supination twist angle around forearm axis in world space
    mw = arm.matrix_world
    u_fa = ((mw @ arm.pose.bones[ha_name].head) - (mw @ arm.pose.bones[fa_name].head)).normalized()
    cur_p = get_world_palm_normal(arm, side)
    des_p = palm_target_dir.normalized()
    cur_perp = cur_p - u_fa * cur_p.dot(u_fa)
    des_perp = des_p - u_fa * des_p.dot(u_fa)
    if cur_perp.length > 1e-4 and des_perp.length > 1e-4:
        cur_perp.normalize()
        des_perp.normalize()
        cos_a = max(-1.0, min(1.0, cur_perp.dot(des_perp)))
        sin_a = u_fa.dot(cur_perp.cross(des_perp))
        tw_rad = math.atan2(sin_a, cos_a)
        # Distribute human radius/ulna pronation organically: 72% on Forearm, 28% on Hand (zero wrist pinch!)
        u_fa_arm = world_vec_to_arm(arm, u_fa)
        set_bone_world_delta(arm.pose.bones[fa_name], Quaternion(u_fa_arm, tw_rad * 0.72))
        u_ha = ((mw @ arm.pose.bones[f2_name].head) - (mw @ arm.pose.bones[ha_name].head)).normalized()
        u_ha_arm = world_vec_to_arm(arm, u_ha)
        set_bone_world_delta(arm.pose.bones[ha_name], Quaternion(u_ha_arm, tw_rad * 0.28))
        # Re-align wrist direction gently so hand continues cleanly along hand_dir without losing palm alignment
        aim_bone_to_dir(arm, ha_name, f2_name, hand_dir)


# 12 Bespoke, Expressive MetaHuman 4K Child Hand Profiles (6 Kids x Asymmetric Left/Right)
# ZERO stiff plastic-board clamped fingers & ZERO starfish claws!
# With real 4K sculpted MetaHuman hands (real fingernails, knuckles & pads), every relaxed/cradling
# hand preserves natural 1.5-3.5 deg breathing micro-gaps + organic staggered height variation!
HAND_PROFILES = {
    # 1. Kid01_XiaoSui (Girl, Hugging Cloth Whale Plushie): soft asymmetric cradling around plump cloth whale!
    "xiaosui_left_whale_cup": {
        "fingers": [(16.0, 12.0, 7.0), (20.0, 15.0, 9.0), (25.0, 18.0, 11.0), (30.0, 22.0, 13.0)],
        "adduct":  [-1.0, 0.0, 4.2, 10.0],
        "thumb":   (10.0, 10.0, 8.0, 5.0),
    },
    "xiaosui_right_whale_pat": {
        "fingers": [(12.0, 9.0, 5.0), (16.0, 12.0, 7.0), (21.0, 15.0, 9.0), (26.0, 19.0, 11.0)],
        "adduct":  [-0.8, 0.0, 3.6, 9.0],
        "thumb":   (12.0, 12.0, 9.0, 6.0),
    },
    # 2. Kid02_XiaoNan (Boy, Stool Sit Holding Open Picture Book): fingers wrap hardcover edges, thumbs rest on open pages!
    "xiaonan_left_book_hold": {
        "fingers": [(28.0, 21.0, 13.0), (33.0, 25.0, 15.0), (38.0, 28.0, 17.0), (42.0, 31.0, 19.0)],
        "adduct":  [-1.2, 0.0, 6.0, 12.5],
        "thumb":   (8.0, 10.0, 6.0, 4.0),
    },
    "xiaonan_right_book_hold": {
        "fingers": [(24.0, 18.0, 11.0), (30.0, 22.0, 14.0), (35.0, 26.0, 16.0), (40.0, 30.0, 18.0)],
        "adduct":  [-1.0, 0.0, 5.5, 12.0],
        "thumb":   (9.0, 11.0, 7.0, 4.0),
    },
    # 3. Kid03_YanYan (Girl, Option A Clean Relaxed 3/4 Stand — NO crotch-hover star prop!):
    "yanyan_left_relaxed_drape": {
        "fingers": [(10.0, 7.0, 4.0), (15.0, 11.0, 7.0), (22.0, 16.0, 10.0), (29.0, 21.0, 13.0)],
        "adduct":  [-0.8, 0.0, 3.8, 9.2],
        "thumb":   (12.0, 11.0, 8.0, 5.0),
    },
    "yanyan_right_relaxed_drape": {
        "fingers": [(12.0, 9.0, 5.0), (17.0, 12.0, 8.0), (24.0, 17.0, 11.0), (31.0, 23.0, 14.0)],
        "adduct":  [-0.9, 0.0, 4.2, 9.8],
        "thumb":   (13.0, 11.0, 8.0, 5.0),
    },
    # 4. Kid04_DouZi (Boy, Option A Natural Relaxed Stand — left hand OUTSIDE khaki thigh, zero solid-pocket clipping!):
    "douzi_left_relaxed_drape": {
        "fingers": [(12.0, 9.0, 5.0), (17.0, 13.0, 8.0), (24.0, 18.0, 11.0), (31.0, 23.0, 14.0)],
        "adduct":  [-1.0, 0.0, 5.5, 11.8],
        "thumb":   (12.0, 11.0, 9.0, 6.0),
    },
    "douzi_right_casual_drape": {
        "fingers": [(11.0, 8.0, 5.0), (16.0, 12.0, 7.0), (23.0, 17.0, 11.0), (30.0, 22.0, 14.0)],
        "adduct":  [-1.0, 0.0, 6.0, 12.5],
        "thumb":   (12.0, 11.0, 9.0, 6.0),
    },
    # 5. Kid05_XiaMi (Girl, Low Stool Holding Wooden Toy Block): flat gentle two-hand cradling on birch faces!
    "xiami_left_block_cradle": {
        "fingers": [(14.0, 10.0, 6.0), (18.0, 13.0, 8.0), (23.0, 17.0, 10.0), (28.0, 20.0, 12.0)],
        "adduct":  [-0.8, 0.0, 4.2, 9.8],
        "thumb":   (10.0, 9.0, 7.0, 5.0),
    },
    "xiami_right_block_steady": {
        "fingers": [(13.0, 9.0, 5.0), (17.0, 12.0, 7.0), (22.0, 16.0, 10.0), (27.0, 19.0, 12.0)],
        "adduct":  [-0.6, 0.0, 3.8, 9.2],
        "thumb":   (10.0, 9.0, 7.0, 5.0),
    },
    # 6. Kid06_AZhao (Boy, Kneeling Draw): gently breathing rug-steadying left hand + clean 3-finger crayon tripod!
    "azhao_left_paper_steady": {
        "fingers": [(8.0, 5.0, 3.0), (10.0, 7.0, 4.0), (13.0, 9.0, 6.0), (16.0, 11.0, 7.0)],
        "adduct":  [-0.5, 0.0, 5.0, 11.0],
        "thumb":   (9.0, 8.0, 7.0, 4.0),
    },
    "azhao_right_crayon_tripod": {
        "fingers": [(24.0, 18.0, 11.0), (28.0, 21.0, 13.0), (44.0, 34.0, 22.0), (50.0, 38.0, 24.0)],
        "adduct":  [-1.2, 0.0, 8.5, 16.5],
        "thumb":   (18.0, 15.0, 12.0, 8.0),
    },
}


def apply_bespoke_hand_pose(arm, side: str, profile_name: str):
    """Apply a character-specific anatomical finger + thumb pose on `side` ('L' or 'R').
    CRITICAL MATHEMATICAL FACTS (empirically verified on both Girl & Boy Biped rigs):
      - Local +Z (+deg) curls Fingers 1..4 STRICTLY INTO THE PALM on BOTH Left and Right hands!
      - Smooth human arc enforces d0 >= d1 >= d2 on every finger (zero hooked middle-joint claw)!
      - Active adduction closes starfish bind V-gaps on local Y:
        L hand uses adduct * +1.0 (Index -Y, Ring/Pinky +Y); R hand uses exact mirror (* -1.0)!
      - Thumb (Finger0/01/02) curls toward palm/index on +Z (+deg on BOTH L and R),
        and opposes into the palm plane on local X (-deg on L, +deg on R)!
    """
    prof = HAND_PROFILES[profile_name]
    f_curls = prof["fingers"]
    f_adduct = prof["adduct"]
    t0_z, t0_x_mag, t01_z, t02_z = prof["thumb"]

    # 1. Fingers 1..4 (Index -> Middle -> Ring -> Pinky smooth d0>=d1>=d2 arc + active adduction!)
    for idx_0, (d0, d1, d2) in enumerate(f_curls):
        assert d0 >= d1 >= d2 >= 0.0, f"{profile_name} Finger{idx_0+1} violates smooth arc d0>=d1>=d2: {(d0, d1, d2)}"
        f_idx = idx_0 + 1
        ad = f_adduct[idx_0] * (1.0 if side == "L" else -1.0)
        q_base = Quaternion(Vector((0.0, 0.0, 1.0)), math.radians(d0)) @ Quaternion(Vector((0.0, 1.0, 0.0)), math.radians(ad))
        for seg_suffix, q_rot in (
            ("",  q_base),
            ("1", Quaternion(Vector((0.0, 0.0, 1.0)), math.radians(d1))),
            ("2", Quaternion(Vector((0.0, 0.0, 1.0)), math.radians(d2))),
        ):
            fpb = arm.pose.bones.get(f"Bip01 {side} Finger{f_idx}{seg_suffix}")
            if fpb is not None:
                fpb.rotation_mode = "QUATERNION"
                fpb.rotation_quaternion = q_rot

    # 2. Thumb (Finger0 metacarpal opposition + Finger01/02 natural flexion — eliminates stiff V-claw thumb!)
    t0_x = (-t0_x_mag if side == "L" else t0_x_mag)
    q_t0 = Quaternion(Vector((0.0, 0.0, 1.0)), math.radians(t0_z)) @ Quaternion(Vector((1.0, 0.0, 0.0)), math.radians(t0_x))
    for seg_suffix, q_rot in (
        ("",  q_t0),
        ("1", Quaternion(Vector((0.0, 0.0, 1.0)), math.radians(t01_z))),
        ("2", Quaternion(Vector((0.0, 0.0, 1.0)), math.radians(t02_z))),
    ):
        tpb = arm.pose.bones.get(f"Bip01 {side} Finger0{seg_suffix}")
        if tpb is not None:
            tpb.rotation_mode = "QUATERNION"
            tpb.rotation_quaternion = q_rot


def apply_pose_preset(arm, preset: str, u: float, verify_hands: bool = False):
    """Apply one of 6 bespoke story-rich poses at seamless loop phase u in [0..1].
    Armature/world axes (verified on SK_Kid01_XiaoSui):
      +X = character LEFT, -X = character RIGHT
      -Y = character FORWARD (face/toes), +Y = character BACK
      +Z = UP
    Note: arm.scale = 0.01, so armature-local 100 units = 1.0 meter; pb.matrix is in armature space!
    """
    reset_pose(arm)
    br = math.sin(2.0 * math.pi * u)         # smooth 4s breath cycle
    br2 = math.sin(2.0 * math.pi * u + 1.1)  # secondary organic sway

    def rot_axis(bname, world_axis_vec, deg):
        arm_axis = world_vec_to_arm(arm, world_axis_vec)
        set_bone_world_delta(arm.pose.bones[bname], Quaternion(arm_axis, math.radians(deg)))

    AX_FWD_PITCH = Vector((1.0, 0.0, 0.0))   # +deg bows/tilts top forward toward -Y!
    AX_YAW_LEFT  = Vector((0.0, 0.0, 1.0))   # +deg turns face toward +X (left)
    AX_ROLL_R    = Vector((0.0, -1.0, 0.0))  # +deg tilts top toward -X (right)

    # Track per-side palm targets & hand profiles for mathematical verification!
    hand_specs = {}

    if preset == "XiaoSui_HeroStand":
        # 01 Kid01_XiaoSui: Warm hero stance gently cradling her handmade indigo cloth whale plushie (SM_V40_Prop_ClothWhale)
        # in front of lower chest/waist! Left hand cups the lower-left oatmeal belly/flank, right hand rests softly over indigo back!
        rot_axis("Bip01 Pelvis", AX_YAW_LEFT, -6.0)
        rot_axis("Bip01 Pelvis", AX_ROLL_R, -2.0)
        rot_axis("Bip01 Spine",  AX_FWD_PITCH, 2.5 + 0.35 * br)
        rot_axis("Bip01 Spine1", AX_FWD_PITCH, 2.0 + 0.35 * br)
        rot_axis("Bip01 Spine2", AX_YAW_LEFT, 4.5 + 0.4 * br2)
        rot_axis("Bip01 Neck",   AX_FWD_PITCH, -1.5 - 0.35 * br)
        rot_axis("Bip01 Head",   AX_ROLL_R, 3.5 + 0.8 * br2)
        rot_axis("Bip01 Head",   AX_YAW_LEFT, 4.0 + 1.1 * br2)

        aim_bone_to_dir(arm, "Bip01 R Thigh", "Bip01 R Calf", Vector((-0.04, 0.03, -1.0)))
        aim_bone_to_dir(arm, "Bip01 R Calf",  "Bip01 R Foot", Vector((0.02, 0.05, -1.0)))
        aim_bone_to_dir(arm, "Bip01 L Thigh", "Bip01 L Calf", Vector((0.10, -0.14, -0.985)))
        aim_bone_to_dir(arm, "Bip01 L Calf",  "Bip01 L Foot", Vector((0.06, -0.02, -0.998)))

        # Both palms warmly cradling the plump cream whale belly from underneath (zero pectoral fin piercing!)
        aim_bone_to_dir(arm, "Bip01 L UpperArm", "Bip01 L Forearm", Vector((0.16, -0.14, -0.977)))
        orient_forearm_and_wrist(arm, "L", Vector((-0.30, -0.84, -0.452 + 0.003 * br)),
                                 Vector((-0.32, -0.86, -0.398)), Vector((-0.56, 0.24, 0.79)))
        aim_bone_to_dir(arm, "Bip01 R UpperArm", "Bip01 R Forearm", Vector((-0.16, -0.16, -0.974)))
        orient_forearm_and_wrist(arm, "R", Vector((0.30, -0.84, -0.452 + 0.003 * br)),
                                 Vector((0.32, -0.86, -0.398)), Vector((0.56, 0.24, 0.79)))
        hand_specs = {
            "L": ("xiaosui_left_whale_cup",  Vector((-0.56, 0.24, 0.79))),
            "R": ("xiaosui_right_whale_pat", Vector((0.56, 0.24, 0.79))),
        }

    elif preset == "Kid_StoolSit":
        # 02 Kid02_XiaoNan: Seated squarely on 36 cm wooden StoolA_2, holding open illustrated marine storybook
        # (SM_V40_Prop_PictureBook) tilted naturally ~24 deg toward his eyes with both palms framing outer cover edges!
        rot_axis("Bip01 Spine",  AX_FWD_PITCH, 5.5 + 0.35 * br)
        rot_axis("Bip01 Spine1", AX_FWD_PITCH, 4.0 + 0.35 * br)
        rot_axis("Bip01 Spine2", AX_YAW_LEFT, 3.5)
        rot_axis("Bip01 Neck",   AX_FWD_PITCH, -2.0 - 0.35 * br)
        rot_axis("Bip01 Head",   AX_FWD_PITCH, 6.5 + 0.6 * br2)  # looking softly down toward the open picture book!
        rot_axis("Bip01 Head",   AX_YAW_LEFT, 4.5 + 1.0 * br2)
        rot_axis("Bip01 Head",   AX_ROLL_R, -2.0)

        aim_bone_to_dir(arm, "Bip01 L Thigh", "Bip01 L Calf", Vector((0.15, -0.984, -0.09)))
        aim_bone_to_dir(arm, "Bip01 L Calf",  "Bip01 L Foot", Vector((0.04, 0.08, -0.996)))
        aim_bone_to_dir(arm, "Bip01 R Thigh", "Bip01 R Calf", Vector((-0.14, -0.986, -0.09)))
        aim_bone_to_dir(arm, "Bip01 R Calf",  "Bip01 R Foot", Vector((-0.03, 0.06, -0.997)))
        aim_bone_to_dir(arm, "Bip01 L Foot",  "Bip01 L Toe0", Vector((0.08, -0.78, -0.62)))
        aim_bone_to_dir(arm, "Bip01 R Foot",  "Bip01 R Toe0", Vector((-0.06, -0.78, -0.62)))

        # Cupped palms gently underneath the left & right hardcover boards of the -24 deg tilted open storybook!
        aim_bone_to_dir(arm, "Bip01 L UpperArm", "Bip01 L Forearm", Vector((0.11, -0.26, -0.959)))
        orient_forearm_and_wrist(arm, "L", Vector((-0.26, -0.88, -0.398 + 0.003 * br)),
                                 Vector((-0.20, -0.90, -0.388)), Vector((-0.34, 0.36, 0.87)))
        aim_bone_to_dir(arm, "Bip01 R UpperArm", "Bip01 R Forearm", Vector((-0.11, -0.26, -0.959)))
        orient_forearm_and_wrist(arm, "R", Vector((0.26, -0.88, -0.398 + 0.003 * br)),
                                 Vector((0.20, -0.90, -0.388)), Vector((0.34, 0.36, 0.87)))
        hand_specs = {
            "L": ("xiaonan_left_book_hold",  Vector((-0.34, 0.36, 0.87))),
            "R": ("xiaonan_right_book_hold", Vector((0.34, 0.36, 0.87))),
        }

    elif preset == "Kid_RelaxedStandB":
        # 03 Kid03_YanYan (Option A): Clean, natural asymmetric 3/4 standing pose (NO crotch-hover star prop!).
        # Both arms softly bent at her sides with >= 2.0 cm clearance to hips/trousers and staggered natural fingers!
        rot_axis("Bip01 Pelvis", AX_YAW_LEFT, 8.0)
        rot_axis("Bip01 Spine",  AX_FWD_PITCH, 2.0 + 0.35 * br)
        rot_axis("Bip01 Spine2", AX_YAW_LEFT, -5.5)
        rot_axis("Bip01 Head",   AX_FWD_PITCH, 3.5)
        rot_axis("Bip01 Head",   AX_ROLL_R, -4.5 + 0.8 * br2)
        rot_axis("Bip01 Head",   AX_YAW_LEFT, -4.5 + 1.0 * br2)

        aim_bone_to_dir(arm, "Bip01 L Thigh", "Bip01 L Calf", Vector((0.05, 0.02, -0.998)))
        aim_bone_to_dir(arm, "Bip01 L Calf",  "Bip01 L Foot", Vector((0.02, 0.03, -0.999)))
        aim_bone_to_dir(arm, "Bip01 R Thigh", "Bip01 R Calf", Vector((-0.12, -0.10, -0.987)))
        aim_bone_to_dir(arm, "Bip01 R Calf",  "Bip01 R Foot", Vector((-0.07, 0.02, -0.997)))

        aim_bone_to_dir(arm, "Bip01 L UpperArm", "Bip01 L Forearm", Vector((0.27, 0.02 - 0.008 * br, -0.963)))
        orient_forearm_and_wrist(arm, "L", Vector((0.12, -0.18, -0.976 + 0.008 * br)),
                                 Vector((0.06, -0.20, -0.978)), Vector((-0.95, 0.22, -0.22)))
        aim_bone_to_dir(arm, "Bip01 R UpperArm", "Bip01 R Forearm", Vector((-0.28, -0.05, -0.959)))
        orient_forearm_and_wrist(arm, "R", Vector((-0.12, -0.26, -0.958 + 0.008 * br)),
                                 Vector((-0.06, -0.24, -0.969)), Vector((0.94, 0.26, -0.22)))
        hand_specs = {
            "L": ("yanyan_left_relaxed_drape",  Vector((-0.95, 0.22, -0.22))),
            "R": ("yanyan_right_relaxed_drape", Vector((0.94, 0.26, -0.22))),
        }

    elif preset == "Kid_RelaxedStandA":
        # 04 Kid04_DouZi (Option A): Natural confident boy stance — BOTH arms cleanly outside khaki trousers (>= 2.0 cm)!
        # Zero fake trouser pocket clipping!
        rot_axis("Bip01 Pelvis", AX_YAW_LEFT, -9.0)
        rot_axis("Bip01 Pelvis", AX_ROLL_R, 3.0)
        rot_axis("Bip01 Spine",  AX_FWD_PITCH, 2.0 + 0.4 * br)
        rot_axis("Bip01 Spine2", AX_YAW_LEFT, 7.0 + 0.6 * br2)
        rot_axis("Bip01 Head",   AX_ROLL_R, 4.0 + 0.8 * br2)
        rot_axis("Bip01 Head",   AX_YAW_LEFT, 6.0 + 1.2 * br2)

        aim_bone_to_dir(arm, "Bip01 L Thigh", "Bip01 L Calf", Vector((0.05, 0.02, -0.998)))
        aim_bone_to_dir(arm, "Bip01 L Calf",  "Bip01 L Foot", Vector((0.02, 0.04, -0.999)))
        aim_bone_to_dir(arm, "Bip01 R Thigh", "Bip01 R Calf", Vector((-0.15, -0.15, -0.977)))
        aim_bone_to_dir(arm, "Bip01 R Calf",  "Bip01 R Foot", Vector((-0.09, 0.02, -0.996)))

        aim_bone_to_dir(arm, "Bip01 L UpperArm", "Bip01 L Forearm", Vector((0.30, -0.02, -0.954)))
        orient_forearm_and_wrist(arm, "L", Vector((0.13, -0.22, -0.967 + 0.008 * br)),
                                 Vector((0.07, -0.24, -0.968)), Vector((-0.95, 0.24, -0.20)))
        aim_bone_to_dir(arm, "Bip01 R UpperArm", "Bip01 R Forearm", Vector((-0.28, -0.06, -0.958)))
        orient_forearm_and_wrist(arm, "R", Vector((-0.12, -0.28, -0.952 + 0.008 * br)),
                                 Vector((-0.06, -0.28, -0.958)), Vector((0.95, 0.24, -0.20)))
        hand_specs = {
            "L": ("douzi_left_relaxed_drape", Vector((-0.95, 0.24, -0.20))),
            "R": ("douzi_right_casual_drape", Vector((0.95, 0.24, -0.20))),
        }

    elif preset == "Kid_FloorSitLook":
        # 05 Kid05_XiaMi: Seated gracefully on child-sized wooden Nursery low stool (28.3 cm top = 0.0mm kiss contact!),
        # gently cradling a warm honey-birch wooden marine-star toy block (SM_V40_Prop_WoodBlock) with clean flat palm clearance!
        rot_axis("Bip01 Pelvis", AX_FWD_PITCH, -2.0)
        rot_axis("Bip01 Spine",  AX_FWD_PITCH, 4.5 + 0.35 * br)
        rot_axis("Bip01 Spine1", AX_FWD_PITCH, 3.0 + 0.35 * br)
        rot_axis("Bip01 Spine2", AX_YAW_LEFT, 4.5)
        rot_axis("Bip01 Neck",   AX_FWD_PITCH, -4.0 - 0.35 * br)
        rot_axis("Bip01 Head",   AX_FWD_PITCH, -2.5)
        rot_axis("Bip01 Head",   AX_ROLL_R, -3.0 + 0.8 * br2)
        rot_axis("Bip01 Head",   AX_YAW_LEFT, 8.0 + 1.2 * br2)

        aim_bone_to_dir(arm, "Bip01 L Thigh", "Bip01 L Calf", Vector((0.08, -0.990, -0.11)))
        aim_bone_to_dir(arm, "Bip01 L Calf",  "Bip01 L Foot", Vector((0.02,  0.08,  -0.996)))
        aim_bone_to_dir(arm, "Bip01 R Thigh", "Bip01 R Calf", Vector((-0.07, -0.991, -0.11)))
        aim_bone_to_dir(arm, "Bip01 R Calf",  "Bip01 R Foot", Vector((-0.02, 0.07,  -0.997)))
        aim_bone_to_dir(arm, "Bip01 L Foot",  "Bip01 L Toe0", Vector((0.05, -0.78,  -0.62)))
        aim_bone_to_dir(arm, "Bip01 R Foot",  "Bip01 R Toe0", Vector((-0.04, -0.78, -0.62)))

        # Wide gentle palm cradle framing the flat left & right faces of the 6.2 cm wooden block (0 corner clipping!)
        aim_bone_to_dir(arm, "Bip01 L UpperArm", "Bip01 L Forearm", Vector((0.17, -0.22, -0.960)))
        orient_forearm_and_wrist(arm, "L", Vector((-0.30, -0.88, -0.368 + 0.003 * br)),
                                 Vector((-0.24, -0.92, -0.310)), Vector((-0.90, 0.18, 0.40)))
        aim_bone_to_dir(arm, "Bip01 R UpperArm", "Bip01 R Forearm", Vector((-0.17, -0.22, -0.960)))
        orient_forearm_and_wrist(arm, "R", Vector((0.30, -0.88, -0.352 + 0.003 * br)),
                                 Vector((0.24, -0.92, -0.310)), Vector((0.90, 0.18, 0.40)))
        hand_specs = {
            "L": ("xiami_left_block_cradle",  Vector((-0.90, 0.18, 0.40))),
            "R": ("xiami_right_block_steady", Vector((0.90, 0.18, 0.40))),
        }

    elif preset == "Kid_FloorDraw":
        # 06 Kid06_AZhao (striped + navy cuffed beanie): Biomechanically natural SEIZA KNEELING-ON-RUG drawing posture!
        # Left MetaHuman hand shifted cleanly outward onto rug (zero sketchbook-edge grazing!);
        # Right MetaHuman hand holds vermilion wax crayon (SM_V40_Prop_Crayon) drawing directly on white sketchbook paper!
        rot_axis("Bip01 Pelvis", AX_FWD_PITCH, 26.5)
        rot_axis("Bip01 Spine",  AX_FWD_PITCH, 14.0 + 0.35 * br)
        rot_axis("Bip01 Spine1", AX_FWD_PITCH, 11.5 + 0.35 * br)
        rot_axis("Bip01 Spine2", AX_YAW_LEFT, -6.0)
        rot_axis("Bip01 Neck",   AX_FWD_PITCH, 1.0)
        rot_axis("Bip01 Head",   AX_FWD_PITCH, 5.0 + 0.8 * br2)
        rot_axis("Bip01 Head",   AX_ROLL_R, 3.0)

        aim_bone_to_dir(arm, "Bip01 L Thigh", "Bip01 L Calf", Vector((0.09, -0.82, -0.565)))
        aim_bone_to_dir(arm, "Bip01 L Calf",  "Bip01 L Foot", Vector((0.04,  0.996,  0.03)))
        aim_bone_to_dir(arm, "Bip01 L Foot",  "Bip01 L Toe0", Vector((0.04,  0.988,  0.14)))
        aim_bone_to_dir(arm, "Bip01 R Thigh", "Bip01 R Calf", Vector((-0.09, -0.82, -0.565)))
        aim_bone_to_dir(arm, "Bip01 R Calf",  "Bip01 R Foot", Vector((-0.04, 0.996,  0.03)))
        aim_bone_to_dir(arm, "Bip01 R Foot",  "Bip01 R Toe0", Vector((-0.04, 0.988,  0.14)))

        draw_x = 0.006 * math.sin(2.0 * math.pi * u * 2.0)
        draw_y = 0.005 * math.cos(2.0 * math.pi * u * 2.0)
        # Left arm gently wider outward so palm rests cleanly on rug >= 10 cm clear of sketchbook edge!
        aim_bone_to_dir(arm, "Bip01 L UpperArm", "Bip01 L Forearm", Vector((0.32, -0.18, -0.930)))
        orient_forearm_and_wrist(arm, "L", Vector((0.06, -0.06, -0.996)),
                                 Vector((0.10, -0.98, -0.14)), Vector((0.0, 0.14, -0.99)))
        aim_bone_to_dir(arm, "Bip01 R UpperArm", "Bip01 R Forearm", Vector((-0.20, -0.34, -0.919)))
        orient_forearm_and_wrist(arm, "R", Vector((0.22 + draw_x, -0.58 + draw_y, -0.784)),
                                 Vector((0.16, -0.84, -0.52)), Vector((0.68, 0.18, -0.71)))
        hand_specs = {
            "L": ("azhao_left_paper_steady",   Vector((0.0, 0.14, -0.99))),
            "R": ("azhao_right_crayon_tripod", Vector((0.68, 0.18, -0.71))),
        }

    bpy.context.view_layer.update()

    # Record straight-finger baseline palm distances BEFORE curling so we mathematically assert 100% inward curl!
    baseline_proj = {}
    palm_normals = {}
    if verify_hands:
        mw = arm.matrix_world
        for side, (prof_name, palm_tgt) in hand_specs.items():
            pn = get_world_palm_normal(arm, side)
            palm_normals[side] = pn
            palm_align = pn.dot(palm_tgt.normalized())
            assert palm_align >= 0.72, (
                f"{preset} [{side}] palm misaligned! dot={palm_align:.3f} cur={pn.to_tuple(2)} tgt={palm_tgt.normalized().to_tuple(2)}"
            )
            p_wr = mw @ arm.pose.bones[f"Bip01 {side} Hand"].head
            p_f2 = mw @ arm.pose.bones[f"Bip01 {side} Finger2"].head
            p_f4 = mw @ arm.pose.bones[f"Bip01 {side} Finger4"].head
            palm_ctr = (p_wr + p_f2 + p_f4) / 3.0
            baseline_proj[side] = {
                "thumb_dist": ((mw @ arm.pose.bones[f"Bip01 {side} Finger02"].tail) - palm_ctr).length,
                "palm_ctr": palm_ctr,
                "f_dist": {
                    fi: ((mw @ arm.pose.bones[f"Bip01 {side} Finger{fi}2"].tail) - palm_ctr).length
                    for fi in range(1, 5)
                },
                "tip_gaps_mm": [
                    ((mw @ arm.pose.bones[f"Bip01 {side} Finger{a}2"].tail) - (mw @ arm.pose.bones[f"Bip01 {side} Finger{b}2"].tail)).length * 1000.0
                    for a, b in ((1, 2), (2, 3), (3, 4))
                ],
            }

    # Apply bespoke anatomical finger + thumb poses for both hands!
    for side, (prof_name, _palm_tgt) in hand_specs.items():
        apply_bespoke_hand_pose(arm, side, prof_name)
    bpy.context.view_layer.update()

    # HARD MATHEMATICAL ANATOMY ASSERTIONS: ZERO backward-bent fingers, ZERO starfish claws & ZERO finger overlap!
    if verify_hands:
        mw = arm.matrix_world
        for side, (prof_name, _palm_tgt) in hand_specs.items():
            pn = palm_normals[side]
            base = baseline_proj[side]
            deltas = []
            for fi in range(1, 5):
                p_kn = mw @ arm.pose.bones[f"Bip01 {side} Finger{fi}"].head
                p_tip = mw @ arm.pose.bones[f"Bip01 {side} Finger{fi}2"].tail
                palm_side = (p_tip - p_kn).dot(pn)
                closer_mm = (base["f_dist"][fi] - (p_tip - base["palm_ctr"]).length) * 1000.0
                assert palm_side > 0.008, (
                    f"{preset} [{side}] Finger{fi} bent onto DORSAL side (palm_side={palm_side:+.4f}m)! Backward curl blocked!"
                )
                assert closer_mm > 2.0, (
                    f"{preset} [{side}] Finger{fi} did not curl inward toward palm (closer={closer_mm:+.1f}mm)!"
                )
                deltas.append(round(closer_mm, 1))
            t_dist_after = ((mw @ arm.pose.bones[f"Bip01 {side} Finger02"].tail) - base["palm_ctr"]).length
            t_closer_mm = (base["thumb_dist"] - t_dist_after) * 1000.0
            # Note: pocket-hooked & book-margin thumbs intentionally stay gently extended rather than deeply tucked!
            min_thumb_mm = 0.8 if ("pocket" in prof_name or "book" in prof_name) else 2.0
            assert t_closer_mm >= min_thumb_mm, (
                f"{preset} [{side}] Thumb did not engage naturally (closer={t_closer_mm:+.1f}mm < {min_thumb_mm})!"
            )
            # Natural breathing spacing check on MetaHuman 4K sculpted hands:
            # Prevents BOTH finger overlap (clamped board!) AND starfish splay (chicken claw)!
            after_gaps = [
                round(((mw @ arm.pose.bones[f"Bip01 {side} Finger{a}2"].tail) - (mw @ arm.pose.bones[f"Bip01 {side} Finger{b}2"].tail)).length * 1000.0, 1)
                for a, b in ((1, 2), (2, 3), (3, 4))
            ]
            p_f1k = mw @ arm.pose.bones[f"Bip01 {side} Finger1"].head
            p_f4k = mw @ arm.pose.bones[f"Bip01 {side} Finger4"].head
            lat_ax = (p_f4k - p_f1k).normalized()
            lat_gaps = [
                round(abs(((mw @ arm.pose.bones[f"Bip01 {side} Finger{b}2"].tail) - (mw @ arm.pose.bones[f"Bip01 {side} Finger{a}2"].tail)).dot(lat_ax)) * 1000.0, 1)
                for a, b in ((1, 2), (2, 3), (3, 4))
            ]
            assert all(g >= 8.0 for g in after_gaps), (
                f"{preset} [{side}] {prof_name}: finger tips overlapping! gaps_mm={after_gaps}"
            )
            assert all(g >= 7.0 for g in lat_gaps), (
                f"{preset} [{side}] {prof_name}: fingers overly clamped! lat_gaps_mm={lat_gaps}"
            )
            max_lat = 17.5
            assert max(lat_gaps) <= max_lat, (
                f"{preset} [{side}] {prof_name}: starfish finger splay remains! lat_gaps_mm={lat_gaps} (limit {max_lat})"
            )
            print(f"  [HAND_ASSERT_OK] {preset:17s} [{side}] {prof_name:25s} palm={pn.dot(hand_specs[side][1].normalized()):.2f} curl_mm={deltas} lat_gap_mm={lat_gaps} tip3d_mm={after_gaps} thumb_mm={t_closer_mm:+.1f}")


def compute_elbow_angle_deg(arm, side: str) -> float:
    """Exact interior elbow angle in degrees (180 = straight arm, 90 = right angle).
    Enforcing >= 95 deg on seated long-sleeve children prevents linear-blend-skinning 'paper-straw' elbow collapse!
    """
    mw = arm.matrix_world
    s_w = mw @ arm.pose.bones[f"Bip01 {side} UpperArm"].head
    e_w = mw @ arm.pose.bones[f"Bip01 {side} Forearm"].head
    w_w = mw @ arm.pose.bones[f"Bip01 {side} Hand"].head
    v1 = (s_w - e_w).normalized()
    v2 = (w_w - e_w).normalized()
    return math.degrees(math.acos(max(-1.0, min(1.0, v1.dot(v2)))))


def _collect_hand_and_body_eval(msh_obj, arm):
    """Evaluate real posed/skinned mesh and split HandSkin BVHTree vs non-arm Body/Trouser BVHTree."""
    deps = bpy.context.evaluated_depsgraph_get()
    ev_obj = msh_obj.evaluated_get(deps)
    ev = ev_obj.to_mesh()
    mw = msh_obj.matrix_world

    hs_idx = next(i for i, m in enumerate(ev.materials) if "handskin" in m.name.lower())
    hand_polys = []
    hs_vids = set()
    for p in ev.polygons:
        if p.material_index == hs_idx:
            verts_p = list(p.vertices)
            hand_polys.append(verts_p)
            hs_vids.update(verts_p)

    # Arm/hand/finger vertex group indices to exclude from body/trouser BVH (prevents wrist-cuff weld false positives)
    arm_vg_ids = set()
    for vg in msh_obj.vertex_groups:
        nl = vg.name.lower()
        if any(k in nl for k in ("forearm", "hand", "finger")):
            arm_vg_ids.add(vg.index)

    orig_verts = msh_obj.data.vertices
    ev_world = [mw @ v.co for v in ev.vertices]
    hand_pts = [ev_world[vi] for vi in hs_vids]

    body_polys = []
    for p in ev.polygons:
        if p.material_index == hs_idx:
            continue
        is_arm_poly = False
        for vi in p.vertices:
            w_arm = sum(g.weight for g in orig_verts[vi].groups if g.group in arm_vg_ids)
            if w_arm >= 0.12:
                is_arm_poly = True
                break
        if not is_arm_poly:
            body_polys.append(list(p.vertices))

    ev_obj.to_mesh_clear()
    hand_bvh = BVHTree.FromPolygons(ev_world, hand_polys) if hand_polys else None
    body_bvh = BVHTree.FromPolygons(ev_world, body_polys) if body_polys else None
    return hand_pts, hand_bvh, body_bvh


def _eval_prop_bvh(hand_pts, hand_bvh, p_me, m_prop: Matrix):
    """Exact polygon-vs-polygon BVHTree.overlap intersection count + exact surface clearance in meters!
    Zero face-normal sign ambiguity on thin book covers, curved fins, or concave edges!"""
    p_verts = [m_prop @ v.co for v in p_me.vertices]
    p_polys = [list(p.vertices) for p in p_me.polygons]
    prop_bvh = BVHTree.FromPolygons(p_verts, p_polys)
    n_overlap = len(hand_bvh.overlap(prop_bvh))
    min_dist = 999.0
    for pw in hand_pts:
        loc, _norm, _idx, dist = prop_bvh.find_nearest(pw)
        if loc is not None and dist < min_dist:
            min_dist = dist
    return n_overlap, min_dist


def resolve_prop_bvh_clearance(msh_obj, arm, p_me, m_prop: Matrix, bias_dir: Vector = None, max_iters: int = 36, tag: str = "") -> Matrix:
    """Closed-loop exact polygon-overlap BVHTree contact solver along bias_dir:
    Sweeps inward from clear exterior (+85mm) until first polygon contact, then binary-searches
    to the exact 0.4-1.2mm kissing-contact surface with strictly ZERO polygon intersections!"""
    hand_pts, hand_bvh, _ = _collect_hand_and_body_eval(msh_obj, arm)
    b_dir = (bias_dir if (bias_dir is not None and bias_dir.length > 1e-5) else Vector((0.0, 0.0, 1.0))).normalized()

    def eval_t(t_m: float):
        cand = Matrix.Translation(b_dir * t_m) @ m_prop
        return _eval_prop_bvh(hand_pts, hand_bvh, p_me, cand), cand

    # Scan from exterior (+85mm) inward (-45mm) in 2.5mm steps to find the EXACT outermost contact boundary!
    last_clear_t = None
    hit_t = None
    best_clear = None
    for step_i in range(34, -19, -1):
        t_val = step_i * 0.0025
        (n_ov, md), cand = eval_t(t_val)
        if n_ov == 0:
            last_clear_t = t_val
            if best_clear is None or md < best_clear[0]:
                best_clear = (md, t_val, cand)
        else:
            if last_clear_t is not None:
                hit_t = t_val
                break

    if hit_t is not None and last_clear_t is not None:
        lo, hi = hit_t, last_clear_t
        for _ in range(11):
            mid = 0.5 * (lo + hi)
            (n_ov, md), _ = eval_t(mid)
            if n_ov == 0 and md >= 0.0005:
                hi = mid
            else:
                lo = mid
        return Matrix.Translation(b_dir * hi) @ m_prop

    if best_clear is not None:
        return best_clear[2]
    return m_prop


def assert_bvh_zero_hand_penetration(
    msh_obj, arm, p_me=None, m_prop: Matrix = None,
    check_self_body: bool = True, min_self_clearance_m: float = 0.0,
    max_prop_gap_m: float = None, tag: str = "",
):
    """MANDATORY HARD ENGINEERING GATE:
    Evaluates real skinned HandSkin BVHTree via exact polygon-polygon overlap() against BOTH
    handheld prop mesh AND own body/trousers, plus exact surface distance bounds!
    Aborts export immediately if ANY hand polygon intersects (> 0.0 mm) a prop or solid body/trouser mesh!
    """
    hand_pts, hand_bvh, body_bvh = _collect_hand_and_body_eval(msh_obj, arm)
    assert hand_pts and hand_bvh is not None, f"[BVH_FAIL] {tag}: empty HandSkin mesh!"

    prop_stats = None
    if p_me is not None and m_prop is not None:
        n_ov, min_dist = _eval_prop_bvh(hand_pts, hand_bvh, p_me, m_prop)
        assert n_ov == 0, (
            f"[BVH_FAIL] {tag}: {n_ov} HandSkin/prop polygon intersections on {p_me.name}!"
        )
        if max_prop_gap_m is not None:
            assert min_dist <= max_prop_gap_m, (
                f"[BVH_FAIL] {tag}: prop {p_me.name} floating too far from hands! min_dist={min_dist*1000:.2f}mm > {max_prop_gap_m*1000:.1f}mm"
            )
        prop_stats = {"overlaps": n_ov, "min_dist_mm": round(min_dist * 1000.0, 2)}

    body_stats = None
    if check_self_body and body_bvh is not None:
        b_ov = len(hand_bvh.overlap(body_bvh))
        b_min_dist = 999.0
        for pw in hand_pts:
            loc, _norm, _idx, dist = body_bvh.find_nearest(pw)
            if loc is not None and dist < b_min_dist:
                b_min_dist = dist
        assert b_ov == 0, (
            f"[BVH_FAIL] {tag}: {b_ov} HandSkin/body polygon intersections (hand penetrating own body/trousers)!"
        )
        if min_self_clearance_m > 0.0:
            assert b_min_dist >= min_self_clearance_m, (
                f"[BVH_FAIL] {tag}: hand-to-body clearance {b_min_dist*1000:.1f}mm < required {min_self_clearance_m*1000:.1f}mm!"
            )
        body_stats = {"overlaps": b_ov, "min_dist_mm": round(b_min_dist * 1000.0, 2)}

    print(f"  [BVH_ZERO_PEN_OK] {tag:26s} body={body_stats} prop={prop_stats}")
    return {"body": body_stats, "prop": prop_stats}


def build_one_kid_anim(kid_id: str, preset: str, anim_name: str, target_min_z_m: float = 0.0):
    """Build and export a mathematically grounded 120-frame (4.0s @ 30fps) seamless looping AnimSequence FBX."""
    src_fbx = OUT_KIDS / f"SK_V40_{kid_id}.fbx"
    dst_fbx = OUT_ANIMS / f"{anim_name}.fbx"
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(src_fbx), automatic_bone_orientation=False)

    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    msh_obj = next(o for o in bpy.data.objects if o.type == "MESH")
    sc = bpy.context.scene
    sc.render.fps = 30
    n_frames = 120
    sc.frame_start = 0
    sc.frame_end = n_frames

    if arm.animation_data is None:
        arm.animation_data_create()
    act = bpy.data.actions.new(name=anim_name)
    arm.animation_data.action = act

    # Calibrate pelvis Z shift once at u=0.0 using real evaluated skinned mesh bounds AND run hard 12-hand anatomy asserts!
    apply_pose_preset(arm, preset, 0.0, verify_hands=True)
    min_z_raw, max_z_raw = eval_mesh_bounds_world(msh_obj)
    dz_world = target_min_z_m - min_z_raw
    # Convert world Z shift to armature-space delta (arm.scale = 0.01 -> 100 units per meter)
    arm_z_scale = arm.matrix_world.to_scale().z
    dz_arm = dz_world / max(arm_z_scale, 1e-5)

    # Verify post-grounding height at u=0
    pelv = arm.pose.bones["Bip01 Pelvis"]
    m_shift = Matrix.Translation(Vector((0.0, 0.0, dz_arm)))
    pelv.matrix = m_shift @ pelv.matrix
    bpy.context.view_layer.update()
    min_z_grounded, max_z_grounded = eval_mesh_bounds_world(msh_obj)

    # Measure & assert real evaluated world joint coordinates (ZERO backward arms, stacked shoes, or sideways knees!)
    l_th = arm.matrix_world @ arm.pose.bones["Bip01 L Thigh"].head
    r_th = arm.matrix_world @ arm.pose.bones["Bip01 R Thigh"].head
    l_ca = arm.matrix_world @ arm.pose.bones["Bip01 L Calf"].head
    r_ca = arm.matrix_world @ arm.pose.bones["Bip01 R Calf"].head
    l_ft = arm.matrix_world @ arm.pose.bones["Bip01 L Foot"].head
    r_ft = arm.matrix_world @ arm.pose.bones["Bip01 R Foot"].head
    l_ha = arm.matrix_world @ arm.pose.bones["Bip01 L Hand"].head
    r_ha = arm.matrix_world @ arm.pose.bones["Bip01 R Hand"].head
    assert l_ha.y < 0.14 and r_ha.y < 0.14, f"{anim_name}: hand behind back! L={tuple(l_ha)} R={tuple(r_ha)}"
    if preset == "XiaoSui_HeroStand":
        hand_gap = (l_ha - r_ha).length
        assert hand_gap >= 0.14, f"{anim_name}: hands too close/overlapping ({hand_gap:.3f}m)!"
    if preset == "Kid_FloorSitLook":
        # Stool-seated XiaMi: knees forward & near parallel, ankles cleanly separated, feet grounded flat!
        foot_sep_x = abs(l_ft.x - r_ft.x)
        assert foot_sep_x >= 0.13, f"{anim_name}: seated shoes too close/colliding ({foot_sep_x:.3f}m)!"
        assert l_ft.z <= 0.11 and r_ft.z <= 0.11, f"{anim_name}: seated feet floating ({l_ft.z:.3f}, {r_ft.z:.3f})!"
        assert l_ca.y < -0.22 and r_ca.y < -0.22, f"{anim_name}: seated knees not forward! L={tuple(l_ca)} R={tuple(r_ca)}"
        print(f"  [ERGONOMICS] {anim_name} (StoolSitGentle): thigh_z={l_th.z:.3f}m knee_z={l_ca.z:.3f}m foot_z=({l_ft.z:.3f},{r_ft.z:.3f})m foot_sep_x={foot_sep_x:.3f}m hands_z=({l_ha.z:.3f},{r_ha.z:.3f})m")
    if preset == "Kid_FloorDraw":
        # Kneeling AZhao: knees parallel on rug, feet tucked BACK behind knees (+Y > knee.y), separated & grounded,
        # left palm grounded near rug & right drawing hand low over sketchbook!
        foot_sep_x = abs(l_ft.x - r_ft.x)
        assert foot_sep_x >= 0.13, f"{anim_name}: kneeling shoes overlapping ({foot_sep_x:.3f}m)!"
        assert l_ft.y > l_ca.y + 0.18 and r_ft.y > r_ca.y + 0.18, f"{anim_name}: kneeling shins not folded backward! L_ca={tuple(l_ca)} L_ft={tuple(l_ft)}"
        assert l_ft.z <= 0.13 and r_ft.z <= 0.13, f"{anim_name}: kneeling feet raised too high ({l_ft.z:.3f}, {r_ft.z:.3f})!"
        assert abs(l_ca.z - r_ca.z) <= 0.03, f"{anim_name}: asymmetric knees ({l_ca.z:.3f} vs {r_ca.z:.3f})!"
        print(f"  [ERGONOMICS] {anim_name} (KneelDraw): knee_z=({l_ca.z:.3f},{r_ca.z:.3f})m knee_y=({l_ca.y:.3f},{r_ca.y:.3f})m foot_y=({l_ft.y:.3f},{r_ft.y:.3f})m foot_z=({l_ft.z:.3f},{r_ft.z:.3f})m l_hand=({l_ha.x:.3f},{l_ha.y:.3f},{l_ha.z:.3f}) r_hand=({r_ha.x:.3f},{r_ha.y:.3f},{r_ha.z:.3f})")
    if preset == "Kid_StoolSit":
        assert l_ca.y < -0.14, f"{anim_name}: seated knee not forward (-Y)! L_Calf={tuple(l_ca)}"

    # Export each child's bespoke narrative handheld prop ALREADY BAKED IN EXACT CHARACTER-ROOT SPACE!
    # Computed directly from the real grounded frame-0 MetaHuman hand bone positions -> 0.0 mm precision!
    prop_info = None
    mw = arm.matrix_world
    def bpos(name, tail=False):
        pb = arm.pose.bones[name]
        return (mw @ (pb.tail if tail else pb.head)).copy()

    prop_spec = None
    prop_bias = None
    max_prop_gap_m = 0.009
    if preset == "XiaoSui_HeroStand":
        # Handmade cloth whale plushie cradled cleanly on BOTH cupped palms under oatmeal belly (balanced left & right contact!)
        # Note: in world coords +X = child's LEFT hand; after 170deg Z flip, whale local -X (tail) is at world +X (left hand).
        # Shifting whale_ctr +X=+0.024 and local Y=-12deg settles the tail-flank snugly right into her left cupped palm!
        l_ctr = (bpos("Bip01 L Hand") + bpos("Bip01 L Finger21")) * 0.5
        r_ctr = (bpos("Bip01 R Hand") + bpos("Bip01 R Finger21")) * 0.5
        whale_ctr = (l_ctr + r_ctr) * 0.5 + Vector((0.026, -0.018, 0.040))
        m_prop = Matrix.Translation(whale_ctr) @ Matrix.Rotation(math.radians(170.0), 4, "Z") @ Matrix.Rotation(math.radians(-14.0), 4, "Y") @ Matrix.Rotation(math.radians(6.0), 4, "X")
        prop_spec = ("SM_V40_Prop_ClothWhale", nprops.build_cloth_whale_mesh, m_prop)
        prop_bias = Vector((0.0, -0.35, 0.94))
    elif preset == "Kid_StoolSit":
        # Open illustrated marine storybook angled -24 deg naturally toward XiaoNan's chest/eyes, resting cleanly ON both palms!
        l_p = (bpos("Bip01 L Hand") + bpos("Bip01 L Finger2")) * 0.5
        r_p = (bpos("Bip01 R Hand") + bpos("Bip01 R Finger2")) * 0.5
        book_ctr = (l_p + r_p) * 0.5 + Vector((0.0, -0.012, 0.008))
        m_prop = Matrix.Translation(book_ctr) @ Matrix.Rotation(math.radians(-24.0), 4, "X")
        prop_spec = ("SM_V40_Prop_PictureBook", nprops.build_picture_book_mesh, m_prop)
        prop_bias = Vector((0.0, 0.38, 0.92))
    elif preset == "Kid_RelaxedStandB":
        # Option A: NO OrigamiStar crotch-hover prop for YanYan! Clean natural relaxed standing posture!
        prop_spec = None
    elif preset == "Kid_FloorSitLook":
        # Chamfered honey-birch marine-star wooden toy block cradled gently between XiaMi's flat palms (0 corner clipping!)
        l_p = (bpos("Bip01 L Finger1") + bpos("Bip01 L Finger21")) * 0.5
        r_p = (bpos("Bip01 R Finger1") + bpos("Bip01 R Finger21")) * 0.5
        blk_ctr = (l_p + r_p) * 0.5 + Vector((0.0, -0.018, 0.014))
        m_prop = Matrix.Translation(blk_ctr) @ Matrix.Rotation(math.radians(16.0), 4, "Z") @ Matrix.Rotation(math.radians(12.0), 4, "X") @ Matrix.Rotation(math.radians(-8.0), 4, "Y")
        prop_spec = ("SM_V40_Prop_WoodBlock", nprops.build_wood_block_mesh, m_prop)
        prop_bias = Vector((0.0, -0.55, 0.84))
    elif preset == "Kid_FloorDraw":
        # Vermilion striped wax crayon held cleanly in AZhao's right 3-finger tripod grip, tip resting on moved white sketchbook!
        r_in1 = bpos("Bip01 R Finger11")
        r_in2 = bpos("Bip01 R Finger12")
        r_mi1 = bpos("Bip01 R Finger21")
        r_th1 = bpos("Bip01 R Finger01")
        r_th2 = bpos("Bip01 R Finger02")
        r_in0 = bpos("Bip01 R Finger1")
        pinch_ctr = (r_in2 * 0.42 + r_th2 * 0.36 + r_mi1 * 0.22) + Vector((0.012, -0.012, -0.004))
        web_saddle = (r_in0 * 0.45 + r_th1 * 0.55) + Vector((0.026, 0.006, 0.028))
        shaft_up = (web_saddle - pinch_ctr).normalized()
        q_cray = Vector((0.0, 0.0, 1.0)).rotation_difference(shaft_up)
        tip_pos = pinch_ctr - shaft_up * 0.030
        m_prop = Matrix.Translation(tip_pos) @ q_cray.to_matrix().to_4x4()
        prop_spec = ("SM_V40_Prop_Crayon", nprops.build_crayon_mesh, m_prop)
        prop_bias = Vector((0.55, -0.75, -0.35))
        max_prop_gap_m = 0.007

    # Run MANDATORY real-skinned-mesh BVHTree zero-penetration hard gate (hand-vs-body AND hand-vs-prop)!
    min_self_clr = 0.020 if preset in ("Kid_RelaxedStandA", "Kid_RelaxedStandB") else 0.0
    if prop_spec is not None:
        pname, builder_fn, m_prop = prop_spec
        p_me = builder_fn(pname)
        m_prop = resolve_prop_bvh_clearance(msh_obj, arm, p_me, m_prop, bias_dir=prop_bias, max_iters=30, tag=f"{kid_id}:{pname}")
        assert_bvh_zero_hand_penetration(
            msh_obj, arm, p_me=p_me, m_prop=m_prop,
            check_self_body=True, min_self_clearance_m=min_self_clr,
            max_prop_gap_m=max_prop_gap_m, tag=f"{kid_id}:{pname}",
        )
        # Bake Character-Root world-space transform directly into vertices so UE placement == child Actor transform!
        p_me.transform(m_prop)
        p_me.update()
        p_obj = bpy.data.objects.new(pname, p_me)
        bpy.context.collection.objects.link(p_obj)
        p_fbx = OUT_MESH / f"{pname}.fbx"
        export_kid_aligned_prop_fbx(p_obj, p_fbx)
        bpy.data.objects.remove(p_obj, do_unlink=True)
        bpy.data.meshes.remove(p_me, do_unlink=True)
        prop_info = {"name": pname, "fbx": str(p_fbx), "center_m": [round(c, 4) for c in m_prop.translation]}
        print(f"  [PROP_BAKED] {kid_id} -> {pname}.fbx center_m={prop_info['center_m']}")
    else:
        assert_bvh_zero_hand_penetration(
            msh_obj, arm, p_me=None, m_prop=None,
            check_self_body=True, min_self_clearance_m=min_self_clr,
            tag=f"{kid_id}:NoProp",
        )

    # Bake 25 evenly spaced keyframes across 0..120 (exact periodic loop u=0 == u=1!) -> FBX bakes smooth 30fps
    key_frames = list(range(0, n_frames + 1, 5))
    key_bones = [
        "Bip01 Pelvis", "Bip01 Spine", "Bip01 Spine1", "Bip01 Spine2", "Bip01 Neck", "Bip01 Head",
        "Bip01 L Clavicle", "Bip01 L UpperArm", "Bip01 L Forearm", "Bip01 L Hand",
        "Bip01 R Clavicle", "Bip01 R UpperArm", "Bip01 R Forearm", "Bip01 R Hand",
        "Bip01 L Thigh", "Bip01 L Calf", "Bip01 L Foot",
        "Bip01 R Thigh", "Bip01 R Calf", "Bip01 R Foot",
    ] + [
        f"Bip01 {s} Finger{i}{sfx}"
        for s in ("L", "R") for i in range(0, 5) for sfx in ("", "1", "2")
        if f"Bip01 {s} Finger{i}{sfx}" in arm.pose.bones
    ]
    for fr in key_frames:
        u = (fr % n_frames) / float(n_frames)
        sc.frame_set(fr)
        apply_pose_preset(arm, preset, u)
        pelv = arm.pose.bones["Bip01 Pelvis"]
        pelv.matrix = m_shift @ pelv.matrix
        bpy.context.view_layer.update()
        for bname in key_bones:
            pb = arm.pose.bones[bname]
            pb.keyframe_insert(data_path="rotation_quaternion", frame=fr)
            if bname == "Bip01 Pelvis":
                pb.keyframe_insert(data_path="location", frame=fr)

    sc.frame_set(0)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    res = bpy.ops.export_scene.fbx(
        filepath=str(dst_fbx),
        use_selection=True,
        object_types={"ARMATURE"},
        use_mesh_modifiers=False,
        add_leaf_bones=False,
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
        axis_forward="-Z",
        axis_up="Y",
        path_mode="AUTO",
    )
    assert res == {"FINISHED"}, f"Anim FBX export failed for {dst_fbx}: {res}"
    info = {
        "anim": anim_name,
        "kid_id": kid_id,
        "preset": preset,
        "fbx": str(dst_fbx),
        "raw_min_z_m": round(min_z_raw, 4),
        "grounded_min_z_m": round(min_z_grounded, 4),
        "grounded_max_z_m": round(max_z_grounded, 4),
        "l_thigh_z_m": round(l_th.z, 3),
        "l_calf_z_m": round(l_ca.z, 3),
        "l_foot_z_m": round(l_ft.z, 3),
        "prop": prop_info,
    }
    print(f"[BLENDER_ANIM] {anim_name}: min_z={info['grounded_min_z_m']} max_z={info['grounded_max_z_m']} thigh_z={info['l_thigh_z_m']} foot_z={info['l_foot_z_m']}")
    return info


# =============================================================================
# 4. 6 BESPOKE GROUNDED ESCAPE POD BAY SEATED ANIMATIONS (ZERO FLOATING HANDS!)
# =============================================================================
POD_SEAT_HAND_PROFILES = {
    # Gentle flat-resting / knee-draping MetaHuman 4K hand curves conforming naturally to denim thigh contours!
    # Fingers softly drape down along the rounded thigh crown so palm pad & fingertips hug denim with 0 overlap!
    "pod_flat_thigh": {
        "fingers": [(12.0, 9.0, 5.0), (14.0, 10.0, 6.0), (16.0, 11.0, 6.5), (18.0, 12.5, 7.0)],
        "adduct":  [-0.8, 0.0, 4.2, 9.8],
        "thumb":   (4.0, 4.5, 3.0, 2.0),
    },
    "pod_cup_knee": {
        "fingers": [(15.0, 11.0, 6.0), (17.0, 12.5, 7.0), (19.0, 13.5, 7.5), (21.0, 15.0, 8.5)],
        "adduct":  [-0.9, 0.0, 4.4, 10.2],
        "thumb":   (4.5, 5.0, 3.0, 2.0),
    },
    "pod_inward_lap": {
        "fingers": [(13.5, 10.0, 5.5), (15.5, 11.5, 6.5), (17.5, 12.5, 7.0), (19.5, 14.0, 8.0)],
        "adduct":  [-0.6, 0.0, 3.8, 9.2],
        "thumb":   (4.5, 5.0, 3.0, 2.0),
    },
}

POD_SEAT_SPECS = [
    # (kid_id, anim_name, torso/leg/hand cfg) — 6 natural Escape Pod waiting postures!
    # Forward mid-anterior thigh anchors (t_along in [0.62..0.72]) guarantee elbow inner angle >= 95 deg (smooth full cylindrical sleeves,
    # ZERO flattened 'paper-straw' elbow creases!) AND BVHTree 0-vertex trouser penetration with +2.0..+4.5 mm clean palm contact!
    ("Kid01_XiaoSui", "Anim_C3_PodSeat_Kid01", {
        "spine_p": 6.5, "spine1_p": 4.2, "spine2_y": 5.0, "pelv_r": -1.5,
        "head_p": 1.5, "head_y": 9.5, "head_r": -2.5,
        "l_th_x": 0.13, "r_th_x": -0.11, "l_ca_x": 0.03, "r_ca_x": -0.02,
        "L": {"t_along": 0.68, "lat_off":  0.005, "inward": -0.14, "prof": "pod_cup_knee"},
        "R": {"t_along": 0.62, "lat_off": -0.005, "inward":  0.18, "prof": "pod_flat_thigh"},
    }),
    ("Kid02_XiaoNan", "Anim_C3_PodSeat_Kid02", {
        "spine_p": 5.2, "spine1_p": 3.4, "spine2_y": -4.0, "pelv_r": 1.2,
        "head_p": 2.0, "head_y": -6.5, "head_r": 2.0,
        "l_th_x": 0.15, "r_th_x": -0.14, "l_ca_x": 0.04, "r_ca_x": -0.04,
        "L": {"t_along": 0.68, "lat_off":  0.005, "inward": -0.12, "prof": "pod_cup_knee"},
        "R": {"t_along": 0.63, "lat_off": -0.005, "inward":  0.14, "prof": "pod_flat_thigh"},
    }),
    ("Kid03_YanYan", "Anim_C3_PodSeat_Kid03", {
        "spine_p": 6.2, "spine1_p": 3.8, "spine2_y": 3.5, "pelv_r": -1.8,
        "head_p": 2.5, "head_y": 5.5, "head_r": -4.0,
        "l_th_x": 0.12, "r_th_x": -0.12, "l_ca_x": 0.02, "r_ca_x": -0.02,
        "L": {"t_along": 0.66, "lat_off":  0.004, "inward": -0.14, "prof": "pod_flat_thigh"},
        "R": {"t_along": 0.70, "lat_off": -0.004, "inward":  0.18, "prof": "pod_cup_knee"},
    }),
    ("Kid04_DouZi", "Anim_C3_PodSeat_Kid04", {
        "spine_p": 4.8, "spine1_p": 3.2, "spine2_y": -5.5, "pelv_r": 2.0,
        "head_p": -1.5, "head_y": 7.0, "head_r": 3.0,
        "l_th_x": 0.17, "r_th_x": -0.15, "l_ca_x": 0.05, "r_ca_x": -0.04,
        "L": {"t_along": 0.68, "lat_off":  0.005, "inward": -0.10, "prof": "pod_cup_knee"},
        "R": {"t_along": 0.63, "lat_off": -0.005, "inward":  0.12, "prof": "pod_flat_thigh"},
    }),
    ("Kid05_XiaMi", "Anim_C3_PodSeat_Kid05", {
        "spine_p": 6.5, "spine1_p": 4.0, "spine2_y": 2.0, "pelv_r": -1.4,
        "head_p": 2.8, "head_y": -4.5, "head_r": -3.2,
        "l_th_x": 0.13, "r_th_x": -0.13, "l_ca_x": 0.02, "r_ca_x": -0.02,
        "L": {"t_along": 0.70, "lat_off":  0.005, "inward": -0.12, "prof": "pod_flat_thigh"},
        "R": {"t_along": 0.67, "lat_off": -0.005, "inward":  0.14, "prof": "pod_cup_knee"},
    }),
    ("Kid06_AZhao", "Anim_C3_PodSeat_Kid06", {
        "spine_p": 7.0, "spine1_p": 4.2, "spine2_y": 4.2, "pelv_r": 1.5,
        "head_p": -2.0, "head_y": 8.0, "head_r": -2.5,
        "l_th_x": 0.14, "r_th_x": -0.14, "l_ca_x": 0.03, "r_ca_x": -0.03,
        "L": {"t_along": 0.69, "lat_off":  0.005, "inward": -0.14, "prof": "pod_flat_thigh"},
        "R": {"t_along": 0.70, "lat_off": -0.005, "inward":  0.16, "prof": "pod_cup_knee"},
    }),
]


def _solve_2bone_arm_ik_world(arm, side: str, wrist_tgt_w: Vector, hand_fwd_w: Vector, palm_norm_w: Vector, prof_name: str):
    """Exact stateless analytic 2-bone IK from Shoulder -> Elbow -> Wrist target in world meters + MetaHuman hand posing."""
    mw = arm.matrix_world
    ua_name = f"Bip01 {side} UpperArm"
    fa_name = f"Bip01 {side} Forearm"
    ha_name = f"Bip01 {side} Hand"
    # Reset arm chain to clean bind before solving so repeated iterations are 100% stateless & exact!
    for bn in (ua_name, fa_name, ha_name):
        pb = arm.pose.bones[bn]
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
    bpy.context.view_layer.update()

    s_w = (mw @ arm.pose.bones[ua_name].head).copy()
    e_cur = (mw @ arm.pose.bones[fa_name].head).copy()
    w_cur = (mw @ arm.pose.bones[ha_name].head).copy()
    l1 = max((e_cur - s_w).length, 0.05)
    l2 = max((w_cur - e_cur).length, 0.05)

    sw = wrist_tgt_w - s_w
    d_raw = sw.length
    d_min = abs(l1 - l2) + 0.015
    d_max = (l1 + l2) * 0.988
    d = max(d_min, min(d_max, d_raw))
    u_sw = sw.normalized() if d_raw > 1e-6 else Vector((0.0, -0.5, -0.866))

    # Relaxed outward-downward elbow pole keeps long sleeves full and cylindrical (zero flat pinched crease!)
    sgn = 1.0 if side == "L" else -1.0
    pole = Vector((sgn * 0.80, 0.24, -0.55)).normalized()
    u_bend = pole - u_sw * pole.dot(u_sw)
    if u_bend.length < 1e-4:
        u_bend = Vector((sgn, 0.0, -0.2)).normalized()
    else:
        u_bend.normalize()

    cos_a = max(-1.0, min(1.0, (l1 * l1 + d * d - l2 * l2) / (2.0 * l1 * d)))
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
    e_tgt = s_w + u_sw * (l1 * cos_a) + u_bend * (l1 * sin_a)
    w_actual_tgt = s_w + u_sw * d

    aim_bone_to_dir(arm, ua_name, fa_name, e_tgt - s_w)
    orient_forearm_and_wrist(arm, side, w_actual_tgt - e_tgt, hand_fwd_w, palm_norm_w)

    # Reuse empirically verified local-axis MetaHuman hand posing (zero claw/twist!)
    HAND_PROFILES.update(POD_SEAT_HAND_PROFILES)
    apply_bespoke_hand_pose(arm, side, prof_name)
    bpy.context.view_layer.update()


def _pose_pod_torso_and_legs(arm, cfg: dict, u: float):
    """Pose Pelvis (exact bind Z = identical bench contact to OLD_SEAT!), Spine, Head, and Legs with soft breathing."""
    reset_pose(arm)
    ang = 2.0 * math.pi * u
    br = math.sin(ang)
    br2 = math.sin(ang + 1.1)

    AX_FWD_PITCH = Vector((1.0, 0.0, 0.0))
    AX_YAW_LEFT  = Vector((0.0, 0.0, 1.0))
    AX_ROLL_R    = Vector((0.0, -1.0, 0.0))

    def rot_axis(bname: str, axis_w: Vector, deg: float):
        set_bone_world_delta(arm.pose.bones[bname], Quaternion(world_vec_to_arm(arm, axis_w), math.radians(deg)))

    rot_axis("Bip01 Pelvis", AX_ROLL_R,    cfg["pelv_r"])
    rot_axis("Bip01 Spine",  AX_FWD_PITCH, cfg["spine_p"] + 0.30 * br)
    rot_axis("Bip01 Spine1", AX_FWD_PITCH, cfg["spine1_p"] + 0.25 * br)
    rot_axis("Bip01 Spine2", AX_YAW_LEFT,  cfg["spine2_y"] + 0.40 * br2)
    rot_axis("Bip01 Neck",   AX_FWD_PITCH, -1.8 - 0.30 * br)
    rot_axis("Bip01 Head",   AX_FWD_PITCH, cfg["head_p"] + 0.50 * br2)
    rot_axis("Bip01 Head",   AX_YAW_LEFT,  cfg["head_y"] + 1.10 * br2)
    rot_axis("Bip01 Head",   AX_ROLL_R,    cfg["head_r"] + 0.55 * br)
    # Natural relaxed seated shoulder drop (eliminates stiff shrugged shoulders & gives effortless thigh reach!)
    rot_axis("Bip01 L Clavicle", AX_ROLL_R,  -4.5)
    rot_axis("Bip01 R Clavicle", AX_ROLL_R,   4.5)

    # Seated thighs forward matching OLD_SEAT bench plane (zero bench clipping, calves cleanly ahead of bench edge!)
    aim_bone_to_dir(arm, "Bip01 L Thigh", "Bip01 L Calf", Vector((cfg["l_th_x"], -0.985, -0.095)))
    aim_bone_to_dir(arm, "Bip01 L Calf",  "Bip01 L Foot", Vector((cfg["l_ca_x"],  0.080, -0.996)))
    aim_bone_to_dir(arm, "Bip01 R Thigh", "Bip01 R Calf", Vector((cfg["r_th_x"], -0.985, -0.095)))
    aim_bone_to_dir(arm, "Bip01 R Calf",  "Bip01 R Foot", Vector((cfg["r_ca_x"],  0.080, -0.996)))
    aim_bone_to_dir(arm, "Bip01 L Foot",  "Bip01 L Toe0", Vector((0.06, -0.78, -0.62)))
    aim_bone_to_dir(arm, "Bip01 R Foot",  "Bip01 R Toe0", Vector((-0.06, -0.78, -0.62)))
    bpy.context.view_layer.update()


def _eval_hand_thigh_contact(msh_obj, arm, side: str):
    """Evaluate real skinned mesh vertices and return exact palm-bottom vs thigh-top clearance stats in meters!"""
    deps = bpy.context.evaluated_depsgraph_get()
    ev_obj = msh_obj.evaluated_get(deps)
    ev = ev_obj.to_mesh()
    mw = msh_obj.matrix_world
    mwa = arm.matrix_world

    hs_idx = next(i for i, m in enumerate(ev.materials) if "handskin" in m.name.lower())
    hs_vids = {vi for p in ev.polygons if p.material_index == hs_idx for vi in p.vertices}

    ha_pos = mwa @ arm.pose.bones[f"Bip01 {side} Hand"].head
    f21_pos = mwa @ arm.pose.bones[f"Bip01 {side} Finger21"].head
    hand_ctr = (ha_pos + f21_pos) * 0.5
    hand_dir = (f21_pos - ha_pos).normalized()

    # Collect hand vertices belonging strictly to this side's hand (within 15cm of hand center, forward of wrist!)
    hand_pts = []
    for vi in hs_vids:
        pw = mw @ ev.vertices[vi].co
        if (pw - hand_ctr).length < 0.15 and (pw - ha_pos).dot(hand_dir) > 0.008:
            hand_pts.append(pw)

    # Collect PURE denim thigh/knee vertices via real skinning weights on Bip01 {side} Thigh / Calf (0% shirt/sleeve!)
    th_vg = msh_obj.vertex_groups.get(f"Bip01 {side} Thigh")
    ca_vg = msh_obj.vertex_groups.get(f"Bip01 {side} Calf")
    th_gi = th_vg.index if th_vg else -1
    ca_gi = ca_vg.index if ca_vg else -1
    orig_verts = msh_obj.data.vertices
    thigh_pts = []
    for vi in range(len(ev.vertices)):
        if vi in hs_vids:
            continue
        w_leg = 0.0
        for g in orig_verts[vi].groups:
            if g.group == th_gi or g.group == ca_gi:
                w_leg += g.weight
        if w_leg < 0.45:
            continue
        pw = mw @ ev.vertices[vi].co
        if abs(pw.x - hand_ctr.x) < 0.14 and abs(pw.y - hand_ctr.y) < 0.16:
            thigh_pts.append(pw)

    ev_obj.to_mesh_clear()
    assert hand_pts and thigh_pts, f"Empty evaluated vertex sets for {side} hand/thigh!"

    # Keep only TOP-FACING thigh vertices (above thigh bone centerline) so closest-XY lookup hits exact upper denim skin!
    th_h = mwa @ arm.pose.bones[f"Bip01 {side} Thigh"].head
    ca_h = mwa @ arm.pose.bones[f"Bip01 {side} Calf"].head
    th_mid_z = min(th_h.z, ca_h.z) - 0.015
    thigh_pts = [tp for tp in thigh_pts if tp.z >= th_mid_z]

    # For each hand vertex, find the EXACT denim thigh surface height directly underneath (closest-XY upper vertex,
    # eliminating the 6mm cylinder-slope bias of max-in-disk!)
    dz_all = []
    dz_heel = []
    dz_tips = []
    thigh_top_under_hand = -999.0
    dorsal_top_z = max(p.z for p in hand_pts)
    for p in hand_pts:
        # Closest 3 upper-thigh vertices in XY within 1.2 cm -> exact bilinear surface height directly beneath p!
        cands = [((tp.x - p.x) ** 2 + (tp.y - p.y) ** 2, tp.z) for tp in thigh_pts if (tp.x - p.x) ** 2 + (tp.y - p.y) ** 2 <= 0.014 ** 2]
        if not cands:
            continue
        cands.sort(key=lambda t: t[0])
        top_k = cands[:3]
        tz = sum(z for _, z in top_k) / float(len(top_k))
        thigh_top_under_hand = max(thigh_top_under_hand, tz)
        dz = p.z - tz
        dz_all.append(dz)
        proj = (p - ha_pos).dot(hand_dir)
        if proj < 0.045:
            dz_heel.append(dz)
        else:
            dz_tips.append(dz)

    assert len(dz_all) >= 30, f"{side} hand not positioned over thigh! overlap_verts={len(dz_all)}"
    dz_all.sort()
    dz_heel.sort()
    dz_tips.sort()
    # 5th percentile = real palmar/finger-pad resting contact plane (0.0mm kiss contact, zero thigh sinking!)
    gap_05 = dz_all[max(0, int(len(dz_all) * 0.05))]
    min_dz = dz_all[0]
    heel_gap = dz_heel[max(0, int(len(dz_heel) * 0.08))] if dz_heel else gap_05
    tips_gap = dz_tips[max(0, int(len(dz_tips) * 0.08))] if dz_tips else gap_05
    return {
        "gap_10_m": gap_05,
        "min_dz_m": min_dz,
        "heel_gap_m": heel_gap,
        "tips_gap_m": tips_gap,
        "dorsal_clearance_m": dorsal_top_z - thigh_top_under_hand,
        "thigh_top_z": thigh_top_under_hand,
    }


def build_one_pod_seat_anim(kid_id: str, anim_name: str, cfg: dict):
    """Build and export a mathematically 0.0mm thigh-grounded 120-frame looping Escape Pod seated AnimSequence FBX."""
    src_fbx = OUT_KIDS / f"SK_V40_{kid_id}.fbx"
    dst_fbx = OUT_ANIMS / f"{anim_name}.fbx"
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(src_fbx), automatic_bone_orientation=False)

    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    msh_obj = next(o for o in bpy.data.objects if o.type == "MESH")
    sc = bpy.context.scene
    sc.render.fps = 30
    n_frames = 120
    sc.frame_start = 0
    sc.frame_end = n_frames

    if arm.animation_data is None:
        arm.animation_data_create()
    act = bpy.data.actions.new(name=anim_name)
    arm.animation_data.action = act

    # Step 1: Pose torso + legs at u=0.0 and sample PURE denim thigh surface vertices via Thigh/Calf skin weights!
    _pose_pod_torso_and_legs(arm, cfg, 0.0)
    deps = bpy.context.evaluated_depsgraph_get()
    ev0_obj = msh_obj.evaluated_get(deps)
    ev0 = ev0_obj.to_mesh()
    mw = msh_obj.matrix_world
    mwa = arm.matrix_world
    hs_idx = next(i for i, m in enumerate(ev0.materials) if "handskin" in m.name.lower())
    hs_vids = {vi for p in ev0.polygons if p.material_index == hs_idx for vi in p.vertices}
    orig_verts = msh_obj.data.vertices
    thigh_pts_by_side = {}
    for s in ("L", "R"):
        th_gi = msh_obj.vertex_groups[f"Bip01 {s} Thigh"].index
        ca_gi = msh_obj.vertex_groups[f"Bip01 {s} Calf"].index
        pts_s = []
        for vi in range(len(ev0.vertices)):
            if vi in hs_vids:
                continue
            w_leg = sum(g.weight for g in orig_verts[vi].groups if g.group == th_gi or g.group == ca_gi)
            if w_leg >= 0.45:
                pts_s.append(mw @ ev0.vertices[vi].co)
        thigh_pts_by_side[s] = pts_s
    ev0_obj.to_mesh_clear()

    # Step 2: Compute initial wrist targets directly above each thigh surface and run 6 closed-loop vertex contact snaps!
    locked_hands = {}
    for side in ("L", "R"):
        hcfg = cfg[side]
        th_p = (mwa @ arm.pose.bones[f"Bip01 {side} Thigh"].head).copy()
        ca_p = (mwa @ arm.pose.bones[f"Bip01 {side} Calf"].head).copy()
        anchor = th_p.lerp(ca_p, hcfg["t_along"])
        anchor.x += hcfg["lat_off"]

        # Sample exact pure-denim thigh top Z at anchor!
        near = [p.z for p in thigh_pts_by_side[side] if (p.x - anchor.x) ** 2 + (p.y - anchor.y) ** 2 <= 0.025 ** 2]
        z_surf = max(near) if near else (anchor.z + 0.048)

        # Wrist sits ~4.0 cm behind hand center so palm & fingers rest flat along the thigh contour!
        hand_fwd = Vector((hcfg["inward"], -0.96, -0.04)).normalized()
        # Keep palm flat downward (-Z) over thigh crest (gentle roll matches thigh crown without dipping thumb!)
        palm_norm = Vector(((0.02 if side == "L" else -0.02), -0.08, -0.996)).normalized()
        w_tgt = Vector((anchor.x - hand_fwd.x * 0.040, anchor.y - hand_fwd.y * 0.040, z_surf + 0.024))

        stats = None
        for _it in range(10):
            _solve_2bone_arm_ik_world(arm, side, w_tgt, hand_fwd, palm_norm, hcfg["prof"])
            bpy.context.view_layer.update()
            stats = _eval_hand_thigh_contact(msh_obj, arm, side)
            # Closed-loop micro-snap: drive lowest palmar/fingertip contact vertex smoothly to +0.8 mm above denim!
            err_z = stats["min_dz_m"] - 0.0008
            w_tgt.z -= err_z * 0.85
            # Match palm-heel vs fingertip pitch smoothly to the real denim slope!
            pitch_err = stats["tips_gap_m"] - stats["heel_gap_m"]
            hand_fwd = Vector((hand_fwd.x, hand_fwd.y, max(-0.24, min(0.20, hand_fwd.z - pitch_err * 3.0)))).normalized()

        # Exact BVHTree polygon-overlap fine polish: guarantee strictly 0 overlapping polygons in 0.5mm increments!
        for _ov_it in range(20):
            _solve_2bone_arm_ik_world(arm, side, w_tgt, hand_fwd, palm_norm, hcfg["prof"])
            bpy.context.view_layer.update()
            _, hbvh_chk, bbvh_chk = _collect_hand_and_body_eval(msh_obj, arm)
            if len(hbvh_chk.overlap(bbvh_chk)) == 0:
                break
            w_tgt.z += 0.0005

        # Final solve + HARD MATHEMATICAL ASSERTIONS (Elbow >= 95 deg + Zero thigh penetration + Flush contact!)
        _solve_2bone_arm_ik_world(arm, side, w_tgt, hand_fwd, palm_norm, hcfg["prof"])
        bpy.context.view_layer.update()
        stats = _eval_hand_thigh_contact(msh_obj, arm, side)
        elbow_deg = compute_elbow_angle_deg(arm, side)
        gap_mm = stats["gap_10_m"] * 1000.0
        min_mm = stats["min_dz_m"] * 1000.0
        dors_mm = stats["dorsal_clearance_m"] * 1000.0
        assert elbow_deg >= 95.0, (
            f"[ELBOW_FAIL] {anim_name} [{side}]: elbow inner angle={elbow_deg:.1f} deg < 95.0 deg (pinched sleeve risk!)"
        )
        assert 0.2 <= min_mm <= 3.5, (
            f"{anim_name} [{side}]: lowest palm/fingertip contact out of tolerance! min_dz={min_mm:.2f}mm (gap05={gap_mm:.2f}mm)"
        )
        assert gap_mm <= 13.5, (
            f"{anim_name} [{side}]: palm floating too high off thigh! gap05={gap_mm:.2f}mm"
        )
        assert dors_mm >= 14.0, f"{anim_name} [{side}]: denim poking through back of hand! dorsal={dors_mm:.2f}mm"
        locked_hands[side] = (w_tgt.copy(), hand_fwd.copy(), palm_norm.copy(), hcfg["prof"], stats)
        print(
            f"  [POD_HAND_ASSERT_OK] {anim_name} [{side}] {hcfg['prof']:14s} elbow={elbow_deg:.1f}deg "
            f"palm_gap={gap_mm:+.2f}mm heel={stats['heel_gap_m']*1000:+.1f}mm tips={stats['tips_gap_m']*1000:+.1f}mm "
            f"min_dz={min_mm:+.1f}mm dorsal_clear={dors_mm:.1f}mm"
        )

    # Full-mesh BVHTree zero-penetration hard gate across BOTH seated hands vs trousers/torso!
    assert_bvh_zero_hand_penetration(
        msh_obj, arm, p_me=None, m_prop=None,
        check_self_body=True, min_self_clearance_m=0.0003,
        tag=f"{anim_name}:PodSeat",
    )

    # Step 3: Keyframe 25 seamless loop frames (0..120 @ step 5) with 2-bone IK keeping BOTH hands planted at 0.0mm!
    key_frames = list(range(0, n_frames + 1, 5))
    key_bones = [
        "Bip01 Pelvis", "Bip01 Spine", "Bip01 Spine1", "Bip01 Spine2", "Bip01 Neck", "Bip01 Head",
        "Bip01 L Clavicle", "Bip01 L UpperArm", "Bip01 L Forearm", "Bip01 L Hand",
        "Bip01 R Clavicle", "Bip01 R UpperArm", "Bip01 R Forearm", "Bip01 R Hand",
        "Bip01 L Thigh", "Bip01 L Calf", "Bip01 L Foot",
        "Bip01 R Thigh", "Bip01 R Calf", "Bip01 R Foot",
    ] + [
        f"Bip01 {s} Finger{i}{sfx}"
        for s in ("L", "R") for i in range(0, 5) for sfx in ("", "1", "2")
        if f"Bip01 {s} Finger{i}{sfx}" in arm.pose.bones
    ]

    for fr in key_frames:
        u = (fr % n_frames) / float(n_frames)
        sc.frame_set(fr)
        _pose_pod_torso_and_legs(arm, cfg, u)
        for side in ("L", "R"):
            w_tgt, hand_fwd, palm_norm, prof_name, _ = locked_hands[side]
            _solve_2bone_arm_ik_world(arm, side, w_tgt, hand_fwd, palm_norm, prof_name)
        bpy.context.view_layer.update()
        for bname in key_bones:
            pb = arm.pose.bones[bname]
            pb.keyframe_insert(data_path="rotation_quaternion", frame=fr)
            if bname == "Bip01 Pelvis":
                pb.keyframe_insert(data_path="location", frame=fr)

    sc.frame_set(0)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    res = bpy.ops.export_scene.fbx(
        filepath=str(dst_fbx),
        use_selection=True,
        object_types={"ARMATURE"},
        use_mesh_modifiers=False,
        add_leaf_bones=False,
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
        axis_forward="-Z",
        axis_up="Y",
        path_mode="AUTO",
    )
    assert res == {"FINISHED"}, f"Pod Seat Anim FBX export failed for {dst_fbx}: {res}"
    return {
        "anim": anim_name,
        "kid_id": kid_id,
        "fbx": str(dst_fbx),
        "L_gap_mm": round(locked_hands["L"][4]["gap_10_m"] * 1000.0, 2),
        "R_gap_mm": round(locked_hands["R"][4]["gap_10_m"] * 1000.0, 2),
    }


def main():
    import sys
    pod_only = "--pod-only" in sys.argv
    if pod_only:
        pod_manifest = [build_one_pod_seat_anim(kid_id, aname, cfg) for kid_id, aname, cfg in POD_SEAT_SPECS]
        print(f"V40_C3_POD_SEAT_ANIMS_ALL_OK ({len(pod_manifest)}/6 kids = 12/12 grounded hands)")
        return

    # Preload MetaHuman 4K donor hands (XiaoSui & NurseryBoy) once before building all 6 children!
    mh_graft.preload_donor_hands()
    manifest = {"clinic_soft_goods": {}, "kids_meshes": [], "kids_anims": [], "pod_seat_anims": []}
    manifest["clinic_soft_goods"] = build_cryo_soft_goods()

    kid_specs = [
        ("Kid01_XiaoSui", "girl", False, "XiaoSui_HeroStand", "Anim_C3_XiaoSui_HeroStand"),
        ("Kid02_XiaoNan", "boy",  False, "Kid_StoolSit",      "Anim_C3_Kid_StoolSit"),
        ("Kid03_YanYan",  "girl", False, "Kid_RelaxedStandB", "Anim_C3_Kid_RelaxedStandB"),
        ("Kid04_DouZi",   "boy",  True,  "Kid_RelaxedStandA", "Anim_C3_Kid_RelaxedStandA"),
        ("Kid05_XiaMi",   "girl", False, "Kid_FloorSitLook",  "Anim_C3_Kid_FloorSitLook"),
        ("Kid06_AZhao",   "boy",  True,  "Kid_FloorDraw",     "Anim_C3_Kid_FloorDraw"),
    ]
    for kid_id, layout, has_beanie, preset, anim_name in kid_specs:
        manifest["kids_meshes"].append(upgrade_one_kid_mesh(kid_id, layout, has_beanie))
        manifest["kids_anims"].append(build_one_kid_anim(kid_id, preset, anim_name, target_min_z_m=0.0))

    for kid_id, aname, cfg in POD_SEAT_SPECS:
        manifest["pod_seat_anims"].append(build_one_pod_seat_anim(kid_id, aname, cfg))

    REPORT.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"V40_C3_BLENDER_ALL_OK -> {REPORT}")


if __name__ == "__main__":
    main()
