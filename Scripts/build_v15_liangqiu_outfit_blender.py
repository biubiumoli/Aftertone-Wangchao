"""Build bespoke tailored nursery outfit for 4K MetaHuman Liang Qiu (long-sleeve damp-teal knit sweater,
relaxed dark-slate work trousers, and soft cloth shoes) directly fitted to her exact UE 5.8 BodyMesh!

Run via:
  /Applications/Blender.app/Contents/MacOS/Blender -b --python \
    ./Scripts/build_v15_liangqiu_outfit_blender.py
"""
from pathlib import Path
import json
import math
from pathlib import Path
import addon_utils
import bmesh
import bpy
from mathutils import Vector

addon_utils.enable("io_scene_fbx", default_set=True)

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "RawAssets/M3/Characters_V15"
BODY_OBJ = DIR / "LiangQiu_MH_FullBody.obj"
SHOULDER_OBJ = DIR / "LiangQiu_MH_Shoulder.obj"
BONES_JSON = DIR / "LiangQiu_MH_Bones.json"
OUT_FBX = DIR / "SM_LiangQiu_Outfit.fbx"


def smoothstep(x, a, b):
    t = max(0.0, min(1.0, (x - a) / (b - a))) if abs(b - a) > 1e-6 else (1.0 if x >= b else 0.0)
    return t * t * (3.0 - 2.0 * t)


