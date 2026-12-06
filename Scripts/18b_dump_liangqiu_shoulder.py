"""Dump SKM_MHC_LiangQiu_FaceMesh shoulder/collarbone/neck skin (Z <= 145 cm, mat 0) for seamless crewneck sweater fit."""
from pathlib import Path
import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
OUT_OBJ = ROOT / "RawAssets/M3/Characters_V15/LiangQiu_MH_Shoulder.obj"
LIB = ue.EditorAssetLibrary
face = LIB.load_asset("/Game/MetaHumans/LiangQiu/Face/SKM_MHC_LiangQiu_FaceMesh")
assert isinstance(face, ue.SkeletalMesh), "Missing SKM_MHC_LiangQiu_FaceMesh"

dm = ue.DynamicMesh()
opts = ue.GeometryScriptCopyMeshFromAssetOptions()
lod = ue.GeometryScriptMeshReadLOD()
_, outcome = ue.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(face, dm, opts, lod)
assert outcome == ue.GeometryScriptOutcomePins.SUCCESS

queries = ue.GeometryScript_MeshQueries
lists = ue.GeometryScript_List
_, vlist, _ = queries.get_all_vertex_positions(dm, False)
_, tlist, _ = queries.get_all_triangle_indices(dm, False)
_, mlist, _ = ue.GeometryScript_Materials.get_all_triangle_material_i_ds(dm)
verts = lists.convert_vector_list_to_array(vlist)
tris = lists.convert_triangle_list_to_array(tlist)
mids = lists.convert_index_list_to_array(mlist)

# Keep ONLY skin material 0 triangles whose center Z <= 145.5 cm (shoulders + collarbone + lower neck!)
vmap = {}
ov = []
ot = []
for ti, t in enumerate(tris):
    if ti < len(mids) and mids[ti] != 0:
        continue
    i0, i1, i2 = int(t.x), int(t.y), int(t.z)
    cz = (verts[i0].z + verts[i1].z + verts[i2].z) / 3.0
    if cz > 145.5:
        continue
    tri_o = []
    for vi in (i0, i1, i2):
        if vi not in vmap:
            vmap[vi] = len(ov)
            ov.append(verts[vi])
        tri_o.append(vmap[vi])
    ot.append(tuple(tri_o))

lines = ["# SKM_MHC_LiangQiu_FaceMesh lower shoulder/collarbone skin (UE cm)"]
for v in ov:
    lines.append(f"v {v.x:.5f} {v.y:.5f} {v.z:.5f}")
for a, b, c in ot:
    lines.append(f"f {a+1} {b+1} {c+1}")
OUT_OBJ.write_text("\n".join(lines) + "\n", encoding="utf-8")
ue.log(f"LQ_SHOULDER_DUMP_OK verts={len(ov)} tris={len(ot)}")
