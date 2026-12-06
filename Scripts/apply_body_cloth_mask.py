"""Apply non-destructive UV clothing opacity masks to CenYao's Body and Face-shoulder skirt.

- Body (`MI_Body_Baked`): keeps hands, wrists (4.2 cm inside cuffs), and feet 100% opaque;
  masks strictly covered torso, elbow, and leg skin.
- Face (`MI_Face_Skin_Baked_LOD0..LOD5to7`): keeps 100% of head, face, ears, scalp, and neck
  (down to throat notch inside the crewneck collar) with full animated wrinkle maps & 4K SSS;
  masks ONLY the lower outer-shoulder/bra-strap skirt (`|x| > 6.5` / `z < 132.7`) covered by
  the undershirt and ochre work jacket.
"""
import math
from pathlib import Path
import struct
import zlib

import unreal as ue

BODY_MESH = "/Game/MetaHumans/CenYao/Body/SKM_MHC_CenYao_BodyMesh"
BODY_MI = "/Game/MetaHumans/CenYao/Body/Materials/MI_Body_Baked"
FACE_MESH = "/Game/MetaHumans/CenYao/Face/SKM_MHC_CenYao_FaceMesh"
FACE_MAT_DIR = "/Game/MetaHumans/CenYao/Face/Materials"
HEAD_MI_BASE = "/Game/MetaHumans/Common/Lookdev_UHM/Skin/Materials/Baked/MI_Head_Baked_LOD0"
SKIN_MASTER = "/Game/MetaHumans/Common/Lookdev_UHM/Skin/Materials/M_skin_unified_baked"
BODY_MAT_DIR = "/Game/MetaHumans/CenYao/Body/Materials"
ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))


def xyz(v):
    return (float(v.x), float(v.y), float(v.z))


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def unit(a):
    m = math.sqrt(dot(a, a))
    return (a[0] / m, a[1] / m, a[2] / m)


def write_gray_png(path, width, height, grid):
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        row_start = y * width
        raw.extend(grid[row_start:row_start + width])

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def rasterize_tri_smooth(grid, w, h, p0, p1, p2, val0, val1, val2, prefer_min=False):
    x0, y0 = p0
    x1, y1 = p1
    x2, y2 = p2
    min_x = max(0, int(math.floor(min(x0, x1, x2))) - 2)
    max_x = min(w - 1, int(math.ceil(max(x0, x1, x2))) + 2)
    min_y = max(0, int(math.floor(min(y0, y1, y2))) - 2)
    max_y = min(h - 1, int(math.ceil(max(y0, y1, y2))) + 2)
    area = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0)
    if abs(area) < 1e-8:
        v = int(round(max(0.0, min(1.0, (val0 + val1 + val2) / 3.0)) * 255))
        for y in range(min_y, max_y + 1):
            row = y * w
            for x in range(min_x, max_x + 1):
                if (v < grid[row + x]) if prefer_min else (v > grid[row + x]):
                    grid[row + x] = v
        return
    inv = 1.0 / area
    pad = 2.0 / max(1.0, math.sqrt(abs(area)))
    for y in range(min_y, max_y + 1):
        py = y + 0.5
        row = y * w
        for x in range(min_x, max_x + 1):
            px = x + 0.5
            w0 = ((x1 - px) * (y2 - py) - (y1 - py) * (x2 - px)) * inv
            w1 = ((x2 - px) * (y0 - py) - (y2 - py) * (x0 - px)) * inv
            w2 = 1.0 - w0 - w1
            if w0 >= -pad and w1 >= -pad and w2 >= -pad:
                c0, c1, c2 = max(0.0, w0), max(0.0, w1), max(0.0, w2)
                s = c0 + c1 + c2
                if s > 1e-8:
                    val = (c0 * val0 + c1 * val1 + c2 * val2) / s
                else:
                    val = (val0 + val1 + val2) / 3.0
                byte = int(round(max(0.0, min(1.0, val)) * 255))
                if (byte < grid[row + x]) if prefer_min else (byte > grid[row + x]):
                    grid[row + x] = byte


