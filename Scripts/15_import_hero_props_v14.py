"""UE 5.8 Editor Python: Import all 8 rebuilt museum-grade Hero Puzzle Props (v1.4) + 2K illuminated displays!"""
import json
import traceback
from pathlib import Path
import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
DISP_RAW = ROOT / "RawAssets/CinemaPBR/PropDisplays"
REPORT = ROOT / "Saved/M1Build/15_hero_props_v14.json"

LIB = ue.EditorAssetLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()
MAT_ED = ue.MaterialEditingLibrary
MESH_ED = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)


def require(cond, msg):
    if not cond:
        raise RuntimeError(msg)


def save(obj):
    require(LIB.save_loaded_asset(obj, only_if_is_dirty=False), f"Failed to save {obj.get_path_name()}")


def token(s):
    return "".join(ch for ch in str(s).lower() if ch.isalnum())


def import_asset(src_path, dest_dir, options=None):
    LIB.make_directory(dest_dir)
    task = ue.AssetImportTask()
    task.filename = str(src_path)
    task.destination_path = dest_dir
    task.destination_name = src_path.stem
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = True
    if options is not None:
        task.options = options
    TOOLS.import_asset_tasks([task])
    asset = LIB.load_asset(f"{dest_dir}/{src_path.stem}")
    require(asset is not None, f"Failed to import {src_path}")
    return asset


def import_static_mesh(src_path, dest_dir):
    ui = ue.FbxImportUI()
    ui.automated_import_should_detect_type = False
    ui.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH
    ui.import_as_skeletal = False
    ui.import_animations = False
    ui.import_materials = False
    ui.import_textures = False
    sm = ui.static_mesh_import_data
    sm.combine_meshes = True
    sm.auto_generate_collision = True
    sm.build_nanite = False
    sm.normal_import_method = ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sm.convert_scene = False
    sm.force_front_x_axis = False
    sm.set_editor_property("coordinate_system_policy", ue.CoordinateSystemPolicy.KEEP_XYZ_AXES)
    sm.convert_scene_unit = True
    sm.generate_lightmap_u_vs = False
    try:
        sm.reorder_material_to_fbx_order = True
    except Exception:
        pass
    return import_asset(src_path, dest_dir, options=ui)


