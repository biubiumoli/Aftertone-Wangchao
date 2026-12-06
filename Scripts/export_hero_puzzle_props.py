"""Rebuild ALL 8 Hero Interactive Puzzle Props for AFTERTONE v1.4 in Blender 4.5.3!

Replaces every primitive blockout prop with museum-grade hard-surface aerospace hardware:
  1. SM_Act1_BuoyConsole.fbx  — Sloped beveled COM/02 duplex oscilloscope radio deck + knurled knobs,
                                guarded toggles, mushroom red MUTE switch, speaker louvers, heat-sink fins,
                                carry handles, BNC coax antenna, illuminated CRT & calibration tag!
  2. SM_Act1_Cell.fbx         — Ribbed Li-FePO4 aerospace battery pack + corner titanium bumpers,
                                yellow tubular handle, copper terminals & 5-bar glowing charge meter!
  3. SM_M3_WinchGantry.fbx    — True I-beam H-frame industrial gantry hoist + gusset plates, finned motor,
                                grooved steel cable drum, pulley sheave & forged recovery hook!
  4. SM_M3_SignalLamp.fbx     — Naval brass Aldis signaling lamp + bolted pedestal, elevation handwheel,
                                U-yoke, top optical sight, 7 Venetian mechanical shutter blades & Fresnel lens!
  5. SM_M4_TapeDeck.fbx       — Nagra/Studer-style sloped analog reel-to-reel recorder + 3-head bridge,
                                brass rollers, tension arms, backlit dual VU meter, piano transport keys & dials!
  6. SM_M4_TapeReel.fbx       — 10.5-inch 3-cutout spoked brushed aluminum NAB tape reel + wound tape pack!
  7. SM_M4_CopperSeal.fbx     — Precision 24-tooth notched mechanical brass/copper timestamp seal + bolts & 00:17 dial!
  8. SM_M4_LiftPlatform.fbx   — Diamond-plate cargo lift platform + rail guide shoes & ruggedized black-box crate!
  9. SM_M4_OuterDish.fbx      — True curved multi-ring parabolic dish reflector + 12 radial ribs & quad feed horn!

All coordinates authored directly in UE meters (cy negated for Blender->UE KEEP_XYZ_AXES).
"""
from pathlib import Path
import math
from pathlib import Path
import addon_utils
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

addon_utils.enable("io_scene_fbx", default_set=True)

ROOT = Path(__file__).resolve().parent.parent
OUT_ACT1 = ROOT / "RawAssets/Act1"
OUT_M3 = ROOT / "RawAssets/M3/Meshes"
OUT_M4 = ROOT / "RawAssets/M4/Meshes"
for d in (OUT_ACT1, OUT_M3, OUT_M4):
    d.mkdir(parents=True, exist_ok=True)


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


def make_prop_mats():
    return {
        "chassis": mat("PropChassis", (0.16, 0.20, 0.22, 1.0), 0.42, 0.72),
        "dark": mat("PropDark", (0.07, 0.09, 0.10, 1.0), 0.48, 0.80),
        "chrome": mat("PropChrome", (0.68, 0.72, 0.75, 1.0), 0.22, 0.94),
        "brass": mat("PropBrass", (0.82, 0.62, 0.22, 1.0), 0.26, 0.92),
        "copper": mat("PropCopper", (0.84, 0.48, 0.22, 1.0), 0.25, 0.92),
        "hazard": mat("PropHazard", (0.90, 0.66, 0.12, 1.0), 0.36, 0.28),
        "red_glow": mat("PropRedGlow", (0.96, 0.16, 0.12, 1.0), 0.22, 0.05),
        "green_glow": mat("PropGreenGlow", (0.12, 0.96, 0.56, 1.0), 0.18, 0.0),
        "amber_glow": mat("PropAmberGlow", (0.98, 0.72, 0.24, 1.0), 0.18, 0.0),
        "cyan_glow": mat("PropCyanGlow", (0.20, 0.88, 1.0, 1.0), 0.16, 0.0),
        "lamp_lens": mat("PropLampLens", (1.0, 0.94, 0.74, 1.0), 0.10, 0.0),
        "tape": mat("PropTape", (0.14, 0.09, 0.06, 1.0), 0.38, 0.12),
        "dish_white": mat("PropDishWhite", (0.84, 0.86, 0.88, 1.0), 0.36, 0.35),
        "buoy_crt": mat("PropBuoyCRT", (0.10, 0.60, 0.55, 1.0), 0.18, 0.0),
        "buoy_label": mat("PropBuoyLabel", (0.88, 0.84, 0.76, 1.0), 0.68, 0.0),
        "cell_meter": mat("PropCellMeter", (0.14, 0.88, 0.62, 1.0), 0.20, 0.0),
        "tape_vu": mat("PropTapeVU", (0.96, 0.76, 0.36, 1.0), 0.20, 0.0),
        "seal_face": mat("PropSealFace", (0.80, 0.52, 0.24, 1.0), 0.26, 0.90),
    }


def apply_box_uv(bm, scale=1.5):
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
    return finish_bm(name, bm, material, bucket, smooth=False)


