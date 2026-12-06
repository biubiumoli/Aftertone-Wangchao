"""Generate M2 Act 1 3-room interconnected orbital deck + ships + tactile props in Blender.

Run via: ./Scripts/blender_local.sh --python Scripts/export_m2_act1.py
All coordinates authored directly in UE cm / 100 (meters) with Y negated on export
to match KEEP_XYZ_AXES FBX import identically to export_clinic.py!
"""
import math
from pathlib import Path
import bpy
import bmesh
from mathutils import Matrix

ROOT = Path(__file__).resolve().parents[1]
SRC_ART = ROOT.parent / "aftertone/art"
OUT = ROOT / "RawAssets/Act1"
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
    """Add an axis-aligned box specified in UE meters (X, Y, Z). Mirrors Y for Blender->UE KEEP_XYZ_AXES."""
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


def add_uv_panel(name, w, d, h, m_front, m_back=None, m_side=None, origin=(0, 0, 0)):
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
        elif f.normal.z < -0.7:
            f.material_index = 2 if m_back else 0
            for lp in f.loops:
                v = lp.vert.co
                lp[uv].uv = (0.5 - (v.x - origin[0]) / w, (v.y - origin[1]) / d + 0.5)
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
    if m_back:
        mesh.materials.append(m_back)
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
# 1. INTERCONNECTED 3-ROOM ACT 1 ORBITAL ARCHITECTURE (SM_Act1_Deck.fbx)
#    Dock:     X[-10.6, -4.4], Y[-2.6, +2.6], Z[0, 3.3]
#    Commons:  X[-4.4,  +4.4], Y[-3.8, +4.6], Z[0, 3.6]
#    Quarters: X[-3.0,  +3.0], Y[+4.6, +10.2], Z[0, 3.2]
# ==============================================================================
clear_scene()
deck_objs = []
m_deck = mat("Act1Deck", (0.055, 0.075, 0.082, 1), 0.72, 0.58)
m_wall = mat("Act1Bulkhead", (0.14, 0.18, 0.19, 1), 0.70, 0.45)
m_warm_wall = mat("QuartersWall", (0.20, 0.21, 0.19, 1), 0.76, 0.20)
m_steel = mat("Act1Steel", (0.28, 0.33, 0.34, 1), 0.38, 0.80)
m_diffuser = mat("Act1Diffuser", (0.48, 0.72, 0.74, 1), 0.35, 0.0)
m_warm_diff = mat("QuartersDiffuser", (0.95, 0.78, 0.52, 1), 0.35, 0.0)
m_cable_med = mat("CableMedicalGreen", (0.12, 0.68, 0.48, 1), 0.35, 0.15)
m_cable_rel = mat("CableRelayAmber", (0.86, 0.48, 0.12, 1), 0.35, 0.15)
m_bunk = mat("QuartersBunk", (0.24, 0.28, 0.30, 1), 0.80, 0.10)
m_blanket = mat("QuartersBlanket", (0.34, 0.42, 0.44, 1), 0.88, 0.0)
m_console = mat("Act1Console", (0.11, 0.15, 0.16, 1), 0.48, 0.62)

# --- DOCK (Airlock) ---
add_ue_box("DockFloor", -7.5, 0.0, -0.06, 6.2, 5.2, 0.12, m_deck, deck_objs)
add_ue_box("DockCeiling", -7.5, 0.0, 3.36, 6.2, 5.2, 0.12, m_wall, deck_objs)
add_ue_box("DockNorthWall", -7.5, 2.66, 1.65, 6.2, 0.14, 3.3, m_wall, deck_objs)
add_ue_box("DockSouthWall", -7.5, -2.66, 1.65, 6.2, 0.14, 3.3, m_wall, deck_objs)
# West wall with orbital airlock viewport overlooking Docked Lifeboat
add_ue_box("DockWestSill", -10.66, 0.0, 0.52, 0.14, 5.3, 1.04, m_wall, deck_objs)
add_ue_box("DockWestLintel", -10.66, 0.0, 2.95, 0.14, 5.3, 0.72, m_wall, deck_objs)
for y in (-2.5, -1.2, 1.2, 2.5):
    add_ue_box(f"DockWestMullion_{y}", -10.64, y, 1.80, 0.14, 0.12, 1.62, m_steel, deck_objs)
