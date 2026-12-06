"""Run with blender_local.sh '.../Recovery bay.blend' --python export_clinic.py."""
import bpy
import math
import json
from pathlib import Path
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / 'RawAssets/Environment'
SOURCE = ROOT.parent / 'aftertone'
assert Path(bpy.data.filepath).name == 'Recovery bay.blend'
bpy.context.scene.unit_settings.system = 'METRIC'
bpy.context.scene.unit_settings.scale_length = 1
batches = {'Base': [], 'Canopy': [], 'Room': [], 'Sky': []}
manifest = {}
records = {}
from math import sin, cos, pi, exp, sqrt

def add(name, verts, faces, surface, group):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    mesh.materials.append(surface)
    batches[group].append(obj)
    return obj

def material(name, color, rough=.65, metal=0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.roughness, m.metallic = rough, metal
    return m

def clone(obj, group, transform):
    ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    if ev.type not in ('MESH', 'CURVE', 'SURFACE', 'FONT'): return
    mesh = bpy.data.meshes.new_from_object(ev, depsgraph=bpy.context.evaluated_depsgraph_get())
    if not mesh.polygons:
        bpy.data.meshes.remove(mesh)
        return
    matrix = transform @ ev.matrix_world
    mesh.transform(matrix)
    if matrix.to_3x3().determinant() < 0: mesh.flip_normals()
    copy = bpy.data.objects.new(obj.name + '_export', mesh)
    bpy.context.collection.objects.link(copy)
    batches[group].append(copy)
    return copy

identity = Matrix.Identity(4)
for source, group, transform in [
    ('Berth','Base',identity), ('Canopy','Canopy',Matrix.Rotation(pi,4,'Z')),
    ('RecoveryUnit','Room',Matrix.Translation((2.15,2.1,0)) @ Matrix.Rotation(-.3,4,'Z'))]:
    for part in list(bpy.data.collections[source].objects): clone(part,group,transform)

# Use the approved continuous curved grip and instrument gantry in their berth-local frame.
import addon_utils
addon_utils.enable("io_scene_gltf2"); addon_utils.enable("io_scene_fbx")
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=str(SOURCE/'assets/world/clinic-core.glb'))
grip = []
for obj in set(bpy.data.objects) - before:
    ancestry = []
    ancestor = obj.parent
    while ancestor:
        ancestry.append(ancestor.name)
        ancestor = ancestor.parent
    if any('coaming' in name.lower() for name in ancestry):
        item = clone(obj,'Base',identity)
        if item and 'mastergrip' in obj.name.lower(): grip.append(item)
    elif any('gantry' in name.lower() for name in ancestry): clone(obj,'Room',identity)

alloy = material('CoamingSteel',(.27,.32,.33),.38,.79)
enamel = material('PodEnamel',(.32,.37,.36),.61,.34)
seal = material('GraphiteSeal',(.036,.057,.058),.82)
foam = material('MattressFabric',(.32,.39,.36),.88)
glass = material('CanopyCondensate',(.37,.61,.61),.24)
wall = material('Bulkhead',(.13,.17,.18),.73,.49)
dark = material('ServiceTrunk',(.054,.078,.084),.75,.60)
light = material('Diffuser',(.42,.65,.66),.45)
screen = material('TelemetryLCD',(.01,.12,.1),.38)
def loop(r, half):
    return [(r*cos(a),sgn*(half-r)+r*sin(a)) for sgn,base in ((1,0),(-1,pi))
            for i in range(49) for a in [base+i*pi/48]]
def band(name, rows, mat):
    verts = [(x,-y,h) for r,s,h in rows for x,y in loop(r,s)]
    n = len(loop(*rows[0][:2]))
    faces = [(j*n+i,(j+1)*n+i,(j+1)*n+(i+1)%n,j*n+(i+1)%n)
             for j in range(len(rows)-1) for i in range(n)]
    return add(name,verts,faces,mat,'Base')
