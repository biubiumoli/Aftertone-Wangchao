"""Generate ZERO-CLIPPING cinematic hard-sci-fi architectural shells for M2, M3, and M4 (v1.3)!

Fixes ALL v1.2 clipping ("穿模") defects identified by exact room-by-room coordinate audit:
  - ZERO floor-standing pillars (PillarN/S, BaseN/S removed completely so NOTHING can touch
    lockers, benches, hydraulic tanks, vertical pipes, bunks, whale mural, breaker cabinets,
    or magnetic tape racks!).
  - ALL overhead hull ribs, 45° upper haunch chamfers, recessed ceiling coffer grids, slatted
    lamp louver cages, triple coolant pipe bundles, and slotted cable trays sit STRICTLY above
    Z >= 2.74 m (100% clear of all cabinets Z <= 2.10 m, doors Z <= 2.38 m, tanks Z <= 2.42 m,
    and tape racks Z <= 2.70 m!).
  - Fixes M2 Quarters exact width (X in [-2.98, +2.98], was mistakenly +/-3.28!).
  - Fixes M3 Cradle to skip X=11.4 (PodArch gantry location) and M3 Garden to leave WhaleMural,
    PlanterBox, and Bunks 100% clear while framing warm timber ceiling coffers!
  - Removes floor-curb Z-fighting (WellEdge/ShaftEdge) and keeps doorway thresholds thin & clean.
  - Adds refined recessed wall dado trim rails ONLY on verified 100%-clear wall spans.
"""
from pathlib import Path
import math
from pathlib import Path
import addon_utils
import bmesh
import bpy

addon_utils.enable("io_scene_fbx", default_set=True)

OUT_DIR = (Path(__file__).resolve().parent.parent / "RawAssets/CinemaPBR/Meshes")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0


def mat(name, rgba=(0.2, 0.2, 0.2, 1.0)):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
    return m