def build_mat(mat_path, bc_tex=None, n_tex=None, r_tex=None, m_tex=None,
              tint=(1.0, 1.0, 1.0), uv_tile=1.0, rough_scale=1.0, rough_const=0.38,
              metal_const=0.0, emissive_rgb=None, emissive_tex_gain=0.0, two_sided=False):
    folder, name = mat_path.rsplit("/", 1)
    LIB.make_directory(folder)
    if LIB.does_asset_exist(mat_path):
        mat = LIB.load_asset(mat_path)
        MAT_ED.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, folder, ue.Material, ue.MaterialFactoryNew())
    mat.set_editor_property("two_sided", bool(two_sided))
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)

    uv_node = None
    if abs(uv_tile - 1.0) > 1e-4:
        uv_node = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -820, 0)
        uv_node.set_editor_property("u_tiling", float(uv_tile))
        uv_node.set_editor_property("v_tiling", float(uv_tile))

    def sample(tex, x, y, stype=None):
        s = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, x, y)
        s.set_editor_property("texture", tex)
        if stype is not None:
            s.set_editor_property("sampler_type", stype)
        if uv_node is not None:
            MAT_ED.connect_material_expressions(uv_node, "", s, "UVs")
        return s

    def c1(v, x, y):
        n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant, x, y)
        n.set_editor_property("r", float(v))
        return n

    def c3(rgb, x, y):
        n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant3Vector, x, y)
        n.set_editor_property("constant", ue.LinearColor(*rgb, 1.0))
        return n

    s_bc = None
    if bc_tex is not None:
        s_bc = sample(bc_tex, -540, -260)
        if any(abs(t - 1.0) > 1e-3 for t in tint):
            mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -240, -260)
            MAT_ED.connect_material_expressions(s_bc, "RGB", mul, "A")
            MAT_ED.connect_material_expressions(c3(tint, -440, -140), "", mul, "B")
            MAT_ED.connect_material_property(mul, "", ue.MaterialProperty.MP_BASE_COLOR)
        else:
            MAT_ED.connect_material_property(s_bc, "RGB", ue.MaterialProperty.MP_BASE_COLOR)
    else:
        MAT_ED.connect_material_property(c3(tint, -320, -240), "", ue.MaterialProperty.MP_BASE_COLOR)

    if n_tex is not None:
        s_n = sample(n_tex, -540, 260, ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        MAT_ED.connect_material_property(s_n, "RGB", ue.MaterialProperty.MP_NORMAL)

    if r_tex is not None:
        s_r = sample(r_tex, -540, 60, ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        if abs(rough_scale - 1.0) > 1e-3:
            mul_r = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -240, 60)
            MAT_ED.connect_material_expressions(s_r, "R", mul_r, "A")
            MAT_ED.connect_material_expressions(c1(rough_scale, -420, 140), "", mul_r, "B")
            MAT_ED.connect_material_property(mul_r, "", ue.MaterialProperty.MP_ROUGHNESS)
        else:
            MAT_ED.connect_material_property(s_r, "R", ue.MaterialProperty.MP_ROUGHNESS)
    else:
        MAT_ED.connect_material_property(c1(rough_const, -260, 60), "", ue.MaterialProperty.MP_ROUGHNESS)

    if m_tex is not None:
        s_m = sample(m_tex, -540, -80, ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        MAT_ED.connect_material_property(s_m, "R", ue.MaterialProperty.MP_METALLIC)
    else:
        MAT_ED.connect_material_property(c1(metal_const, -260, -80), "", ue.MaterialProperty.MP_METALLIC)

    if emissive_tex_gain > 0.0 and s_bc is not None:
        mul_e = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -220, -400)
        MAT_ED.connect_material_expressions(s_bc, "RGB", mul_e, "A")
        MAT_ED.connect_material_expressions(c1(emissive_tex_gain, -420, -420), "", mul_e, "B")
        MAT_ED.connect_material_property(mul_e, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
    elif emissive_rgb is not None:
        MAT_ED.connect_material_property(c3(emissive_rgb, -260, -380), "", ue.MaterialProperty.MP_EMISSIVE_COLOR)

    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def build():
    # 1. Import 5 crisp 2K illuminated instrument display textures
    disp = {}
    for p in sorted(DISP_RAW.glob("T_Prop_*.png")):
        t = import_asset(p, "/Game/CinemaPBR/PropDisplays")
        t.set_editor_property("srgb", True)
        save(t)
        disp[p.stem] = t

    # Load shared 2K Cinema PBR base maps
    t_alloy_bc = LIB.load_asset("/Game/CinemaPBR/Textures/T_PBR_ConsoleAlloy_BC")
    t_alloy_n = LIB.load_asset("/Game/CinemaPBR/Textures/T_PBR_ConsoleAlloy_N")
    t_alloy_r = LIB.load_asset("/Game/CinemaPBR/Textures/T_PBR_ConsoleAlloy_R")
    t_alloy_m = LIB.load_asset("/Game/CinemaPBR/Textures/T_PBR_ConsoleAlloy_M")
    t_hull_bc = LIB.load_asset("/Game/CinemaPBR/Textures/T_PBR_BulkheadArmor_BC")
    t_hull_n = LIB.load_asset("/Game/CinemaPBR/Textures/T_PBR_BulkheadArmor_N")
    t_hull_r = LIB.load_asset("/Game/CinemaPBR/Textures/T_PBR_BulkheadArmor_R")
    t_haz_bc = LIB.load_asset("/Game/CinemaPBR/Textures/T_PBR_HazardStripe_BC")
    t_haz_n = LIB.load_asset("/Game/CinemaPBR/Textures/T_PBR_HazardStripe_N")
    t_haz_r = LIB.load_asset("/Game/CinemaPBR/Textures/T_PBR_HazardStripe_R")
    t_pipe_n = LIB.load_asset("/Game/CinemaPBR/Textures/T_PBR_PipeThermal_N")

    # 2. Build 18 bespoke Aerospace Hero Prop Materials
    M = "/Game/CinemaPBR/PropMaterials"
    pm = {
        "propchassis": build_mat(f"{M}/M_PropChassis", t_alloy_bc, t_alloy_n, t_alloy_r, t_alloy_m, tint=(0.95, 1.05, 1.08), uv_tile=1.4, rough_scale=0.88),
        "propdark": build_mat(f"{M}/M_PropDark", t_alloy_bc, t_alloy_n, t_alloy_r, t_alloy_m, tint=(0.45, 0.50, 0.54), uv_tile=1.6, rough_scale=0.92),
        "propchrome": build_mat(f"{M}/M_PropChrome", t_alloy_bc, t_alloy_n, tint=(1.65, 1.72, 1.78), uv_tile=1.8, rough_const=0.22, metal_const=0.94),
        "propbrass": build_mat(f"{M}/M_PropBrass", t_alloy_bc, t_alloy_n, tint=(1.92, 1.38, 0.42), uv_tile=1.6, rough_const=0.26, metal_const=0.93),
        "propcopper": build_mat(f"{M}/M_PropCopper", t_alloy_bc, t_alloy_n, tint=(1.95, 1.02, 0.44), uv_tile=1.6, rough_const=0.25, metal_const=0.93),
        "prophazard": build_mat(f"{M}/M_PropHazard", t_haz_bc, t_haz_n, t_haz_r, tint=(1.04, 1.02, 0.96), uv_tile=1.8, metal_const=0.25),
        "propredglow": build_mat(f"{M}/M_PropRedGlow", None, tint=(0.96, 0.14, 0.10), rough_const=0.20, emissive_rgb=(6.8, 0.45, 0.25)),
        "propgreenglow": build_mat(f"{M}/M_PropGreenGlow", None, tint=(0.12, 0.96, 0.52), rough_const=0.18, emissive_rgb=(0.25, 6.2, 2.4)),
        "propamberglow": build_mat(f"{M}/M_PropAmberGlow", None, tint=(0.98, 0.70, 0.20), rough_const=0.18, emissive_rgb=(6.4, 3.2, 0.4)),
        "propcyanglow": build_mat(f"{M}/M_PropCyanGlow", None, tint=(0.20, 0.88, 1.0), rough_const=0.15, emissive_rgb=(0.8, 6.8, 9.6)),
        "proplamplens": build_mat(f"{M}/M_PropLampLens", None, t_pipe_n, tint=(1.0, 0.92, 0.72), rough_const=0.12, emissive_rgb=(8.5, 6.4, 2.8)),
        "proptape": build_mat(f"{M}/M_PropTape", None, t_pipe_n, tint=(0.16, 0.09, 0.05), uv_tile=3.0, rough_const=0.34, metal_const=0.18),
        "propdishwhite": build_mat(f"{M}/M_PropDishWhite", t_hull_bc, t_hull_n, t_hull_r, tint=(1.42, 1.44, 1.46), uv_tile=1.0, rough_scale=0.72),
        # Illuminated crisp 2K displays!
        "propbuoycrt": build_mat(f"{M}/M_PropBuoyCRT", disp["T_Prop_BuoyCRT"], rough_const=0.14, metal_const=0.05, emissive_tex_gain=1.65),
        "propbuoylabel": build_mat(f"{M}/M_PropBuoyLabel", disp["T_Prop_BuoyLabel"], rough_const=0.68, metal_const=0.0, emissive_tex_gain=0.08),
        "propcellmeter": build_mat(f"{M}/M_PropCellMeter", disp["T_Prop_CellMeter"], rough_const=0.16, metal_const=0.05, emissive_tex_gain=1.55),
        "proptapevu": build_mat(f"{M}/M_PropTapeVU", disp["T_Prop_TapeVU"], rough_const=0.16, metal_const=0.05, emissive_tex_gain=1.55),
        "propsealface": build_mat(f"{M}/M_PropSealFace", disp["T_Prop_SealFace"], None, rough_const=0.28, metal_const=0.88, emissive_tex_gain=0.14),
    }

    # 3. Re-import all 9 hero prop meshes into their exact existing /Game/... paths (updates all maps automatically!)
    targets = [
        (ROOT / "RawAssets/Act1/SM_Act1_BuoyConsole.fbx", "/Game/Act1/Meshes"),
        (ROOT / "RawAssets/Act1/SM_Act1_Cell.fbx", "/Game/Act1/Meshes"),
        (ROOT / "RawAssets/M3/Meshes/SM_M3_WinchGantry.fbx", "/Game/M3/Meshes"),
        (ROOT / "RawAssets/M3/Meshes/SM_M3_SignalLamp.fbx", "/Game/M3/Meshes"),
        (ROOT / "RawAssets/M4/Meshes/SM_M4_TapeDeck.fbx", "/Game/M4/Meshes"),
        (ROOT / "RawAssets/M4/Meshes/SM_M4_TapeReel.fbx", "/Game/M4/Meshes"),
        (ROOT / "RawAssets/M4/Meshes/SM_M4_CopperSeal.fbx", "/Game/M4/Meshes"),
        (ROOT / "RawAssets/M4/Meshes/SM_M4_LiftPlatform.fbx", "/Game/M4/Meshes"),
        (ROOT / "RawAssets/M4/Meshes/SM_M4_OuterDish.fbx", "/Game/M4/Meshes"),
    ]

    updated = []
    for fbx_path, dest_dir in targets:
        sm = import_static_mesh(fbx_path, dest_dir)
        matched = 0
        for idx, slot in enumerate(sm.get_editor_property("static_materials")):
            keys = [token(slot.get_editor_property(k)) for k in ("imported_material_slot_name", "material_slot_name")]
            m = next((pm[k] for k in keys if k in pm), None)
            if m is None:
                m = next((pm[k.rstrip("0123456789")] for k in keys if k.rstrip("0123456789") in pm), None)
            if m is not None:
                sm.set_material(idx, m)
                matched += 1
        require(matched >= 4, f"{fbx_path.name}: expected >=4 matched prop material slots, got {matched}")
        if MESH_ED.get_num_uv_channels(sm, 0) >= 2:
            sm.set_editor_property("light_map_coordinate_index", 1)
        save(sm)
        updated.append({"mesh": sm.get_path_name(), "matched_slots": matched})

    return {"status": "ok", "displays": sorted(disp.keys()), "props_upgraded": updated}


REPORT.parent.mkdir(parents=True, exist_ok=True)
try:
    res = build()
except Exception:
    err = traceback.format_exc()
    REPORT.write_text(json.dumps({"status": "failed", "error": err}, indent=2, ensure_ascii=False))
    ue.log_error(err)
    raise

REPORT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
ue.log("V1.4 Hero Puzzle Props Imported: " + json.dumps({"props": len(res["props_upgraded"])}))
