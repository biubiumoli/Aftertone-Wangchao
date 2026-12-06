"""Fit the jacket to the committed native body; all distances are component-space cm."""
import math
from collections import defaultdict
from awakening_pose import Skeleton, build_pose, rotate, sub, dot, unit, smooth
from jacket_fit import frames, align, neighbours, enforce, tailoring_layer, verify_clearance, FitLandmarks


def xyz(p):
    return (p.x,p.y,p.z)


def skin_weights(ue, cloth, points, adj, info, stats, anchors, layers, face_dm=None, static=None, opts=None, lod=None):
    bones=ue.GeometryScript_BoneWeights
    lists=ue.GeometryScript_List
    weights=[]
    for i in range(len(points)):
        _,entries,ok=bones.get_vertex_bone_weights(cloth,i)
        row={e.bone_index:float(e.weight) for e in entries if e.weight>0}
        if not ok or abs(sum(row.values())-1)>.003:
            raise ValueError(f"Invalid jacket weights at vertex {i}")
        weights.append(row)
    by_id={b.index:str(b.name) for b in info}
    inverse={v:k for k,v in by_id.items()}
    # Blend upper-chest / collarbone / neck garment weights (z >= 124.8 cm) from FaceMesh so
    # undershirt crewneck and jacket collar deform in lockstep with FaceMesh neck & clavicles.
    if face_dm is not None and static is not None:
        cloth_face = ue.DynamicMesh()
        _, fcopy = ue.GeometryScript_AssetUtils.copy_mesh_from_static_mesh_v2(static, cloth_face, opts, lod, False)
        if fcopy == ue.GeometryScriptOutcomePins.SUCCESS:
            ue.GeometryScript_MeshEdits.set_all_mesh_vertex_positions(
                cloth_face, lists.convert_array_to_vector_list([ue.Vector(*p) for p in points])
            )
            bones.transfer_bone_weights_from_mesh(face_dm, cloth_face)
            _, finfo = bones.get_all_bones_info(face_dm)
            f_by_id = {b.index: str(b.name) for b in finfo}
            f_parents = {str(b.name): f_by_id[b.parent_index] for b in finfo if b.parent_index in f_by_id}
            blended_count = 0
            for i, p in enumerate(points):
                if p[2] < 124.8:
                    continue
                _, fentries, fok = bones.get_vertex_bone_weights(cloth_face, i)
                if not fok:
                    continue
                frow = defaultdict(float)
                for e in fentries:
                    if e.weight <= 0:
                        continue
                    fname = f_by_id.get(e.bone_index, "")
                    while fname and fname not in inverse and fname in f_parents:
                        fname = f_parents[fname]
                    if fname in inverse:
                        frow[inverse[fname]] += float(e.weight)
                ftot = sum(frow.values())
                if ftot <= 1e-4:
                    continue
                alpha = smooth(p[2], 124.8, 127.5)
                merged = defaultdict(float)
                for k, w in weights[i].items():
                    merged[k] += (1.0 - alpha) * w
                for k, w in frow.items():
                    merged[k] += alpha * (w / ftot)
                mtot = sum(merged.values())
                weights[i] = {k: v / mtot for k, v in merged.items() if v > 0}
                blended_count += 1
            ue.log(f"Blended FaceMesh neck/clavicle weights onto {blended_count} upper garment vertices")
    sk=Skeleton({str(b.name):xyz(b.world_transform.translation) for b in info},
                {str(b.name):(*xyz(b.world_transform.rotation),b.world_transform.rotation.w) for b in info},
                {str(b.name):by_id[b.parent_index] for b in info if b.parent_index in by_id})
    smooth_and_test(points,adj,weights,sk,by_id,stats,anchors,layers)
    for i,row in enumerate(weights):
        _,ok=bones.set_vertex_bone_weights(cloth,i,[ue.GeometryScriptBoneWeight(bone_index=k,weight=v) for k,v in row.items()])
        if not ok:
            raise ValueError(f"Failed to store verified weights for vertex {i}")


