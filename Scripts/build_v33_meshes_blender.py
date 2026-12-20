"""
Build ALL 12 v3.3 Phase 2 Precision 3D Mechanical Tactile Meshes in Blender 4.x!
Output directory: RawAssets/V33/Meshes/
  1. SM_V33_DistSlotHousing.fbx  — Act1 Dual-Bay A/B Titanium Maintenance Cell Interlock Housing
  2. SM_V33_MaintCell.fbx        — Act1 Animated 3D Maintenance Power Cell Cartridge (D-handle + glowing core)
  3. SM_V33_LockBeacon.fbx       — Compact Bulkhead Crimson/Green Status Beacon Fixture
  4. SM_V33_TapeDeckTop.fbx      — Quarters Rehearsal Tape Deck Brushed-Steel Faceplate + VU + Transport Keys
  5. SM_V33_TapeReelSmall.fbx    — Spinning 3-Spoke Brushed Aluminum Tape Reel (pivot at exact center)
  6. SM_V33_HydTwinRig.fbx       — M3 HYD/04 Riveted Twin-Cylinder (20L / 60L) + Bypass Sight-Glass Manifold Rig
  7. SM_V33_FluidColumn.fbx      — Unit-Height (Z: 0..1m) Sight-Glass Glowing Fluid Column (pivot at base Z=0)
  8. SM_V33_GaugeDial.fbx        — Aerospace Brass-Bezel Circular Analog Pressure Gauge Dial (facing -Y)
  9. SM_V33_GaugeNeedle.fbx      — Tapered Crimson Analog Gauge Needle (pivot at center, +Z at 0 deg)
 10. SM_V33_PwrBusbarRig.fbx     — M4 PWR/06 4-Lug Copper Busbar Open Electrical Cabinet (A/B/C/D)
 11. SM_V33_KnifeSwitch.fbx      — Pivoting Physical Copper Knife-Switch Blade + Handle (pivot at bottom hinge)
 12. SM_V33_MegohmProbe.fbx      — Foreground 3D Handheld Yellow/Charcoal Megohmmeter + Brass Probe Prod
 13. SM_V33_ArcSpark.fbx         — Sculpted Jagged 3D Blue-White Electric Micro-Arc Spark Cluster

Coordinate convention matches export_hero_puzzle_props.py:
  All helper inputs (cx, cy, cz) are authored in UE meters (+X forward, +Y right, +Z up; cy negated for Blender).
"""
from pathlib import Path
import math
import addon_utils
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

addon_utils.enable("io_scene_fbx", default_set=True)

ROOT = Path("/Users/luolingrui/codex_project/AftertoneUE")
OUT_DIR = ROOT / "RawAssets/V33/Meshes"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0


def mat(name, rgba=(0.3, 0.3, 0.3, 1.0), rough=0.45, metal=0.6):
    m = bpy.data.materials.new(name)
    m.diffuse_color = rgba
    m.roughness = rough
    m.metallic = metal
    return m


def make_mats():
    return {
        "chassis": mat("PropChassis", (0.16, 0.20, 0.22, 1.0), 0.42, 0.72),
        "dark": mat("PropDark", (0.07, 0.09, 0.10, 1.0), 0.48, 0.80),
        "chrome": mat("PropChrome", (0.68, 0.72, 0.75, 1.0), 0.22, 0.94),
        "brass": mat("PropBrass", (0.82, 0.62, 0.22, 1.0), 0.26, 0.92),
        "copper": mat("PropCopper", (0.86, 0.46, 0.20, 1.0), 0.24, 0.94),
        "ceramic": mat("PropDishWhite", (0.88, 0.87, 0.82, 1.0), 0.26, 0.08),
        "hazard": mat("PropHazard", (0.92, 0.68, 0.12, 1.0), 0.34, 0.22),
        "red_glow": mat("PropRedGlow", (0.96, 0.14, 0.10, 1.0), 0.22, 0.05),
        "green_glow": mat("PropGreenGlow", (0.12, 0.96, 0.56, 1.0), 0.18, 0.0),
        "amber_glow": mat("PropAmberGlow", (0.98, 0.70, 0.20, 1.0), 0.18, 0.0),
        "cyan_glow": mat("PropCyanGlow", (0.18, 0.90, 1.0, 1.0), 0.15, 0.0),
        "tape": mat("PropTape", (0.15, 0.09, 0.06, 1.0), 0.36, 0.14),
        "tape_vu": mat("PropTapeVU", (0.96, 0.76, 0.36, 1.0), 0.20, 0.0),
        "cell_meter": mat("PropCellMeter", (0.14, 0.90, 0.68, 1.0), 0.18, 0.0),
        # Dedicated v3.3 display/emissive slots:
        "dist_plate": mat("V33_DistSlotPlate", (0.20, 0.24, 0.28, 1.0), 0.35, 0.20),
        "hyd_dial": mat("V33_HydGaugeFace", (0.88, 0.86, 0.80, 1.0), 0.18, 0.05),
        "megohm_dial": mat("V33_MegohmDialFace", (0.90, 0.88, 0.82, 1.0), 0.18, 0.05),
        "busbar_plate": mat("V33_PwrBusbarPlate", (0.14, 0.18, 0.20, 1.0), 0.36, 0.22),
        "fluid_cyan": mat("V33_FluidCyan", (0.12, 0.82, 0.96, 1.0), 0.12, 0.05),
        "arc_spark": mat("V33_ElectricArc", (0.62, 0.92, 1.0, 1.0), 0.05, 0.0),
        "needle_red": mat("V33_NeedleRed", (0.94, 0.12, 0.08, 1.0), 0.24, 0.12),
    }


