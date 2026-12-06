"""Generate M4 Relay Upper 3-room interconnected deck (Cargo Lift Shaft, Voice Archive Vault,
and 270-degree Panoramic Glass Outer-Ring Antenna Gallery) + moving Lift Platform + giant rotatable Dish
+ animated Reel-to-Reel Tape Deck + Copper Seal + 3D hinged Cargo Manifest + panels in Blender 4.5.3.

Rooms (UE meters, Y negated on export for KEEP_XYZ_AXES):
  Lift    (货运升降井): X[-9.0, -1.0], Y[-3.4, +3.4], Z[0.0, 3.8]
  Archive (声纹档案库): X[-1.0, +7.0], Y[-3.4, +3.4], Z[0.0, 3.4]
  Antenna (外环天线廊): X[+7.0, +15.2], Y[-3.8, +3.8], Z[0.0, 3.6]  <-- 270-degree panoramic orbital glass!
"""
from pathlib import Path
import math
from pathlib import Path
import addon_utils
import bpy
import bmesh
from mathutils import Euler

addon_utils.enable("io_scene_fbx", default_set=True)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "RawAssets/M4/Meshes"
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


def add_ue_cyl(name, cx, cy, cz, radius, depth, material, bucket, segs=24, rot=(0, 0, 0), r2=None):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                          radius1=radius, radius2=radius if r2 is None else r2, depth=depth)
    if any(rot):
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
# 1. INTERCONNECTED 3-ROOM RELAY UPPER DECK (SM_M4_Deck.fbx)
# ==============================================================================
clear_scene()
deck = []
m_lift_floor = mat("LiftDeck", (0.06, 0.075, 0.082, 1), 0.62, 0.62)
m_lift_wall = mat("LiftBulkhead", (0.13, 0.16, 0.18, 1), 0.68, 0.48)
m_steel = mat("M4Steel", (0.28, 0.33, 0.35, 1), 0.36, 0.84)
m_amber = mat("M4HazardAmber", (0.86, 0.56, 0.12, 1), 0.36, 0.30)
m_arch_floor = mat("ArchiveFloor", (0.10, 0.12, 0.13, 1), 0.56, 0.32)
m_arch_wall = mat("ArchiveWall", (0.15, 0.18, 0.19, 1), 0.72, 0.25)
m_rack = mat("TapeRackDark", (0.09, 0.11, 0.12, 1), 0.42, 0.68)
m_copper = mat("M4Copper", (0.76, 0.46, 0.24, 1), 0.26, 0.90)
m_ant_floor = mat("AntennaDeck", (0.07, 0.09, 0.11, 1), 0.48, 0.56)
m_diff_amber = mat("M4AmberDiffuser", (0.98, 0.76, 0.34, 1), 0.25, 0.0)
m_diff_cyan = mat("M4CyanDiffuser", (0.36, 0.88, 0.96, 1), 0.25, 0.0)

# --- ROOM 1: CARGO LIFT SHAFT (X: -9.0..-1.0, Y: -3.4..+3.4, Z: 0..3.8) ---
# Floor slabs surrounding cargo lift cutout at X:-6.2..-3.4, Y:-2.2..+0.4
add_ue_box("LiftFl_W", -7.6, 0.0, -0.10, 2.8, 6.8, 0.20, m_lift_floor, deck)
add_ue_box("LiftFl_E", -2.2, 0.0, -0.10, 2.4, 6.8, 0.20, m_lift_floor, deck)
add_ue_box("LiftFl_N", -4.8, 1.9, -0.10, 2.8, 3.0, 0.20, m_lift_floor, deck)
add_ue_box("LiftFl_S", -4.8, -2.8, -0.10, 2.8, 1.2, 0.20, m_lift_floor, deck)
# Shaft pit walls (deep 3.0m) + 4 heavy guide rails + safety guardrails
add_ue_box("ShaftW", -6.26, -0.9, -1.5, 0.14, 2.7, 3.0, m_lift_wall, deck)
add_ue_box("ShaftE", -3.34, -0.9, -1.5, 0.14, 2.7, 3.0, m_lift_wall, deck)
add_ue_box("ShaftN", -4.8, 0.46, -1.5, 2.9, 0.14, 3.0, m_lift_wall, deck)
add_ue_box("ShaftS", -4.8, -2.26, -1.5, 2.9, 0.14, 3.0, m_lift_wall, deck)
add_ue_box("ShaftFloor", -4.8, -0.9, -3.0, 2.9, 2.7, 0.20, m_lift_floor, deck)
for gx in (-6.12, -3.48):
    for gy in (0.34, -2.14):
        add_ue_box(f"GuideRail_{gx}_{gy}", gx, gy, 0.4, 0.14, 0.14, 6.8, m_steel, deck)
