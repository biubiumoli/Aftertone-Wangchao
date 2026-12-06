"""Generate M3 Medical Lower 3-room interconnected orbital deck (Pumps, Seventh Nursery, Escape Pod Bay)
+ all industrial props and tactile panels in Blender 4.5.3.

Coordinates authored directly in UE meters (X, Y, Z) with Y negated on export to match KEEP_XYZ_AXES.
Rooms:
  Pumps  (潮汐泵房): X[-9.0, -1.0], Y[-3.4, +3.4], Z[0.0, 3.4]
  Garden (第七苗圃): X[-1.0, +7.0], Y[-3.4, +3.4], Z[0.0, 3.4]
  Cradle (逃生艇坞): X[+7.0, +14.6], Y[-3.4, +3.4], Z[0.0, 3.4]
"""
from pathlib import Path
import math
from pathlib import Path
import addon_utils
import bpy
import bmesh

addon_utils.enable("io_scene_fbx", default_set=True)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "RawAssets/M3/Meshes"
OUT.mkdir(parents=True, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0


def mat(name, rgba, rough=0.55, metal=0.15):
    m = bpy.data.materials.new(name)
    m.diffuse_color = rgba
    m.roughness = rough
    m.metallic = metal
    return m


def add_ue_box(name, cx, cy, cz, sx, sy, sz, material, bucket):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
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
    return obj


def add_ue_cyl(name, cx, cy, cz, radius, depth, material, bucket, segs=24, rot=(0, 0, 0)):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=radius, radius2=radius, depth=depth)
    if any(rot):
        from mathutils import Euler
        bmesh.ops.rotate(bm, matrix=Euler(rot, "XYZ").to_matrix(), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(cx, -cy, cz), verts=bm.verts)
    uv = bm.loops.layers.uv.new("SurfaceUV")
    for f in bm.faces:
        f.smooth = True
        for lp in f.loops:
            v = lp.vert.co
            lp[uv].uv = (math.atan2(v.y + cy, v.x - cx) / (2 * math.pi) + 0.5, v.z * 0.5)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    mesh.materials.append(material)
    bucket.append(obj)
    return obj