def apply_box_uv(bm, scale=1.8):
    uv = bm.loops.layers.uv.new("SurfaceUV")
    for f in bm.faces:
        axes = sorted(range(3), key=lambda k: abs(f.normal[k]))[:2]
        for lp in f.loops:
            lp[uv].uv = (lp.vert.co[axes[0]] * scale, lp.vert.co[axes[1]] * scale)


def finish_bm(name, bm, material, bucket, smooth=False, keep_uv=False):
    if smooth:
        for f in bm.faces:
            f.smooth = True
    if not keep_uv:
        apply_box_uv(bm)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    mesh.materials.append(material)
    bucket.append(obj)
    return obj


def add_box(name, cx, cy, cz, sx, sy, sz, material, bucket, rot_deg=(0, 0, 0), bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
    if any(abs(a) > 1e-4 for a in rot_deg):
        e = Euler([math.radians(a) for a in rot_deg], "XYZ")
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=e.to_matrix(), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(cx, -cy, cz), verts=bm.verts)
    return finish_bm(name, bm, material, bucket, smooth=False)


def add_cyl(name, cx, cy, cz, r1, r2, depth, material, bucket, segs=24, axis="Z", rot_deg=(0, 0, 0), smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=depth)
    if axis == "Y":
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, "X"), verts=bm.verts)
    elif axis == "X":
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, "Y"), verts=bm.verts)
    if any(abs(a) > 1e-4 for a in rot_deg):
        e = Euler([math.radians(a) for a in rot_deg], "XYZ")
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=e.to_matrix(), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(cx, -cy, cz), verts=bm.verts)
    return finish_bm(name, bm, material, bucket, smooth=smooth)


def add_ring(name, cx, cy, cz, r_out, r_in, depth, material, bucket, segs=28, axis="Z"):
    bm = bmesh.new()
    half = depth * 0.5
    voa, vob, via, vib = [], [], [], []
    for i in range(segs):
        ang = 2.0 * math.pi * i / segs
        ca, sa = math.cos(ang), math.sin(ang)
        voa.append(bm.verts.new((ca * r_out, sa * r_out, -half)))
        vob.append(bm.verts.new((ca * r_out, sa * r_out, +half)))
        via.append(bm.verts.new((ca * r_in, sa * r_in, -half)))
        vib.append(bm.verts.new((ca * r_in, sa * r_in, +half)))
    for i in range(segs):
        j = (i + 1) % segs
        bm.faces.new((voa[i], voa[j], vob[j], vob[i]))
        bm.faces.new((vib[i], vib[j], via[j], via[i]))
        bm.faces.new((vob[i], vob[j], vib[j], vib[i]))
        bm.faces.new((via[i], via[j], voa[j], voa[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if axis == "Y":
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, "X"), verts=bm.verts)
    elif axis == "X":
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, "Y"), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(cx, -cy, cz), verts=bm.verts)
    return finish_bm(name, bm, material, bucket, smooth=True)


def add_strut(name, p0_ue, p1_ue, radius, material, bucket, segs=10):
    v0 = Vector((p0_ue[0], -p0_ue[1], p0_ue[2]))
    v1 = Vector((p1_ue[0], -p1_ue[1], p1_ue[2]))
    dv = v1 - v0
    if dv.length < 1e-4:
        return None
    mid = (v0 + v1) * 0.5
    q = Vector((0, 0, 1)).rotation_difference(dv.normalized())
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=radius, radius2=radius, depth=dv.length)
    bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=q.to_matrix(), verts=bm.verts)
    bmesh.ops.translate(bm, vec=mid, verts=bm.verts)
    return finish_bm(name, bm, material, bucket, smooth=True)


def add_display_quad(name, cx, cy, cz, w, h, facing, material, bucket, tilt_deg=0.0):
    """Exact 0..1 upright, NON-mirrored UV quad facing -Y, -X, or +Z."""
    bm = bmesh.new()
    hw, hh = w * 0.5, h * 0.5
    if facing == "-Y":
        # Viewed looking +Y: +X is screen-LEFT (u=0), -X is screen-RIGHT (u=1)
        v0 = bm.verts.new((-hw, 0.0, -hh))
        v1 = bm.verts.new((+hw, 0.0, -hh))
        v2 = bm.verts.new((+hw, 0.0, +hh))
        v3 = bm.verts.new((-hw, 0.0, +hh))
        f = bm.faces.new((v0, v3, v2, v1))
        uvs = [(1, 0), (1, 1), (0, 1), (0, 0)]
    elif facing == "-X":
        # Viewed looking +X: -Y_ue (+Y_bl) is screen-LEFT (u=0), +Y_ue (-Y_bl) is screen-RIGHT (u=1)
        v_bl = bm.verts.new((0.0, +hw, -hh))
        v_br = bm.verts.new((0.0, -hw, -hh))
        v_tr = bm.verts.new((0.0, -hw, +hh))
        v_tl = bm.verts.new((0.0, +hw, +hh))
        f = bm.faces.new((v_bl, v_br, v_tr, v_tl))
        uvs = [(0, 0), (1, 0), (1, 1), (0, 1)]
    else:  # '+Z'
        v0 = bm.verts.new((-hw, -hh, 0.0))
        v1 = bm.verts.new((+hw, -hh, 0.0))
        v2 = bm.verts.new((+hw, +hh, 0.0))
        v3 = bm.verts.new((-hw, +hh, 0.0))
        f = bm.faces.new((v0, v1, v2, v3))
        uvs = [(0, 0), (1, 0), (1, 1), (0, 1)]
    if abs(tilt_deg) > 1e-4:
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(tilt_deg), 3, "X"), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(cx, -cy, cz), verts=bm.verts)
    uv = bm.loops.layers.uv.new("SurfaceUV")
    for lp, coord in zip(f.loops, uvs):
        lp[uv].uv = coord
    return finish_bm(name, bm, material, bucket, smooth=False, keep_uv=True)