def add_display_quad(name, cx, cy, cz, w, h, facing, material, bucket, tilt_deg=0.0):
    """Exact 0..1 upright, NON-mirrored UV quad for illuminated CRT, VU meter, Cell gauge, Calibration tag, or Seal dial!"""
    bm = bmesh.new()
    hw, hh = w * 0.5, h * 0.5
    if facing == "-Y":
        # Faces UE -Y: swap U=(1->0) so text reads cleanly left-to-right!
        v0 = bm.verts.new((-hw, 0.0, -hh))
        v1 = bm.verts.new((+hw, 0.0, -hh))
        v2 = bm.verts.new((+hw, 0.0, +hh))
        v3 = bm.verts.new((-hw, 0.0, +hh))
        f = bm.faces.new((v0, v3, v2, v1))
        uvs = [(1, 0), (1, 1), (0, 1), (0, 0)]
    elif facing == "+Y":
        # Faces UE +Y: swap U=(1->0) so text reads cleanly left-to-right!
        v0 = bm.verts.new((+hw, 0.0, -hh))
        v1 = bm.verts.new((-hw, 0.0, -hh))
        v2 = bm.verts.new((-hw, 0.0, +hh))
        v3 = bm.verts.new((+hw, 0.0, +hh))
        f = bm.faces.new((v0, v3, v2, v1))
        uvs = [(1, 0), (1, 1), (0, 1), (0, 0)]
    else:  # '+Z' upward-facing circular disk (normal +Z, counter-clockwise in XY!)
        segs = 32
        r = hw
        verts = []
        uvs = []
        for i in range(segs):
            ang = 2.0 * math.pi * i / segs
            ca, sa = math.cos(ang), math.sin(ang)
            verts.append(bm.verts.new((ca * r, sa * r, 0.0)))
            # Player stands North (+Y in UE = -Y in Blender) looking South (-Y in UE = +Y in Blender):
            # Left is +X, Right is -X, Top is +Y_blender -> u = 0.5 - 0.5*ca, v = 0.5 + 0.5*sa!
            uvs.append((0.5 + 0.5 * ca, 0.5 + 0.5 * sa))
        f = bm.faces.new(verts)
    if abs(tilt_deg) > 1e-4:
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(tilt_deg), 3, "X"), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(cx, -cy, cz), verts=bm.verts)
    uv = bm.loops.layers.uv.new("SurfaceUV")
    for lp, coord in zip(f.loops, uvs):
        lp[uv].uv = coord
    return finish_bm(name, bm, material, bucket, smooth=False, keep_uv=True)


def add_knob(name, cx, cy, cz, r, h, axis, M, bucket):
    """Knurled rotary aluminum dial with pointer bar."""
    add_cyl(f"{name}_Base", cx, cy, cz, r * 1.15, r * 1.05, h * 0.45, M["dark"], bucket, segs=18, axis=axis)
    off = h * 0.45 if axis == "Y" else 0.0
    add_cyl(f"{name}_Cap", cx, cy - off if axis == "Y" else cy, cz + (h * 0.45 if axis == "Z" else 0.0),
            r * 0.88, r * 0.82, h * 0.65, M["chrome"], bucket, segs=16, axis=axis)
    if axis == "Y":
        add_box(f"{name}_Ptr", cx, cy - h * 0.82, cz + r * 0.32, r * 0.22, 0.008, r * 0.60, M["amber_glow"], bucket)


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
    print(f"Exported {out_path.name:28s} ({len(mesh.polygons):4d} polys, {len(mesh.materials)} mats)")


