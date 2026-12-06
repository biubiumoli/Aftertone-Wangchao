"""Run in Blender 4.5, with the read-only CenYao_Master.blend open in background."""
import hashlib
import json
import math
from pathlib import Path

import addon_utils
import bmesh
import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "RawAssets" / "MetaHumanConform"
OUT.mkdir(parents=True, exist_ok=True)
FBX = OUT / "CenYao_ConformTarget.fbx"
PNG = OUT / "CenYao_ConformPortrait.png"
master = Path(bpy.data.filepath)
assert master.name == "CenYao_Master.blend"
source = bpy.context.scene
source.frame_set(1)
body = next(o for o in source.objects if "hm08 skin / working morph" in o.name)
bridge = source.objects["CY anatomical neck transition"]
head = source.objects["CY · ICT fitted head and neck"]
skin = source.objects["CY · continuous evaluated skin"]
rig = body.parent
expressions = {k.name: k.value for k in list(head.data.shape_keys.key_blocks)[1:]}
assert all(abs(x) < 1e-6 for x in expressions.values())
pose_error = max((b.head - b.bone.head_local).length for b in rig.pose.bones)
assert pose_error < 0.00001, pose_error
assert source.unit_settings.system == "METRIC" and source.unit_settings.scale_length == 1
dg = bpy.context.evaluated_depsgraph_get()


def coords(mesh):
    xyz = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", xyz)
    return xyz.reshape(-1, 3)


def tri_geometry(mesh):
    mesh.calc_loop_triangles()
    faces = np.empty(len(mesh.loop_triangles) * 3, dtype=np.int32)
    mesh.loop_triangles.foreach_get("vertices", faces)
    return faces.reshape(-1, 3)


# Reveal the original body below the existing ICT neck cut. The bridge samples
# evaluated MPFB indices; after growing its visibility mask their indices change.
old = coords(body.evaluated_get(dg).data)
mask = next(m for m in body.modifiers if m.type == "MASK")
group = body.vertex_groups[mask.vertex_group]
group.add([v.index for v in body.data.vertices if v.co.z < 1.286 * 1.1], 1, "REPLACE")
bpy.context.view_layer.update()
revealed = coords(body.evaluated_get(dg).data)
tree = KDTree(len(revealed))
for i, p in enumerate(revealed):
    tree.insert(p, i)
tree.balance()
max_remap_m = 0
for key in ("bodyA", "bodyB"):
    for value in bridge.data.attributes[key].data:
        _, i, dist = tree.find(old[value.value])
        max_remap_m = max(max_remap_m, dist)
        value.value = i
assert max_remap_m < 0.000004
bridge.data.update()
bpy.context.view_layer.update()

studio = bpy.data.scenes.new("Conform portrait")
studio.unit_settings.system = "METRIC"
studio.unit_settings.scale_length = 1
optical = [o for o in source.objects if o.type == "MESH" and o.name.startswith((
    "CY scleral shell.", "CY iris.", "CY pupil.", "CY cornea.", "CY lash roots.",
    "CY wet lid margin.", "CY · individual eyelid lashes", "CY · gums and tongue",
    "CY · upper and lower dentition"))]


def freeze(o):
    ev = o.evaluated_get(dg)
    mesh = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
    copy = bpy.data.objects.new("Portrait " + o.name, mesh)
    studio.collection.objects.link(copy)
    copy.matrix_world = ev.matrix_world.copy()
    return copy