def add_display_disk_neg_y(name, cx, cy, cz, radius, material, bucket, segs=36):
    """Exact upright circular dial disk facing -Y (+X is screen-left u=0, -X is screen-right u=1)."""
    bm = bmesh.new()
    verts = []
    uvs = []
    # Counter-clockwise viewed from +Y_blender (i.e. facing +Y_blender = UE -Y!)
    for i in range(segs):
        ang = 2.0 * math.pi * i / segs
        ca, sa = math.cos(ang), math.sin(ang)
        # Normal should point +Y_blender: cross((x,0,z)) -> clockwise in XZ gives +Y_blender!
        vx = ca * radius
        vz = -sa * radius
        verts.append(bm.verts.new((vx, 0.0, vz)))
        # Screen-left is +X -> u = 0.5 - 0.5*(vx/r); Screen-top is +Z -> v = 0.5 + 0.5*(vz/r)
        uvs.append((0.5 - 0.5 * (vx / radius), 0.5 + 0.5 * (vz / radius)))
    f = bm.faces.new(verts)
    bmesh.ops.translate(bm, vec=(cx, -cy, cz), verts=bm.verts)
    uv = bm.loops.layers.uv.new("SurfaceUV")
    for lp, coord in zip(f.loops, uvs):
        lp[uv].uv = coord
    return finish_bm(name, bm, material, bucket, smooth=False, keep_uv=True)


def export_prop(objs, out_path: Path):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    obj = bpy.context.object
    obj.name = out_path.stem
    mesh = obj.data
    lm = mesh.uv_layers.new(name="LightmapUV")
    mesh.uv_layers.active = lm
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.005, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    mesh.uv_layers.active_index = 0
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
    print(f"  Exported {out_path.name:28s} ({len(mesh.polygons):4d} polys, {len(mesh.materials)} mats)")


# 1. Act1 Dual-Bay Maintenance Cell Interlock Housing (faces -X on DistributorBase front)
def build_dist_slot_housing():
    clear_scene()
    M = make_mats()
    objs = []
    # Main heavy armored backplate flush against DistributorBase (X=+0.02..+0.05)
    add_box("BackPlate", 0.03, 0.0, 0.0, 0.06, 0.86, 0.44, M["chassis"], objs, bevel=0.010)
    add_box("TopVisor", -0.02, 0.0, 0.215, 0.09, 0.88, 0.030, M["dark"], objs, bevel=0.005)
    add_box("BotLedge", -0.06, 0.0, -0.21, 0.18, 0.88, 0.04, M["dark"], objs, bevel=0.006)
    # Center divider & interlock bar
    add_box("CenterDiv", -0.05, 0.0, -0.05, 0.16, 0.08, 0.26, M["chrome"], objs, bevel=0.008)
    # Etched dual-slot nameplate mounted proudly in front of header facing -X (100% visible from eye level!)
    add_box("PlateBacking", -0.035, 0.0, 0.140, 0.07, 0.82, 0.13, M["dark"], objs, bevel=0.004)
    add_display_quad("SlotPlate", -0.072, 0.0, 0.140, 0.78, 0.115, "-X", M["dist_plate"], objs)

    # Two recessed bays: Left Bay A (y_ue = -0.20, Teal Clinic) & Right Bay B (y_ue = +0.20, Amber Lift)
    for tag, yc, glow in (("A", -0.20, M["cyan_glow"]), ("B", +0.20, M["amber_glow"])):
        # Outer milled titanium bay bezel (4 bars around hollow socket)
        add_box(f"Bay{tag}_Top", -0.06, yc, 0.055, 0.15, 0.26, 0.03, M["chassis"], objs, bevel=0.005)
        add_box(f"Bay{tag}_Bot", -0.06, yc, -0.175, 0.15, 0.26, 0.03, M["chassis"], objs, bevel=0.005)
        add_box(f"Bay{tag}_L", -0.06, yc - 0.125, -0.06, 0.15, 0.03, 0.24, M["chassis"], objs, bevel=0.005)
        add_box(f"Bay{tag}_R", -0.06, yc + 0.125, -0.06, 0.15, 0.03, 0.24, M["chassis"], objs, bevel=0.005)
        # Dark recessed bay backwall + 3 heavy copper bayonet contact blades inside!
        add_box(f"Bay{tag}_Back", 0.005, yc, -0.06, 0.02, 0.22, 0.20, M["dark"], objs)
        for py in (-0.06, 0.0, 0.06):
            add_box(f"Bay{tag}_Pin_{py:.2f}", -0.03, yc + py, -0.06, 0.07, 0.014, 0.06, M["copper"], objs)
        # Glowing bayonet trim strips on front bevel (clearly separates Teal A vs Amber B!)
        add_box(f"Bay{tag}_GlowT", -0.138, yc, 0.055, 0.008, 0.22, 0.012, glow, objs)
        add_box(f"Bay{tag}_GlowB", -0.138, yc, -0.175, 0.008, 0.22, 0.012, glow, objs)
        # Heavy copper feeder conduit descending from bay bottom toward deck cables
        add_cyl(f"Bay{tag}_Feeder", -0.02, yc, -0.34, 0.024, 0.024, 0.28, M["copper"], objs, segs=16, axis="Z")
        add_cyl(f"Bay{tag}_Collar", -0.02, yc, -0.23, 0.034, 0.034, 0.04, M["brass"], objs, segs=16, axis="Z")

    # Corner hex mounting bolts
    for by in (-0.39, 0.39):
        for bz in (-0.17, 0.17):
            add_cyl(f"Bolt_{by}_{bz}", -0.008, by, bz, 0.014, 0.014, 0.02, M["chrome"], objs, segs=6, axis="X")

    export_prop(objs, OUT_DIR / "SM_V33_DistSlotHousing.fbx")