def load_obj_cm(path):
    verts = []
    tris = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("v "):
            _, x, y, z = line.split()
            # Keep raw UE component-space cm scaled to Blender meters (1m = 100cm -> FBX import convert_scene_unit=True restores exact cm!)
            # Note: UE +Y -> Blender -Y when using standard FBX, OR keep raw XYZ and import with KEEP_XYZ_AXES + convert_scene=False!
            verts.append(Vector((float(x) * 0.01, float(y) * 0.01, float(z) * 0.01)))
        elif line.startswith("f "):
            parts = line.split()[1:4]
            tris.append(tuple(int(p.split("/")[0]) - 1 for p in parts))
    return verts, tris


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    bones_raw = json.loads(BONES_JSON.read_text(encoding="utf-8"))["bones_cm"]
    bones = {k: Vector((v[0] * 0.01, v[1] * 0.01, v[2] * 0.01)) for k, v in bones_raw.items()}
    verts, tris = load_obj_cm(BODY_OBJ)
    # FullBody already covers Z=[-0.1, 144.1]cm continuously including full shoulders, trapezius & collarbone!
    body_mesh = bpy.data.meshes.new("LQ_BodyRef")
    body_mesh.from_pydata(verts, [], tris)
    bm_ref = bmesh.new()
    bm_ref.from_mesh(body_mesh)
    bmesh.ops.recalc_face_normals(bm_ref, faces=bm_ref.faces)
    bm_ref.to_mesh(body_mesh)
    bm_ref.free()
    body_mesh.update()
    verts = [v.co.copy() for v in body_mesh.vertices]
    tris = [tuple(p.vertices) for p in body_mesh.polygons if len(p.vertices) == 3]
    body_normals = [v.normal.copy() for v in body_mesh.vertices]

    # Key anatomical frames (in meters, exact UE component space!)
    sh_l, el_l, wr_l = bones["upperarm_l"], bones["lowerarm_l"], bones["hand_l"]
    sh_r, el_r, wr_r = bones["upperarm_r"], bones["lowerarm_r"], bones["hand_r"]
    pelvis = bones["pelvis"]
    neck = bones["neck_01"]
    th_l, ca_l, ft_l = bones["thigh_l"], bones["calf_l"], bones["foot_l"]
    th_r, ca_r, ft_r = bones["thigh_r"], bones["calf_r"], bones["foot_r"]

    def arm_proj(p, side):
        sh, el, wr = (sh_l, el_l, wr_l) if side == "l" else (sh_r, el_r, wr_r)
        # Segment 1: shoulder -> elbow, Segment 2: elbow -> wrist
        u1 = (el - sh).normalized()
        l1 = (el - sh).length
        t1 = (p - sh).dot(u1)
        d1 = (p - (sh + u1 * max(0.0, min(l1, t1)))).length

        u2 = (wr - el).normalized()
        l2 = (wr - el).length
        t2 = (p - el).dot(u2)
        d2 = (p - (el + u2 * max(0.0, min(l2, t2)))).length

        # Axial distance from wrist toward hand (>0 means past wrist into hand!)
        past_wrist = (p - wr).dot(u2)
        in_arm = ((d1 < 0.095 and t1 > -0.02) or (d2 < 0.085 and t2 > -0.02)) and (abs(p.x) > 0.145)
        return in_arm, past_wrist, (t1 + max(0.0, t2)) / max(1e-4, l1 + l2)

    def build_part(name, mat_name, tri_filter, deform_fn, uv_fn, smooth_iters=8, solidify_m=0.0035):
        used_tris = [t for t in tris if tri_filter(t)]
        v_map = {}
        new_verts = []
        new_tris = []
        for a, b, c in used_tris:
            tri_out = []
            for vi in (a, b, c):
                if vi not in v_map:
                    v_map[vi] = len(new_verts)
                    new_verts.append(deform_fn(verts[vi], body_normals[vi]))
                tri_out.append(v_map[vi])
            new_tris.append(tuple(tri_out))

        m = bpy.data.meshes.new(name + "_Mesh")
        m.from_pydata(new_verts, [], new_tris)
        m.polygons.foreach_set("use_smooth", [True] * len(m.polygons))
        m.update()

        mat = bpy.data.materials.new(mat_name)
        m.materials.append(mat)

        obj = bpy.data.objects.new(name, m)
        scene.collection.objects.link(obj)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)

        # Gentle smooth so cloth drapes naturally over anatomy without sharp muscle/rib creases
        if smooth_iters > 0:
            sm = obj.modifiers.new("DrapeSmooth", "SMOOTH")
            sm.factor = 0.45
            sm.iterations = smooth_iters
            bpy.ops.object.modifier_apply(modifier=sm.name)

        # Clean thickness so sleeve cuffs, sweater hem, and collar have real 3D fabric edge
        if solidify_m > 0.0:
            sol = obj.modifiers.new("Thickness", "SOLIDIFY")
            sol.thickness = solidify_m
            sol.offset = 1.0  # strictly outward so inner face never pokes inward toward skin!
            bpy.ops.object.modifier_apply(modifier=sol.name)

        # Clean seamless UVs
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        uv_layer = bm.loops.layers.uv.verify()
        for f in bm.faces:
            f.smooth = True
            for loop in f.loops:
                loop[uv_layer].uv = uv_fn(loop.vert.co)
        bm.to_mesh(obj.data)
        bm.free()
        obj.data.update()
        return obj

    # -------------------------------------------------------------------------
    # 1. TAILORED LONG-SLEEVE KNIT SWEATER (full shoulders + neat crewneck Z~143.5cm down to hip hem Z~82cm!)
    # -------------------------------------------------------------------------
    def sweater_tri(t):
        c = (verts[t[0]] + verts[t[1]] + verts[t[2]]) / 3.0
        # Full shoulder & collarbone coverage up to Z=143.6 cm; neat classic crewneck dip ONLY at front center throat!
        neck_cut = 1.436 - 0.022 * smoothstep(c.y, 0.02, 0.08) * (1.0 - smoothstep(abs(c.x), 0.045, 0.095))
        if c.z > neck_cut or c.z < 0.820:
            return False
        # Strictly exclude hands cleanly at the wrist (wrist sits at |X| = 46.0 cm -> stop sleeve cuff at |X| = 43.2 cm!)
        if abs(c.x) > 0.432:
            return False
        for side in ("l", "r"):
            in_arm, past_w, _ = arm_proj(c, side)
            if in_arm and past_w > -0.022:
                return False
        return True

    def sweater_deform(p, n):
        q = p.copy()
        in_l, pw_l, _ = arm_proj(p, "l")
        in_r, pw_r, _ = arm_proj(p, "r")
        if in_l or in_r:
            # Slim tailored knit long sleeve (+1.0 cm clearance)
            pw = pw_l if in_l else pw_r
            cuff = smoothstep(pw, -0.08, -0.02)
            off = 0.011 * (1.0 - 0.18 * cuff)
            q += n * off
        else:
            # Slim tailored knit sweater (+0.95..1.4 cm, gently bridging waist without puffiness!)
            waist_ease = math.exp(-((p.z - 1.05) / 0.10) ** 2) * 0.0055
            hem_flare = smoothstep(0.92, 0.820, p.z) * 0.0085
            collar_tuck = smoothstep(1.38, 1.435, p.z)
            off = (0.0095 + waist_ease + hem_flare) * (1.0 - 0.25 * collar_tuck)
            q += n * off
        return q

    def sweater_uv(co):
        if abs(co.x) > 0.215:
            ang = math.atan2(co.z - 1.18, co.y)
            return (0.5 + ang / (2.0 * math.pi), (abs(co.x) - 0.18) / 0.42)
        ang = math.atan2(co.x, co.y)
        return (0.5 + ang / (2.0 * math.pi), (co.z - 0.82) / 0.62)

    o_sweater = build_part("LQ_Sweater", "M_LQ_Sweater", sweater_tri, sweater_deform, sweater_uv, smooth_iters=4, solidify_m=0.0028)

    # -------------------------------------------------------------------------
    # 2. TAILORED STRAIGHT-LEG WORK TROUSERS (waist Z=96.5cm down to ankle/shoe collar Z=4.5cm, ZERO shin poke!)
    # -------------------------------------------------------------------------
    def trousers_tri(t):
        c = (verts[t[0]] + verts[t[1]] + verts[t[2]]) / 3.0
        if c.z > 0.965 or c.z < 0.045:
            return False
        if abs(c.x) > 0.245:
            return False
        return True

    def trousers_deform(p, n):
        q = p.copy()
        waist_t = smoothstep(0.88, 0.965, p.z)
        knee_ease = math.exp(-((p.z - 0.48) / 0.11) ** 2) * 0.007  # Gentle extra ease over bent seated knee
        # Strictly positive outward normal offset everywhere (NO shrinkage over narrow front shin/ankle!)
        off = 0.0075 * waist_t + (0.0135 + knee_ease) * (1.0 - waist_t)
        q += n * off
        return q

    def trousers_uv(co):
        leg_cx = 0.11 if co.x >= 0.0 else -0.11
        ang = math.atan2(co.x - leg_cx, co.y - 0.02)
        return (0.5 + ang / (2.0 * math.pi), (co.z - 0.05) / 0.92)

    o_trousers = build_part("LQ_Trousers", "M_LQ_Trousers", trousers_tri, trousers_deform, trousers_uv, smooth_iters=3, solidify_m=0.0026)

    # -------------------------------------------------------------------------
    # 3. CLASSIC SOFT CLOTH NURSERY SHOES ("布鞋": smooth rounded toebox via per-foot convex hull — ZERO toe bumps!)
    # -------------------------------------------------------------------------
    def build_cloth_shoes():
        m = bpy.data.meshes.new("LQ_Shoes_Mesh")
        mat = bpy.data.materials.new("M_LQ_Shoes")
        m.materials.append(mat)
        bm = bmesh.new()
        uv_layer = bm.loops.layers.uv.verify()
        for side_sign in (1.0, -1.0):
            foot_pts = [
                verts[i] + body_normals[i] * 0.011
                for i in range(len(verts))
                if verts[i].z <= 0.112 and (verts[i].x * side_sign > 0.01) and abs(verts[i].x) < 0.28
            ]
            if not foot_pts:
                continue
            # Also add slightly extended toe/heel/sole points so the shoe has a crisp flat sole & rounded toe!
            min_z = min(p.z for p in foot_pts)
            max_y = max(p.y for p in foot_pts)
            sub_bm = bmesh.new()
            for p in foot_pts:
                q = p.copy()
                if q.z < 0.018:
                    q.z = min(q.z, min_z - 0.002)
                if q.y > max_y - 0.06:
                    q.y += 0.012
                sub_bm.verts.new(q)
            sub_bm.verts.ensure_lookup_table()
            res = bmesh.ops.convex_hull(sub_bm, input=list(sub_bm.verts))
            # Delete unused interior verts
            unused = [v for v in sub_bm.verts if not v.link_faces]
            if unused:
                bmesh.ops.delete(sub_bm, geom=unused, context="VERTS")
            # Subdivide once cleanly so bone-weight transfer along heel/ball/toe bends smoothly!
            bmesh.ops.subdivide_edges(sub_bm, edges=list(sub_bm.edges), cuts=2, use_grid_fill=True)
            bmesh.ops.recalc_face_normals(sub_bm, faces=sub_bm.faces)
            # Copy into combined shoes bmesh
            vmap = {}
            for v in sub_bm.verts:
                vmap[v.index] = bm.verts.new(v.co)
            for f in sub_bm.faces:
                try:
                    nf = bm.faces.new([vmap[v.index] for v in f.verts])
                    nf.material_index = 0
                    nf.smooth = True
                    for loop in nf.loops:
                        loop[uv_layer].uv = (loop.vert.co.y * 4.0, loop.vert.co.z * 5.0)
                except ValueError:
                    pass
            sub_bm.free()
        bm.to_mesh(m)
        bm.free()
        m.update()
        obj = bpy.data.objects.new("LQ_Shoes", m)
        scene.collection.objects.link(obj)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        sm = obj.modifiers.new("ShoeSmooth", "SMOOTH")
        sm.factor = 0.35
        sm.iterations = 3
        bpy.ops.object.modifier_apply(modifier=sm.name)
        return obj

    o_shoes = build_cloth_shoes()

    # Join all 3 garment parts cleanly into ONE unified multi-material StaticMesh FBX!
    bpy.ops.object.select_all(action="DESELECT")
    for o in (o_sweater, o_trousers, o_shoes):
        o.select_set(True)
    bpy.context.view_layer.objects.active = o_sweater
    bpy.ops.object.join()
    outfit = bpy.context.view_layer.objects.active
    outfit.name = "SM_LiangQiu_Outfit"
    outfit.data.name = "SM_LiangQiu_Outfit"

    # Verify bounds & clean export (preserve exact XYZ axes in meters; UE imports with KEEP_XYZ_AXES + convert_scene_unit=True!)
    zs = [v.co.z for v in outfit.data.vertices]
    bpy.ops.object.select_all(action="DESELECT")
    outfit.select_set(True)
    # CRITICAL: axis_forward="-Y", axis_up="Z" is Blender's identity axis mapping (X->X, Y->Y, Z->Z)
    # so UE KEEP_XYZ_AXES imports SM_LiangQiu_Outfit in exact 1:1 lockstep with SKM_MHC_LiangQiu_BodyMesh!
    bpy.ops.export_scene.fbx(
        filepath=str(OUT_FBX),
        use_selection=True,
        object_types={"MESH"},
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        path_mode="AUTO",
    )
    ys = [v.co.y for v in outfit.data.vertices]
    print(f"LQ_OUTFIT_BUILT_OK verts={len(outfit.data.vertices)} polys={len(outfit.data.polygons)} y=[{min(ys)*100:.1f},{max(ys)*100:.1f}]cm z=[{min(zs)*100:.1f},{max(zs)*100:.1f}]cm mats={[m.name for m in outfit.data.materials]}")


if __name__ == "__main__":
    main()