for rz in (0.55, 1.02):
    add_ue_box(f"LRailN_{rz}", -4.8, 0.48, rz, 2.92, 0.05, 0.05, m_amber, deck)
    add_ue_box(f"LRailS_{rz}", -4.8, -2.28, rz, 2.92, 0.05, 0.05, m_amber, deck)
    add_ue_box(f"LRailW_{rz}", -6.26, -0.9, rz, 0.05, 2.76, 0.05, m_amber, deck)
    add_ue_box(f"LRailE_{rz}", -3.34, -0.9, rz, 0.05, 2.76, 0.05, m_amber, deck)

# Lift walls & ceiling
add_ue_box("LiftCeil", -5.0, 0.0, 3.90, 8.2, 7.0, 0.20, m_lift_wall, deck)
add_ue_box("LiftWall_W", -9.10, 0.0, 1.90, 0.20, 7.0, 4.0, m_lift_wall, deck)
add_ue_box("LiftWall_N", -5.0, 3.50, 1.90, 8.2, 0.20, 4.0, m_lift_wall, deck)
add_ue_box("LiftWall_S", -5.0, -3.50, 1.90, 8.2, 0.20, 4.0, m_lift_wall, deck)
add_ue_box("LiftArch_N", -1.0, 2.07, 1.90, 0.26, 2.86, 4.0, m_lift_wall, deck)
add_ue_box("LiftArch_S", -1.0, -2.07, 1.90, 0.26, 2.86, 4.0, m_lift_wall, deck)
add_ue_box("LiftArch_Top", -1.0, 0.0, 3.12, 0.26, 1.32, 1.56, m_lift_wall, deck)
# Breaker cabinet pedestal & Cargo Manifest desk
add_ue_box("BreakerCab", -6.2, 3.10, 1.05, 1.65, 0.56, 2.10, m_steel, deck)
add_ue_box("ManifestDesk", -2.5, 2.55, 0.48, 1.25, 0.80, 0.96, m_steel, deck)
add_ue_box("LiftLightBar", -5.0, 0.0, 3.74, 4.4, 0.36, 0.08, m_diff_amber, deck)

# --- ROOM 2: VOICE ARCHIVE VAULT (X: -1.0..+7.0, Y: -3.4..+3.4, Z: 0..3.4) ---
add_ue_box("ArchFl", 3.0, 0.0, -0.10, 8.0, 6.8, 0.20, m_arch_floor, deck)
add_ue_box("ArchCeil", 3.0, 0.0, 3.50, 8.0, 7.0, 0.20, m_arch_wall, deck)
add_ue_box("ArchWall_N", 3.0, 3.50, 1.70, 8.0, 0.20, 3.6, m_arch_wall, deck)
add_ue_box("ArchWall_S", 3.0, -3.50, 1.70, 8.0, 0.20, 3.6, m_arch_wall, deck)
add_ue_box("ArchAnt_N", 7.0, 2.07, 1.70, 0.26, 2.86, 3.6, m_arch_wall, deck)
add_ue_box("ArchAnt_S", 7.0, -2.07, 1.70, 0.26, 2.86, 3.6, m_arch_wall, deck)
add_ue_box("ArchAnt_Top", 7.0, 0.0, 2.92, 0.26, 1.32, 1.16, m_arch_wall, deck)
# Tall archival magnetic tape storage racks lining north corners + console desks
for rx in (0.3, 1.2, 4.8, 5.7):
    add_ue_box(f"TapeRack_{rx}", rx, 2.95, 1.35, 0.72, 0.62, 2.70, m_rack, deck)
    for sy in (0.6, 1.2, 1.8, 2.3):
        add_ue_box(f"ReelRow_{rx}_{sy}", rx, 2.62, sy, 0.56, 0.08, 0.14, m_copper, deck)