def smooth_and_test(points,adj,weights,sk,by_id,stats,anchors,layers):
    # Skin correctives move the flesh under the garment. Accumulate their transferred mass on
    # the driving skeletal ancestors so truncation never switches abruptly between muscle helpers.
    driven={"pelvis","neck_01",*(f"spine_{i:02}" for i in range(1,6))}
    driven.update(k+"_"+s for s in "lr" for k in ("upperarm","lowerarm","clavicle","hand","thigh","calf","foot"))
    inverse={v:k for k,v in by_id.items()}
    for i,(point,row) in enumerate(zip(points,weights)):
        clipped=defaultdict(float)
        side=min(("l","r"),key=lambda s:math.dist(point,sk.p["upperarm_"+s]))
        upper,elbow,wrist=[k+"_"+side for k in ("upperarm","lowerarm","hand")]
        for k,w in row.items():
            name=by_id[k]
            while name not in driven and name in sk.parents:
                name=sk.parents[name]
            if layers[i]=="trousers" and not name.startswith(("thigh_","calf_","foot_","spine_")):
                name="pelvis"
            elif layers[i]!="trousers" and name.startswith(("thigh_","calf_","foot_")):
                name="pelvis"
            clipped[inverse[name if name in driven else "pelvis"]]+=w
        if layers[i]=="sleeve":
            # Past the deltoid cap (axial >= 4.0 cm), follow the humerus rather than the opposing ribs;
            # keep the entire shoulder/back-armhole seam (axial < 4.0 cm) blended smoothly with main shell & yoke.
            axial=dot(sub(point,sk.p[upper]),unit(sub(sk.p[elbow],sk.p[upper])))
            arm_share=smooth(axial,4.0,14.0)
            nonarm=[k for k in clipped if by_id[k] not in (upper,elbow,wrist)]
            for k in nonarm:
                replace=clipped[k]*arm_share
                clipped[inverse[upper]]+=replace
                clipped[k]-=replace
        weights[i]=dict(clipped)
    # Smooth in centimetres across unified outer-jacket group with a tighter local kernel so chest, waist,
    # pelvis, elbows, and cuffs stay closely locked to underlying body bones during supine-to-seated curl.
    def weight_group(layer):
        return "jacket" if layer in ("shell", "sleeve", "overlay") else layer
    cell_size=2.0
    cells={}
    for i,(p,row) in enumerate(zip(points,weights)):
        key=tuple(math.floor(x/cell_size) for x in p)+(weight_group(layers[i]),)
        sums,count=cells.setdefault(key,(defaultdict(float),0))
        for bone,w in row.items():
            sums[bone]+=w
        cells[key]=(sums,count+1)
    for i,p in enumerate(points):
        cx,cy,cz=(math.floor(x/cell_size) for x in p)
        wg = weight_group(layers[i])
        row=defaultdict(float)
        for x in range(cx-2,cx+3):
            for y in range(cy-2,cy+3):
                for z in range(cz-2,cz+3):
                    cell=cells.get((x,y,z,wg))
                    if cell:
                        sums,count=cell
                        d2=sum((a-cell_size*(b+.5))**2 for a,b in zip(p,(x,y,z)))
                        w=math.exp(-d2/10.)/count
                        for bone,v in sums.items():
                            row[bone]+=w*v
        total=sum(row.values())
        weights[i]={k:v/total for k,v in row.items() if v>0}
    # The inner thighs are very close in bind pose. Carry the transferred vertical joint
    # weights across the crotch continuously, then keep each lower leg on its own chain.
    left=unit(sub(sk.p["thigh_l"],sk.p["thigh_r"]))
    knee_z=(sk.p["calf_l"][2]+sk.p["calf_r"][2])/2
    hip_z=(sk.p["thigh_l"][2]+sk.p["thigh_r"][2])/2
    hip_span=math.dist(sk.p["thigh_l"],sk.p["thigh_r"])
    for i,(point,layer) in enumerate(zip(points,layers)):
        if layer!="trousers":
            continue
        lateral=dot(sub(point,sk.p["pelvis"]),left)
        across=max(0.,min(1.,.5+lateral/(3*hip_span)))
        rise=max(0.,min(1.,(point[2]-knee_z)/(.75*(hip_z-knee_z))))
        share=(1-rise)*float(lateral>0)+rise*across
        row=weights[i]
        for joint in ("thigh","calf","foot"):
            l,r=inverse[joint+"_l"],inverse[joint+"_r"]
            mass=row.pop(l,0.)+row.pop(r,0.)
            if mass:
                row[l],row[r]=mass*share,mass*(1-share)
    # Weld weights across UV/material/armhole splits at identical rest positions, without welding geometry.
    groups=defaultdict(list)
    for i,p in enumerate(points):
        groups[(weight_group(layers[i]),tuple(round(x,4) for x in p))].append(i)
    vert_group={}
    for g in groups.values():
        for i in g:
            vert_group[i]=g
    edges=[(i,j,math.dist(points[i],points[j])) for i,js in enumerate(adj) for j in js if j>i]
    for iteration in range(25):
        rows=[]
        for i,near in enumerate(adj):
            blend=.18 if iteration else 0.
            sums=defaultdict(float,{k:v*(1-blend) for k,v in weights[i].items()})
            for j in near:
                if layers[i]!=layers[j]:
                    raise ValueError("Triangle bridges distinct Tailoring layers")
                for bone,w in weights[j].items():
                    sums[bone]+=w*blend/len(near)
            rows.append(sums)
        for group in groups.values():
            sums=defaultdict(float)
            for i in group:
                for k,v in rows[i].items():
                    sums[k]+=v
            strongest=sorted(sums,key=sums.get,reverse=True)[:8]
            total=sum(sums[k] for k in strongest)
            for i in group:
                weights[i]={k:sums[k]/total for k in strongest}
        if iteration not in (0,3,6,9,12,15,18,21,24):
            continue
        for _relax in range(5):
            largest_extension=0.
            max_ratio=0.
            worst=None
            used={k for w in weights for k in w}
            # Sample contact transitions and seated pose; evaluate linear skinning with actual transferred weights.
            hot_edges = []
            for t in (0,3,4.35,5.2,6.85,7.5,8.2,9.65,11,12.5,14,16.9,19.95):
                pose=build_pose(sk,anchors,t)
                matrices={}
                for k in used:
                    name=by_id[k]
                    q=pose.delta(name)
                    cols=[rotate(q,v) for v in ((1,0,0),(0,1,0),(0,0,1))]
                    offset=sub(pose.point(name),rotate(q,sk.p[name]))
                    matrices[k]=(*zip(*cols),offset)
                posed=[]
                for (x,y,z),row in zip(points,weights):
                    v=[0.,0.,0.]
                    for k,w in row.items():
                        m=matrices[k]
                        for d in range(3):
                            a,b,c=m[d]
                            v[d]+=w*(a*x+b*y+c*z+m[3][d])
                    posed.append(v)
                for i,j,rest in edges:
                    current=math.dist(posed[i],posed[j])
                    ratio=current/max(rest,1e-6)
                    max_ratio=max(max_ratio,ratio)
                    if ratio>2 and current-rest>.65:
                        hot_edges.append((i,j))
                    if ratio>2 and current-rest>largest_extension:
                        largest_extension=current-rest
                        worst=(t,i,j)
            stats.update(wake_pose_samples=13,max_sampled_edge_ratio=max_ratio,
                         max_extension_above_double_length_cm=largest_extension)
            if largest_extension<=.85:
                break
            # Targeted equalizing strictly on over-stretched crease edges (converges cleanly without over-blurring).
            for i,j in set(hot_edges):
                keys=set(weights[i])|set(weights[j])
                mid={k:.50*weights[i].get(k,0.)+.50*weights[j].get(k,0.) for k in keys}
                top=sorted(mid,key=mid.get,reverse=True)[:8]
                tot=sum(mid[k] for k in top)
                eq={k:mid[k]/tot for k in top if mid[k]>0}
                for v in vert_group[i]:
                    weights[v]=dict(eq)
                for v in vert_group[j]:
                    weights[v]=dict(eq)
        if largest_extension<=.85:
            break
    else:
        raise ValueError(f"Visible skinning spike at {worst}: {stats}; " + str([(points[i], {by_id[k]:round(w,3) for k,w in weights[i].items()}) for i in worst[1:]]))


