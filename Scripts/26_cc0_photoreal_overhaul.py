"""UE 5.8 Editor Python: Generational CC0 Photorealistic Overhaul across ALL 4 Maps.
Upgrades applied non-destructively (preserving all 56 interactable FocusVolumes & gameplay routes):
1. Pure 4K Deep-Space Starfield Skybox + 3-Layer Giant 3D NASA Orbital Earth Planet
   (Real NASA Blue Marble continents/oceans + rotating 3D cyclone clouds + Rayleigh Fresnel sapphire atmosphere)
   positioned majestically outside the 270-degree Antenna Gallery & Act 1 Station Windows!
2. Replaces ALL procedural CAD-grid PBR materials across all 4 maps (walls, decks, plinths, boilers,
   consoles, radar dish, vent tunnel, wood nursery, linen quarters) with REAL PHOTOGRAPHED 2K Poly Haven
   CC0 scanned PBR sets (Diffuse + DX Normal + Roughness + Ambient Occlusion + Metallic).
3. Auto-imports 12 high-poly 2K Poly Haven CC0 glTF 3D industrial/story props (weathered barrels,
   caged hanging lamps, bulkhead sconces, wall gooseneck lamps, metal equipment crates, mechanic wrench,
   industrial tripod floodlights, shelves, nursery desk/chair, desk lamp) and places grounded vignettes
   with NO_COLLISION strictly outside player routes and interactable hitboxes.
4. Adds bold high-contrast volumetric directional cinema lighting (amber-teal raking beams in Pumps & Lift,
   cool sapphire Earthshine pouring into the 270-degree Antenna Gallery, warm tungsten Sanctuary pools).
"""
import json
import traceback
from pathlib import Path
import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
CC0_ROOT = ROOT / "RawAssets/CC0_Overhaul"
TEX_ROOT = CC0_ROOT / "Textures"
MOD_ROOT = CC0_ROOT / "Models"
EARTH_ROOT = CC0_ROOT / "Earth"
REPORT = ROOT / "Saved/M1Build/26_cc0_photoreal_overhaul.json"

LIB = ue.EditorAssetLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()
MAT_ED = ue.MaterialEditingLibrary
ACTORS = ue.get_editor_subsystem(ue.EditorActorSubsystem)
LEVELS = ue.get_editor_subsystem(ue.LevelEditorSubsystem)


def require(cond, msg):
    if not cond:
        raise RuntimeError(msg)


def save(asset):
    require(LIB.save_loaded_asset(asset, only_if_is_dirty=False), f"Failed to save {asset.get_path_name()}")


def V(x, y, z):
    return ue.Vector(float(x), float(y), float(z))


def R(roll, pitch, yaw):
    return ue.Rotator(roll=float(roll), pitch=float(pitch), yaw=float(yaw))


def import_tex(src_path, dest_dir, srgb=True, is_normal=False, max_size=2048, skybox=False):
    require(src_path.is_file(), f"Missing texture: {src_path}")
    LIB.make_directory(dest_dir)
    dest_asset = f"{dest_dir}/{src_path.stem}"
    task = ue.AssetImportTask()
    task.filename = str(src_path)
    task.destination_path = dest_dir
    task.destination_name = src_path.stem
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = True
    TOOLS.import_asset_tasks([task])
    tex = LIB.load_asset(dest_asset)
    require(tex is not None, f"Failed to import texture {src_path}")
    if is_normal:
        tex.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
    else:
        tex.set_editor_property("srgb", bool(srgb))
    if max_size:
        try:
            tex.set_editor_property("max_texture_size", int(max_size))
        except Exception:
            pass
    if skybox:
        tex.set_editor_property("never_stream", True)
        try:
            tex.set_editor_property("lod_group", ue.TextureGroup.TEXTUREGROUP_SKYBOX)
        except Exception:
            pass
    save(tex)
    return tex


def import_static_mesh_fbx(src_path, dest_dir):
    require(src_path.is_file(), f"Missing FBX: {src_path}")
    LIB.make_directory(dest_dir)
    ui = ue.FbxImportUI()
    ui.automated_import_should_detect_type = False
    ui.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH
    ui.import_as_skeletal = False
    ui.import_animations = False
    ui.import_materials = False
    ui.import_textures = False
    sm_opts = ui.static_mesh_import_data
    sm_opts.combine_meshes = True
    sm_opts.auto_generate_collision = False
    sm_opts.build_nanite = False
    sm_opts.normal_import_method = ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sm_opts.convert_scene = False
    sm_opts.set_editor_property("coordinate_system_policy", ue.CoordinateSystemPolicy.KEEP_XYZ_AXES)
    sm_opts.convert_scene_unit = True
    sm_opts.generate_lightmap_u_vs = False
    task = ue.AssetImportTask()
    task.filename = str(src_path)
    task.destination_path = dest_dir
    task.destination_name = src_path.stem
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = True
    task.options = ui
    TOOLS.import_asset_tasks([task])
    sm = LIB.load_asset(f"{dest_dir}/{src_path.stem}")
    require(sm is not None, f"Failed to import {src_path}")
    save(sm)
    return sm


def import_gltf_model(mod_id):
    """Imports a Poly Haven 2K glTF model via UE 5.8 Interchange (StaticMesh + PBR Materials + 2K Textures)."""
    gltf_path = MOD_ROOT / mod_id / f"{mod_id}.gltf"
    require(gltf_path.is_file(), f"Missing glTF: {gltf_path}")
    dest_dir = f"/Game/CC0/Models/{mod_id}"
    LIB.make_directory(dest_dir)

    # Reuse already-imported mesh if present (fast iterative reruns)
    existing = LIB.list_assets(dest_dir, recursive=True, include_folder=False)
    for ap in existing:
        obj = LIB.load_asset(ap)
        if isinstance(obj, ue.StaticMesh):
            return obj

    task = ue.AssetImportTask()
    task.filename = str(gltf_path)
    task.destination_path = dest_dir
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = True
    TOOLS.import_asset_tasks([task])

    # Cap imported model textures to 2048px and locate the primary StaticMesh
    found_mesh = None
    for ap in LIB.list_assets(dest_dir, recursive=True, include_folder=False):
        obj = LIB.load_asset(ap)
        if isinstance(obj, ue.Texture2D):
            try:
                obj.set_editor_property("max_texture_size", 2048)
                save(obj)
            except Exception:
                pass
        elif isinstance(obj, ue.StaticMesh) and found_mesh is None:
            found_mesh = obj
    require(found_mesh is not None, f"No StaticMesh produced from {gltf_path}")
    return found_mesh


def build_starfield_sky(star_tex):
    mat_path = "/Game/Environment/C07/Materials/M_OrbitalSky"
    require(LIB.does_asset_exist(mat_path), f"Missing {mat_path}")
    mat = LIB.load_asset(mat_path)
    MAT_ED.delete_all_material_expressions(mat)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)

    uv = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -820, 0)
    pan = MAT_ED.create_material_expression(mat, ue.MaterialExpressionPanner, -620, 0)
    pan.set_editor_property("speed_x", 0.00018)
    pan.set_editor_property("speed_y", 0.0)
    MAT_ED.connect_material_expressions(uv, "", pan, "Coordinate")

    samp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -420, 0)
    samp.set_editor_property("texture", star_tex)
    MAT_ED.connect_material_expressions(pan, "", samp, "UVs")

    gain = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant, -360, 160)
    gain.set_editor_property("r", 1.15)
    mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -180, 0)
    MAT_ED.connect_material_expressions(samp, "RGB", mul, "A")
    MAT_ED.connect_material_expressions(gain, "", mul, "B")
    MAT_ED.connect_material_property(mul, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)

    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def _make_mat_shell(mat_path, blend_mode, shading_model, two_sided=False):
    folder, name = mat_path.rsplit("/", 1)
    LIB.make_directory(folder)
    if LIB.does_asset_exist(mat_path):
        mat = LIB.load_asset(mat_path)
        MAT_ED.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, folder, ue.Material, ue.MaterialFactoryNew())
    mat.set_editor_property("blend_mode", blend_mode)
    mat.set_editor_property("shading_model", shading_model)
    mat.set_editor_property("two_sided", bool(two_sided))
    return mat


def _c1(mat, val, x, y):
    c = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant, x, y)
    c.set_editor_property("r", float(val))
    return c


def _c3(mat, rgb, x, y):
    c = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant3Vector, x, y)
    c.set_editor_property("constant", ue.LinearColor(*rgb, 1.0))
    return c


def _add_sun_ndotl(mat, sun_dir=(-0.55, 0.56, 0.62), x0=-900, y0=280):
    """Analytical world-space directional sun terminator NdotL in material graph (always crisp in space!)."""
    wn = MAT_ED.create_material_expression(mat, ue.MaterialExpressionVertexNormalWS, x0, y0)
    sd = _c3(mat, sun_dir, x0, y0 + 140)
    dot = MAT_ED.create_material_expression(mat, ue.MaterialExpressionDotProduct, x0 + 200, y0 + 40)
    MAT_ED.connect_material_expressions(wn, "", dot, "A")
    MAT_ED.connect_material_expressions(sd, "", dot, "B")
    # Soft terminator wrap: saturate(dot * 1.45 + 0.18)
    mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, x0 + 360, y0 + 40)
    MAT_ED.connect_material_expressions(dot, "", mul, "A")
    MAT_ED.connect_material_expressions(_c1(mat, 1.45, x0 + 200, y0 + 180), "", mul, "B")
    add = MAT_ED.create_material_expression(mat, ue.MaterialExpressionAdd, x0 + 500, y0 + 40)
    MAT_ED.connect_material_expressions(mul, "", add, "A")
    MAT_ED.connect_material_expressions(_c1(mat, 0.18, x0 + 360, y0 + 180), "", add, "B")
    sat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, x0 + 640, y0 + 40)
    MAT_ED.connect_material_expressions(add, "", sat, "")
    return sat


