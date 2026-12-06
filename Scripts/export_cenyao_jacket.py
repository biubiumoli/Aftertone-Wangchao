"""Run blender_local.sh ../aftertone/art/CenYao_Master.blend -P Scripts/export_cenyao_jacket.py."""
import json
import math
import sys
from pathlib import Path
import bpy
import bmesh
import numpy as np
import addon_utils
from bpy_extras.node_shader_utils import PrincipledBSDFWrapper
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"Scripts"))
from canvas_maps import generate
OUT = ROOT/"RawAssets/Wardrobe"
OUT.mkdir(exist_ok=True, parents=True)
scene = bpy.context.scene
scene.frame_set(1)
rig = next(o for o in scene.objects if o.type == "ARMATURE")
rig.data.pose_position = "REST"
bpy.context.view_layer.update()
names = ["pelvis","spine_03","neck_01"] + [k+"_"+s for s in "lr" for k in ("upperarm","lowerarm","hand","index_01","middle_01","pinky_01","thigh","calf","foot")]
def cm(p):
    return [100*p.x,-100*p.y,100*p.z]
bones = {name: {key: cm(rig.matrix_world @ getattr(rig.data.bones[name],key+"_local"))
                for key in ("head","tail")} for name in names}
parts = [o for o in scene.objects if o.name.startswith(("Jacket •","Elbow reinforcement","Rivet •","Lapel felled"))
         and "continuous shoulder yoke" not in o.name]
slots = dict(zip(("Salt-washed ochre duck canvas","Faded ochre, facings and elbow reinforcements",
                  "Faded flax double-needle thread","Brushed aged nickel"),("Canvas","Facings","Seam","Snaps")))
bib_name = "Undershirt • graphite rib knit"
binding_name = "Undershirt • flat ribbed neck binding"
trousers_name = "Work trousers • weighted original leg topology"
parts.extend(scene.objects[name] for name in (bib_name, binding_name, trousers_name))
slots.update({"Washed graphite thermal knit":"Undershirt","Graphite heavy work trousers":"Trousers"})
materials = {name:bpy.data.materials.new("M_CY_"+name) for name in slots.values()}
generate(OUT)
images={k:bpy.data.images.load(str(OUT/f"T_Jacket_Canvas_{k}.png")) for k in ("BC","N","R")}
for k,image in images.items():
    image.colorspace_settings.name="sRGB" if k=="BC" else "Non-Color"
for name,mat in materials.items():
    mat.use_nodes=True
    shader=PrincipledBSDFWrapper(mat,is_readonly=False)
    shader.specular=.20
    if name=="Snaps":
        shader.base_color=(.43,.39,.32)
        shader.metallic=.85
        shader.roughness=.42
    elif name in ("Undershirt","Trousers"):
        shader.base_color=(.046,.049,.052) if name=="Undershirt" else (.058,.061,.064)
        shader.roughness=.93
    else:
        shader.base_color=(.31,.18,.07)
        shader.roughness=.87
        for key,texture in (("BC",shader.base_color_texture),("N",shader.normalmap_texture),
                            ("R",shader.roughness_texture)):
            texture.image=images[key]
            texture.scale=(4.,4.,1.)