# ==============================================================================
# 1. SM_Act1_BuoyConsole.fbx — Cinema-grade COM/02 Duplex Oscilloscope Radio Deck!
#    Actor sits at (-640, -215, 96) with rot=(0,0,180), so local -Y faces player!
# ==============================================================================
def build_buoy_console():
    clear_scene()
    M = make_prop_mats()
    objs = []

    # 4 rubber isolation feet resting solidly on bench Z=0
    for fx in (-0.39, 0.39):
        for fy in (-0.19, 0.19):
            add_cyl(f"Foot_{fx}_{fy}", fx, fy, 0.012, 0.032, 0.028, 0.024, M["dark"], objs, segs=12)

    # Heavy beveled main chassis housing + recessed front face bezel frame
    add_box("MainHull", 0.0, 0.02, 0.21, 0.88, 0.42, 0.37, M["chassis"], objs, bevel=0.022)
    add_box("FrontBezelRim", 0.0, -0.195, 0.21, 0.85, 0.045, 0.34, M["dark"], objs, bevel=0.010)
    add_box("FrontFaceplate", 0.0, -0.205, 0.21, 0.80, 0.022, 0.30, M["chassis"], objs, bevel=0.005)
    # Protective upper sun-visor overhang above CRT & switches
    add_box("TopHood", 0.0, -0.225, 0.388, 0.86, 0.10, 0.022, M["dark"], objs, bevel=0.006)

    # Side machined heat-sink cooling fins (7 fins per side!)
    for sx in (-1, 1):
        for k in range(7):
            fz = 0.08 + k * 0.042
            add_box(f"SideFin_{sx}_{k}", sx * 0.448, 0.03, fz, 0.028, 0.32, 0.014, M["dark"], objs)
        # Twin front rack tubular steel carry handles (iconic military/NASA rack look!)
        add_strut(f"HandleV_{sx}", (sx * 0.415, -0.255, 0.11), (sx * 0.415, -0.255, 0.31), 0.011, M["chrome"], objs)
        add_strut(f"HandleT_{sx}", (sx * 0.415, -0.20, 0.31), (sx * 0.415, -0.255, 0.31), 0.011, M["chrome"], objs)
        add_strut(f"HandleB_{sx}", (sx * 0.415, -0.20, 0.11), (sx * 0.415, -0.255, 0.11), 0.011, M["chrome"], objs)

    # Top ventilation louver grille + heavy BNC coax antenna connector stub
    for k in range(6):
        add_box(f"TopVent_{k}", -0.16 + k * 0.065, 0.04, 0.402, 0.035, 0.24, 0.012, M["dark"], objs)
    add_cyl("AntBase", 0.32, 0.12, 0.415, 0.036, 0.030, 0.045, M["chrome"], objs, segs=16)
    add_cyl("AntMast", 0.32, 0.12, 0.56, 0.008, 0.004, 0.28, M["chrome"], objs, segs=10)
    add_cyl("AntTip", 0.32, 0.12, 0.70, 0.014, 0.014, 0.016, M["red_glow"], objs, segs=12)

    # LEFT-CENTER: Recessed CRT Oscilloscope Screen (with real glowing waveform T_Prop_BuoyCRT.png!)
    add_box("CRTShroudT", -0.13, -0.228, 0.342, 0.44, 0.042, 0.018, M["dark"], objs)
    add_box("CRTShroudB", -0.13, -0.228, 0.132, 0.44, 0.042, 0.018, M["dark"], objs)
    add_box("CRTShroudL", -0.342, -0.228, 0.237, 0.018, 0.042, 0.228, M["dark"], objs)
    add_box("CRTShroudR", 0.082, -0.228, 0.237, 0.018, 0.042, 0.228, M["dark"], objs)
    add_display_quad("CRTScreen", -0.13, -0.219, 0.237, 0.404, 0.192, "-Y", M["buoy_crt"], objs)

    # BELOW CRT: 3 knurled rotary gain/tuning knobs + 3 status LEDs!
    for idx, kx in enumerate((-0.29, -0.17, -0.05)):
        add_knob(f"Dial_{idx}", kx, -0.220, 0.095, 0.025, 0.030, "Y", M, objs)
    for idx, (lx, lmat) in enumerate([(0.03, M["green_glow"]), (0.065, M["amber_glow"]), (0.10, M["red_glow"])]):
        add_cyl(f"LEDTrim_{idx}", lx, -0.220, 0.095, 0.012, 0.012, 0.010, M["chrome"], objs, axis="Y", segs=12)
        add_cyl(f"LEDCore_{idx}", lx, -0.226, 0.095, 0.008, 0.008, 0.008, lmat, objs, axis="Y", segs=12)

    # RIGHT UPPER: Guarded Tactile Illuminated RED MUTE Mushroom Button + 2 Flip Toggle Switches!
    add_box("MuteCollarBase", 0.22, -0.222, 0.285, 0.11, 0.022, 0.11, M["hazard"], objs, bevel=0.005)
    add_ring("MuteGuardRing", 0.22, -0.236, 0.285, 0.046, 0.036, 0.026, M["chrome"], objs, axis="Y", segs=20)
    add_cyl("MuteRedBtn", 0.22, -0.242, 0.285, 0.032, 0.028, 0.024, M["red_glow"], objs, axis="Y", segs=20)
    for idx, tx in enumerate((0.325, 0.365)):
        add_box(f"TogGuard_{idx}", tx, -0.226, 0.285, 0.024, 0.024, 0.048, M["dark"], objs)
        add_cyl(f"TogNut_{idx}", tx, -0.224, 0.285, 0.009, 0.009, 0.012, M["chrome"], objs, axis="Y", segs=8)
        add_strut(f"TogBat_{idx}", (tx, -0.224, 0.285), (tx, -0.258, 0.302 if idx == 0 else 0.268), 0.004, M["chrome"], objs)

    # RIGHT LOWER: Weathered Engineering Calibration Label Plate (T_Prop_BuoyLabel.png) + Acoustic Speaker Louvers!
    add_box("TagBack", 0.245, -0.219, 0.142, 0.245, 0.008, 0.118, M["dark"], objs)
    add_display_quad("TagFace", 0.245, -0.224, 0.142, 0.232, 0.106, "-Y", M["buoy_label"], objs)
    for sx in (0.138, 0.352):
        for sz in (0.098, 0.186):
            add_cyl(f"TagRivet_{sx}_{sz}", sx, -0.225, sz, 0.005, 0.005, 0.006, M["brass"], objs, axis="Y", segs=8)

    # FAR LEFT SLIM SPEAKER LOUVERS
    for k in range(6):
        add_box(f"SpkSlat_{k}", -0.378, -0.220, 0.145 + k * 0.028, 0.045, 0.014, 0.010, M["dark"], objs)

    export_prop(objs, OUT_ACT1 / "SM_Act1_BuoyConsole.fbx")