# 2. Act1 Animated 3D Maintenance Power Cell Cartridge (slides +X into Bay A or B)
def build_maint_cell():
    clear_scene()
    M = make_mats()
    objs = []
    # Main ribbed aerospace battery body (fits cleanly inside 22x20cm bay pocket!)
    add_box("CellCore", 0.0, 0.0, 0.0, 0.20, 0.17, 0.16, M["chassis"], objs, bevel=0.012)
    # 3 protective heat-sink cooling ribs
    for rx in (-0.05, 0.0, 0.05):
        add_box(f"Rib_{rx:.2f}", rx, 0.0, 0.0, 0.018, 0.184, 0.172, M["dark"], objs, bevel=0.003)
    # Bright yellow safety bumpers + tubular D-pull handle on -X front face
    add_box("FrontBezel", -0.105, 0.0, 0.0, 0.024, 0.186, 0.176, M["hazard"], objs, bevel=0.006)
    add_cyl("HandleTop", -0.145, -0.055, 0.0, 0.012, 0.012, 0.07, M["chrome"], objs, segs=12, axis="X")
    add_cyl("HandleBot", -0.145, +0.055, 0.0, 0.012, 0.012, 0.07, M["chrome"], objs, segs=12, axis="X")
    add_cyl("HandleGrip", -0.178, 0.0, 0.0, 0.015, 0.015, 0.13, M["hazard"], objs, segs=14, axis="Y")
    # Glowing cyan-emerald telemetry charge core bars on front & sides
    add_box("GlowFront", -0.119, 0.0, 0.038, 0.008, 0.11, 0.026, M["cyan_glow"], objs)
    add_box("GlowFront2", -0.119, 0.0, -0.038, 0.008, 0.11, 0.018, M["green_glow"], objs)
    add_box("GlowSideL", 0.0, -0.094, 0.0, 0.14, 0.008, 0.032, M["cyan_glow"], objs)
    add_box("GlowSideR", 0.0, +0.094, 0.0, 0.14, 0.008, 0.032, M["cyan_glow"], objs)
    # Copper contact blades on +X rear insertion face
    for py in (-0.05, 0.0, 0.05):
        add_box(f"Blade_{py:.2f}", 0.125, py, 0.0, 0.055, 0.016, 0.06, M["copper"], objs)

    export_prop(objs, OUT_DIR / "SM_V33_MaintCell.fbx")


# 3. Bulkhead Status / Lock Beacon Fixture (facing -X or customizable by actor rot)
def build_lock_beacon():
    clear_scene()
    M = make_mats()
    objs = []
    add_cyl("Base", 0.0, 0.0, 0.0, 0.078, 0.068, 0.032, M["dark"], objs, segs=18, axis="Z")
    add_cyl("Dome", 0.0, 0.0, 0.058, 0.054, 0.036, 0.095, M["red_glow"], objs, segs=20, axis="Z")
    add_ring("GuardRing", 0.0, 0.0, 0.072, 0.064, 0.058, 0.014, M["chrome"], objs, segs=20, axis="Z")
    for i in range(4):
        a = i * math.pi * 0.5
        add_strut(f"Cage_{i}", (math.cos(a) * 0.062, math.sin(a) * 0.062, 0.014),
                  (math.cos(a) * 0.044, math.sin(a) * 0.044, 0.110), 0.005, M["chrome"], objs, segs=6)
    export_prop(objs, OUT_DIR / "SM_V33_LockBeacon.fbx")