band('Pressed hull',[(.43,1.052,.44),(.50,1.125,.48),(.568,1.18,.69),(.588,1.20,.91),(.577,1.19,.973)],enamel)
band('Rolled lip',[(.577,1.19,.968),(.578,1.19,.996),(.558,1.17,1.019),(.446,1.058,1.019),(.431,1.043,1.)],alloy)
band('Tub liner',[(.431,1.043,1.),(.419,1.025,.966),(.387,.994,.82),(.354,.956,.72)],seal)
def mattress_point(i,j):
    y=(j-.5)*1.99
    r=.399*sqrt(max(.012,1-(max(0,abs(y)-.599)/.40)**2))
    u=2*i-1
    x=u*r
    p=max(0,min(1,1-(x/.276)**4-((y+.738)/.202)**4))
    p=p*p*(3-2*p)
    seam=exp(-(sin((y+.85)*pi/.216)/.22)**2)
    z=.812+.031*exp(-(y/.53)**2)+.023*(1-u*u)-.012*seam*(1-p)-.06*abs(u)**8-.029*abs(y)**8+.116*p+.059*exp(-.5*(((abs(x)-.322)/.057)**2+((y+.402)/.150)**2))
    return x,-y,z
def grid(name,n,m,point,mat,group,reverse=False):
    vertices=[point(i/n,j/m) for j in range(m+1) for i in range(n+1)]
    faces=[]
    for j in range(m):
        for i in range(n):
            k=j*(n+1)+i
            q=[k,k+1,k+n+2,k+n+1]
            faces.append(q[::-1] if reverse else q)
    obj=add(name,vertices,faces,mat,group)
    uv=obj.data.uv_layers.new(name='SurfaceUV')
    for poly in obj.data.polygons:
        poly.use_smooth=True
        for idx in poly.loop_indices:
            v=obj.data.loops[idx].vertex_index
            uv.data[idx].uv=(v%(n+1)/n,v//(n+1)/m)
    return obj
pad=grid('Pressure mattress',48,102,mattress_point,foam,'Base',True)
def canopy_point(u,v):
    y=(u-.5)*2.28
    r=sqrt(max(.002,1-(max(0,abs(y)-.67)/.48)**2))
    return (-.548*(1+cos(pi*v)*r),y,.399*r*sin(pi*v))
grid('Hinged optical pane',64,40,canopy_point,glass,'Canopy',True)

def box(name,x,y,z,w,d,h,mat):
    # UE metre coordinates to Blender via the lateral reflection.
    pts=[(x+a*w/2,-y+b*d/2,z+c*h/2) for a,b,c in
         [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]]
    return add(name,pts,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],mat,'Room')
box('Deck',0,0,-.06,8,9,.12,dark)
box('Ceiling',0,0,3.56,8,9,.12,wall)
for side in (-1,1):
    box('End bulkhead',0,side*4.48,1.75,8,.13,3.5,wall)
    for x in range(-3,4): box('Stiffener',x,side*4.38,1.72,.036,.053,3.4,dark)
    box('Window sill',side*3.97,0,.48,.14,9,.96,wall)
    box('Lintel',side*3.97,0,3.12,.14,9,.77,wall)
    for y in [-4.3,-2.18,0,2.18,4.3]:
        box('Pressure mullion',side*3.95,y,1.84,.14,.085,1.84,alloy)
    for y in [-3,0,3]:
        box('Ceiling rail',side*2.1,y,3.43,.26,2.85,.085,dark)
        box('Linear diffuser',side*2.1,y,3.38,.095,2.65,.012,light)
for i in range(-7,8): box('Deck joint',0,i*.55,.002,7.84,.005,.004,alloy)
for i in range(3):
    x=-2.5+i*.57
    box('Emergency locker',x,4.13,1.04,.54,.45,1.98,dark)
    box('Door skin',x,3.89,1.05,.505,.025,1.91,wall)
    box('Flush handle',x+.16,3.867,1.05,.026,.027,.18,alloy)