def restore_neck_perimeter(obj):
    # The cinematic bridge was authored against the smaller, wardrobe-masked
    # perimeter. Once shoulders are exposed its interior samples are no longer
    # the body's perimeter. Replace only this band on the frozen output copy.
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    local_z = 1.408 - obj.matrix_world.translation.z
    bmesh.ops.bisect_plane(bm, geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
        plane_co=(0,0,local_z),plane_no=(0,0,1),dist=0.0000001)
    skin_materials = {i for i,m in enumerate(obj.data.materials) if m in head.data.materials[:]}
    remove = [face for face in bm.faces if face.material_index not in skin_materials
              and face.calc_center_median().z > local_z]
    bmesh.ops.delete(bm, geom=remove, context="FACES")

    boundary = {v for e in bm.edges if e.is_boundary for v in e.verts}
    rings = []
    while boundary:
        start = min(boundary, key=lambda v:v.co.x)
        ring = [start]
        boundary.remove(start)
        while True:
            neighbors = [e.other_vert(ring[-1]) for e in ring[-1].link_edges
                         if e.is_boundary and e.other_vert(ring[-1]) in boundary]
            if not neighbors:
                break
            nxt = max(neighbors, key=lambda v:v.co.y)
            boundary.remove(nxt)
            ring.append(nxt)
        rings.append(ring)
    assert len(rings)==2, [(len(r),r[0].co[:]) for r in rings]
    rings.sort(key=lambda r:np.mean([v.co.z for v in r]))
    def parameterize(ring):
        p = np.array([v.co[:] for v in ring])
        # Start at the back of the neck, travelling in the same XY direction.
        center = (p[:,:2].min(0)+p[:,:2].max(0))/2
        theta = np.arctan2(p[:,1]-center[1],p[:,0]-center[0])
        start = int(np.argmin(np.abs(np.angle(np.exp(1j*(theta-math.pi/2))))))
        ring = ring[start:]+ring[:start]
        p = np.array([v.co[:] for v in ring])
        if np.sum(p[:,0]*np.roll(p[:,1],-1)-p[:,1]*np.roll(p[:,0],-1))<0:
            ring = [ring[0]]+ring[:0:-1]
            p = np.array([v.co[:] for v in ring])
        p = np.vstack([p,p[0]])
        distance = np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
        return ring,p,distance/distance[-1]
    lower,lo,lt = parameterize(rings[0])
    upper,hi,ut = parameterize(rings[1])
    times = np.arange(96)/96
    lo_sample = np.stack([np.interp(times,lt,lo[:,k]) for k in range(3)],axis=1)
    hi_sample = np.stack([np.interp(times,ut,hi[:,k]) for k in range(3)],axis=1)
    rows = [(lower,lt)]
    for weight in (.2,.4,.6,.8):
        points = lo_sample*(1-weight)+hi_sample*weight
        rows.append(([bm.verts.new(co) for co in points],np.r_[times,1]))
    rows.append((upper,ut))
    for (a,at),(b,bt) in zip(rows,rows[1:]):
        i = j = 0
        while i<len(a) or j<len(b):
            ai, bj = a[i%len(a)], b[j%len(b)]
            if j==len(b) or (i<len(a) and at[i+1]<=bt[j+1]):
                tri = (ai,a[(i+1)%len(a)],bj)
                i+=1
            else:
                tri = (ai,b[(j+1)%len(b)],bj)
                j+=1
            face = bm.faces.new(tri)
            face.material_index = 0
            face.smooth = True
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    assert all(e.is_manifold and e.is_contiguous for e in bm.edges)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return {"body_cut_height_cm":140.8,"ring_sizes":[len(lower),len(upper)],
            "method":"Replaced original cinematic bridge on frozen mesh. Four interpolated loops connect the exposed body to the original ICT perimeter."}

portrait_skin = freeze(skin)
neck_repair = restore_neck_perimeter(portrait_skin)
optical_copies = [freeze(o) for o in optical]
model = portrait_skin.data.copy()
model.transform(portrait_skin.matrix_world)
model.materials.clear()
model.name = "CenYao_ConformTarget"
target = bpy.data.objects.new(model.name, model)
studio.collection.objects.link(target)
target.hide_render = True
# Triangulate once so both FBX face winding and importer behavior can be verified.
bm = bmesh.new()
bm.from_mesh(model)
bmesh.ops.triangulate(bm, faces=list(bm.faces), quad_method="BEAUTY", ngon_method="BEAUTY")
bm.to_mesh(model)
bm.free()
model.update()
v = coords(model)
f = tri_geometry(model)
bounds = np.array([v.min(0), v.max(0)])
assert 1.60 < bounds[1, 2] < 1.75 and 0 <= bounds[0, 2] < 0.003
assert bounds[0, 0] < -.48 and bounds[1, 0] > .48

def surface_checks(mesh):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    unseen = set(bm.verts)
    islands = []
    while unseen:
        stack = [unseen.pop()]
        count = 1
        while stack:
            vertex = stack.pop()
            for edge in vertex.link_edges:
                other = edge.other_vert(vertex)
                if other in unseen:
                    unseen.remove(other)
                    stack.append(other)
                    count += 1
        islands.append(count)
    data = dict(component_vertex_counts=islands, open_boundary_edges=sum(e.is_boundary for e in bm.edges),
                inconsistent_manifold_edges=sum(e.is_manifold and not e.is_contiguous for e in bm.edges),
                signed_volume_m3=bm.calc_volume(signed=True))
    bm.free()
    assert data["open_boundary_edges"] == 0 and data["inconsistent_manifold_edges"] == 0 and len(islands) == 1 and data["signed_volume_m3"] > .03, data
    return data


surface = surface_checks(model)
for side in ("l", "r"):
    for digit in ("thumb", "index", "middle", "ring", "pinky"):
        p = np.array(rig.pose.bones[digit + "_03_" + side].tail)
        dist = np.linalg.norm(v - p, axis=1).min()
        assert dist < .016, (digit, side, dist)

bpy.context.window.scene = studio
addon_utils.enable("io_scene_fbx", default_set=False)
bpy.context.view_layer.objects.active = target
for o in bpy.context.selected_objects:
    o.select_set(False)
