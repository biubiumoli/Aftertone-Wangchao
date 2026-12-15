"""Build V2.3.4 photoreal hard-surface bulkhead doors, rescue cabinet, and upgraded
architectural decks (M3 Medical Lower, M4 Relay Upper, M2 Act 1) in Blender 4.5.3 LTS.

Design invariants:
- Preserves EXACT world-space coordinates, doorway clearances, and collision bounds of all decks/doors.
- Preserves EXACT material slot ordering on every replaced StaticMesh so UE reimport_mesh_keep_mats
  maps every material 1-to-1 with zero slot drift.
- Eliminates ALL collapsed (0.5, 0.5) UVs using clean metric tri-planar box / cylindrical UVs + LightmapUV.
- Exports into RawAssets/V234/Meshes/ cleanly without modifying legacy raw FBX files.

Run via:
  ./Scripts/blender_local.sh --background --python Scripts/build_v234_photoreal_meshes_blender.py
"""
import math
from pathlib import Path
import addon_utils
import bpy
import bmesh
from mathutils import Euler, Vector

addon_utils.enable("io_scene_fbx", default_set=True)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "RawAssets/V234/Meshes"
OUT.mkdir(parents=True, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0


def make_mat(name, rgba, rough=0.50, metal=0.60):
    m = bpy.data.materials.new(name)
    m.diffuse_color = rgba
    m.roughness = rough
    m.metallic = metal
    return m


def _apply_box_uv(bm, uv_scale=0.55):
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            v = lp.vert.co
            if az >= ax and az >= ay:
                lp[uv].uv = (v.x * uv_scale, v.y * uv_scale)
            elif ax >= ay:
                lp[uv].uv = (v.y * uv_scale, v.z * uv_scale)
            else:
                lp[uv].uv = (v.x * uv_scale, v.z * uv_scale)


def _apply_cyl_uv(bm, center, uv_scale=0.60):
    uv = bm.loops.layers.uv.verify()
    cx, cy, cz = center
    for f in bm.faces:
        n = f.normal
        # Flat caps use planar UV; curved sides use cylindrical unwrap
        if abs(n.z) > 0.85:
            for lp in f.loops:
                v = lp.vert.co
                lp[uv].uv = ((v.x - cx) * uv_scale, (v.y - cy) * uv_scale)
        else:
            for lp in f.loops:
                v = lp.vert.co
                ang = math.atan2(v.y - cy, v.x - cx) / (2.0 * math.pi) + 0.5
                lp[uv].uv = (ang, (v.z - cz) * uv_scale)


def _finalize_bmesh(name, bm, material, bucket, smooth=False, uv_scale=0.55, cyl_center=None):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if cyl_center is not None:
        _apply_cyl_uv(bm, cyl_center, uv_scale=uv_scale)
    else:
        _apply_box_uv(bm, uv_scale=uv_scale)
    if smooth:
        for f in bm.faces:
            f.smooth = True
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    mesh.materials.append(material)
    bucket.append(obj)
    return obj


def add_box_raw(name, center, size, material, bucket, bevel=0.0, segs=2, rot_deg=(0, 0, 0), uv_scale=0.55):
    """Add box in direct Blender coordinates (used for local props like SM_Prop_BulkheadDoor)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel > 0.0:
        max_b = min(size[0], size[1], size[2]) * 0.38
        b_amt = min(bevel, max_b)
        if b_amt > 0.0005:
            bmesh.ops.bevel(
                bm, geom=list(bm.edges), offset=b_amt,
                offset_type="OFFSET", segments=segs, profile=0.5, affect="EDGES"
            )
    if any(rot_deg):
        rad = tuple(math.radians(a) for a in rot_deg)
        bmesh.ops.rotate(bm, matrix=Euler(rad, "XYZ").to_matrix(), verts=bm.verts)
    bmesh.ops.translate(bm, vec=center, verts=bm.verts)
    return _finalize_bmesh(name, bm, material, bucket, smooth=(bevel > 0.0 and segs >= 2), uv_scale=uv_scale)


def add_cyl_raw(name, center, radius, depth, material, bucket, segs=16, axis="Z", rot_deg=(0, 0, 0), r2=None, uv_scale=0.65):
    """Add smooth cylinder in direct Blender coordinates."""
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segs,
        radius1=radius, radius2=(r2 if r2 is not None else radius), depth=depth
    )
    if axis == "X":
        bmesh.ops.rotate(bm, matrix=Euler((0, math.pi / 2.0, 0), "XYZ").to_matrix(), verts=bm.verts)
    elif axis == "Y":
        bmesh.ops.rotate(bm, matrix=Euler((math.pi / 2.0, 0, 0), "XYZ").to_matrix(), verts=bm.verts)
    if any(rot_deg):
        rad = tuple(math.radians(a) for a in rot_deg)
        bmesh.ops.rotate(bm, matrix=Euler(rad, "XYZ").to_matrix(), verts=bm.verts)
    bmesh.ops.translate(bm, vec=center, verts=bm.verts)
    return _finalize_bmesh(name, bm, material, bucket, smooth=True, uv_scale=uv_scale)


def add_ue_box(name, cx, cy, cz, sx, sy, sz, material, bucket, bevel=0.0, segs=1, rot_deg=(0, 0, 0), uv_scale=0.50):
    """Add box specified in UE meters (X, Y, Z), negating Y for KEEP_XYZ_AXES."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    if bevel > 0.0:
        b_amt = min(bevel, min(sx, sy, sz) * 0.35)
        if b_amt > 0.001:
            bmesh.ops.bevel(
                bm, geom=list(bm.edges), offset=b_amt,
                offset_type="OFFSET", segments=segs, profile=0.5, affect="EDGES"
            )
    if any(rot_deg):
        rad = (math.radians(rot_deg[0]), math.radians(rot_deg[1]), math.radians(-rot_deg[2]))
        bmesh.ops.rotate(bm, matrix=Euler(rad, "XYZ").to_matrix(), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(cx, -cy, cz), verts=bm.verts)
    return _finalize_bmesh(name, bm, material, bucket, smooth=(bevel > 0.0 and segs >= 2), uv_scale=uv_scale)


def add_ue_cyl(name, cx, cy, cz, radius, depth, material, bucket, segs=18, axis="Z", rot=(0, 0, 0), r2=None, uv_scale=0.55):
    """Add cylinder specified in UE meters (X, Y, Z), negating Y for KEEP_XYZ_AXES."""
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segs,
        radius1=radius, radius2=(r2 if r2 is not None else radius), depth=depth
    )
    if axis == "X":
        bmesh.ops.rotate(bm, matrix=Euler((0, math.pi / 2.0, 0), "XYZ").to_matrix(), verts=bm.verts)
    elif axis == "Y":
        bmesh.ops.rotate(bm, matrix=Euler((math.pi / 2.0, 0, 0), "XYZ").to_matrix(), verts=bm.verts)
    if any(rot):
        bmesh.ops.rotate(bm, matrix=Euler(rot, "XYZ").to_matrix(), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(cx, -cy, cz), verts=bm.verts)
    return _finalize_bmesh(name, bm, material, bucket, smooth=True, uv_scale=uv_scale)


def add_ue_console_housing(prefix, cx, cy, cz, sx, sy, sz, m_body, m_trim, bucket):
    """Multi-tier beveled industrial console pedestal replacing raw featureless boxes!
    Exact same outer footprint & height (bottom = cz - sz/2, top = cz + sz/2).
    """
    z_bot = cz - sz * 0.5
    z_top = cz + sz * 0.5
    toe_h = min(0.11, sz * 0.14)
    lip_h = min(0.085, sz * 0.12)
    mid_h = max(0.08, sz - toe_h - lip_h)

    # Recessed dark toe-kick plinth
    add_ue_box(f"{prefix}_Toe", cx, cy, z_bot + toe_h * 0.5, sx - 0.07, sy - 0.07, toe_h, m_trim, bucket, bevel=0.008)
    # Main beveled chassis body
    add_ue_box(f"{prefix}_Body", cx, cy, z_bot + toe_h + mid_h * 0.5, sx - 0.03, sy - 0.03, mid_h, m_body, bucket, bevel=0.016, segs=2)
    # Overhanging chamfered steel worktop lip
    add_ue_box(f"{prefix}_Top", cx, cy, z_top - lip_h * 0.5, sx, sy, lip_h, m_trim, bucket, bevel=0.014, segs=2)
    # Corner vertical armored bumper pilasters (4 corners)
    for dx in (-1.0, 1.0):
        for dy in (-1.0, 1.0):
            px = cx + dx * (sx * 0.5 - 0.035)
            py = cy + dy * (sy * 0.5 - 0.035)
            add_ue_box(f"{prefix}_Corner_{dx:.0f}_{dy:.0f}", px, py, z_bot + toe_h + mid_h * 0.5,
                       0.055, 0.055, mid_h * 0.96, m_trim, bucket, bevel=0.008)