for i in range(4):
    bpy.ops.mesh.primitive_cylinder_add(vertices=24,radius=.035+i*.005,depth=7.65,
        location=(0,4.21,2.85+i*.103),rotation=(0,pi/2,0))
    obj=bpy.context.object; obj.data.materials.append(alloy); clone(obj,'Room',identity)
# Replace the gantry's original low-detail phosphor with a UV-addressed display.
for obj in batches['Room']:
    if 'monitor glass' in obj.name.lower():
        obj.data.materials.clear();obj.data.materials.append(screen)
        uv=obj.data.uv_layers.active or obj.data.uv_layers.new()
        vs=[v.co for v in obj.data.vertices]
        spans=[max(p[i] for p in vs)-min(p[i] for p in vs) for i in range(3)]
        axis=max((0,1),key=lambda i:spans[i])
        for idx,l in enumerate(obj.data.loops):
            p=vs[l.vertex_index]
            uv.data[idx].uv=((p[axis]-min(q[axis] for q in vs))/spans[axis],(p.z-min(q.z for q in vs))/spans[2])
# The sky UV seam faces away from the sunlit horizon. Two-sided emissive, no collision.
def sky_point(u,v):
    lon, lat=(u-.5)*2*pi,(v-.5)*pi*.9999
    return (500*cos(lat)*cos(lon),-500*cos(lat)*sin(lon),500*sin(lat))
grid('Orbit panorama shell',96,48,sky_point,material('OrbitalSky',(1,1,1)), 'Sky')
# The thermal throw ends below the resting hands. Its source is the baked supine cover.
before=set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=str(SOURCE/'assets/world/cryo-blanket.glb'))
blanket=next(o for o in set(bpy.data.objects)-before if o.type=='MESH')
import bmesh
sheet=clone(blanket,'Base',identity)
bm=bmesh.new()
bm.from_mesh(sheet.data)
bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
                       plane_co=(0,-.36,0),plane_no=(0,1,0),clear_outer=True)
bm.to_mesh(sheet.data);bm.free()
# Sample actual triangles, not a parametric height guess.
def contact(meshes,x,y):
    hits=[]
    for o in meshes:
        tree=BVHTree.FromPolygons([v.co for v in o.data.vertices],[p.vertices[:] for p in o.data.polygons])
        hit=tree.ray_cast(Vector((x/100,-y/100,3)),Vector((0,0,-1)))[0]
        if hit is not None: hits.append(hit.z*100)
    if not hits: raise ValueError(('No contact',x,y))
    return [x,y,round(max(hits),4)]
anchors={key:contact([pad],x,y) for key,x,y in [
    ('pelvis_supine',0,7),('left_palm_bed',27,-6),('right_elbow_bed',-27,-14),
    ('right_forearm_bed',-30,-4)]}
anchors['right_palm_rim']=contact(grip,-46,-19)
anchors['look_target']=[-94,177,166]
metadata={'units':'cm','coordinates':'UE world +Z up; head -Y, feet +Y, anatomical right -X',
    'anchors_cm':anchors,'hinge_cm':[54.8,0,103.2],'hinge_axis':[0,1,0],'canopy_pitch_open_deg':-104,
    'mattress_top_center_cm':contact([pad],0,0)[2], 'grip_surface':'raycast on highest MasterGrip triangle',
    'bed_head_direction':[0,-1,0],'bed_feet_direction':[0,1,0]}
(RAW/'clinic_anchors.json').write_text(json.dumps(metadata,indent=2))
print('ANCHORS',anchors,flush=True)
def fallback_uv(mesh):
    if mesh.uv_layers: return
    uv=mesh.uv_layers.new(name='SurfaceUV')
    for p in mesh.polygons:
        skip=max(range(3),key=lambda i:abs(p.normal[i]))
        a,b=[i for i in range(3) if i!=skip]
        for idx in p.loop_indices:
            vertex=mesh.vertices[mesh.loops[idx].vertex_index].co
            uv.data[idx].uv=(vertex[a],vertex[b])