# Partition between Dock & Commons (X=-4.4) with snug doorway Y[-0.64, +0.64], Z[0, 2.34] (door frame is 1.38x2.38m)
add_ue_box("DockPartNorth", -4.40, 2.645, 1.80, 0.26, 4.01, 3.60, m_wall, deck_objs)
add_ue_box("DockPartSouth", -4.40, -2.225, 1.80, 0.26, 3.17, 3.60, m_wall, deck_objs)
add_ue_box("DockPartHeader", -4.40, 0.0, 2.97, 0.26, 1.32, 1.26, m_wall, deck_objs)
# Ribs & linear diffusers in Dock
for x in (-9.6, -8.0, -6.4, -5.0):
    add_ue_box(f"DockRibN_{x}", x, 2.55, 1.65, 0.08, 0.08, 3.3, m_steel, deck_objs)
    add_ue_box(f"DockRibS_{x}", x, -2.55, 1.65, 0.08, 0.08, 3.3, m_steel, deck_objs)
add_ue_box("DockLight1", -7.5, 0.0, 3.26, 3.2, 0.14, 0.04, m_diffuser, deck_objs)
# Dock workbenches for Buoy & Cell cradle & Locker cabinet
add_ue_box("DockBuoyBench", -6.4, -2.15, 0.48, 1.5, 0.75, 0.96, m_console, deck_objs)
add_ue_box("DockCellPedestal", -6.4, 2.10, 0.52, 1.1, 0.68, 1.04, m_console, deck_objs)
add_ue_box("DockLockerBody", -8.2, 2.32, 1.02, 0.90, 0.48, 2.04, m_console, deck_objs)
add_ue_box("DockLockerDoor", -8.2, 2.07, 1.02, 0.84, 0.03, 1.94, m_steel, deck_objs)

# --- COMMONS (Tide Hall) ---
add_ue_box("CommonsFloor", 0.0, 0.4, -0.06, 8.8, 8.4, 0.12, m_deck, deck_objs)
add_ue_box("CommonsCeiling", 0.0, 0.4, 3.66, 8.8, 8.4, 0.12, m_wall, deck_objs)
# East wall (X=+4.4) housing Clinic door & Lift door
add_ue_box("CommonsEastWall", 4.46, 0.4, 1.80, 0.14, 8.5, 3.60, m_wall, deck_objs)
# South panoramic orbital viewport wall (Y=-3.8) overlooking Earth & Chao Xun tender!
add_ue_box("CommonsSouthSill", 0.0, -3.86, 0.46, 8.9, 0.16, 0.92, m_wall, deck_objs)
add_ue_box("CommonsSouthLintel", 0.0, -3.86, 3.22, 8.9, 0.16, 0.82, m_wall, deck_objs)
for x in (-4.3, -2.2, 0.0, 2.2, 4.3):
    add_ue_box(f"CommonsMullion_{x}", x, -3.84, 1.86, 0.12, 0.16, 1.94, m_steel, deck_objs)
# North partition between Commons & Quarters (Y=+4.6) with open doorway X[-0.8, +0.8], Z[0, 2.38]
add_ue_box("CommonsNorthW", -2.60, 4.60, 1.80, 3.60, 0.18, 3.60, m_wall, deck_objs)
add_ue_box("CommonsNorthE", 2.60, 4.60, 1.80, 3.60, 0.18, 3.60, m_wall, deck_objs)
add_ue_box("CommonsNorthHdr", 0.0, 4.60, 2.99, 1.70, 0.18, 1.22, m_wall, deck_objs)
# Ceiling light rails in Commons
for x in (-2.1, 2.1):
    add_ue_box(f"CommonsRail_{x}", x, 0.4, 3.55, 0.24, 6.2, 0.06, m_steel, deck_objs)
    add_ue_box(f"CommonsLight_{x}", x, 0.4, 3.51, 0.10, 5.8, 0.02, m_diffuser, deck_objs)
# Shortwave console by the panoramic viewport
add_ue_box("CommonsRadioDesk", 0.0, -3.30, 0.48, 1.65, 0.68, 0.96, m_console, deck_objs)
add_ue_box("CommonsRadioHead", 0.0, -3.45, 1.14, 1.10, 0.30, 0.36, m_steel, deck_objs)
# Central Power Distributor Pedestal (X=+1.75, Y=+0.20) + Floor Conduit Cables to Clinic & Lift!
add_ue_box("DistributorBase", 1.75, 0.20, 0.68, 0.90, 1.20, 1.36, m_console, deck_objs)
# Teal-green cable running from Distributor south-east straight to Clinic door (4.34, -1.55)
add_ue_box("CableMedA", 1.75, -0.95, 0.025, 0.12, 1.25, 0.04, m_cable_med, deck_objs)
add_ue_box("CableMedB", 3.04, -1.55, 0.025, 2.66, 0.12, 0.04, m_cable_med, deck_objs)
# Amber cable running from Distributor north-east straight to Lift door (4.34, +1.95)
add_ue_box("CableRelA", 1.75, 1.38, 0.025, 0.12, 1.25, 0.04, m_cable_rel, deck_objs)
add_ue_box("CableRelB", 3.04, 1.95, 0.025, 2.66, 0.12, 0.04, m_cable_rel, deck_objs)
# Structural deck floor seams
for x in range(-4, 5):
    add_ue_box(f"DeckSeam_{x}", float(x), 0.4, 0.002, 0.015, 8.2, 0.004, m_steel, deck_objs)