add_ue_box("ReaderDesk", 3.0, 2.90, 0.52, 1.80, 0.72, 1.04, m_steel, deck)
add_ue_box("SpoolDesk", 1.2, -2.45, 0.48, 1.35, 0.85, 0.96, m_steel, deck)
add_ue_box("ReelDesk", 4.8, -2.45, 0.48, 1.35, 0.85, 0.96, m_steel, deck)
add_ue_box("ArchLightBar", 3.0, 0.0, 3.36, 4.6, 0.36, 0.08, m_diff_cyan, deck)

# --- ROOM 3: 270-DEGREE PANORAMIC GLASS OUTER-RING ANTENNA GALLERY (X: +7.0..+15.2, Y: -3.8..+3.8, Z: 0..3.6) ---
add_ue_box("AntFl", 11.1, 0.0, -0.10, 8.2, 7.6, 0.20, m_ant_floor, deck)
add_ue_box("AntCeil", 11.1, 0.0, 3.70, 8.2, 7.8, 0.20, m_lift_wall, deck)
# Low perimeter knee-walls (0.72m high) + high header beam (3.15..3.65m) -> WIDE 270-DEGREE OPEN GLASS TO SPACE!
# North perimeter: snug 1.28m x 2.34m doorway opening X:7.56..8.84 for Interact_Door_Cradle_Relay (X=8.20)!
add_ue_box("AntN_DoorFrameW", 7.28, 3.80, 1.80, 0.56, 0.26, 3.60, m_lift_wall, deck)
add_ue_box("AntN_DoorFrameE", 9.02, 3.80, 1.80, 0.36, 0.26, 3.60, m_lift_wall, deck)
add_ue_box("AntN_DoorTop", 8.20, 3.80, 2.97, 1.32, 0.26, 1.26, m_lift_wall, deck)
add_ue_box("AntN_DoorBack", 8.20, 3.94, 1.25, 1.52, 0.06, 2.50, m_lift_wall, deck)
add_ue_box("AntN_Low", 12.20, 3.80, 0.36, 6.00, 0.22, 0.72, m_lift_wall, deck)
add_ue_box("AntN_High", 12.20, 3.80, 3.35, 6.00, 0.22, 0.50, m_lift_wall, deck)
# South panoramic perimeter (full glass overlooking Earth & Chao Xun!)
add_ue_box("AntS_Low", 11.10, -3.80, 0.36, 8.20, 0.22, 0.72, m_lift_wall, deck)
add_ue_box("AntS_High", 11.10, -3.80, 3.35, 8.20, 0.22, 0.50, m_lift_wall, deck)
# East bow panoramic perimeter (full glass overlooking the giant rotating Outer Dish!)
add_ue_box("AntE_Low", 15.20, 0.0, 0.36, 0.22, 7.80, 0.72, m_lift_wall, deck)
add_ue_box("AntE_High", 15.20, 0.0, 3.35, 0.22, 7.80, 0.50, m_lift_wall, deck)
# Slim structural orbital mullions & safety rails around the 270-degree gallery
for mx in (9.2, 11.6, 14.0, 15.18):
    add_ue_box(f"AntMullN_{mx}", mx, 3.74, 1.80, 0.16, 0.18, 3.60, m_steel, deck)
    add_ue_box(f"AntMullS_{mx}", mx, -3.74, 1.80, 0.16, 0.18, 3.60, m_steel, deck)
for my in (-1.6, 1.6):
    add_ue_box(f"AntMullE_{my}", 15.18, my, 1.80, 0.18, 0.16, 3.60, m_steel, deck)