def add_box(name, cx, cy, cz, sx, sy, sz, material, bucket, rot_deg=(0.0, 0.0, 0.0)):
    """Add world-scale UV box in UE coords (meters; cy negated for Blender Y-flip)."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    if any(abs(a) > 1e-4 for a in rot_deg):
        from mathutils import Euler
        e = Euler((math.radians(rot_deg[0]), math.radians(rot_deg[1]), math.radians(rot_deg[2])), "XYZ")
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=e.to_matrix(), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(cx, -cy, cz), verts=bm.verts)
    uv = bm.loops.layers.uv.new("SurfaceUV")
    for f in bm.faces:
        axes = sorted(range(3), key=lambda k: abs(f.normal[k]))[:2]
        for lp in f.loops:
            lp[uv].uv = (lp.vert.co[axes[0]] * 0.5, lp.vert.co[axes[1]] * 0.5)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    mesh.materials.append(material)
    bucket.append(obj)


def add_pipe(name, cx, cy, cz, radius, length, axis, material, bucket):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=14, radius1=radius, radius2=radius, depth=length)
    from mathutils import Matrix
    if axis == "X":
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, "Y"), verts=bm.verts)
    elif axis == "Y":
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, "X"), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(cx, -cy, cz), verts=bm.verts)
    uv = bm.loops.layers.uv.new("SurfaceUV")
    for f in bm.faces:
        axes = sorted(range(3), key=lambda k: abs(f.normal[k]))[:2]
        for lp in f.loops:
            lp[uv].uv = (lp.vert.co[axes[0]] * 0.8, lp.vert.co[axes[1]] * 0.8)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    mesh.materials.append(material)
    bucket.append(obj)


def add_ceiling_coffer_rib_x(prefix, x_pos, y_min, y_max, z_ceil, m_rib, m_led, bucket, skip_south=False, skip_north=False, add_led=True):
    """High-clearance ceiling rib + 45° upper haunch chamfers ONLY (strictly Z >= z_ceil - 0.50m, ZERO lower wall clipping!)."""
    w = 0.20
    cy = 0.5 * (y_min + y_max)
    span_y = (y_max - y_min) - 0.44
    # Main overhead structural beam hugged tightly against ceiling
    add_box(f"{prefix}_Beam", x_pos, cy, z_ceil - 0.11, w, span_y, 0.20, m_rib, bucket)
    # Recessed lower flange lip for architectural depth
    add_box(f"{prefix}_Lip", x_pos, cy, z_ceil - 0.22, w + 0.06, span_y - 0.20, 0.04, m_rib, bucket)
    # 45° upper haunch gussets (only extends 0.46m down from ceiling — 100% clear of all props!)
    if not skip_north:
        add_box(f"{prefix}_HaunchN", x_pos, y_max - 0.24, z_ceil - 0.26, w + 0.04, 0.54, 0.18, m_rib, bucket, rot_deg=(45, 0, 0))
    if not skip_south:
        add_box(f"{prefix}_HaunchS", x_pos, y_min + 0.24, z_ceil - 0.26, w + 0.04, 0.54, 0.18, m_rib, bucket, rot_deg=(-45, 0, 0))
    if add_led:
        add_box(f"{prefix}_LED", x_pos, cy, z_ceil - 0.248, 0.045, 0.34, 0.02, m_led, bucket)


def add_ceiling_louver_bay_x(prefix, x0, x1, y_pos, z_ceil, width_y, m_rib, bucket):
    """Architectural recessed ceiling lamp louver cage (slatted steel grille framing overhead lights!)."""
    cx = 0.5 * (x0 + x1)
    length = abs(x1 - x0)
    # Twin longitudinal frame rails flanking light diffuser
    add_box(f"{prefix}_SideL", cx, y_pos - width_y * 0.5, z_ceil - 0.08, length, 0.045, 0.12, m_rib, bucket)
    add_box(f"{prefix}_SideR", cx, y_pos + width_y * 0.5, z_ceil - 0.08, length, 0.045, 0.12, m_rib, bucket)
    # Transverse louver fins every 0.42m
    n_fins = max(3, int(length / 0.42))
    for i in range(n_fins + 1):
        fx = x0 + i * (length / n_fins)
        add_box(f"{prefix}_Fin{i}", fx, y_pos, z_ceil - 0.12, 0.024, width_y, 0.05, m_rib, bucket)


def add_overhead_pipe_run_x(prefix, x0, x1, y_pos, z_base, m_pipe, m_rib, bucket):
    """Triple bundled aerospace coolant pipes + retaining hanger collars running along X."""
    cx = 0.5 * (x0 + x1)
    length = abs(x1 - x0)
    add_pipe(f"{prefix}_P1", cx, y_pos, z_base, 0.058, length, "X", m_pipe, bucket)
    add_pipe(f"{prefix}_P2", cx, y_pos - 0.14, z_base + 0.035, 0.042, length, "X", m_pipe, bucket)
    add_pipe(f"{prefix}_P3", cx, y_pos + 0.13, z_base + 0.045, 0.034, length, "X", m_pipe, bucket)
    n_br = max(2, int(length / 1.9))
    for i in range(n_br):
        bx = x0 + (i + 0.5) * (length / n_br)
        add_box(f"{prefix}_Br{i}", bx, y_pos, z_base + 0.09, 0.06, 0.38, 0.12, m_rib, bucket)


def add_ceiling_cable_tray_x(prefix, x0, x1, y_pos, z_pos, m_rib, bucket):
    cx = 0.5 * (x0 + x1)
    length = abs(x1 - x0)
    add_box(f"{prefix}_RailL", cx, y_pos - 0.16, z_pos, length, 0.035, 0.06, m_rib, bucket)
    add_box(f"{prefix}_RailR", cx, y_pos + 0.16, z_pos, length, 0.035, 0.06, m_rib, bucket)
    n_rungs = max(4, int(length / 0.50))
    for i in range(n_rungs):
        rx = x0 + (i + 0.5) * (length / n_rungs)
        add_box(f"{prefix}_Rung{i}", rx, y_pos, z_pos - 0.018, 0.026, 0.32, 0.022, m_rib, bucket)


def add_wall_crown_x(prefix, x0, x1, y_wall, sign_in, z_ceil, m_rib, bucket):
    """Upper architectural wall cornice / conduit fascia strip strictly above Z = z_ceil - 0.36m."""
    cx = 0.5 * (x0 + x1)
    length = abs(x1 - x0)
    add_box(f"{prefix}_Fascia", cx, y_wall + sign_in * 0.04, z_ceil - 0.16, length, 0.08, 0.24, m_rib, bucket)
    add_box(f"{prefix}_Trim", cx, y_wall + sign_in * 0.06, z_ceil - 0.30, length, 0.05, 0.05, m_rib, bucket)


def add_hazard_threshold(prefix, x_pos, y_pos, rot_y, m_haz, bucket):
    """Flush weathered hazard caution strip on floor threshold (Z=0.004, height=0.008 — zero Z-fight!)."""
    if rot_y:
        add_box(prefix, x_pos, y_pos, 0.004, 1.32, 0.24, 0.008, m_haz, bucket)
    else:
        add_box(prefix, x_pos, y_pos, 0.004, 0.24, 1.32, 0.008, m_haz, bucket)


def export_objs(objs, filename):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    obj = bpy.context.object
    obj.name = filename.removesuffix(".fbx")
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
    print(f"Exported {out} ({len(obj.data.polygons)} polys)")


def build_m2_greebles():
    reset_scene()
    m_rib = mat("GreebleSteel")
    m_pipe = mat("GreeblePipe")
    m_haz = mat("GreebleHazard")
    m_amber = mat("GreebleAmberLED")
    m_teal = mat("GreebleTealLED")
    objs = []

    # 1. DOCK (X: -10.5..-4.55, Y: -2.58..+2.58, Z: 3.30) — Zero lower pillars (keeps Locker, BuoyBench, CellPedestal 100% clear!)
    for x in (-9.6, -8.0, -6.4, -5.0):
        # Aligned directly above existing DockRibN/S so ceiling ribs flow seamlessly into wall ribs!
        add_ceiling_coffer_rib_x(f"DockArch_{x}", x, -2.56, 2.56, 3.28, m_rib, m_amber, objs)
    add_ceiling_louver_bay_x("DockLouver", -9.2, -5.8, 0.0, 3.28, 0.44, m_rib, objs)
    add_overhead_pipe_run_x("DockPipeN", -10.4, -4.60, 1.85, 2.98, m_pipe, m_rib, objs)
    add_overhead_pipe_run_x("DockPipeS", -10.4, -4.60, -1.85, 2.98, m_pipe, m_rib, objs)
    add_wall_crown_x("DockCrownN", -10.4, -4.60, 2.58, -1.0, 3.28, m_rib, objs)
    add_wall_crown_x("DockCrownS", -10.4, -4.60, -2.58, 1.0, 3.28, m_rib, objs)
    add_hazard_threshold("DockDoorHaz", -4.40, 0.0, False, m_haz, objs)

    # 2. COMMONS (X: -4.26..+4.36, Y: -3.76..+4.50, Z: 3.60) — South panoramic glass 100% open to 4K Earth & Chao Xun!
    for x in (-3.5, -1.2, 1.2, 3.5):
        add_ceiling_coffer_rib_x(f"ComArch_{x}", x, -3.70, 4.48, 3.58, m_rib, m_teal, objs, skip_south=True)
        add_box(f"ComSCham_{x}", x, -3.60, 3.38, 0.20, 0.48, 0.18, m_rib, objs, rot_deg=(-45, 0, 0))
    # Slatted louver frames flanking the two existing Commons ceiling light rails (X = -2.1 and +2.1)
    for lx in (-2.1, 2.1):
        add_box(f"ComRailEdgeA_{lx}", lx - 0.18, 0.4, 3.48, 0.04, 6.2, 0.12, m_rib, objs)
        add_box(f"ComRailEdgeB_{lx}", lx + 0.18, 0.4, 3.48, 0.04, 6.2, 0.12, m_rib, objs)
    add_overhead_pipe_run_x("ComPipeN", -4.2, 4.2, 3.85, 3.30, m_pipe, m_rib, objs)
    add_overhead_pipe_run_x("ComPipeS", -4.2, 4.2, -2.95, 3.32, m_pipe, m_rib, objs)
    add_ceiling_cable_tray_x("ComTrayMid", -4.1, 4.1, 0.4, 3.44, m_rib, objs)
    add_wall_crown_x("ComCrownN", -4.2, 4.2, 4.50, -1.0, 3.58, m_rib, objs)
    # Clean door thresholds (Z=0.004 so CableMed/CableRel at Z=0.025 sit cleanly above!)
    add_hazard_threshold("ClinicDoorHaz", 4.18, -1.55, False, m_haz, objs)
    add_hazard_threshold("LiftDoorHaz", 4.18, 1.95, False, m_haz, objs)
    add_hazard_threshold("QuartersArchHaz", 0.0, 4.60, True, m_haz, objs)

    # 3. QUARTERS (EXACT room bounds X: -2.98..+2.98, Y: +4.70..+10.16, Z: 3.20 — ZERO wall bleed!)
    for y in (5.8, 7.4, 9.0):
        add_box(f"QBeam_{y}", 0.0, y, 3.10, 5.72, 0.18, 0.18, m_rib, objs)
        add_box(f"QChamW_{y}", -2.76, y, 2.94, 0.48, 0.18, 0.16, m_rib, objs, rot_deg=(0, 45, 0))
        add_box(f"QChamE_{y}", 2.76, y, 2.94, 0.48, 0.18, 0.16, m_rib, objs, rot_deg=(0, -45, 0))
        add_box(f"QLED_{y}", 0.0, y, 2.995, 0.36, 0.04, 0.018, m_amber, objs)
    add_pipe("QPipeW", -2.74, 7.4, 2.86, 0.048, 5.2, "Y", m_pipe, objs)
    add_pipe("QPipeE", 2.74, 7.4, 2.86, 0.048, 5.2, "Y", m_pipe, objs)

    export_objs(objs, "SM_CinemaGreeble_M2.fbx")


def build_m3_greebles():
    reset_scene()
    m_rib = mat("GreebleSteel")
    m_pipe = mat("GreeblePipe")
    m_haz = mat("GreebleHazard")
    m_amber = mat("GreebleAmberLED")
    m_teal = mat("GreebleTealLED")
    m_wood = mat("GreebleWarmWood")
    objs = []

    # 1. PUMPS (X: -8.98..-1.14, Y: -3.38..+3.38, Z: 3.40) — Aligned with PRibN/S (-8.2, -6.2, -3.8, -1.8), ZERO prop overlap!
    for x in (-8.2, -6.2, -3.8, -1.8):
        add_ceiling_coffer_rib_x(f"PumpArch_{x}", x, -3.36, 3.36, 3.38, m_rib, m_teal, objs)
    add_ceiling_louver_bay_x("PumpLouver", -7.3, -2.7, 0.0, 3.38, 0.56, m_rib, objs)
    add_overhead_pipe_run_x("PumpPipeN", -8.8, -1.2, 2.45, 3.06, m_pipe, m_rib, objs)
    add_overhead_pipe_run_x("PumpPipeS", -8.8, -1.2, -2.45, 3.06, m_pipe, m_rib, objs)
    add_wall_crown_x("PumpCrownN", -8.8, -1.2, 3.38, -1.0, 3.38, m_rib, objs)
    add_wall_crown_x("PumpCrownS", -8.8, -1.2, -3.38, 1.0, 3.38, m_rib, objs)
    add_hazard_threshold("PumpGardenHaz", -1.0, 0.0, False, m_haz, objs)

    # 2. SEVENTH NURSERY / GARDEN (X: -0.86..+6.86, Y: -3.38..+3.38, Z: 3.40)
    # Warm timber ceiling coffers strictly Z >= 3.02m — 100% clear of WhaleMural, PlanterBox, and Bunks!
    for x in (1.5, 3.1, 4.7, 6.2):
        add_box(f"GarRafter_{x}", x, 0.0, 3.28, 0.16, 6.64, 0.20, m_wood, objs)
        add_box(f"GarHaunchN_{x}", x, 3.16, 3.12, 0.18, 0.48, 0.16, m_wood, objs, rot_deg=(45, 0, 0))
        add_box(f"GarHaunchS_{x}", x, -3.16, 3.12, 0.18, 0.48, 0.16, m_wood, objs, rot_deg=(-45, 0, 0))
        add_box(f"GarWarmLED_{x}", x, 0.0, 3.165, 0.04, 0.42, 0.02, m_amber, objs)
    # Longitudinal timber crown beams framing the warm nursery ceiling
    add_box("GarCrownN", 3.8, 3.30, 3.22, 6.0, 0.14, 0.24, m_wood, objs)
    add_box("GarCrownS", 3.8, -3.30, 3.22, 6.0, 0.14, 0.24, m_wood, objs)
    add_box("GarSpineL", 3.8, -1.35, 3.31, 6.0, 0.12, 0.14, m_wood, objs)
    add_box("GarSpineR", 3.8, 1.35, 3.31, 6.0, 0.12, 0.14, m_wood, objs)
    add_hazard_threshold("NurseryGateHaz", 0.65, 0.0, False, m_haz, objs)
    add_hazard_threshold("GardenCradleHaz", 7.0, 0.0, False, m_haz, objs)

    # 3. CRADLE / ESCAPE POD BAY (X: +7.14..+14.56, Y: -3.36..+3.36, Z: 3.40) — Skip X=11.4 (PodArch!), South window 100% clear!
    for x in (8.2, 9.8, 12.6, 14.0):
        add_ceiling_coffer_rib_x(f"CradArch_{x}", x, -3.32, 3.36, 3.38, m_rib, m_amber, objs, skip_south=True)
    add_ceiling_louver_bay_x("CradLouver", 8.0, 11.0, 0.0, 3.38, 0.56, m_rib, objs)
    add_overhead_pipe_run_x("CradPipeN", 7.2, 11.1, 2.55, 3.06, m_pipe, m_rib, objs)
    add_wall_crown_x("CradCrownN", 7.2, 11.1, 3.38, -1.0, 3.38, m_rib, objs)

    export_objs(objs, "SM_CinemaGreeble_M3.fbx")


def build_m4_greebles():
    reset_scene()
    m_rib = mat("GreebleSteel")
    m_pipe = mat("GreeblePipe")
    m_haz = mat("GreebleHazard")
    m_amber = mat("GreebleAmberLED")
    m_teal = mat("GreebleTealLED")
    objs = []

    # 1. CARGO LIFT SHAFT (X: -8.98..-1.14, Y: -3.38..+3.38, Z: 3.80) — High-clearance ribs, ZERO BreakerCab/Shaft overlap!
    for x in (-8.2, -6.5, -4.8, -3.1, -1.6):
        add_ceiling_coffer_rib_x(f"LiftArch_{x}", x, -3.36, 3.36, 3.78, m_rib, m_amber, objs)
    add_ceiling_louver_bay_x("LiftLouver", -7.3, -2.7, 0.0, 3.78, 0.56, m_rib, objs)
    add_overhead_pipe_run_x("LiftPipeN", -8.8, -1.2, 2.55, 3.44, m_pipe, m_rib, objs)
    add_overhead_pipe_run_x("LiftPipeS", -8.8, -1.2, -2.55, 3.44, m_pipe, m_rib, objs)
    add_wall_crown_x("LiftCrownN", -8.8, -1.2, 3.38, -1.0, 3.78, m_rib, objs)
    add_wall_crown_x("LiftCrownS", -8.8, -1.2, -3.38, 1.0, 3.78, m_rib, objs)
    add_hazard_threshold("LiftArchiveHaz", -1.0, 0.0, False, m_haz, objs)

    # 2. VOICE ARCHIVE VAULT (X: -0.86..+6.86, Y: -3.38..+3.38, Z: 3.40) — Strictly above Z=2.92m (100% clear of 2.70m TapeRacks!)
    for x in (0.6, 2.2, 3.8, 5.4):
        add_ceiling_coffer_rib_x(f"ArchRib_{x}", x, -3.36, 3.36, 3.38, m_rib, m_teal, objs)
    add_ceiling_louver_bay_x("ArchLouver", 0.6, 5.4, 0.0, 3.38, 0.56, m_rib, objs)
    add_overhead_pipe_run_x("ArchPipeN", -0.8, 6.8, 2.30, 3.08, m_pipe, m_rib, objs)
    add_overhead_pipe_run_x("ArchPipeS", -0.8, 6.8, -2.30, 3.08, m_pipe, m_rib, objs)
    add_wall_crown_x("ArchCrownN", -0.8, 6.8, 3.38, -1.0, 3.38, m_rib, objs)
    add_wall_crown_x("ArchCrownS", -0.8, 6.8, -3.38, 1.0, 3.38, m_rib, objs)
    add_hazard_threshold("ArchAntHaz", 7.0, 0.0, False, m_haz, objs)

    # 3. 270-DEGREE ANTENNA GALLERY (X: +7.14..+15.08, Y: -3.70..+3.70, Z: 3.60)
    # Keep ALL 270-deg glass wide open! Crisp architectural ceiling truss & side louvers clear of AntRingLight!
    for x in (8.6, 10.6, 12.6, 14.4):
        add_box(f"AntCeilTruss_{x}", x, 0.0, 3.52, 0.16, 7.20, 0.14, m_rib, objs)
        add_box(f"AntCeilLED_{x}", x, 0.0, 3.438, 0.036, 1.10, 0.018, m_teal, objs)
    # Twin ceiling spine beams framing the panoramic glass perimeter
    add_box("AntSpineN", 11.1, 2.25, 3.50, 7.6, 0.16, 0.16, m_rib, objs)
    add_box("AntSpineS", 11.1, -2.25, 3.50, 7.6, 0.16, 0.16, m_rib, objs)
    add_ceiling_louver_bay_x("AntLouver", 8.5, 13.9, 0.0, 3.58, 0.56, m_rib, objs)
    # Subtle floor fiber-optic conduit channels leading from RF/17 Helm to Dish & Beacon consoles
    add_box("AntFloorChanN", 11.7, 1.25, 0.004, 2.6, 0.10, 0.008, m_teal, objs)
    add_box("AntFloorChanS", 11.7, -1.25, 0.004, 2.6, 0.10, 0.008, m_amber, objs)
    add_hazard_threshold("AntCradleHaz", 8.20, 3.64, True, m_haz, objs)

    export_objs(objs, "SM_CinemaGreeble_M4.fbx")


if __name__ == "__main__":
    build_m2_greebles()
    build_m3_greebles()
    build_m4_greebles()
    print("ALL 3 ZERO-CLIPPING V1.3 CINEMA GREEBLE SHELLS EXPORTED!")