def add_ue_tubular_guardrail(prefix, x0, x1, y0, y1, m_pipe, m_post, m_curb, bucket, curb=True, posts_x=None, posts_y=None):
    """Builds an authentic cylindrical tubular industrial steel safety guardrail perimeter around [x0..x1, y0..y1]."""
    cx = 0.5 * (x0 + x1)
    cy = 0.5 * (y0 + y1)
    lx = abs(x1 - x0)
    ly = abs(y1 - y0)

    # Beveled steel safety toe-kick curb
    if curb:
        add_ue_box(f"{prefix}_CurbN", cx, y1, 0.075, lx + 0.16, 0.15, 0.15, m_curb, bucket, bevel=0.018, segs=2)
        add_ue_box(f"{prefix}_CurbS", cx, y0, 0.075, lx + 0.16, 0.15, 0.15, m_curb, bucket, bevel=0.018, segs=2)
        add_ue_box(f"{prefix}_CurbW", x0, cy, 0.075, 0.15, ly + 0.16, 0.15, m_curb, bucket, bevel=0.018, segs=2)
        add_ue_box(f"{prefix}_CurbE", x1, cy, 0.075, 0.15, ly + 0.16, 0.15, m_curb, bucket, bevel=0.018, segs=2)

    # Dual horizontal cylindrical steel pipes (Ø 4.8cm top rail, Ø 4.0cm mid rail)
    for rz, rad in ((0.55, 0.020), (1.02, 0.024)):
        add_ue_cyl(f"{prefix}_PipeN_{rz}", cx, y1, rz, rad, lx + 0.04, m_pipe, bucket, segs=16, axis="X")
        add_ue_cyl(f"{prefix}_PipeS_{rz}", cx, y0, rz, rad, lx + 0.04, m_pipe, bucket, segs=16, axis="X")
        add_ue_cyl(f"{prefix}_PipeW_{rz}", x0, cy, rz, rad, ly + 0.04, m_pipe, bucket, segs=16, axis="Y")
        add_ue_cyl(f"{prefix}_PipeE_{rz}", x1, cy, rz, rad, ly + 0.04, m_pipe, bucket, segs=16, axis="Y")
        # Rounded corner elbow spheres/caps at all 4 corners
        for px in (x0, x1):
            for py in (y0, y1):
                add_ue_box(f"{prefix}_Elbow_{px:.1f}_{py:.1f}_{rz}", px, py, rz, rad * 2.4, rad * 2.4, rad * 2.4, m_post, bucket, bevel=rad * 0.85, segs=2)

    # Vertical cylindrical stanchion posts + bolted floor flange plates
    px_list = posts_x if posts_x is not None else [x0, cx, x1]
    py_list = posts_y if posts_y is not None else [y0, cy, y1]
    post_coords = set()
    for px in px_list:
        post_coords.add((round(px, 3), round(y0, 3)))
        post_coords.add((round(px, 3), round(y1, 3)))
    for py in py_list:
        post_coords.add((round(x0, 3), round(py, 3)))
        post_coords.add((round(x1, 3), round(py, 3)))

    z_base = 0.15 if curb else 0.0
    post_h = 1.04 - z_base
    for idx, (px, py) in enumerate(sorted(post_coords)):
        # Cylindrical steel stanchion
        add_ue_cyl(f"{prefix}_Post_{idx}", px, py, z_base + post_h * 0.5, 0.026, post_h, m_post, bucket, segs=14, axis="Z")
        # Bolted square flange base plate + collar ring
        add_ue_box(f"{prefix}_Flange_{idx}", px, py, z_base + 0.012, 0.12, 0.12, 0.024, m_post, bucket, bevel=0.005)
        add_ue_cyl(f"{prefix}_Collar_{idx}", px, py, z_base + 0.036, 0.038, 0.028, m_post, bucket, segs=12, axis="Z")
        # Top cap dome
        add_ue_cyl(f"{prefix}_Cap_{idx}", px, py, 1.052, 0.030, 0.024, m_post, bucket, segs=12, axis="Z")


def add_ue_locker_cabinet(prefix, cx, cy, cz, sx, sy, sz, front_dir_y, m_body, m_door, bucket):
    """Detailed industrial orbital steel locker cabinet with recessed louvers, inset beveled door, hinges & handle."""
    z_bot = cz - sz * 0.5
    # Main beveled cabinet shell + plinth
    add_ue_box(f"{prefix}_Plinth", cx, cy, z_bot + 0.045, sx - 0.03, sy - 0.03, 0.09, m_body, bucket, bevel=0.006)
    add_ue_box(f"{prefix}_Shell", cx, cy, cz + 0.045, sx, sy, sz - 0.09, m_body, bucket, bevel=0.014, segs=2)

    # Inset beveled door face on front_dir_y (-1 means facing South/-Y in UE, +1 means facing North/+Y)
    fy = cy + front_dir_y * (sy * 0.5 + 0.014)
    door_w = sx - 0.08
    door_h = sz - 0.16
    add_ue_box(f"{prefix}_DoorBase", cx, fy, cz + 0.03, door_w, 0.028, door_h, m_door, bucket, bevel=0.008, segs=2)

    # Top and bottom recessed ventilation louver banks (5 angled horizontal slats each)
    for bank_z in (cz + door_h * 0.34, cz - door_h * 0.36):
        add_ue_box(f"{prefix}_VentFrame_{bank_z:.2f}", cx, fy + front_dir_y * 0.012, bank_z, door_w * 0.68, 0.012, 0.20, m_body, bucket, bevel=0.004)
        for k in range(5):
            sz_l = bank_z - 0.072 + k * 0.036
            add_ue_box(f"{prefix}_Louver_{bank_z:.2f}_{k}", cx, fy + front_dir_y * 0.018, sz_l,
                       door_w * 0.60, 0.014, 0.014, m_door, bucket, rot_deg=(front_dir_y * 28.0, 0, 0))

    # Recessed center horizontal armor stiffener bar + side hinge barrels + vertical pull handle
    add_ue_box(f"{prefix}_DoorBelt", cx, fy + front_dir_y * 0.015, cz + 0.02, door_w * 0.90, 0.016, 0.055, m_body, bucket, bevel=0.004)
    hx = cx + door_w * 0.37
    add_ue_box(f"{prefix}_HandlePlate", hx, fy + front_dir_y * 0.016, cz + 0.02, 0.065, 0.014, 0.24, m_body, bucket, bevel=0.004)
    add_ue_cyl(f"{prefix}_HandleBar", hx, fy + front_dir_y * 0.044, cz + 0.02, 0.011, 0.16, m_door, bucket, segs=10, axis="Z")
    for hz in (cz - 0.05, cz + 0.09):
        add_ue_cyl(f"{prefix}_HandlePost_{hz:.2f}", hx, fy + front_dir_y * 0.028, hz, 0.009, 0.034, m_door, bucket, segs=8, axis="Y")
    # 3 External hinge barrels on opposite edge
    hinge_x = cx - door_w * 0.48
    for hz in (cz - door_h * 0.34, cz + 0.03, cz + door_h * 0.38):
        add_ue_cyl(f"{prefix}_Hinge_{hz:.2f}", hinge_x, fy + front_dir_y * 0.014, hz, 0.013, 0.075, m_body, bucket, segs=10, axis="Z")