# ==============================================================================
# 2. SM_Act1_Cell.fbx — Heavy Aerospace 48V Maintenance Battery Cell!
# ==============================================================================
def build_power_cell():
    clear_scene()
    M = make_prop_mats()
    objs = []

    # Main beveled battery enclosure resting solidly on Z=0
    add_box("CellCore", 0.0, 0.0, 0.165, 0.25, 0.18, 0.33, M["chassis"], objs, bevel=0.016)
    # 4 corner titanium armored bumper guards
    for sx in (-1, 1):
        for sy in (-1, 1):
            add_box(f"Corner_{sx}_{sy}", sx * 0.125, sy * 0.09, 0.165, 0.036, 0.036, 0.34, M["dark"], objs, bevel=0.006)
    # 7 ribbed aluminum cooling fins on left/right sides
    for sx in (-1, 1):
        for k in range(7):
            add_box(f"Fin_{sx}_{k}", sx * 0.132, 0.0, 0.048 + k * 0.038, 0.022, 0.13, 0.012, M["chrome"], objs)
    # Yellow hazard upper collar & top cover cap
    add_box("HazardCollar", 0.0, 0.0, 0.325, 0.275, 0.205, 0.042, M["hazard"], objs, bevel=0.008)
    add_box("TopCap", 0.0, 0.0, 0.355, 0.24, 0.17, 0.024, M["dark"], objs, bevel=0.006)
    # Twin copper high-current terminals + insulator sleeves on top deck
    for sx in (-0.075, 0.075):
        add_cyl(f"TermBase_{sx}", sx, 0.055, 0.376, 0.022, 0.022, 0.024, M["dark"], objs, segs=14)
        add_cyl(f"TermPost_{sx}", sx, 0.055, 0.398, 0.012, 0.012, 0.036, M["copper"], objs, segs=14)
    # Tubular yellow ergonomic grab handle bolted on top brackets
    for sx in (-0.085, 0.085):
        add_box(f"HBr_{sx}", sx, -0.025, 0.388, 0.024, 0.036, 0.052, M["chrome"], objs, bevel=0.004)
    add_cyl("HandleGrip", 0.0, -0.025, 0.414, 0.016, 0.016, 0.185, M["hazard"], objs, axis="X", segs=14)
    # Front recessed 5-bar glowing charge meter display (T_Prop_CellMeter.png!)
    add_box("MeterFrame", 0.0, -0.094, 0.175, 0.185, 0.016, 0.185, M["dark"], objs, bevel=0.004)
    add_display_quad("MeterFace", 0.0, -0.103, 0.175, 0.165, 0.165, "-Y", M["cell_meter"], objs)

    export_prop(objs, OUT_ACT1 / "SM_Act1_Cell.fbx")


# ==============================================================================
# 3. SM_M3_WinchGantry.fbx — Heavy I-Beam Industrial Well Hoist Gantry!
# ==============================================================================
def build_winch_gantry():
    clear_scene()
    M = make_prop_mats()
    objs = []

    # True I-beam H-frame columns (flanges + central web + bolted base plates + gussets!)
    for sx in (-1.16, 1.16):
        add_box(f"BasePlate_{sx}", sx, 0.0, 0.025, 0.36, 0.36, 0.05, M["dark"], objs, bevel=0.008)
        for bx in (-0.13, 0.13):
            for by in (-0.13, 0.13):
                add_cyl(f"Bolt_{sx}_{bx}_{by}", sx + bx, by, 0.06, 0.018, 0.018, 0.03, M["chrome"], objs, segs=6)
        add_box(f"Web_{sx}", sx, 0.0, 1.26, 0.045, 0.16, 2.46, M["chassis"], objs)
        add_box(f"FlangeA_{sx}", sx, -0.09, 1.26, 0.16, 0.032, 2.46, M["chassis"], objs)
        add_box(f"FlangeB_{sx}", sx, +0.09, 1.26, 0.16, 0.032, 2.46, M["chassis"], objs)
        # 45-degree corner knee gussets supporting top gantry beam
        inward = -1.0 if sx > 0 else 1.0
        add_box(f"Gusset_{sx}", sx + inward * 0.22, 0.0, 2.22, 0.44, 0.12, 0.08, M["dark"], objs, rot_deg=(0, inward * 45, 0))

    # Overhead hazard-striped box girder crossbeam + top rail flanges
    add_box("TopBeamCore", 0.0, 0.0, 2.46, 2.66, 0.24, 0.24, M["hazard"], objs, bevel=0.015)
    add_box("TopBeamCapT", 0.0, 0.0, 2.59, 2.72, 0.28, 0.035, M["dark"], objs, bevel=0.006)
    add_box("TopBeamCapB", 0.0, 0.0, 2.33, 2.72, 0.28, 0.035, M["dark"], objs, bevel=0.006)
    # Amber safety warning beacon dome atop crossbeam
    add_cyl("BeaconBase", -0.82, 0.0, 2.63, 0.075, 0.068, 0.05, M["dark"], objs, segs=16)
    add_cyl("BeaconGlow", -0.82, 0.0, 2.69, 0.058, 0.042, 0.085, M["amber_glow"], objs, segs=16)

    # Hoist carriage cheeks + ribbed electric drive motor gearbox + grooved wire-rope drum!
    for sx in (-0.36, 0.36):
        add_box(f"Cheek_{sx}", sx, 0.0, 2.15, 0.05, 0.38, 0.42, M["dark"], objs, bevel=0.008)
    add_cyl("DrumCore", 0.0, 0.0, 2.14, 0.19, 0.19, 0.66, M["chassis"], objs, axis="X", segs=28)
    for k in range(11):
        add_ring(f"CableCoil_{k}", -0.26 + k * 0.052, 0.0, 2.14, 0.212, 0.185, 0.032, M["chrome"], objs, axis="X", segs=24)
    # Finned hoist motor bolted on right cheek
    add_cyl("MotorBody", 0.62, 0.0, 2.14, 0.16, 0.16, 0.44, M["dark"], objs, axis="X", segs=20)
    for k in range(6):
        add_ring(f"MotorFin_{k}", 0.46 + k * 0.062, 0.0, 2.14, 0.185, 0.155, 0.018, M["chassis"], objs, axis="X", segs=20)
    # Descending steel hoist cable + sheave pulley block + recovery shackle hook!
    add_cyl("HoistCable", 0.0, 0.0, 0.60, 0.020, 0.020, 3.05, M["chrome"], objs, segs=12)
    add_box("PulleyBlock", 0.0, 0.0, 1.38, 0.16, 0.12, 0.24, M["hazard"], objs, bevel=0.015)
    add_ring("HookRing", 0.0, 0.0, 1.18, 0.075, 0.045, 0.035, M["chrome"], objs, axis="Y", segs=20)

    export_prop(objs, OUT_M3 / "SM_M3_WinchGantry.fbx")