target.select_set(True)
result = bpy.ops.export_scene.fbx(filepath=str(FBX), use_selection=True, object_types={"MESH"},
    axis_forward="Y", axis_up="Z", apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
    bake_space_transform=True, use_space_transform=True, bake_anim=False, use_mesh_modifiers=False,
    mesh_smooth_type="FACE", path_mode="STRIP", use_custom_props=False)
assert "FINISHED" in result

# Check the binary itself, then use the independent Blender FBX importer.
from io_scene_fbx import parse_fbx
doc, version = parse_fbx.parse(str(FBX))
def child(parent, name):
    return next(x for x in parent.elems if x.id == name)
def props(element):
    return {p.props[0].decode(): list(p.props[4:]) for p in child(element, b"Properties70").elems if p.id == b"P"}
global_settings = props(child(doc, b"GlobalSettings"))
fbx_objects = child(doc, b"Objects")
geo = child(fbx_objects, b"Geometry")
raw = np.asarray(child(geo, b"Vertices").props[0]).reshape(-1, 3)
raw_normals = np.asarray(child(child(geo,b"LayerElementNormal"),b"Normals").props[0]).reshape(-1,3)
assert np.isfinite(raw_normals).all()
normal_lengths = np.linalg.norm(raw_normals,axis=1)
assert normal_lengths.min() > .99 and normal_lengths.max() < 1.01, (normal_lengths.min(),normal_lengths.max())
raw_error = float(np.abs(raw - v.astype('float64') * 100).max())
assert raw_error < .00003, raw_error
settings = {k: global_settings[k][0] for k in ("UpAxis","UpAxisSign","FrontAxis","FrontAxisSign",
            "CoordAxis","CoordAxisSign","UnitScaleFactor")}
assert list(settings.values()) == [2,1,1,-1,0,1,1.0], settings
model_props = props(child(fbx_objects, b"Model"))
for name, default in [("Lcl Translation",[0,0,0]),("Lcl Rotation",[0,0,0]),("Lcl Scaling",[1,1,1])]:
    assert np.allclose(model_props.get(name, default), default, atol=.00001)

bpy.ops.import_scene.fbx(filepath=str(FBX), use_anim=False, use_image_search=False)
reimport = next(o for o in bpy.context.selected_objects if o.type == "MESH")
reimport.data.transform(reimport.matrix_world)
reimport.matrix_world = Matrix.Identity(4)
rv = coords(reimport.data)
rf = tri_geometry(reimport.data)
assert rv.shape == v.shape and rf.shape == f.shape
rms = float(np.sqrt(np.mean((rv-v)**2)))
max_roundtrip = float(np.linalg.norm(rv-v, axis=1).max())
def oriented(tri):
    return {tuple(np.roll(t, -int(t.argmin()))) for t in tri}
assert oriented(rf) == oriented(f)
roundtrip_checks = surface_checks(reimport.data)
assert max_roundtrip < .000002
bpy.data.objects.remove(reimport, do_unlink=True)

camera_data = bpy.data.cameras.new("Portrait 80 mm")
camera_data.type = "PERSP"
camera_data.sensor_fit = "HORIZONTAL"
camera_data.sensor_width = 24
camera_data.lens = 80
camera_data.clip_start = .03
camera = bpy.data.objects.new("Matched conform camera", camera_data)
studio.collection.objects.link(camera)
camera.location = (0, -1.10, 1.545)
camera.rotation_euler = (math.pi/2, 0, 0)
studio.camera = camera

addon_utils.enable("cycles", default_set=True)
studio.render.engine = "CYCLES"
studio.cycles.device = "CPU"
studio.cycles.samples = 32
studio.cycles.use_denoising = True
studio.cycles.max_bounces = 5
studio.render.threads_mode = "FIXED"
studio.render.threads = 6
studio.render.resolution_x = studio.render.resolution_y = 1024
studio.render.resolution_percentage = 100
studio.render.pixel_aspect_x = studio.render.pixel_aspect_y = 1
studio.render.image_settings.file_format = "PNG"
studio.render.image_settings.color_mode = "RGB"
studio.view_settings.view_transform = "AgX"
studio.view_settings.look = "None"
studio.world = bpy.data.worlds.new("Neutral studio")
studio.world.use_nodes = True
bg = studio.world.node_tree.nodes.get("Background")
bg.inputs[0].default_value = (.33, .33, .33, 1)
bg.inputs[1].default_value = .48

def light(name, location, energy, size):
    data = bpy.data.lights.new(name, "AREA")
    data.energy, data.shape, data.size = energy, "DISK", size
    obj = bpy.data.objects.new(name, data)
    studio.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = (Vector((0,-.075,1.545)) - obj.location).to_track_quat("-Z","Y").to_euler()