def build_masked_chain(dest_dir, tex_name, master_name, base_mi_name, png_path, u_min, v_min, u_span, v_span, target_mis, mode="opacity_mask", tint_png_path=None, tint_tex_name=None):
    lib = ue.EditorAssetLibrary
    mel = ue.MaterialEditingLibrary
    tex_asset = f"{dest_dir}/{tex_name}"
    master_asset = f"{dest_dir}/{master_name}"
    base_mi_asset = f"{dest_dir}/{base_mi_name}"

    def import_mask(path, name):
        task = ue.AssetImportTask()
        task.filename = str(path)
        task.destination_path = dest_dir
        task.destination_name = name
        task.automated = True
        task.replace_existing = True
        ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        t = lib.load_asset(f"{dest_dir}/{name}")
        if not isinstance(t, ue.Texture2D):
            raise RuntimeError(f"Failed to import {dest_dir}/{name}")
        t.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_MASKS)
        t.set_editor_property("srgb", False)
        t.set_editor_property("address_x", ue.TextureAddress.TA_CLAMP)
        t.set_editor_property("address_y", ue.TextureAddress.TA_CLAMP)
        lib.save_loaded_asset(t, False)
        return t

    tex = import_mask(png_path, tex_name)
    tint_tex = import_mask(tint_png_path, tint_tex_name) if (tint_png_path and tint_tex_name) else None

    if lib.does_asset_exist(master_asset):
        lib.delete_asset(master_asset)
    if not lib.duplicate_asset(SKIN_MASTER, master_asset):
        raise RuntimeError(f"Could not duplicate {SKIN_MASTER} -> {master_asset}")
    master = lib.load_asset(master_asset)
    target_blend = ue.BlendMode.BLEND_MASKED if mode == "opacity_mask" else ue.BlendMode.BLEND_OPAQUE
    master.set_editor_property("blend_mode", target_blend)
    if mode == "opacity_mask":
        master.set_editor_property("opacity_mask_clip_value", 0.5)

    coord = mel.create_material_expression(master, ue.MaterialExpressionTextureCoordinate, -900, 900)
    uv_node = coord
    if abs(u_min) > 1e-4 or abs(v_min) > 1e-4:
        sub_const = mel.create_material_expression(master, ue.MaterialExpressionConstant2Vector, -900, 1080)
        sub_const.set_editor_property("r", float(-u_min))
        sub_const.set_editor_property("g", float(-v_min))
        add_n = mel.create_material_expression(master, ue.MaterialExpressionAdd, -700, 900)
        mel.connect_material_expressions(uv_node, "", add_n, "A")
        mel.connect_material_expressions(sub_const, "", add_n, "B")
        uv_node = add_n
    if u_span > 1.001 or v_span > 1.001:
        scale_const = mel.create_material_expression(master, ue.MaterialExpressionConstant2Vector, -700, 1080)
        scale_const.set_editor_property("r", float(1.0 / u_span))
        scale_const.set_editor_property("g", float(1.0 / v_span))
        mul_n = mel.create_material_expression(master, ue.MaterialExpressionMultiply, -520, 900)
        mel.connect_material_expressions(uv_node, "", mul_n, "A")
        mel.connect_material_expressions(scale_const, "", mul_n, "B")
        uv_node = mul_n

    samp = mel.create_material_expression(master, ue.MaterialExpressionTextureSample, -340, 900)
    samp.set_editor_property("texture", tex)
    samp.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_MASKS)
    mel.connect_material_expressions(uv_node, "", samp, "UVs")
    if master.get_editor_property("use_material_attributes"):
        ma_node = mel.get_material_property_input_node(master, ue.MaterialProperty.MP_MATERIAL_ATTRIBUTES)
        ma_pin = mel.get_material_property_input_node_output_name(master, ue.MaterialProperty.MP_MATERIAL_ATTRIBUTES)
        if not ma_node:
            raise RuntimeError(f"Missing MaterialAttributes input node on {master_asset}")
        brk = mel.create_material_expression(master, ue.MaterialExpressionBreakMaterialAttributes, -320, 400)
        mk = mel.create_material_expression(master, ue.MaterialExpressionMakeMaterialAttributes, -60, 400)
        if not mel.connect_material_expressions(ma_node, ma_pin, brk, ""):
            raise RuntimeError("Failed to connect MaterialAttributes -> BreakMaterialAttributes")
        forward = ["Metallic", "Specular", "Roughness", "Anisotropy", "EmissiveColor",
                   "Opacity", "Normal", "Tangent", "SubsurfaceColor",
                   "ClearCoat", "ClearCoatRoughness", "AmbientOcclusion", "Refraction"]
        if tint_tex is not None:
            tsamp = mel.create_material_expression(master, ue.MaterialExpressionTextureSample, -340, 1200)
            tsamp.set_editor_property("texture", tint_tex)
            tsamp.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_MASKS)
            mel.connect_material_expressions(uv_node, "", tsamp, "UVs")
            bmul = mel.create_material_expression(master, ue.MaterialExpressionMultiply, -180, 220)
            mel.connect_material_expressions(brk, "BaseColor", bmul, "A")
            mel.connect_material_expressions(tsamp, "R", bmul, "B")
            if not mel.connect_material_expressions(bmul, "", mk, "BaseColor"):
                raise RuntimeError("Failed to wire scalp-tinted BaseColor")
        else:
            forward.insert(0, "BaseColor")
        if mode == "opacity_mask":
            forward.append("WorldPositionOffset")
        for attr in forward:
            if not mel.connect_material_expressions(brk, attr, mk, attr):
                raise RuntimeError(f"Failed to forward MaterialAttribute {attr}")
        if mode == "opacity_mask":
            if not mel.connect_material_expressions(samp, "R", mk, "OpacityMask"):
                raise RuntimeError("Failed to connect mask -> MakeMaterialAttributes.OpacityMask")
        else:
            # Keep Face BLEND_OPAQUE (preserves 100% smooth SSS on forehead/cheeks/collarbone) and smoothly tuck
            # ONLY deeply-buried outer-shoulder bra-strap vertices gently inward along vertex normal (zero jagged step).
            inv = mel.create_material_expression(master, ue.MaterialExpressionOneMinus, -220, 980)
            mel.connect_material_expressions(samp, "R", inv, "")
            vnorm = mel.create_material_expression(master, ue.MaterialExpressionVertexNormalWS, -420, 1120)
            inward = mel.create_material_expression(master, ue.MaterialExpressionMultiply, -240, 1120)
            mel.connect_material_expressions(vnorm, "", inward, "A")
            inward.set_editor_property("const_b", -2.8)
            wpo = mel.create_material_expression(master, ue.MaterialExpressionMultiply, 0, 1050)
            mel.connect_material_expressions(inward, "", wpo, "A")
            mel.connect_material_expressions(inv, "", wpo, "B")
            if not mel.connect_material_expressions(wpo, "", mk, "WorldPositionOffset"):
                raise RuntimeError("Failed to connect WPO tuck -> MakeMaterialAttributes.WorldPositionOffset")
        if not mel.connect_material_property(mk, "", ue.MaterialProperty.MP_MATERIAL_ATTRIBUTES):
            raise RuntimeError("Failed to connect MakeMaterialAttributes -> MaterialAttributes")
    else:
        if not mel.connect_material_property(samp, "R", ue.MaterialProperty.MP_OPACITY_MASK):
            raise RuntimeError("Failed to wire mask -> OPACITY_MASK")
    mel.recompile_material(master)
    lib.save_loaded_asset(master, False)

    if not lib.does_asset_exist(base_mi_asset):
        if not lib.duplicate_asset(HEAD_MI_BASE, base_mi_asset):
            raise RuntimeError(f"Could not duplicate {HEAD_MI_BASE} -> {base_mi_asset}")
    base_mi = lib.load_asset(base_mi_asset)
    base_mi.set_editor_property("parent", master)
    ov = base_mi.get_editor_property("base_property_overrides")
    ov.set_editor_property("override_blend_mode", True)
    ov.set_editor_property("blend_mode", target_blend)
    base_mi.set_editor_property("base_property_overrides", ov)
    mel.update_material_instance(base_mi)
    lib.save_loaded_asset(base_mi, False)

    for mi_path in target_mis:
        mi = lib.load_asset(mi_path)
        if not isinstance(mi, ue.MaterialInstanceConstant):
            continue
        mi.set_editor_property("parent", base_mi)
        ov2 = mi.get_editor_property("base_property_overrides")
        ov2.set_editor_property("override_blend_mode", True)
        ov2.set_editor_property("blend_mode", target_blend)
        mi.set_editor_property("base_property_overrides", ov2)
        mel.update_material_instance(mi)
        if mi.get_blend_mode() != target_blend:
            raise RuntimeError(f"{mi_path} blend mode stayed {mi.get_blend_mode()}")
        lib.save_loaded_asset(mi, False)
        ue.log(f"Applied cloth mask ({mode}) to {mi_path} via {master_asset} (blend={mi.get_blend_mode()})")