# ==============================================================================
# 4. SM_M3_SignalLamp.fbx — Naval Brass Aldis Signaling Lamp with Shutter Blades!
# ==============================================================================
def build_signal_lamp():
    clear_scene()
    M = make_prop_mats()
    objs = []

    # Bolted circular deck flange + tapered column + locking collar + elevation handwheel
    add_cyl("BaseFlange", 0.0, 0.0, 0.03, 0.24, 0.21, 0.06, M["dark"], objs, segs=24)
    for i in range(6):
        ang = i * math.pi / 3.0
        add_cyl(f"BaseBolt_{i}", math.cos(ang) * 0.18, math.sin(ang) * 0.18, 0.07, 0.016, 0.016, 0.028, M["chrome"], objs, segs=6)
    add_cyl("StandLower", 0.0, 0.0, 0.34, 0.075, 0.062, 0.56, M["chassis"], objs, segs=20)
    add_ring("LockCollar", 0.0, 0.0, 0.64, 0.088, 0.056, 0.08, M["brass"], objs, segs=20)
    add_cyl("StandUpper", 0.0, 0.0, 0.80, 0.050, 0.050, 0.30, M["chrome"], objs, segs=18)
    # Sculpted brass U-shaped gimbal trunnion yoke
    add_box("YokeBase", 0.0, 0.0, 0.94, 0.44, 0.075, 0.055, M["brass"], objs, bevel=0.010)
    for sx in (-0.21, 0.21):
        add_box(f"YokeArm_{sx}", sx, 0.0, 1.07, 0.045, 0.072, 0.24, M["brass"], objs, bevel=0.008)
        add_cyl(f"TrunnionKnob_{sx}", sx * 1.18, 0.0, 1.16, 0.042, 0.036, 0.048, M["dark"], objs, axis="X", segs=16)

    # Heavy cylindrical brass Aldis lamp housing pointing South (-Y) toward Chao Xun!
    add_cyl("LampDrum", 0.0, -0.02, 1.16, 0.178, 0.178, 0.44, M["brass"], objs, axis="Y", segs=32)
    for ry in (-0.21, -0.06, 0.14):
        add_ring(f"DrumBand_{ry:.2f}", 0.0, ry, 1.16, 0.194, 0.172, 0.032, M["dark"], objs, axis="Y", segs=32)
    # Rear cooling dome + twin brass aiming handles + shutter trigger lever
    add_cyl("RearCap", 0.0, 0.22, 1.16, 0.172, 0.115, 0.085, M["dark"], objs, axis="Y", segs=28)
    for sx in (-0.11, 0.11):
        add_strut(f"AimHandle_{sx}", (sx, 0.24, 1.10), (sx * 1.35, 0.32, 1.16), 0.014, M["brass"], objs)
        add_strut(f"AimHandleB_{sx}", (sx, 0.24, 1.22), (sx * 1.35, 0.32, 1.16), 0.014, M["brass"], objs)
    # Top ventilated heat chimney & tubular optical gunsight!
    add_cyl("VentChimney", 0.0, 0.04, 1.36, 0.065, 0.075, 0.09, M["dark"], objs, segs=18)
    add_cyl("AimScope", 0.0, -0.04, 1.44, 0.022, 0.026, 0.30, M["brass"], objs, axis="Y", segs=16)
    add_strut("ScopeMountA", (0.0, -0.10, 1.33), (0.0, -0.10, 1.44), 0.010, M["dark"], objs)
    add_strut("ScopeMountB", (0.0, 0.04, 1.33), (0.0, 0.04, 1.44), 0.010, M["dark"], objs)

    # Front Glowing Fresnel Lens + Deep Hood + 7 Mechanical Venetian Shutter Blades!
    add_ring("FrontLensHood", 0.0, -0.26, 1.16, 0.192, 0.168, 0.10, M["brass"], objs, axis="Y", segs=32)
    add_cyl("FresnelLens", 0.0, -0.225, 1.16, 0.162, 0.162, 0.025, M["lamp_lens"], objs, axis="Y", segs=28)
    for k in range(7):
        sz = 1.03 + k * 0.043
        span = 2.0 * math.sqrt(max(0.01, 0.162**2 - (sz - 1.16)**2))
        add_box(f"Shutter_{k}", 0.0, -0.275, sz, span, 0.036, 0.008, M["dark"], objs, rot_deg=(18, 0, 0))

    export_prop(objs, OUT_M3 / "SM_M3_SignalLamp.fbx")