# --- QUARTERS (Shift Dormitory) ---
add_ue_box("QuartersFloor", 0.0, 7.4, -0.06, 6.0, 5.6, 0.12, m_deck, deck_objs)
add_ue_box("QuartersCeiling", 0.0, 7.4, 3.26, 6.0, 5.6, 0.12, m_warm_wall, deck_objs)
add_ue_box("QuartersNorthWall", 0.0, 10.26, 1.60, 6.1, 0.14, 3.2, m_warm_wall, deck_objs)
add_ue_box("QuartersWestWall", -3.06, 7.4, 1.60, 0.14, 5.7, 3.2, m_warm_wall, deck_objs)
add_ue_box("QuartersEastWall", 3.06, 7.4, 1.60, 0.14, 5.7, 3.2, m_warm_wall, deck_objs)
add_ue_box("QuartersWarmLight", 0.0, 7.4, 3.16, 2.4, 0.14, 0.04, m_warm_diff, deck_objs)
# Crew bunk bed (east side), bedside nightstand (tape), study desk (roster), tool locker (kit)
add_ue_box("BunkFrame", 2.25, 6.8, 0.34, 1.25, 2.10, 0.68, m_bunk, deck_objs)
add_ue_box("BunkMattress", 2.25, 6.8, 0.74, 1.15, 2.00, 0.16, m_blanket, deck_objs)
add_ue_box("Nightstand", 2.35, 8.35, 0.38, 0.62, 0.62, 0.76, m_console, deck_objs)
add_ue_box("TapeDeckBody", 2.35, 8.35, 0.86, 0.38, 0.28, 0.20, m_steel, deck_objs)
add_ue_box("QuartersDesk", -2.20, 6.20, 0.40, 0.85, 1.50, 0.80, m_console, deck_objs)
add_ue_box("ToolCabinetBody", -1.65, 9.75, 1.02, 1.20, 0.56, 2.04, m_console, deck_objs)
add_ue_box("ToolCabinetDoor", -1.65, 9.46, 1.02, 1.12, 0.03, 1.92, m_steel, deck_objs)

export_batch(deck_objs, "SM_Act1_Deck.fbx")


# ==============================================================================
# 2. ACT 1 PROPS: Cell, Buoy Console, Evac Board, Roster Book, Distributor Panel, Locker Tag
# ==============================================================================
# 2A. Maintenance Power Cell (yellow-teal glowing battery module)
clear_scene()
m_cbody = mat("CellBody", (0.14, 0.22, 0.24, 1), 0.40, 0.72)
m_chandle = mat("CellHandle", (0.90, 0.68, 0.14, 1), 0.34, 0.25)
m_cglow = mat("CellChargeLED", (0.15, 0.90, 0.68, 1), 0.18, 0.0)
objs = []
add_ue_box("CellCore", 0, 0, 0.16, 0.24, 0.16, 0.32, m_cbody, objs)
add_ue_box("CellCap", 0, 0, 0.34, 0.26, 0.18, 0.04, m_chandle, objs)
add_ue_box("CellHandle", 0, 0, 0.39, 0.16, 0.04, 0.05, m_chandle, objs)
add_ue_box("CellLedBar", 0, -0.085, 0.22, 0.16, 0.012, 0.045, m_cglow, objs)
export_batch(objs, "SM_Act1_Cell.fbx")

# 2B. COM/02 Buoy Duplex Console
clear_scene()
m_c1 = mat("BuoyChassis", (0.12, 0.16, 0.17, 1), 0.45, 0.65)
m_c2 = mat("BuoyScreen", (0.04, 0.18, 0.16, 1), 0.22, 0.05)
m_c3 = mat("BuoyRedBtn", (0.88, 0.18, 0.14, 1), 0.30, 0.10)
m_c4 = mat("BuoyPaper", (0.90, 0.88, 0.80, 1), 0.75, 0.0)
objs = []
add_ue_box("BuoyBox", 0, 0, 0.18, 0.86, 0.44, 0.36, m_c1, objs)
add_ue_box("BuoyCRT", -0.14, -0.225, 0.22, 0.42, 0.02, 0.22, m_c2, objs)
add_ue_box("BuoyMuteSwitch", 0.26, -0.23, 0.24, 0.08, 0.05, 0.08, m_c3, objs)
add_ue_box("BuoyPaperStrip", 0.24, -0.23, 0.11, 0.24, 0.02, 0.10, m_c4, objs)
export_batch(objs, "SM_Act1_BuoyConsole.fbx")