def build_nasa_earth_materials(diff_tex, cloud_tex, spec_tex):
    # 1) Earth Surface: Real NASA continents & deep cobalt ocean + Rayleigh limb scatter + sunlit terminator
    m_surf = _make_mat_shell("/Game/CC0/Earth/M_CC0_EarthSurface", ue.BlendMode.BLEND_OPAQUE, ue.MaterialShadingModel.MSM_UNLIT)
    uv = MAT_ED.create_material_expression(m_surf, ue.MaterialExpressionTextureCoordinate, -920, -180)
    pan = MAT_ED.create_material_expression(m_surf, ue.MaterialExpressionPanner, -740, -180)
    pan.set_editor_property("speed_x", 0.00055)
    pan.set_editor_property("speed_y", 0.0)
    MAT_ED.connect_material_expressions(uv, "", pan, "Coordinate")

    s_diff = MAT_ED.create_material_expression(m_surf, ue.MaterialExpressionTextureSample, -540, -240)
    s_diff.set_editor_property("texture", diff_tex)
    MAT_ED.connect_material_expressions(pan, "", s_diff, "UVs")

    # Vivid orbital cobalt lift on surface albedo
    albedo_mul = MAT_ED.create_material_expression(m_surf, ue.MaterialExpressionMultiply, -300, -240)
    MAT_ED.connect_material_expressions(s_diff, "RGB", albedo_mul, "A")
    MAT_ED.connect_material_expressions(_c3(m_surf, (0.95, 1.12, 1.38), -500, -60), "", albedo_mul, "B")

    ndotl = _add_sun_ndotl(m_surf, x0=-920, y0=160)
    lit_surf = MAT_ED.create_material_expression(m_surf, ue.MaterialExpressionMultiply, -140, -160)
    MAT_ED.connect_material_expressions(albedo_mul, "", lit_surf, "A")
    MAT_ED.connect_material_expressions(ndotl, "", lit_surf, "B")

    # Rayleigh sapphire Fresnel limb scattering right along the curved Earth horizon!
    fres = MAT_ED.create_material_expression(m_surf, ue.MaterialExpressionFresnel, -540, 420)
    fres.set_editor_property("exponent", 2.5)
    fres.set_editor_property("base_reflect_fraction", 0.02)
    fres_lit = MAT_ED.create_material_expression(m_surf, ue.MaterialExpressionMultiply, -320, 420)
    MAT_ED.connect_material_expressions(fres, "", fres_lit, "A")
    MAT_ED.connect_material_expressions(ndotl, "", fres_lit, "B")
    rayleigh = MAT_ED.create_material_expression(m_surf, ue.MaterialExpressionMultiply, -140, 420)
    MAT_ED.connect_material_expressions(fres_lit, "", rayleigh, "A")
    MAT_ED.connect_material_expressions(_c3(m_surf, (0.12, 0.56, 1.55), -320, 560), "", rayleigh, "B")

    # Add subtle deep-indigo ambient floor so nightside silhouette stays visible against pitch-black space
    total = MAT_ED.create_material_expression(m_surf, ue.MaterialExpressionAdd, 40, -40)
    MAT_ED.connect_material_expressions(lit_surf, "", total, "A")
    MAT_ED.connect_material_expressions(rayleigh, "", total, "B")
    em_gain = MAT_ED.create_material_expression(m_surf, ue.MaterialExpressionMultiply, 200, -40)
    MAT_ED.connect_material_expressions(total, "", em_gain, "A")
    MAT_ED.connect_material_expressions(_c1(m_surf, 1.65, 40, 120), "", em_gain, "B")
    MAT_ED.connect_material_property(em_gain, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
    MAT_ED.recompile_material(m_surf)
    save(m_surf)

    # 2) Earth Swirling Cyclone Clouds Layer (Translucent Unlit, slightly faster drift!)
    m_cld = _make_mat_shell("/Game/CC0/Earth/M_CC0_EarthClouds", ue.BlendMode.BLEND_TRANSLUCENT, ue.MaterialShadingModel.MSM_UNLIT)
    uvc = MAT_ED.create_material_expression(m_cld, ue.MaterialExpressionTextureCoordinate, -920, -160)
    panc = MAT_ED.create_material_expression(m_cld, ue.MaterialExpressionPanner, -740, -160)
    panc.set_editor_property("speed_x", 0.00095)
    panc.set_editor_property("speed_y", 0.0)
    MAT_ED.connect_material_expressions(uvc, "", panc, "Coordinate")
    sc = MAT_ED.create_material_expression(m_cld, ue.MaterialExpressionTextureSample, -520, -180)
    sc.set_editor_property("texture", cloud_tex)
    MAT_ED.connect_material_expressions(panc, "", sc, "UVs")

    ndotl_c = _add_sun_ndotl(m_cld, x0=-920, y0=160)
    c_em1 = MAT_ED.create_material_expression(m_cld, ue.MaterialExpressionMultiply, -180, -140)
    MAT_ED.connect_material_expressions(_c3(m_cld, (1.18, 1.24, 1.34), -420, -320), "", c_em1, "A")
    MAT_ED.connect_material_expressions(ndotl_c, "", c_em1, "B")
    MAT_ED.connect_material_property(c_em1, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)

    c_op1 = MAT_ED.create_material_expression(m_cld, ue.MaterialExpressionMultiply, -180, 140)
    MAT_ED.connect_material_expressions(sc, "A", c_op1, "A")
    MAT_ED.connect_material_expressions(_c1(m_cld, 0.92, -380, 260), "", c_op1, "B")
    c_op2 = MAT_ED.create_material_expression(m_cld, ue.MaterialExpressionMultiply, 20, 140)
    MAT_ED.connect_material_expressions(c_op1, "", c_op2, "A")
    MAT_ED.connect_material_expressions(ndotl_c, "", c_op2, "B")
    MAT_ED.connect_material_property(c_op2, "", ue.MaterialProperty.MP_OPACITY)
    MAT_ED.recompile_material(m_cld)
    save(m_cld)

    # 3) Earth Blazing Sapphire Atmosphere Rim Halo (Additive Unlit!)
    m_atm = _make_mat_shell("/Game/CC0/Earth/M_CC0_EarthAtmosphere", ue.BlendMode.BLEND_ADDITIVE, ue.MaterialShadingModel.MSM_UNLIT)
    ndotl_a = _add_sun_ndotl(m_atm, x0=-920, y0=120)
    fa = MAT_ED.create_material_expression(m_atm, ue.MaterialExpressionFresnel, -560, -140)
    fa.set_editor_property("exponent", 3.6)
    fa.set_editor_property("base_reflect_fraction", 0.0)
    a_mul1 = MAT_ED.create_material_expression(m_atm, ue.MaterialExpressionMultiply, -300, -100)
    MAT_ED.connect_material_expressions(fa, "", a_mul1, "A")
    MAT_ED.connect_material_expressions(ndotl_a, "", a_mul1, "B")
    a_col = MAT_ED.create_material_expression(m_atm, ue.MaterialExpressionMultiply, -80, -100)
    MAT_ED.connect_material_expressions(a_mul1, "", a_col, "A")
    MAT_ED.connect_material_expressions(_c3(m_atm, (0.14, 0.68, 2.20), -300, -280), "", a_col, "B")
    MAT_ED.connect_material_property(a_col, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
    MAT_ED.recompile_material(m_atm)
    save(m_atm)

    return m_surf, m_cld, m_atm


def reimport_mesh_keep_mats(fbx_path, asset_path):
    """Re-imports an upgraded FBX static mesh into an existing UE StaticMesh asset while preserving
    every assigned material slot (so placed level overrides & custom materials stay 100% intact!).
    """
    if not fbx_path.is_file() or not LIB.does_asset_exist(asset_path):
        return False
    old_sm = LIB.load_asset(asset_path)
    saved_mats = [slot.get_editor_property("material_interface") for slot in old_sm.get_editor_property("static_materials")]

    folder, name = asset_path.rsplit("/", 1)
    ui = ue.FbxImportUI()
    ui.automated_import_should_detect_type = False
    ui.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH
    ui.import_as_skeletal = False
    ui.import_animations = False
    ui.import_materials = False
    ui.import_textures = False
    sm_opts = ui.static_mesh_import_data
    sm_opts.combine_meshes = True
    sm_opts.auto_generate_collision = True
    sm_opts.build_nanite = False
    sm_opts.normal_import_method = ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sm_opts.convert_scene = False
    sm_opts.set_editor_property("coordinate_system_policy", ue.CoordinateSystemPolicy.KEEP_XYZ_AXES)
    sm_opts.convert_scene_unit = True
    sm_opts.generate_lightmap_u_vs = False

    task = ue.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = True
    task.options = ui
    TOOLS.import_asset_tasks([task])

    sm = LIB.load_asset(asset_path)
    if sm is None:
        return False
    n_slots = len(sm.get_editor_property("static_materials"))
    for idx in range(min(n_slots, len(saved_mats))):
        if saved_mats[idx] is not None:
            sm.set_material(idx, saved_mats[idx])
    save(sm)
    return True


def _conn(src, src_pin, dst, dst_pin):
    ok = MAT_ED.connect_material_expressions(src, src_pin, dst, dst_pin)
    require(ok, f"Material pin connect failed: {src.get_class().get_name()}.{src_pin} -> {dst.get_class().get_name()}.{dst_pin}")


def upgrade_diegetic_sign_mat(mat_path, sign_tex_path, fams, is_console=False, desat=0.56, patina=(0.76, 0.74, 0.68),
                              metal_val=0.66, em_strength=0.0):
    """Transforms flat digital 'PowerPoint' wall plaques & console boards into authentic industrial
    silkscreen-printed-on-weathered-steel signage using 100% verified scalar/vector pins:
    - Power(1.72) + DotProduct/Lerp Desaturation crushes bright pastel PPT fills into deep aged
      oxidized charcoal-slate & muted weathered ochre while keeping bright silkscreen typography razor-sharp!
    - Real photographed rusted/oil-stained steel (BulkheadArmor_BC/N/R/AO) physically drives surface stains,
      scratches, dents, and uneven oily specular highlights matching the surrounding bulkhead!
    - Metallic lerps from 0.66 (bare scratched metal background) -> 0.08 (matte painted white silkscreen ink).
    - Strong dark burnished perimeter grime vignette around the recessed 3D bolted cast-iron bezel.
    - ZERO flat background glow!
    """
    require(LIB.does_asset_exist(mat_path), f"Missing sign mat: {mat_path}")
    require(LIB.does_asset_exist(sign_tex_path), f"Missing sign tex: {sign_tex_path}")
    mat = LIB.load_asset(mat_path)
    sign_tex = LIB.load_asset(sign_tex_path)

    MAT_ED.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)

    uv_sign = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1380, -260)
    s_sign = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -1140, -280)
    s_sign.set_editor_property("texture", sign_tex)
    _conn(uv_sign, "", s_sign, "UVs")

    # 1. Crush mid-tone pastel PPT backgrounds into deep dark charcoal while preserving crisp text contrast!
    pow_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionPower, -920, -280)
    _conn(s_sign, "RGB", pow_n, "Base")
    _conn(_c1(mat, 1.82 if is_console else 1.68, -1120, -120), "", pow_n, "Exp")

    # Explicit DotProduct + Lerp desaturation (100% pin-safe across all UE versions)
    pow_lum = MAT_ED.create_material_expression(mat, ue.MaterialExpressionDotProduct, -740, -140)
    _conn(pow_n, "", pow_lum, "A")
    _conn(_c3(mat, (0.299, 0.587, 0.114), -940, -100), "", pow_lum, "B")

    desat_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -560, -260)
    _conn(pow_n, "", desat_n, "A")
    _conn(pow_lum, "", desat_n, "B")
    _conn(_c1(mat, desat, -740, -20), "", desat_n, "Alpha")

    pat_mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -380, -260)
    _conn(desat_n, "", pat_mul, "A")
    _conn(_c3(mat, patina, -580, -100), "", pat_mul, "B")

    # 2. Blend REAL photographed weathered/oil-stained steel (BulkheadArmor_BC) physically over the plate!
    uv_plate = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1380, 120)
    uv_plate.set_editor_property("u_tiling", 0.95)
    uv_plate.set_editor_property("v_tiling", 0.65)

    s_metal_bc = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -1120, 60)
    s_metal_bc.set_editor_property("texture", fams["BulkheadArmor"]["BC"])
    _conn(uv_plate, "", s_metal_bc, "UVs")

    # Use scalar R channel on Lerp.Alpha to map photographed rust/oil blotches -> [0.24 .. 1.20] wear mask!
    metal_wear = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -800, 60)
    _conn(_c3(mat, (0.22, 0.21, 0.19), -1020, -20), "", metal_wear, "A")
    _conn(_c3(mat, (1.22, 1.18, 1.12), -1020, 160), "", metal_wear, "B")
    _conn(s_metal_bc, "R", metal_wear, "Alpha")

    s_ao = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -1120, 280)
    s_ao.set_editor_property("texture", fams["BulkheadArmor"]["AO"])
    s_ao.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    _conn(uv_plate, "", s_ao, "UVs")

    # 3. Burnished dark perimeter grime & bezel-recess shadow vignette in UV space (kills "pasted sticker" rim!)
    uv_c = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSubtract, -1060, -540)
    _conn(uv_sign, "", uv_c, "A")
    uv_half = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant2Vector, -1240, -500)
    uv_half.set_editor_property("r", 0.5)
    uv_half.set_editor_property("g", 0.5)
    _conn(uv_half, "", uv_c, "B")
    uv_abs = MAT_ED.create_material_expression(mat, ue.MaterialExpressionAbs, -900, -540)
    _conn(uv_c, "", uv_abs, "")
    mask_u = MAT_ED.create_material_expression(mat, ue.MaterialExpressionComponentMask, -740, -580)
    mask_u.set_editor_property("r", True)
    mask_u.set_editor_property("g", False)
    _conn(uv_abs, "", mask_u, "")
    mask_v = MAT_ED.create_material_expression(mat, ue.MaterialExpressionComponentMask, -740, -480)
    mask_v.set_editor_property("r", False)
    mask_v.set_editor_property("g", True)
    _conn(uv_abs, "", mask_v, "")
    uv_max = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMax, -580, -540)
    _conn(mask_u, "", uv_max, "A")
    _conn(mask_v, "", uv_max, "B")
    vig_sub = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSubtract, -440, -540)
    _conn(uv_max, "", vig_sub, "A")
    _conn(_c1(mat, 0.28, -580, -440), "", vig_sub, "B")
    vig_m1 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -300, -540)
    _conn(vig_sub, "", vig_m1, "A")
    _conn(_c1(mat, 3.6, -440, -440), "", vig_m1, "B")
    vig_sat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, -160, -540)
    _conn(vig_m1, "", vig_sat, "")
    vig_lerp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -20, -500)
    _conn(_c1(mat, 1.0, -180, -440), "", vig_lerp, "A")
    _conn(_c1(mat, 0.24, -180, -380), "", vig_lerp, "B")
    _conn(vig_sat, "", vig_lerp, "Alpha")

    # Combine BaseColor = PatinaSign * RealMetalWear * EdgeVignette
    bc1 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -220, -240)
    _conn(pat_mul, "", bc1, "A")
    _conn(metal_wear, "", bc1, "B")
    bc2 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -60, -240)
    _conn(bc1, "", bc2, "A")
    _conn(vig_lerp, "", bc2, "B")
    require(MAT_ED.connect_material_property(bc2, "", ue.MaterialProperty.MP_BASE_COLOR), "BaseColor connect failed")
    require(MAT_ED.connect_material_property(s_ao, "R", ue.MaterialProperty.MP_AMBIENT_OCCLUSION), "AO connect failed")

    # 4. Real photographed pitted/scratched steel Normal + uneven oily Roughness + Matte-Ink-over-Metallic-Steel!
    s_norm = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -1120, 480)
    s_norm.set_editor_property("texture", fams["BulkheadArmor"]["N"])
    s_norm.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    _conn(uv_plate, "", s_norm, "UVs")
    norm_lerp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -660, 480)
    _conn(_c3(mat, (0.0, 0.0, 1.0), -880, 420), "", norm_lerp, "A")
    _conn(s_norm, "RGB", norm_lerp, "B")
    _conn(_c1(mat, 0.68, -880, 560), "", norm_lerp, "Alpha")
    require(MAT_ED.connect_material_property(norm_lerp, "", ue.MaterialProperty.MP_NORMAL), "Normal connect failed")

    s_rough = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -1120, 700)
    s_rough.set_editor_property("texture", fams["BulkheadArmor"]["R"])
    s_rough.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    _conn(uv_plate, "", s_rough, "UVs")
    r_lerp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -660, 700)
    _conn(_c1(mat, 0.24, -880, 640), "", r_lerp, "A")
    _conn(_c1(mat, 0.88, -880, 780), "", r_lerp, "B")
    _conn(s_rough, "R", r_lerp, "Alpha")
    require(MAT_ED.connect_material_property(r_lerp, "", ue.MaterialProperty.MP_ROUGHNESS), "Roughness connect failed")

    # Bare weathered steel backing is metallic (metal_val); bright silkscreen paint ink is matte non-metal (0.08)!
    orig_lum = MAT_ED.create_material_expression(mat, ue.MaterialExpressionDotProduct, -740, 260)
    _conn(s_sign, "RGB", orig_lum, "A")
    _conn(_c3(mat, (0.299, 0.587, 0.114), -940, 300), "", orig_lum, "B")
    m_lerp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -340, 560)
    _conn(_c1(mat, metal_val, -540, 520), "", m_lerp, "A")
    _conn(_c1(mat, 0.08, -540, 600), "", m_lerp, "B")
    _conn(orig_lum, "", m_lerp, "Alpha")
    require(MAT_ED.connect_material_property(m_lerp, "", ue.MaterialProperty.MP_METALLIC), "Metallic connect failed")

    # 5. Strictly NO flat background emissive (tiny text-only highlight catch ONLY if em_strength > 0)
    if em_strength > 0.001:
        l_sub = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSubtract, -560, 240)
        _conn(orig_lum, "", l_sub, "A")
        _conn(_c1(mat, 0.55, -720, 340), "", l_sub, "B")
        l_m = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -420, 240)
        _conn(l_sub, "", l_m, "A")
        _conn(_c1(mat, 2.6, -560, 340), "", l_m, "B")
        l_sat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, -280, 240)
        _conn(l_m, "", l_sat, "")
        l_pow = MAT_ED.create_material_expression(mat, ue.MaterialExpressionPower, -160, 240)
        _conn(l_sat, "", l_pow, "Base")
        _conn(_c1(mat, 2.4, -280, 340), "", l_pow, "Exp")
        em1 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -20, 120)
        _conn(bc2, "", em1, "A")
        _conn(l_pow, "", em1, "B")
        em2 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, 120, 120)
        _conn(em1, "", em2, "A")
        _conn(_c1(mat, em_strength, -20, 220), "", em2, "B")
        require(MAT_ED.connect_material_property(em2, "", ue.MaterialProperty.MP_EMISSIVE_COLOR), "Emissive connect failed")

    MAT_ED.recompile_material(mat)
    save(mat)
    return True


