"""Blender 4.x headless builder for AFTERTONE v2.0 3D interactive meshes:
  1. SM_V20_RedValveWheel.fbx     - 42 cm 6-spoke crimson cast-iron industrial handwheel + brass stem (rotates cleanly around local Y)
  2. SM_V20_SteamPlume.fbx        - Layered billowing pressurized steam cone for leaking valves & periodic vent hazards
  3. SM_V20_VentTunnel.fbx        - 680 x 180 x 145 cm corrugated gunmetal Upper Maintenance Vent Tunnel with structural ribs, grate, overhead pipes & cage lamp fixtures
  4. SM_V20_VentHatch.fbx         - Heavy yellow/black hazard maintenance access hatch + steel climbing ladder rungs
  5. SM_V20_LowPedestalConsole.fbx - Sleek waist-high (102 cm) angled orbital guidance pedestal desk (zero 270° window obstruction!)
  6. SM_V20_PlaqueBoard.fbx       - 120 x 70 cm brushed-steel framed diegetic engineering reference plaque (UV mapped 0..1 on front face)
All exported with axis_forward='-Y', axis_up='Z' for 1:1 UE KEEP_XYZ_AXES alignment.
"""
from pathlib import Path
import math
from pathlib import Path
import bpy
import bmesh

OUT = (Path(__file__).resolve().parent.parent / "RawAssets/V20/Meshes")
OUT.mkdir(parents=True, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(name, rgba):
    m = bpy.data.materials.new(name=name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
    return m


def add_box(name, cx, cy, cz, sx, sy, sz, mat, objs, rot_deg=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx, cy, cz))
    o = bpy.context.active_object
    o.name = name
    o.scale = (sx, sy, sz)
    o.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    o.data.materials.append(mat)
    objs.append(o)
    return o


def add_cyl(name, cx, cy, cz, r, h, mat, objs, axis="Z", segs=24):
    bpy.ops.mesh.primitive_cylinder_add(vertices=segs, radius=r, depth=h, location=(cx, cy, cz))
    o = bpy.context.active_object
    o.name = name
    if axis == "X":
        o.rotation_euler = (0.0, math.pi / 2.0, 0.0)
    elif axis == "Y":
        o.rotation_euler = (math.pi / 2.0, 0.0, 0.0)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    o.data.materials.append(mat)
    objs.append(o)
    return o


def add_torus(name, cx, cy, cz, maj_r, min_r, mat, objs, axis="Y", maj_seg=32, min_seg=14):
    bpy.ops.mesh.primitive_torus_add(
        major_segments=maj_seg, minor_segments=min_seg,
        major_radius=maj_r, minor_radius=min_r,
        location=(cx, cy, cz),
    )
    o = bpy.context.active_object
    o.name = name
    if axis == "Y":
        o.rotation_euler = (math.pi / 2.0, 0.0, 0.0)
    elif axis == "X":
        o.rotation_euler = (0.0, math.pi / 2.0, 0.0)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    o.data.materials.append(mat)
    objs.append(o)
    return o


def export_objs(objs, path):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.fbx(
        filepath=str(path),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
    )
    print(f"Exported {path.name} ({len(objs)} parts)")


def build_red_valve_wheel():
    clear_scene()
    m_red = make_mat("V20_ValveRed", (0.76, 0.10, 0.08, 1.0))
    m_brass = make_mat("V20_Brass", (0.78, 0.58, 0.22, 1.0))
    m_steel = make_mat("V20_DarkSteel", (0.18, 0.22, 0.25, 1.0))
    objs = []
    # Wheel lies in X-Z plane, rotates cleanly around local Y spindle!
    add_torus("Rim", 0.0, 0.0, 0.0, 0.21, 0.022, m_red, objs, axis="Y")
    add_cyl("Hub", 0.0, 0.0, 0.0, 0.048, 0.055, m_red, objs, axis="Y", segs=20)
    add_cyl("Stem", 0.0, -0.075, 0.0, 0.022, 0.14, m_brass, objs, axis="Y", segs=16)
    add_cyl("CapNut", 0.0, 0.036, 0.0, 0.026, 0.024, m_brass, objs, axis="Y", segs=6)
    add_cyl("Flange", 0.0, -0.145, 0.0, 0.095, 0.028, m_steel, objs, axis="Y", segs=20)
    for i in range(6):
        ang = i * (2.0 * math.pi / 6.0)
        cx = math.cos(ang) * 0.115
        cz = math.sin(ang) * 0.115
        add_box(f"Spoke_{i}", cx, 0.0, cz, 0.19, 0.020, 0.022, m_red, objs, rot_deg=(0, -math.degrees(ang), 0))
    export_objs(objs, OUT / "SM_V20_RedValveWheel.fbx")


def build_steam_plume():
    clear_scene()
    m_steam = make_mat("V20_SteamGlow", (0.88, 0.94, 0.98, 1.0))
    objs = []
    # Layered translucent billowing jet along +Y (length ~1.4m, widens gracefully)
    specs = [
        (0.0, 0.20, 0.0, 0.05, 0.14, 0.36),
        (0.02, 0.52, 0.03, 0.11, 0.24, 0.42),
        (-0.03, 0.88, 0.07, 0.18, 0.34, 0.48),
        (0.02, 1.25, 0.12, 0.24, 0.42, 0.50),
    ]
    for idx, (x, y, z, r1, r2, h) in enumerate(specs):
        bpy.ops.mesh.primitive_cone_add(vertices=18, radius1=r1, radius2=r2, depth=h, location=(x, y, z))
        o = bpy.context.active_object
        o.name = f"Plume_{idx}"
        o.rotation_euler = (-math.pi / 2.0, 0.0, 0.0)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        o.data.materials.append(m_steam)
        objs.append(o)
    export_objs(objs, OUT / "SM_V20_SteamPlume.fbx")


def build_vent_tunnel():
    """680 cm long x 180 cm wide x 145 cm high corrugated industrial overhead maintenance tunnel.
    Local origin at center of floor: X in [-3.4, +3.4] m, Y in [-0.90, +0.90] m, Z in [0.0, 1.45] m.
    """
    clear_scene()
    m_wall = make_mat("V20_VentWall", (0.14, 0.17, 0.19, 1.0))
    m_rib = make_mat("V20_VentRib", (0.24, 0.28, 0.31, 1.0))
    m_floor = make_mat("V20_VentGrate", (0.10, 0.12, 0.14, 1.0))
    m_warn = make_mat("V20_HazardAmber", (0.86, 0.56, 0.10, 1.0))
    m_pipe = make_mat("V20_PipeRust", (0.42, 0.24, 0.16, 1.0))
    m_lamp = make_mat("V20_VentLampGlow", (1.0, 0.32, 0.14, 1.0))
    objs = []

    L = 6.80
    W = 1.80
    H = 1.45
    t = 0.08

    # Solid walkable floor, ceiling, north/south walls, west/east end caps
    add_box("Floor", 0.0, 0.0, -t / 2.0, L + 0.2, W + 0.2, t, m_floor, objs)
    add_box("Ceiling", 0.0, 0.0, H + t / 2.0, L + 0.2, W + 0.2, t, m_wall, objs)
    add_box("WallN", 0.0, W / 2.0 + t / 2.0, H / 2.0, L + 0.2, t, H + 0.2, m_wall, objs)
    add_box("WallS", 0.0, -W / 2.0 - t / 2.0, H / 2.0, L + 0.2, t, H + 0.2, m_wall, objs)
    add_box("CapW", -L / 2.0 - t / 2.0, 0.0, H / 2.0, t, W + 0.2, H + 0.2, m_wall, objs)
    add_box("CapE", L / 2.0 + t / 2.0, 0.0, H / 2.0, t, W + 0.2, H + 0.2, m_wall, objs)

    # Structural bulkhead I-beam ribs every 85 cm along tunnel
    for i in range(9):
        rx = -3.0 + i * 0.75
        add_box(f"RibN_{i}", rx, W / 2.0 - 0.04, H / 2.0, 0.09, 0.08, H, m_rib, objs)
        add_box(f"RibS_{i}", rx, -W / 2.0 + 0.04, H / 2.0, 0.09, 0.08, H, m_rib, objs)
        add_box(f"RibT_{i}", rx, 0.0, H - 0.04, 0.09, W, 0.08, m_rib, objs)

    # Overhead steam/conduit pipes along upper corners
    for sy in (-0.74, 0.74):
        add_cyl(f"OverheadPipe_{sy}", 0.0, sy, H - 0.16, 0.055, L - 0.2, m_pipe, objs, axis="X", segs=16)

    # Perforated acoustic grate frame in center floor (listening down to Liang Qiu in well!)
    add_box("CenterGrateRim", -0.2, 0.0, 0.012, 1.0, 0.90, 0.024, m_warn, objs)
    for k in range(7):
        add_box(f"GrateBar_{k}", -0.62 + k * 0.14, 0.0, 0.024, 0.035, 0.82, 0.018, m_rib, objs)

    # Hazard curb rails along left/right floor edge + 4 glowing red-amber ceiling bulkhead lamps
    add_box("CurbN", 0.0, W / 2.0 - 0.05, 0.04, L - 0.2, 0.08, 0.08, m_warn, objs)
    add_box("CurbS", 0.0, -W / 2.0 + 0.05, 0.04, L - 0.2, 0.08, 0.08, m_warn, objs)
    for idx, lx in enumerate((-2.4, -0.8, 0.8, 2.4)):
        add_box(f"LampHousing_{idx}", lx, 0.0, H - 0.06, 0.34, 0.16, 0.06, m_rib, objs)
        add_box(f"LampGlow_{idx}", lx, 0.0, H - 0.10, 0.28, 0.10, 0.03, m_lamp, objs)

    # Two nozzle manifolds on North wall where periodic steam jets burst across tunnel!
    for idx, nx in enumerate((-1.0, 1.0)):
        add_cyl(f"JetNozzle_{idx}", nx, W / 2.0 - 0.10, 0.72, 0.08, 0.20, m_warn, objs, axis="Y", segs=16)

    export_objs(objs, OUT / "SM_V20_VentTunnel.fbx")


def build_vent_hatch():
    clear_scene()
    m_steel = make_mat("V20_DarkSteel", (0.18, 0.22, 0.25, 1.0))
    m_warn = make_mat("V20_HazardAmber", (0.88, 0.62, 0.12, 1.0))
    m_glow = make_mat("V20_HatchGlow", (0.98, 0.42, 0.14, 1.0))
    objs = []
    # Vertical steel ladder (Z = 0..2.2m) + overhead yellow-striped vent hatch door frame!
    for sx in (-0.24, 0.24):
        add_cyl(f"Rail_{sx}", sx, 0.0, 1.15, 0.022, 2.30, m_steel, objs, axis="Z", segs=12)
    for r in range(7):
        add_cyl(f"Rung_{r}", 0.0, 0.0, 0.28 + r * 0.30, 0.016, 0.48, m_warn, objs, axis="X", segs=12)
    add_box("HatchFrame", 0.0, -0.06, 2.38, 0.96, 0.16, 0.78, m_warn, objs)
    add_box("HatchDoor", 0.0, -0.10, 2.38, 0.80, 0.08, 0.62, m_steel, objs)
    add_box("HatchBeacon", 0.0, -0.16, 2.84, 0.42, 0.08, 0.09, m_glow, objs)
    export_objs(objs, OUT / "SM_V20_VentHatch.fbx")


def build_low_pedestal_console():
    """Sleek waist-high (102 cm max Z!) angled orbital guidance & RF console for unobstructed 270° window!"""
    clear_scene()
    m_body = make_mat("V20_ConsoleBody", (0.12, 0.15, 0.18, 1.0))
    m_trim = make_mat("V20_ConsoleTrim", (0.30, 0.36, 0.40, 1.0))
    m_screen = make_mat("V20_ConsoleHolo", (0.18, 0.82, 0.92, 1.0))
    m_amber = make_mat("V20_ConsoleAmber", (0.95, 0.68, 0.20, 1.0))
    objs = []
    # Base plinth + tapered waist pedestal + slanted 35-degree glass-top instrumentation desk (max Z = 1.02m!)
    add_box("Base", 0.0, 0.0, 0.06, 0.76, 1.24, 0.12, m_body, objs)
    add_box("Column", 0.0, 0.0, 0.48, 0.48, 1.04, 0.74, m_body, objs)
    add_box("DeskTop", 0.04, 0.0, 0.90, 0.68, 1.28, 0.10, m_trim, objs, rot_deg=(0, 24, 0))
    add_box("GlassDisplay", 0.06, 0.0, 0.96, 0.52, 1.06, 0.03, m_screen, objs, rot_deg=(0, 24, 0))
    # Tactile thruster/frequency knobs along lower front lip
    for i in range(4):
        add_cyl(f"Knob_{i}", -0.22, -0.36 + i * 0.24, 0.84, 0.032, 0.05, m_amber, objs, axis="Z", segs=16)
    export_objs(objs, OUT / "SM_V20_LowPedestalConsole.fbx")


def build_plaque_board():
    """120 x 70 cm wall-mounted brushed steel reference plaque with clean 0..1 planar UVs on front face (-Y)."""
    clear_scene()
    m_frame = make_mat("V20_PlaqueFrame", (0.18, 0.22, 0.25, 1.0))
    m_face = make_mat("V20_PlaqueFace", (0.85, 0.85, 0.85, 1.0))
    objs = []
    add_box("Frame", 0.0, 0.02, 0.0, 1.26, 0.04, 0.74, m_frame, objs)

    # Custom UV-mapped quad facing -Y (so X goes right->left or left->right cleanly)
    mesh = bpy.data.meshes.new("PlaqueQuad")
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    w, h = 0.60, 0.345
    v0 = bm.verts.new((-w, -0.004, -h))
    v1 = bm.verts.new((w, -0.004, -h))
    v2 = bm.verts.new((w, -0.004, h))
    v3 = bm.verts.new((-w, -0.004, h))
    f = bm.faces.new((v0, v1, v2, v3))
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for loop, uv in zip(f.loops, uvs):
        loop[uv_layer].uv = uv
    bm.to_mesh(mesh)
    bm.free()
    o = bpy.data.objects.new("PlaqueFace", mesh)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(m_face)
    objs.append(o)
    export_objs(objs, OUT / "SM_V20_PlaqueBoard.fbx")


if __name__ == "__main__":
    build_red_valve_wheel()
    build_steam_plume()
    build_vent_tunnel()
    build_vent_hatch()
    build_low_pedestal_console()
    build_plaque_board()
    print("ALL V2.0 PROPS EXPORTED CLEANLY!")