bpy.ops.object.select_all(action="DESELECT")
copies = []
sleeve_polys = {}
part_triangles = {}
for source in parts:
    # Use the original tailoring cages, never the subdivided double-sided shell or posed stitch modifiers.
    mesh = source.data.copy()
    mesh.transform(source.matrix_world)
    obj = bpy.data.objects.new("LOD_"+source.name,mesh)
    scene.collection.objects.link(obj)
    obj.shape_key_clear()
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    side = next((s for s in "LR" if " "+s+" " in source.name or source.name.endswith(" "+s)),None)
    if side:
        elbow, wrist = [rig.matrix_world @ rig.data.bones[n+"_"+side.lower()].head_local for n in ("lowerarm","hand")]
        axis = (wrist-elbow).normalized()
        seg_len = (wrist-elbow).length
        for v in mesh.vertices:
            # The original cuff ends just before the wrist. Lengthen the lower sleeve and its hardware together.
            t = max(0,min(1,(v.co-elbow).dot(axis)/seg_len))
            v.co += .039*t*t * axis
            # Keep sleeve cleanly tucked inside folded cuff so the wrist hem never sawtooth-intersects.
            if "full shaped sleeve" in source.name and t > 0.72:
                radial_v = (v.co - elbow) - axis * (v.co - elbow).dot(axis)
                rlen = radial_v.length
                if rlen > 1e-4:
                    tc = min(1.0, (t - 0.72) / 0.14)
                    v.co -= (0.0028 * tc * tc * (3.0 - 2.0 * tc)) * (radial_v / rlen)
            elif "folded cuff" in source.name:
                radial_v = (v.co - elbow) - axis * (v.co - elbow).dot(axis)
                rlen = radial_v.length
                if rlen > 1e-4:
                    v.co += 0.0018 * (radial_v / rlen)
    for i, mat in enumerate(mesh.materials):
        mesh.materials[i] = materials[slots[mat.name]]
    if "full shaped sleeve" in source.name:
        # Tuck hidden shoulder/deltoid sleeve cap (|x| < 20.5 cm, z > 122 cm) cleanly beneath main shell & collar
        # so zero deltoid Z-fighting occurs on Audit_Front, Audit_ThreeQuarter, or Audit_Overhead.
        a_sh = rig.matrix_world @ rig.data.bones["upperarm_" + side.lower()].head_local
        for v in mesh.vertices:
            if abs(v.co.x) < 0.205 and v.co.z > 1.22:
                tx = max(0.0, min(1.0, (0.205 - abs(v.co.x)) / 0.065))
                tz = max(0.0, min(1.0, (v.co.z - 1.22) / 0.08))
                w_cap = (tx * tx * (3.0 - 2.0 * tx)) * (tz * tz * (3.0 - 2.0 * tz))
                radial_s = v.co - a_sh
                rlen = radial_s.length
                if rlen > 1e-4:
                    v.co -= (0.0075 * w_cap) * (radial_s / rlen)
                if abs(v.co.x) < 0.165 and v.co.z > 1.26:
                    tx2 = max(0.0, min(1.0, (0.165 - abs(v.co.x)) / 0.055))
                    v.co.z -= 0.014 * (tx2 * tx2 * (3.0 - 2.0 * tx2)) * (tz * tz * (3.0 - 2.0 * tz))
        radial = mesh.polygons[len(mesh.polygons)//2]
        a = rig.data.bones["upperarm_"+side.lower()].head_local
        axis = (elbow-a).normalized()
        if radial.normal.dot(radial.center-a-axis*(radial.center-a).dot(axis))<0:
            mesh.flip_normals()
    if source.name == trousers_name:
        # Remove the 5 dangling inner-ankle stray quads (z < 0.16) so both trouser hems are clean 360-deg rings,
        # then extend the uniform hem 4.2 cm downward to cover MetaHuman's ankle cleanly even at 90 deg knee flex.
        bm_tr = bmesh.new()
        bm_tr.from_mesh(mesh)
        stray = [f for f in bm_tr.faces if min(v.co.z for v in f.verts) < 0.160]
        if stray:
            bmesh.ops.delete(bm_tr, geom=stray, context="FACES")
            bmesh.ops.delete(bm_tr, geom=[v for v in bm_tr.verts if not v.link_faces], context="VERTS")
        bm_tr.to_mesh(mesh)
        bm_tr.free()
        mesh.update()
        for v in mesh.vertices:
            if v.co.z < 0.30:
                t_hem = max(0.0, min(1.0, (0.30 - v.co.z) / 0.13))
                v.co.z -= 0.042 * t_hem * t_hem
    # Tailor jacket silhouette: shorten lower hem to high-hip (z=0.892 m, +3.8 cm above pelvis & still 4.7 cm over trouser waistband)
    # so seated buttocks never notch or split the back hem; ease pinched hourglass waist into straighter boxy utility drape.
    sname_l = source.name.lower()
    if ("main shell" in sname_l or "folded placket" in sname_l or "lapel felled" in sname_l):
        for v in mesh.vertices:
            if v.co.z < 1.05:
                u = max(0.0, min(1.0, (1.05 - v.co.z) / (1.05 - 0.8338)))
                v.co.z = 1.05 - u * (1.05 - 0.892)
            if "main shell" in sname_l:
                waist_bell = math.exp(-((v.co.z - 1.04) / 0.085) ** 2)
                lat_t = max(0.0, min(1.0, (abs(v.co.x) - 0.05) / 0.09))
                lat_t = lat_t * lat_t * (3.0 - 2.0 * lat_t)
                if abs(v.co.x) > 1e-4:
                    v.co.x += math.copysign(0.009 * waist_bell * lat_t, v.co.x)
    # Trim overly wide 38 cm shoulder overhang on back/top of field collar fall without pinching front lapel tips.
    if "field collar fall" in sname_l:
        for v in mesh.vertices:
            ax = abs(v.co.x)
            back_sh = max(0.0, min(1.0, (v.co.y + 0.05) / 0.09))
            back_sh = back_sh * back_sh * (3.0 - 2.0 * back_sh)
            if ax > 0.110 and back_sh > 0.0:
                target_ax = 0.110 + 0.48 * (ax - 0.110)
                v.co.x = math.copysign(ax + (target_ax - ax) * back_sh, v.co.x)
    if source.name in (bib_name, trousers_name):
        mod=obj.modifiers.new("Fit sampling","SUBSURF")
        mod.subdivision_type="SIMPLE"
        mod.levels=1
        bpy.ops.object.modifier_apply(modifier=mod.name)
    # Preserve original clean quad tailoring topology on ALL jacket & trim panels (no DECIMATE jagged edges).
    bm=bmesh.new()
    bm.from_mesh(mesh)
    if source.name==bib_name:
        remove=[]
        for face in bm.faces:
            x,y,z=face.calc_center_median()
            # Keep undershirt cleanly behind crewneck & open front V-slit with full side coverage behind lapels,
            # while still staying clear of chest pockets and back armholes.
            v_half = 0.085 + 0.045 * max(0.0, min(1.0, (z - 0.90) / 0.38))
            in_collar = (z >= 1.275 and abs(x) <= 0.120)
            in_front = (y <= -0.020 and z >= 0.85 and abs(x) <= v_half)
            if not (in_collar or in_front):
                remove.append(face)
        bmesh.ops.delete(bm,geom=remove,context="FACES")
    bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=.000008)
    bmesh.ops.triangulate(bm,faces=list(bm.faces))
    bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.calc_area()<1e-10],context="FACES")
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context="VERTS")
    # Boundary wear follows each actual cut panel, even where two panels share a material.
    edges=[v.co.copy() for v in bm.verts if v.is_boundary]
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    boundary=KDTree(len(edges)) if edges else None
    for i,co in enumerate(edges):
        boundary.insert(co,i)
    if boundary:
        boundary.balance()
    sleeve = "full shaped sleeve" in source.name or "inside cuff facing" in source.name
    overlay = any(k in source.name.lower() for k in (
        "elbow reinforcement", "continuous shoulder yoke", "field collar fall",
        "folded placket", "gusseted pocket", "pocket flap", "folded cuff",
        "adjustable cuff tab", "lapel felled", "rivet"
    ))
    if source.name in (bib_name, binding_name):
        region = .55
    elif source.name == trousers_name:
        region = .25
    elif overlay:
        region = .72
    elif sleeve:
        region = .95
    else:
        region = .05
    high_wear=any(k in source.name.lower() for k in ("cuff","elbow","lapel","collar"))
    colors=mesh.color_attributes.new(name="Tailoring",type="FLOAT_COLOR",domain="POINT")
    for v in mesh.vertices:
        edge_fade=math.exp(-boundary.find(v.co)[2]/.006) if boundary else 0.
        shade=.98-.12*high_wear-.12*edge_fade
        colors.data[v.index].color=(shade,region,min(1.,.7*high_wear+.3*edge_fade),1.)
    # Assign continuous, seam-free tailoring UVs per panel BEFORE joining so main shell back/chest,
    # sleeves, and trousers never shatter into patchwork islands under Smart UV Project.
    while mesh.uv_layers:
        mesh.uv_layers.remove(mesh.uv_layers[0])
    uv_data = mesh.uv_layers.new(name="UVMap").data
    # Precompute arm frame when this part belongs to L/R sleeve or elbow patch.
    arm_orig = arm_axis = arm_ref_u = arm_ref_v = None
    if side:
        a_sh = rig.matrix_world @ rig.data.bones["upperarm_" + side.lower()].head_local
        a_wr = rig.matrix_world @ rig.data.bones["hand_" + side.lower()].head_local
        arm_orig = a_sh
        arm_axis = (a_wr - a_sh).normalized()
        # Seam along underarm (-Z) so outer/top/front/back of sleeve is 100% seamless.
        down_proj = Vector((0.0, 0.0, -1.0)) - arm_axis * Vector((0.0, 0.0, -1.0)).dot(arm_axis)
        arm_ref_u = down_proj.normalized()
        arm_ref_v = arm_axis.cross(arm_ref_u).normalized()
    def part_uv(co):
        if "main shell" in source.name or source.name == bib_name:
            # Cylindrical around torso center (0, -0.04); wrap seam sits at open front center (x=0, y<-0.04).
            ang = math.atan2(co.x, co.y + 0.04)  # [-pi, +pi], back (y>0) is centered at 0!
            u = 0.5 + ang / (2.0 * math.pi)
            v = (co.z - 0.80) / 0.65
            return (0.04 + 0.92 * u, 0.04 + 0.92 * max(0.0, min(1.0, v)))
        if side and ("sleeve" in source.name.lower() or "elbow" in source.name.lower() or "cuff" in source.name.lower()):
            rel = co - arm_orig
            along = rel.dot(arm_axis)
            c_u = rel.dot(arm_ref_u)
            c_v = rel.dot(arm_ref_v)
            # Wrap seam sits at -arm_ref_u? atan2(c_v, -c_u) puts wrap seam at +arm_ref_u (underarm -Z)!
            ang = math.atan2(c_v, -c_u)
            u = 0.5 + ang / (2.0 * math.pi)
            v = (along + 0.06) / 0.60
            return (0.04 + 0.92 * u, 0.04 + 0.92 * max(0.0, min(1.0, v)))
        if source.name == trousers_name:
            leg_x = 0.095 if co.x >= 0.0 else -0.095
            sgn = 1.0 if co.x >= 0.0 else -1.0
            # Wrap seam sits on inner leg inseam (toward x=0).
            ang = math.atan2(co.y + 0.02, sgn * (co.x - leg_x))
            u = 0.5 + ang / (2.0 * math.pi)
            v = (co.z - 0.10) / 0.88
            return (0.04 + 0.92 * u, 0.04 + 0.92 * max(0.0, min(1.0, v)))
        # Trim pieces (collar fall, lapels, pockets, seams, rivets): continuous local projection.
        if "collar" in source.name.lower():
            ang = math.atan2(co.x, co.y + 0.03)
            u = 0.5 + ang / (2.0 * math.pi)
            rad = math.hypot(co.x, co.y + 0.03) + 0.45 * max(0.0, 1.40 - co.z)
            v = max(0.0, min(1.0, (rad - 0.04) / 0.24))
            return (0.04 + 0.92 * u, 0.08 + 0.84 * v)
        if "lapel felled" in source.name.lower():
            return (0.08 + 0.84 * max(0.0, min(1.0, (co.x + 0.16) / 0.32)),
                    0.08 + 0.84 * max(0.0, min(1.0, (co.z - 0.80) / 0.62)))
        return (0.08 + 0.84 * max(0.0, min(1.0, (co.x + 0.22) / 0.44)),
                0.08 + 0.84 * max(0.0, min(1.0, (co.z - 0.80) / 0.62)))
    for poly in mesh.polygons:
        vs_p = [mesh.vertices[mesh.loops[li].vertex_index].co for li in poly.loop_indices]
        coords = [part_uv(co) for co in vs_p]
        us = [c[0] for c in coords]
        # Unwrap any single triangle straddling the cylindrical wrap seam cleanly without stretching across [0,1].
        if max(us) - min(us) > 0.45:
            coords = [((u + 0.92) if u < 0.5 else u, v) for u, v in coords]
            umax = max(u for u, _ in coords)
            if umax > 0.98:
                coords = [(u - (umax - 0.96), v) for u, v in coords]
        # Guarantee strictly non-degenerate UV area even for tiny edge-on trim/rivet faces.
        (u0, v0), (u1, v1), (u2, v2) = coords[0], coords[1], coords[2]
        det = (u1 - u0) * (v2 - v0) - (v1 - v0) * (u2 - u0)
        if abs(det) < 1e-6:
            nrm = poly.normal.normalized()
            t1 = nrm.orthogonal().normalized()
            t2 = nrm.cross(t1).normalized()
            c0 = vs_p[0]
            coords = [
                (max(0.02, min(0.98, 0.5 + (co - c0).dot(t1) * 1.8)),
                 max(0.02, min(0.98, 0.5 + (co - c0).dot(t2) * 1.8)))
                for co in vs_p
            ]
        for li, uv in zip(poly.loop_indices, coords):
            uv_data[li].uv = uv
    if "full shaped sleeve" in source.name:
        sleeve_polys[side] = BVHTree.FromPolygons([v.co.copy() for v in mesh.vertices],
                                                   [list(f.vertices) for f in mesh.polygons],all_triangles=True)
    for p in mesh.polygons:
        p.use_smooth=True
    part_triangles[source.name]=len(mesh.polygons)
    obj.select_set(False)
    copies.append(obj)