# 4. Quarters Bedside Rehearsal Tape Deck Top Overlay (rests flush on TapeDeckBody top Z=96cm)
def build_tape_deck_top():
    clear_scene()
    M = make_mats()
    objs = []
    # Brushed steel top faceplate & dark front bevel
    add_box("TopPlate", 0.0, 0.0, 0.014, 0.36, 0.26, 0.028, M["chassis"], objs, bevel=0.006)
    add_box("ReelWell", 0.0, 0.02, 0.029, 0.32, 0.16, 0.006, M["dark"], objs)
    # Brass reel spindle pins at x = -0.088 and +0.088
    for sx in (-0.088, +0.088):
        add_cyl(f"Spindle_{sx:.2f}", sx, 0.02, 0.044, 0.014, 0.010, 0.032, M["chrome"], objs, segs=16, axis="Z")
    # Magnetic 3-head brass bridge + tape pinch rollers
    add_box("HeadBridge", 0.0, -0.072, 0.038, 0.14, 0.042, 0.024, M["brass"], objs, bevel=0.004)
    for rx in (-0.09, 0.09):
        add_cyl(f"Roller_{rx:.2f}", rx, -0.068, 0.040, 0.012, 0.012, 0.022, M["chrome"], objs, segs=14, axis="Z")
    # Illuminated backlit VU meter strip angled slightly on the front edge
    add_box("VUBezel", -0.08, -0.115, 0.040, 0.14, 0.034, 0.028, M["dark"], objs, bevel=0.004)
    add_display_quad("VUFace", -0.08, -0.133, 0.040, 0.12, 0.022, "-Y", M["tape_vu"], objs)
    # 5 tactile piano transport keys on front-right (with glowing red REC dot!)
    for i in range(5):
        kx = 0.02 + i * 0.030
        km = M["red_glow"] if i == 4 else M["chrome"]
        add_box(f"Key_{i}", kx, -0.118, 0.036, 0.022, 0.032, 0.016, km, objs, bevel=0.002)
    export_prop(objs, OUT_DIR / "SM_V33_TapeDeckTop.fbx")


# 5. Spinning 3-Spoke Brushed Aluminum Small Tape Reel (pivot at exact center)
def build_tape_reel_small():
    clear_scene()
    M = make_mats()
    objs = []
    add_ring("FlangeBot", 0.0, 0.0, -0.007, 0.070, 0.056, 0.003, M["chrome"], objs, segs=28, axis="Z")
    add_ring("FlangeTop", 0.0, 0.0, +0.007, 0.070, 0.056, 0.003, M["chrome"], objs, segs=28, axis="Z")
    add_cyl("TapePack", 0.0, 0.0, 0.0, 0.058, 0.058, 0.011, M["tape"], objs, segs=28, axis="Z")
    add_cyl("Hub", 0.0, 0.0, 0.0, 0.022, 0.022, 0.018, M["dark"], objs, segs=18, axis="Z")
    for i in range(3):
        a = i * (2.0 * math.pi / 3.0)
        for sz in (-0.007, +0.007):
            add_box(f"Spoke_{sz}_{i}", math.cos(a) * 0.038, math.sin(a) * 0.038, sz,
                    0.044, 0.014, 0.003, M["chrome"], objs, rot_deg=(0, 0, -math.degrees(a)))
    export_prop(objs, OUT_DIR / "SM_V33_TapeReelSmall.fbx")


# 6. M3 HYD/04 Riveted Twin-Cylinder (20L / 60L) + Bypass Glass Sight-Tube Manifold Rig (facing -Y)
def build_hyd_twin_rig():
    clear_scene()
    M = make_mats()
    objs = []
    # Heavy bolted steel plinth resting at Z=0 (sits flush on HydBench Z=104cm!)
    add_box("BasePlinth", 0.0, 0.0, 0.028, 1.14, 0.24, 0.056, M["dark"], objs, bevel=0.008)
    add_box("HazardTrim", 0.0, -0.118, 0.028, 1.06, 0.012, 0.036, M["hazard"], objs)

    # Three armored pressure cylinders (screen Left-to-Right = +X -> 0 -> -X when viewed looking +Y!)
    # Main 20L at x=+0.34 (r=0.095), Sub 60L at x=0.00 (wider r=0.135!), Bypass 20L at x=-0.34 (r=0.088)
    cyls = [
        ("Main", +0.34, 0.095, 0.50, M["chassis"], M["cyan_glow"]),
        ("Sub",   0.00, 0.132, 0.50, M["chassis"], M["cyan_glow"]),
        ("Byp",  -0.34, 0.086, 0.44, M["dark"],    M["amber_glow"]),
    ]
    for name, cx, rad, h, body_m, accent_m in cyls:
        # Bottom & top bolted brass pressure flanges
        add_cyl(f"{name}_BotFlange", cx, 0.0, 0.068, rad * 1.18, rad * 1.12, 0.036, M["brass"], objs, segs=24, axis="Z")
        add_cyl(f"{name}_TopFlange", cx, 0.0, 0.068 + h, rad * 1.18, rad * 1.12, 0.036, M["brass"], objs, segs=24, axis="Z")
        # Back semi-shell armor (sits behind +Y so front sight-glass column is 100% open & glowing!)
        add_box(f"{name}_BackArmor", cx, +rad * 0.48, 0.068 + h * 0.5, rad * 1.85, rad * 0.72, h, body_m, objs, bevel=0.010)
        # Left & right vertical steel tie-rods with brass clamping rings framing the front sight-glass window
        for side in (-1.0, 1.0):
            add_cyl(f"{name}_Rod_{side:.0f}", cx + side * rad * 0.92, -rad * 0.42, 0.068 + h * 0.5,
                    0.012, 0.012, h + 0.04, M["chrome"], objs, segs=12, axis="Z")
        for rz in (0.18, 0.32, 0.46):
            if rz < h + 0.04:
                add_ring(f"{name}_Band_{rz:.2f}", cx, 0.0, rz, rad * 1.06, rad * 0.96, 0.016, M["brass"], objs, segs=24, axis="Z")
        # 4.0 MPa target sightline collar mark on front rods (4.0/10.0 = 40% height -> z = 0.086 + 0.40 * 0.44 = 0.262m)
        if name in ("Main", "Sub"):
            add_box(f"{name}_TargetTickL", cx + rad * 0.85, -rad * 0.68, 0.262, 0.035, 0.012, 0.012, M["green_glow"], objs)
            add_box(f"{name}_TargetTickR", cx - rad * 0.85, -rad * 0.68, 0.262, 0.035, 0.012, 0.012, M["green_glow"], objs)
        # Status accent pill on top cap
        add_cyl(f"{name}_TopCap", cx, 0.0, 0.092 + h, rad * 0.52, rad * 0.42, 0.028, M["dark"], objs, segs=18, axis="Z")
        add_ring(f"{name}_Ring", cx, 0.0, 0.106 + h, rad * 0.46, rad * 0.34, 0.010, accent_m, objs, segs=18, axis="Z")

    # Heavy copper equalization cross-over manifold pipe uniting all 3 cylinders + physical bronze valve wheel
    add_cyl("CrossPipeTop", 0.0, 0.02, 0.61, 0.024, 0.024, 0.74, M["copper"], objs, segs=16, axis="X")
    add_cyl("RiserMain", +0.34, 0.02, 0.59, 0.022, 0.022, 0.07, M["copper"], objs, segs=14, axis="Z")
    add_cyl("RiserSub",   0.00, 0.02, 0.59, 0.024, 0.024, 0.07, M["copper"], objs, segs=14, axis="Z")
    add_cyl("RiserByp",  -0.34, 0.02, 0.56, 0.022, 0.022, 0.13, M["copper"], objs, segs=14, axis="Z")
    # Center front bronze equalization handwheel (cleanly below right gauge bezel, metallic brass — no red bloom!)
    add_cyl("ValveStem", -0.17, -0.04, 0.56, 0.012, 0.012, 0.09, M["brass"], objs, segs=12, axis="Y")
    add_ring("ValveWheel", -0.17, -0.090, 0.56, 0.042, 0.032, 0.012, M["copper"], objs, segs=20, axis="Y")

    # Twin overhead gauge mounting stalks (Main gauge at x=+0.22, Sub gauge at x=-0.22, z=0.72, y=-0.04)
    for gx in (+0.22, -0.22):
        add_cyl(f"GaugeStalk_{gx:.2f}", gx, -0.01, 0.66, 0.016, 0.016, 0.10, M["brass"], objs, segs=12, axis="Z")

    # Center Lock Beacon pedestal at (0, -0.01, 0.66)
    add_cyl("BeaconStalk", 0.0, -0.01, 0.66, 0.022, 0.028, 0.08, M["dark"], objs, segs=14, axis="Z")

    export_prop(objs, OUT_DIR / "SM_V33_HydTwinRig.fbx")


