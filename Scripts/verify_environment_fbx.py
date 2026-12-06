"""Run with Scripts/blender_local.sh --python Scripts/verify_environment_fbx.py."""
import hashlib
import json
from pathlib import Path

import addon_utils
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

addon_utils.enable("io_scene_fbx")
from io_scene_fbx import parse_fbx

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "RawAssets/Environment"
REPORT = ROOT / "Saved/M1Build/environment_fbx_verification.json"
ANCHORS = json.loads((RAW / "clinic_anchors.json").read_text())
REFERENCE = json.loads((ROOT / "Saved/M1Build/env_export.json").read_text())
ASSETS = ("SM_Clinic_Room", "SM_CryoPod_Base", "SM_CryoPod_Canopy", "SM_OrbitalSky")
failures = []


def expect(test, description):
    if not test:
        failures.append(description)


def child(parent, name):
    return next(c for c in parent.elems if c.id == name)


def buffer(items, field, n, dtype):
    out = np.empty(len(items)*n, dtype=dtype)
    items.foreach_get(field, out)
    return out.reshape(-1,n)


def cross2(a, b):
    return a[...,0]*b[...,1] - a[...,1]*b[...,0]


def overlap_count(uv, triangle_ids):
    # Broad phase: unit-square bins. Each pair is tested only in the first
    # common cell. Strict separating-axis tests exclude shared vertices/edges.
    grid_size = 64
    lo, hi = uv.min(1), uv.max(1)
    first = np.clip(np.floor(lo*grid_size).astype(int), 0, grid_size-1)
    last = np.clip(np.floor(hi*grid_size).astype(int), 0, grid_size-1)
    bins = {}
    for i, ((x0,y0),(x1,y1)) in enumerate(zip(first,last)):
        for x in range(x0,x1+1):
            for y in range(y0,y1+1):
                bins.setdefault((x,y),[]).append(i)
    edges = np.roll(uv,-1,axis=1)-uv
    axes = np.stack([-edges[...,1],edges[...,0]],axis=2)
    axes /= np.maximum(np.linalg.norm(axes,axis=2,keepdims=True),1e-30)
    count = 0
    examples = []
    for cell, ids in bins.items():
        ids = np.array(ids)
        # Limiting batches also bounds memory for collapsed or skinny charts.
        for start in range(0,len(ids),100):
            end = min(start+100,len(ids))
            ai,bi = np.where(np.arange(start,end)[:,None] < np.arange(start,len(ids))[None,:])
            a,b = ids[start+ai],ids[start+bi]
            keep = (np.maximum(first[a],first[b])==cell).all(1)
            keep &= (np.minimum(hi[a],hi[b])-np.maximum(lo[a],lo[b]) > 1e-9).all(1)
            a,b = a[keep],b[keep]
            for direction in range(6):
                if not len(a):
                    break
                normal = axes[a if direction<3 else b, direction%3]
                pa = np.einsum("ijk,ik->ij",uv[a],normal)
                pb = np.einsum("ijk,ik->ij",uv[b],normal)
                keep = np.minimum(pa.max(1),pb.max(1))-np.maximum(pa.min(1),pb.min(1)) > 1e-9
                a,b = a[keep],b[keep]
            count += len(a)
            for i,j in zip(a[:max(0,5-len(examples))],b):
                examples.append([int(triangle_ids[i]),int(triangle_ids[j])])
    return count, examples