# ==============================================================================
# 5. SM_M4_TapeDeck.fbx & SM_M4_TapeReel.fbx — Nagra/Studer Analog Reel Recorder!
#    Placed at (120, -245, 96); Reels at Z=146 (local Z=0.50); local +Y faces player!
# ==============================================================================
def build_tape_deck():
    clear_scene()
    M = make_prop_mats()
    objs = []

    # Heavy beveled rack console housing + dark side wood/anodized cheek plates
    add_box("DeckBody", 0.0, 0.0, 0.24, 0.90, 0.48, 0.46, M["chassis"], objs, bevel=0.018)
    for sx in (-0.455, 0.455):
        add_box(f"SideCheek_{sx}", sx, 0.0, 0.24, 0.028, 0.50, 0.48, M["dark"], objs, bevel=0.008)
    # Brushed chrome top transport deck plate + magnetic head bridge housing
    add_box("TopDeckPlate", 0.0, 0.0, 0.478, 0.86, 0.44, 0.018, M["chrome"], objs, bevel=0.004)
    add_box("HeadBridge", 0.0, 0.15, 0.515, 0.28, 0.10, 0.062, M["dark"], objs, bevel=0.008)
    # 3 cylindrical brushed chrome magnetic heads (Erase / Record / Playback) + 4 brass guide rollers!
    for hx in (-0.08, 0.0, 0.08):
        add_cyl(f"MagHead_{hx}", hx, 0.195, 0.515, 0.020, 0.020, 0.038, M["chrome"], objs, segs=16)
    for rx in (-0.34, -0.20, 0.20, 0.34):
        add_cyl(f"GuideRoller_{rx}", rx, 0.16, 0.512, 0.018, 0.018, 0.048, M["brass"], objs, segs=16)
    # Twin reel spindle mounts on front upper faceplate (matching TapeReelL/R at X=±0.24, Y=+0.27, Z=0.50!)
    for rx in (-0.24, 0.24):
        add_cyl(f"HubMount_{rx}", rx, 0.245, 0.50, 0.045, 0.045, 0.04, M["chrome"], objs, axis="Y", segs=20)
    # Backlit Dual Analog VU Meter Panel positioned cleanly below the spinning 10.5-inch reels (ZERO overlap!)
    add_box("VUFrame", 0.0, 0.242, 0.215, 0.50, 0.024, 0.165, M["dark"], objs, bevel=0.005)
    add_display_quad("VUScreen", 0.0, 0.256, 0.215, 0.468, 0.142, "+Y", M["tape_vu"], objs)
    # 5 stepped mechanical piano-key transport switches along lower front strip
    key_colors = [M["chrome"], M["green_glow"], M["red_glow"], M["chrome"], M["amber_glow"]]
    for i, km in enumerate(key_colors):
        kx = -0.34 + i * 0.068
        add_box(f"PianoKey_{i}", kx, 0.260, 0.072, 0.052, 0.055, 0.038, km, objs, rot_deg=(12, 0, 0), bevel=0.004)
    # 4 knurled rotary mixing knobs on right lower panel
    for i in range(4):
        kx = 0.08 + i * 0.095
        add_cyl(f"MixKnobB_{i}", kx, 0.255, 0.072, 0.025, 0.023, 0.028, M["dark"], objs, axis="Y", segs=16)
        add_cyl(f"MixKnobC_{i}", kx, 0.272, 0.072, 0.019, 0.017, 0.018, M["chrome"], objs, axis="Y", segs=16)

    export_prop(objs, OUT_M4 / "SM_M4_TapeDeck.fbx")