# 7. Unit-Height Glowing Sight-Glass Fluid Column (pivot at exact Z=0, height=1.0m, r=0.065m)
def build_fluid_column():
    clear_scene()
    M = make_mats()
    objs = []
    # Cylinder from Z=0.0 to Z=1.0 so scaling Z cleanly grows upward from the base!
    add_cyl("FluidBody", 0.0, 0.0, 0.50, 0.068, 0.068, 1.00, M["fluid_cyan"], objs, segs=24, axis="Z")
    # Bright meniscus ring right at the top surface (Z=0.995)
    add_cyl("Meniscus", 0.0, 0.0, 0.992, 0.072, 0.072, 0.016, M["cyan_glow"], objs, segs=24, axis="Z")
    export_prop(objs, OUT_DIR / "SM_V33_FluidColumn.fbx")


# 8. Aerospace Circular Analog Gauge Dial Housing + Faceplate (facing -Y, pivot at exact dial center)
def build_gauge_dial():
    clear_scene()
    M = make_mats()
    objs = []
    # Brass cylindrical housing behind dial
    add_cyl("GaugeCase", 0.0, 0.028, 0.0, 0.105, 0.102, 0.056, M["dark"], objs, segs=32, axis="Y")
    add_ring("GaugeBezel", 0.0, -0.004, 0.0, 0.108, 0.090, 0.018, M["brass"], objs, segs=32, axis="Y")
    # Crisp upright non-mirrored circular dial face right at y=-0.002 facing -Y!
    add_display_disk_neg_y("DialFace", 0.0, -0.002, 0.0, 0.092, M["hyd_dial"], objs, segs=36)
    export_prop(objs, OUT_DIR / "SM_V33_GaugeDial.fbx")


# 9. Tapered Crimson Analog Gauge Needle (pivot at exact center 0,0,0; points +Z straight UP at 0 deg)
def build_gauge_needle():
    clear_scene()
    M = make_mats()
    objs = []
    # Center brass hub cap
    add_cyl("HubCap", 0.0, -0.004, 0.0, 0.014, 0.012, 0.012, M["brass"], objs, segs=16, axis="Y")
    # Counterweight tail extending slightly down (-Z)
    add_box("Tail", 0.0, -0.006, -0.014, 0.012, 0.004, 0.024, M["dark"], objs)
    # Tapered crimson pointer blade extending straight UP (+Z) to radius 0.078m
    bm = bmesh.new()
    v0 = bm.verts.new((-0.006, 0.0, 0.0))
    v1 = bm.verts.new((+0.006, 0.0, 0.0))
    v2 = bm.verts.new((+0.0018, 0.0, 0.078))
    v3 = bm.verts.new((-0.0018, 0.0, 0.078))
    f = bm.faces.new((v0, v1, v2, v3))
    bmesh.ops.solidify(bm, geom=[f], thickness=0.004)
    bmesh.ops.translate(bm, vec=(0.0, 0.006, 0.0), verts=bm.verts)  # UE y = -0.006
    finish_bm("PointerBlade", bm, M["needle_red"], objs, smooth=False)
    export_prop(objs, OUT_DIR / "SM_V33_GaugeNeedle.fbx")