def make_jacket(ue,character,static,manifest,folder,save,stats,anchors):
    lib=ue.EditorAssetLibrary
    params=ue.MetaHumanGeometryExportParams()
    params.project_path=folder
    params.head_skeletal_mesh=False
    params.full_body_skeletal_mesh=False
    params.body_skeletal_mesh=True
    params.overwrite_existing_assets=True
    ue.MetaHumanCharacterExportBlueprintLibrary.export_geometry(character,params)
    body=lib.load_asset(folder+"/"+character.get_name()+"_Body")
    if not isinstance(body,ue.SkeletalMesh):
        raise RuntimeError("Native body geometry export failed")
    save(body)
    cloth,skin=ue.DynamicMesh(),ue.DynamicMesh()
    opts=ue.GeometryScriptCopyMeshFromAssetOptions()
    lod=ue.GeometryScriptMeshReadLOD()
    gs=ue.GeometryScript_AssetUtils
    for _,outcome in (gs.copy_mesh_from_static_mesh_v2(static,cloth,opts,lod,False),
                      gs.copy_mesh_from_skeletal_mesh(body,skin,opts,lod)):
        if outcome!=ue.GeometryScriptOutcomePins.SUCCESS:
            raise ValueError("Could not read LOD 0 mesh")
    queries=ue.GeometryScript_MeshQueries
    lists=ue.GeometryScript_List
    bones=ue.GeometryScript_BoneWeights
    _,info=bones.get_all_bones_info(skin)
    src=frames({k:v["head"] for k,v in manifest["bones"].items()})
    body_bones={str(b.name):xyz(b.world_transform.translation) for b in info}
    dst=frames(body_bones)
    _,vertices,gaps=queries.get_all_vertex_positions(cloth,False)
    _,indices,tri_gaps=queries.get_all_triangle_indices(cloth,False)
    if gaps or tri_gaps:
        raise ValueError("Imported jacket has sparse mesh IDs")
    triangles=[xyz(t) for t in lists.convert_triangle_list_to_array(indices)]
    if len(triangles)!=manifest["triangles"]:
        raise ValueError(f"Jacket triangle count changed on import: {len(triangles)}")
    positions=[align(xyz(p),src,dst)[0] for p in lists.convert_vector_list_to_array(vertices)]
    landmarks=FitLandmarks(body_bones)
    _,color_list,valid,color_gaps=ue.GeometryScript_VertexColors.get_mesh_per_vertex_colors(cloth)
    if not valid or color_gaps:
        raise ValueError("FBX lost authored garment panel masks")
    layers=[tailoring_layer(c.g) for c in lists.convert_color_list_to_array(color_list)]
    if len(layers)!=len(positions):
        raise ValueError("Missing Tailoring values for imported vertices")
    adj=neighbours(len(positions),triangles)
    bvh=skin.build_bvh_for_mesh()[1]
    query=ue.GeometryScriptSpatialQueryOptions()
    # Include the assembled Face/Neck skin mesh (material ID 0) in clearance queries so the
    # undershirt bib, neck binding, and jacket collar clear the real collarbone & neck above BodyMesh's seam (z=125.6 cm).
    face_dm, face_bvh, face_mids = None, None, None
    face_asset = lib.load_asset("/Game/MetaHumans/CenYao/Face/SKM_MHC_CenYao_FaceMesh")
    if isinstance(face_asset, ue.SkeletalMesh):
        cand_dm = ue.DynamicMesh()
        _, f_out = gs.copy_mesh_from_skeletal_mesh(face_asset, cand_dm, opts, lod)
        if f_out == ue.GeometryScriptOutcomePins.SUCCESS:
            face_dm = cand_dm
            face_bvh = face_dm.build_bvh_for_mesh()[1]
            _, f_mlist, _ = ue.GeometryScript_Materials.get_all_triangle_material_i_ds(face_dm)
            face_mids = lists.convert_index_list_to_array(f_mlist)
            ue.log(f"Loaded Face/Neck skin surface ({len(face_mids)} tris) for collar clearance fitting")

    def nearest(p):
        vp = ue.Vector(*p)
        hit = skin.find_nearest_point_on_mesh(bvh, vp, query)[1]
        if not hit.valid:
            raise ValueError("Body BVH returned no triangle")
        best_dm, best_hit = skin, hit
        best_d2 = sum((a - b) ** 2 for a, b in zip(p, xyz(hit.position)))
        if face_dm is not None and p[2] >= 123.0:
            fhit = face_dm.find_nearest_point_on_mesh(face_bvh, vp, query)[1]
            if fhit.valid and fhit.triangle_id < len(face_mids) and face_mids[fhit.triangle_id] == 0:
                fd2 = sum((a - b) ** 2 for a, b in zip(p, xyz(fhit.position)))
                if fd2 < best_d2:
                    best_dm, best_hit = face_dm, fhit
        _, valid, normal = queries.get_interpolated_triangle_normal(best_dm, best_hit.triangle_id, best_hit.bary_coords)
        n = xyz(normal)
        magnitude = math.hypot(*n)
        if not valid or magnitude < .5:
            raise ValueError("Invalid outward body normal")
        return xyz(best_hit.position), tuple(x / magnitude for x in n)
    stats.update(triangle_count=len(triangles),body=body.get_path_name(),space="LOD0 skeletal reference pose, cm")
    points=enforce(positions,layers,landmarks,adj,nearest,stats)
    ue.log("JacketFit layers: " + str({k: (round(v["min_cm"], 2), round(v["max_cm"], 2)) for k, v in stats["layers"].items()}))
    ue.GeometryScript_MeshEdits.set_all_mesh_vertex_positions(cloth,lists.convert_array_to_vector_list(
        [ue.Vector(*p) for p in points]))
    bones.transfer_bone_weights_from_mesh(skin,cloth)
    skin_weights(ue,cloth,points,adj,info,stats,anchors,layers,face_dm=face_dm,static=static,opts=opts,lod=lod)
    options=ue.GeometryScriptCreateNewSkeletalMeshAssetOptions()
    options.use_mesh_bone_proportions=True
    options.enable_recompute_normals=True
    options.enable_recompute_tangents=True
    options.materials={s.material_slot_name:s.material_interface for s in static.static_materials}
    if set(map(str,options.materials))!=set(manifest["material_slots"]):
        raise ValueError("Missing jacket materials")
    path=folder+"/SK_CenYao_WorkJacket"
    jacket,outcome=ue.GeometryScript_NewAssetUtils.create_new_skeletal_mesh_asset_from_mesh(cloth,body.skeleton,path,options)
    if not jacket or outcome!=ue.GeometryScriptOutcomePins.SUCCESS or jacket.skeleton!=body.skeleton:
        raise RuntimeError("Jacket creation or skeletal binding failed")
    save(jacket)
    # Verify the built skeletal asset too; build-time splits or lost vertex colours must not mask a regression.
    delivered=ue.DynamicMesh()
    _,outcome=gs.copy_mesh_from_skeletal_mesh(jacket,delivered,opts,lod)
    if outcome!=ue.GeometryScriptOutcomePins.SUCCESS:
        raise ValueError("Could not read back the fitted skeletal LOD")
    _,vlist,vgaps=queries.get_all_vertex_positions(delivered,False)
    _,colors,valid,cgaps=ue.GeometryScript_VertexColors.get_mesh_per_vertex_colors(delivered)
    vertices=lists.convert_vector_list_to_array(vlist)
    masks=lists.convert_color_list_to_array(colors)
    if vgaps or cgaps or not valid or len(vertices)!=len(masks):
        raise ValueError("Fitted skeletal LOD lost vertex data or fabric masks")
    stats["fitted_dynamic_vertices"]=stats["vertex_count"]
    verify_clearance([xyz(p) for p in vertices],[tailoring_layer(c.g) for c in masks],
                     landmarks,nearest,stats,tol=.0001)
    item=ue.AssetToolsHelpers.get_asset_tools().create_asset("WI_CenYao_WorkJacket",folder,
        ue.MetaHumanWardrobeItem,ue.MetaHumanWardrobeItemFactory())
    ref=ue.EditorOnlyAssetReference()
    ref.set_editor_property("asset",jacket)
    item.set_editor_property("principal_asset",ref)
    item.set_editor_property("pipeline",ue.new_object(type=ue.MetaHumanSkeletalMeshPipeline,outer=item))
    save(item)
    return item