def inspect(name):
    path = RAW / (name+".fbx")
    root,version = parse_fbx.parse(str(path))
    gp = child(child(root,b"GlobalSettings"),b"Properties70")
    props = {p.props[0].decode():p.props[4] for p in gp.elems if p.id==b"P"}
    axes = {k:props[k] for k in ("UnitScaleFactor","UpAxis","UpAxisSign","FrontAxis","FrontAxisSign","CoordAxis","CoordAxisSign")}
    expect(list(axes.values())==[1.0,2,1,1,-1,0,1], name+" FBX axes/units")
    geo = child(child(root,b"Objects"),b"Geometry")
    raw = np.asarray(child(geo,b"Vertices").props[0],dtype=np.float64).reshape(-1,3)
    data = np.array(child(geo,b"PolygonVertexIndex").props[0],np.int32)
    last = np.where(data<0)[0]
    data[last] = -1-data[last]
    normal_layer = child(geo,b"LayerElementNormal")
    normals = np.asarray(child(normal_layer,b"Normals").props[0],dtype=np.float64).reshape(-1,3)
    nlen = np.linalg.norm(normals,axis=1)
    bad_normals = int((~np.isfinite(nlen) | (abs(nlen-1)>.01)).sum())
    expect(not bad_normals, f"{name} has {bad_normals} nonunit/nonfinite FBX normals")

    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1
    bpy.ops.import_scene.fbx(filepath=str(path),use_image_search=False,use_anim=False)
    meshes = [o for o in bpy.context.selected_objects if o.type=="MESH"]
    if len(meshes)!=1:
        raise RuntimeError(f"{name}: expected one imported static mesh, got {len(meshes)}")
    obj = meshes[0]
    mesh = obj.data
    mesh.calc_loop_triangles()
    local = buffer(mesh.vertices,"co",3,np.float32).astype(np.float64)
    matrix = np.array(obj.matrix_world)
    # Right-handed Blender/FBX cm. Apply the UE handedness flip only for reporting.
    points = (np.einsum("ij,kj->ik",local,matrix[:3,:3]) + matrix[:3,3])*100
    delta = float(np.linalg.norm(points-raw,axis=1).max())
    expect(delta < .01, f"{name} binary-to-world coordinate error {delta} cm")
    loop_vertices = buffer(mesh.loops,"vertex_index",1,np.int32).ravel()
    polygon_sizes = buffer(mesh.polygons,"loop_total",1,np.int32).ravel()
    winding_matches = np.array_equal(last+1,np.cumsum(polygon_sizes)) and np.array_equal(data,loop_vertices)
    expect(winding_matches, name+" FBX polygon winding changed on import")
    faces = buffer(mesh.loop_triangles,"vertices",3,np.int32)
    corners = buffer(mesh.loop_triangles,"loops",3,np.int32)
    slots = buffer(mesh.loop_triangles,"material_index",1,np.int32).ravel()
    materials = [m.name for m in mesh.materials]
    p = points[faces]
    n = np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
    area = np.linalg.norm(n,axis=1)
    valid = area > 1e-10
    expect(valid.all(),f"{name} zero-area geometry triangles: {int((~valid).sum())}")
    n[valid] /= area[valid,None]
    shading = buffer(mesh.corner_normals,"vector",3,np.float32).astype(np.float64)
    alignment = np.einsum("ij,ikj->ik",n,shading[corners])
    reversed_shading = valid & (alignment.min(1) < -.01)
    all_reversed = valid & (alignment.max(1) < -.01)
    expect(not reversed_shading.any(),name+" has inverted corner normals")
    expect(not all_reversed.any(),name+" triangle winding conflicts with every shading normal")
    ref = REFERENCE[name]
    size = np.ptp(points,axis=0)
    expect(np.allclose(size,ref["size_cm"],atol=.015,rtol=0),name+" size differs from exporter")
    expect(len(faces)==ref["triangles"],name+" triangle count differs from exporter")
    report = {"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"fbx_version":version,"binary_axes":axes,
              "vertices":len(raw),"triangles":len(faces),"size_cm":size.tolist(),
              "binary_to_imported_world_max_cm":delta,"winding_preserved":bool(winding_matches),
              "nonunit_or_nonfinite_binary_normals":bad_normals,
              "zero_area_geometry_triangles":int((~valid).sum()),"material_slots":materials,
              "all_three_shading_normals_reversed_triangles":int(all_reversed.sum()),
              "any_shading_normal_reversed_by_material":{
                  materials[i]:int((reversed_shading & (slots==i)).sum()) for i in set(slots[reversed_shading])}}

    uv_info = {}
    expect(list(mesh.uv_layers.keys())==["SurfaceUV","LightmapUV"],name+" UV names/order")
    for layer in mesh.uv_layers:
        xy = buffer(layer.data,"uv",2,np.float32).astype(np.float64)[corners]
        twice_uv_area = np.abs(cross2(xy[:,1]-xy[:,0],xy[:,2]-xy[:,0]))
        collapsed = np.where(valid & (twice_uv_area <= 1e-14))[0]
        uv_info[layer.name] = {"min":xy.min((0,1)).tolist(),"max":xy.max((0,1)).tolist(),
                "collapsed_nonzero_geometry_triangles":len(collapsed),
                "collapse_by_material":{materials[i]:int((slots[collapsed]==i).sum()) for i in set(slots[collapsed])}}
        expect(not len(collapsed),f"{name} {layer.name} collapsed triangles: {len(collapsed)}")
        if layer.name=="LightmapUV":
            considered = np.where(valid & (twice_uv_area > 1e-14))[0]
            count,pairs = overlap_count(xy[considered],considered)
            uv_info[layer.name].update({"positive_area_overlap_pairs":count,
                "examples":[{"triangles":[a,b],"materials":[materials[slots[a]],materials[slots[b]]]} for a,b in pairs]})
            expect(float(xy.min())>=-1e-6 and float(xy.max())<=1.000001,name+" lightmap outside unit square")
            expect(count==0,f"{name} lightmap overlapping triangle pairs: {count}")
    report["uv"] = uv_info

    def cast(label,x,y,subset=None,origin_z=300):
        indices = np.arange(len(faces)) if subset is None else np.flatnonzero(subset)
        tree = BVHTree.FromPolygons(points,faces[indices],all_triangles=True)
        pos,normal,i,_ = tree.ray_cast((x,-y,origin_z),(0,0,-1),2000)
        if pos is None:
            raise RuntimeError(f"{name} ray missed {label}")
        return {"point_cm":[float(pos.x),float(-pos.y),float(pos.z)],"normal_ue":[normal.x,-normal.y,normal.z],
                "material":materials[slots[indices[i]]],"triangle":int(indices[i])}

    if name=="SM_CryoPod_Base":
        mattress = slots==materials.index("MattressFabric")
        expect((n[mattress & valid,2]>0).all(),name+" mattress triangle points down")
        hits = {}
        for label,anchor in {**ANCHORS["anchors_cm"],"mattress_center":[0,0,ANCHORS["mattress_top_center_cm"]]}.items():
            if label=="look_target":
                continue
            # Check all exported surfaces first to expose any occluding parts.
            hit = cast(label,*anchor[:2])
            hit["expected_cm"] = anchor
            hit["height_delta_cm"] = hit["point_cm"][2]-anchor[2]
            expect(abs(hit["height_delta_cm"]) < .025 and hit["normal_ue"][2]>.4, f"{name} {label} missed exported contact")
            if label!="right_palm_rim":
                expect(hit["material"]=="MattressFabric",f"{name} unexpected contact surface at {label}: {hit['material']}")
            else:
                expect("steel" in hit["material"].lower(),name+" palm contact did not hit steel grip")
            hits[label] = hit
        report["contact_rays_ue"] = hits
    elif name=="SM_CryoPod_Canopy":
        pane = slots==materials.index("CanopyCondensate")
        crown = cast("canopy crown",-54.8,0,subset=pane,origin_z=100)
        expect(crown["normal_ue"][2]>.99 and abs(crown["point_cm"][2]-39.9)<.05,name+" canopy crown winding/height")
        expect((n[pane & valid,2] >= -1e-5).all(), name+" pane has inward-facing triangles")
        report["canopy_crown_local_ue"]=crown
    elif name=="SM_OrbitalSky":
        inward = np.sum(n*p.mean(1),axis=1)[valid] < 0
        expect(inward.all(),name+" outward-facing sky triangles")
        report["inward_facing_sky_fraction"] = float(inward.mean())
    return report


result = {"units":"cm","checks":"Read FBX binary arrays, reimport with Blender, transform to UE via [X,-Y,Z].",
          "assets":{}}
for asset in ASSETS:
    result["assets"][asset] = inspect(asset)
    print(asset, result["assets"][asset]["uv"]["LightmapUV"],flush=True)
result["failures"]=failures
result["passed"]=not failures
REPORT.parent.mkdir(parents=True,exist_ok=True)
REPORT.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
print("REPORT",REPORT,"FAILURES",failures)
if failures:
    raise RuntimeError("; ".join(failures))