# 10. M4 PWR/06 4-Lug Copper Busbar Open Industrial Cabinet (facing -Y)
def build_pwr_busbar_rig():
    clear_scene()
    M = make_mats()
    objs = []
    # Heavy steel open-front cabinet enclosure (116 x 14 x 66 cm, centered at origin)
    add_box("BackPanel", 0.0, 0.055, 0.0, 1.16, 0.04, 0.66, M["dark"], objs, bevel=0.006)
    add_box("TopFrame", 0.0, 0.0, 0.32, 1.18, 0.14, 0.036, M["chassis"], objs, bevel=0.006)
    add_box("BotFrame", 0.0, 0.0, -0.32, 1.18, 0.14, 0.036, M["chassis"], objs, bevel=0.006)
    add_box("LeftFrame", +0.575, 0.0, 0.0, 0.036, 0.14, 0.66, M["chassis"], objs, bevel=0.006)
    add_box("RightFrame", -0.575, 0.0, 0.0, 0.036, 0.14, 0.66, M["chassis"], objs, bevel=0.006)
    add_box("HazardBot", 0.0, -0.068, -0.32, 1.12, 0.008, 0.024, M["hazard"], objs)

    # Top etched nameplate quad (LUG A..D specs) facing -Y, cleanly framed below TopFrame
    add_display_quad("BusbarPlate", 0.0, 0.032, 0.178, 1.04, 0.20, "-Y", M["busbar_plate"], objs)

    # Horizontal main gleaming 48V copper busbar rail + glazed white ceramic standoffs
    add_box("MainCopperRail", 0.0, -0.005, 0.045, 0.96, 0.024, 0.046, M["copper"], objs, bevel=0.004)
    for ix in (+0.44, +0.21, -0.21, -0.44):
        add_cyl(f"Insulator_{ix:.2f}", ix, 0.022, 0.045, 0.020, 0.024, 0.042, M["ceramic"], objs, segs=16, axis="Y")

    # 4 Exposed Copper Terminal Lugs A / B / C / D (screen Left-to-Right = +0.34, +0.115, -0.115, -0.34)
    lug_xs = (+0.34, +0.115, -0.115, -0.34)
    for idx, lx in enumerate(lug_xs):
        # Upper copper fork lug protruding cleanly toward -Y for megohmmeter probe contact!
        add_box(f"LugBase_{idx}", lx, -0.028, 0.045, 0.062, 0.048, 0.072, M["copper"], objs, bevel=0.005)
        add_cyl(f"LugBolt_{idx}", lx, -0.056, 0.045, 0.016, 0.016, 0.022, M["brass"], objs, segs=6, axis="Y")
        # Vertical copper jaw receiver below lug (where knife switch blade closes!)
        add_box(f"JawL_{idx}", lx + 0.018, -0.024, -0.020, 0.010, 0.046, 0.068, M["copper"], objs)
        add_box(f"JawR_{idx}", lx - 0.018, -0.024, -0.020, 0.010, 0.046, 0.068, M["copper"], objs)
        # Lower ceramic hinge block at Z = -0.175 (pivot home for SM_V33_KnifeSwitch!)
        add_box(f"HingeBlock_{idx}", lx, 0.005, -0.185, 0.076, 0.066, 0.062, M["ceramic"], objs, bevel=0.005)
        add_box(f"HingeFork_{idx}", lx, -0.026, -0.185, 0.042, 0.036, 0.036, M["brass"], objs)
        # Lower armored feeder cable exiting bottom frame
        add_cyl(f"CableOut_{idx}", lx, 0.01, -0.26, 0.018, 0.018, 0.11, M["dark"], objs, segs=12, axis="Z")
        # Subtle status amber/cyan lamp above each lug
        lm = M["amber_glow"] if idx == 2 else M["cyan_glow"]
        add_cyl(f"LugLed_{idx}", lx, 0.026, 0.088, 0.010, 0.010, 0.016, lm, objs, segs=12, axis="Y")

    export_prop(objs, OUT_DIR / "SM_V33_PwrBusbarRig.fbx")


# 11. Pivoting Physical 3D Copper Knife-Switch Blade (pivot at bottom hinge 0,0,0; blade extends +Z)
def build_knife_switch():
    clear_scene()
    M = make_mats()
    objs = []
    # Hinge pivot pin along X
    add_cyl("HingePin", 0.0, 0.0, 0.0, 0.012, 0.012, 0.056, M["chrome"], objs, segs=12, axis="X")
    # Twin parallel solid copper knife blades extending straight up +Z (0.0 .. 0.175m)
    add_box("BladeL", +0.014, 0.0, 0.088, 0.009, 0.022, 0.176, M["copper"], objs, bevel=0.002)
    add_box("BladeR", -0.014, 0.0, 0.088, 0.009, 0.022, 0.176, M["copper"], objs, bevel=0.002)
    # Cross bridge + chunky insulated red/yellow industrial T-pull handle jutting toward -Y
    add_box("CrossBar", 0.0, -0.012, 0.168, 0.052, 0.024, 0.022, M["dark"], objs, bevel=0.004)
    add_cyl("PullStem", 0.0, -0.044, 0.168, 0.010, 0.010, 0.062, M["dark"], objs, segs=12, axis="Y")
    add_cyl("PullGrip", 0.0, -0.074, 0.168, 0.015, 0.015, 0.064, M["hazard"], objs, segs=14, axis="X")
    export_prop(objs, OUT_DIR / "SM_V33_KnifeSwitch.fbx")


