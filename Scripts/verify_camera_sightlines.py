"""Verify clear view of the practical support and head against exported scene FBXs."""
import ast
import json
import math
from pathlib import Path

import addon_utils
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

addon_utils.enable('io_scene_fbx')
root=Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0,str(root/"Scripts"))
from clinic_detail_views import placements
from check_awakening_pose import reference_skeleton
from awakening_pose import build_pose
raw=root/'RawAssets/Environment' 
layout=ast.parse((root/'Scripts/01_import_environment_and_build_level.py').read_text())
cameras=next(ast.literal_eval(n.value) for n in ast.walk(layout) if isinstance(n,ast.Assign)
             and any(isinstance(v,ast.Name) and v.id=='cameras' for v in n.targets))
fixture=json.loads((raw/'clinic_anchors.json').read_text())
worlds={}
for name in ['SM_Clinic_Room','SM_CryoPod_Canopy','SM_CryoPod_Base']:
    bpy.ops.import_scene.fbx(filepath=str(raw/(name+'.fbx')),use_image_search=False,use_anim=False)
    o=next(q for q in bpy.context.selected_objects if q.type=='MESH')
    pts=[]
    for v in o.data.vertices:
        x,y,z=o.matrix_world @ v.co
        p=Vector((100*x,-100*y,100*z))
        if 'Canopy' in name:
            a=math.radians(fixture['canopy_pitch_open_deg'])
            p=Vector((p.x*math.cos(a)-p.z*math.sin(a),p.y,p.x*math.sin(a)+p.z*math.cos(a)))+Vector(fixture['hinge_cm'])
        pts.append(p)
    worlds[name]=BVHTree.FromPolygons(pts,[p.vertices[:] for p in o.data.polygons])
# Actual phase-specific head joint positions from the sampled Epic reference skeleton.
sample=json.loads((root/'Saved/M1Build/03_pose_offline.json').read_text())['audit_reference_joints_cm']
def above(pos, height): return (pos[0],pos[1],pos[2]+height)
rim=above(fixture['anchors_cm']['right_palm_rim'],.9)
probe={'Front':[above(sample['406']['head'],7.5)],
       'ThreeQuarter':[above(sample['312']['head'],7.5),rim],
       'Rear':[above(sample['312']['head'],7.5),sample['312']['spine_05']],
       'Side':[above(sample['204']['head'],7.5),rim],
       'Overhead':[above(fixture['anchors_cm']['left_palm_bed'],1.5),
                   above(fixture['anchors_cm']['right_elbow_bed'],2.0),above(sample['144']['head'],6)]}
pose_report=json.loads((root/"Saved/M1Build/03_pose_offline.json").read_text())
sk=reference_skeleton(Path(pose_report["reference"]))
samples={str(i):{k:build_pose(sk,fixture["anchors_cm"],i/24).point(k)
        for k in ("head","lowerarm_l","hand_l")} for i in (197,408)}
for label,shot in placements(samples).items():
    name=label.removeprefix("Audit_")
    cameras[name]=shot
    probe[name]=[samples["197"]["lowerarm_l"],samples["197"]["hand_l"]] if name=="Sleeve" else [shot[1]]
report={}
for name,targets in probe.items():
    eye,aim,lens=cameras[name];eye=Vector(eye)
    forward=(Vector(aim)-eye).normalized()
    right=Vector((0,0,1)).cross(forward).normalized();up=forward.cross(right)
    hits=[]
    for target in targets:
        ray=Vector(target)-eye
        for label,tree in worlds.items():
            hit=tree.ray_cast(eye,ray,ray.length-.4)
            if hit[0] is not None: hits.append([target,label,tuple(hit[0])])
        # Locked 36mm horizontal filmback at 16:9.
        depth=ray.dot(forward)
        nx=lens*ray.dot(right)/(depth*18);ny=lens*ray.dot(up)/(depth*10.125)
        if abs(nx)>.995 or abs(ny)>.995: hits.append([target,'outside film gate',(nx,ny)])
    report[name]={'tested_points':targets,'failures':hits}
(root/'Saved/M1Build/camera_sightlines.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report))
if any(v['failures'] for v in report.values()): raise RuntimeError('Camera occlusion or framing mismatch')