light("Soft key", (-.42,-.56,1.87), 15, .52)
light("Soft fill", (.41,-.52,1.68), 11, .48)
light("Soft crown", (.12,.21,1.94), 8, .45)
bpy.context.view_layer.update()
size = studio.render.resolution_x
fx = size * camera_data.lens / camera_data.sensor_width
ue_origin = np.array(camera.location) * [100,-100,100]
ue_v = rv * [100,-100,100]
uv = (ue_v-ue_origin)
depth = -uv[:,1]
pixels = np.column_stack([size/2+fx*uv[:,0]/depth, size/2-fx*uv[:,2]/depth])
probe = np.linspace(0, len(v)-1, 257).astype(int)
projected = [world_to_camera_view(studio, camera, Vector(v[i])) for i in probe]
blender_px = np.array([(p.x*size, (1-p.y)*size) for p in projected])
px_error = float(np.linalg.norm(pixels[probe]-blender_px,axis=1).max())
assert px_error < .003, px_error
# Off-screen feet can reach several thousand pixels below the face framing.
nose_i = int(np.argmin(np.where(v[:,2]>1.49, v[:,1], 1)))
assert abs(v[nose_i,0]) < .03
studio.render.filepath = str(PNG)
assert "FINISHED" in bpy.ops.render.render(write_still=True)

def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def box(a):
    return {"min": a.min(0).tolist(), "max": a.max(0).tolist()}

record = dict(location_cm=ue_origin.tolist(), rotation_deg=dict(pitch=0.,yaw=-90.,roll=0.),
    horizontal_fov_deg=math.degrees(2*math.atan(camera_data.sensor_width/(2*camera_data.lens))),
    image_size=[size,size], focal_length_px=[fx,fx], principal_point_px=[size/2,size/2],
    camera_model="Perspective, no lens shift or distortion, square pixels. Image origin top left.",
    blender_camera=dict(location_m=list(camera.location),rotation_euler_xyz_degrees=[90,0,0],
        sensor_fit="HORIZONTAL",sensor_width_mm=24,lens_mm=80),
    ue_to_optical_cm={"right":"X - Cx","up":"Z - Cz","depth":"Cy - Y"},
    native_reference="UE 5.8 MetaHumanCharacterBodyIdentity.cpp GetMetaShapeCamera, width/2/tan(hfov/2), normalized Fy*height/2 = Fx; native uses negative Fy for up-positive view.",
    legacy_fbx_import=dict(coordinate_system_policy="KEEP_XYZ_AXES",convert_scene=False,
        force_front_x_axis=False, convert_scene_unit=True, import_uniform_scale=1,
        import_rotation=[0,0,0], import_translation=[0,0,0], combine_meshes=True,
        import_materials=False,import_textures=False,auto_generate_collision=False),
    frame=1, unit="UE cm", blender_to_ue="100*[X,-Y,Z]", fbx_version=version,
    binary_global_settings=settings, source_blend=master.name, source_sha256=file_hash(master),
    target_sha256=file_hash(FBX), portrait_sha256=file_hash(PNG),
    object_roles={"exported_single_static_mesh":target.name,"rendered_surface":skin.name,
        "anatomical_sources":[body.name,head.name,bridge.name],
        "render_only_ocular_oral_details":[o.name for o in optical],
        "visible_body_mask":"Complete native anatomy below the original cervical cut, replacing original MPFB head with fitted ICT head.",
        "pose":"Frame 1, native neutral A pose. All facial expression values zero."},
    neck_join=neck_repair,topology={"vertices":len(v),"triangles":len(f), **surface},
    bounds_cm_ue=box(ue_v), nose_tip_probe_cm_ue=ue_v[nose_i].tolist(),
    nose_tip_probe_pixel=pixels[nose_i].tolist(), rest_pose_joint_max_distance_m=pose_error,
    native_digit_coverage="Each of ten distal fingertip bone endpoints within 16 mm of the target surface.",
    verification=dict(remapped_neck_sample_max_error_m=max_remap_m,
        fbx_raw_numeric_control_points_vs_source_max_cm=raw_error,
        blender_reimport_rms_m=rms,blender_reimport_max_m=max_roundtrip,
        reimport_triangle_winding="All oriented input triangle vertex triples preserved.",
        reimport_signed_volume_m3=roundtrip_checks["signed_volume_m3"],
        analytical_ue_projection_vs_blender_max_px=px_error, projection_probe_count=len(probe),
        ue_runtime="Requires UE import, image tracker and conform execution." ))
(OUT/"conform_camera.json").write_text(json.dumps(record,indent=2,ensure_ascii=False)+"\n")
print("VERIFIED", json.dumps({"vertices":len(v),"triangles":len(f),"height_cm":float((bounds[1,2]-bounds[0,2])*100),
                             "raw_error_cm":raw_error,"camera_max_px":px_error}))