# 12. Foreground Held 3D Yellow/Charcoal Insulation Megohmmeter + Brass Probe Prod
#     Local origin (0,0,0) = exact dial needle pivot! Probe brass tip at local (0, +0.20, +0.21) UE meters.
def build_megohm_probe():
    clear_scene()
    M = make_mats()
    objs = []
    # Ruggedized yellow-boot + charcoal handheld meter body below/around dial pivot (0,0,0)
    add_box("YellowBoot", 0.0, 0.032, 0.01, 0.21, 0.064, 0.25, M["hazard"], objs, bevel=0.014)
    add_box("DarkFace", 0.0, 0.010, 0.01, 0.184, 0.036, 0.224, M["dark"], objs, bevel=0.008)
    # Meter window bezel & upright crisp Megohm dial quad (center at Z=+0.052, needle pivot at Z=0.0!)
    add_box("WindowRim", 0.0, -0.006, 0.052, 0.166, 0.014, 0.112, M["chassis"], objs, bevel=0.004)
    add_display_quad("MegohmDial", 0.0, -0.014, 0.052, 0.156, 0.098, "-Y", M["megohm_dial"], objs)
    # Rotary range selector knob below dial
    add_cyl("RangeDial", 0.0, -0.012, -0.052, 0.028, 0.024, 0.020, M["chassis"], objs, segs=18, axis="Y")
    add_box("RangeBar", 0.0, -0.024, -0.052, 0.008, 0.008, 0.044, M["chrome"], objs)
    # Red & Black test jack sockets
    add_cyl("JackRed", +0.058, -0.012, -0.065, 0.012, 0.012, 0.018, M["red_glow"], objs, segs=14, axis="Y")
    add_cyl("JackBlk", -0.058, -0.012, -0.065, 0.012, 0.012, 0.018, M["dark"], objs, segs=14, axis="Y")

    # Extending insulated red/brass probe wand reaching forward (+Y) & gently upward (+Z) right onto the copper lug!
    # Local tip at (0.0, +0.240, +0.150) -> when probe body sits at (LugX, 238.4, 123.5) fully above HUD, tip hits (LugX, 262.4, 138.5)!
    add_strut("ProbeGrip", (0.0, 0.03, 0.095), (0.0, 0.135, 0.125), 0.015, M["red_glow"], objs, segs=14)
    add_strut("ProbeGuard", (0.0, 0.130, 0.123), (0.0, 0.148, 0.128), 0.022, M["dark"], objs, segs=14)
    add_strut("ProbeTip", (0.0, 0.146, 0.128), (0.0, 0.240, 0.150), 0.006, M["brass"], objs, segs=10)
    export_prop(objs, OUT_DIR / "SM_V33_MegohmProbe.fbx")


# 13. Sculpted Jagged 3D Blue-White Electric Micro-Arc Spark Cluster
def build_arc_spark():
    clear_scene()
    M = make_mats()
    objs = []
    # Central plasma flash core
    add_cyl("Core", 0.0, 0.0, 0.0, 0.022, 0.014, 0.036, M["arc_spark"], objs, segs=12, axis="Y")
    # 5 jagged branching lightning bolts radiating around the contact lug!
    branches = [
        [(0.0, 0.0, 0.0), (0.035, -0.020, 0.042), (0.072, -0.032, 0.018), (0.105, -0.048, 0.058)],
        [(0.0, 0.0, 0.0), (-0.032, -0.018, 0.036), (-0.068, -0.040, 0.064), (-0.098, -0.028, 0.040)],
        [(0.0, 0.0, 0.0), (0.022, -0.026, -0.038), (0.058, -0.042, -0.068), (0.082, -0.030, -0.095)],
        [(0.0, 0.0, 0.0), (-0.028, -0.024, -0.032), (-0.064, -0.046, -0.056), (-0.092, -0.054, -0.022)],
        [(0.0, 0.0, 0.0), (0.008, -0.045, 0.024), (-0.014, -0.075, -0.012), (0.018, -0.098, 0.028)],
    ]
    for bi, pts in enumerate(branches):
        for si in range(len(pts) - 1):
            r = 0.0075 - si * 0.0018
            add_strut(f"Arc_{bi}_{si}", pts[si], pts[si + 1], max(0.0025, r), M["arc_spark"], objs, segs=6)
    export_prop(objs, OUT_DIR / "SM_V33_ArcSpark.fbx")


if __name__ == "__main__":
    print("=== Building 13 v3.3 Phase 2 Precision 3D Mechanical Props ===")
    build_dist_slot_housing()
    build_maint_cell()
    build_lock_beacon()
    build_tape_deck_top()
    build_tape_reel_small()
    build_hyd_twin_rig()
    build_fluid_column()
    build_gauge_dial()
    build_gauge_needle()
    build_pwr_busbar_rig()
    build_knife_switch()
    build_megohm_probe()
    build_arc_spark()
    print("=== ALL 13 v3.3 MESHES EXPORTED CLEANLY ===")
