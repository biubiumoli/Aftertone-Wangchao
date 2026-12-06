"""Build cinema-grade hard-surface aerospace exterior spacecraft for AFTERTONE v1.3 in Blender 4.5.3:
  1. SM_Dock_Lifeboat.fbx   — Coaxial orbital recovery lifeboat (matches intro_s02_axial.mp4!)
     * Segmented cylindrical pressure hull, beveled service ribs, gold Kapton thermal foil collar,
       conical crew cabin with armored cockpit frame + warm amber glow, coaxial metallic docking
       ring with 6 guide petals + green lock beacons, 4 quad RCS thruster pods, deployed twin
       segmented solar arrays, ribbed gimballed aft engine bell + blue-cyan ion glow!
  2. SM_ChaoXun_Tender.fbx  — Heavy orbital cargo tug & tender "潮汛号" (matches ferry_tender.mp4!)
     * Exposed diagonal space-frame truss spine, chamfered multi-pane forward command bridge with
       warm amber interior light + searchlights + sensor arrays, 6 ribbed pressurized cylindrical
       cargo pods with gold Kapton wraps & hazard straps, twin ventral grapple arms, aft spherical
       propellant tanks + 4 ribbed main thruster bells with cyan ion cores + radiator fins +
       signature emerald-green port/starboard navigation beacons!

Coordinates match original ship bounding boxes & orientations in UE 5.8 (Y long axis, meters,
exported with axis_forward='Y', axis_up='Z', bake_space_transform=True identically to export_m2_act1.py).
"""
from pathlib import Path
import math
from pathlib import Path
import addon_utils
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

addon_utils.enable("io_scene_fbx", default_set=True)

OUT_DIR = (Path(__file__).resolve().parent.parent / "RawAssets/Act1")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0


def mat(name, rgba=(0.4, 0.4, 0.4, 1.0), rough=0.45, metal=0.6):
    m = bpy.data.materials.new(name)
    m.diffuse_color = rgba
    m.roughness = rough
    m.metallic = metal
    return m


def make_materials():
    return {
        "hull": mat("ShipHullCeramic", (0.72, 0.75, 0.78, 1.0), 0.36, 0.28),
        "alloy": mat("ShipAlloy", (0.42, 0.46, 0.50, 1.0), 0.34, 0.84),
        "dark": mat("ShipDarkSteel", (0.12, 0.14, 0.16, 1.0), 0.44, 0.86),
        "gold": mat("ShipGoldFoil", (0.86, 0.60, 0.16, 1.0), 0.24, 0.96),
        "solar": mat("ShipSolarBlue", (0.04, 0.10, 0.28, 1.0), 0.18, 0.65),
        "hazard": mat("ShipHazard", (0.88, 0.64, 0.12, 1.0), 0.38, 0.25),
        "nav_green": mat("ShipNavGreen", (0.14, 0.96, 0.64, 1.0), 0.15, 0.0),
        "cabin_amber": mat("ShipCabinAmber", (0.98, 0.72, 0.30, 1.0), 0.18, 0.0),
        "engine_glow": mat("ShipEngineGlow", (0.28, 0.82, 1.0, 1.0), 0.15, 0.0),
    }


def apply_box_uv(bm, scale=0.65):
    uv = bm.loops.layers.uv.new("SurfaceUV")
    for f in bm.faces:
        axes = sorted(range(3), key=lambda k: abs(f.normal[k]))[:2]
        for lp in f.loops:
            lp[uv].uv = (lp.vert.co[axes[0]] * scale, lp.vert.co[axes[1]] * scale)


def finish_bm(name, bm, material, bucket, smooth=False):
    if smooth:
        for f in bm.faces:
            f.smooth = True
    apply_box_uv(bm)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    mesh.materials.append(material)
    bucket.append(obj)
    return obj


def add_box(name, pos, size, material, bucket, rot_deg=(0, 0, 0), bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
    if any(abs(a) > 1e-4 for a in rot_deg):
        e = Euler([math.radians(a) for a in rot_deg], "XYZ")
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=e.to_matrix(), verts=bm.verts)
    bmesh.ops.translate(bm, vec=pos, verts=bm.verts)
    return finish_bm(name, bm, material, bucket, smooth=False)