def paint_mesh_mask(mesh_path, keep_fn, png_path, size=1024, only_material_id=None, default_fill=0):
    lib = ue.EditorAssetLibrary
    mesh = lib.load_asset(mesh_path)
    if not isinstance(mesh, ue.SkeletalMesh):
        raise RuntimeError(f"Missing skeletal mesh {mesh_path}")
    dm = ue.DynamicMesh()
    opts = ue.GeometryScriptCopyMeshFromAssetOptions()
    lod = ue.GeometryScriptMeshReadLOD()
    _, outcome = ue.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(mesh, dm, opts, lod)
    if outcome != ue.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError(f"Could not read LOD 0 of {mesh_path}")

    queries = ue.GeometryScript_MeshQueries
    lists = ue.GeometryScript_List
    _, info = ue.GeometryScript_BoneWeights.get_all_bones_info(dm)
    bpos = {str(b.name): xyz(b.world_transform.translation) for b in info}
    _, vlist, _ = queries.get_all_vertex_positions(dm, False)
    _, tlist, _ = queries.get_all_triangle_indices(dm, False)
    verts = [xyz(v) for v in lists.convert_vector_list_to_array(vlist)]
    tris = [(int(t.x), int(t.y), int(t.z)) for t in lists.convert_triangle_list_to_array(tlist)]

    uv_box = queries.get_uv_set_bounding_box(dm, 0)[0]
    u_max = max(1.0, math.ceil(uv_box.max.x - 1e-4))
    v_max = max(1.0, math.ceil(uv_box.max.y - 1e-4))
    u_min = min(0.0, math.floor(uv_box.min.x + 1e-4))
    v_min = min(0.0, math.floor(uv_box.min.y + 1e-4))
    u_span = max(1.0, u_max - u_min)
    v_span = max(1.0, v_max - v_min)
    ue.log(f"{mesh.get_name()} UV0 box: u=[{uv_box.min.x:.3f},{uv_box.max.x:.3f}] v=[{uv_box.min.y:.3f},{uv_box.max.y:.3f}] span=({u_span},{v_span})")

    mat_ids = None
    if only_material_id is not None:
        _, mlist, _ = ue.GeometryScript_Materials.get_all_triangle_material_i_ds(dm)
        mat_ids = lists.convert_index_list_to_array(mlist)

    grid = bytearray([default_fill]) * (size * size)
    prefer_min = (default_fill == 255)
    kept = 0
    total = 0
    b0, b1, b2 = ue.Vector(1, 0, 0), ue.Vector(0, 1, 0), ue.Vector(0, 0, 1)
    for tid, (i0, i1, i2) in enumerate(tris):
        if mat_ids is not None and mat_ids[tid] != only_material_id:
            continue
        total += 1
        w0 = float(keep_fn(verts[i0], bpos))
        w1 = float(keep_fn(verts[i1], bpos))
        w2 = float(keep_fn(verts[i2], bpos))
        if not prefer_min and (w0 <= 0.0 and w1 <= 0.0 and w2 <= 0.0):
            continue
        if prefer_min and (w0 >= 0.999 and w1 >= 0.999 and w2 >= 0.999):
            kept += 1
            continue
        if not prefer_min and (w0 >= 0.99 and w1 >= 0.99 and w2 >= 0.99):
            kept += 1
        pts_uv = []
        ok_all = True
        for bary in (b0, b1, b2):
            _, ok, uv = queries.get_interpolated_triangle_uv(dm, 0, tid, bary)
            if not ok:
                ok_all = False
                break
            ux = ((uv.x - u_min) / u_span) * size
            vy = ((uv.y - v_min) / v_span) * size
            pts_uv.append((ux, vy))
        if ok_all:
            rasterize_tri_smooth(grid, size, size, pts_uv[0], pts_uv[1], pts_uv[2], w0, w1, w2, prefer_min=prefer_min)

    ue.log(f"{mesh.get_name()} cloth mask kept {kept}/{total} full-opaque triangles")
    write_gray_png(png_path, size, size, grid)
    return u_min, v_min, u_span, v_span