probe={}
for side,tree in sleeve_polys.items():
    for bone in ("upperarm","lowerarm","hand"):
        name=bone+"_"+side.lower()
        b=rig.data.bones[name]
        pos=rig.matrix_world @ b.head_local
        tangent=(rig.data.bones[("lowerarm" if bone=="upperarm" else "hand")+"_"+side.lower()].head_local -
                 rig.data.bones[("upperarm" if bone=="upperarm" else "lowerarm")+"_"+side.lower()].head_local).normalized()
        x=tangent.orthogonal().normalized()
        y=tangent.cross(x)
        d=[tree.ray_cast(pos,x*np.cos(a)+y*np.sin(a),.15)[3] for a in np.arange(24)*2*np.pi/24]
        if any(hit is None for hit in d):
            raise ValueError(f"{name} outside sleeve: {d}")
        probe[name]=[round(100*min(d),4),round(100*max(d),4)]
for o in copies:
    o.select_set(True)
bpy.context.view_layer.objects.active=copies[0]
bpy.ops.object.join()
obj=bpy.context.active_object
obj.name="CenYao_WorkJacket"
mesh=obj.data
# Preserve the clean per-panel continuous tailoring UVs assigned before joining (never shatter with smart_project).
# Keep the charts valid after either FBX or UE's V-flipped half-precision UV encoding.
# Move shared UV vertices together; protect the winding of every triangle incident to a moved point.
loops=mesh.uv_layers.active.data
raw_uv=np.array([tuple(loop.uv) for loop in loops])
chart_uv,corner=np.unique(raw_uv,axis=0,return_inverse=True)
face_ids=corner.reshape(-1,3)
incident=[[] for _ in chart_uv]
for fi,ids in enumerate(face_ids):
    for i in ids:
        incident[i].append(fi)
