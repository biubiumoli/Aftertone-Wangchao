"""Offline Blender regression: exported FBX against Epic's installed female LOD0 DNA surface."""
import json
import os
from pathlib import Path
import struct
import sys
try:
    import bpy
except ModuleNotFoundError as error:
    if error.name != "bpy":
        raise
    launcher=Path(__file__).resolve().with_name("blender_local.sh")
    os.execv(str(launcher),[str(launcher),"-P",str(Path(__file__).resolve())])
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"Scripts"))
from cenyao_wardrobe import smooth_and_test
from jacket_fit import align, frames, enforce, neighbours, tailoring_layer, FitLandmarks
from check_awakening_pose import reference_skeleton
from awakening_pose import build_pose, rotate, sub, FPS, END
import addon_utils
addon_utils.enable("io_scene_fbx",default_set=False)
from io_scene_fbx import parse_fbx


def female_surface(path):
    # Epic RigLogic DNA 2.5 RawMesh: big-endian counted arrays, first mesh is LOD0.
    data=path.read_bytes()
    assert data[:7]==b"DNA\x00\x02\x00\x05"
    sections=struct.unpack_from(">I",data,7)[0]
    offsets={key:offset for key,version,offset,size in struct.iter_unpack(">4sIII",data[11:11+16*sections])}
    pos=offsets[b"geom"]+8
    def read(fmt):
        nonlocal pos
        count=struct.unpack_from(">I",data,pos)[0]
        a=np.frombuffer(data,dtype=fmt,count=count,offset=pos+4)
        pos+=4+count*a.itemsize
        return a
    coords=np.stack([read(">f4") for _ in range(3)],axis=1)[:,[0,2,1]]
    read(">f4");read(">f4")
    normals=np.stack([read(">f4") for _ in range(3)],axis=1)[:,[0,2,1]]
    layouts=read(">u4")
    read(">u4")
    normal_layout=read(">u4")
    count=struct.unpack_from(">I",data,pos)[0]
    pos+=4
    tris=[]
    normal_ids=[]
    for _ in range(count):
        corners=read(">u4")
        for j in range(1,len(corners)-1):
            ids=corners[[0,j,j+1]]
            tris.append(layouts[ids])
            normal_ids.append(normal_layout[ids])
    pos+=2  # Maximum influences per vertex.
    weight_count=struct.unpack_from(">I",data,pos)[0]
    pos+=4
    assert weight_count==len(coords)
    skin=[]
    for _ in range(weight_count):
        w,ids=read(">f4"),read(">u2")
        skin.append(dict(zip(ids.tolist(),w.tolist())))
    defs=offsets[b"defn"]
    pos=data.index(b"\x00\x00\x00\x04root\x00\x00\x00\x06pelvis",defs,pos)
    joint_count=struct.unpack_from(">I",data,pos-4)[0]
    names={i:read("u1").tobytes().decode() for i in range(joint_count)}
    tris=np.asarray(tris)
    samples=normals[np.asarray(normal_ids)].mean(axis=1)
    e=coords[tris]
    geo=np.cross(e[:,1]-e[:,0],e[:,2]-e[:,0])
    # DNA is Y-up; the axis swap reverses winding. Orient using the authored LOD0 normals.
    flipped=(geo*samples).sum(axis=1)<0
    tris[flipped]=tris[flipped,::-1]
    bvh=BVHTree.FromPolygons(coords.tolist(),tris.tolist(),all_triangles=True)
    def nearest(p):
        q,n,i,d=bvh.find_nearest(Vector(p))
        return tuple(q),tuple(n)
    def transfer(p):
        q,n,i,d=bvh.find_nearest(Vector(p))
        ids=tris[i]
        a,b,c=coords[ids].astype(float)
        u,v,w=b-a,c-a,np.array(q)-a
        den=np.dot(u,u)*np.dot(v,v)-np.dot(u,v)**2
        s=(np.dot(w,u)*np.dot(v,v)-np.dot(w,v)*np.dot(u,v))/den
        t=(np.dot(w,v)*np.dot(u,u)-np.dot(w,u)*np.dot(u,v))/den
        weights={}
        for vertex,frac in zip(ids,(1-s-t,s,t)):
            for k,value in skin[vertex].items():
                weights[k]=weights.get(k,0.)+max(0.,frac)*value
        return {k:v for k,v in weights.items() if v>1e-7}
    return nearest,transfer,names,len(coords),len(tris)


def child(node,k):
    return next(n for n in node.elems if n.id==k)
