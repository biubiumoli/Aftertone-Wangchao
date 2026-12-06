"""Run via blender_local.sh --python Scripts/check_awakening_fixture.py.

Sweep limb centre lines of Epic's installed female reference through both exported
fixture FBXs. This catches mesh intersections a palm-marker tolerance cannot see.
"""
import hashlib
import json
from pathlib import Path
import sys
sys.dont_write_bytecode = True

import addon_utils
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"Scripts"))
from awakening_pose import END, FPS, axis, build_pose, canopy_pitch, rotate, sub
from check_awakening_pose import reference_skeleton


def collision_mesh(path, exclude_materials=()):
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.import_scene.fbx(filepath=str(path),use_anim=False,use_image_search=False)
    mesh, = [o for o in bpy.context.selected_objects if o.type=="MESH"]
    mats = [s.name for s in mesh.data.materials]
    skip = {i for i, n in enumerate(mats) if any(ex in n for ex in exclude_materials)}
    vertices = [mesh.matrix_world@v.co for v in mesh.data.vertices]
    points = [Vector((v.x*100,-v.y*100,v.z*100)) for v in vertices]
    polys = [p.vertices[:] for p in mesh.data.polygons if p.material_index not in skip]
    return BVHTree.FromPolygons(points, polys)


def main():
    addon_utils.enable("io_scene_fbx",default_set=False)
    env=ROOT/"RawAssets/Environment"
    fixture=json.loads((env/"clinic_anchors.json").read_text())
    default=Path("/Users/Shared/Epic Games/UE_5.8/Engine/Plugins/MetaHuman/MetaHumanCharacter/Content/Female/Medium/NormalWeight/Body/metahuman_base_skel.uasset")
    sk=reference_skeleton(default)
    # Exclude hidden static rigid blanket ("Quilted thermal liner"), which is masked invisible in UE.
    base=collision_mesh(env/"SM_CryoPod_Base.fbx", exclude_materials=("Quilted thermal liner",))
    lid=collision_mesh(env/"SM_CryoPod_Canopy.fbx")
    segments=[("pelvis","spine_03"),("spine_03","spine_05"),("spine_05","neck_01"),("neck_01","head")]
    for side in ("l","r"):
        pairs=[("upperarm","lowerarm"),("lowerarm","hand"),("thigh","calf"),
               ("calf","foot"),("foot","ball"),("hand","middle_01")]
        for finger in ("thumb","index","middle","ring","pinky"):
            pairs.extend([(finger+"_01",finger+"_02"),(finger+"_02",finger+"_03")])
        segments.extend([(a+"_"+side,b+"_"+side) for a,b in pairs])
    count=0
    hits={}
    for fr in range(END):
        pose=build_pose(sk,fixture["anchors_cm"],fr/FPS)
        # UE uses negative right-hand Y rotation for a positive FRotator.Pitch.
        to_lid=axis(fixture["hinge_axis"],canopy_pitch(fr/FPS,fixture["canopy_pitch_open_deg"]))
        for a,b in segments:
            begin,end = pose.point(a),pose.point(b)
            for fixture_name,tree in (("pod",base),("canopy",lid)):
                if tree==lid:
                    p,q=[Vector(rotate(to_lid,sub(v,fixture["hinge_cm"]))) for v in (begin,end)]
                else:
                    p,q=Vector(begin),Vector(end)
                hit=tree.ray_cast(p,q-p,(q-p).length)
                count+=1
                if hit[0] is not None:
                    hits.setdefault(f"{fixture_name}: {a} to {b}",[]).append(fr)
    inputs = [env/"clinic_anchors.json",env/"SM_CryoPod_Base.fbx",env/"SM_CryoPod_Canopy.fbx",ROOT/"Scripts/awakening_pose.py"]
    report={"source_sha256":{path.name:hashlib.sha256(path.read_bytes()).hexdigest() for path in inputs},
            "reference":str(default),"frames":END,"tested_segments_per_frame":len(segments),
            "triangle_raycasts":count,"intersections":{k:{"first":min(v),"last":max(v),"samples":len(v)} for k,v in hits.items()},
            "scope":"Bone centre lines against fixture triangles; skin, garments and hair require rendered review."}
    target=ROOT/"Saved/M1Build/03_fixture_offline.json"
    target.write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
    if hits:
        raise RuntimeError("Bone segments intersect the exported fixture")


if __name__=="__main__":
    main()