def determinant(tri_uv):
    e=tri_uv[:,1]-tri_uv[:,0]
    f=tri_uv[:,2]-tri_uv[:,0]
    return e[:,0]*f[:,1]-e[:,1]*f[:,0]
winding=np.sign(determinant(chart_uv[face_ids]))
assert np.all(winding)
def condition(coords,faces):
    tris=coords[face_ids[faces]]
    uv=tris.astype(np.float16).astype(float)
    a=determinant(uv)*winding[faces]
    uv[:,:,1]=1-(1-tris[:,:,1]).astype(np.float16).astype(float)
    return np.minimum(np.minimum(a,determinant(uv)*winding[faces]),determinant(tris)*winding[faces])
original=chart_uv.copy()
dirs=np.array([(u,v) for u in (-1,0,1) for v in (-1,0,1) if u or v])
all_faces=np.arange(len(face_ids))
for sweep in range(12):
    bad=np.flatnonzero(condition(chart_uv,all_faces)<1e-10)
    if len(bad)==0:
        break
    for fi in bad:
        if condition(chart_uv,[fi])[0]>=1e-10:
            continue
        best=None
        for i in face_ids[fi]:
            faces=np.asarray(incident[i])
            old=chart_uv[i].copy()
            before=condition(chart_uv,faces)
            for radius in (.35,.7,1.15,1.8,2.7):
                for delta in dirs*(radius/2048):
                    candidate=original[i]+delta
                    if np.min(candidate)<0 or np.max(candidate)>1:
                        continue
                    chart_uv[i]=candidate
                    areas=condition(chart_uv,faces)
                    gain=int((before<1e-10).sum()-(areas<1e-10).sum())
                    if gain>0 and areas[np.where(faces==fi)[0][0]]>=1e-10:
                        score=(gain,-np.linalg.norm(delta),areas.min())
                        if best is None or score>best[0]:
                            best=(score,i,candidate.copy())
                if best and best[0][0]>=1:
                    break
            chart_uv[i]=old
        if best:
            chart_uv[best[1]]=best[2]