def smoothstep(edge0, edge1, x):
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def apply():
    # 1. Body mask (keeps hands, wrists inside cuffs, and feet; hides shoulders/torso/elbows/legs).
    def keep_body(p, bpos):
        hand_l, elbow_l = bpos["hand_l"], bpos["lowerarm_l"]
        hand_r, elbow_r = bpos["hand_r"], bpos["lowerarm_r"]
        axis_l = unit(sub(hand_l, elbow_l))
        axis_r = unit(sub(hand_r, elbow_r))
        if dot(sub(p, hand_l), axis_l) >= -4.2 and math.dist(p, hand_l) <= 22.0:
            return 1.0
        if dot(sub(p, hand_r), axis_r) >= -4.2 and math.dist(p, hand_r) <= 22.0:
            return 1.0
        if p[2] <= 21.0:
            return 1.0
        return 0.0

    body_png = ROOT / "RawAssets/Wardrobe/T_Body_ClothMask.png"
    u0, v0, us, vs = paint_mesh_mask(BODY_MESH, keep_body, body_png, size=1024)
    build_masked_chain(
        BODY_MAT_DIR, "T_Body_ClothMask", "M_Body_Unified_Masked", "MI_Body_Masked_Base",
        body_png, u0, v0, us, vs, [BODY_MI],
    )

    # 2. Face covered chest/bra-strap smooth tuck: keep 100% of head, face, ears, jaw, and entire visible
    # neck/throat above the crewneck completely untouched (w=1.0 -> WPO=0.0). Smoothly feather covered
    # lower-chest & painted bra-strap skirt vertices below the crewneck (-2.8 cm normal inward) so zero
    # bra straps and zero collarbone Z-fighting can appear.
    def keep_face(p, bpos):
        neck_z = bpos["neck_01"][2]
        # Crewneck dips smoothly ~2.4 cm lower in front center throat than on outer trapezius/bra-strap slope.
        front_dip = 2.4 * (1.0 - smoothstep(2.0, 6.5, abs(p[0]))) * smoothstep(-1.0, 2.0, p[1])
        z_collar = (neck_z + 1.1) - front_dip
        return smoothstep(z_collar - 2.6, z_collar + 0.8, p[2])

    face_png = ROOT / "RawAssets/Wardrobe/T_Face_ShoulderMask.png"
    fu0, fv0, fus, fvs = paint_mesh_mask(FACE_MESH, keep_face, face_png, size=1024, only_material_id=0)

    # 3. Natural dark hair-root scalp undercoat strictly on the top/rear hair-covered crown dome
    # (100% untouched 1.0 on face, forehead, temples, ears, jaw, and neck), preventing pink bald-spot glare
    # under black East Asian hair partings.
    def scalp_undercoat(p, bpos):
        head_p = bpos["head"]
        z_above = p[2] - head_p[2]
        y_rel = p[1] - head_p[1]  # +Y is front/face in MetaHuman bind pose
        # Strictly inside hair-covered crown dome (above brow/ears AND behind forehead hairline).
        z_crown = smoothstep(12.2, 15.6, z_above)
        y_behind = 1.0 - smoothstep(1.8, 5.2, y_rel)
        # Also softly darken upper-back occiput behind ears under rear hair.
        z_rear = smoothstep(4.5, 9.0, z_above)
        y_rear = 1.0 - smoothstep(-4.5, -1.5, y_rel)
        cover = max(z_crown * y_behind, 0.85 * z_rear * y_rear)
        return 1.0 - 0.84 * cover

    scalp_png = ROOT / "RawAssets/Wardrobe/T_Face_ScalpUndercoat.png"
    paint_mesh_mask(FACE_MESH, scalp_undercoat, scalp_png, size=1024, only_material_id=0, default_fill=255)

    face_mis = [f"{FACE_MAT_DIR}/MI_Face_Skin_Baked_{lod}" for lod in ("LOD0", "LOD1", "LOD2", "LOD3", "LOD4", "LOD5to7")]
    build_masked_chain(
        FACE_MAT_DIR, "T_Face_ShoulderMask", "M_Face_Unified_Masked", "MI_Face_Masked_Base",
        face_png, fu0, fv0, fus, fvs, face_mis, mode="wpo_tuck",
        tint_png_path=scalp_png, tint_tex_name="T_Face_ScalpUndercoat",
    )


if __name__ == "__main__":
    apply()