def add_cyl(name, pos, r1, r2, depth, material, bucket, segs=32, axis="Y", rot_deg=(0, 0, 0), smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=depth)
    if axis == "Y":
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, "X"), verts=bm.verts)
    elif axis == "X":
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, "Y"), verts=bm.verts)
    if any(abs(a) > 1e-4 for a in rot_deg):
        e = Euler([math.radians(a) for a in rot_deg], "XYZ")
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=e.to_matrix(), verts=bm.verts)
    bmesh.ops.translate(bm, vec=pos, verts=bm.verts)
    return finish_bm(name, bm, material, bucket, smooth=smooth)


def add_ring(name, pos, r_outer, r_inner, depth, material, bucket, segs=32, axis="Y"):
    """True hollow metallic ring (docking collar, engine nozzle shroud, structural rib)."""
    bm = bmesh.new()
    half = depth * 0.5
    v_out_a, v_out_b, v_in_a, v_in_b = [], [], [], []
    for i in range(segs):
        ang = 2.0 * math.pi * i / segs
        ca, sa = math.cos(ang), math.sin(ang)
        v_out_a.append(bm.verts.new((ca * r_outer, sa * r_outer, -half)))
        v_out_b.append(bm.verts.new((ca * r_outer, sa * r_outer, +half)))
        v_in_a.append(bm.verts.new((ca * r_inner, sa * r_inner, -half)))
        v_in_b.append(bm.verts.new((ca * r_inner, sa * r_inner, +half)))
    for i in range(segs):
        j = (i + 1) % segs
        bm.faces.new((v_out_a[i], v_out_a[j], v_out_b[j], v_out_b[i]))
        bm.faces.new((v_in_b[i], v_in_b[j], v_in_a[j], v_in_a[i]))
        bm.faces.new((v_out_b[i], v_out_b[j], v_in_b[j], v_in_b[i]))
        bm.faces.new((v_in_a[i], v_in_a[j], v_out_a[j], v_out_a[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if axis == "Y":
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, "X"), verts=bm.verts)
    elif axis == "X":
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, "Y"), verts=bm.verts)
    bmesh.ops.translate(bm, vec=pos, verts=bm.verts)
    return finish_bm(name, bm, material, bucket, smooth=True)


def add_sphere(name, pos, radius, material, bucket, segs=20):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=segs // 2 + 2, radius=radius)
    bmesh.ops.translate(bm, vec=pos, verts=bm.verts)
    return finish_bm(name, bm, material, bucket, smooth=True)


def add_strut(name, p0, p1, radius, material, bucket, segs=8):
    v0, v1 = Vector(p0), Vector(p1)
    dv = v1 - v0
    length = dv.length
    if length < 1e-4:
        return None
    mid = (v0 + v1) * 0.5
    q = Vector((0, 0, 1)).rotation_difference(dv.normalized())
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=radius, radius2=radius, depth=length)
    bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=q.to_matrix(), verts=bm.verts)
    bmesh.ops.translate(bm, vec=mid, verts=bm.verts)
    return finish_bm(name, bm, material, bucket, smooth=False)