def upgrade_metal_pass_mat(mat_path, tex_path, fams):
    """Transforms the Old Lanyard Pass into a genuine heavy stamped/etched brushed-iron aerospace badge:
    - Turns the bright cream paper card into dark oxidized brushed steel/iron (Metallic 0.86)
    - Real photographed BulkheadArmor_BC/N/R/AO imparts heavy brushed metal streaks, scuffs, and iron patina
    - Etched dark Chinese typography, reticle emblem, and faded vermilion stamp stay 100% crisp & readable
    """
    if not LIB.does_asset_exist(mat_path) or not LIB.does_asset_exist(tex_path):
        return False
    mat = LIB.load_asset(mat_path)
    tex = LIB.load_asset(tex_path)
    MAT_ED.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)

    uv0 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1320, -240)
    s_card = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -1080, -260)
    s_card.set_editor_property("texture", tex)
    _conn(uv0, "", s_card, "UVs")

    # 1. Contrast-grade & desaturate cream card -> brushed pewter/iron metal albedo while keeping red stamp recognizable
    pow_c = MAT_ED.create_material_expression(mat, ue.MaterialExpressionPower, -880, -260)
    _conn(s_card, "RGB", pow_c, "Base")
    _conn(_c1(mat, 1.48, -1060, -120), "", pow_c, "Exp")

    lum = MAT_ED.create_material_expression(mat, ue.MaterialExpressionDotProduct, -720, -120)
    _conn(pow_c, "", lum, "A")
    _conn(_c3(mat, (0.299, 0.587, 0.114), -920, -80), "", lum, "B")

    desat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -560, -240)
    _conn(pow_c, "", desat, "A")
    _conn(lum, "", desat, "B")
    _conn(_c1(mat, 0.44, -720, 0), "", desat, "Alpha")

    steel_tint = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -380, -240)
    _conn(desat, "", steel_tint, "A")
    _conn(_c3(mat, (0.56, 0.58, 0.56), -580, -80), "", steel_tint, "B")

    # 2. Real photographed heavy brushed/oxidized iron texture (BulkheadArmor_BC + AO)
    uv_m = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1320, 140)
    uv_m.set_editor_property("u_tiling", 0.85)
    uv_m.set_editor_property("v_tiling", 1.15)
    s_mbc = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -1080, 80)
    s_mbc.set_editor_property("texture", fams["BulkheadArmor"]["BC"])
    _conn(uv_m, "", s_mbc, "UVs")

    iron_wear = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -780, 80)
    _conn(_c3(mat, (0.36, 0.35, 0.34), -980, 0), "", iron_wear, "A")
    _conn(_c3(mat, (1.18, 1.16, 1.14), -980, 180), "", iron_wear, "B")
    _conn(s_mbc, "R", iron_wear, "Alpha")

    s_ao = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -1080, 280)
    s_ao.set_editor_property("texture", fams["BulkheadArmor"]["AO"])
    s_ao.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    _conn(uv_m, "", s_ao, "UVs")

    # 3. Burnished oxidized-iron perimeter edge darkening
    uv_c = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSubtract, -1040, -520)
    _conn(uv0, "", uv_c, "A")
    uv_h = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant2Vector, -1200, -480)
    uv_h.set_editor_property("r", 0.5)
    uv_h.set_editor_property("g", 0.5)
    _conn(uv_h, "", uv_c, "B")
    uv_a = MAT_ED.create_material_expression(mat, ue.MaterialExpressionAbs, -880, -520)
    _conn(uv_c, "", uv_a, "")
    mu = MAT_ED.create_material_expression(mat, ue.MaterialExpressionComponentMask, -740, -560)
    mu.set_editor_property("r", True)
    mu.set_editor_property("g", False)
    _conn(uv_a, "", mu, "")
    mv = MAT_ED.create_material_expression(mat, ue.MaterialExpressionComponentMask, -740, -460)
    mv.set_editor_property("r", False)
    mv.set_editor_property("g", True)
    _conn(uv_a, "", mv, "")
    umax = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMax, -580, -520)
    _conn(mu, "", umax, "A")
    _conn(mv, "", umax, "B")
    vs = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSubtract, -440, -520)
    _conn(umax, "", vs, "A")
    _conn(_c1(mat, 0.30, -580, -420), "", vs, "B")
    vm = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -300, -520)
    _conn(vs, "", vm, "A")
    _conn(_c1(mat, 3.6, -440, -420), "", vm, "B")
    vsat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, -160, -520)
    _conn(vm, "", vsat, "")
    vl = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -20, -480)
    _conn(_c1(mat, 1.0, -180, -420), "", vl, "A")
    _conn(_c1(mat, 0.38, -180, -360), "", vl, "B")
    _conn(vsat, "", vl, "Alpha")

    bc1 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -220, -220)
    _conn(steel_tint, "", bc1, "A")
    _conn(iron_wear, "", bc1, "B")
    bc2 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -60, -220)
    _conn(bc1, "", bc2, "A")
    _conn(vl, "", bc2, "B")
    require(MAT_ED.connect_material_property(bc2, "", ue.MaterialProperty.MP_BASE_COLOR), "MetalPass BaseColor failed")
    require(MAT_ED.connect_material_property(s_ao, "R", ue.MaterialProperty.MP_AMBIENT_OCCLUSION), "MetalPass AO failed")

    # 4. Heavy brushed/pitted iron Normal + uneven steel Roughness + High Metallic (0.86 on brushed metal, 0.30 on dark etched ink!)
    s_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -1080, 480)
    s_n.set_editor_property("texture", fams["BulkheadArmor"]["N"])
    s_n.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    _conn(uv_m, "", s_n, "UVs")
    nl = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -640, 480)
    _conn(_c3(mat, (0.0, 0.0, 1.0), -860, 420), "", nl, "A")
    _conn(s_n, "RGB", nl, "B")
    _conn(_c1(mat, 0.60, -860, 560), "", nl, "Alpha")
    require(MAT_ED.connect_material_property(nl, "", ue.MaterialProperty.MP_NORMAL), "MetalPass Normal failed")

    s_r = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -1080, 700)
    s_r.set_editor_property("texture", fams["BulkheadArmor"]["R"])
    s_r.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    _conn(uv_m, "", s_r, "UVs")
    rl = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -640, 700)
    _conn(_c1(mat, 0.22, -860, 640), "", rl, "A")
    _conn(_c1(mat, 0.72, -860, 780), "", rl, "B")
    _conn(s_r, "R", rl, "Alpha")
    require(MAT_ED.connect_material_property(rl, "", ue.MaterialProperty.MP_ROUGHNESS), "MetalPass Roughness failed")

    # Light plate areas = real solid brushed steel (Metallic 0.86); dark etched lettering = matte oxide (0.28)
    orig_lum = MAT_ED.create_material_expression(mat, ue.MaterialExpressionDotProduct, -740, 280)
    _conn(s_card, "RGB", orig_lum, "A")
    _conn(_c3(mat, (0.299, 0.587, 0.114), -940, 320), "", orig_lum, "B")
    ml = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -340, 580)
    _conn(_c1(mat, 0.28, -540, 540), "", ml, "A")
    _conn(_c1(mat, 0.86, -540, 620), "", ml, "B")
    _conn(orig_lum, "", ml, "Alpha")
    require(MAT_ED.connect_material_property(ml, "", ue.MaterialProperty.MP_METALLIC), "MetalPass Metallic failed")

    MAT_ED.recompile_material(mat)
    save(mat)
    return True