def add_uv_panel(name, w, d, h, m_front, m_side=None, origin=(0, 0, 0)):
    """Flat XY panel (+Z front normal, Blender +Y top -> UE -Y top under KEEP_XYZ_AXES)."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(w, d, h), verts=bm.verts)
    bmesh.ops.translate(bm, vec=origin, verts=bm.verts)
    uv = bm.loops.layers.uv.new("SurfaceUV")
    for f in bm.faces:
        if f.normal.z > 0.7:
            f.material_index = 1
            for lp in f.loops:
                v = lp.vert.co
                lp[uv].uv = ((v.x - origin[0]) / w + 0.5, (v.y - origin[1]) / d + 0.5)
        else:
            f.material_index = 0
            for lp in f.loops:
                lp[uv].uv = (0.5, 0.5)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    mesh.materials.append(m_side or m_front)
    mesh.materials.append(m_front)
    return obj


def export_batch(objs, filename):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    obj = bpy.context.object
    obj.name = filename.removesuffix(".fbx")
    mesh = obj.data
    if len(mesh.uv_layers) < 2:
        lm = mesh.uv_layers.new(name="LightmapUV")
        mesh.uv_layers.active = lm
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(68), island_margin=0.005, scale_to_bounds=True)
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


# ==============================================================================
# 1. INTERCONNECTED 3-ROOM MEDICAL LOWER DECK (SM_M3_Deck.fbx)
# ==============================================================================
clear_scene()
deck = []
m_pump_floor = mat("PumpDeck", (0.055, 0.072, 0.082, 1), 0.65, 0.60)
m_pump_wall = mat("PumpBulkhead", (0.12, 0.16, 0.18, 1), 0.68, 0.48)
m_steel = mat("M3Steel", (0.26, 0.31, 0.33, 1), 0.36, 0.82)
m_hazard = mat("M3HazardYellow", (0.86, 0.64, 0.12, 1), 0.38, 0.25)
m_water = mat("PumpWellWater", (0.04, 0.14, 0.17, 1), 0.10, 0.15)
m_pipe_blue = mat("PipeBlue", (0.16, 0.38, 0.46, 1), 0.38, 0.72)
m_pipe_amber = mat("PipeAmber", (0.74, 0.46, 0.14, 1), 0.38, 0.70)
m_garden_floor = mat("GardenFloor", (0.18, 0.17, 0.15, 1), 0.78, 0.08)
m_garden_wall = mat("GardenWall", (0.22, 0.21, 0.19, 1), 0.80, 0.08)
m_chalk = mat("ChalkRiver", (0.92, 0.94, 0.95, 1), 0.88, 0.0)
m_wood = mat("NurseryWood", (0.42, 0.30, 0.19, 1), 0.66, 0.0)
m_blanket = mat("NurseryBlanket", (0.22, 0.38, 0.42, 1), 0.85, 0.0)
m_plant = mat("NurseryGreens", (0.18, 0.46, 0.22, 1), 0.72, 0.0)
m_cradle_floor = mat("CradleDeck", (0.09, 0.11, 0.13, 1), 0.60, 0.55)
m_pod_hull = mat("PodHull", (0.74, 0.72, 0.67, 1), 0.40, 0.42)
m_pod_accent = mat("PodOrange", (0.78, 0.34, 0.14, 1), 0.36, 0.30)
m_diff_cool = mat("M3CoolDiffuser", (0.42, 0.78, 0.82, 1), 0.30, 0.0)
m_diff_warm = mat("M3WarmDiffuser", (0.98, 0.82, 0.52, 1), 0.30, 0.0)

# --- ROOM 1: PUMPS (X: -9.0..-1.0, Y: -3.4..+3.4, Z: 0..3.4) ---
# Floor slabs surrounding sunken well at (-4.8, -0.9), radius ~1.25m (rectangular cutout X:-6.0..-3.6, Y:-2.1..+0.3)
add_ue_box("PumpFl_W", -7.5, 0.0, -0.10, 3.0, 6.8, 0.20, m_pump_floor, deck)
add_ue_box("PumpFl_E", -2.3, 0.0, -0.10, 2.6, 6.8, 0.20, m_pump_floor, deck)
add_ue_box("PumpFl_N", -4.8, 1.85, -0.10, 2.4, 3.1, 0.20, m_pump_floor, deck)
add_ue_box("PumpFl_S", -4.8, -2.75, -0.10, 2.4, 1.3, 0.20, m_pump_floor, deck)
# Sunken Maintenance Well shaft (deep 2.8m below floor, water surface at -2.2m, steel walls & safety rails!)
add_ue_box("WellWall_W", -6.05, -0.9, -1.4, 0.12, 2.4, 2.8, m_pump_wall, deck)
add_ue_box("WellWall_E", -3.55, -0.9, -1.4, 0.12, 2.4, 2.8, m_pump_wall, deck)
add_ue_box("WellWall_N", -4.8, 0.35, -1.4, 2.5, 0.12, 2.8, m_pump_wall, deck)
add_ue_box("WellWall_S", -4.8, -2.15, -1.4, 2.5, 0.12, 2.8, m_pump_wall, deck)
add_ue_box("WellWater", -4.8, -0.9, -2.0, 2.42, 2.42, 0.10, m_water, deck)
# Hazard yellow safety curb & guardrails around well (so player NEVER falls in!)
add_ue_box("WellCurb_N", -4.8, 0.38, 0.08, 2.64, 0.18, 0.16, m_hazard, deck)
add_ue_box("WellCurb_S", -4.8, -2.18, 0.08, 2.64, 0.18, 0.16, m_hazard, deck)
add_ue_box("WellCurb_W", -6.06, -0.9, 0.08, 0.18, 2.48, 0.16, m_hazard, deck)
add_ue_box("WellCurb_E", -3.54, -0.9, 0.08, 0.18, 2.48, 0.16, m_hazard, deck)
for rz in (0.55, 1.02):
    add_ue_box(f"RailN_{rz}", -4.8, 0.38, rz, 2.64, 0.05, 0.05, m_hazard, deck)
    add_ue_box(f"RailS_{rz}", -4.8, -2.18, rz, 2.64, 0.05, 0.05, m_hazard, deck)
    add_ue_box(f"RailW_{rz}", -6.06, -0.9, rz, 0.05, 2.56, 0.05, m_hazard, deck)
    add_ue_box(f"RailE_{rz}", -3.54, -0.9, rz, 0.05, 2.56, 0.05, m_hazard, deck)
for px in (-6.06, -4.8, -3.54):
    for py in (0.38, -2.18):
        add_ue_box(f"Post_{px}_{py}", px, py, 0.54, 0.07, 0.07, 1.08, m_steel, deck)

# Pumps walls & ceiling
add_ue_box("PumpCeil", -5.0, 0.0, 3.50, 8.2, 7.0, 0.20, m_pump_wall, deck)
add_ue_box("PumpWall_W", -9.10, 0.0, 1.70, 0.20, 7.0, 3.6, m_pump_wall, deck)
add_ue_box("PumpWall_N", -5.0, 3.50, 1.70, 8.2, 0.20, 3.6, m_pump_wall, deck)
add_ue_box("PumpWall_S", -5.0, -3.50, 1.70, 8.2, 0.20, 3.6, m_pump_wall, deck)
# East partition Pumps <-> Garden at X=-1.0 with snug 1.28m x 2.34m doorway centered at Y=0 (door frame 1.38x2.38m)
add_ue_box("PumpGarden_N", -1.0, 2.07, 1.70, 0.26, 2.86, 3.6, m_pump_wall, deck)
add_ue_box("PumpGarden_S", -1.0, -2.07, 1.70, 0.26, 2.86, 3.6, m_pump_wall, deck)
add_ue_box("PumpGarden_Top", -1.0, 0.0, 2.92, 0.26, 1.32, 1.16, m_pump_wall, deck)

# Pumps Hero Set-Dressing: Twin Hydraulic Tanks flanking HYD/04 panel + Air Canister beside Diverter panel (100% clear text!)
add_ue_box("HydBench", -6.0, 3.05, 0.52, 2.6, 0.65, 1.04, m_steel, deck)
add_ue_cyl("HydTankA", -7.12, 2.98, 1.72, 0.23, 1.32, m_pipe_amber, deck)
add_ue_cyl("HydTankB", -4.88, 2.98, 1.72, 0.23, 1.32, m_pipe_blue, deck)
add_ue_cyl("HydBypass", -6.78, 2.84, 1.24, 0.12, 0.40, m_hazard, deck)
add_ue_box("DivPedestal", -3.0, 3.05, 0.56, 2.1, 0.62, 1.12, m_steel, deck)
add_ue_cyl("AirCanister", -2.02, 2.95, 1.66, 0.22, 1.06, m_hazard, deck)
# Heavy overhead & south pipes feeding Left (Well) & Right (Nursery) acoustic backpressure ports
add_ue_cyl("LeftPipeVert", -2.95, -3.10, 1.65, 0.16, 3.1, m_pipe_blue, deck)
add_ue_cyl("RightPipeVert", -2.25, -3.10, 1.65, 0.16, 3.1, m_pipe_amber, deck)
add_ue_box("PipeListenerBox", -2.60, -2.95, 1.22, 1.05, 0.26, 0.42, m_steel, deck)
add_ue_box("PumpLightBar", -5.0, 0.0, 3.36, 4.4, 0.36, 0.08, m_diff_cool, deck)
# Structural ribs along Pumps
for rx in (-8.2, -6.2, -3.8, -1.8):
    add_ue_box(f"PRibN_{rx}", rx, 3.32, 1.7, 0.18, 0.22, 3.4, m_steel, deck)
    add_ue_box(f"PRibS_{rx}", rx, -3.32, 1.7, 0.18, 0.22, 3.4, m_steel, deck)

# --- ROOM 2: SEVENTH NURSERY / GARDEN (X: -1.0..+7.0, Y: -3.4..+3.4, Z: 0..3.4) ---
add_ue_box("GardenFl", 3.0, 0.0, -0.10, 8.0, 6.8, 0.20, m_garden_floor, deck)
add_ue_box("GardenCeil", 3.0, 0.0, 3.50, 8.0, 7.0, 0.20, m_garden_wall, deck)
add_ue_box("GardenWall_N", 3.0, 3.50, 1.70, 8.0, 0.20, 3.6, m_garden_wall, deck)
add_ue_box("GardenWall_S", 3.0, -3.50, 1.70, 8.0, 0.20, 3.6, m_garden_wall, deck)
# Inner Nursery acoustic bulkhead wall at X=+0.65 (snug 1.28m x 2.34m opening at Y=0 for NurseryGate!)
add_ue_box("NurseryPart_N", 0.65, 2.07, 1.70, 0.26, 2.86, 3.4, m_pump_wall, deck)
add_ue_box("NurseryPart_S", 0.65, -2.07, 1.70, 0.26, 2.86, 3.4, m_pump_wall, deck)
add_ue_box("NurseryPart_Top", 0.65, 0.0, 2.87, 0.26, 1.32, 1.06, m_pump_wall, deck)
# East partition Garden <-> Cradle at X=+7.0 with snug 1.28m x 2.34m doorway at Y=0
add_ue_box("GardenCradle_N", 7.0, 2.07, 1.70, 0.26, 2.86, 3.6, m_pump_wall, deck)
add_ue_box("GardenCradle_S", 7.0, -2.07, 1.70, 0.26, 2.86, 3.6, m_pump_wall, deck)
add_ue_box("GardenCradle_Top", 7.0, 0.0, 2.92, 0.26, 1.32, 1.16, m_pump_wall, deck)

# Xiao Sui's white chalk "river" line painted along the floor ("看见地上的白线，别踩啊。小穗画的，她说那是河。")
for seg in range(10):
    sx = -0.3 + seg * 0.66
    sy = 0.28 * math.sin(seg * 0.72) + 0.55
    add_ue_box(f"ChalkRiver_{seg}", sx, sy, 0.008, 0.64, 0.08, 0.012, m_chalk, deck)

# Six small nursery refuge bunks & 6 little folding wooden stools + small vegetable planter!
for idx in range(3):
    bx = 2.4 + idx * 1.45
    # Bunk frame + soft blanket
    add_ue_box(f"BunkBase_{idx}", bx, -2.45, 0.24, 1.15, 1.55, 0.44, m_wood, deck)
    add_ue_box(f"BunkMat_{idx}", bx, -2.45, 0.50, 1.05, 1.45, 0.14, m_blanket, deck)
    # Little wooden stools lined up near bunks
    add_ue_box(f"StoolA_{idx}", bx - 0.28, -1.25, 0.18, 0.34, 0.34, 0.36, m_wood, deck)
    add_ue_box(f"StoolB_{idx}", bx + 0.28, -1.25, 0.18, 0.34, 0.34, 0.36, m_wood, deck)
# Small glowing nursery hydroponic vegetable box behind the door ("门后是一小畦青菜")
add_ue_box("PlanterBox", 1.45, 2.75, 0.40, 1.25, 0.72, 0.80, m_wood, deck)
add_ue_box("PlanterSoil", 1.45, 2.75, 0.82, 1.12, 0.58, 0.08, m_plant, deck)
add_ue_box("GardenWarmLight1", 3.6, 0.2, 3.36, 3.8, 0.42, 0.08, m_diff_warm, deck)
add_ue_box("GardenWarmLight2", -0.15, 0.0, 3.36, 0.9, 0.35, 0.08, m_diff_cool, deck)

# --- ROOM 3: ESCAPE POD BAY / CRADLE (X: +7.0..+14.6, Y: -3.4..+3.4, Z: 0..3.4) ---
add_ue_box("CradleFl", 10.8, 0.0, -0.10, 7.6, 6.8, 0.20, m_cradle_floor, deck)
add_ue_box("CradleCeil", 10.8, 0.0, 3.50, 7.6, 7.0, 0.20, m_pump_wall, deck)
add_ue_box("CradleWall_N", 10.8, 3.50, 1.70, 7.6, 0.20, 3.6, m_pump_wall, deck)
add_ue_box("CradleWall_E", 14.70, 0.0, 1.70, 0.20, 7.0, 3.6, m_pod_hull, deck)
# Panoramic South Porthole Wall at Y = -3.45 (wide 4.8m orbital window X: 7.8..12.6, Z: 0.9..2.65!)
add_ue_box("CradleSouth_Low", 10.8, -3.45, 0.45, 7.6, 0.22, 0.90, m_pump_wall, deck)
add_ue_box("CradleSouth_High", 10.8, -3.45, 3.08, 7.6, 0.22, 0.84, m_pump_wall, deck)
add_ue_box("CradleSouth_W", 7.4, -3.45, 1.75, 0.80, 0.22, 1.90, m_pump_wall, deck)
add_ue_box("CradleSouth_E", 13.6, -3.45, 1.75, 2.20, 0.22, 1.90, m_pump_wall, deck)
add_ue_box("CradleMullion", 10.2, -3.42, 1.75, 0.14, 0.24, 1.80, m_steel, deck)
add_ue_box("CradleRail", 10.2, -2.95, 0.96, 4.6, 0.06, 0.06, m_steel, deck)

# Docked Escape Pod Cabin Gantry (East side X: 11.4..14.5)
add_ue_box("PodArch_N", 11.4, 2.25, 1.70, 0.36, 2.3, 3.4, m_pod_accent, deck)
add_ue_box("PodArch_S", 11.4, -2.25, 1.70, 0.36, 2.3, 3.4, m_pod_accent, deck)
add_ue_box("PodArch_Top", 11.4, 0.0, 3.05, 0.36, 4.8, 0.70, m_pod_accent, deck)
# Boarding seats inside Pod Cabin (for CenYao, LiangQiu, and up to 6 children!)
add_ue_box("PodBench_N", 13.1, 2.15, 0.38, 2.6, 0.72, 0.46, m_pod_hull, deck)
add_ue_box("PodBench_NBack", 13.1, 2.48, 0.88, 2.6, 0.14, 0.66, m_pod_accent, deck)
add_ue_box("PodBench_S", 13.1, -1.85, 0.38, 2.6, 0.72, 0.46, m_pod_hull, deck)
add_ue_box("PodBench_SBack", 13.1, -2.18, 0.88, 2.6, 0.14, 0.66, m_pod_accent, deck)
# Boarding check-in desk + Launch pedestal
add_ue_box("ManifestDesk", 10.4, 1.65, 0.52, 0.95, 0.72, 1.04, m_steel, deck)
add_ue_box("LaunchDesk", 12.6, 1.25, 0.56, 1.15, 0.68, 1.12, m_steel, deck)
add_ue_box("CradleLightBar", 10.6, 0.0, 3.36, 4.8, 0.36, 0.08, m_diff_cool, deck)

export_batch(deck, "SM_M3_Deck.fbx")

# ==============================================================================
# 2. TACTILE M3 PROPS & WALL PANELS
# ==============================================================================
# A. Hydraulics Schematic Panel (1.30m x 0.86m)
clear_scene()
p = add_uv_panel("HydPanel", 1.30, 0.86, 0.04, mat("HydFace", (1, 1, 1, 1)), mat("HydEdge", (0.16, 0.20, 0.22, 1)))
export_batch([p], "SM_M3_HydraulicsPanel.fbx")

# B. Diverter Warning Plate (1.16m x 0.78m)
clear_scene()
p = add_uv_panel("DivPanel", 1.16, 0.78, 0.04, mat("DivFace", (1, 1, 1, 1)), mat("DivEdge", (0.86, 0.64, 0.12, 1)))
export_batch([p], "SM_M3_DiverterPanel.fbx")

# C. Winch Gantry & Cable Basket (over the Maintenance Well)
clear_scene()
wg = []
ms = mat("WinchSteel", (0.28, 0.33, 0.35, 1), 0.38, 0.82)
my = mat("WinchYellow", (0.88, 0.66, 0.14, 1), 0.36, 0.28)
add_ue_box("WinchLegW", -1.15, 0.0, 1.25, 0.14, 0.14, 2.50, ms, wg)
add_ue_box("WinchLegE", 1.15, 0.0, 1.25, 0.14, 0.14, 2.50, ms, wg)
add_ue_box("WinchBeam", 0.0, 0.0, 2.45, 2.50, 0.22, 0.22, my, wg)
add_ue_cyl("WinchDrum", 0.0, 0.0, 2.15, 0.18, 0.56, ms, wg, rot=(0, math.pi / 2, 0))
add_ue_cyl("WinchCable", 0.0, 0.0, 0.60, 0.025, 3.0, ms, wg)
export_batch(wg, "SM_M3_WinchGantry.fbx")

# D. Whale Mural Wall Board (3.10m x 1.74m — centerpiece of Seventh Nursery!)
clear_scene()
p = add_uv_panel("WhaleMural", 3.10, 1.74, 0.04, mat("WhaleFace", (1, 1, 1, 1)), mat("WhaleEdge", (0.22, 0.21, 0.19, 1)))
export_batch([p], "SM_M3_WhaleMural.fbx")

# E. Resonance CRT Coupler Panel (0.96m x 0.66m)
clear_scene()
p = add_uv_panel("ResPanel", 0.96, 0.66, 0.05, mat("ResFace", (1, 1, 1, 1)), mat("ResEdge", (0.12, 0.18, 0.15, 1)))
export_batch([p], "SM_M3_ResonancePanel.fbx")

# F. Boarding Manifest Clipboard (0.44m x 0.56m flat on desk)
clear_scene()
p = add_uv_panel("ManifestBoard", 0.44, 0.56, 0.02, mat("ManifestFace", (1, 1, 1, 1)), mat("ManifestEdge", (0.20, 0.24, 0.26, 1)))
export_batch([p], "SM_M3_ManifestBoard.fbx")

# G. Launch Console Panel (1.02m x 0.64m)
clear_scene()
p = add_uv_panel("LaunchPanel", 1.02, 0.64, 0.04, mat("LaunchFace", (1, 1, 1, 1)), mat("LaunchEdge", (0.14, 0.22, 0.20, 1)))
export_batch([p], "SM_M3_LaunchPanel.fbx")

# H. Brass Manual Signal Lamp (SIG/10 mounted by South Porthole pointing South -Y toward Chao Xun!)
clear_scene()
lp = []
mb = mat("LampBrass", (0.76, 0.58, 0.22, 1), 0.28, 0.88)
md = mat("LampDark", (0.14, 0.17, 0.19, 1), 0.45, 0.72)
ml = mat("LampLens", (0.98, 0.94, 0.78, 1), 0.10, 0.0)
add_ue_cyl("LampStand", 0.0, 0.0, 0.52, 0.07, 1.04, md, lp)
add_ue_cyl("LampBase", 0.0, 0.0, 0.04, 0.22, 0.08, md, lp)
add_ue_cyl("LampBarrel", 0.0, -0.05, 1.12, 0.18, 0.44, mb, lp, rot=(math.pi / 2, 0, 0))
add_ue_cyl("LampGlass", 0.0, -0.27, 1.12, 0.15, 0.04, ml, lp, rot=(math.pi / 2, 0, 0))
add_ue_box("LampHandle", 0.22, 0.06, 1.12, 0.08, 0.18, 0.06, mb, lp)
export_batch(lp, "SM_M3_SignalLamp.fbx")

print("M3_MEDICAL_GEOMETRY_OK")