seen=set()
for group,objects in batches.items():
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects:
        fallback_uv(o.data)
        o.data.uv_layers[0].name='SurfaceUV'
        o.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]
    bpy.ops.object.join()
    o=bpy.context.object
    name={'Room':'SM_Clinic_Room','Sky':'SM_OrbitalSky'}.get(group,'SM_CryoPod_'+group)
    o.name=name; mesh=o.data
    # Some machined inserts in the source use collinear triangles; several
    # caps also inherit a sidewall's collapsed UV. Keep valid islands untouched.
    mesh.calc_loop_triangles()
    surface=mesh.uv_layers[0]
    dirty=set()
    for tri in mesh.loop_triangles:
        a,b,c=(surface.data[k].uv for k in tri.loops)
        if tri.area <= 1.e-14 or abs((b-a).cross(c-a)) <= 1.e-13:
            dirty.add(tri.polygon_index)
    if dirty:
        bm=bmesh.new();bm.from_mesh(mesh);bm.faces.ensure_lookup_table()
        bmesh.ops.triangulate(bm,faces=[bm.faces[k] for k in sorted(dirty)])
        bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.calc_area()<1.e-14],context='FACES')
        uv_layer=bm.loops.layers.uv.active
        for face in bm.faces:
            if len(face.loops)!=3: continue
            a,b,c=[l[uv_layer].uv for l in face.loops]
            if abs((b-a).cross(c-a))>1.e-13: continue
            axes=sorted(range(3),key=lambda k:abs(face.normal[k]))[:2]
            for lp in face.loops:
                lp[uv_layer].uv=tuple(lp.vert.co[k] for k in axes)
        bm.to_mesh(mesh);bm.free();mesh.update()
    while len(mesh.uv_layers)>1: mesh.uv_layers.remove(mesh.uv_layers[-1])
    uv=mesh.uv_layers.new(name='LightmapUV');mesh.uv_layers.active=uv
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(32 if group=='Base' else 68),island_margin=.001,area_weight=.35,scale_to_bounds=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    mesh.uv_layers.active_index=0
    # Make the folded enamel skirt's sharp section breaks explicit in the
    # split normals. Retain the original smooth normals elsewhere.
    mesh.calc_loop_triangles()
    normals=[q.vector.copy() for q in mesh.corner_normals]
    changed=False
    for tri in mesh.loop_triangles:
        if any(normals[k].dot(tri.normal)<-.001 for k in tri.loops):
            for k in tri.loops: normals[k]=tri.normal.copy()
            changed=True
    if changed: mesh.normals_split_custom_set(normals)
    for m in mesh.materials:
        if m and m.name not in seen:
            seen.add(m.name)
            bs=next((n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None) if m.use_nodes else None
            get=lambda key,default: bs.inputs[key].default_value if bs else default
            manifest[m.name]={'rgb':list(get('Base Color',m.diffuse_color))[:3],
                'metal':round(get('Metallic',m.metallic),4),'rough':round(get('Roughness',m.roughness),4)}
    bpy.ops.export_scene.fbx(filepath=str(RAW/(name+'.fbx')),use_selection=True,object_types={'MESH'},
        axis_forward='Y',axis_up='Z',apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',bake_space_transform=True,
        bake_anim=False,add_leaf_bones=False,mesh_smooth_type='FACE',path_mode='STRIP')
    mesh.calc_loop_triangles()
    records[name]={'triangles':len(mesh.loop_triangles),'materials':len(mesh.materials),
                   'size_cm':[round(float(d)*100,3) for d in o.dimensions], 'uv_sets':len(mesh.uv_layers)}
(RAW/'material_palette.json').write_text(json.dumps(manifest,indent=2))
(ROOT/'Saved/M1Build/env_export.json').write_text(json.dumps(records,indent=2))