def upgrade_handheld_card_mat(mat_path, tex_path, fams, is_laminated=True,
                              tint=(0.88, 0.83, 0.72), wear_min=0.68, edge_dark=0.52):
    """Upgrades close-up 3D handheld inspected props (Old Pass laminated PVC, Medical Chart, Roster, Manifest)
    with aged yellowing patina, thumb-rubbed edge grime, real photographed micro-scratches, and glossy/scuffed
    laminated PVC specular breakup (while keeping every small printed character 100% crisp!).
    """
    if not LIB.does_asset_exist(mat_path) or not LIB.does_asset_exist(tex_path):
        return False
    mat = LIB.load_asset(mat_path)
    tex = LIB.load_asset(tex_path)
    MAT_ED.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)

    uv0 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1260, -240)
    s_card = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -1020, -260)
    s_card.set_editor_property("texture", tex)
    _conn(uv0, "", s_card, "UVs")

    # Slight warm age tint & subtle desaturation
    lum = MAT_ED.create_material_expression(mat, ue.MaterialExpressionDotProduct, -780, -120)
    _conn(s_card, "RGB", lum, "A")
    _conn(_c3(mat, (0.299, 0.587, 0.114), -980, -80), "", lum, "B")
    desat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -600, -240)
    _conn(s_card, "RGB", desat, "A")
    _conn(lum, "", desat, "B")
    _conn(_c1(mat, 0.22, -780, 0), "", desat, "Alpha")

    pat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -420, -240)
    _conn(desat, "", pat, "A")
    _conn(_c3(mat, tint, -600, -80), "", pat, "B")

    # Real photographed scuff & stain patina across card surface
    uv_w = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1260, 140)
    uv_w.set_editor_property("u_tiling", 1.1)
    uv_w.set_editor_property("v_tiling", 1.4)
    s_stain = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -1020, 100)
    s_stain.set_editor_property("texture", fams["BulkheadArmor"]["BC"])
    _conn(uv_w, "", s_stain, "UVs")
    wear_l = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -720, 100)
    _conn(_c3(mat, (wear_min, wear_min * 0.96, wear_min * 0.90), -940, 20), "", wear_l, "A")
    _conn(_c3(mat, (1.04, 1.03, 1.01), -940, 200), "", wear_l, "B")
    _conn(s_stain, "R", wear_l, "Alpha")

    # Thumb-rubbed worn perimeter grime vignette
    uv_c = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSubtract, -1040, -520)
    _conn(uv0, "", uv_c, "A")
    uv_h = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant2Vector, -1200, -480)
    uv_h.set_editor_property("r", 0.5)
    uv_h.set_editor_property("g", 0.5)
    _conn(uv_h, "", uv_c, "B")
    uv_a = MAT_ED.create_material_expression(mat, ue.MaterialExpressionAbs, -880, -520)
    _conn(uv_c, "", uv_a, "")
    mu = MAT_ED.create_material_expression(mat, ue.MaterialExpressionComponentMask, -740, -560)
    mu.set_editor_property("r", True)
    mu.set_editor_property("g", False)
    _conn(uv_a, "", mu, "")
    mv = MAT_ED.create_material_expression(mat, ue.MaterialExpressionComponentMask, -740, -460)
    mv.set_editor_property("r", False)
    mv.set_editor_property("g", True)
    _conn(uv_a, "", mv, "")
    umax = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMax, -580, -520)
    _conn(mu, "", umax, "A")
    _conn(mv, "", umax, "B")
    vs = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSubtract, -440, -520)
    _conn(umax, "", vs, "A")
    _conn(_c1(mat, 0.32, -580, -420), "", vs, "B")
    vm = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -300, -520)
    _conn(vs, "", vm, "A")
    _conn(_c1(mat, 3.6, -440, -420), "", vm, "B")
    vsat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, -160, -520)
    _conn(vm, "", vsat, "")
    vl = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -20, -480)
    _conn(_c1(mat, 1.0, -180, -420), "", vl, "A")
    _conn(_c1(mat, edge_dark, -180, -360), "", vl, "B")
    _conn(vsat, "", vl, "Alpha")

    bc1 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -240, -220)
    _conn(pat, "", bc1, "A")
    _conn(wear_l, "", bc1, "B")
    bc2 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -80, -220)
    _conn(bc1, "", bc2, "A")
    _conn(vl, "", bc2, "B")
    require(MAT_ED.connect_material_property(bc2, "", ue.MaterialProperty.MP_BASE_COLOR), "Card BaseColor failed")

    # Micro-scratched plastic laminate / tactile paper Normal + variable fingerprint/scuff Roughness!
    s_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -1020, 360)
    s_n.set_editor_property("texture", fams["ConsoleAlloy" if is_laminated else "NurseryFabric"]["N"])
    s_n.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    _conn(uv_w, "", s_n, "UVs")
    nl = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -620, 360)
    _conn(_c3(mat, (0.0, 0.0, 1.0), -840, 300), "", nl, "A")
    _conn(s_n, "RGB", nl, "B")
    _conn(_c1(mat, 0.34 if is_laminated else 0.24, -840, 440), "", nl, "Alpha")
    require(MAT_ED.connect_material_property(nl, "", ue.MaterialProperty.MP_NORMAL), "Card Normal failed")

    s_r = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -1020, 580)
    s_r.set_editor_property("texture", fams["ConsoleAlloy"]["R"])
    s_r.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    _conn(uv_w, "", s_r, "UVs")
    rl = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -620, 580)
    _conn(_c1(mat, 0.12 if is_laminated else 0.56, -840, 520), "", rl, "A")
    _conn(_c1(mat, 0.54 if is_laminated else 0.88, -840, 660), "", rl, "B")
    _conn(s_r, "R", rl, "Alpha")
    require(MAT_ED.connect_material_property(rl, "", ue.MaterialProperty.MP_ROUGHNESS), "Card Roughness failed")

    require(MAT_ED.connect_material_property(_c1(mat, 0.08 if is_laminated else 0.0, -340, 500), "", ue.MaterialProperty.MP_METALLIC), "Card Metallic failed")
    MAT_ED.recompile_material(mat)
    save(mat)
    return True


def mute_console_holo_mat(mat_path):
    """Tones down bright cyan console glass strips so grazing RectLights never blow out white in Antenna 270."""
    if not LIB.does_asset_exist(mat_path):
        return False
    mat = LIB.load_asset(mat_path)
    MAT_ED.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)
    MAT_ED.connect_material_property(_c3(mat, (0.02, 0.08, 0.11), -320, -180), "", ue.MaterialProperty.MP_BASE_COLOR)
    MAT_ED.connect_material_property(_c3(mat, (0.014, 0.075, 0.095), -320, -40), "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
    MAT_ED.connect_material_property(_c1(mat, 0.08, -260, 100), "", ue.MaterialProperty.MP_METALLIC)
    MAT_ED.connect_material_property(_c1(mat, 0.44, -260, 180), "", ue.MaterialProperty.MP_ROUGHNESS)
    MAT_ED.recompile_material(mat)
    save(mat)
    return True


def weather_hazard_mat(mat_path, fams, tint=(0.68, 0.62, 0.50), uv_tile=1.6):
    """Layers photographed oil-grime & pitted steel weathering over diagonal hazard stripes so canisters blend in."""
    if not LIB.does_asset_exist(mat_path):
        return False
    haz_bc = LIB.load_asset("/Game/CinemaPBR/Textures/T_PBR_HazardStripe_BC")
    if haz_bc is None:
        return False
    mat = LIB.load_asset(mat_path)
    MAT_ED.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)

    uv_h = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1100, -240)
    uv_h.set_editor_property("u_tiling", float(uv_tile))
    uv_h.set_editor_property("v_tiling", float(uv_tile))
    s_haz = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -860, -260)
    s_haz.set_editor_property("texture", haz_bc)
    _conn(uv_h, "", s_haz, "UVs")

    # Contrast-deepen & tone down fresh bright yellow
    p_h = MAT_ED.create_material_expression(mat, ue.MaterialExpressionPower, -640, -260)
    _conn(s_haz, "RGB", p_h, "Base")
    _conn(_c1(mat, 1.45, -820, -120), "", p_h, "Exp")

    t_h = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -440, -260)
    _conn(p_h, "", t_h, "A")
    _conn(_c3(mat, tint, -620, -100), "", t_h, "B")

    # Photographed grime & steel scratches
    uv_m = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1100, 120)
    uv_m.set_editor_property("u_tiling", 1.8)
    uv_m.set_editor_property("v_tiling", 1.8)
    s_mbc = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -860, 80)
    s_mbc.set_editor_property("texture", fams["BulkheadArmor"]["BC"])
    _conn(uv_m, "", s_mbc, "UVs")

    grime = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -580, 80)
    _conn(_c3(mat, (0.28, 0.26, 0.24), -780, 0), "", grime, "A")
    _conn(_c3(mat, (1.12, 1.08, 1.02), -780, 160), "", grime, "B")
    _conn(s_mbc, "R", grime, "Alpha")

    bc = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -220, -200)
    _conn(t_h, "", bc, "A")
    _conn(grime, "", bc, "B")
    require(MAT_ED.connect_material_property(bc, "", ue.MaterialProperty.MP_BASE_COLOR), "Hazard BC failed")

    s_ao = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -860, 280)
    s_ao.set_editor_property("texture", fams["BulkheadArmor"]["AO"])
    s_ao.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    _conn(uv_m, "", s_ao, "UVs")
    require(MAT_ED.connect_material_property(s_ao, "R", ue.MaterialProperty.MP_AMBIENT_OCCLUSION), "Hazard AO failed")

    s_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -860, 480)
    s_n.set_editor_property("texture", fams["BulkheadArmor"]["N"])
    s_n.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    _conn(uv_m, "", s_n, "UVs")
    require(MAT_ED.connect_material_property(s_n, "RGB", ue.MaterialProperty.MP_NORMAL), "Hazard N failed")

    s_r = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -860, 680)
    s_r.set_editor_property("texture", fams["BulkheadArmor"]["R"])
    s_r.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    _conn(uv_m, "", s_r, "UVs")
    rl = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -520, 680)
    _conn(_c1(mat, 0.34, -720, 620), "", rl, "A")
    _conn(_c1(mat, 0.86, -720, 740), "", rl, "B")
    _conn(s_r, "R", rl, "Alpha")
    require(MAT_ED.connect_material_property(rl, "", ue.MaterialProperty.MP_ROUGHNESS), "Hazard R failed")
    require(MAT_ED.connect_material_property(_c1(mat, 0.36, -320, 500), "", ue.MaterialProperty.MP_METALLIC), "Hazard M failed")

    MAT_ED.recompile_material(mat)
    save(mat)
    return True


def make_gauge_dial_mat():
    """Creates weathered warm ivory analog pressure-gauge dial material for 3D boiler kits."""
    mat = _make_mat_shell("/Game/CC0/Models/M_CC0_GaugeDial", ue.BlendMode.BLEND_OPAQUE, ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    MAT_ED.connect_material_property(_c3(mat, (0.72, 0.66, 0.54), -320, -140), "", ue.MaterialProperty.MP_BASE_COLOR)
    MAT_ED.connect_material_property(_c1(mat, 0.04, -260, 40), "", ue.MaterialProperty.MP_METALLIC)
    MAT_ED.connect_material_property(_c1(mat, 0.58, -260, 140), "", ue.MaterialProperty.MP_ROUGHNESS)
    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def import_boiler_kit_mesh(fbx_name, slot_mats):
    sm = import_static_mesh_fbx(MOD_ROOT / fbx_name, "/Game/CC0/Models")
    for idx, slot in enumerate(sm.get_editor_property("static_materials")):
        sname = "".join(ch for ch in str(slot.get_editor_property("material_slot_name")).lower() if ch.isalnum())
        iname = "".join(ch for ch in str(slot.get_editor_property("imported_material_slot_name")).lower() if ch.isalnum())
        chosen = None
        for key, mobj in slot_mats.items():
            if key in sname or key in iname:
                chosen = mobj
                break
        if chosen is not None:
            sm.set_material(idx, chosen)
    save(sm)
    return sm


def refine_orbital_dust_mat():
    """Turns oversized fuzzy grey dust orbs into microscopic motes that fade out smoothly near the camera lens."""
    mat_path = "/Game/V20/VFX/M_VFX_OrbitalDust"
    tex_path = "/Game/V20/VFX/T_VFX_DustMote"
    if not LIB.does_asset_exist(mat_path) or not LIB.does_asset_exist(tex_path):
        return False
    mat = LIB.load_asset(mat_path)
    tex = LIB.load_asset(tex_path)
    MAT_ED.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    try:
        mat.set_editor_property("used_with_niagara_sprites", True)
    except Exception:
        pass

    s = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -780, 0)
    s.set_editor_property("texture", tex)

    # Sharpen soft circle into tiny crisp pinpoint mote (Power 5.0!)
    p = MAT_ED.create_material_expression(mat, ue.MaterialExpressionPower, -540, 0)
    _conn(s, "R", p, "Base")
    _conn(_c1(mat, 5.0, -720, 140), "", p, "Exp")

    # Warm-neutral faint pinpoint emissive
    em = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -240, -140)
    _conn(_c3(mat, (0.72, 0.80, 0.86), -520, -180), "", em, "A")
    _conn(p, "", em, "B")
    MAT_ED.connect_material_property(em, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)

    # CameraDepthFade (zero big orbs right in front of the camera lens!) * subtle 0.22 opacity
    op1 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -320, 80)
    _conn(p, "", op1, "A")
    _conn(_c1(mat, 0.22, -520, 200), "", op1, "B")

    # PixelDepth -> Saturate((PixelDepth - 140) / 180) cleanly fades any near-camera sprite to 0!
    pd = MAT_ED.create_material_expression(mat, ue.MaterialExpressionPixelDepth, -780, 320)
    sub = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSubtract, -580, 320)
    _conn(pd, "", sub, "A")
    _conn(_c1(mat, 140.0, -760, 420), "", sub, "B")
    div = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -420, 320)
    _conn(sub, "", div, "A")
    _conn(_c1(mat, 1.0 / 180.0, -580, 420), "", div, "B")
    sat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, -260, 320)
    _conn(div, "", sat, "")

    op2 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -80, 140)
    _conn(op1, "", op2, "A")
    _conn(sat, "", op2, "B")
    MAT_ED.connect_material_property(op2, "", ue.MaterialProperty.MP_OPACITY)

    MAT_ED.recompile_material(mat)
    save(mat)
    return True