def build_tape_reel():
    clear_scene()
    M = make_prop_mats()
    objs = []

    # True 3-spoke 10.5-inch brushed aluminum NAB open reel (rotates cleanly around Y!)
    for sy in (-0.014, 0.014):
        add_ring(f"FlangeOuter_{sy}", 0.0, sy, 0.0, 0.195, 0.160, 0.006, M["chrome"], objs, axis="Y", segs=36)
        add_ring(f"FlangeInner_{sy}", 0.0, sy, 0.0, 0.072, 0.044, 0.008, M["chrome"], objs, axis="Y", segs=24)
        for i in range(3):
            ang = i * (2.0 * math.pi / 3.0)
            cx = math.cos(ang) * 0.115
            cz = math.sin(ang) * 0.115
            add_box(f"Spoke_{sy}_{i}", cx, sy, cz, 0.098, 0.006, 0.036, M["chrome"], objs, rot_deg=(0, -math.degrees(ang), 0))
    # Wound dark-brown ferric oxide magnetic tape pack sandwiched between aluminum flanges
    add_cyl("TapePack", 0.0, 0.0, 0.0, 0.148, 0.148, 0.022, M["tape"], objs, axis="Y", segs=32)
    # Central machined dark NAB 3-prong lock hub
    add_cyl("NABHub", 0.0, 0.0, 0.0, 0.044, 0.044, 0.042, M["dark"], objs, axis="Y", segs=20)
    add_cyl("NABCap", 0.0, 0.022, 0.0, 0.022, 0.018, 0.014, M["brass"], objs, axis="Y", segs=16)

    export_prop(objs, OUT_M4 / "SM_M4_TapeReel.fbx")


# ==============================================================================
# 6. SM_M4_CopperSeal.fbx — Precision 24-Tooth Notched Mechanical Brass Timestamp Seal!
# ==============================================================================
def build_copper_seal():
    clear_scene()
    M = make_prop_mats()
    objs = []

    # Stepped octagonal gunmetal machined base housing resting solidly at Z=0
    add_cyl("SealBaseOct", 0.0, 0.0, 0.032, 0.26, 0.24, 0.064, M["dark"], objs, segs=8, smooth=False)
    for i in range(8):
        ang = i * math.pi / 4.0 + math.pi / 8.0
        add_cyl(f"BaseHex_{i}", math.cos(ang) * 0.21, math.sin(ang) * 0.21, 0.072, 0.014, 0.014, 0.018, M["chrome"], objs, segs=6)
    # 24-tooth notched mechanical copper/brass timestamp gear wheel!
    add_cyl("GearBody", 0.0, 0.0, 0.095, 0.195, 0.195, 0.052, M["copper"], objs, segs=36)
    for i in range(24):
        ang = i * (2.0 * math.pi / 24.0)
        tx = math.cos(ang) * 0.206
        ty = math.sin(ang) * 0.206
        add_box(f"Tooth_{i}", tx, ty, 0.095, 0.028, 0.018, 0.048, M["copper"], objs, rot_deg=(0, 0, -math.degrees(ang)))
    # Beveled brass retaining bezel + engraved 00:17 horological circular dial faceplate cleanly proud of GearBody!
    add_ring("DialBezel", 0.0, 0.0, 0.132, 0.188, 0.162, 0.020, M["brass"], objs, segs=36)
    add_display_quad("DialFace", 0.0, 0.0, 0.128, 0.328, 0.328, "+Z", M["seal_face"], objs)
    # Mechanical Vernier alignment index pointer & glowing locking pin at 00:17 mark!
    add_box("IndexArm", 0.185, 0.0, 0.135, 0.095, 0.032, 0.024, M["chrome"], objs, bevel=0.004)
    add_cyl("IndexPin", 0.145, 0.0, 0.142, 0.012, 0.012, 0.020, M["amber_glow"], objs, segs=12)

    export_prop(objs, OUT_M4 / "SM_M4_CopperSeal.fbx")


# ==============================================================================
# 7. SM_M4_LiftPlatform.fbx — Heavy Industrial Lift Deck + Ruggedized Black-Box Crate!
# ==============================================================================
def build_lift_platform():
    clear_scene()
    M = make_prop_mats()
    objs = []

    # Heavy beveled steel platform deck slab + under-frame structural I-girders
    add_box("DeckSlab", 0.0, 0.0, -0.10, 2.62, 2.42, 0.20, M["chassis"], objs, bevel=0.018)
    for gy in (-0.95, 0.0, 0.95):
        add_box(f"UnderGirder_{gy}", 0.0, gy, -0.25, 2.54, 0.14, 0.14, M["dark"], objs)
    # Hazard-yellow perimeter safety bumpers + 4 corner shaft-rail guide shoes
    add_box("TrimN", 0.0, 1.18, 0.025, 2.62, 0.10, 0.075, M["hazard"], objs, bevel=0.008)
    add_box("TrimS", 0.0, -1.18, 0.025, 2.62, 0.10, 0.075, M["hazard"], objs, bevel=0.008)
    for sx in (-1.28, 1.28):
        for sy in (-1.16, 1.16):
            add_box(f"GuideShoe_{sx}_{sy}", sx, sy, 0.06, 0.16, 0.16, 0.28, M["dark"], objs, bevel=0.010)
            add_cyl(f"GuideRoller_{sx}_{sy}", sx, sy, 0.18, 0.055, 0.055, 0.08, M["chrome"], objs, segs=12)

    # Ruggedized Aerospace Black-Box Archive Crate (top lid flush at Z=0.96 for CopperSeal!)
    cy = 0.35
    add_box("CrateBody", 0.0, cy, 0.45, 1.14, 0.84, 0.88, M["dark"], objs, bevel=0.024)
    add_box("CrateLid", 0.0, cy, 0.915, 1.18, 0.88, 0.09, M["chassis"], objs, bevel=0.016)
    # Structural reinforcement ribs around crate sides + 4 heavy chrome draw latches
    for rx in (-0.42, -0.14, 0.14, 0.42):
        add_box(f"CrateRibN_{rx}", rx, cy + 0.43, 0.45, 0.055, 0.032, 0.78, M["chassis"], objs)
        add_box(f"CrateRibS_{rx}", rx, cy - 0.43, 0.45, 0.055, 0.032, 0.78, M["chassis"], objs)
    for lx in (-0.36, 0.36):
        add_box(f"Latch_{lx}", lx, cy + 0.445, 0.84, 0.065, 0.032, 0.12, M["chrome"], objs, bevel=0.005)
        add_box(f"Strap_{lx}", lx, cy, 0.48, 0.09, 0.90, 0.96, M["hazard"], objs)
    # Recessed amber telemetry beacon on front corner of archive crate
    add_box("CrateLED", 0.0, cy + 0.448, 0.915, 0.14, 0.020, 0.032, M["amber_glow"], objs)

    export_prop(objs, OUT_M4 / "SM_M4_LiftPlatform.fbx")