add_ue_box("AntRailS", 11.1, -3.35, 0.98, 7.6, 0.06, 0.06, m_steel, deck)
add_ue_box("AntRailN", 12.1, 3.35, 0.98, 5.8, 0.06, 0.06, m_steel, deck)
add_ue_box("AntRailE", 14.75, 0.0, 0.98, 0.06, 6.8, 0.06, m_steel, deck)
# Center RF/17 Helm Pedestal + Dish & Beacon pedestals
add_ue_box("RadarHelm", 10.4, 0.0, 0.54, 0.86, 1.40, 1.08, m_steel, deck)
add_ue_box("DishDesk", 13.0, 2.35, 0.52, 1.40, 0.72, 1.04, m_steel, deck)
add_ue_box("BeaconDesk", 13.0, -2.35, 0.52, 1.40, 0.72, 1.04, m_steel, deck)
add_ue_box("AntRingLight", 11.2, 0.0, 3.55, 5.2, 0.36, 0.08, m_diff_cyan, deck)

export_batch(deck, "SM_M4_Deck.fbx")

# ==============================================================================
# 2. HERO ANIMATED / MOVABLE PROPS (Lift Platform, Outer Dish, Tape Deck, Reels, Copper Seal)
# ==============================================================================
# A. Movable Cargo Lift Platform + Sealed Black-Box Archive Crate (rises 2.2m on circuit solve!)
clear_scene()
lp = []
ms = mat("PlatSteel", (0.28, 0.34, 0.36, 1), 0.38, 0.82)
ma = mat("PlatAmber", (0.88, 0.58, 0.14, 1), 0.36, 0.30)
mc = mat("CrateDark", (0.14, 0.22, 0.25, 1), 0.44, 0.65)
add_ue_box("PlatSlab", 0, 0, -0.12, 2.60, 2.40, 0.24, ms, lp)
add_ue_box("PlatTrimN", 0, 1.16, 0.04, 2.60, 0.08, 0.10, ma, lp)
add_ue_box("PlatTrimS", 0, -1.16, 0.04, 2.60, 0.08, 0.10, ma, lp)
add_ue_box("ArchiveCrate", 0.0, 0.35, 0.46, 1.10, 0.82, 0.92, mc, lp)
add_ue_box("CrateStrap", 0.0, 0.35, 0.94, 1.14, 0.16, 0.06, ma, lp)
export_batch(lp, "SM_M4_LiftPlatform.fbx")

# B. Giant Rotatable Outer-Ring Parabolic Dish Antenna (visible outside East 270-deg glass!)
clear_scene()
dh = []
md = mat("DishWhite", (0.82, 0.84, 0.86, 1), 0.38, 0.45)
mf = mat("DishFrame", (0.24, 0.28, 0.31, 1), 0.42, 0.80)
ml = mat("DishBeacon", (0.24, 0.92, 0.98, 1), 0.15, 0.0)
add_ue_cyl("DishMast", 0, 0, -1.2, 0.36, 2.6, mf, dh)
add_ue_box("DishYoke", 0, 0, 0.25, 0.55, 1.65, 0.42, mf, dh)
# Parabolic dish bowl facing +X (outward into deep space)
add_ue_cyl("DishBowl", 0.45, 0, 0.55, 2.25, 0.42, md, dh, segs=28, rot=(0, math.pi / 2, 0), r2=1.65)
add_ue_cyl("DishRim", 0.66, 0, 0.55, 2.28, 0.10, mf, dh, segs=28, rot=(0, math.pi / 2, 0))
# Feed horn & struts
add_ue_cyl("FeedHorn", 2.15, 0, 0.55, 0.22, 0.55, ml, dh, rot=(0, math.pi / 2, 0))
for ang in (0, 2 * math.pi / 3, 4 * math.pi / 3):
    sy = math.cos(ang) * 0.95
    sz = 0.55 + math.sin(ang) * 0.95
    add_ue_box(f"Strut_{ang:.1f}", 1.35, sy, sz, 1.65, 0.07, 0.07, mf, dh)
export_batch(dh, "SM_M4_OuterDish.fbx")