def export_fbx(objs, filename, generate_lightmap_uv=True):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    active = bpy.context.object
    active.name = filename.removesuffix(".fbx")
    mesh = active.data

    # Ensure primary UV is named SurfaceUV and channel 1 is LightmapUV
    if len(mesh.uv_layers) == 0:
        mesh.uv_layers.new(name="SurfaceUV")
    else:
        mesh.uv_layers[0].name = "SurfaceUV"

    if generate_lightmap_uv and len(mesh.uv_layers) < 2:
        lm = mesh.uv_layers.new(name="LightmapUV")
        mesh.uv_layers.active = lm
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.004, scale_to_bounds=True)
        bpy.ops.object.mode_set(mode="OBJECT")
        mesh.uv_layers.active_index = 0

    out_path = OUT / filename
    bpy.ops.export_scene.fbx(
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
    slots = [m.name for m in mesh.materials]
    print(f"Exported {out_path.name}: {len(mesh.polygons)} polys, {len(slots)} slots = {slots}")


# ==============================================================================
# 1. HEAVY ORBITAL PRESSURE BULKHEAD DOOR (SM_Prop_BulkheadDoor.fbx)
#    Exact envelope: 138cm W (X:-0.69..0.69) x 24cm D (Y:-0.12..0.12) x 238cm H (Z:0..2.38)
#    Exact 4 material slots in order: [DoorFrame, DoorLeaf, DoorHardware, DoorStatusLED]
# ==============================================================================
def build_bulkhead_door():
    clear_scene()
    m_frame = make_mat("DoorFrame", (0.12, 0.16, 0.18, 1), 0.50, 0.78)
    m_leaf = make_mat("DoorLeaf", (0.22, 0.27, 0.29, 1), 0.48, 0.68)
    m_hw = make_mat("DoorHardware", (0.50, 0.54, 0.58, 1), 0.28, 0.90)
    m_led = make_mat("DoorStatusLED", (0.95, 0.52, 0.10, 1), 0.18, 0.0)

    objs = []

    # --- SLOT 0: DoorFrame (Heavy beveled outer jambs, threshold sill, armored header hood, inner seal gasket) ---
    # Left & Right chamfered heavy jamb columns
    add_box_raw("Frame_JamL", (-0.640, 0.0, 1.19), (0.105, 0.215, 2.38), m_frame, objs, bevel=0.012, segs=2)
    add_box_raw("Frame_JamR", (0.640, 0.0, 1.19), (0.105, 0.215, 2.38), m_frame, objs, bevel=0.012, segs=2)
    # Recessed inner pressure-seal flange lining the opening
    add_box_raw("Frame_SealL", (-0.585, 0.0, 1.16), (0.032, 0.145, 2.26), m_frame, objs, bevel=0.005)
    add_box_raw("Frame_SealR", (0.585, 0.0, 1.16), (0.032, 0.145, 2.26), m_frame, objs, bevel=0.005)
    add_box_raw("Frame_SealTop", (0.0, 0.0, 2.245), (1.18, 0.145, 0.035), m_frame, objs, bevel=0.005)
    # Heavy armored header lintel + protective status-light visor hood on both faces
    add_box_raw("Frame_Header", (0.0, 0.0, 2.315), (1.385, 0.230, 0.145), m_frame, objs, bevel=0.014, segs=2)
    for side in (-1.0, 1.0):
        # Armored recessed bezel housing around Status LED
        add_box_raw(f"Frame_LedHoodTop_{side:.0f}", (0.0, side * 0.122, 2.352), (0.58, 0.036, 0.022), m_frame, objs, bevel=0.004)
        add_box_raw(f"Frame_LedHoodBot_{side:.0f}", (0.0, side * 0.118, 2.272), (0.58, 0.026, 0.018), m_frame, objs, bevel=0.004)
        add_box_raw(f"Frame_LedHoodL_{side:.0f}", (-0.280, side * 0.118, 2.312), (0.024, 0.028, 0.088), m_frame, objs, bevel=0.004)
        add_box_raw(f"Frame_LedHoodR_{side:.0f}", (0.280, side * 0.118, 2.312), (0.024, 0.028, 0.088), m_frame, objs, bevel=0.004)
        # Heavy 45-deg corner structural gusset plates inside upper jamb corners
        add_box_raw(f"Frame_GussetL_{side:.0f}", (-0.545, side * 0.095, 2.185), (0.14, 0.028, 0.14), m_frame, objs, bevel=0.005, rot_deg=(0, 45, 0))
        add_box_raw(f"Frame_GussetR_{side:.0f}", (0.545, side * 0.095, 2.185), (0.14, 0.028, 0.14), m_frame, objs, bevel=0.005, rot_deg=(0, 45, 0))
        # Jamb bumper ribs along outer frame edges
        for jz in (0.35, 1.15, 1.92):
            add_box_raw(f"Frame_BraceL_{side:.0f}_{jz}", (-0.640, side * 0.106, jz), (0.082, 0.022, 0.12), m_frame, objs, bevel=0.004)
            add_box_raw(f"Frame_BraceR_{side:.0f}_{jz}", (0.640, side * 0.106, jz), (0.082, 0.022, 0.12), m_frame, objs, bevel=0.004)
    # Beveled steel bottom threshold kickplate sill
    add_box_raw("Frame_Sill", (0.0, 0.0, 0.018), (1.36, 0.220, 0.036), m_frame, objs, bevel=0.007)

    # --- SLOT 1: DoorLeaf (Multi-layered beveled aerospace bulkhead slab with stamped structural coffers!) ---
    # Core inner bulkhead armor plate (recessed plane visible inside coffers)
    add_box_raw("Leaf_Core", (0.0, 0.0, 1.135), (1.16, 0.072, 2.21), m_leaf, objs, bevel=0.008)
    # Outer thick beveled perimeter stiles & rails creating deep real 3D recessed upper & lower coffers!
    # Vertical side stiles (left & right)
    add_box_raw("Leaf_StileL", (-0.495, 0.0, 1.135), (0.170, 0.114, 2.21), m_leaf, objs, bevel=0.014, segs=2)
    add_box_raw("Leaf_StileR", (0.495, 0.0, 1.135), (0.170, 0.114, 2.21), m_leaf, objs, bevel=0.014, segs=2)
    # Top rail, heavy center structural lock belt, and bottom kick rail
    add_box_raw("Leaf_TopRail", (0.0, 0.0, 2.135), (0.86, 0.114, 0.21), m_leaf, objs, bevel=0.014, segs=2)
    add_box_raw("Leaf_MidBelt", (0.0, 0.0, 1.105), (0.86, 0.122, 0.24), m_leaf, objs, bevel=0.014, segs=2)
    add_box_raw("Leaf_BotRail", (0.0, 0.0, 0.145), (0.86, 0.118, 0.23), m_leaf, objs, bevel=0.014, segs=2)
    # Recessed lower bulkhead armored stamped ribs + pressure-equalization louver bank
    for side in (-1.0, 1.0):
        # Diagonal chamfered corner gussets inside lower coffer
        add_box_raw(f"Leaf_LowPanel_{side:.0f}", (0.0, side * 0.044, 0.625), (0.68, 0.022, 0.58), m_leaf, objs, bevel=0.009, segs=2)
        # 5 Recessed airflow louver slats inside lower panel
        for k in range(5):
            lz = 0.43 + k * 0.060
            add_box_raw(f"Leaf_Louver_{side:.0f}_{k}", (0.0, side * 0.058, lz), (0.52, 0.016, 0.020), m_leaf, objs, bevel=0.003, rot_deg=(side * 24.0, 0, 0))
        # Upper coffer armored recessed surround plate
        add_box_raw(f"Leaf_UpPanel_{side:.0f}", (0.0, side * 0.044, 1.635), (0.68, 0.022, 0.64), m_leaf, objs, bevel=0.009, segs=2)
        # Stamped reinforcement ribs crossing center belt
        for rx in (-0.28, 0.0, 0.24):
            add_box_raw(f"Leaf_BeltRib_{side:.0f}_{rx:.2f}", (rx, side * 0.062, 1.105), (0.14, 0.014, 0.16), m_leaf, objs, bevel=0.004)

    # --- SLOT 2: DoorHardware (Bolted Inspection Viewport + Protective Bars + Heavy Cam-Lock Handle + Locking Rods!) ---
    for side in (-1.0, 1.0):
        # 1) Bolted Aerospace Inspection Viewport Bezel in Upper Coffer (centered at X=-0.04, Z=1.64)
        vx, vz = -0.02, 1.64
        vw, vh = 0.44, 0.32
        # Heavy machined outer bezel collar (4 chamfered sides)
        add_box_raw(f"HW_ViewTop_{side:.0f}", (vx, side * 0.062, vz + vh * 0.5), (vw + 0.07, 0.030, 0.048), m_hw, objs, bevel=0.007, segs=2)
        add_box_raw(f"HW_ViewBot_{side:.0f}", (vx, side * 0.062, vz - vh * 0.5), (vw + 0.07, 0.030, 0.048), m_hw, objs, bevel=0.007, segs=2)
        add_box_raw(f"HW_ViewL_{side:.0f}", (vx - vw * 0.5, side * 0.062, vz), (0.048, 0.030, vh + 0.04), m_hw, objs, bevel=0.007, segs=2)
        add_box_raw(f"HW_ViewR_{side:.0f}", (vx + vw * 0.5, side * 0.062, vz), (0.048, 0.030, vh + 0.04), m_hw, objs, bevel=0.007, segs=2)
        # Dark recessed armored window backplate (uses DoorFrame dark gunmetal)
        add_box_raw(f"Frame_ViewGlass_{side:.0f}", (vx, side * 0.050, vz), (vw - 0.03, 0.012, vh - 0.03), m_frame, objs)
        # 3 Horizontal protective tubular steel guard bars spanning the viewport
        for gz in (vz - 0.085, vz, vz + 0.085):
            add_cyl_raw(f"HW_ViewBar_{side:.0f}_{gz:.2f}", (vx, side * 0.068, gz), 0.009, vw - 0.02, m_hw, objs, segs=10, axis="X")
        # 10 Hex flange bolts around viewport collar
        for bx in (vx - 0.21, vx - 0.07, vx + 0.07, vx + 0.21):
            for bz in (vz + vh * 0.5, vz - vh * 0.5):
                add_cyl_raw(f"HW_VBolt_{side:.0f}_{bx:.2f}_{bz:.2f}", (bx, side * 0.078, bz), 0.011, 0.014, m_hw, objs, segs=6, axis="Y")
        for bx in (vx - vw * 0.5, vx + vw * 0.5):
            add_cyl_raw(f"HW_VBoltM_{side:.0f}_{bx:.2f}", (bx, side * 0.078, vz), 0.011, 0.014, m_hw, objs, segs=6, axis="Y")

        # 2) Heavy Mechanical Cam-Lock Handle Assembly on BOTH Faces (X=+0.45, Z=1.08)
        hx, hz = 0.455, 1.09
        # Machined beveled escutcheon backplate
        add_box_raw(f"HW_Escutcheon_{side:.0f}", (hx, side * 0.064, hz), (0.115, 0.022, 0.38), m_hw, objs, bevel=0.006, segs=2)
        # Rotary deadbolt cylinder boss + mechanical cam lever arm
        add_cyl_raw(f"HW_LockHub_{side:.0f}", (hx, side * 0.084, hz + 0.095), 0.032, 0.034, m_hw, objs, segs=16, axis="Y")
        add_box_raw(f"HW_CamLever_{side:.0f}", (hx - 0.055, side * 0.098, hz + 0.095), (0.125, 0.018, 0.028), m_hw, objs, bevel=0.005)
        # Heavy vertical cylindrical grab/pull handle bar on twin standoffs
        add_cyl_raw(f"HW_GrabBar_{side:.0f}", (hx, side * 0.118, hz - 0.045), 0.015, 0.23, m_hw, objs, segs=14, axis="Z")
        for sz in (hz - 0.145, hz + 0.055):
            add_cyl_raw(f"HW_GrabPost_{side:.0f}_{sz:.2f}", (hx, side * 0.092, sz), 0.013, 0.056, m_hw, objs, segs=10, axis="Y")
        # Dual vertical steel dog-latch actuator rods extending top & bottom from lock hub!
        add_cyl_raw(f"HW_LockRodTop_{side:.0f}", (hx, side * 0.070, 1.68), 0.010, 0.92, m_hw, objs, segs=10, axis="Z")
        add_cyl_raw(f"HW_LockRodBot_{side:.0f}", (hx, side * 0.070, 0.52), 0.010, 0.86, m_hw, objs, segs=10, axis="Z")
        # Steel rod guide keeper brackets along top & bottom stiles
        for kz in (0.20, 0.72, 1.48, 2.08):
            add_box_raw(f"HW_Keeper_{side:.0f}_{kz:.2f}", (hx, side * 0.068, kz), (0.048, 0.028, 0.044), m_hw, objs, bevel=0.004)

        # 3) Heavy Machined Guide Hinges / Rollers on Left Stile + Corner Stamped Rivets
        for hgz in (0.34, 1.13, 1.94):
            add_box_raw(f"HW_HingePlate_{side:.0f}_{hgz:.2f}", (-0.545, side * 0.064, hgz), (0.088, 0.022, 0.14), m_hw, objs, bevel=0.005)
            add_cyl_raw(f"HW_HingePin_{side:.0f}_{hgz:.2f}", (-0.578, side * 0.072, hgz), 0.016, 0.15, m_hw, objs, segs=12, axis="Z")

        # Perimeter structural hex bolts on frame header & jambs
        for fbx in (-0.64, -0.44, 0.44, 0.64):
            add_cyl_raw(f"HW_HdrBolt_{side:.0f}_{fbx:.2f}", (fbx, side * 0.118, 2.315), 0.012, 0.014, m_hw, objs, segs=6, axis="Y")

    # --- SLOT 3: DoorStatusLED (Twin recessed chamfered LED status bar lenses on Front & Back of header) ---
    add_box_raw("StatusLED_F", (0.0, -0.116, 2.312), (0.50, 0.016, 0.044), m_led, objs, bevel=0.004)
    add_box_raw("StatusLED_B", (0.0, +0.116, 2.312), (0.50, 0.016, 0.044), m_led, objs, bevel=0.004)

    export_fbx(objs, "SM_Prop_BulkheadDoor.fbx")


# ==============================================================================
# 2. RESCUE CABINET FACEPLATE OVERLAY (SM_Prop_CabinetFrame.fbx)
#    Exact 2 material slots: [CabinetFrame, SafetyYellow] with clean metric UVs!
# ==============================================================================
def build_cabinet_frame():
    clear_scene()
    m_frame = make_mat("CabinetFrame", (0.14, 0.19, 0.21, 1), 0.48, 0.72)
    m_yellow = make_mat("SafetyYellow", (0.76, 0.52, 0.08, 1), 0.44, 0.35)
    objs = []

    # Heavy beveled perimeter cabinet frame with corner gussets & bolt bosses
    add_box_raw("Cab_Top", (0, 0, 0.36), (0.47, 0.058, 0.055), m_frame, objs, bevel=0.008, segs=2)
    add_box_raw("Cab_Bot", (0, 0, -0.36), (0.47, 0.058, 0.055), m_frame, objs, bevel=0.008, segs=2)
    add_box_raw("Cab_L", (-0.21, 0, 0), (0.048, 0.058, 0.74), m_frame, objs, bevel=0.008, segs=2)
    add_box_raw("Cab_R", (0.21, 0, 0), (0.048, 0.058, 0.74), m_frame, objs, bevel=0.008, segs=2)
    # Recessed inner gasket trim + hinges on left edge
    add_box_raw("Cab_LatchPlate", (0.165, -0.028, 0.0), (0.056, 0.016, 0.30), m_frame, objs, bevel=0.004)
    for hz in (-0.24, 0.24):
        add_cyl_raw(f"Cab_Hinge_{hz}", (-0.236, -0.022, hz), 0.012, 0.065, m_frame, objs, segs=10, axis="Z")
    for bx in (-0.20, 0.20):
        for bz in (-0.35, 0.35):
            add_cyl_raw(f"Cab_Bolt_{bx}_{bz}", (bx, -0.032, bz), 0.009, 0.012, m_frame, objs, segs=6, axis="Y")

    # Cylindrical safety-yellow tubular pull handle on machined standoffs + top hazard bar
    add_cyl_raw("Yellow_HandleBar", (0.165, -0.066, 0.0), 0.015, 0.24, m_yellow, objs, segs=14, axis="Z")
    add_cyl_raw("Yellow_StandTop", (0.165, -0.044, 0.105), 0.012, 0.048, m_yellow, objs, segs=10, axis="Y")
    add_cyl_raw("Yellow_StandBot", (0.165, -0.044, -0.105), 0.012, 0.048, m_yellow, objs, segs=10, axis="Y")
    add_box_raw("Yellow_Stripe", (0.0, -0.031, 0.36), (0.38, 0.010, 0.026), m_yellow, objs, bevel=0.003)

    export_fbx(objs, "SM_Prop_CabinetFrame.fbx")


# ==============================================================================
# 3. M3 MEDICAL LOWER DECK (SM_M3_Deck.fbx)
#    Exact coordinates & exact 18 material slot order matching export_m3_medical.py!
#    Slots: [PumpDeck, PumpBulkhead, PumpWellWater, M3HazardYellow, M3Steel,
#            PipeAmber, PipeBlue, M3CoolDiffuser, GardenFloor, GardenWall,
#            ChalkRiver, NurseryWood, NurseryBlanket, NurseryGreens, M3WarmDiffuser,
#            CradleDeck, PodHull, PodOrange]
# ==============================================================================
def build_m3_deck():
    clear_scene()
    deck = []
    m_pump_floor = make_mat("PumpDeck", (0.055, 0.072, 0.082, 1), 0.65, 0.60)
    m_pump_wall = make_mat("PumpBulkhead", (0.12, 0.16, 0.18, 1), 0.68, 0.48)
    m_steel = make_mat("M3Steel", (0.26, 0.31, 0.33, 1), 0.36, 0.82)
    m_hazard = make_mat("M3HazardYellow", (0.86, 0.64, 0.12, 1), 0.38, 0.25)
    m_water = make_mat("PumpWellWater", (0.04, 0.14, 0.17, 1), 0.10, 0.15)
    m_pipe_blue = make_mat("PipeBlue", (0.16, 0.38, 0.46, 1), 0.38, 0.72)
    m_pipe_amber = make_mat("PipeAmber", (0.74, 0.46, 0.14, 1), 0.38, 0.70)
    m_garden_floor = make_mat("GardenFloor", (0.18, 0.17, 0.15, 1), 0.78, 0.08)
    m_garden_wall = make_mat("GardenWall", (0.22, 0.21, 0.19, 1), 0.80, 0.08)
    m_chalk = make_mat("ChalkRiver", (0.92, 0.94, 0.95, 1), 0.88, 0.0)
    m_wood = make_mat("NurseryWood", (0.42, 0.30, 0.19, 1), 0.66, 0.0)
    m_blanket = make_mat("NurseryBlanket", (0.22, 0.38, 0.42, 1), 0.85, 0.0)
    m_plant = make_mat("NurseryGreens", (0.18, 0.46, 0.22, 1), 0.72, 0.0)
    m_cradle_floor = make_mat("CradleDeck", (0.09, 0.11, 0.13, 1), 0.60, 0.55)
    m_pod_hull = make_mat("PodHull", (0.74, 0.72, 0.67, 1), 0.40, 0.42)
    m_pod_accent = make_mat("PodOrange", (0.78, 0.34, 0.14, 1), 0.36, 0.30)
    m_diff_cool = make_mat("M3CoolDiffuser", (0.42, 0.78, 0.82, 1), 0.30, 0.0)
    m_diff_warm = make_mat("M3WarmDiffuser", (0.98, 0.82, 0.52, 1), 0.30, 0.0)

    # --- ROOM 1: PUMPS (X: -9.0..-1.0, Y: -3.4..+3.4, Z: 0..3.4) ---
    # 0: PumpDeck
    add_ue_box("PumpFl_W", -7.5, 0.0, -0.10, 3.0, 6.8, 0.20, m_pump_floor, deck)
    add_ue_box("PumpFl_E", -2.3, 0.0, -0.10, 2.6, 6.8, 0.20, m_pump_floor, deck)
    add_ue_box("PumpFl_N", -4.8, 1.85, -0.10, 2.4, 3.1, 0.20, m_pump_floor, deck)
    add_ue_box("PumpFl_S", -4.8, -2.75, -0.10, 2.4, 1.3, 0.20, m_pump_floor, deck)
    # 1: PumpBulkhead
    add_ue_box("WellWall_W", -6.05, -0.9, -1.4, 0.12, 2.4, 2.8, m_pump_wall, deck)
    add_ue_box("WellWall_E", -3.55, -0.9, -1.4, 0.12, 2.4, 2.8, m_pump_wall, deck)
    add_ue_box("WellWall_N", -4.8, 0.35, -1.4, 2.5, 0.12, 2.8, m_pump_wall, deck)
    add_ue_box("WellWall_S", -4.8, -2.15, -1.4, 2.5, 0.12, 2.8, m_pump_wall, deck)
    # 2: PumpWellWater
    add_ue_box("WellWater", -4.8, -0.9, -2.0, 2.42, 2.42, 0.10, m_water, deck)
    # 3: M3HazardYellow & 4: M3Steel — UPGRADED TUBULAR INDUSTRIAL GUARDRAIL + BEVELED CURB!
    add_ue_tubular_guardrail(
        "WellRail", -6.06, -3.54, -2.18, 0.38,
        m_pipe=m_hazard, m_post=m_steel, m_curb=m_hazard, bucket=deck,
        curb=True, posts_x=(-6.06, -4.80, -3.54), posts_y=(-2.18, -0.90, 0.38)
    )

    # Pumps walls & ceiling
    add_ue_box("PumpCeil", -5.0, 0.0, 3.50, 8.2, 7.0, 0.20, m_pump_wall, deck)
    add_ue_box("PumpWall_W", -9.10, 0.0, 1.70, 0.20, 7.0, 3.6, m_pump_wall, deck)
    add_ue_box("PumpWall_N", -5.0, 3.50, 1.70, 8.2, 0.20, 3.6, m_pump_wall, deck)
    add_ue_box("PumpWall_S", -5.0, -3.50, 1.70, 8.2, 0.20, 3.6, m_pump_wall, deck)
    add_ue_box("PumpGarden_N", -1.0, 2.07, 1.70, 0.26, 2.86, 3.6, m_pump_wall, deck)
    add_ue_box("PumpGarden_S", -1.0, -2.07, 1.70, 0.26, 2.86, 3.6, m_pump_wall, deck)
    add_ue_box("PumpGarden_Top", -1.0, 0.0, 2.92, 0.26, 1.32, 1.16, m_pump_wall, deck)

    # Pumps architectural steel dado rails, wall pilasters & doorway casing trim (breaks up tiled bulkhead walls!)
    for ry in (1.72, -1.72):
        add_ue_box(f"PumpEastPilaster_{ry}", -1.16, ry, 1.70, 0.12, 0.16, 3.4, m_steel, deck, bevel=0.015)
        add_ue_box(f"PumpEastDado_{ry}", -1.14, ry, 1.16, 0.06, 2.05, 0.10, m_steel, deck, bevel=0.012)
        add_ue_box(f"PumpEastBase_{ry}", -1.14, ry, 0.10, 0.08, 2.15, 0.20, m_steel, deck, bevel=0.010)
    add_ue_box("PumpEastLintelTrim", -1.15, 0.0, 2.48, 0.10, 1.74, 0.14, m_steel, deck, bevel=0.015)
    add_ue_box("PumpEastHeaderRibL", -1.15, 0.80, 2.94, 0.12, 0.14, 0.96, m_steel, deck, bevel=0.012)
    add_ue_box("PumpEastHeaderRibR", -1.15, -0.80, 2.94, 0.12, 0.14, 0.96, m_steel, deck, bevel=0.012)
    # West wall pilasters & horizontal structural belt
    for ry in (-2.2, 0.0, 2.2):
        add_ue_box(f"PumpWestRib_{ry}", -8.94, ry, 1.70, 0.14, 0.18, 3.4, m_steel, deck, bevel=0.016)
    add_ue_box("PumpWestDado", -8.96, 0.0, 1.16, 0.06, 6.6, 0.10, m_steel, deck, bevel=0.010)
    add_ue_box("PumpSouthDado", -5.0, -3.36, 1.16, 7.8, 0.06, 0.10, m_steel, deck, bevel=0.010)

    # Upgraded beveled Pumps consoles + tanks (slots 5: PipeAmber, 6: PipeBlue, 7: M3CoolDiffuser!)
    add_ue_console_housing("HydBench", -6.0, 3.05, 0.52, 2.6, 0.65, 1.04, m_steel, m_steel, deck)
    add_ue_cyl("HydTankA", -7.12, 2.98, 1.72, 0.23, 1.32, m_pipe_amber, deck, segs=28)
    add_ue_cyl("HydTankB", -4.88, 2.98, 1.72, 0.23, 1.32, m_pipe_blue, deck, segs=28)
    add_ue_cyl("HydBypass", -6.78, 2.84, 1.24, 0.12, 0.40, m_hazard, deck, segs=20)
    add_ue_console_housing("DivPedestal", -3.0, 3.05, 0.56, 2.1, 0.62, 1.12, m_steel, m_steel, deck)
    add_ue_cyl("AirCanister", -2.02, 2.95, 1.66, 0.22, 1.06, m_hazard, deck, segs=28)
    add_ue_cyl("LeftPipeVert", -2.95, -3.10, 1.65, 0.16, 3.1, m_pipe_blue, deck, segs=24)
    add_ue_cyl("RightPipeVert", -2.25, -3.10, 1.65, 0.16, 3.1, m_pipe_amber, deck, segs=24)
    # Pipe collar rings on Left/Right listener pipes
    for pz in (0.65, 1.65, 2.65):
        add_ue_cyl(f"LPipeRing_{pz}", -2.95, -3.10, pz, 0.195, 0.08, m_steel, deck, segs=24)
        add_ue_cyl(f"RPipeRing_{pz}", -2.25, -3.10, pz, 0.195, 0.08, m_steel, deck, segs=24)
    add_ue_box("PipeListenerBox", -2.60, -2.95, 1.22, 1.05, 0.26, 0.42, m_steel, deck, bevel=0.018, segs=2)
    add_ue_box("PumpLightBar", -5.0, 0.0, 3.36, 4.4, 0.36, 0.08, m_diff_cool, deck)
    for rx in (-8.2, -6.2, -3.8, -1.8):
        add_ue_box(f"PRibN_{rx}", rx, 3.32, 1.7, 0.18, 0.22, 3.4, m_steel, deck, bevel=0.018)
        add_ue_box(f"PRibS_{rx}", rx, -3.32, 1.7, 0.18, 0.22, 3.4, m_steel, deck, bevel=0.018)

    # --- ROOM 2: SEVENTH NURSERY / GARDEN (X: -1.0..+7.0, Y: -3.4..+3.4, Z: 0..3.4) ---
    # 8: GardenFloor, 9: GardenWall
    add_ue_box("GardenFl", 3.0, 0.0, -0.10, 8.0, 6.8, 0.20, m_garden_floor, deck)
    add_ue_box("GardenCeil", 3.0, 0.0, 3.50, 8.0, 7.0, 0.20, m_garden_wall, deck)
    add_ue_box("GardenWall_N", 3.0, 3.50, 1.70, 8.0, 0.20, 3.6, m_garden_wall, deck)
    add_ue_box("GardenWall_S", 3.0, -3.50, 1.70, 8.0, 0.20, 3.6, m_garden_wall, deck)
    add_ue_box("NurseryPart_N", 0.65, 2.07, 1.70, 0.26, 2.86, 3.4, m_pump_wall, deck)
    add_ue_box("NurseryPart_S", 0.65, -2.07, 1.70, 0.26, 2.86, 3.4, m_pump_wall, deck)
    add_ue_box("NurseryPart_Top", 0.65, 0.0, 2.87, 0.26, 1.32, 1.06, m_pump_wall, deck)
    add_ue_box("GardenCradle_N", 7.0, 2.07, 1.70, 0.26, 2.86, 3.6, m_pump_wall, deck)
    add_ue_box("GardenCradle_S", 7.0, -2.07, 1.70, 0.26, 2.86, 3.6, m_pump_wall, deck)
    add_ue_box("GardenCradle_Top", 7.0, 0.0, 2.92, 0.26, 1.32, 1.16, m_pump_wall, deck)

    # 10: ChalkRiver
    for seg in range(10):
        sx = -0.3 + seg * 0.66
        sy = 0.28 * math.sin(seg * 0.72) + 0.55
        add_ue_box(f"ChalkRiver_{seg}", sx, sy, 0.008, 0.64, 0.08, 0.012, m_chalk, deck)

    # 11: NurseryWood, 12: NurseryBlanket, 13: NurseryGreens, 14: M3WarmDiffuser
    for idx in range(3):
        bx = 2.4 + idx * 1.45
        # Beveled wooden refuge bunk bed with headboard/footboard & 4 corner posts
        add_ue_box(f"BunkBase_{idx}", bx, -2.45, 0.28, 1.15, 1.55, 0.22, m_wood, deck, bevel=0.014, segs=2)
        for lx in (-0.52, 0.52):
            for ly in (-0.72, 0.72):
                add_ue_box(f"BunkLeg_{idx}_{lx:.1f}_{ly:.1f}", bx + lx, -2.45 + ly, 0.26, 0.075, 0.075, 0.52, m_wood, deck, bevel=0.008)
        add_ue_box(f"BunkHead_{idx}", bx, -3.18, 0.54, 1.15, 0.06, 0.44, m_wood, deck, bevel=0.012)
        add_ue_box(f"BunkMat_{idx}", bx, -2.45, 0.48, 1.04, 1.44, 0.16, m_blanket, deck, bevel=0.045, segs=3)
        add_ue_box(f"BunkPillow_{idx}", bx, -2.96, 0.59, 0.76, 0.30, 0.11, m_blanket, deck, bevel=0.04, segs=2)
        # Authentic 4-legged wooden stools (instead of solid 34cm cubes!)
        for s_off, tag in ((-0.28, "A"), (0.28, "B")):
            sx_s = bx + s_off
            add_ue_box(f"StoolTop{tag}_{idx}", sx_s, -1.25, 0.34, 0.34, 0.34, 0.045, m_wood, deck, bevel=0.010, segs=2)
            for lx in (-0.12, 0.12):
                for ly in (-0.12, 0.12):
                    add_ue_box(f"StoolLeg{tag}_{idx}_{lx:.1f}_{ly:.1f}", sx_s + lx, -1.25 + ly, 0.16, 0.042, 0.042, 0.32, m_wood, deck, bevel=0.005)
    # Framed timber hydroponic planter box
    add_ue_box("PlanterBox", 1.45, 2.75, 0.38, 1.25, 0.72, 0.76, m_wood, deck, bevel=0.016, segs=2)
    add_ue_box("PlanterRim", 1.45, 2.75, 0.78, 1.30, 0.77, 0.055, m_wood, deck, bevel=0.010, segs=2)
    add_ue_box("PlanterSoil", 1.45, 2.75, 0.82, 1.12, 0.58, 0.08, m_plant, deck, bevel=0.015)
    add_ue_box("GardenWarmLight1", 3.6, 0.2, 3.36, 3.8, 0.42, 0.08, m_diff_warm, deck)
    add_ue_box("GardenWarmLight2", -0.15, 0.0, 3.36, 0.9, 0.35, 0.08, m_diff_cool, deck)

    # --- ROOM 3: ESCAPE POD BAY / CRADLE (X: +7.0..+14.6, Y: -3.4..+3.4, Z: 0..3.4) ---
    # 15: CradleDeck, 16: PodHull, 17: PodOrange
    add_ue_box("CradleFl", 10.8, 0.0, -0.10, 7.6, 6.8, 0.20, m_cradle_floor, deck)
    add_ue_box("CradleCeil", 10.8, 0.0, 3.50, 7.6, 7.0, 0.20, m_pump_wall, deck)
    add_ue_box("CradleWall_N", 10.8, 3.50, 1.70, 7.6, 0.20, 3.6, m_pump_wall, deck)
    add_ue_box("CradleWall_E", 14.70, 0.0, 1.70, 0.20, 7.0, 3.6, m_pod_hull, deck)
    # Architectural vertical bulkhead pilasters on Cradle North & East walls (kills repeating wall tiles!)
    for px in (8.2, 10.0, 12.2, 13.8):
        add_ue_box(f"CradlePilN_{px}", px, 3.35, 1.70, 0.16, 0.16, 3.4, m_steel, deck, bevel=0.015)
    for py in (-2.0, -0.7, 0.7, 2.0):
        add_ue_box(f"CradlePilE_{py}", 14.54, py, 1.70, 0.14, 0.16, 3.4, m_steel, deck, bevel=0.015)
    add_ue_box("CradleDadoE", 14.56, 0.0, 1.18, 0.06, 6.4, 0.10, m_steel, deck, bevel=0.010)
    # South Panoramic Porthole Wall
    add_ue_box("CradleSouth_Low", 10.8, -3.45, 0.45, 7.6, 0.22, 0.90, m_pump_wall, deck)
    add_ue_box("CradleSouth_High", 10.8, -3.45, 3.08, 7.6, 0.22, 0.84, m_pump_wall, deck)
    add_ue_box("CradleSouth_W", 7.4, -3.45, 1.75, 0.80, 0.22, 1.90, m_pump_wall, deck)
    add_ue_box("CradleSouth_E", 13.6, -3.45, 1.75, 2.20, 0.22, 1.90, m_pump_wall, deck)
    add_ue_box("CradleMullion", 10.2, -3.42, 1.75, 0.16, 0.26, 1.80, m_steel, deck, bevel=0.018)
    # Cylindrical tubular window safety handrail + stanchions
    add_ue_cyl("CradleRailTop", 10.2, -2.95, 0.98, 0.024, 4.6, m_steel, deck, segs=16, axis="X")
    add_ue_cyl("CradleRailMid", 10.2, -2.95, 0.54, 0.018, 4.6, m_steel, deck, segs=14, axis="X")
    for rx in (8.0, 9.4, 11.0, 12.4):
        add_ue_cyl(f"CradlePost_{rx}", rx, -2.95, 0.50, 0.024, 1.00, m_steel, deck, segs=12, axis="Z")
        add_ue_box(f"CradlePostFlg_{rx}", rx, -2.95, 0.012, 0.11, 0.11, 0.024, m_steel, deck, bevel=0.005)

    # Beveled Escape Pod Cabin Gantry Arch with armored ribs
    add_ue_box("PodArch_N", 11.4, 2.25, 1.70, 0.36, 2.3, 3.4, m_pod_accent, deck, bevel=0.024, segs=2)
    add_ue_box("PodArch_S", 11.4, -2.25, 1.70, 0.36, 2.3, 3.4, m_pod_accent, deck, bevel=0.024, segs=2)
    add_ue_box("PodArch_Top", 11.4, 0.0, 3.05, 0.36, 4.8, 0.70, m_pod_accent, deck, bevel=0.024, segs=2)
    add_ue_box("PodArch_InnerTrimN", 11.4, 1.08, 1.38, 0.42, 0.08, 2.74, m_steel, deck, bevel=0.012)
    add_ue_box("PodArch_InnerTrimS", 11.4, -1.08, 1.38, 0.42, 0.08, 2.74, m_steel, deck, bevel=0.012)
    add_ue_box("PodArch_InnerTrimT", 11.4, 0.0, 2.72, 0.42, 2.24, 0.08, m_steel, deck, bevel=0.012)

    # Contoured Escape Pod Boarding Seats (beveled cushions, padded armrests & stanchion legs!)
    add_ue_box("PodBench_NBase", 13.1, 2.15, 0.22, 2.52, 0.62, 0.26, m_steel, deck, bevel=0.012)
    add_ue_box("PodBench_N", 13.1, 2.15, 0.44, 2.60, 0.72, 0.20, m_pod_hull, deck, bevel=0.040, segs=3)
    add_ue_box("PodBench_NBack", 13.1, 2.48, 0.88, 2.60, 0.16, 0.66, m_pod_accent, deck, bevel=0.036, segs=3)
    add_ue_box("PodBench_SBase", 13.1, -1.85, 0.22, 2.52, 0.62, 0.26, m_steel, deck, bevel=0.012)
    add_ue_box("PodBench_S", 13.1, -1.85, 0.44, 2.60, 0.72, 0.20, m_pod_hull, deck, bevel=0.040, segs=3)
    add_ue_box("PodBench_SBack", 13.1, -2.18, 0.88, 2.60, 0.16, 0.66, m_pod_accent, deck, bevel=0.036, segs=3)

    # Multi-tier beveled console plinths replacing the razor-sharp blue blocks!
    add_ue_console_housing("ManifestDesk", 10.4, 1.65, 0.52, 0.95, 0.72, 1.04, m_steel, m_pod_hull, deck)
    add_ue_console_housing("LaunchDesk", 12.6, 1.25, 0.56, 1.15, 0.68, 1.12, m_steel, m_pod_hull, deck)
    add_ue_box("CradleLightBar", 10.6, 0.0, 3.36, 4.8, 0.36, 0.08, m_diff_cool, deck)

    export_fbx(deck, "SM_M3_Deck.fbx")


# ==============================================================================
# 4. M4 RELAY UPPER DECK (SM_M4_Deck.fbx)
#    Exact coordinates & exact 11 material slot order matching export_m4_relay.py!
#    Slots: [LiftDeck, LiftBulkhead, M4Steel, M4HazardAmber, M4AmberDiffuser,
#            ArchiveFloor, ArchiveWall, TapeRackDark, M4Copper, M4CyanDiffuser, AntennaDeck]
# ==============================================================================
def build_m4_deck():
    clear_scene()
    deck = []
    m_lift_floor = make_mat("LiftDeck", (0.06, 0.075, 0.082, 1), 0.62, 0.62)
    m_lift_wall = make_mat("LiftBulkhead", (0.13, 0.16, 0.18, 1), 0.68, 0.48)
    m_steel = make_mat("M4Steel", (0.28, 0.33, 0.35, 1), 0.36, 0.84)
    m_amber = make_mat("M4HazardAmber", (0.86, 0.56, 0.12, 1), 0.36, 0.30)
    m_arch_floor = make_mat("ArchiveFloor", (0.10, 0.12, 0.13, 1), 0.56, 0.32)
    m_arch_wall = make_mat("ArchiveWall", (0.15, 0.18, 0.19, 1), 0.72, 0.25)
    m_rack = make_mat("TapeRackDark", (0.09, 0.11, 0.12, 1), 0.42, 0.68)
    m_copper = make_mat("M4Copper", (0.76, 0.46, 0.24, 1), 0.26, 0.90)
    m_ant_floor = make_mat("AntennaDeck", (0.07, 0.09, 0.11, 1), 0.48, 0.56)
    m_diff_amber = make_mat("M4AmberDiffuser", (0.98, 0.76, 0.34, 1), 0.25, 0.0)
    m_diff_cyan = make_mat("M4CyanDiffuser", (0.36, 0.88, 0.96, 1), 0.25, 0.0)

    # --- ROOM 1: CARGO LIFT SHAFT ---
    # 0: LiftDeck
    add_ue_box("LiftFl_W", -7.6, 0.0, -0.10, 2.8, 6.8, 0.20, m_lift_floor, deck)
    add_ue_box("LiftFl_E", -2.2, 0.0, -0.10, 2.4, 6.8, 0.20, m_lift_floor, deck)
    add_ue_box("LiftFl_N", -4.8, 1.9, -0.10, 2.8, 3.0, 0.20, m_lift_floor, deck)
    add_ue_box("LiftFl_S", -4.8, -2.8, -0.10, 2.8, 1.2, 0.20, m_lift_floor, deck)
    # 1: LiftBulkhead
    add_ue_box("ShaftW", -6.26, -0.9, -1.5, 0.14, 2.7, 3.0, m_lift_wall, deck)
    add_ue_box("ShaftE", -3.34, -0.9, -1.5, 0.14, 2.7, 3.0, m_lift_wall, deck)
    add_ue_box("ShaftN", -4.8, 0.46, -1.5, 2.9, 0.14, 3.0, m_lift_wall, deck)
    add_ue_box("ShaftS", -4.8, -2.26, -1.5, 2.9, 0.14, 3.0, m_lift_wall, deck)
    add_ue_box("ShaftFloor", -4.8, -0.9, -3.0, 2.9, 2.7, 0.20, m_lift_floor, deck)
    # 2: M4Steel — True I-beam vertical elevator guide columns!
    for gx in (-6.12, -3.48):
        for gy in (0.34, -2.14):
            add_ue_box(f"GuideWeb_{gx}_{gy}", gx, gy, 0.4, 0.05, 0.14, 6.8, m_steel, deck)
            add_ue_box(f"GuideFlangeA_{gx}_{gy}", gx, gy - 0.06, 0.4, 0.16, 0.032, 6.8, m_steel, deck, bevel=0.006)
            add_ue_box(f"GuideFlangeB_{gx}_{gy}", gx, gy + 0.06, 0.4, 0.16, 0.032, 6.8, m_steel, deck, bevel=0.006)
    # 3: M4HazardAmber — Tubular cylindrical industrial safety rails + stanchion posts!
    add_ue_tubular_guardrail(
        "LiftRail", -6.26, -3.34, -2.28, 0.48,
        m_pipe=m_amber, m_post=m_steel, m_curb=m_amber, bucket=deck,
        curb=True, posts_x=(-6.26, -4.80, -3.34), posts_y=(-2.28, -0.90, 0.48)
    )

    add_ue_box("LiftCeil", -5.0, 0.0, 3.90, 8.2, 7.0, 0.20, m_lift_wall, deck)
    add_ue_box("LiftWall_W", -9.10, 0.0, 1.90, 0.20, 7.0, 4.0, m_lift_wall, deck)
    add_ue_box("LiftWall_N", -5.0, 3.50, 1.90, 8.2, 0.20, 4.0, m_lift_wall, deck)
    add_ue_box("LiftWall_S", -5.0, -3.50, 1.90, 8.2, 0.20, 4.0, m_lift_wall, deck)
    add_ue_box("LiftArch_N", -1.0, 2.07, 1.90, 0.26, 2.86, 4.0, m_lift_wall, deck)
    add_ue_box("LiftArch_S", -1.0, -2.07, 1.90, 0.26, 2.86, 4.0, m_lift_wall, deck)
    add_ue_box("LiftArch_Top", -1.0, 0.0, 3.12, 0.26, 1.32, 1.56, m_lift_wall, deck)
    # Lift structural wall ribs breaking up big walls
    for rx in (-8.2, -5.0, -2.4):
        add_ue_box(f"LiftRibN_{rx}", rx, 3.35, 1.90, 0.16, 0.16, 3.8, m_steel, deck, bevel=0.015)
        add_ue_box(f"LiftRibS_{rx}", rx, -3.35, 1.90, 0.16, 0.16, 3.8, m_steel, deck, bevel=0.015)

    # Beveled Breaker Cabinet & Manifest Desk
    add_ue_console_housing("BreakerCab", -6.2, 3.10, 1.05, 1.65, 0.56, 2.10, m_steel, m_steel, deck)
    add_ue_console_housing("ManifestDesk", -2.5, 2.55, 0.48, 1.25, 0.80, 0.96, m_steel, m_steel, deck)
    # 4: M4AmberDiffuser
    add_ue_box("LiftLightBar", -5.0, 0.0, 3.74, 4.4, 0.36, 0.08, m_diff_amber, deck)

    # --- ROOM 2: VOICE ARCHIVE VAULT ---
    # 5: ArchiveFloor, 6: ArchiveWall
    add_ue_box("ArchFl", 3.0, 0.0, -0.10, 8.0, 6.8, 0.20, m_arch_floor, deck)
    add_ue_box("ArchCeil", 3.0, 0.0, 3.50, 8.0, 7.0, 0.20, m_arch_wall, deck)
    add_ue_box("ArchWall_N", 3.0, 3.50, 1.70, 8.0, 0.20, 3.6, m_arch_wall, deck)
    add_ue_box("ArchWall_S", 3.0, -3.50, 1.70, 8.0, 0.20, 3.6, m_arch_wall, deck)
    add_ue_box("ArchAnt_N", 7.0, 2.07, 1.70, 0.26, 2.86, 3.6, m_arch_wall, deck)
    add_ue_box("ArchAnt_S", 7.0, -2.07, 1.70, 0.26, 2.86, 3.6, m_arch_wall, deck)
    add_ue_box("ArchAnt_Top", 7.0, 0.0, 2.92, 0.26, 1.32, 1.16, m_arch_wall, deck)
    # 7: TapeRackDark, 8: M4Copper
    for rx in (0.3, 1.2, 4.8, 5.7):
        add_ue_box(f"TapeRack_{rx}", rx, 2.95, 1.35, 0.72, 0.62, 2.70, m_rack, deck, bevel=0.016, segs=2)
        add_ue_box(f"TapeRackCap_{rx}", rx, 2.95, 2.72, 0.76, 0.66, 0.06, m_steel, deck, bevel=0.008)
        for sy in (0.6, 1.2, 1.8, 2.3):
            add_ue_box(f"ReelShelf_{rx}_{sy}", rx, 2.66, sy - 0.09, 0.64, 0.14, 0.025, m_steel, deck, bevel=0.004)
            add_ue_box(f"ReelRow_{rx}_{sy}", rx, 2.62, sy, 0.56, 0.08, 0.14, m_copper, deck, bevel=0.008)
    add_ue_console_housing("ReaderDesk", 3.0, 2.90, 0.52, 1.80, 0.72, 1.04, m_steel, m_rack, deck)
    add_ue_console_housing("SpoolDesk", 1.2, -2.45, 0.48, 1.35, 0.85, 0.96, m_steel, m_rack, deck)
    add_ue_console_housing("ReelDesk", 4.8, -2.45, 0.48, 1.35, 0.85, 0.96, m_steel, m_rack, deck)
    # 9: M4CyanDiffuser
    add_ue_box("ArchLightBar", 3.0, 0.0, 3.36, 4.6, 0.36, 0.08, m_diff_cyan, deck)

    # --- ROOM 3: 270-DEGREE ANTENNA GALLERY ---
    # 10: AntennaDeck
    add_ue_box("AntFl", 11.1, 0.0, -0.10, 8.2, 7.6, 0.20, m_ant_floor, deck)
    add_ue_box("AntCeil", 11.1, 0.0, 3.70, 8.2, 7.8, 0.20, m_lift_wall, deck)
    add_ue_box("AntN_DoorFrameW", 7.28, 3.80, 1.80, 0.56, 0.26, 3.60, m_lift_wall, deck)
    add_ue_box("AntN_DoorFrameE", 9.02, 3.80, 1.80, 0.36, 0.26, 3.60, m_lift_wall, deck)
    add_ue_box("AntN_DoorTop", 8.20, 3.80, 2.97, 1.32, 0.26, 1.26, m_lift_wall, deck)
    add_ue_box("AntN_DoorBack", 8.20, 3.94, 1.25, 1.52, 0.06, 2.50, m_lift_wall, deck)
    add_ue_box("AntN_Low", 12.20, 3.80, 0.36, 6.00, 0.22, 0.72, m_lift_wall, deck, bevel=0.015)
    add_ue_box("AntN_High", 12.20, 3.80, 3.35, 6.00, 0.22, 0.50, m_lift_wall, deck, bevel=0.015)
    add_ue_box("AntS_Low", 11.10, -3.80, 0.36, 8.20, 0.22, 0.72, m_lift_wall, deck, bevel=0.015)
    add_ue_box("AntS_High", 11.10, -3.80, 3.35, 8.20, 0.22, 0.50, m_lift_wall, deck, bevel=0.015)
    add_ue_box("AntE_Low", 15.20, 0.0, 0.36, 0.22, 7.80, 0.72, m_lift_wall, deck, bevel=0.015)
    add_ue_box("AntE_High", 15.20, 0.0, 3.35, 0.22, 7.80, 0.50, m_lift_wall, deck, bevel=0.015)
    for mx in (9.2, 11.6, 14.0, 15.18):
        add_ue_box(f"AntMullN_{mx}", mx, 3.74, 1.80, 0.16, 0.18, 3.60, m_steel, deck, bevel=0.018)
        add_ue_box(f"AntMullS_{mx}", mx, -3.74, 1.80, 0.16, 0.18, 3.60, m_steel, deck, bevel=0.018)
    for my in (-1.6, 1.6):
        add_ue_box(f"AntMullE_{my}", 15.18, my, 1.80, 0.18, 0.16, 3.60, m_steel, deck, bevel=0.018)
    # Cylindrical tubular gallery safety handrails + stanchions
    add_ue_cyl("AntRailS", 11.1, -3.35, 0.98, 0.024, 7.6, m_steel, deck, segs=16, axis="X")
    add_ue_cyl("AntRailN", 12.1, 3.35, 0.98, 0.024, 5.8, m_steel, deck, segs=16, axis="X")
    add_ue_cyl("AntRailE", 14.75, 0.0, 0.98, 0.024, 6.8, m_steel, deck, segs=16, axis="Y")
    for rx in (8.0, 10.4, 12.8, 14.75):
        add_ue_cyl(f"AntPostS_{rx}", rx, -3.35, 0.49, 0.024, 0.98, m_steel, deck, segs=12, axis="Z")
    for rx in (9.6, 12.2, 14.75):
        add_ue_cyl(f"AntPostN_{rx}", rx, 3.35, 0.49, 0.024, 0.98, m_steel, deck, segs=12, axis="Z")
    for ry in (-1.6, 0.0, 1.6):
        add_ue_cyl(f"AntPostE_{ry}", 14.75, ry, 0.49, 0.024, 0.98, m_steel, deck, segs=12, axis="Z")

    # Beveled industrial console enclosures in Antenna 270
    add_ue_console_housing("RadarHelm", 10.4, 0.0, 0.54, 0.86, 1.40, 1.08, m_steel, m_rack, deck)
    add_ue_console_housing("DishDesk", 13.0, 2.35, 0.52, 1.40, 0.72, 1.04, m_steel, m_rack, deck)
    add_ue_console_housing("BeaconDesk", 13.0, -2.35, 0.52, 1.40, 0.72, 1.04, m_steel, m_rack, deck)
    add_ue_box("AntRingLight", 11.2, 0.0, 3.55, 5.2, 0.36, 0.08, m_diff_cyan, deck)

    export_fbx(deck, "SM_M4_Deck.fbx")


# ==============================================================================
# 5. M2 ACT 1 DECK (SM_Act1_Deck.fbx)
#    Exact coordinates & exact 11 material slot order matching export_m2_act1.py!
#    Slots: [Act1Deck, Act1Bulkhead, Act1Steel, Act1Diffuser, Act1Console,
#            CableMedicalGreen, CableRelayAmber, QuartersWall, QuartersDiffuser,
#            QuartersBunk, QuartersBlanket]
# ==============================================================================
def build_act1_deck():
    clear_scene()
    deck = []
    m_deck = make_mat("Act1Deck", (0.055, 0.075, 0.082, 1), 0.72, 0.58)
    m_wall = make_mat("Act1Bulkhead", (0.14, 0.18, 0.19, 1), 0.70, 0.45)
    m_warm_wall = make_mat("QuartersWall", (0.20, 0.21, 0.19, 1), 0.76, 0.20)
    m_steel = make_mat("Act1Steel", (0.28, 0.33, 0.34, 1), 0.38, 0.80)
    m_diffuser = make_mat("Act1Diffuser", (0.48, 0.72, 0.74, 1), 0.35, 0.0)
    m_warm_diff = make_mat("QuartersDiffuser", (0.95, 0.78, 0.52, 1), 0.35, 0.0)
    m_cable_med = make_mat("CableMedicalGreen", (0.12, 0.68, 0.48, 1), 0.35, 0.15)
    m_cable_rel = make_mat("CableRelayAmber", (0.86, 0.48, 0.12, 1), 0.35, 0.15)
    m_bunk = make_mat("QuartersBunk", (0.24, 0.28, 0.30, 1), 0.80, 0.10)
    m_blanket = make_mat("QuartersBlanket", (0.34, 0.42, 0.44, 1), 0.88, 0.0)
    m_console = make_mat("Act1Console", (0.11, 0.15, 0.16, 1), 0.48, 0.62)

    # --- DOCK ---
    # 0: Act1Deck, 1: Act1Bulkhead
    add_ue_box("DockFloor", -7.5, 0.0, -0.06, 6.2, 5.2, 0.12, m_deck, deck)
    add_ue_box("DockCeiling", -7.5, 0.0, 3.36, 6.2, 5.2, 0.12, m_wall, deck)
    add_ue_box("DockNorthWall", -7.5, 2.66, 1.65, 6.2, 0.14, 3.3, m_wall, deck)
    add_ue_box("DockSouthWall", -7.5, -2.66, 1.65, 6.2, 0.14, 3.3, m_wall, deck)
    add_ue_box("DockWestSill", -10.66, 0.0, 0.52, 0.14, 5.3, 1.04, m_wall, deck)
    add_ue_box("DockWestLintel", -10.66, 0.0, 2.95, 0.14, 5.3, 0.72, m_wall, deck)
    # 2: Act1Steel
    for y in (-2.5, -1.2, 1.2, 2.5):
        add_ue_box(f"DockWestMullion_{y}", -10.64, y, 1.80, 0.14, 0.12, 1.62, m_steel, deck, bevel=0.014)
    add_ue_box("DockPartNorth", -4.40, 2.645, 1.80, 0.26, 4.01, 3.60, m_wall, deck)
    add_ue_box("DockPartSouth", -4.40, -2.225, 1.80, 0.26, 3.17, 3.60, m_wall, deck)
    add_ue_box("DockPartHeader", -4.40, 0.0, 2.97, 0.26, 1.32, 1.26, m_wall, deck)
    for x in (-9.6, -8.0, -6.4, -5.0):
        add_ue_box(f"DockRibN_{x}", x, 2.55, 1.65, 0.12, 0.12, 3.3, m_steel, deck, bevel=0.014)
        add_ue_box(f"DockRibS_{x}", x, -2.55, 1.65, 0.12, 0.12, 3.3, m_steel, deck, bevel=0.014)
    add_ue_box("DockDadoN", -7.5, 2.56, 1.15, 5.8, 0.06, 0.09, m_steel, deck, bevel=0.008)
    add_ue_box("DockDadoS", -7.5, -2.56, 1.15, 5.8, 0.06, 0.09, m_steel, deck, bevel=0.008)
    # 3: Act1Diffuser
    add_ue_box("DockLight1", -7.5, 0.0, 3.26, 3.2, 0.14, 0.04, m_diffuser, deck)
    # 4: Act1Console — Upgraded beveled Dock consoles & detailed louvered industrial Dock Locker!
    add_ue_console_housing("DockBuoyBench", -6.4, -2.15, 0.48, 1.5, 0.75, 0.96, m_console, m_steel, deck)
    add_ue_console_housing("DockCellPedestal", -6.4, 2.10, 0.52, 1.1, 0.68, 1.04, m_console, m_steel, deck)
    add_ue_locker_cabinet("DockLocker", -8.2, 2.32, 1.02, 0.90, 0.48, 2.04, -1.0, m_console, m_steel, deck)

    # --- COMMONS ---
    add_ue_box("CommonsFloor", 0.0, 0.4, -0.06, 8.8, 8.4, 0.12, m_deck, deck)
    add_ue_box("CommonsCeiling", 0.0, 0.4, 3.66, 8.8, 8.4, 0.12, m_wall, deck)
    add_ue_box("CommonsEastWall", 4.46, 0.4, 1.80, 0.14, 8.5, 3.60, m_wall, deck)
    for ey in (-3.0, -0.2, 0.6, 3.4):
        add_ue_box(f"CommonsEastRib_{ey}", 4.34, ey, 1.80, 0.12, 0.16, 3.60, m_steel, deck, bevel=0.015)
    add_ue_box("CommonsSouthSill", 0.0, -3.86, 0.46, 8.9, 0.16, 0.92, m_wall, deck, bevel=0.015)
    add_ue_box("CommonsSouthLintel", 0.0, -3.86, 3.22, 8.9, 0.16, 0.82, m_wall, deck, bevel=0.015)
    for x in (-4.3, -2.2, 0.0, 2.2, 4.3):
        add_ue_box(f"CommonsMullion_{x}", x, -3.84, 1.86, 0.14, 0.18, 1.94, m_steel, deck, bevel=0.015)
    add_ue_box("CommonsNorthW", -2.60, 4.60, 1.80, 3.60, 0.18, 3.60, m_wall, deck)
    add_ue_box("CommonsNorthE", 2.60, 4.60, 1.80, 3.60, 0.18, 3.60, m_wall, deck)
    add_ue_box("CommonsNorthHdr", 0.0, 4.60, 2.99, 1.70, 0.18, 1.22, m_wall, deck)
    for x in (-2.1, 2.1):
        add_ue_box(f"CommonsRail_{x}", x, 0.4, 3.55, 0.24, 6.2, 0.06, m_steel, deck, bevel=0.010)
        add_ue_box(f"CommonsLight_{x}", x, 0.4, 3.51, 0.10, 5.8, 0.02, m_diffuser, deck)
    add_ue_console_housing("CommonsRadioDesk", 0.0, -3.30, 0.48, 1.65, 0.68, 0.96, m_console, m_steel, deck)
    add_ue_box("CommonsRadioHead", 0.0, -3.45, 1.14, 1.10, 0.30, 0.36, m_steel, deck, bevel=0.018, segs=2)
    add_ue_console_housing("DistributorBase", 1.75, 0.20, 0.68, 0.90, 1.20, 1.36, m_console, m_steel, deck)

    # 5: CableMedicalGreen, 6: CableRelayAmber — Smooth tubular paired power cables + clamping collars!
    add_ue_cyl("CableMedA1", 1.72, -0.95, 0.024, 0.024, 1.25, m_cable_med, deck, segs=12, axis="Y")
    add_ue_cyl("CableMedA2", 1.78, -0.95, 0.024, 0.024, 1.25, m_cable_med, deck, segs=12, axis="Y")
    add_ue_cyl("CableMedB1", 3.04, -1.52, 0.024, 0.024, 2.66, m_cable_med, deck, segs=12, axis="X")
    add_ue_cyl("CableMedB2", 3.04, -1.58, 0.024, 0.024, 2.66, m_cable_med, deck, segs=12, axis="X")
    add_ue_cyl("CableRelA1", 1.72, 1.38, 0.024, 0.024, 1.25, m_cable_rel, deck, segs=12, axis="Y")
    add_ue_cyl("CableRelA2", 1.78, 1.38, 0.024, 0.024, 1.25, m_cable_rel, deck, segs=12, axis="Y")
    add_ue_cyl("CableRelB1", 3.04, 1.92, 0.024, 0.024, 2.66, m_cable_rel, deck, segs=12, axis="X")
    add_ue_cyl("CableRelB2", 3.04, 1.98, 0.024, 0.024, 2.66, m_cable_rel, deck, segs=12, axis="X")
    for cx_c in (2.2, 3.0, 3.8):
        add_ue_box(f"ClampMed_{cx_c}", cx_c, -1.55, 0.026, 0.08, 0.14, 0.052, m_steel, deck, bevel=0.006)
        add_ue_box(f"ClampRel_{cx_c}", cx_c, 1.95, 0.026, 0.08, 0.14, 0.052, m_steel, deck, bevel=0.006)
    for x in range(-4, 5):
        add_ue_box(f"DeckSeam_{x}", float(x), 0.4, 0.002, 0.015, 8.2, 0.004, m_steel, deck)

    # --- QUARTERS ---
    # 7: QuartersWall, 8: QuartersDiffuser, 9: QuartersBunk, 10: QuartersBlanket
    add_ue_box("QuartersFloor", 0.0, 7.4, -0.06, 6.0, 5.6, 0.12, m_deck, deck)
    add_ue_box("QuartersCeiling", 0.0, 7.4, 3.26, 6.0, 5.6, 0.12, m_warm_wall, deck)
    add_ue_box("QuartersNorthWall", 0.0, 10.26, 1.60, 6.1, 0.14, 3.2, m_warm_wall, deck)
    add_ue_box("QuartersWestWall", -3.06, 7.4, 1.60, 0.14, 5.7, 3.2, m_warm_wall, deck)
    add_ue_box("QuartersEastWall", 3.06, 7.4, 1.60, 0.14, 5.7, 3.2, m_warm_wall, deck)
    add_ue_box("QuartersWarmLight", 0.0, 7.4, 3.16, 2.4, 0.14, 0.04, m_warm_diff, deck)
    # Beveled crew bunk + contoured mattress + beveled nightstand + detailed tool locker
    add_ue_box("BunkFrame", 2.25, 6.8, 0.34, 1.25, 2.10, 0.68, m_bunk, deck, bevel=0.018, segs=2)
    add_ue_box("BunkMattress", 2.25, 6.8, 0.74, 1.15, 2.00, 0.18, m_blanket, deck, bevel=0.045, segs=3)
    add_ue_box("BunkPillow", 2.25, 7.55, 0.87, 0.82, 0.36, 0.12, m_blanket, deck, bevel=0.04, segs=2)
    add_ue_console_housing("Nightstand", 2.35, 8.35, 0.38, 0.62, 0.62, 0.76, m_console, m_steel, deck)
    add_ue_box("TapeDeckBody", 2.35, 8.35, 0.86, 0.38, 0.28, 0.20, m_steel, deck, bevel=0.012, segs=2)
    add_ue_console_housing("QuartersDesk", -2.20, 6.20, 0.40, 0.85, 1.50, 0.80, m_console, m_steel, deck)
    add_ue_locker_cabinet("ToolCabinet", -1.65, 9.75, 1.02, 1.20, 0.56, 2.04, -1.0, m_console, m_steel, deck)

    export_fbx(deck, "SM_Act1_Deck.fbx")


# ==============================================================================
# 6. HEAVY INDUSTRIAL UPPER VENT ACCESS HATCH & LADDER (SM_V20_VentHatch.fbx)
#    Exact 3 material slots: [V20_DarkSteel, V20_HazardAmber, V20_HatchGlow]
# ==============================================================================
def build_vent_hatch():
    clear_scene()
    m_steel = make_mat("V20_DarkSteel", (0.18, 0.22, 0.25, 1.0), 0.45, 0.80)
    m_warn = make_mat("V20_HazardAmber", (0.76, 0.50, 0.10, 1.0), 0.46, 0.35)
    m_glow = make_mat("V20_HatchGlow", (0.98, 0.42, 0.14, 1.0), 0.20, 0.0)
    objs = []

    # Heavy cylindrical wall-mounted steel ladder rails + wall standoff brackets + floor flanges
    for sx in (-0.24, 0.24):
        add_cyl_raw(f"Ladder_Rail_{sx}", (sx, 0.0, 1.15), 0.022, 2.30, m_steel, objs, segs=14, axis="Z")
        add_box_raw(f"Ladder_Base_{sx}", (sx, 0.0, 0.015), (0.09, 0.09, 0.03), m_steel, objs, bevel=0.005)
        for bz in (0.45, 1.15, 1.85):
            add_box_raw(f"Ladder_Standoff_{sx}_{bz}", (sx, 0.055, bz), (0.045, 0.11, 0.045), m_steel, objs, bevel=0.005)
    # 7 ribbed cylindrical safety rungs
    for r in range(7):
        add_cyl_raw(f"Ladder_Rung_{r}", (0.0, 0.0, 0.28 + r * 0.30), 0.015, 0.48, m_warn, objs, segs=12, axis="X")

    # 4-sided beveled outer perimeter hazard frame (replaces solid flat yellow cube!)
    add_box_raw("Hatch_FrameT", (0.0, -0.05, 2.75), (0.98, 0.16, 0.085), m_warn, objs, bevel=0.010, segs=2)
    add_box_raw("Hatch_FrameB", (0.0, -0.05, 2.01), (0.98, 0.16, 0.085), m_warn, objs, bevel=0.010, segs=2)
    add_box_raw("Hatch_FrameL", (-0.45, -0.05, 2.38), (0.085, 0.16, 0.78), m_warn, objs, bevel=0.010, segs=2)
    add_box_raw("Hatch_FrameR", (0.45, -0.05, 2.38), (0.085, 0.16, 0.78), m_warn, objs, bevel=0.010, segs=2)

    # Recessed heavy dark-steel armored duct hatch door visible cleanly on BOTH sides (-Y and +Y)!
    add_box_raw("Hatch_DoorCore", (0.0, -0.05, 2.38), (0.82, 0.085, 0.66), m_steel, objs, bevel=0.012, segs=2)
    for side in (-1.0, 1.0):
        fy = -0.05 + side * 0.052
        # Recessed armored ventilation louver grille (5 angled steel slats)
        for k in range(5):
            lz = 2.18 + k * 0.088
            add_box_raw(f"Hatch_Louver_{side:.0f}_{k}", (-0.06, fy, lz), (0.50, 0.018, 0.024), m_steel, objs, bevel=0.003, rot_deg=(side * 25.0, 0, 0))
        # Heavy right-side latch handle & bolted hinge barrels
        add_box_raw(f"Hatch_LatchPlate_{side:.0f}", (0.29, fy, 2.38), (0.09, 0.016, 0.24), m_steel, objs, bevel=0.004)
        add_cyl_raw(f"Hatch_Handle_{side:.0f}", (0.29, fy + side * 0.032, 2.38), 0.012, 0.16, m_warn, objs, segs=10, axis="Z")
        for hz in (2.20, 2.56):
            add_cyl_raw(f"Hatch_Hinge_{side:.0f}_{hz}", (-0.38, fy, hz), 0.014, 0.085, m_steel, objs, segs=10, axis="Z")
        for bx in (-0.45, 0.0, 0.45):
            add_cyl_raw(f"Hatch_BoltT_{side:.0f}_{bx}", (bx, -0.05 + side * 0.084, 2.75), 0.011, 0.014, m_steel, objs, segs=6, axis="Y")
            add_cyl_raw(f"Hatch_BoltB_{side:.0f}_{bx}", (bx, -0.05 + side * 0.084, 2.01), 0.011, 0.014, m_steel, objs, segs=6, axis="Y")

    # Armored beacon housing + recessed amber status beacon above hatch
    add_box_raw("Hatch_BeaconHood", (0.0, -0.05, 2.86), (0.46, 0.14, 0.095), m_steel, objs, bevel=0.008)
    add_box_raw("Hatch_BeaconF", (0.0, -0.122, 2.86), (0.36, 0.016, 0.048), m_glow, objs, bevel=0.004)
    add_box_raw("Hatch_BeaconB", (0.0, +0.022, 2.86), (0.36, 0.016, 0.048), m_glow, objs, bevel=0.004)

    export_fbx(objs, "SM_V20_VentHatch.fbx")


if __name__ == "__main__":
    build_bulkhead_door()
    build_cabinet_frame()
    build_m3_deck()
    build_m4_deck()
    build_act1_deck()
    build_vent_hatch()
    print("V234_PHOTOREAL_MESHES_OK")