if np.min(condition(chart_uv,all_faces))<1e-10:
    raise ValueError("Half-precision UV chart still contains a folded or collapsed triangle")
loops.foreach_set("uv",chart_uv[corner].astype(np.float32).ravel())
mesh.update()
mesh.calc_tangents()
count=len(mesh.polygons)
jacket_count=count-sum(part_triangles[n] for n in (bib_name,binding_name,trousers_name))
if not 22000<=jacket_count<=55000 or count>85000:
    raise RuntimeError(f"LOD triangle budget exceeded: jacket={jacket_count}, outfit={count}")
addon_utils.enable("io_scene_fbx",default_set=False)
path=OUT/"CenYao_WorkJacket.fbx"
bpy.ops.export_scene.fbx(filepath=str(path),use_selection=True,object_types={"MESH"},axis_forward="Y",axis_up="Z",
    apply_unit_scale=True,apply_scale_options="FBX_SCALE_NONE",bake_space_transform=True,bake_anim=False,
    mesh_smooth_type="FACE",use_tspace=True,colors_type="LINEAR",use_mesh_modifiers=False,path_mode="STRIP")
from io_scene_fbx import parse_fbx
def child(o,k):
    return next(c for c in o.elems if c.id==k)
doc,_=parse_fbx.parse(str(path))
geo=child(child(doc,b"Objects"),b"Geometry")
def array(o,k,w):
    return np.array(child(o,k).props[0]).reshape(-1,w)