# C. Analog Reel-to-Reel Tape Deck Console + Separate Spinning Reel
clear_scene()
td = []
m_ch = mat("DeckChassis", (0.14, 0.18, 0.20, 1), 0.40, 0.70)
m_vu = mat("DeckVUGlow", (0.96, 0.74, 0.28, 1), 0.22, 0.0)
add_ue_box("DeckBase", 0, 0, 0.24, 0.86, 0.48, 0.48, m_ch, td)
add_ue_box("DeckVU", 0, 0.25, 0.34, 0.36, 0.03, 0.12, m_vu, td)
export_batch(td, "SM_M4_TapeDeck.fbx")

clear_scene()
tr = []
m_al = mat("ReelMetal", (0.78, 0.80, 0.82, 1), 0.24, 0.90)
m_tp = mat("ReelTape", (0.16, 0.10, 0.07, 1), 0.38, 0.15)
add_ue_cyl("ReelSpool", 0, 0, 0, 0.18, 0.035, m_al, tr, segs=24, rot=(math.pi / 2, 0, 0))
add_ue_cyl("ReelHub", 0, 0, 0, 0.12, 0.042, m_tp, tr, segs=24, rot=(math.pi / 2, 0, 0))
add_ue_box("ReelSpoke", 0, 0.02, 0, 0.32, 0.012, 0.035, m_tp, tr)
export_batch(tr, "SM_M4_TapeReel.fbx")

# D. Mechanical Copper Time-Stamp Disk (00:17 Gear-Tooth Seal!)
clear_scene()
cs = []
m_cu = mat("SealCopper", (0.82, 0.50, 0.24, 1), 0.24, 0.92)
m_st = mat("SealRim", (0.20, 0.24, 0.26, 1), 0.42, 0.80)
add_ue_cyl("SealBase", 0, 0, 0.04, 0.24, 0.08, m_st, cs, segs=28)
add_ue_cyl("SealDisk", 0, 0, 0.10, 0.19, 0.05, m_cu, cs, segs=28)
add_ue_box("SealNotch", 0.16, 0, 0.13, 0.06, 0.025, 0.02, m_st, cs)
export_batch(cs, "SM_M4_CopperSeal.fbx")

# E. 3D Hinged Cargo Manifest Clipboard (Base = Blue Carbon, Sheet = Top Manifest hinged at top edge!)
clear_scene()
mb = add_uv_panel("ManifestBase", 0.26, 0.34, 0.012, mat("ManifestCarbon", (1, 1, 1, 1)), mat("ManifestClip", (0.20, 0.24, 0.26, 1)))
export_batch([mb], "SM_M4_Manifest_Base.fbx")

clear_scene()
# Hinge at local Y = +0.165 in Blender -> UE -Y top edge (matches SM_Prop_Chart_Sheet exact pivot!)
ms_obj = add_uv_panel("ManifestSheet", 0.24, 0.32, 0.004, mat("ManifestTop", (1, 1, 1, 1)), mat("ManifestTop", (1, 1, 1, 1)), origin=(0, -0.155, 0))
export_batch([ms_obj], "SM_M4_Manifest_Sheet.fbx")

# F. Upright Wall Panels
for fname, w, d, fmat, emat in [
    ("SM_M4_BreakerPanel.fbx", 1.32, 0.88, "BreakerFace", "BreakerEdge"),
    ("SM_M4_ReaderPanel.fbx", 1.34, 0.90, "ReaderFace", "ReaderEdge"),
    ("SM_M4_RadarPanel.fbx", 1.06, 0.72, "RadarFace", "RadarEdge"),
    ("SM_M4_DishPanel.fbx", 1.12, 0.72, "DishFace", "DishEdge"),
    ("SM_M4_BeaconPanel.fbx", 1.12, 0.72, "BeaconFace", "BeaconEdge"),
]:
    clear_scene()
    p = add_uv_panel(fname.removesuffix(".fbx"), w, d, 0.04, mat(fmat, (1, 1, 1, 1)), mat(emat, (0.16, 0.20, 0.22, 1)))
    export_batch([p], fname)

print("M4_RELAY_GEOMETRY_OK")