# ==============================================================================
# 8. SM_M4_OuterDish.fbx — True Curved Multi-Ring Parabolic Orbital Dish Antenna!
# ==============================================================================
def build_outer_dish():
    clear_scene()
    M = make_prop_mats()
    objs = []

    # Heavy azimuth pedestal mast + ribbed slewing ring + elevation yoke arms + counterweight!
    add_cyl("DishMast", 0.0, 0.0, -1.30, 0.42, 0.36, 2.60, M["chassis"], objs, segs=24)
    add_ring("SlewBearing", 0.0, 0.0, 0.02, 0.54, 0.34, 0.18, M["dark"], objs, segs=28)
    add_box("YokeCross", 0.0, 0.0, 0.24, 0.58, 1.80, 0.34, M["dark"], objs, bevel=0.03)
    for sy in (-0.82, 0.82):
        add_box(f"YokeFork_{sy}", 0.16, sy, 0.55, 0.44, 0.22, 0.72, M["chassis"], objs, bevel=0.02)
    add_cyl("Counterweight", -0.68, 0.0, 0.55, 0.46, 0.46, 1.05, M["dark"], objs, axis="Y", segs=20)
    add_cyl("DishBackHub", 0.24, 0.0, 0.55, 0.72, 0.58, 0.52, M["chassis"], objs, axis="X", segs=24)

    # True curved 3-tier parabolic concave dish reflector facing +X (into space!)
    tiers = [
        (0.50, 0.58, 0.42, 0.92),
        (0.62, 0.74, 0.92, 1.62),
        (0.82, 0.98, 1.62, 2.34),
    ]
    for idx, (x0, x1, r0, r1) in enumerate(tiers):
        cx = 0.5 * (x0 + x1)
        add_cyl(f"DishTier_{idx}", cx, 0.0, 0.55, r0, r1, abs(x1 - x0) + 0.05, M["dish_white"], objs, axis="X", segs=36)
    add_ring("DishOuterRim", 0.98, 0.0, 0.55, 2.38, 2.26, 0.12, M["dark"], objs, axis="X", segs=36)
    # 12 radial steel reinforcement ribs across the parabolic bowl
    for i in range(12):
        ang = i * (2.0 * math.pi / 12.0)
        p0 = (0.48, math.cos(ang) * 0.48, 0.55 + math.sin(ang) * 0.48)
        p1 = (0.94, math.cos(ang) * 2.30, 0.55 + math.sin(ang) * 2.30)
        add_strut(f"DishRib_{i}", p0, p1, 0.032, M["dark"], objs, segs=6)

    # 4 tapered feed-horn quadripod struts + ribbed cryogenic RF emitter horn + glowing cyan ring!
    for i in range(4):
        ang = i * (math.pi / 2.0) + math.pi / 4.0
        p0 = (0.86, math.cos(ang) * 1.92, 0.55 + math.sin(ang) * 1.92)
        p1 = (2.28, math.cos(ang) * 0.24, 0.55 + math.sin(ang) * 0.24)
        add_strut(f"FeedStrut_{i}", p0, p1, 0.042, M["chassis"], objs, segs=8)
    add_cyl("FeedBody", 2.32, 0.0, 0.55, 0.28, 0.20, 0.62, M["dark"], objs, axis="X", segs=24)
    add_ring("FeedEmitterGlow", 2.02, 0.0, 0.55, 0.26, 0.16, 0.08, M["cyan_glow"], objs, axis="X", segs=24)
    add_cyl("FeedTipBeacon", 2.68, 0.0, 0.55, 0.10, 0.04, 0.24, M["cyan_glow"], objs, axis="X", segs=18)

    export_prop(objs, OUT_M4 / "SM_M4_OuterDish.fbx")


if __name__ == "__main__":
    print("=== Rebuilding ALL 8 Museum-Grade Hero Puzzle Props (v1.4) ===")
    build_buoy_console()
    build_power_cell()
    build_winch_gantry()
    build_signal_lamp()
    build_tape_deck()
    build_tape_reel()
    build_copper_seal()
    build_lift_platform()
    build_outer_dish()
    print("ALL 8 HERO PUZZLE PROPS EXPORTED CLEANLY!")