p=array(geo,b"Vertices",3)
idx=array(geo,b"PolygonVertexIndex",3)
assert (idx[:,2]<0).all() and (idx[:,:2]>=0).all()
idx[:,2]=~idx[:,2]
assert np.array_equal(np.unique(idx),np.arange(len(p))),"FBX contains unreferenced vertices"
tri=p[idx]
uv_layer=child(geo,b"LayerElementUV")
uv=array(uv_layer,b"UV",2)[array(uv_layer,b"UVIndex",3)]
for flip in (False,True):
    uv_half=uv.copy()
    if flip:
        uv_half[:,:,1]=1-uv_half[:,:,1]
    uv_half=uv_half.astype(np.float16).astype(float)
    assert np.all(np.abs(determinant(uv_half))>1e-10)
d1,d2=uv[:,1]-uv[:,0],uv[:,2]-uv[:,0]
det=np.abs(d1[:,0]*d2[:,1]-d1[:,1]*d2[:,0])
area=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)*.5
tang=array(child(geo,b"LayerElementTangent"),b"Tangents",3)
assert np.isfinite(p).all() and np.isfinite(uv).all() and np.all(area>1e-6) and np.all(det>1e-12)
assert np.allclose(np.linalg.norm(tang,axis=1),1,atol=.01)
for layer, key in [(b"LayerElementNormal",b"Normals"),(b"LayerElementBinormal",b"Binormals")]:
    vectors=array(child(geo,layer),key,3)
    assert np.allclose(np.linalg.norm(vectors,axis=1),1,atol=.01),key
assert np.allclose(p,100*np.array([list(v.co) for v in mesh.vertices]),atol=.0001)
objects=child(doc,b"Objects")
actual_materials=[m.props[1].split(b"\0")[0].decode() for m in objects.elems if m.id==b"Material"]
assert actual_materials==[m.name for m in materials.values()],actual_materials
color_layer=child(geo,b"LayerElementColor")
fbx_green=np.unique(array(color_layer,b"Colors",4)[:,1])
assert np.allclose(fbx_green,[.05,.25,.55,.72,.95],atol=1e-4),fbx_green
texture_refs={Path(child(v,b"RelativeFilename").props[0].decode()).name
              for v in child(doc,b"Objects").elems if v.id==b"Video"}
if texture_refs!={f"T_Jacket_Canvas_{k}.png" for k in images}:
    raise ValueError(f"Unexpected FBX external texture references {texture_refs}")
manifest=dict(source="aftertone/art/CenYao_Master.blend",frame=1,units="cm, UE [X,-Y,Z]",bones=bones,
    parts=[o.name for o in parts],material_slots=[m.name for m in mesh.materials],triangles=count,vertices=len(p),
    jacket_triangles=jacket_count,part_triangles=part_triangles,
    min_area_cm2=float(area.min()),min_uv_determinant=float(det.min()),verified_tangent_corners=len(tang),half_precision_degenerate_uvs=0,
    sleeve_radial_ranges_cm=probe,rays_per_landmark=24,external_textures=sorted(texture_refs))
(OUT/"jacket.json").write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+"\n")
print("VERIFIED JACKET",count,len(p),probe)
