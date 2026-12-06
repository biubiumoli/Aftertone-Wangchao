"""Generate clean beveled centimeter-scale FBX props for M1.5 Clinic interactivity.

Run via: ./Scripts/blender_local.sh --python Scripts/export_m15_props.py
"""
import math
from pathlib import Path
import bpy
import bmesh
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "RawAssets/Props"
OUT.mkdir(parents=True, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0


def make_mat(name, rgba, rough=0.5, metal=0.0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = rgba
    m.roughness = rough
    m.metallic = metal
    return m


def add_uv_plane_box(name, w, d, h, mat_front, mat_back=None, mat_side=None, origin=(0, 0, 0)):
    """Create a beveled card/clipboard box with clean 0..1 UVs on +Z (front/top) and -Z (back)."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(w, d, h), verts=bm.verts)
    bmesh.ops.translate(bm, vec=origin, verts=bm.verts)

    uv_layer = bm.loops.layers.uv.new("SurfaceUV")
    bm.faces.ensure_lookup_table()
    # Assign material indices: 0=side, 1=front(+Z), 2=back(-Z)
    for f in bm.faces:
        n = f.normal
        if n.z > 0.7:
            f.material_index = 1
            for lp in f.loops:
                v = lp.vert.co
                u = (v.x - origin[0]) / w + 0.5
                vv = (v.y - origin[1]) / d + 0.5
                lp[uv_layer].uv = (u, vv)
        elif n.z < -0.7:
            f.material_index = 2 if mat_back else 0
            for lp in f.loops:
                v = lp.vert.co
                # Mirrored horizontally on back so flipping around Y reads left-to-right!
                u = 0.5 - (v.x - origin[0]) / w
                vv = (v.y - origin[1]) / d + 0.5
                lp[uv_layer].uv = (u, vv)
        else:
            f.material_index = 0
            for lp in f.loops:
                lp[uv_layer].uv = (0.5, 0.5)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    mesh.materials.append(mat_side or mat_front)
    mesh.materials.append(mat_front)
    if mat_back:
        mesh.materials.append(mat_back)
    return obj


def add_box(name, center, size, mat):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bmesh.ops.translate(bm, vec=center, verts=bm.verts)
    uv = bm.loops.layers.uv.new("SurfaceUV")
    for f in bm.faces:
        for lp in f.loops:
            lp[uv].uv = (0.5, 0.5)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    mesh.materials.append(mat)
    return obj


def export_objs(objs, filename):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    active = bpy.context.object
    active.name = filename.removesuffix(".fbx")
    # Ensure LightmapUV channel 1 exists
    mesh = active.data
    if len(mesh.uv_layers) < 2:
        lm = mesh.uv_layers.new(name="LightmapUV")
        mesh.uv_layers.active = lm
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.01, scale_to_bounds=True)
        bpy.ops.object.mode_set(mode="OBJECT")
        mesh.uv_layers.active_index = 0
    bpy.ops.export_scene.fbx(
        filepath=str(OUT / filename),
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
    print("Exported", OUT / filename)


# 1. Old Lanyard ID Pass (6.8 x 10.2 x 0.24 cm + clip & fabric strap tab)
clear_scene()
m_pass_edge = make_mat("PassEdge", (0.22, 0.25, 0.26, 1), 0.45, 0.2)
m_pass_front = make_mat("PassFront", (0.9, 0.9, 0.9, 1), 0.35, 0.0)
m_pass_back = make_mat("PassBack", (0.9, 0.9, 0.9, 1), 0.42, 0.0)
m_clip = make_mat("PassMetalClip", (0.62, 0.65, 0.66, 1), 0.32, 0.85)
m_strap = make_mat("PassLanyard", (0.14, 0.28, 0.30, 1), 0.85, 0.0)

objs = [
    add_uv_plane_box("CardBody", 0.072, 0.108, 0.0026, m_pass_front, m_pass_back, m_pass_edge),
    add_box("MetalClip", (0, 0.060, 0), (0.018, 0.014, 0.006), m_clip),
    add_box("StrapLoop", (0, 0.076, 0), (0.012, 0.024, 0.004), m_strap),
]
export_objs(objs, "SM_Prop_Pass.fbx")

# 2A. Medical Chart Clipboard Base + Blue Carbon Copy Underneath (24 x 33 cm)
clear_scene()
m_board = make_mat("ClipboardMetal", (0.24, 0.28, 0.29, 1), 0.42, 0.78)
m_clamp = make_mat("ClipboardClamp", (0.58, 0.60, 0.62, 1), 0.30, 0.90)
m_carbon = make_mat("ChartCarbon", (0.18, 0.32, 0.54, 1), 0.36, 0.05)
m_paper_side = make_mat("PaperEdge", (0.85, 0.84, 0.79, 1), 0.8, 0.0)

objs = [
    add_box("BoardBase", (0, 0, -0.004), (0.255, 0.350, 0.006), m_board),
    add_box("TopClampBar", (0, 0.158, 0.009), (0.115, 0.028, 0.014), m_clamp),
    add_box("TopClampEarL", (-0.042, 0.168, 0.018), (0.018, 0.012, 0.012), m_clamp),
    add_box("TopClampEarR", (0.042, 0.168, 0.018), (0.018, 0.012, 0.012), m_clamp),
    # Blue carbon copy sits cleanly flush on the aluminum clipboard at z = +0.0008
    add_uv_plane_box("CarbonSheet", 0.228, 0.312, 0.0014, m_carbon, m_carbon, m_paper_side, (0, -0.006, 0.0008)),
]
export_objs(objs, "SM_Prop_Chart_Base.fbx")

# 2B. Medical Chart Top Sheet (hinged around top clamp Y = +0.148 so it lifts smoothly!)
clear_scene()
m_top = make_mat("ChartTop", (0.92, 0.91, 0.86, 1), 0.68, 0.0)
m_paper_side = make_mat("PaperEdge", (0.85, 0.84, 0.79, 1), 0.8, 0.0)
# Pivot at top edge (0, 0, 0) -> sheet extends downward in -Y by 31.2 cm!
sheet = add_uv_plane_box("TopSheet", 0.228, 0.312, 0.0014, m_top, m_paper_side, m_paper_side, (0, -0.156, 0.0028))
export_objs([sheet], "SM_Prop_Chart_Sheet.fbx")

# 3. Dual-Lock Towline with Brass Carabiner, Knots & Laminated Tag
clear_scene()
m_rope = make_mat("TowlineRope", (0.76, 0.67, 0.44, 1), 0.86, 0.0)
m_brass = make_mat("TowlineBrass", (0.78, 0.58, 0.20, 1), 0.32, 0.88)
m_grip = make_mat("TowlineGripTape", (0.10, 0.11, 0.12, 1), 0.88, 0.05)
m_tag = make_mat("TowlineTag", (0.9, 0.75, 0.25, 1), 0.40, 0.0)

objs = []
# Coiled rope (3 stacked toroidal turns)
for k in range(3):
    bpy.ops.mesh.primitive_torus_add(
        major_segments=36,
        minor_segments=12,
        major_radius=0.095 + k * 0.004,
        minor_radius=0.011,
        location=(0, 0, -0.018 + k * 0.018),
    )
    o = bpy.context.object
    o.data.materials.append(m_rope)
    objs.append(o)
# Knots along the coil (梁秋教幼儿打结用)
for a in [0.4, 2.2, 4.1]:
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=14, ring_count=10, radius=0.019, location=(0.098 * math.cos(a), 0.098 * math.sin(a), 0.018)
    )
    o = bpy.context.object
    o.data.materials.append(m_rope)
    objs.append(o)
# Dual-lock brass carabiner
objs.append(add_box("CarabinerSpine", (0.115, 0.0, 0.028), (0.012, 0.092, 0.012), m_brass))
objs.append(add_box("CarabinerTop", (0.140, 0.042, 0.028), (0.056, 0.012, 0.012), m_brass))
objs.append(add_box("CarabinerBot", (0.140, -0.042, 0.028), (0.056, 0.012, 0.012), m_brass))
objs.append(add_box("CarabinerGate1", (0.165, 0.016, 0.028), (0.010, 0.040, 0.010), m_brass))
# Second lock claw wrapped with dark anti-slip tape (岑遥为梁秋左手旧伤缠的防滑带)
objs.append(add_box("CarabinerGate2Tape", (0.165, -0.020, 0.028), (0.015, 0.036, 0.015), m_grip))
# Hanging laminated name tag
objs.append(add_uv_plane_box("NameTag", 0.118, 0.058, 0.0024, m_tag, m_tag, m_grip, (-0.015, -0.132, 0.022)))
export_objs(objs, "SM_Prop_Towline.fbx")

# 4. Yellow-Handle Rescue Cabinet Faceplate Overlay (for Emergency Locker #2)
clear_scene()
m_frame = make_mat("CabinetFrame", (0.16, 0.21, 0.22, 1), 0.50, 0.65)
m_yellow = make_mat("SafetyYellow", (0.88, 0.64, 0.08, 1), 0.36, 0.25)
m_glass = make_mat("CabinetGlass", (0.55, 0.72, 0.74, 0.25), 0.15, 0.0)
objs = [
    add_box("FrameTop", (0, 0, 0.36), (0.46, 0.05, 0.05), m_frame),
    add_box("FrameBot", (0, 0, -0.36), (0.46, 0.05, 0.05), m_frame),
    add_box("FrameL", (-0.21, 0, 0), (0.04, 0.05, 0.72), m_frame),
    add_box("FrameR", (0.21, 0, 0), (0.04, 0.05, 0.72), m_frame),
    add_box("YellowHandleBar", (0.165, -0.055, 0.0), (0.028, 0.028, 0.24), m_yellow),
    add_box("YellowHandleTop", (0.165, -0.032, 0.105), (0.028, 0.045, 0.026), m_yellow),
    add_box("YellowHandleBot", (0.165, -0.032, -0.105), (0.028, 0.045, 0.026), m_yellow),
    add_box("YellowStripe", (0, -0.026, 0.36), (0.40, 0.006, 0.024), m_yellow),
]
export_objs(objs, "SM_Prop_CabinetFrame.fbx")

# 5. Orbital Bulkhead Door with Dynamic Status LED Strip (136 x 24 x 236 cm)
clear_scene()
m_door_frame = make_mat("DoorFrame", (0.12, 0.16, 0.17, 1), 0.55, 0.65)
m_door_leaf = make_mat("DoorLeaf", (0.20, 0.25, 0.26, 1), 0.52, 0.55)
m_door_trim = make_mat("DoorHardware", (0.42, 0.46, 0.47, 1), 0.35, 0.85)
m_door_led = make_mat("DoorStatusLED", (0.95, 0.52, 0.10, 1), 0.20, 0.0)
objs = [
    add_box("JamL", (-0.64, 0, 1.18), (0.10, 0.20, 2.36), m_door_frame),
    add_box("JamR", (0.64, 0, 1.18), (0.10, 0.20, 2.36), m_door_frame),
    add_box("Header", (0, 0, 2.31), (1.38, 0.22, 0.14), m_door_frame),
    add_box("LeafMain", (0, 0, 1.13), (1.18, 0.10, 2.24), m_door_leaf),
    add_box("RibTop", (0, 0, 1.80), (1.06, 0.13, 0.06), m_door_trim),
    add_box("RibMid", (0, 0, 1.05), (1.06, 0.13, 0.06), m_door_trim),
    add_box("RibBot", (0, 0, 0.32), (1.06, 0.13, 0.06), m_door_trim),
    add_box("LatchHandleF", (0.42, -0.09, 1.08), (0.04, 0.06, 0.26), m_door_trim),
    add_box("LatchHandleB", (0.42, 0.09, 1.08), (0.04, 0.06, 0.26), m_door_trim),
    # Status LED bar on both sides of header
    add_box("StatusLED_F", (0, -0.115, 2.31), (0.52, 0.02, 0.045), m_door_led),
    add_box("StatusLED_B", (0, 0.115, 2.31), (0.52, 0.02, 0.045), m_door_led),
]
export_objs(objs, "SM_Prop_BulkheadDoor.fbx")