wardrobe=ROOT/"RawAssets/Wardrobe"
manifest=json.loads((wardrobe/"jacket.json").read_text())
doc,_=parse_fbx.parse(str(wardrobe/"CenYao_WorkJacket.fbx"))
g=child(child(doc,b"Objects"),b"Geometry")
points=np.array(child(g,b"Vertices").props[0]).reshape(-1,3)
points[:,1]*=-1
tri=np.array(child(g,b"PolygonVertexIndex").props[0]).reshape(-1,3)
tri[:,2]=~tri[:,2]
ref=Path(json.loads((ROOT/"Saved/M1Build/03_pose_offline.json").read_text())["reference"])
body=Path(os.environ.get("UE58_ROOT","/Users/Shared/Epic Games/UE_5.8"))/"Engine/Plugins/MetaHuman/MetaHumanCharacter/Content/Optional/Body/FixedCompatibility/f_med_nrw.dna"
source=frames({k:v["head"] for k,v in manifest["bones"].items()})
skeleton=reference_skeleton(ref)
target=frames(skeleton.p)
for frame in source+target:
    basis=np.array(frame[1:4])
    assert np.allclose(basis@basis.T,np.eye(3)) and abs(np.linalg.det(basis)-1)<1e-6
for p in points[::47]:
    assert np.allclose(align(p,source,source)[0],p)
mapped=[align(p,source,target)[0] for p in points.tolist()]
layer=child(g,b"LayerElementColor")
values=np.asarray(child(layer,b"Colors").props[0]).reshape(-1,4)
color_indices=np.asarray(child(layer,b"ColorIndex").props[0])
corner_layers=[tailoring_layer(g) for g in values[color_indices,1]]
layers=np.full(len(points),"",dtype=object)
layers[tri.ravel()]=corner_layers
if not np.array_equal(layers[tri.ravel()],corner_layers) or "" in layers:
    raise ValueError("Missing or conflicting Tailoring layer at an FBX vertex")
nearest,transfer,names,nv,nt=female_surface(body)
stats={"reference":body.name,"reference_vertices":nv,"reference_triangles":nt,"triangle_count":len(tri)}
adj=neighbours(len(points),tri.tolist())
fitted=enforce(mapped,layers,FitLandmarks(skeleton.p),adj,nearest,stats)
rows=[transfer(p) for p in fitted]
anchors=json.loads((ROOT/"RawAssets/Environment/clinic_anchors.json").read_text())["anchors_cm"]
smooth_and_test(fitted,adj,rows,skeleton,names,stats,anchors,layers)
# Independently replay every rendered frame, including frames between the host's contact probes.
positions=np.array(fitted)
vertices=np.column_stack([positions,np.ones(len(positions))])
edges=np.concatenate([tri[:,[0,1]],tri[:,[1,2]],tri[:,[0,2]]])
edges=np.unique(np.sort(edges,axis=1),axis=0)
rest=np.linalg.norm(positions[edges[:,0]]-positions[edges[:,1]],axis=1)
joint_rows={}
for i,row in enumerate(rows):
    for k,w in row.items():
        joint_rows.setdefault(k,[]).append((i,w))
influences={}
for k,pairs in joint_rows.items():
    indices,weights=zip(*pairs)
    influences[names[k]]=(np.array(indices),np.array(weights)[:,None]*vertices[list(indices)])
peak=0.
max_extension=0.
for frame in range(END):
    pose=build_pose(skeleton,anchors,frame/FPS)
    posed=np.zeros_like(positions)
    for name,(indices,weighted) in influences.items():
        q=pose.delta(name)
        matrix=np.array([rotate(q,axis) for axis in ((1,0,0),(0,1,0),(0,0,1))]+
                        [sub(pose.point(name),rotate(q,skeleton.p[name]))])
        posed[indices]+=np.einsum("ij,jk->ik",weighted,matrix)
    lengths=np.linalg.norm(posed[edges[:,0]]-posed[edges[:,1]],axis=1)
    ratio=lengths/np.maximum(rest,1e-9)
    if ratio.max()>peak:
        peak=float(ratio.max())
        peak_frame=frame
    max_extension=max(max_extension,float(np.max(lengths-rest,where=ratio>2,initial=0.)))
    if np.any((ratio>2)&(lengths-rest>.85)):
        raise ValueError(f"Reference jacket spike at frame {frame}")
stats.update(all_frames=END,reference_max_edge_ratio=peak,reference_peak_frame=peak_frame,
             reference_max_extension_above_double_length_cm=max_extension,tested_edges=len(edges))
print("REFERENCE_CLEARANCE",json.dumps(stats))
(ROOT/"Saved/M1Build/WardrobeWork/clearance_reference.json").write_text(json.dumps(stats,indent=2)+"\n")