def export_ship(objs, filename):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    obj = bpy.context.object
    obj.name = filename.removesuffix(".fbx")
    mesh = obj.data
    lm = mesh.uv_layers.new(name="LightmapUV")
    mesh.uv_layers.active = lm
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.005, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    mesh.uv_layers.active_index = 0
    out = OUT_DIR / filename
    bpy.ops.export_scene.fbx(
        filepath=str(out),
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
    print(f"Exported {out} ({len(mesh.polygons)} polys, {len(mesh.materials)} materials)")


# ==============================================================================
# 1. SM_Dock_Lifeboat.fbx — Coaxial Orbital Recovery Vehicle (matches intro_s02_axial!)
#    Long axis Y in [-3.15, +3.15], Z centered around +1.10m so outside Dock west window
#    (actor Z=115cm) the capsule & solar wings sit hero-framed right in the viewport!
#    Remember: UE actor has Yaw=90, so local +Y -> UE -X (away from station), local -Y -> UE +X (station airlock)!
#    Wait: let's build the coaxial docking ring on local -Y (facing station airlock!) and aft engine on +Y,
#    with deployed solar wings & dramatic cockpit visible from both sides!
# ==============================================================================
def build_dock_lifeboat():
    clear_scene()
    M = make_materials()
    objs = []
    zc = 1.05

    # A. Forward Coaxial Androgynous Docking Mechanism (at Y = -3.05..-2.35, facing station!)
    add_ring("DockRingOuter", (0, -3.02, zc), 0.72, 0.56, 0.22, M["alloy"], objs, segs=36)
    add_ring("DockRingInner", (0, -2.96, zc), 0.55, 0.44, 0.28, M["dark"], objs, segs=36)
    add_cyl("DockHatchPlate", (0, -2.84, zc), 0.44, 0.44, 0.08, M["alloy"], objs, segs=28)
    add_ring("DockCollarBase", (0, -2.62, zc), 0.88, 0.68, 0.42, M["hull"], objs, segs=36)
    # 6 angled guide petals + 6 emerald alignment lock beacons around docking ring
    for i in range(6):
        ang = i * (2.0 * math.pi / 6.0) + math.pi / 6.0
        px = math.cos(ang) * 0.64
        pz = zc + math.sin(ang) * 0.64
        deg = math.degrees(ang)
        add_box(f"DockPetal_{i}", (px, -3.14, pz), (0.06, 0.24, 0.16), M["alloy"], objs, rot_deg=(0, -deg, 0), bevel=0.01)
        bx = math.cos(ang + math.pi / 6.0) * 0.75
        bz = zc + math.sin(ang + math.pi / 6.0) * 0.75
        add_box(f"DockBeacon_{i}", (bx, -2.96, bz), (0.05, 0.08, 0.05), M["nav_green"], objs)

    # B. Tapered Pressurized Crew Capsule (Y = -2.42..-0.35)
    add_cyl("CrewNoseCone", (0, -1.90, zc), 0.88, 1.32, 1.04, M["hull"], objs, segs=36)
    add_cyl("CrewMidHull", (0, -0.88, zc), 1.32, 1.44, 1.04, M["hull"], objs, segs=36)
    # Structural panel rings & titanium thermal rib bands
    for ry, rr in [(-2.36, 0.90), (-1.40, 1.34), (-0.42, 1.46)]:
        add_ring(f"CrewRib_{ry:.2f}", (0, ry, zc), rr + 0.04, rr - 0.02, 0.10, M["alloy"], objs, segs=36)
    # Hazard identification stripe band around forward hull
    add_ring("CrewHazardBand", (0, -1.24, zc), 1.36, 1.32, 0.16, M["hazard"], objs, segs=36)
    # Armored Cockpit Windows on BOTH +X and -X dorsal flanks (so visible from viewport!) + warm cabin glow
    for sx in (-1, 1):
        add_box(f"CockpitFrame_{sx}", (sx * 0.92, -1.55, zc + 0.62), (0.22, 0.78, 0.44), M["dark"], objs, rot_deg=(14, -sx * 32, sx * 12), bevel=0.02)
        add_box(f"CockpitGlass_{sx}", (sx * 0.96, -1.55, zc + 0.64), (0.14, 0.64, 0.30), M["cabin_amber"], objs, rot_deg=(14, -sx * 32, sx * 12))
    # Dorsal EVA grab rails & optical star-tracker housing
    add_box("DorsalSensorPod", (0, -1.45, zc + 1.34), (0.42, 0.68, 0.24), M["dark"], objs, bevel=0.03)
    add_box("DorsalSensorLens", (0, -1.80, zc + 1.35), (0.22, 0.05, 0.12), M["engine_glow"], objs)
    for sx in (-0.34, 0.34):
        add_strut(f"EvaRail_{sx}", (sx, -2.1, zc + 1.18), (sx, -0.5, zc + 1.48), 0.022, M["alloy"], objs)

    # C. Gold Kapton MLI Thermal Foil Interstage & Service Module (Y = -0.35..+2.15)
    add_cyl("KaptonInterstage", (0, 0.15, zc), 1.36, 1.36, 1.00, M["gold"], objs, segs=32)
    # Gold crinkled foil vertical straps + longitudinal titanium stringers around interstage
    for i in range(12):
        ang = i * (2.0 * math.pi / 12.0)
        add_box(f"Stringer_{i}", (math.cos(ang) * 1.39, 0.15, zc + math.sin(ang) * 1.39),
                (0.05, 0.98, 0.06), M["alloy"], objs, rot_deg=(0, -math.degrees(ang), 0))
    add_cyl("ServiceModule", (0, 1.40, zc), 1.34, 1.24, 1.50, M["alloy"], objs, segs=36)
    for ry in (0.72, 1.35, 2.04):
        add_ring(f"SvcRib_{ry:.2f}", (0, ry, zc), 1.38, 1.26, 0.10, M["dark"], objs, segs=36)
    # Pressurized radiator panels wrapped onto dorsal/ventral service module
    for sz in (-1, 1):
        add_box(f"SvcRadiator_{sz}", (0, 1.42, zc + sz * 1.32), (1.05, 1.18, 0.12), M["hull"], objs, bevel=0.02)

    # D. 4 Quad RCS Attitude Thruster Pods (symmetric around service module!)
    for i, ang_deg in enumerate((45, 135, 225, 315)):
        ang = math.radians(ang_deg)
        px = math.cos(ang) * 1.42
        pz = zc + math.sin(ang) * 1.42
        add_box(f"RCSHousing_{i}", (px, 1.15, pz), (0.28, 0.56, 0.24), M["dark"], objs, rot_deg=(0, -ang_deg, 0), bevel=0.02)
        # 4 micro thruster nozzles per pod
        for dy in (-0.22, 0.22):
            add_cyl(f"RCSNozY_{i}_{dy}", (px, 1.15 + dy, pz), 0.045, 0.075, 0.12, M["alloy"], objs, segs=12, axis="Y")
        add_cyl(f"RCSNozR_{i}", (math.cos(ang) * 1.58, 1.15, zc + math.sin(ang) * 1.58), 0.045, 0.075, 0.12, M["alloy"], objs, segs=12, axis="X", rot_deg=(0, -ang_deg, 0))

    # E. Twin Deployed Segmented Solar Wing Arrays (along ±X so visible in dramatic foreshortening!)
    for sx in (-1, 1):
        # Hinge yoke & boom
        add_box(f"SolarYoke_{sx}", (sx * 1.50, 1.45, zc), (0.38, 0.24, 0.22), M["dark"], objs, bevel=0.02)
        add_strut(f"SolarBoom_{sx}", (sx * 1.55, 1.45, zc), (sx * 3.85, 1.45, zc + 0.12), 0.04, M["alloy"], objs)
        # 3 articulated photovoltaic cell segments per wing (tilted 22° toward sun/Earth!)
        for seg in range(3):
            wx = sx * (2.05 + seg * 0.72)
            add_box(f"SolarFrame_{sx}_{seg}", (wx, 1.45, zc + 0.05), (0.66, 1.18, 0.045), M["alloy"], objs, rot_deg=(24, 0, 0), bevel=0.008)
            add_box(f"SolarCell_{sx}_{seg}", (wx, 1.45, zc + 0.06), (0.60, 1.10, 0.052), M["solar"], objs, rot_deg=(24, 0, 0))
        # Tip navigation beacon (emerald green starboard, warm amber port)
        tip_m = M["nav_green"] if sx > 0 else M["cabin_amber"]
        add_box(f"WingTipBeacon_{sx}", (sx * 3.92, 1.45, zc + 0.12), (0.10, 0.14, 0.10), tip_m, objs)

    # F. Main Aft Gimballed Engine Bell & Heatshield Skirt (Y = +2.15..+3.18)
    add_cyl("AftSkirt", (0, 2.26, zc), 1.24, 0.94, 0.34, M["dark"], objs, segs=32)
    add_cyl("EngineNozzleOuter", (0, 2.78, zc), 0.44, 0.74, 0.80, M["dark"], objs, segs=32)
    add_ring("EngineNozzleLip", (0, 3.16, zc), 0.76, 0.68, 0.08, M["alloy"], objs, segs=32)
    add_cyl("EngineCoreGlow", (0, 2.98, zc), 0.34, 0.56, 0.24, M["engine_glow"], objs, segs=24)
    # 2 secondary Vernier thrusters flanking main bell
    for sx in (-0.82, 0.82):
        add_cyl(f"Vernier_{sx}", (sx, 2.58, zc), 0.12, 0.22, 0.38, M["dark"], objs, segs=18)
        add_cyl(f"VernierGlow_{sx}", (sx, 2.74, zc), 0.10, 0.15, 0.08, M["engine_glow"], objs, segs=16)

    export_ship(objs, "SM_Dock_Lifeboat.fbx")


# ==============================================================================
# 2. SM_ChaoXun_Tender.fbx — Heavy Orbital Cargo Tug "潮汛号" (matches ferry_tender.mp4!)
#    Long axis Y in [-5.4, +5.4], X in [-2.4, +2.4], Z in [-0.6, +3.1]
#    Seen through Commons, Cradle, and Antenna 270-deg south viewports against 4K Earth!
# ==============================================================================
def build_chaoxun_tender():
    clear_scene()
    M = make_materials()
    objs = []
    zc = 1.15

    # A. Forward Armored Command Bridge & Prow (Y = +2.6..+5.35)
    add_box("BridgeLowerHull", (0, 3.75, zc - 0.18), (2.25, 2.35, 1.12), M["hull"], objs, bevel=0.14)
    add_box("BridgeNoseFairing", (0, 5.02, zc - 0.24), (1.68, 0.82, 0.88), M["alloy"], objs, rot_deg=(-10, 0, 0), bevel=0.10)
    add_box("BridgeUpperCabin", (0, 3.65, zc + 0.62), (1.96, 1.92, 0.76), M["hull"], objs, bevel=0.10)
    add_box("BridgeBrowVisor", (0, 4.48, zc + 0.90), (2.06, 0.42, 0.16), M["dark"], objs, rot_deg=(12, 0, 0), bevel=0.03)
    # Glowing multi-pane warm amber bridge windows (front + angled side observation panes!)
    add_box("BridgeWinFront", (0, 4.62, zc + 0.62), (1.58, 0.12, 0.34), M["cabin_amber"], objs)
    for mx in (-0.52, 0.0, 0.52):
        add_box(f"BridgeWinMull_{mx}", (mx, 4.66, zc + 0.62), (0.06, 0.12, 0.40), M["dark"], objs)
    for sx in (-1, 1):
        add_box(f"BridgeWinSide_{sx}", (sx * 0.99, 3.85, zc + 0.62), (0.10, 1.10, 0.32), M["cabin_amber"], objs)
        add_box(f"BridgeWinSideDiv_{sx}", (sx * 1.01, 3.85, zc + 0.62), (0.10, 0.07, 0.36), M["dark"], objs)
        # Signature bright emerald-green navigation beacon pods on bridge cheeks (iconic story motif!)
        add_box(f"BridgeNavPod_{sx}", (sx * 1.24, 4.25, zc + 0.10), (0.28, 0.62, 0.24), M["dark"], objs, bevel=0.03)
        add_box(f"BridgeNavGreen_{sx}", (sx * 1.38, 4.30, zc + 0.10), (0.08, 0.46, 0.12), M["nav_green"], objs)
        # Forward searchlight nacelles on prow cheeks
        add_cyl(f"SearchlightBody_{sx}", (sx * 0.88, 5.22, zc - 0.12), 0.15, 0.18, 0.36, M["dark"], objs, segs=16)
        add_cyl(f"SearchlightLens_{sx}", (sx * 0.88, 5.41, zc - 0.12), 0.13, 0.13, 0.04, M["cabin_amber"], objs, segs=16)
    # Forward docking ring & bumper collar on bow tip
    add_ring("BowDockRing", (0, 5.44, zc - 0.32), 0.48, 0.34, 0.16, M["alloy"], objs, segs=24)
    # Dorsal communication dome, radar dish & whip antennae on bridge roof
    add_box("BridgeRoofDeck", (0, 3.45, zc + 1.08), (1.42, 1.36, 0.16), M["dark"], objs, bevel=0.02)
    add_cyl("BridgeDishMast", (0.35, 3.30, zc + 1.42), 0.06, 0.06, 0.56, M["alloy"], objs, axis="Z", segs=12)
    add_cyl("BridgeRadarDish", (0.35, 3.42, zc + 1.72), 0.46, 0.12, 0.18, M["hull"], objs, axis="Y", rot_deg=(-22, 0, 18), segs=24)
    add_strut("BridgeWhip1", (-0.55, 3.25, zc + 1.12), (-0.65, 3.05, zc + 2.25), 0.02, M["alloy"], objs)
    add_strut("BridgeWhip2", (-0.32, 3.15, zc + 1.12), (-0.36, 2.95, zc + 1.98), 0.018, M["alloy"], objs)
    # Hazard stripe collar joining bridge to central truss spine
    add_box("BridgeSpineCollar", (0, 2.52, zc), (2.05, 0.34, 1.24), M["hazard"], objs, bevel=0.04)

    # B. Central Exposed Space-Frame Lattice Truss Spine (Y = -2.55..+2.50)
    # 4 heavy longitudinal corner box beams + transverse frames + diagonal K-braces!
    spine_xs = (-0.72, 0.72)
    spine_zs = (zc - 0.54, zc + 0.54)
    for sx in spine_xs:
        for sz in spine_zs:
            add_box(f"SpineBeam_{sx}_{sz:.2f}", (sx, -0.02, sz), (0.14, 5.10, 0.14), M["dark"], objs)
    # Central pressurized utility core tunnel running inside truss
    add_cyl("SpineCoreTube", (0, -0.02, zc), 0.48, 0.48, 5.05, M["alloy"], objs, segs=24)
    # Transverse bays + diagonal truss cross-bracing every 1.25m
    bay_ys = [-2.45, -1.20, 0.05, 1.30, 2.40]
    for by in bay_ys:
        add_box(f"BayFrameT_{by}", (0, by, zc + 0.54), (1.58, 0.12, 0.12), M["alloy"], objs)
        add_box(f"BayFrameB_{by}", (0, by, zc - 0.54), (1.58, 0.12, 0.12), M["alloy"], objs)
        for sx in spine_xs:
            add_box(f"BayFrameV_{by}_{sx}", (sx, by, zc), (0.12, 0.12, 1.16), M["alloy"], objs)
    for i in range(len(bay_ys) - 1):
        y0, y1 = bay_ys[i], bay_ys[i + 1]
        for sx in spine_xs:
            add_strut(f"DiagSide_{i}_{sx}", (sx, y0, zc - 0.50), (sx, y1, zc + 0.50), 0.032, M["dark"], objs)
        add_strut(f"DiagTop_{i}", (-0.68, y0, zc + 0.54), (0.68, y1, zc + 0.54), 0.032, M["dark"], objs)

    # C. 6 Pressurized Cylindrical Cargo Containers (3 Port, 3 Starboard along the truss!)
    pod_ys = [-1.72, 0.02, 1.72]
    for idx, py in enumerate(pod_ys):
        for sx in (-1, 1):
            px = sx * 1.48
            # Main cylindrical tank body + rounded end caps
            add_cyl(f"CargoPod_{idx}_{sx}", (px, py, zc + 0.04), 0.54, 0.54, 1.36, M["hull"], objs, segs=24)
            add_cyl(f"CargoCapF_{idx}_{sx}", (px, py + 0.72, zc + 0.04), 0.54, 0.34, 0.14, M["alloy"], objs, segs=24)
            add_cyl(f"CargoCapB_{idx}_{sx}", (px, py - 0.72, zc + 0.04), 0.34, 0.54, 0.14, M["alloy"], objs, segs=24)
            # Gold Kapton thermal blanket on middle pod, hazard yellow tie-down rings on all pods!
            if idx == 1:
                add_cyl(f"CargoGold_{idx}_{sx}", (px, py, zc + 0.04), 0.56, 0.56, 0.64, M["gold"], objs, segs=24)
            for dy in (-0.42, 0.42):
                add_ring(f"CargoStrap_{idx}_{sx}_{dy}", (px, py + dy, zc + 0.04), 0.58, 0.52, 0.09, M["hazard"], objs, segs=24)
            # Structural yoke struts anchoring pod into spine truss
            add_box(f"CargoCradle_{idx}_{sx}", (sx * 1.04, py, zc + 0.04), (0.58, 0.24, 0.44), M["dark"], objs)
        # Emerald green running strip along outer cargo bay edges so hull reads sharply in dark orbit!
        for sx in (-1, 1):
            add_box(f"BayNavStrip_{idx}_{sx}", (sx * 2.04, py, zc + 0.04), (0.04, 0.52, 0.06), M["nav_green"], objs)

    # D. Twin Ventral Orbital Cargo Davit / Grapple Arms (story callback: Lu He's emergency O2 crane!)
    for sx in (-0.55, 0.55):
        add_box(f"DavitBase_{sx}", (sx, 0.85, zc - 0.74), (0.24, 0.56, 0.26), M["hazard"], objs, bevel=0.02)
        add_strut(f"DavitArmA_{sx}", (sx, 0.85, zc - 0.84), (sx * 1.15, 1.55, zc - 1.28), 0.045, M["alloy"], objs)
        add_strut(f"DavitArmB_{sx}", (sx * 1.15, 1.55, zc - 1.28), (sx * 0.95, 2.15, zc - 1.10), 0.038, M["dark"], objs)

    # E. Heavy Aft Engineering Section, Spherical Propellant Tanks & 4 Clustered Main Thruster Bells (Y = -5.4..-2.5)
    add_box("AftBulkheadBlock", (0, -3.10, zc), (2.36, 1.18, 1.52), M["alloy"], objs, bevel=0.10)
    add_box("AftArmorBand", (0, -3.62, zc), (2.46, 0.24, 1.60), M["dark"], objs, bevel=0.03)
    # 4 exposed spherical cryogenic propellant tanks nested behind bulkhead with gold foil insulation
    for sx in (-0.82, 0.82):
        for sz in (-0.42, 0.42):
            add_sphere(f"PropTank_{sx}_{sz}", (sx, -4.08, zc + sz), 0.44, M["gold"], objs, segs=18)
    # Rear thrust frame plate
    add_box("ThrustFrame", (0, -4.46, zc), (2.28, 0.34, 1.48), M["dark"], objs, bevel=0.05)
    # 4 large ribbed main engine bells + electric cyan ion core glow!
    for sx in (-0.64, 0.64):
        for sz in (-0.36, 0.36):
            add_cyl(f"MainNozzle_{sx}_{sz}", (sx, -4.96, zc + sz), 0.44, 0.24, 0.78, M["dark"], objs, segs=24)
            add_ring(f"MainNozLip_{sx}_{sz}", (sx, -5.34, zc + sz), 0.46, 0.40, 0.07, M["alloy"], objs, segs=24)
            add_cyl(f"MainIonCore_{sx}_{sz}", (sx, -5.18, zc + sz), 0.36, 0.18, 0.22, M["engine_glow"], objs, segs=20)
    # Twin angled dorsal/ventral thermal radiator wings on aft engineering section
    for sx in (-1, 1):
        for sz in (-1, 1):
            add_box(f"AftRadiator_{sx}_{sz}", (sx * 1.72, -3.28, zc + sz * 0.92), (1.16, 1.24, 0.06), M["dark"], objs, rot_deg=(0, sx * sz * 32, 0), bevel=0.01)
            add_box(f"AftRadCore_{sx}_{sz}", (sx * 1.72, -3.28, zc + sz * 0.92), (1.02, 1.08, 0.07), M["solar"], objs, rot_deg=(0, sx * sz * 32, 0))
        # Aft strobe beacons (warm amber)
        add_box(f"AftStrobe_{sx}", (sx * 1.24, -4.46, zc + 0.78), (0.14, 0.16, 0.10), M["cabin_amber"], objs)

    export_ship(objs, "SM_ChaoXun_Tender.fbx")


if __name__ == "__main__":
    build_dock_lifeboat()
    build_chaoxun_tender()
    print("ALL AEROSPACE EXTERIOR SHIPS BUILT!")
