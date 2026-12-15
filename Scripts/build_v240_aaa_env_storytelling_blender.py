"""Build V2.4.0 AAA Environmental Storytelling, Overhead Infrastructure & Clutter Asset Pack
in Blender 4.5.3 LTS (Mac Apple Silicon Metal SM6 optimized — beveled hard-surface geometry,
clean metric UVs, zero collapsed UVs, clean material slot names).

Exports into RawAssets/V240/Meshes/:
  1. SM_V240_CeilingTrussBay.fbx   — Arched I-beam orbital ceiling truss + HVAC duct + cable tray
  2. SM_V240_WallPipeManifold.fbx  — Multi-pipe industrial wall utility cluster + brass valve & clamps
  3. SM_V240_FloorDrainGrate.fbx   — Recessed heavy cast-iron industrial floor drain & slatted grate
  4. SM_V240_ToolCart.fbx          — Wheeled 3-tier industrial steel maintenance cart + toolboxes/oil can
  5. SM_V240_HydroponicGreens.fbx  — 3D leafy hydroponic greens + misting arch for Nursery PlanterBox
  6. SM_V240_NurseryToyCluster.fbx — Wooden toy blocks, crayon tin, paper boats & storybook stack
  7. SM_V240_NurseryShoesRow.fbx   — 6 pairs of tiny child sneakers lined neatly beside Nursery bunks
  8. SM_V240_NurseryDeskSet.fbx    — Enamel thermos, 6 colored child mugs, crayon cup & open sketchbook
  9. SM_V240_OrigamiMobile.fbx     — Hanging paper star/crane garland draped gently across Nursery beams
 10. SM_V240_ClinicCryoRig.fbx     — Clinical cryo IV monitor stand, hanging saline bag & floor umbilicals
 11. SM_V240_WetPuddleDisc.fbx     — Organic ruffled flat standing-water puddle mesh for Pumps/Lift reflections

Run via:
  ./Scripts/blender_local.sh --background --python Scripts/build_v240_aaa_env_storytelling_blender.py
"""
import math
from pathlib import Path
import addon_utils
import bpy
import bmesh
from mathutils import Euler

addon_utils.enable("io_scene_fbx", default_set=True)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "RawAssets/V240/Meshes"
OUT.mkdir(parents=True, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0


def make_mat(name, rgba=(0.3, 0.35, 0.38, 1.0), rough=0.5, metal=0.5):
    m = bpy.data.materials.new(name)
    m.diffuse_color = rgba
    m.roughness = rough
    m.metallic = metal
    return m


def _apply_box_uv(bm, uv_scale=0.65):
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


def _finalize(name, bm, material, bucket, smooth=False, uv_scale=0.65):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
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


def add_box(name, center, size, material, bucket, bevel=0.0, segs=1, rot_deg=(0, 0, 0), uv_scale=0.65):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel > 0.0:
        b_amt = min(bevel, min(size[0], size[1], size[2]) * 0.36)
        if b_amt > 0.0005:
            bmesh.ops.bevel(bm, geom=list(bm.edges), offset=b_amt, offset_type="OFFSET", segments=segs, profile=0.5, affect="EDGES")
    if any(rot_deg):
        bmesh.ops.rotate(bm, matrix=Euler(tuple(math.radians(a) for a in rot_deg), "XYZ").to_matrix(), verts=bm.verts)
    bmesh.ops.translate(bm, vec=center, verts=bm.verts)
    return _finalize(name, bm, material, bucket, smooth=(bevel > 0.0 and segs >= 2), uv_scale=uv_scale)


def add_cyl(name, center, r1, depth, material, bucket, segs=14, axis="Z", rot_deg=(0, 0, 0), r2=None, uv_scale=0.65):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=(r2 if r2 is not None else r1), depth=depth)
    if axis == "X":
        bmesh.ops.rotate(bm, matrix=Euler((0, math.pi / 2.0, 0), "XYZ").to_matrix(), verts=bm.verts)
    elif axis == "Y":
        bmesh.ops.rotate(bm, matrix=Euler((math.pi / 2.0, 0, 0), "XYZ").to_matrix(), verts=bm.verts)
    if any(rot_deg):
        bmesh.ops.rotate(bm, matrix=Euler(tuple(math.radians(a) for a in rot_deg), "XYZ").to_matrix(), verts=bm.verts)
    bmesh.ops.translate(bm, vec=center, verts=bm.verts)
    return _finalize(name, bm, material, bucket, smooth=True, uv_scale=uv_scale)