# 2C. Evacuation Notice Board Panel (1.8 x 1.2 m wall mounted)
clear_scene()
m_bf = mat("EvacBoardFace", (0.9, 0.9, 0.9, 1), 0.55, 0.0)
m_bs = mat("EvacBoardEdge", (0.18, 0.22, 0.23, 1), 0.45, 0.70)
p = add_uv_panel("EvacBoard", 1.80, 1.20, 0.04, m_bf, m_bs, m_bs)
export_batch([p], "SM_Act1_EvacBoard.fbx")

# 2D. Quarters Height Roster Sheet (3D inspectable, 22 x 30 cm)
clear_scene()
m_rf = mat("RosterFront", (0.9, 0.9, 0.9, 1), 0.65, 0.0)
m_rs = mat("RosterEdge", (0.82, 0.80, 0.74, 1), 0.80, 0.0)
p = add_uv_panel("RosterPage", 0.22, 0.30, 0.004, m_rf, m_rf, m_rs)
export_batch([p], "SM_Act1_Roster.fbx")

# 2E. Distributor Schematic Faceplate (0.96 x 0.72 m)
clear_scene()
m_df = mat("DistributorFace", (0.9, 0.9, 0.9, 1), 0.38, 0.15)
m_ds = mat("DistributorEdge", (0.14, 0.18, 0.19, 1), 0.45, 0.70)
p = add_uv_panel("DistributorPanel", 0.96, 0.72, 0.03, m_df, m_ds, m_ds)
export_batch([p], "SM_Act1_DistributorPanel.fbx")

# 2F. Airlock Locker Inspection Tag (0.42 x 0.32 m)
clear_scene()
m_lf = mat("LockerTagFace", (0.9, 0.9, 0.9, 1), 0.60, 0.0)
m_ls = mat("LockerTagEdge", (0.20, 0.24, 0.25, 1), 0.50, 0.50)
p = add_uv_panel("LockerTag", 0.42, 0.32, 0.01, m_lf, m_ls, m_ls)
export_batch([p], "SM_Act1_LockerTag.fbx")


# ==============================================================================
# 3. EXPORT REAL PROTOTYPE SHIPS (Chao Xun Tender & Dock Lifeboat) FOR VIEWPORTS!
# ==============================================================================
def export_blend_ship(blend_name, out_fbx, uniform_scale=1.0):
    bpy.ops.wm.open_mainfile(filepath=str(SRC_ART / blend_name))
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0
    dg = bpy.context.evaluated_depsgraph_get()
    clones = []
    m_hull = mat("ShipHull", (0.36, 0.40, 0.41, 1), 0.46, 0.62)
    m_dark = mat("ShipDark", (0.10, 0.13, 0.14, 1), 0.55, 0.72)
    m_glow = mat("ShipNavLight", (0.24, 0.92, 0.68, 1), 0.20, 0.0)
    for o in list(bpy.data.objects):
        if o.type != "MESH":
            continue
        ev = o.evaluated_get(dg)
        me = bpy.data.meshes.new_from_object(ev, depsgraph=dg)
        if not me.polygons:
            bpy.data.meshes.remove(me)
            continue
        me.transform(Matrix.Scale(uniform_scale, 4) @ ev.matrix_world)
        me.materials.clear()
        lname = o.name.lower()
        if "light" in lname or "port" in lname:
            me.materials.append(m_glow)
        elif "dark" in lname or "throat" in lname or "welt" in lname or "belly" in lname:
            me.materials.append(m_dark)
        else:
            me.materials.append(m_hull)
        if not me.uv_layers:
            uv = me.uv_layers.new(name="SurfaceUV")
            for poly in me.polygons:
                for lp in poly.loop_indices:
                    uv.data[lp].uv = (0.5, 0.5)
        cp = bpy.data.objects.new(o.name + "_exp", me)
        bpy.context.collection.objects.link(cp)
        clones.append(cp)
    export_batch(clones, out_fbx)


export_blend_ship("Chao Xun tender.blend", "SM_ChaoXun_Tender.fbx", uniform_scale=2.2)
export_blend_ship("Dock lifeboat.blend", "SM_Dock_Lifeboat.fbx", uniform_scale=1.6)