def build_cc0_pbr_mat(mat_path, fam_dict, tint=(1.0, 1.0, 1.0), uv_tile=1.4, rough_scale=1.0, metal_const=None, rough_min=None):
    """Rebuilds an existing material with real photographed 2K Poly Haven PBR (Diffuse+Normal+Rough+AO+Metal)."""
    if not LIB.does_asset_exist(mat_path):
        return False
    mat = LIB.load_asset(mat_path)
    MAT_ED.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)

    uv = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -920, 0)
    uv.set_editor_property("u_tiling", float(uv_tile))
    uv.set_editor_property("v_tiling", float(uv_tile))

    def samp(tex, x, y, stype=None):
        s = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, x, y)
        s.set_editor_property("texture", tex)
        if stype is not None:
            s.set_editor_property("sampler_type", stype)
        MAT_ED.connect_material_expressions(uv, "", s, "UVs")
        return s

    bc_t = fam_dict.get("BC")
    ao_t = fam_dict.get("AO")
    n_t = fam_dict.get("N")
    r_t = fam_dict.get("R")
    m_t = fam_dict.get("M")

    if bc_t is not None:
        sbc = samp(bc_t, -620, -260)
        mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -320, -260)
        MAT_ED.connect_material_expressions(sbc, "RGB", mul, "A")
        MAT_ED.connect_material_expressions(_c3(mat, tint, -560, -120), "", mul, "B")
        if ao_t is not None:
            sao = samp(ao_t, -620, -440, ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
            # Multiply subtle AO into BaseColor too for rich photographed grime crevices!
            ao_lerp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -380, -440)
            MAT_ED.connect_material_expressions(_c1(mat, 0.55, -560, -520), "", ao_lerp, "A")
            MAT_ED.connect_material_expressions(_c1(mat, 1.0, -560, -460), "", ao_lerp, "B")
            MAT_ED.connect_material_expressions(sao, "R", ao_lerp, "Alpha")
            bc_ao = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -140, -280)
            MAT_ED.connect_material_expressions(mul, "", bc_ao, "A")
            MAT_ED.connect_material_expressions(ao_lerp, "", bc_ao, "B")
            MAT_ED.connect_material_property(bc_ao, "", ue.MaterialProperty.MP_BASE_COLOR)
            MAT_ED.connect_material_property(sao, "R", ue.MaterialProperty.MP_AMBIENT_OCCLUSION)
        else:
            MAT_ED.connect_material_property(mul, "", ue.MaterialProperty.MP_BASE_COLOR)
    else:
        MAT_ED.connect_material_property(_c3(mat, tint, -260, -220), "", ue.MaterialProperty.MP_BASE_COLOR)

    if n_t is not None:
        sn = samp(n_t, -620, 260, ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        MAT_ED.connect_material_property(sn, "RGB", ue.MaterialProperty.MP_NORMAL)

    if r_t is not None:
        sr = samp(r_t, -620, 80, ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        if rough_min is not None:
            rl = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -220, 80)
            MAT_ED.connect_material_expressions(_c1(mat, rough_min, -460, 40), "", rl, "A")
            MAT_ED.connect_material_expressions(_c1(mat, 0.96, -460, 140), "", rl, "B")
            MAT_ED.connect_material_expressions(sr, "R", rl, "Alpha")
            MAT_ED.connect_material_property(rl, "", ue.MaterialProperty.MP_ROUGHNESS)
        else:
            mulr = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -320, 80)
            MAT_ED.connect_material_expressions(sr, "R", mulr, "A")
            MAT_ED.connect_material_expressions(_c1(mat, rough_scale, -520, 160), "", mulr, "B")
            satr = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, -140, 80)
            MAT_ED.connect_material_expressions(mulr, "", satr, "")
            MAT_ED.connect_material_property(satr, "", ue.MaterialProperty.MP_ROUGHNESS)
    else:
        MAT_ED.connect_material_property(_c1(mat, max(rough_min or 0.0, 0.50 * rough_scale), -260, 80), "", ue.MaterialProperty.MP_ROUGHNESS)

    if metal_const is not None:
        MAT_ED.connect_material_property(_c1(mat, metal_const, -260, -60), "", ue.MaterialProperty.MP_METALLIC)
    elif m_t is not None:
        sm = samp(m_t, -620, -60, ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        MAT_ED.connect_material_property(sm, "R", ue.MaterialProperty.MP_METALLIC)
    else:
        MAT_ED.connect_material_property(_c1(mat, 0.65, -260, -60), "", ue.MaterialProperty.MP_METALLIC)

    MAT_ED.recompile_material(mat)
    save(mat)
    return True


def spawn_earth_triplet(earth_mesh, m_surf, m_cld, m_atm, center, radius_scale, rot_deg):
    created = []
    for suffix, mat, r_mult in [
        ("Surface", m_surf, 1.000),
        ("Clouds", m_cld, 1.016),
        ("Atmosphere", m_atm, 1.058),
    ]:
        a = ACTORS.spawn_actor_from_class(ue.StaticMeshActor, V(*center), R(*rot_deg))
        a.set_actor_label(f"CC0_Earth_{suffix}")
        smc = a.static_mesh_component
        smc.set_mobility(ue.ComponentMobility.STATIC)
        smc.set_static_mesh(earth_mesh)
        sc = float(radius_scale) * r_mult
        smc.set_world_scale3d(V(sc, sc, sc))
        smc.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        smc.set_cast_shadow(False)
        smc.set_material(0, mat)
        created.append(a.get_actor_label())
    return created


def spawn_cc0_prop(mesh, label, loc, rot=(0, 0, 0), scale=1.0, align_bottom=True, mat_override=None):
    """Spawns a Poly Haven CC0 3D StaticMesh cleanly aligned to its bounding-box bottom Z with NO_COLLISION."""
    sc = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
    z_adj = 0.0
    if align_bottom:
        try:
            bb = mesh.get_bounding_box()
            z_adj = -float(bb.min.z) * float(sc[2])
        except Exception:
            pass
    a = ACTORS.spawn_actor_from_class(ue.StaticMeshActor, V(loc[0], loc[1], loc[2] + z_adj), R(*rot))
    a.set_actor_label(f"CC0_Prop_{label}")
    smc = a.static_mesh_component
    smc.set_mobility(ue.ComponentMobility.STATIC)
    smc.set_static_mesh(mesh)
    smc.set_world_scale3d(V(*sc))
    smc.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
    smc.set_cast_shadow(True)
    if mat_override is not None:
        for idx in range(len(mesh.get_editor_property("static_materials"))):
            smc.set_material(idx, mat_override)
    return a.get_actor_label()


def spawn_cinema_spot(label, loc, aim, color, lumens, outer_cone=44.0, vol_scatter=2.8, radius=950.0, shadows=True):
    rot = ue.MathLibrary.find_look_at_rotation(V(*loc), V(*aim))
    a = ACTORS.spawn_actor_from_class(ue.SpotLight, V(*loc), rot)
    a.set_actor_label(f"CC0_Spot_{label}")
    sl = a.get_component_by_class(ue.SpotLightComponent)
    sl.set_mobility(ue.ComponentMobility.MOVABLE)
    sl.set_light_color(ue.LinearColor(*color, 1.0))
    sl.set_intensity_units(ue.LightUnits.LUMENS)
    sl.set_intensity(float(lumens))
    sl.set_inner_cone_angle(float(outer_cone) * 0.45)
    sl.set_outer_cone_angle(float(outer_cone))
    sl.set_attenuation_radius(float(radius))
    sl.set_volumetric_scattering_intensity(float(vol_scatter))
    sl.set_cast_shadows(bool(shadows))
    return a.get_actor_label()


def spawn_cinema_rect(label, loc, aim, color, lumens, width=420.0, height=180.0, radius=1400.0, vol_scatter=1.8, spec_scale=1.0):
    rot = ue.MathLibrary.find_look_at_rotation(V(*loc), V(*aim))
    a = ACTORS.spawn_actor_from_class(ue.RectLight, V(*loc), rot)
    a.set_actor_label(f"CC0_Rect_{label}")
    rl = a.get_component_by_class(ue.RectLightComponent)
    rl.set_mobility(ue.ComponentMobility.MOVABLE)
    rl.set_light_color(ue.LinearColor(*color, 1.0))
    rl.set_intensity_units(ue.LightUnits.LUMENS)
    rl.set_intensity(float(lumens))
    rl.set_source_width(float(width))
    rl.set_source_height(float(height))
    rl.set_attenuation_radius(float(radius))
    rl.set_volumetric_scattering_intensity(float(vol_scatter))
    rl.set_cast_shadows(False)
    try:
        rl.set_editor_property("specular_scale", float(spec_scale))
    except Exception:
        pass
    return a.get_actor_label()


def build():
    # 1. Import 4K Deep Starfield + NASA Satellite Earth Maps + Smooth 96x48 Earth Sphere
    star_tex = import_tex(EARTH_ROOT / "T_CC0_DeepStarfield4K.png", "/Game/CC0/Earth", srgb=True, max_size=4096, skybox=True)
    build_starfield_sky(star_tex)

    e_diff = import_tex(EARTH_ROOT / "T_NASA_Earth_Diffuse.jpg", "/Game/CC0/Earth", srgb=True, max_size=2048)
    e_cld = import_tex(EARTH_ROOT / "T_NASA_Earth_Clouds.png", "/Game/CC0/Earth", srgb=True, max_size=2048)
    e_spec = import_tex(EARTH_ROOT / "T_NASA_Earth_Specular.jpg", "/Game/CC0/Earth", srgb=False, max_size=2048)
    earth_mesh = import_static_mesh_fbx(EARTH_ROOT / "SM_CC0_EarthSphere.fbx", "/Game/CC0/Earth")
    m_surf, m_cld, m_atm = build_nasa_earth_materials(e_diff, e_cld, e_spec)

    # 2. Import ALL 7 Real Photographed 2K Poly Haven PBR Texture Families
    fams = {}
    for fam in ("BulkheadArmor", "DeckGrating", "ConsoleAlloy", "PipeThermal", "VentCorrugated", "NurseryWood", "NurseryFabric"):
        fdir = TEX_ROOT / fam
        d = {}
        for ch, srgb, isnorm in [("BC", True, False), ("N", False, True), ("R", False, False), ("AO", False, False), ("M", False, False)]:
            matches = list(fdir.glob(f"T_CC0_{fam}_{ch}.*"))
            if matches:
                d[ch] = import_tex(matches[0], f"/Game/CC0/Textures/{fam}", srgb=srgb, is_normal=isnorm, max_size=2048)
        fams[fam] = d

    # 3. Overhaul ALL 38+ procedural architecture, deck, tank, console, and V20 materials with REAL photographed PBR!
    mat_specs = [
        # Act 1
        ("/Game/Act1/Materials/M_Act1Deck", "DeckGrating", (0.58, 0.64, 0.70), 2.4, 0.86, 0.78),
        ("/Game/Act1/Materials/M_Act1Bulkhead", "BulkheadArmor", (0.48, 0.55, 0.60), 1.7, 0.92, None),
        ("/Game/Act1/Materials/M_QuartersWall", "NurseryWood", (0.98, 0.86, 0.72), 1.6, 0.96, 0.02),
        ("/Game/Act1/Materials/M_Act1Console", "ConsoleAlloy", (0.20, 0.25, 0.29), 1.8, 1.0, 0.22, 0.74),
        ("/Game/Act1/Materials/M_Act1Steel", "ConsoleAlloy", (0.26, 0.31, 0.36), 1.8, 1.0, 0.30, 0.70),
        # M3 Medical Lower (Kills bright grey tiled plinths & shiny plastic cylinders!)
        ("/Game/M3/Materials/M_PumpDeck", "DeckGrating", (0.52, 0.60, 0.66), 2.4, 0.78, 0.82),
        ("/Game/M3/Materials/M_PumpBulkhead", "BulkheadArmor", (0.44, 0.50, 0.56), 1.8, 0.90, None),
        ("/Game/M3/Materials/M_M3Steel", "ConsoleAlloy", (0.30, 0.36, 0.42), 2.0, 0.92, 0.72),
        ("/Game/M3/Materials/M_WinchSteel", "ConsoleAlloy", (0.46, 0.52, 0.58), 2.0, 0.86, 0.82),
        ("/Game/M3/Materials/M_PipeBlue", "BulkheadArmor", (0.14, 0.25, 0.30), 1.6, 0.88, 0.78),
        ("/Game/M3/Materials/M_PipeAmber", "BulkheadArmor", (0.34, 0.20, 0.12), 1.6, 0.90, 0.78),
        ("/Game/M3/Materials/M_GardenFloor", "NurseryWood", (0.94, 0.82, 0.68), 1.8, 0.92, 0.02),
        ("/Game/M3/Materials/M_NurseryWood", "NurseryWood", (0.96, 0.80, 0.62), 2.0, 0.90, 0.02),
        ("/Game/M3/Materials/M_GardenWall", "NurseryWood", (1.04, 0.90, 0.74), 1.6, 0.96, 0.02),
        ("/Game/M3/Materials/M_CradleDeck", "DeckGrating", (0.56, 0.62, 0.70), 2.4, 0.84, 0.80),
        ("/Game/M3/Materials/M_PodHull", "BulkheadArmor", (0.78, 0.80, 0.82), 1.6, 0.78, None),
        ("/Game/M3/Materials/M_PodOrange", "ConsoleAlloy", (1.28, 0.54, 0.20), 1.8, 0.82, 0.45),
        # M4 Relay Upper (Kills blinding white foreground console & tiled walls in Antenna 270°!)
        ("/Game/M4/Materials/M_LiftDeck", "DeckGrating", (0.54, 0.58, 0.62), 2.4, 0.84, 0.80),
        ("/Game/M4/Materials/M_LiftBulkhead", "BulkheadArmor", (0.48, 0.52, 0.56), 1.8, 0.90, None),
        ("/Game/M4/Materials/M_M4Steel", "ConsoleAlloy", (0.14, 0.17, 0.21), 2.0, 1.0, 0.18, 0.80),
        ("/Game/M4/Materials/M_PlatSteel", "DeckGrating", (0.64, 0.68, 0.72), 2.2, 0.86, 0.82),
        ("/Game/M4/Materials/M_ArchiveFloor", "NurseryWood", (0.62, 0.52, 0.42), 2.0, 0.88, 0.04),
        ("/Game/M4/Materials/M_ArchiveWall", "BulkheadArmor", (0.56, 0.54, 0.50), 1.8, 0.94, None),
        ("/Game/M4/Materials/M_TapeRackDark", "ConsoleAlloy", (0.26, 0.30, 0.34), 2.0, 0.88, 0.78),
        ("/Game/M4/Materials/M_DeckChassis", "ConsoleAlloy", (0.34, 0.40, 0.46), 2.0, 0.84, 0.82),
        ("/Game/M4/Materials/M_AntennaDeck", "DeckGrating", (0.46, 0.54, 0.64), 2.4, 0.76, 0.82),
        ("/Game/M4/Materials/M_DishWhite", "BulkheadArmor", (0.72, 0.78, 0.84), 1.8, 0.76, None),
        ("/Game/M4/Materials/M_DishFrame", "ConsoleAlloy", (0.32, 0.38, 0.44), 2.0, 0.82, 0.84),
        # V20 Spaces & Props
        ("/Game/V20/Materials/M_V20_VentWall", "VentCorrugated", (0.34, 0.38, 0.42), 1.6, 0.90, None),
        ("/Game/V20/Materials/M_V20_VentRib", "BulkheadArmor", (0.44, 0.50, 0.54), 1.8, 0.84, None),
        ("/Game/V20/Materials/M_V20_VentGrate", "DeckGrating", (0.42, 0.48, 0.52), 2.6, 0.82, 0.82),
        ("/Game/V20/Materials/M_V20_ValveRed", "ConsoleAlloy", (1.65, 0.15, 0.11), 2.0, 0.66, 0.55),
        ("/Game/V20/Materials/M_V20_Brass", "ConsoleAlloy", (1.42, 1.04, 0.36), 2.2, 0.52, 0.90),
        ("/Game/V20/Materials/M_V20_DarkSteel", "ConsoleAlloy", (0.28, 0.34, 0.40), 1.8, 0.86, 0.80),
        ("/Game/V20/Materials/M_V20_PipeRust", "PipeThermal", (0.86, 0.50, 0.30), 2.0, 0.92, 0.65),
        ("/Game/V20/Materials/M_V20_ConsoleBody", "ConsoleAlloy", (0.12, 0.15, 0.19), 2.0, 1.0, 0.16, 0.82),
        ("/Game/V20/Materials/M_V20_ConsoleTrim", "BulkheadArmor", (0.16, 0.19, 0.23), 2.2, 1.0, 0.20, 0.78),
        # All Bulkhead Airlock Doors across ALL 4 Maps (kills flat untextured grey doors!)
        ("/Game/Props/M15/Materials/M_DoorFrame", "BulkheadArmor", (0.26, 0.30, 0.34), 1.8, 0.88, 0.76),
        ("/Game/Props/M15/Materials/M_DoorLeaf", "BulkheadArmor", (0.38, 0.43, 0.46), 1.5, 0.90, 0.68),
        ("/Game/Props/M15/Materials/M_DoorHardware", "ConsoleAlloy", (0.56, 0.60, 0.64), 2.0, 0.72, 0.86),
        # Outer Radar Dish & Chao Xun Spacecraft Hull (eliminate procedural CAD tiles!)
        ("/Game/CinemaPBR/PropMaterials/M_PropDishWhite", "BulkheadArmor", (0.72, 0.76, 0.80), 1.6, 0.84, 0.34),
        ("/Game/CinemaPBR/PropMaterials/M_PropChassis", "ConsoleAlloy", (0.26, 0.32, 0.38), 1.8, 0.90, 0.76),
        ("/Game/CinemaPBR/PropMaterials/M_PropDark", "BulkheadArmor", (0.18, 0.22, 0.26), 1.8, 0.92, 0.74),
        ("/Game/CinemaPBR/Materials/M_ShipHullCeramic", "BulkheadArmor", (0.78, 0.81, 0.84), 1.8, 0.80, 0.32),
        ("/Game/CinemaPBR/Materials/M_ShipAlloy", "ConsoleAlloy", (0.56, 0.62, 0.68), 1.8, 0.78, 0.80),
        ("/Game/CinemaPBR/Materials/M_ShipDarkSteel", "BulkheadArmor", (0.20, 0.24, 0.28), 2.0, 0.88, 0.76),
        ("/Game/V20/Materials/M_V20_HazardAmber", "ConsoleAlloy", (1.35, 0.74, 0.14), 2.0, 0.76, 0.42),
        ("/Game/V20/Materials/M_V20_PlaqueFrame", "BulkheadArmor", (0.24, 0.28, 0.32), 2.2, 0.78, 0.84),
        # All Panel Outer Bolted Steel Bezels -> dark weathered cast-iron BulkheadArmor!
        ("/Game/Act1/Materials/M_EvacBoardEdge", "BulkheadArmor", (0.24, 0.28, 0.32), 2.0, 0.80, 0.82),
        ("/Game/Act1/Materials/M_DistributorEdge", "BulkheadArmor", (0.24, 0.28, 0.32), 2.0, 0.80, 0.82),
        ("/Game/M3/Materials/M_HydEdge", "BulkheadArmor", (0.24, 0.28, 0.32), 2.0, 0.80, 0.84),
        ("/Game/M3/Materials/M_DivEdge", "BulkheadArmor", (0.34, 0.28, 0.18), 2.0, 0.82, 0.76),
        ("/Game/M3/Materials/M_ResEdge", "BulkheadArmor", (0.24, 0.28, 0.32), 2.0, 0.80, 0.82),
        ("/Game/M3/Materials/M_LaunchEdge", "BulkheadArmor", (0.24, 0.28, 0.32), 2.0, 0.80, 0.82),
        ("/Game/M4/Materials/M_BreakerEdge", "BulkheadArmor", (0.24, 0.28, 0.32), 2.0, 0.80, 0.84),
        ("/Game/M4/Materials/M_ReaderEdge", "BulkheadArmor", (0.24, 0.28, 0.32), 2.0, 0.80, 0.84),
        ("/Game/M4/Materials/M_DishEdge", "BulkheadArmor", (0.24, 0.28, 0.32), 2.0, 0.80, 0.84),
        ("/Game/M4/Materials/M_BeaconEdge", "BulkheadArmor", (0.24, 0.28, 0.32), 2.0, 0.80, 0.84),
        # Handheld Close-Up Hero Prop Hardware (Forged weathered iron badge casing, brushed-steel clip, dark canvas lanyard)
        ("/Game/Props/M15/Materials/M_PassEdge", "BulkheadArmor", (0.26, 0.28, 0.30), 2.2, 0.72, 0.90),
        ("/Game/Props/M15/Materials/M_PassMetalClip", "BulkheadArmor", (0.68, 0.70, 0.72), 2.4, 0.54, 0.94),
        ("/Game/Props/M15/Materials/M_PassLanyard", "NurseryFabric", (0.18, 0.22, 0.24), 3.6, 0.94, 0.0),
        ("/Game/Props/M15/Materials/M_ClipboardMetal", "BulkheadArmor", (0.28, 0.32, 0.36), 2.0, 0.80, 0.82),
        ("/Game/Props/M15/Materials/M_ClipboardClamp", "BulkheadArmor", (0.68, 0.70, 0.72), 2.2, 0.52, 0.92),
        ("/Game/Props/M15/Materials/M_TowlineBrass", "ConsoleAlloy", (1.32, 0.96, 0.34), 2.2, 0.52, 0.90),
        # Cinema Greebles
        ("/Game/CinemaPBR/Materials/M_GreebleSteel", "BulkheadArmor", (0.42, 0.48, 0.52), 1.8, 0.88, None),
        ("/Game/CinemaPBR/Materials/M_GreeblePipe", "PipeThermal", (0.72, 0.50, 0.34), 2.0, 0.92, 0.68),
        ("/Game/CinemaPBR/Materials/M_GreebleWarmWood", "NurseryWood", (0.94, 0.82, 0.68), 1.8, 0.90, 0.02),
    ]
    mats_upgraded = []
    for spec in mat_specs:
        mpath, fam, tint, tile, rscale, mconst = spec[:6]
        rmin = spec[6] if len(spec) > 6 else None
        if build_cc0_pbr_mat(mpath, fams[fam], tint=tint, uv_tile=tile, rough_scale=rscale, metal_const=mconst, rough_min=rmin):
            mats_upgraded.append(mpath)

    # Refine orbital dust VFX so zero fuzzy grey circles ever float in front of the camera lens!
    refine_orbital_dust_mat()

    # Load timber materials for warm shelf overrides (kills stark white plaster shelves!)
    m_nursery_wood = LIB.load_asset("/Game/M3/Materials/M_NurseryWood")
    m_archive_wood = LIB.load_asset("/Game/M4/Materials/M_ArchiveFloor")

    # Tone down glossy cyan console glass strips & weather bright industrial hazard stripes!
    mute_console_holo_mat("/Game/V20/Materials/M_V20_ConsoleHolo")
    for hpath in ("/Game/M3/Materials/M_M3HazardYellow", "/Game/M4/Materials/M_M4HazardAmber", "/Game/M4/Materials/M_PlatAmber"):
        if weather_hazard_mat(hpath, fams):
            mats_upgraded.append(hpath)

    # Import custom sculpted 3D Boiler & Canister Upgrade Kits!
    dial_mat = make_gauge_dial_mat()
    boiler_slot_mats = {
        "iron": LIB.load_asset("/Game/V20/Materials/M_V20_DarkSteel"),
        "brass": LIB.load_asset("/Game/V20/Materials/M_V20_Brass"),
        "valvered": LIB.load_asset("/Game/V20/Materials/M_V20_ValveRed"),
        "dial": dial_mat,
    }
    sm_boiler_kit = import_boiler_kit_mesh("SM_CC0_BoilerKit.fbx", boiler_slot_mats)
    sm_canister_cap = import_boiler_kit_mesh("SM_CC0_CanisterCap.fbx", boiler_slot_mats)

    # 3b. Re-import ALL 11 heavy 3D bolted industrial bezel meshes (Plaques + Wall Panels) preserving materials!
    bolted_meshes = [
        (ROOT / "RawAssets/V20/Meshes/SM_V20_PlaqueBoard.fbx", "/Game/V20/Meshes/SM_V20_PlaqueBoard"),
        (ROOT / "RawAssets/M3/Meshes/SM_M3_HydraulicsPanel.fbx", "/Game/M3/Meshes/SM_M3_HydraulicsPanel"),
        (ROOT / "RawAssets/M3/Meshes/SM_M3_DiverterPanel.fbx", "/Game/M3/Meshes/SM_M3_DiverterPanel"),
        (ROOT / "RawAssets/M3/Meshes/SM_M3_ResonancePanel.fbx", "/Game/M3/Meshes/SM_M3_ResonancePanel"),
        (ROOT / "RawAssets/M3/Meshes/SM_M3_LaunchPanel.fbx", "/Game/M3/Meshes/SM_M3_LaunchPanel"),
        (ROOT / "RawAssets/M4/Meshes/SM_M4_BreakerPanel.fbx", "/Game/M4/Meshes/SM_M4_BreakerPanel"),
        (ROOT / "RawAssets/M4/Meshes/SM_M4_ReaderPanel.fbx", "/Game/M4/Meshes/SM_M4_ReaderPanel"),
        (ROOT / "RawAssets/M4/Meshes/SM_M4_DishPanel.fbx", "/Game/M4/Meshes/SM_M4_DishPanel"),
        (ROOT / "RawAssets/M4/Meshes/SM_M4_BeaconPanel.fbx", "/Game/M4/Meshes/SM_M4_BeaconPanel"),
        (ROOT / "RawAssets/M2/Meshes/SM_Act1_EvacBoard.fbx", "/Game/Act1/Meshes/SM_Act1_EvacBoard"),
        (ROOT / "RawAssets/M2/Meshes/SM_Act1_DistributorPanel.fbx", "/Game/Act1/Meshes/SM_Act1_DistributorPanel"),
        (ROOT / "RawAssets/Props/SM_Prop_Pass.fbx", "/Game/Props/M15/SM_Prop_Pass"),
    ]
    bezels_upgraded = 0
    for fbx_p, ue_p in bolted_meshes:
        if reimport_mesh_keep_mats(fbx_p, ue_p):
            bezels_upgraded += 1

    # 3c. Upgrade ALL 18 in-world plaque & panel faces into weathered silkscreen-on-oxidized-steel!
    sign_specs = [
        # 5 V20 Metal Wall Plaques (exact verified texture paths, zero uniform background glow!)
        ("/Game/V20/Materials/M_T_V20_Plaque_Boyle", "/Game/V20/Textures/T_V20_Plaque_Boyle", False, 0.54, (0.84, 0.78, 0.70), 0.66, 0.0),
        ("/Game/V20/Materials/M_T_V20_Plaque_LifeSupport", "/Game/V20/Textures/T_V20_Plaque_LifeSupport", False, 0.44, (0.84, 0.80, 0.74), 0.62, 0.04),
        ("/Game/V20/Materials/M_T_V20_Plaque_NurseryRoster", "/Game/V20/Textures/T_V20_Plaque_NurseryRoster", False, 0.40, (0.84, 0.80, 0.72), 0.58, 0.02),
        ("/Game/V20/Materials/M_T_V20_Plaque_OhmBreaker", "/Game/V20/Textures/T_V20_Plaque_OhmBreaker", False, 0.52, (0.84, 0.78, 0.68), 0.66, 0.0),
        ("/Game/V20/Materials/M_T_V20_Plaque_MorseOrbital", "/Game/V20/Textures/T_V20_Plaque_MorseOrbital", False, 0.60, (0.76, 0.76, 0.76), 0.68, 0.0),
        # 13 Industrial Console Panels (crush bright yellow/mint into aged dark steel enamel + tiny text-only catch!)
        ("/Game/M4/Materials/M_BreakerFace", "/Game/M4/Textures/T_Lift_BreakerPanel", True, 0.60, (0.72, 0.68, 0.60), 0.62, 0.04),
        ("/Game/M4/Materials/M_ReaderFace", "/Game/M4/Textures/T_Archive_ReaderPanel", True, 0.54, (0.74, 0.70, 0.62), 0.62, 0.04),
        ("/Game/M4/Materials/M_RadarFace", "/Game/M4/Textures/T_Antenna_RadarPanel", True, 0.48, (0.74, 0.74, 0.74), 0.56, 0.06),
        ("/Game/M4/Materials/M_DishFace", "/Game/M4/Textures/T_Antenna_DishPanel", True, 0.50, (0.74, 0.74, 0.74), 0.56, 0.06),
        ("/Game/M4/Materials/M_BeaconFace", "/Game/M4/Textures/T_Antenna_BeaconPanel", True, 0.50, (0.76, 0.70, 0.62), 0.56, 0.06),
        ("/Game/M3/Materials/M_HydFace", "/Game/M3/Textures/T_Pumps_Hydraulics", True, 0.60, (0.72, 0.68, 0.60), 0.62, 0.04),
        ("/Game/M3/Materials/M_DivFace", "/Game/M3/Textures/T_Pumps_Diverter", True, 0.62, (0.74, 0.64, 0.50), 0.64, 0.03),
        ("/Game/M3/Materials/M_ResFace", "/Game/M3/Textures/T_Garden_ResonancePanel", True, 0.48, (0.74, 0.74, 0.68), 0.56, 0.06),
        ("/Game/M3/Materials/M_ManifestFace", "/Game/M3/Textures/T_Cradle_Manifest", False, 0.46, (0.80, 0.76, 0.68), 0.58, 0.0),
        ("/Game/M3/Materials/M_LaunchFace", "/Game/M3/Textures/T_Cradle_LaunchPanel", True, 0.48, (0.74, 0.74, 0.68), 0.56, 0.06),
        ("/Game/Act1/Materials/M_EvacBoardFace", "/Game/Act1/Textures/T_Commons_EvacBoard", False, 0.52, (0.78, 0.76, 0.70), 0.62, 0.02),
        ("/Game/Act1/Materials/M_DistributorFace", "/Game/Act1/Textures/T_Commons_Distributor", True, 0.50, (0.74, 0.74, 0.70), 0.58, 0.06),
        ("/Game/Act1/Materials/M_LockerTagFace", "/Game/Act1/Textures/T_Dock_LockerTag", False, 0.48, (0.78, 0.74, 0.66), 0.60, 0.0),
    ]
    signs_upgraded = []
    for spath, tpath, is_con, ds, pat, mv, ems in sign_specs:
        if upgrade_diegetic_sign_mat(spath, tpath, fams, is_console=is_con, desat=ds, patina=pat, metal_val=mv, em_strength=ems):
            signs_upgraded.append(spath)
    ue.log(f"[CC0 Signage] Upgraded {bezels_upgraded} 3D bolted bezels and {len(signs_upgraded)} weathered diegetic sign materials")

    # 3d. Upgrade Old Pass into heavy stamped/etched brushed-iron aerospace badge + aged paper documents!
    metal_pass_specs = [
        ("/Game/Props/M15/Materials/M_PassFront", "/Game/Props/M15/Textures/T_Pass_Front"),
        ("/Game/Props/M15/Materials/M_PassBack_Curled", "/Game/Props/M15/Textures/T_Pass_Back_Curled"),
        ("/Game/Props/M15/Materials/M_PassBack_Pressed", "/Game/Props/M15/Textures/T_Pass_Back_Pressed"),
    ]
    handheld_upgraded = 0
    for mp_mat, mp_tex in metal_pass_specs:
        if upgrade_metal_pass_mat(mp_mat, mp_tex, fams):
            handheld_upgraded += 1

    handheld_specs = [
        ("/Game/Props/M15/Materials/M_ChartTop", "/Game/Props/M15/Textures/T_Chart_Top", False, (0.90, 0.86, 0.78), 0.76, 0.62),
        ("/Game/Props/M15/Materials/M_ChartCarbon", "/Game/Props/M15/Textures/T_Chart_Carbon", False, (0.86, 0.88, 0.92), 0.74, 0.60),
        ("/Game/Props/M15/Materials/M_TowlineTag", "/Game/Props/M15/Textures/T_Towline_Tag", True, (0.88, 0.83, 0.72), 0.66, 0.50),
        ("/Game/Act1/Materials/M_RosterFront", "/Game/Act1/Textures/T_Quarters_Roster", False, (0.90, 0.85, 0.76), 0.74, 0.60),
        ("/Game/M4/Materials/M_ManifestTop", "/Game/M4/Textures/T_Lift_Manifest_Top", False, (0.90, 0.85, 0.76), 0.74, 0.60),
        ("/Game/M4/Materials/M_ManifestCarbon", "/Game/M4/Textures/T_Lift_Manifest_Carbon", False, (0.86, 0.88, 0.92), 0.74, 0.60),
    ]
    for h_mat, h_tex, is_lam, htint, wmin, edark in handheld_specs:
        if upgrade_handheld_card_mat(h_mat, h_tex, fams, is_laminated=is_lam, tint=htint, wear_min=wmin, edge_dark=edark):
            handheld_upgraded += 1
    ue.log(f"[CC0 Handheld] Upgraded {handheld_upgraded} close-up handheld inspected prop materials")

    # 4. Import ALL 12 Real High-Poly 2K Poly Haven CC0 3D glTF Models
    model_names = [
        "Barrel_01", "Barrel_02", "caged_hanging_light", "industrial_caged_sconce",
        "industrial_wall_lamp", "ammo_box", "Shelf_01", "SchoolDesk_01",
        "SchoolChair_01", "desk_lamp_arm_01", "adjustable_wrench", "flood_lights",
    ]
    models = {}
    for mname in model_names:
        models[mname] = import_gltf_model(mname)
        bb = models[mname].get_bounding_box()
        sz = bb.max - bb.min
        ue.log(f"[CC0 Model] {mname}: size=({sz.x:.1f}, {sz.y:.1f}, {sz.z:.1f}) cm")

    # 5. Dress ALL 4 Maps cleanly (idempotent cleanup of prior CC0_* actors)
    map_reports = []

    def prep_map(map_path):
        require(LEVELS.load_level(map_path), f"Failed to load {map_path}")
        for a in list(ACTORS.get_all_level_actors()):
            # Also remove static MinimalLightweight single-orb dust placeholders (keeps volumetric steam plumes & fog!)
            if a.get_actor_label().startswith(("CC0_Earth_", "CC0_Prop_", "CC0_Spot_", "CC0_Rect_", "P0_VFX_")):
                ACTORS.destroy_actor(a)

    # --- MAP 1: L_Medical_Lower (Pumps V20_01 Hero Set + Seventh Nursery Human Sanctuary + Cradle 3D Earth) ---
    prep_map("/Game/Maps/L_Medical_Lower")
    m_earth = spawn_earth_triplet(
        earth_mesh, m_surf, m_cld, m_atm,
        center=(1100, -13800, -4400), radius_scale=60.0, rot_deg=(38.0, 54.0, -35.0)
    )
    p_props = []
    # Sculpted 3D bolted boiler heads, compression bands, sight-glasses & analog pressure gauges on all 4 Pumps tanks!
    p_props.append(spawn_cc0_prop(sm_boiler_kit, "Pumps_BoilerKit_A", (-712, 298, 106), (0, 0, 0), 1.0, align_bottom=False))
    p_props.append(spawn_cc0_prop(sm_boiler_kit, "Pumps_BoilerKit_B", (-488, 298, 106), (0, 0, 0), 1.0, align_bottom=False))
    p_props.append(spawn_cc0_prop(sm_canister_cap, "Pumps_CanisterCap_Air", (-202, 295, 113), (0, 0, 0), 1.0, align_bottom=False))
    p_props.append(spawn_cc0_prop(sm_canister_cap, "Pumps_CanisterCap_Bypass", (-678, 284, 104), (0, 0, 0), (0.55, 0.55, 0.38), align_bottom=False))
    # Pumps hero framing (weathered steel drum replacing bright cyan plastic barrel in foreground corner!)
    p_props.append(spawn_cc0_prop(models["Barrel_02"], "Pumps_BarrelL1", (-785, 226, 0), (0, 0, 28), 0.96))
    p_props.append(spawn_cc0_prop(models["Barrel_02"], "Pumps_BarrelR1", (-172, 252, 0), (0, 0, 118), 0.98))
    p_props.append(spawn_cc0_prop(models["ammo_box"], "Pumps_CrateLeft", (-352, 238, 0), (0, 0, 16), 1.35))
    p_props.append(spawn_cc0_prop(models["ammo_box"], "Pumps_CratePedestal", (-245, 286, 112), (0, 0, -28), 0.95))
    p_props.append(spawn_cc0_prop(models["adjustable_wrench"], "Pumps_WrenchDesk", (-325, 282, 113), (90, 0, 38), 1.25, align_bottom=False))
    p_props.append(spawn_cc0_prop(models["flood_lights"], "Pumps_WorkFlood", (-805, -245, 0), (0, 0, 42), 1.05))
    p_props.append(spawn_cc0_prop(models["industrial_wall_lamp"], "Pumps_WallLampBoyle", (-416, 304, 218), (0, 0, 180), 1.20, align_bottom=False))
    p_props.append(spawn_cc0_prop(models["industrial_wall_lamp"], "Pumps_WallLampHYD", (-600, 304, 232), (0, 0, 180), 1.20, align_bottom=False))
    p_props.append(spawn_cc0_prop(models["industrial_caged_sconce"], "Pumps_SconceValve", (-742, 308, 206), (0, 0, 180), 1.15, align_bottom=False))
    p_props.append(spawn_cc0_prop(models["caged_hanging_light"], "Pumps_HangLamp1", (-525, 130, 318), (0, 0, 0), 1.05, align_bottom=False))
    p_props.append(spawn_cc0_prop(models["caged_hanging_light"], "Pumps_HangLamp2", (-300, 110, 318), (0, 0, 0), 1.05, align_bottom=False))
    # Seventh Nursery Sanctuary (math-verified clear of Bunks X=182..588, Stools Y=-125, and all 7 characters!)
    p_props.append(spawn_cc0_prop(models["SchoolDesk_01"], "Nursery_Desk1", (122, -255, 0), (0, 0, 90), 1.0))
    p_props.append(spawn_cc0_prop(models["SchoolChair_01"], "Nursery_Chair1", (166, -255, 0), (0, 0, -90), 1.0))
    p_props.append(spawn_cc0_prop(models["Shelf_01"], "Nursery_Shelf", (605, 295, 0), (0, 0, 180), 1.0, mat_override=m_nursery_wood))
    p_props.append(spawn_cc0_prop(models["desk_lamp_arm_01"], "Nursery_Lamp", (118, -276, 76), (0, 0, 35), 1.0))
    # Dramatic directional volumetric spotlights in Pumps (amber-orange left + cyan right valve rim!)
    p_lights = [
        spawn_cinema_spot("PumpsAmberKey", (-330, 60, 255), (-580, 290, 120), (1.0, 0.66, 0.30), 2600.0, 48.0, 3.4, 980.0, True),
        spawn_cinema_spot("PumpsCyanRim", (-660, 40, 250), (-770, 300, 134), (0.30, 0.84, 1.0), 1950.0, 40.0, 3.0, 820.0, True),
        spawn_cinema_spot("NurseryWarmPool", (148, -225, 235), (122, -255, 75), (1.0, 0.72, 0.36), 1450.0, 52.0, 2.2, 680.0, False),
    ]
    require(LEVELS.save_current_level(), "Failed to save L_Medical_Lower")
    map_reports.append({"map": "L_Medical_Lower", "earth": m_earth, "props": len(p_props), "lights": len(p_lights)})

    # --- MAP 2: L_Relay_Upper (3-Layer Giant 3D NASA Earth + Glare-Free 270° Antenna + Lift + Archive) ---
    prep_map("/Game/Maps/L_Relay_Upper")
    # Eliminate white RectLight & overhead SpotLight mirror glare on horizontal consoles (RadarHelm & BeaconDesk) in Antenna 270!
    for a in ACTORS.get_all_level_actors():
        lbl = a.get_actor_label()
        if lbl == "AntennaOverhead":
            lc = a.get_component_by_class(ue.RectLightComponent)
            if lc:
                lc.set_intensity(360.0)
                try:
                    lc.set_editor_property("specular_scale", 0.14)
                except Exception:
                    pass
        elif lbl == "AntennaEarthBounce":
            lc = a.get_component_by_class(ue.RectLightComponent)
            if lc:
                lc.set_intensity(760.0)
                try:
                    lc.set_editor_property("specular_scale", 0.16)
                except Exception:
                    pass
        elif lbl == "CinemaSpot_AntennaHelmCyan":
            sc = a.get_component_by_class(ue.SpotLightComponent)
            if sc:
                sc.set_intensity(620.0)
                try:
                    sc.set_editor_property("specular_scale", 0.12)
                except Exception:
                    pass
        elif lbl == "CinemaSpot_AntennaDawnRim":
            sc = a.get_component_by_class(ue.SpotLightComponent)
            if sc:
                sc.set_intensity(720.0)
                try:
                    sc.set_editor_property("specular_scale", 0.14)
                except Exception:
                    pass
    # Giant 3-Layer Real NASA Planet Earth tilted so East China Sea / Asia-Pacific coastline &
    # swirling white cyclone clouds sweep cleanly across the 270° panoramic glass!
    r_earth = spawn_earth_triplet(
        earth_mesh, m_surf, m_cld, m_atm,
        center=(12200, -8200, -4750), radius_scale=62.0, rot_deg=(38.0, 56.0, -42.0)
    )
    r_props = []
    # Lift Shaft (V20_04 hero framing cleanly ABOVE Ohm plaque & cargo bay!)
    r_props.append(spawn_cc0_prop(models["industrial_caged_sconce"], "Lift_SconceOhm", (-455, 304, 212), (0, 0, 180), 1.15, align_bottom=False))
    r_props.append(spawn_cc0_prop(models["Barrel_02"], "Lift_Barrel1", (-790, 240, 0), (0, 0, 40), 1.00))
    r_props.append(spawn_cc0_prop(models["ammo_box"], "Lift_Crate1", (-750, -230, 0), (0, 0, -22), 1.30))
    r_props.append(spawn_cc0_prop(models["flood_lights"], "Lift_WorkFlood", (-810, -255, 0), (0, 0, 35), 1.05))
    # Archive Room (math-verified clear of TapeRacks X=30..570 Y=295 & Spool/Reel Desks!)
    r_props.append(spawn_cc0_prop(models["Shelf_01"], "Archive_Shelf", (300, -295, 0), (0, 0, 0), 1.0, mat_override=m_archive_wood))
    r_props.append(spawn_cc0_prop(models["ammo_box"], "Archive_TapeCase1", (366, -278, 0), (0, 0, -14), 1.15))
    r_props.append(spawn_cc0_prop(models["desk_lamp_arm_01"], "Archive_DeskLamp", (172, -256, 96), (0, 0, 145), 1.05))
    r_props.append(spawn_cc0_prop(models["caged_hanging_light"], "Archive_HangLamp", (280, 0, 315), (0, 0, 0), 1.10, align_bottom=False))
    # 270° Antenna Gallery (sconces cleanly ABOVE Morse plaque corners + high ceiling lamp, ZERO obstruction!)
    r_props.append(spawn_cc0_prop(models["industrial_caged_sconce"], "Ant_SconceMorseL", (724, -124, 222), (0, 0, -90), 1.10, align_bottom=False))
    r_props.append(spawn_cc0_prop(models["industrial_caged_sconce"], "Ant_SconceMorseR", (724, -316, 222), (0, 0, -90), 1.10, align_bottom=False))
    r_props.append(spawn_cc0_prop(models["caged_hanging_light"], "Ant_HangLamp", (1040, 165, 318), (0, 0, 0), 1.05, align_bottom=False))
    r_props.append(spawn_cc0_prop(models["ammo_box"], "Ant_FieldCase", (855, 295, 0), (0, 0, -18), 1.25))
    # Sapphire orbital Earthshine pouring through the 270° glass (low specular_scale kills white desk hotspot!)
    r_lights = [
        spawn_cinema_rect("AntennaEarthshine", (1460, -350, 125), (1040, 40, 110), (0.16, 0.56, 1.0), 1350.0, 560.0, 200.0, 1450.0, 2.0, spec_scale=0.30),
        spawn_cinema_spot("LiftAmberRake", (-430, 140, 250), (-530, 300, 140), (1.0, 0.72, 0.34), 2100.0, 48.0, 2.6, 850.0, True),
        spawn_cinema_spot("ArchiveWarmKey", (180, -160, 240), (160, -245, 96), (1.0, 0.68, 0.32), 1650.0, 46.0, 2.4, 720.0, True),
    ]
    require(LEVELS.save_current_level(), "Failed to save L_Relay_Upper")
    map_reports.append({"map": "L_Relay_Upper", "earth": r_earth, "props": len(r_props), "lights": len(r_lights)})

    # --- MAP 3: L_Act1_Wangchao (3-Layer Giant 3D NASA Earth + Grounded Airlock/Commons/Quarters Props) ---
    prep_map("/Game/Maps/L_Act1_Wangchao")
    for a in ACTORS.get_all_level_actors():
        if a.get_actor_label() == "CinemaSpot_CommonsEarthShaft":
            sc = a.get_component_by_class(ue.SpotLightComponent)
            if sc:
                sc.set_intensity(1450.0)
                try:
                    sc.set_editor_property("specular_scale", 0.18)
                except Exception:
                    pass
    a_earth = spawn_earth_triplet(
        earth_mesh, m_surf, m_cld, m_atm,
        center=(-5400, -13600, -4400), radius_scale=60.0, rot_deg=(38.0, 54.0, -35.0)
    )
    a_props = [
        spawn_cc0_prop(models["Barrel_02"], "Airlock_Barrel", (-845, -215, 0), (0, 0, 35), 0.96),
        spawn_cc0_prop(models["ammo_box"], "Airlock_Crate", (-775, -225, 0), (0, 0, -15), 1.25),
        spawn_cc0_prop(models["industrial_caged_sconce"], "Airlock_Sconce", (-640, 258, 205), (0, 0, 180), 1.15, align_bottom=False),
        spawn_cc0_prop(models["caged_hanging_light"], "Commons_HangLamp", (0, 0, 342), (0, 0, 0), 1.15, align_bottom=False),
        spawn_cc0_prop(models["Shelf_01"], "Quarters_Shelf", (215, 985, 0), (0, 0, 180), 1.0, mat_override=m_nursery_wood),
        spawn_cc0_prop(models["desk_lamp_arm_01"], "Quarters_DeskLamp", (-238, 670, 80), (0, 0, 35), 1.0),
    ]
    a_lights = [
        spawn_cinema_rect("CommonsEarthshine", (0, -340, 175), (0, 120, 115), (0.24, 0.66, 1.0), 1450.0, 520.0, 200.0, 1350.0, 2.0, spec_scale=0.22),
        spawn_cinema_spot("QuartersWarmLampSpot", (-210, 650, 210), (-220, 620, 80), (1.0, 0.70, 0.34), 1350.0, 48.0, 2.2, 650.0, False),
    ]
    require(LEVELS.save_current_level(), "Failed to save L_Act1_Wangchao")
    map_reports.append({"map": "L_Act1_Wangchao", "earth": a_earth, "props": len(a_props), "lights": len(a_lights)})

    # --- MAP 4: L_Clinic_Awakening (3-Layer Giant 3D NASA Earth outside East Window + Grounded Clinic Props) ---
    prep_map("/Game/Maps/L_Clinic_Awakening")
    c_earth = spawn_earth_triplet(
        earth_mesh, m_surf, m_cld, m_atm,
        center=(13200, -1800, -4550), radius_scale=58.0, rot_deg=(38.0, 56.0, -42.0)
    )
    c_props = [
        spawn_cc0_prop(models["desk_lamp_arm_01"], "Clinic_DeskLamp", (158, -172, 107.1), (0, 0, 35), 0.95),
        spawn_cc0_prop(models["industrial_caged_sconce"], "Clinic_Sconce", (260, 438, 220), (0, 0, 180), 1.10, align_bottom=False),
        spawn_cc0_prop(models["Shelf_01"], "Clinic_Shelf", (-250, -405, 0), (0, 0, 0), 0.95, mat_override=m_archive_wood),
    ]
    c_lights = [
        spawn_cinema_spot("ClinicCryoSpot", (0, 20, 255), (0, 10, 80), (0.28, 0.78, 1.0), 420.0, 44.0, 2.2, 720.0, False),
    ]
    require(LEVELS.save_current_level(), "Failed to save L_Clinic_Awakening")
    map_reports.append({"map": "L_Clinic_Awakening", "earth": c_earth, "props": len(c_props), "lights": len(c_lights)})

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps({
        "status": "OK",
        "materials_upgraded_to_cc0_pbr": len(mats_upgraded),
        "bezels_upgraded": bezels_upgraded,
        "signs_upgraded": len(signs_upgraded),
        "models_imported": sorted(models.keys()),
        "levels": map_reports,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    ue.log(f"CC0_PHOTOREAL_OVERHAUL_OK ({len(mats_upgraded)} mats, {len(models)} models, 4 levels)")


if __name__ == "__main__":
    try:
        build()
    except Exception:
        traceback.print_exc()
        raise