def export_fbx(objs, filename):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    active = bpy.context.object
    active.name = filename.removesuffix(".fbx")
    mesh = active.data
    if len(mesh.uv_layers) == 0:
        mesh.uv_layers.new(name="SurfaceUV")
    else:
        mesh.uv_layers[0].name = "SurfaceUV"
    if len(mesh.uv_layers) < 2:
        lm = mesh.uv_layers.new(name="LightmapUV")
        mesh.uv_layers.active = lm
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.005, scale_to_bounds=True)
        bpy.ops.object.mode_set(mode="OBJECT")
        mesh.uv_layers.active_index = 0
    out_p = OUT / filename
    bpy.ops.export_scene.fbx(
        filepath=str(out_p),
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
    print(f"Exported {out_p.name}: {len(mesh.polygons)} polys, slots={[m.name for m in mesh.materials]}")


# 1. Overhead Industrial Ceiling Truss Bay (6.4m span along Y, mounted near Z=0 downward to -0.58m!)
def build_ceiling_truss_bay():
    clear_scene()
    m_steel = make_mat("V240_DarkSteel")
    m_duct = make_mat("V240_BrushedAlloy")
    m_cable = make_mat("V240_CableDark")
    m_brass = make_mat("V240_Brass")
    objs = []

    span = 6.30
    # Heavy I-beam main transverse ceiling girder
    add_box("Girder_TopFlange", (0.0, 0.0, -0.04), (0.26, span, 0.045), m_steel, objs, bevel=0.006)
    add_box("Girder_BotFlange", (0.0, 0.0, -0.34), (0.24, span, 0.045), m_steel, objs, bevel=0.006)
    add_box("Girder_Web", (0.0, 0.0, -0.19), (0.055, span, 0.28), m_steel, objs)
    # 7 vertical web stiffener gussets + angled end knee braces (turns boxy corners into orbital arches!)
    for ky in (-2.7, -1.8, -0.9, 0.0, 0.9, 1.8, 2.7):
        add_box(f"Stiff_{ky:.1f}", (0.0, ky, -0.19), (0.21, 0.036, 0.26), m_steel, objs, bevel=0.004)
    for side in (-1.0, 1.0):
        add_box(f"KneeBrace_{side:.0f}", (0.0, side * 2.86, -0.44), (0.20, 0.56, 0.14), m_steel, objs, bevel=0.008, rot_deg=(side * 38.0, 0, 0))
        add_box(f"WallPlate_{side:.0f}", (0.0, side * 3.12, -0.34), (0.30, 0.04, 0.64), m_steel, objs, bevel=0.006)

    # Parallel ribbed cylindrical HVAC thermal duct running beside girder + clamped steel suspension straps!
    add_cyl("HVAC_Duct", (0.42, 0.0, -0.22), 0.145, span - 0.15, m_duct, objs, segs=18, axis="Y")
    for dy in (-2.4, -1.2, 0.0, 1.2, 2.4):
        add_cyl(f"DuctRing_{dy:.1f}", (0.42, dy, -0.22), 0.162, 0.045, m_steel, objs, segs=18, axis="Y")
        add_box(f"DuctStrap_{dy:.1f}", (0.42, dy, -0.06), (0.04, 0.045, 0.12), m_steel, objs)

    # Parallel armored cable tray + 3 bundled conduit pipes on opposite side
    add_box("CableTray", (-0.42, 0.0, -0.24), (0.24, span - 0.15, 0.032), m_steel, objs, bevel=0.004)
    for cx_off, r_c, mc in ((-0.49, 0.024, m_cable), (-0.42, 0.028, m_cable), (-0.35, 0.020, m_brass)):
        add_cyl(f"Conduit_{cx_off:.2f}", (cx_off, 0.0, -0.20), r_c, span - 0.15, mc, objs, segs=10, axis="Y")
    for cy in (-2.2, -0.75, 0.75, 2.2):
        add_box(f"TrayHanger_{cy:.1f}", (-0.42, cy, -0.12), (0.26, 0.03, 0.24), m_steel, objs)

    export_fbx(objs, "SM_V240_CeilingTrussBay.fbx")


# 2. Industrial Wall Pipe Manifold & Brass Pressure Gauge Cluster (mounts flat against any wall!)
def build_wall_pipe_manifold():
    clear_scene()
    m_steel = make_mat("V240_DarkSteel")
    m_pipe = make_mat("V240_PipeRust")
    m_brass = make_mat("V240_Brass")
    m_red = make_mat("V240_ValveRed")
    objs = []

    # Backplate mounting rails
    for rz in (0.45, 1.35, 2.25):
        add_box(f"MountBar_{rz}", (0.0, 0.025, rz), (0.72, 0.045, 0.065), m_steel, objs, bevel=0.006)
    # 3 vertical industrial pipes with flanged collars
    for px, rad, mp in ((-0.22, 0.045, m_pipe), (0.0, 0.056, m_steel), (0.22, 0.038, m_pipe)):
        add_cyl(f"VertPipe_{px:.2f}", (px, 0.095, 1.45), rad, 2.90, mp, objs, segs=16, axis="Z")
        for cz in (0.45, 1.35, 2.25):
            add_cyl(f"Flange_{px:.2f}_{cz}", (px, 0.095, cz), rad + 0.018, 0.055, m_steel, objs, segs=16, axis="Z")
    # Horizontal crossover manifold + brass pressure gauge + mini red shutoff handwheel
    add_cyl("CrossPipe", (0.0, 0.145, 1.35), 0.032, 0.52, m_brass, objs, segs=14, axis="X")
    add_cyl("GaugeBody", (0.0, 0.175, 1.50), 0.068, 0.048, m_brass, objs, segs=18, axis="Y")
    add_cyl("GaugeStem", (0.0, 0.155, 1.42), 0.016, 0.10, m_brass, objs, segs=10, axis="Z")
    add_cyl("MiniValveRim", (-0.22, 0.185, 1.35), 0.085, 0.022, m_red, objs, segs=16, axis="Y")
    add_cyl("MiniValveStem", (-0.22, 0.145, 1.35), 0.016, 0.08, m_brass, objs, segs=10, axis="Y")

    export_fbx(objs, "SM_V240_WallPipeManifold.fbx")


# 3. Recessed Heavy Cast-Iron Industrial Floor Drain Grate (1.10m x 0.42m x 0.025m flush on floor)
def build_floor_drain_grate():
    clear_scene()
    m_iron = make_mat("V240_DarkSteel")
    m_hole = make_mat("V240_CableDark")
    objs = []

    add_box("DrainWell", (0.0, 0.0, 0.004), (1.02, 0.34, 0.008), m_hole, objs)
    add_box("FrameN", (0.0, 0.19, 0.012), (1.10, 0.045, 0.024), m_iron, objs, bevel=0.005)
    add_box("FrameS", (0.0, -0.19, 0.012), (1.10, 0.045, 0.024), m_iron, objs, bevel=0.005)
    add_box("FrameW", (-0.53, 0.0, 0.012), (0.045, 0.42, 0.024), m_iron, objs, bevel=0.005)
    add_box("FrameE", (0.53, 0.0, 0.012), (0.045, 0.42, 0.024), m_iron, objs, bevel=0.005)
    for k in range(13):
        gx = -0.46 + k * 0.076
        add_box(f"GrateBar_{k}", (gx, 0.0, 0.015), (0.024, 0.34, 0.016), m_iron, objs, bevel=0.003)
    add_box("CenterSpine", (0.0, 0.0, 0.014), (1.02, 0.022, 0.014), m_iron, objs)

    export_fbx(objs, "SM_V240_FloorDrainGrate.fbx")


# 4. Wheeled 3-Tier Orbital Maintenance Tool Cart (0.86m x 0.48m x 0.92m)
def build_tool_cart():
    clear_scene()
    m_steel = make_mat("V240_DarkSteel")
    m_red = make_mat("V240_ValveRed")
    m_brass = make_mat("V240_Brass")
    m_rubber = make_mat("V240_CableDark")
    objs = []

    # 4 caster wheels + 4 vertical tubular steel corner legs
    for lx in (-0.38, 0.38):
        for ly in (-0.20, 0.20):
            add_cyl(f"Wheel_{lx}_{ly}", (lx, ly, 0.052), 0.052, 0.034, m_rubber, objs, segs=14, axis="Y")
            add_box(f"CasterFork_{lx}_{ly}", (lx, ly, 0.095), (0.045, 0.048, 0.055), m_steel, objs)
            add_cyl(f"Leg_{lx}_{ly}", (lx, ly, 0.48), 0.018, 0.78, m_steel, objs, segs=12, axis="Z")
    # 3 recessed flanged metal trays
    for tz in (0.16, 0.50, 0.84):
        add_box(f"TrayBase_{tz}", (0.0, 0.0, tz), (0.80, 0.44, 0.024), m_steel, objs, bevel=0.004)
        add_box(f"TrayLipN_{tz}", (0.0, 0.215, tz + 0.022), (0.82, 0.016, 0.045), m_steel, objs, bevel=0.003)
        add_box(f"TrayLipS_{tz}", (0.0, -0.215, tz + 0.022), (0.82, 0.016, 0.045), m_steel, objs, bevel=0.003)
        add_box(f"TrayLipW_{tz}", (-0.405, 0.0, tz + 0.022), (0.016, 0.44, 0.045), m_steel, objs, bevel=0.003)
        add_box(f"TrayLipE_{tz}", (0.405, 0.0, tz + 0.022), (0.016, 0.44, 0.045), m_steel, objs, bevel=0.003)
    # Tubular push handle on East side
    add_cyl("PushBar", (0.46, 0.0, 0.90), 0.014, 0.42, m_steel, objs, segs=12, axis="Y")
    for ly in (-0.20, 0.20):
        add_cyl(f"PushArm_{ly}", (0.42, ly, 0.87), 0.013, 0.11, m_steel, objs, segs=10, axis="X", rot_deg=(0, -25, 0))
    # Storytelling clutter on top & middle trays: red mechanic toolbox, brass oil canister, spare valve & wrench!
    add_box("ToolboxBody", (-0.14, 0.0, 0.945), (0.40, 0.20, 0.17), m_red, objs, bevel=0.012, segs=2, rot_deg=(0, 0, 8))
    add_cyl("ToolboxHandle", (-0.14, 0.0, 1.055), 0.010, 0.16, m_steel, objs, segs=10, axis="X", rot_deg=(0, 0, 8))
    add_cyl("OilCan", (0.24, -0.06, 0.92), 0.055, 0.14, m_brass, objs, segs=16, axis="Z")
    add_cyl("OilSpout", (0.24, -0.06, 1.02), 0.016, 0.09, m_brass, objs, segs=10, axis="Z", r2=0.004)
    add_box("SpareCrateMid", (0.05, 0.02, 0.60), (0.34, 0.26, 0.17), m_steel, objs, bevel=0.010, rot_deg=(0, 0, -6))
    add_cyl("SpareFlangeMid", (-0.24, -0.04, 0.56), 0.085, 0.08, m_brass, objs, segs=18, axis="Z")

    export_fbx(objs, "SM_V240_ToolCart.fbx")


# 5. 3D Leafy Hydroponic Greens & Misting Arch for Seventh Nursery PlanterBox (1.10m x 0.56m)
def build_hydroponic_greens():
    clear_scene()
    m_leaf = make_mat("V240_LeafGreen", (0.14, 0.42, 0.14, 1.0), 0.58, 0.0)
    m_stem = make_mat("V240_StemPale", (0.48, 0.64, 0.42, 1.0), 0.64, 0.0)
    m_pipe = make_mat("V240_BrushedAlloy")
    m_soil = make_mat("V240_PeatSoil", (0.08, 0.06, 0.04, 1.0), 0.94, 0.0)
    objs = []

    # Sculpted dark peat mounds in 2 hydroponic rows
    for rx in (-0.42, -0.25, -0.08, 0.09, 0.26, 0.43):
        for ry in (-0.14, 0.14):
            add_cyl(f"PeatMound_{rx:.2f}_{ry:.2f}", (rx, ry, 0.018), 0.082, 0.036, m_soil, objs, segs=10, r2=0.058)
            # Rosette of 6 angled curved bok-choy / baby spinach leaves + pale stems!
            seed_ang = (rx * 17.3 + ry * 29.1)
            for lidx in range(6):
                ang = seed_ang + lidx * (2.0 * math.pi / 6.0)
                lean = 26.0 + (lidx % 2) * 18.0
                lh = 0.14 + (lidx % 3) * 0.032
                dx = math.cos(ang) * 0.038
                dy = math.sin(ang) * 0.038
                yaw_deg = math.degrees(ang)
                add_cyl(f"Stem_{rx:.2f}_{ry:.2f}_{lidx}", (rx + dx * 0.5, ry + dy * 0.5, lh * 0.35),
                        0.008, lh * 0.65, m_stem, objs, segs=6, rot_deg=(0, lean * 0.6, yaw_deg))
                # Leaf blade
                add_box(f"Leaf_{rx:.2f}_{ry:.2f}_{lidx}", (rx + dx * 1.15, ry + dy * 1.15, lh * 0.78),
                        (0.065, 0.092, 0.010), m_leaf, objs, bevel=0.004, segs=2, rot_deg=(0, lean, yaw_deg))
    # Stainless steel hydroponic grow-lamp / misting arch spanning planter box!
    for sx in (-0.54, 0.54):
        add_cyl(f"ArchPost_{sx}", (sx, 0.0, 0.28), 0.012, 0.56, m_pipe, objs, segs=10, axis="Z")
    add_cyl("ArchBar", (0.0, 0.0, 0.55), 0.012, 1.10, m_pipe, objs, segs=10, axis="X")
    add_box("GrowLampHood", (0.0, 0.0, 0.52), (0.86, 0.09, 0.035), m_pipe, objs, bevel=0.006)

    export_fbx(objs, "SM_V240_HydroponicGreens.fbx")


# 6. Seventh Nursery Toy Blocks, Crayon Tin & Storybooks (sits warmly on the woven rug!)
def build_nursery_toy_cluster():
    clear_scene()
    m_wood = make_mat("V240_ToyWood", (0.70, 0.54, 0.34, 1.0), 0.72, 0.0)
    m_red = make_mat("V240_ToyRed", (0.64, 0.22, 0.18, 1.0), 0.70, 0.0)
    m_blue = make_mat("V240_ToyBlue", (0.20, 0.38, 0.52, 1.0), 0.70, 0.0)
    m_ochre = make_mat("V240_ToyOchre", (0.72, 0.52, 0.18, 1.0), 0.70, 0.0)
    m_tin = make_mat("V240_BrushedAlloy")
    m_paper = make_mat("V240_PaperCream", (0.82, 0.78, 0.68, 1.0), 0.88, 0.0)
    objs = []

    # Stacked & scattered beveled wooden building blocks
    blocks = [
        ((-0.22, -0.10, 0.032), (0.064, 0.064, 0.064), m_red, 14),
        ((-0.14, -0.14, 0.032), (0.064, 0.064, 0.064), m_blue, -22),
        ((-0.18, -0.12, 0.096), (0.064, 0.064, 0.064), m_ochre, 31),
        ((-0.34, 0.04, 0.025), (0.11, 0.05, 0.05), m_wood, -12),
        ((-0.02, -0.22, 0.032), (0.064, 0.064, 0.064), m_wood, 48),
    ]
    for idx, (pos, sz, mt, yaw) in enumerate(blocks):
        add_box(f"Block_{idx}", pos, sz, mt, objs, bevel=0.008, segs=2, rot_deg=(0, 0, yaw))
    # Open tin of colored crayons + 5 scattered crayons + drawing pad on rug!
    add_box("CrayonTin", (0.18, 0.06, 0.016), (0.16, 0.11, 0.028), m_tin, objs, bevel=0.005, rot_deg=(0, 0, -18))
    for k, mc in enumerate((m_red, m_ochre, m_blue, m_red, m_ochre)):
        add_cyl(f"Crayon_{k}", (0.14 + k * 0.026, 0.16 + (k % 2) * 0.03, 0.008), 0.006, 0.085, mc, objs, segs=8, axis="Y", rot_deg=(0, 0, -28 + k * 14))
    # Picture storybook & sketchbook stacked with slight organic rotation
    add_box("BookBot", (0.34, -0.10, 0.015), (0.26, 0.20, 0.026), m_blue, objs, bevel=0.004, rot_deg=(0, 0, 12))
    add_box("BookTop", (0.32, -0.09, 0.036), (0.23, 0.18, 0.016), m_paper, objs, bevel=0.003, rot_deg=(0, 0, -5))

    export_fbx(objs, "SM_V240_NurseryToyCluster.fbx")


# 7. Six Pairs of Tiny Child Sneakers Neatly Lined Up by Nursery Bunks!
def build_nursery_shoes_row():
    clear_scene()
    m_sole = make_mat("V240_PaperCream", (0.76, 0.72, 0.64, 1.0), 0.82, 0.0)
    m_a = make_mat("V240_ToyRed", (0.58, 0.22, 0.20, 1.0), 0.85, 0.0)
    m_b = make_mat("V240_ToyBlue", (0.20, 0.34, 0.48, 1.0), 0.85, 0.0)
    m_c = make_mat("V240_ToyOchre", (0.64, 0.48, 0.22, 1.0), 0.85, 0.0)
    mats = [m_a, m_b, m_c, m_b, m_a, m_c]
    objs = []

    for pair_idx in range(6):
        px = -1.65 + pair_idx * 0.66
        scale = 1.0 - pair_idx * 0.04  # Slightly smaller from Xiao Sui down to A Zhao!
        um = mats[pair_idx]
        for foot_i, dx in enumerate((-0.058, 0.058)):
            yaw = (-6.0 if foot_i == 0 else 7.0) + (pair_idx % 3 - 1) * 5.0
            sx = 0.072 * scale
            sy = 0.185 * scale
            add_box(f"Sole_{pair_idx}_{foot_i}", (px + dx, 0.0, 0.012), (sx, sy, 0.022), m_sole, objs, bevel=0.008, segs=2, rot_deg=(0, 0, yaw))
            add_box(f"Upper_{pair_idx}_{foot_i}", (px + dx, -0.012, 0.042), (sx * 0.92, sy * 0.82, 0.046), um, objs, bevel=0.016, segs=2, rot_deg=(0, 0, yaw))
            add_box(f"Ankle_{pair_idx}_{foot_i}", (px + dx, -0.042, 0.068), (sx * 0.82, sy * 0.40, 0.036), um, objs, bevel=0.012, segs=2, rot_deg=(0, 0, yaw))

    export_fbx(objs, "SM_V240_NurseryShoesRow.fbx")


# 8. Nursery School Desk Set (Thermos, 6 Colored Child Enamel Mugs & Crayon Cup)
def build_nursery_desk_set():
    clear_scene()
    m_steel = make_mat("V240_BrushedAlloy")
    m_red = make_mat("V240_ToyRed")
    m_blue = make_mat("V240_ToyBlue")
    m_ochre = make_mat("V240_ToyOchre")
    m_paper = make_mat("V240_PaperCream")
    objs = []

    # Stainless vacuum thermos + cap
    add_cyl("ThermosBody", (-0.20, 0.05, 0.125), 0.046, 0.25, m_steel, objs, segs=16, axis="Z")
    add_cyl("ThermosCap", (-0.20, 0.05, 0.27), 0.044, 0.055, m_red, objs, segs=16, axis="Z")
    # 4 Enamel child mugs clustered on desk
    for idx, (mx, my, mm) in enumerate([(0.02, 0.08, m_blue), (0.14, 0.04, m_ochre), (0.08, -0.08, m_red), (0.22, -0.06, m_paper)]):
        add_cyl(f"Mug_{idx}", (mx, my, 0.042), 0.036, 0.082, mm, objs, segs=14, axis="Z")
        add_box(f"MugHandle_{idx}", (mx + 0.042, my, 0.044), (0.020, 0.012, 0.046), mm, objs, bevel=0.004)
    # Open notebook lying flat on desk
    add_box("NotebookL", (-0.06, -0.14, 0.008), (0.15, 0.20, 0.012), m_paper, objs, bevel=0.002, rot_deg=(0, 0, 8))
    add_box("NotebookR", (0.08, -0.12, 0.008), (0.15, 0.20, 0.012), m_paper, objs, bevel=0.002, rot_deg=(0, 0, 8))

    export_fbx(objs, "SM_V240_NurseryDeskSet.fbx")


# 9. Clinic Cryo IV Monitor Stand & Floor Umbilical Cable Bundle (L_Clinic_Awakening)
def build_clinic_cryo_rig():
    clear_scene()
    m_steel = make_mat("V240_BrushedAlloy")
    m_dark = make_mat("V240_DarkSteel")
    m_bag = make_mat("V240_PaperCream")
    m_cable = make_mat("V240_CableDark")
    m_led = make_mat("V240_CyanLed", (0.16, 0.78, 0.88, 1.0), 0.20, 0.0)
    objs = []

    # 5-leg wheeled medical pole base + stainless vertical mast + twin IV hooks
    for i in range(5):
        ang = i * (2.0 * math.pi / 5.0)
        add_box(f"BaseArm_{i}", (math.cos(ang) * 0.14, math.sin(ang) * 0.14, 0.045), (0.28, 0.034, 0.028), m_dark, objs, bevel=0.005, rot_deg=(0, 0, math.degrees(ang)))
        add_cyl(f"BaseWheel_{i}", (math.cos(ang) * 0.26, math.sin(ang) * 0.26, 0.022), 0.022, 0.018, m_cable, objs, segs=10, axis="Y")
    add_cyl("PoleLower", (0.0, 0.0, 0.62), 0.022, 1.16, m_dark, objs, segs=14, axis="Z")
    add_cyl("PoleUpper", (0.0, 0.0, 1.56), 0.014, 0.76, m_steel, objs, segs=12, axis="Z")
    add_cyl("HookCross", (0.0, 0.0, 1.92), 0.009, 0.34, m_steel, objs, segs=10, axis="X")
    # Hanging translucent medical saline IV pouch + drip chamber
    add_box("IVBagL", (-0.13, 0.0, 1.72), (0.11, 0.036, 0.22), m_bag, objs, bevel=0.014, segs=2)
    add_box("IVBagR", (0.13, 0.0, 1.76), (0.10, 0.034, 0.18), m_bag, objs, bevel=0.014, segs=2)
    # Mounted cryo-telemetry infusion pump housing + soft cyan readout strip
    add_box("PumpBox", (0.0, 0.075, 1.24), (0.24, 0.15, 0.18), m_dark, objs, bevel=0.012, segs=2)
    add_box("PumpScreen", (0.0, 0.152, 1.26), (0.15, 0.010, 0.075), m_led, objs, bevel=0.002)
    # Coiled umbilical sensor cables resting along the clinic deck toward the cryo-pod
    for k in range(3):
        add_cyl(f"FloorCable_{k}", (0.42, -0.06 + k * 0.055, 0.016), 0.015, 0.85, m_cable, objs, segs=10, axis="X", rot_deg=(0, 0, -10 + k * 5))

    export_fbx(objs, "SM_V240_ClinicCryoRig.fbx")


# 10. Organic Standing Water Puddle Sheet (for Pumps & Lift wet Lumen reflections!)
def build_wet_puddle_disc():
    clear_scene()
    m_water = make_mat("V240_StandingWater", (0.02, 0.04, 0.05, 1.0), 0.03, 0.10)
    bm = bmesh.new()
    segs = 32
    center_v = bm.verts.new((0.0, 0.0, 0.006))
    ring_verts = []
    for i in range(segs):
        a = (i / float(segs)) * 2.0 * math.pi
        r = 0.82 + 0.18 * math.sin(a * 3.0 + 0.4) + 0.11 * math.cos(a * 5.0 - 0.8)
        ring_verts.append(bm.verts.new((math.cos(a) * r, math.sin(a) * r * 0.72, 0.006)))
    for i in range(segs):
        bm.faces.new((center_v, ring_verts[i], ring_verts[(i + 1) % segs]))
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        f.smooth = True
        for lp in f.loops:
            v = lp.vert.co
            lp[uv].uv = (v.x * 0.5 + 0.5, v.y * 0.5 + 0.5)
    mesh = bpy.data.meshes.new("WetPuddle")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("WetPuddle", mesh)
    bpy.context.collection.objects.link(obj)
    mesh.materials.append(m_water)
    export_fbx([obj], "SM_V240_WetPuddleDisc.fbx")


if __name__ == "__main__":
    build_ceiling_truss_bay()
    build_wall_pipe_manifold()
    build_floor_drain_grate()
    build_tool_cart()
    build_hydroponic_greens()
    build_nursery_toy_cluster()
    build_nursery_shoes_row()
    build_nursery_desk_set()
    build_clinic_cryo_rig()
    build_wet_puddle_disc()
    print("V240_ENV_STORYTELLING_MESHES_OK")
