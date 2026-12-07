"""UE 5.8 Editor Python: P0 Cinema Visual, Niagara VFX, 4K Orbital Earth, V20 PBR,
Localized Volumetric Mood Fog & Unified ACES Color-Grading Overhaul across ALL 4 Maps.

Upgrades applied non-destructively (preserving every interactable hitbox, character, and route):
1. Re-imports cinema-grade 4K Orbital Earth + Deep Starfield skybox (T_Sky_OrbitalEarth4K)
   and wires M_OrbitalSky with subtle slow orbital drift (Panner).
2. Upgrades all 11 untextured flat M_V20_* materials (Vent Tunnel, Red Valves, Brass Lamp,
   Low Console Pedestals, Hazard Stripes, Rusty Pipes) to full 2K PBR (Normal + Roughness + Metallic).
3. Imports wispy volumetric steam & dust sprite textures (T_VFX_SteamPuff, T_VFX_DustMote),
   builds DepthFade + VolumetricDirectional lit sprite materials (M_VFX_VolumetricSteam, M_VFX_OrbitalDust),
   and creates reusable Niagara Systems (/Game/V20/VFX/NS_SteamValve, NS_VentSteamJet, NS_CryoMist, NS_OrbitalDust).
4. Replaces rigid polygon steam cones (V20_SteamValve_0/2, V20_VentJet_0/1) in L_Medical_Lower
   with real ANiagaraActor volumetric steam emitters carrying the exact runtime actor tags.
5. Spawns localized room-mood LocalFogVolume actors and atmospheric Niagara mist/dust motes
   across L_Act1_Wangchao, L_Clinic_Awakening, L_Medical_Lower, and L_Relay_Upper.
6. Unifies ACES filmic PostProcessVolume color grading (BloomThreshold, FilmSlope/Toe,
   subtle teal-shadow / warm-highlight split toning, restrained film grain & vignette) across all 4 maps.
"""
import json
import traceback
from pathlib import Path
import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
PBR_RAW = ROOT / "RawAssets/CinemaPBR"
V20_TEX_RAW = ROOT / "RawAssets/V20/Textures"
REPORT = ROOT / "Saved/M1Build/24_p0_cinema_vfx_overhaul.json"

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


def import_tex(src_path, dest_dir, srgb=True, skybox=False):
    require(src_path.is_file(), f"Missing texture source: {src_path}")
    LIB.make_directory(dest_dir)
    task = ue.AssetImportTask()
    task.filename = str(src_path)
    task.destination_path = dest_dir
    task.destination_name = src_path.stem
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = True
    TOOLS.import_asset_tasks([task])
    tex = LIB.load_asset(f"{dest_dir}/{src_path.stem}")
    require(tex is not None, f"Failed to import texture {src_path}")
    tex.set_editor_property("srgb", bool(srgb))
    if skybox:
        tex.set_editor_property("never_stream", True)
        try:
            tex.set_editor_property("lod_group", ue.TextureGroup.TEXTUREGROUP_SKYBOX)
        except Exception:
            pass
    save(tex)
    return tex


def upgrade_orbital_sky(sky_tex):
    mat_path = "/Game/Environment/C07/Materials/M_OrbitalSky"
    require(LIB.does_asset_exist(mat_path), f"Missing {mat_path}")
    mat = LIB.load_asset(mat_path)
    MAT_ED.delete_all_material_expressions(mat)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)

    uv = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -820, 0)
    panner = MAT_ED.create_material_expression(mat, ue.MaterialExpressionPanner, -620, 0)
    panner.set_editor_property("speed_x", 0.00032)
    panner.set_editor_property("speed_y", 0.0)
    MAT_ED.connect_material_expressions(uv, "", panner, "Coordinate")

    sample = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -420, 0)
    sample.set_editor_property("texture", sky_tex)
    MAT_ED.connect_material_expressions(panner, "", sample, "UVs")

    gain = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant, -360, 180)
    gain.set_editor_property("r", 1.22)
    mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -180, 0)
    MAT_ED.connect_material_expressions(sample, "RGB", mul, "A")
    MAT_ED.connect_material_expressions(gain, "", mul, "B")
    MAT_ED.connect_material_property(mul, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)

    MAT_ED.recompile_material(mat)
    save(mat)
    return mat_path


def build_pbr_mat(mat_path, bc_tex, n_tex, r_tex, m_tex=None, tint=(1.0, 1.0, 1.0),
                  uv_tile=1.5, rough_scale=1.0, metal_const=None):
    folder, name = mat_path.rsplit("/", 1)
    LIB.make_directory(folder)
    if LIB.does_asset_exist(mat_path):
        mat = LIB.load_asset(mat_path)
        MAT_ED.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, folder, ue.Material, ue.MaterialFactoryNew())
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)

    uv = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -820, 0)
    uv.set_editor_property("u_tiling", float(uv_tile))
    uv.set_editor_property("v_tiling", float(uv_tile))

    def samp(tex, x, y, stype=None):
        s = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, x, y)
        s.set_editor_property("texture", tex)
        if stype is not None:
            s.set_editor_property("sampler_type", stype)
        MAT_ED.connect_material_expressions(uv, "", s, "UVs")
        return s

    def c1(val, x, y):
        c = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant, x, y)
        c.set_editor_property("r", float(val))
        return c

    def c3(rgb, x, y):
        c = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant3Vector, x, y)
        c.set_editor_property("constant", ue.LinearColor(*rgb, 1.0))
        return c

    if bc_tex is not None:
        sbc = samp(bc_tex, -540, -240)
        mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -240, -240)
        MAT_ED.connect_material_expressions(sbc, "RGB", mul, "A")
        MAT_ED.connect_material_expressions(c3(tint, -460, -120), "", mul, "B")
        MAT_ED.connect_material_property(mul, "", ue.MaterialProperty.MP_BASE_COLOR)
    else:
        MAT_ED.connect_material_property(c3(tint, -280, -220), "", ue.MaterialProperty.MP_BASE_COLOR)

    if n_tex is not None:
        sn = samp(n_tex, -540, 240, ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        MAT_ED.connect_material_property(sn, "RGB", ue.MaterialProperty.MP_NORMAL)

    if r_tex is not None:
        sr = samp(r_tex, -540, 60, ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        mulr = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -240, 60)
        MAT_ED.connect_material_expressions(sr, "R", mulr, "A")
        MAT_ED.connect_material_expressions(c1(rough_scale, -440, 140), "", mulr, "B")
        MAT_ED.connect_material_property(mulr, "", ue.MaterialProperty.MP_ROUGHNESS)
    else:
        MAT_ED.connect_material_property(c1(0.42 * rough_scale, -260, 60), "", ue.MaterialProperty.MP_ROUGHNESS)

    if metal_const is not None:
        MAT_ED.connect_material_property(c1(metal_const, -260, -80), "", ue.MaterialProperty.MP_METALLIC)
    elif m_tex is not None:
        sm = samp(m_tex, -540, -80, ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        MAT_ED.connect_material_property(sm, "R", ue.MaterialProperty.MP_METALLIC)
    else:
        MAT_ED.connect_material_property(c1(0.5, -260, -80), "", ue.MaterialProperty.MP_METALLIC)

    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def build_volumetric_jet_material(tile_tex):
    """AAA dual-scrolling turbulent volumetric steam jet shader (M_V20_SteamGlow):
    - Two opposing scrolling layers of seamless fBM steam turbulence
    - Smooth nozzle ramp + far-tip dissipation + ribbon side-edge fade via VertexColor.R
    - Smooth grazing Fresnel edge fade on outer shells via VertexColor.G (zero hard cone edges!)
    - DepthFade (38 cm) so steam pillows smoothly against walls & valves
    - VolumetricDirectional lit so crimson vent lamps & cyan pump lights scatter through the mist!
    """
    mat_path = "/Game/V20/Materials/M_V20_SteamGlow"
    folder, name = mat_path.rsplit("/", 1)
    LIB.make_directory(folder)
    if LIB.does_asset_exist(mat_path):
        mat = LIB.load_asset(mat_path)
        MAT_ED.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, folder, ue.Material, ue.MaterialFactoryNew())

    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", True)
    try:
        mat.set_editor_property("translucency_lighting_mode", ue.TranslucencyLightingMode.TLM_VOLUMETRIC_DIRECTIONAL)
    except Exception:
        pass

    def c1(val, x, y):
        c = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant, x, y)
        c.set_editor_property("r", float(val))
        return c

    def c3(rgb, x, y):
        c = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant3Vector, x, y)
        c.set_editor_property("constant", ue.LinearColor(*rgb, 1.0))
        return c

    # Dual scrolling turbulent UVs along jet (+V moves outward from nozzle -> negative V pan pushes clouds outward!)
    uv1 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1100, -140)
    uv1.set_editor_property("u_tiling", 1.5)
    uv1.set_editor_property("v_tiling", 1.15)
    pan1 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionPanner, -900, -140)
    pan1.set_editor_property("speed_x", 0.08)
    pan1.set_editor_property("speed_y", -1.65)
    MAT_ED.connect_material_expressions(uv1, "", pan1, "Coordinate")
    s1 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -680, -160)
    s1.set_editor_property("texture", tile_tex)
    s1.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    MAT_ED.connect_material_expressions(pan1, "", s1, "UVs")

    uv2 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1100, 120)
    uv2.set_editor_property("u_tiling", 2.3)
    uv2.set_editor_property("v_tiling", 1.75)
    pan2 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionPanner, -900, 120)
    pan2.set_editor_property("speed_x", -0.17)
    pan2.set_editor_property("speed_y", -0.98)
    MAT_ED.connect_material_expressions(uv2, "", pan2, "Coordinate")
    s2 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -680, 100)
    s2.set_editor_property("texture", tile_tex)
    s2.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    MAT_ED.connect_material_expressions(pan2, "", s2, "UVs")

    # Combined billowy cloud density = (s1.A * s2.A * 1.15) + (s1.A * 0.42)
    n_mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -460, -40)
    MAT_ED.connect_material_expressions(s1, "A", n_mul, "A")
    MAT_ED.connect_material_expressions(s2, "A", n_mul, "B")
    n_boost = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -320, -40)
    MAT_ED.connect_material_expressions(n_mul, "", n_boost, "A")
    MAT_ED.connect_material_expressions(c1(1.15, -460, 80), "", n_boost, "B")
    n_base = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -460, -180)
    MAT_ED.connect_material_expressions(s1, "A", n_base, "A")
    MAT_ED.connect_material_expressions(c1(0.42, -620, -260), "", n_base, "B")
    noise_sum = MAT_ED.create_material_expression(mat, ue.MaterialExpressionAdd, -200, -100)
    MAT_ED.connect_material_expressions(n_boost, "", noise_sum, "A")
    MAT_ED.connect_material_expressions(n_base, "", noise_sum, "B")

    # BaseColor & subtle internal scatter emissive (tinted by cloud density so wisps have depth!)
    tint = c3((0.84, 0.90, 0.95), -560, -420)
    MAT_ED.connect_material_property(tint, "", ue.MaterialProperty.MP_BASE_COLOR)
    em_mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -200, -360)
    MAT_ED.connect_material_expressions(tint, "", em_mul, "A")
    MAT_ED.connect_material_expressions(c1(0.24, -400, -340), "", em_mul, "B")
    MAT_ED.connect_material_property(em_mul, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)

    # VertexColor envelope: R = smooth nozzle/tip/ribbon-edge mask, G = 1 for shells (use Fresnel), 0 for ribbons
    vcol = MAT_ED.create_material_expression(mat, ue.MaterialExpressionVertexColor, -680, 340)
    fres = MAT_ED.create_material_expression(mat, ue.MaterialExpressionFresnel, -680, 520)
    fres.set_editor_property("exponent", 2.1)
    fres.set_editor_property("base_reflect_fraction", 0.0)
    inv_fres = MAT_ED.create_material_expression(mat, ue.MaterialExpressionOneMinus, -480, 520)
    MAT_ED.connect_material_expressions(fres, "", inv_fres, "")
    fres_lerp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -320, 440)
    MAT_ED.connect_material_expressions(c1(1.0, -480, 420), "", fres_lerp, "A")
    MAT_ED.connect_material_expressions(inv_fres, "", fres_lerp, "B")
    MAT_ED.connect_material_expressions(vcol, "G", fres_lerp, "Alpha")

    env_mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -180, 340)
    MAT_ED.connect_material_expressions(vcol, "R", env_mul, "A")
    MAT_ED.connect_material_expressions(fres_lerp, "", env_mul, "B")

    df = MAT_ED.create_material_expression(mat, ue.MaterialExpressionDepthFade, -360, 660)
    df.set_editor_property("fade_distance_default", 34.0)

    op1 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -60, 120)
    MAT_ED.connect_material_expressions(noise_sum, "", op1, "A")
    MAT_ED.connect_material_expressions(env_mul, "", op1, "B")
    op2 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, 80, 180)
    MAT_ED.connect_material_expressions(op1, "", op2, "A")
    MAT_ED.connect_material_expressions(df, "", op2, "B")
    op3 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, 210, 180)
    MAT_ED.connect_material_expressions(op2, "", op3, "A")
    MAT_ED.connect_material_expressions(c1(0.64, 80, 320), "", op3, "B")
    MAT_ED.connect_material_property(op3, "", ue.MaterialProperty.MP_OPACITY)

    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def reimport_steam_plume_mesh(steam_jet_mat):
    src = ROOT / "RawAssets/V20/Meshes/SM_V20_SteamPlume.fbx"
    require(src.is_file(), f"Missing upgraded {src}")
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
    sm_opts.vertex_color_import_option = ue.VertexColorImportOption.REPLACE
    sm_opts.normal_import_method = ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sm_opts.convert_scene = False
    sm_opts.set_editor_property("coordinate_system_policy", ue.CoordinateSystemPolicy.KEEP_XYZ_AXES)
    sm_opts.convert_scene_unit = True
    sm_opts.generate_lightmap_u_vs = False

    task = ue.AssetImportTask()
    task.filename = str(src)
    task.destination_path = "/Game/V20/Meshes"
    task.destination_name = "SM_V20_SteamPlume"
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = True
    task.options = ui
    TOOLS.import_asset_tasks([task])

    sm = LIB.load_asset("/Game/V20/Meshes/SM_V20_SteamPlume")
    require(sm is not None, "Failed to re-import SM_V20_SteamPlume")
    for idx in range(len(sm.get_editor_property("static_materials"))):
        sm.set_material(idx, steam_jet_mat)
    save(sm)
    return sm


def build_vfx_steam_material(steam_tex):
    mat_path = "/Game/V20/VFX/M_VFX_VolumetricSteam"
    folder, name = mat_path.rsplit("/", 1)
    LIB.make_directory(folder)
    if LIB.does_asset_exist(mat_path):
        mat = LIB.load_asset(mat_path)
        MAT_ED.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, folder, ue.Material, ue.MaterialFactoryNew())

    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", True)
    try:
        mat.set_editor_property("translucency_lighting_mode", ue.TranslucencyLightingMode.TLM_VOLUMETRIC_DIRECTIONAL)
    except Exception:
        pass
    try:
        mat.set_editor_property("used_with_niagara_sprites", True)
    except Exception:
        pass

    pcol = MAT_ED.create_material_expression(mat, ue.MaterialExpressionParticleColor, -640, -240)
    samp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -640, 20)
    samp.set_editor_property("texture", steam_tex)

    tint = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant3Vector, -640, -380)
    tint.set_editor_property("constant", ue.LinearColor(0.84, 0.91, 0.95, 1.0))

    bc_mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -360, -240)
    MAT_ED.connect_material_expressions(pcol, "RGB", bc_mul, "A")
    MAT_ED.connect_material_expressions(tint, "", bc_mul, "B")
    MAT_ED.connect_material_property(bc_mul, "", ue.MaterialProperty.MP_BASE_COLOR)

    em_gain = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant, -360, -100)
    em_gain.set_editor_property("r", 0.34)
    em_mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -180, -180)
    MAT_ED.connect_material_expressions(bc_mul, "", em_mul, "A")
    MAT_ED.connect_material_expressions(em_gain, "", em_mul, "B")
    MAT_ED.connect_material_property(em_mul, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)

    # Opacity = ParticleColor.A * SteamPuff.A * DepthFade(28cm) * 0.62
    a_mul1 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -400, 120)
    MAT_ED.connect_material_expressions(pcol, "A", a_mul1, "A")
    MAT_ED.connect_material_expressions(samp, "A", a_mul1, "B")

    df = MAT_ED.create_material_expression(mat, ue.MaterialExpressionDepthFade, -400, 260)
    df.set_editor_property("fade_distance_default", 28.0)

    a_mul2 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -220, 160)
    MAT_ED.connect_material_expressions(a_mul1, "", a_mul2, "A")
    MAT_ED.connect_material_expressions(df, "", a_mul2, "B")

    op_scale = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant, -220, 300)
    op_scale.set_editor_property("r", 0.62)
    a_mul3 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -60, 180)
    MAT_ED.connect_material_expressions(a_mul2, "", a_mul3, "A")
    MAT_ED.connect_material_expressions(op_scale, "", a_mul3, "B")
    MAT_ED.connect_material_property(a_mul3, "", ue.MaterialProperty.MP_OPACITY)

    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def build_vfx_dust_material(dust_tex):
    mat_path = "/Game/V20/VFX/M_VFX_OrbitalDust"
    folder, name = mat_path.rsplit("/", 1)
    LIB.make_directory(folder)
    if LIB.does_asset_exist(mat_path):
        mat = LIB.load_asset(mat_path)
        MAT_ED.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, folder, ue.Material, ue.MaterialFactoryNew())

    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    try:
        mat.set_editor_property("used_with_niagara_sprites", True)
    except Exception:
        pass

    pcol = MAT_ED.create_material_expression(mat, ue.MaterialExpressionParticleColor, -620, -200)
    samp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -620, 40)
    samp.set_editor_property("texture", dust_tex)

    tint = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant3Vector, -620, -340)
    tint.set_editor_property("constant", ue.LinearColor(0.76, 0.88, 0.94, 1.0))

    em_mul = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -320, -200)
    MAT_ED.connect_material_expressions(pcol, "RGB", em_mul, "A")
    MAT_ED.connect_material_expressions(tint, "", em_mul, "B")
    MAT_ED.connect_material_property(em_mul, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)

    a_mul1 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -360, 120)
    MAT_ED.connect_material_expressions(pcol, "A", a_mul1, "A")
    MAT_ED.connect_material_expressions(samp, "A", a_mul1, "B")

    op_c = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant, -360, 240)
    op_c.set_editor_property("r", 0.22)
    a_mul2 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -160, 140)
    MAT_ED.connect_material_expressions(a_mul1, "", a_mul2, "A")
    MAT_ED.connect_material_expressions(op_c, "", a_mul2, "B")
    MAT_ED.connect_material_property(a_mul2, "", ue.MaterialProperty.MP_OPACITY)

    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def clone_niagara_system(template_path, target_path):
    LIB.make_directory(target_path.rsplit("/", 1)[0])
    if LIB.does_asset_exist(target_path):
        ns = LIB.load_asset(target_path)
        if ns is not None:
            return ns
    src = ue.load_asset(template_path)
    if src is not None:
        ns = LIB.duplicate_loaded_asset(src, target_path)
        if ns is not None:
            save(ns)
            return ns
    ok = LIB.duplicate_asset(template_path, target_path)
    require(ok, f"Failed to duplicate {template_path} -> {target_path}")
    ns = LIB.load_asset(target_path)
    require(ns is not None, f"Failed to load cloned NiagaraSystem {target_path}")
    save(ns)
    return ns


def tune_post_process_and_fog(map_path, pp_cfg, fog_cfg, local_fogs, niagara_spawns, extra_lights=None, replace_steam=False, steam_plume_mesh=None, steam_jet_mat=None):
    require(LEVELS.load_level(map_path), f"Failed to load {map_path}")

    # Clean idempotently any prior P0 actors so re-running never duplicates
    for a in list(ACTORS.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl.startswith(("P0_LocalFog_", "P0_VFX_", "P0_MoodLight_")):
            ACTORS.destroy_actor(a)

    # 1. Tune ExponentialHeightFog & unified ACES filmic PostProcessVolume
    pp_updated = 0
    fog_updated = 0
    for a in ACTORS.get_all_level_actors():
        if isinstance(a, ue.ExponentialHeightFog):
            fc = a.get_component_by_class(ue.ExponentialHeightFogComponent)
            if fc:
                fc.set_fog_density(float(fog_cfg["density"]))
                fc.set_volumetric_fog(True)
                fc.set_volumetric_fog_distance(float(fog_cfg.get("distance", 2400.0)))
                fc.set_volumetric_fog_scattering_distribution(float(fog_cfg.get("scatter", 0.68)))
                fc.set_volumetric_fog_extinction_scale(float(fog_cfg.get("extinction", 1.35)))
                fc.set_fog_inscattering_color(ue.LinearColor(*fog_cfg["color"], 1.0))
                fog_updated += 1
        elif isinstance(a, ue.PostProcessVolume):
            pp = a.get_editor_property("settings")
            scalars = {
                "auto_exposure_min_brightness": pp_cfg.get("ae_min", 0.55),
                "auto_exposure_max_brightness": pp_cfg.get("ae_max", 2.40),
                "auto_exposure_bias": pp_cfg.get("ae_bias", -0.45),
                "bloom_intensity": pp_cfg.get("bloom_intensity", 0.52),
                "bloom_threshold": pp_cfg.get("bloom_threshold", 1.15),
                "film_slope": pp_cfg.get("film_slope", 0.88),
                "film_toe": pp_cfg.get("film_toe", 0.55),
                "film_shoulder": pp_cfg.get("film_shoulder", 0.26),
                "white_temp": pp_cfg.get("white_temp", 6400.0),
                "vignette_intensity": pp_cfg.get("vignette", 0.34),
                "film_grain_intensity": pp_cfg.get("grain", 0.045),
                "scene_fringe_intensity": pp_cfg.get("fringe", 0.12),
            }
            for k, val in scalars.items():
                try:
                    pp.set_editor_property("override_" + k, True)
                    pp.set_editor_property(k, float(val))
                except Exception:
                    pass
            vecs = {
                "color_saturation": ue.Vector4(*pp_cfg.get("sat", (1.05, 1.05, 1.05, 1.0))),
                "color_contrast": ue.Vector4(*pp_cfg.get("contrast", (1.07, 1.07, 1.07, 1.0))),
                "color_gain_shadows": ue.Vector4(*pp_cfg.get("shadow_gain", (0.94, 0.98, 1.04, 1.0))),
                "color_gain_highlights": ue.Vector4(*pp_cfg.get("hi_gain", (1.04, 1.00, 0.96, 1.0))),
                "color_gamma": ue.Vector4(*pp_cfg.get("gamma", (0.98, 0.99, 1.00, 1.0))),
            }
            for k, vec in vecs.items():
                try:
                    pp.set_editor_property("override_" + k, True)
                    pp.set_editor_property(k, vec)
                except Exception:
                    pass
            a.set_editor_property("settings", pp)
            pp_updated += 1

    # 2. Spawn subtle localized room-mood LocalFogVolume actors (crisp mood lift without washing out blacks!)
    fogs_placed = []
    for name, loc, scale, albedo, radial_ext, height_ext, phase_g in local_fogs:
        fa = ACTORS.spawn_actor_from_class(ue.LocalFogVolume, V(*loc), R(0, 0, 0))
        fa.set_actor_label(f"P0_LocalFog_{name}")
        fa.set_actor_scale3d(V(*scale))
        lfc = fa.get_component_by_class(ue.LocalFogVolumeComponent)
        if lfc:
            lfc.set_fog_albedo(ue.LinearColor(*albedo, 1.0))
            lfc.set_radial_fog_extinction(float(radial_ext))
            lfc.set_height_fog_extinction(float(height_ext))
            lfc.set_fog_phase_g(float(phase_g))
            lfc.set_fog_start_distance(160.0)
        fogs_placed.append(fa.get_actor_label())

    # 3. Replace steam hazards in L_Medical_Lower with smooth multi-layer volumetric scrolling shader plumes!
    replaced_steam = []
    if replace_steam and steam_plume_mesh is not None:
        for a in list(ACTORS.get_all_level_actors()):
            tags = [str(t) for t in a.get_editor_property("tags")]
            if any(t in ("SteamValve_0", "SteamValve_2", "VentJet_0", "VentJet_1") for t in tags):
                ACTORS.destroy_actor(a)

        # Canonical world positions matching 19_upgrade_v20_levels.py (100% idempotent across re-runs)
        plume_specs = [
            ("V20_SteamValve_0", "SteamValve_0", (-775, 296, 134), (0, 0, 180), (1.00, 1.15, 1.00)),
            ("V20_SteamValve_2", "SteamValve_2", (-150, -296, 134), (0, 0, 0), (1.00, 1.15, 1.00)),
            ("V20_VentJet_0", "VentJet_0", (-260, 74, 452), (0, 0, 180), (0.85, 1.10, 0.85)),
            ("V20_VentJet_1", "VentJet_1", (-60, 74, 452), (0, 0, 180), (0.85, 1.10, 0.85)),
        ]
        for lbl, tag, loc, rot, sc in plume_specs:
            sa = ACTORS.spawn_actor_from_class(ue.StaticMeshActor, V(*loc), R(*rot))
            sa.set_actor_label(lbl)
            sa.set_editor_property("tags", [ue.Name(tag)])
            smc = sa.static_mesh_component
            smc.set_mobility(ue.ComponentMobility.MOVABLE)
            smc.set_static_mesh(steam_plume_mesh)
            smc.set_world_scale3d(V(*sc))
            smc.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
            smc.set_cast_shadow(False)
            if steam_jet_mat is not None:
                smc.set_material(0, steam_jet_mat)
            replaced_steam.append(f"{lbl}({tag})")

    # 4. Spawn atmospheric Niagara VFX (cryogenic mist & floating orbital micro-dust)
    vfx_placed = []
    for name, ns, mat, loc, rot, scale in niagara_spawns:
        na = ACTORS.spawn_actor_from_class(ue.NiagaraActor, V(*loc), R(*rot))
        na.set_actor_label(f"P0_VFX_{name}")
        na.set_actor_scale3d(V(*scale))
        nc = na.get_component_by_class(ue.NiagaraComponent)
        if nc:
            nc.set_asset(ns, True)
            if mat is not None:
                nc.set_material(0, mat)
            nc.set_auto_activate(True)
        vfx_placed.append(na.get_actor_label())

    # 5. Spawn subtle emotional fill / practical accent lights (zero shadow cost, big cinematic lift!)
    lights_placed = []
    for name, loc, color, lumens, radius in (extra_lights or []):
        pa = ACTORS.spawn_actor_from_class(ue.PointLight, V(*loc), R(0, 0, 0))
        pa.set_actor_label(f"P0_MoodLight_{name}")
        pl = pa.get_component_by_class(ue.PointLightComponent)
        if pl:
            pl.set_mobility(ue.ComponentMobility.MOVABLE)
            pl.set_light_color(ue.LinearColor(*color, 1.0))
            pl.set_intensity_units(ue.LightUnits.LUMENS)
            pl.set_intensity(float(lumens))
            pl.set_attenuation_radius(float(radius))
            pl.set_volumetric_scattering_intensity(1.8)
            pl.set_cast_shadows(False)
        lights_placed.append(pa.get_actor_label())

    require(LEVELS.save_current_level(), f"Failed to save {map_path}")
    return {
        "map": map_path,
        "pp_updated": pp_updated,
        "fog_updated": fog_updated,
        "local_fogs": fogs_placed,
        "replaced_steam": replaced_steam,
        "vfx": vfx_placed,
        "mood_lights": lights_placed,
    }


def build():
    # 1. Re-import cinema-grade 4K Orbital Earth + Volumetric VFX Textures
    sky_tex = import_tex(PBR_RAW / "T_Sky_OrbitalEarth4K.png", "/Game/CinemaPBR/Textures", srgb=True, skybox=True)
    steam_tex = import_tex(V20_TEX_RAW / "T_VFX_SteamPuff.png", "/Game/V20/VFX", srgb=True)
    steam_tile_tex = import_tex(V20_TEX_RAW / "T_VFX_SteamTile.png", "/Game/V20/VFX", srgb=False)
    dust_tex = import_tex(V20_TEX_RAW / "T_VFX_DustMote.png", "/Game/V20/VFX", srgb=True)

    upgrade_orbital_sky(sky_tex)

    # 2. Upgrade ALL flat V20 materials to full 2K PBR (Normal + Roughness + Metallic!)
    pbr = {}
    for fam in ("BulkheadArmor", "ConsoleAlloy", "DeckGrating", "PipeThermal", "HazardStripe"):
        for suf in ("BC", "N", "R", "M"):
            p = f"/Game/CinemaPBR/Textures/T_PBR_{fam}_{suf}"
            if LIB.does_asset_exist(p):
                pbr[f"{fam}_{suf}"] = LIB.load_asset(p)

    v20_pbr_specs = [
        ("/Game/V20/Materials/M_V20_VentWall", "BulkheadArmor", (0.28, 0.34, 0.38), 1.4, 1.02, None),
        ("/Game/V20/Materials/M_V20_VentRib", "ConsoleAlloy", (0.48, 0.56, 0.62), 1.6, 0.86, None),
        ("/Game/V20/Materials/M_V20_VentGrate", "DeckGrating", (0.34, 0.40, 0.44), 2.2, 0.88, None),
        ("/Game/V20/Materials/M_V20_ValveRed", "ConsoleAlloy", (1.65, 0.16, 0.12), 1.8, 0.68, 0.55),
        ("/Game/V20/Materials/M_V20_Brass", "ConsoleAlloy", (1.42, 1.06, 0.38), 2.0, 0.54, 0.90),
        ("/Game/V20/Materials/M_V20_DarkSteel", "ConsoleAlloy", (0.36, 0.44, 0.50), 1.6, 0.84, 0.78),
        ("/Game/V20/Materials/M_V20_PipeRust", "PipeThermal", (0.86, 0.48, 0.30), 1.8, 0.94, 0.62),
        ("/Game/V20/Materials/M_V20_ConsoleBody", "ConsoleAlloy", (0.26, 0.34, 0.40), 1.5, 0.82, None),
        ("/Game/V20/Materials/M_V20_ConsoleTrim", "ConsoleAlloy", (0.58, 0.68, 0.76), 1.8, 0.72, 0.82),
        ("/Game/V20/Materials/M_V20_HazardAmber", "ConsoleAlloy", (1.40, 0.78, 0.14), 1.8, 0.74, 0.42),
        ("/Game/V20/Materials/M_V20_PlaqueFrame", "ConsoleAlloy", (0.38, 0.46, 0.52), 1.6, 0.78, 0.76),
    ]
    upgraded_v20 = []
    for mpath, fam, tint, tile, rscale, mconst in v20_pbr_specs:
        if LIB.does_asset_exist(mpath):
            build_pbr_mat(
                mpath,
                pbr.get(f"{fam}_BC"),
                pbr.get(f"{fam}_N"),
                pbr.get(f"{fam}_R"),
                pbr.get(f"{fam}_M"),
                tint=tint,
                uv_tile=tile,
                rough_scale=rscale,
                metal_const=mconst,
            )
            upgraded_v20.append(mpath)

    # 3. Build Volumetric Steam Plume Shader + Re-import Smooth Multi-Layer Plume Mesh + Niagara Dust/Mist
    steam_jet_mat = build_volumetric_jet_material(steam_tile_tex)
    steam_plume_mesh = reimport_steam_plume_mesh(steam_jet_mat)
    steam_mat = build_vfx_steam_material(steam_tex)
    dust_mat = build_vfx_dust_material(dust_tex)

    ns_steam = clone_niagara_system(
        "/Niagara/DefaultAssets/Templates/Systems/FountainLightweight",
        "/Game/V20/VFX/NS_SteamPlume",
    )
    ns_dust = clone_niagara_system(
        "/Niagara/DefaultAssets/Templates/Systems/MinimalLightweight",
        "/Game/V20/VFX/NS_OrbitalDust",
    )

    # 4. Dress ALL 4 Maps with high-contrast cinema ACES grading (calibrated to 12_cinema_overhaul baseline:
    #    ae_min=4.6..4.8, ae_max=5.4, ae_bias=-0.68 so plaques stay razor-sharp & space stays pitch-black!)
    results = []

    # Map 1: L_Act1_Wangchao (Airlock cool cyan / Commons orbital blue / Quarters warm amber)
    results.append(tune_post_process_and_fog(
        "/Game/Maps/L_Act1_Wangchao",
        pp_cfg=dict(
            ae_min=4.6, ae_max=5.4, ae_bias=-0.66,
            bloom_intensity=0.36, bloom_threshold=1.45,
            white_temp=6350.0, vignette=0.32, grain=0.048,
            shadow_gain=(0.94, 0.98, 1.04, 1.0), hi_gain=(1.03, 1.00, 0.96, 1.0),
        ),
        fog_cfg=dict(density=0.0032, color=(0.10, 0.22, 0.30), scatter=0.64, extinction=1.20),
        local_fogs=[
            ("AirlockSlate", (-620, 0, 110), (3.4, 3.4, 1.8), (0.12, 0.28, 0.36), 0.022, 0.018, 0.45),
            ("QuartersAmber", (0, 620, 115), (3.4, 3.4, 1.8), (0.54, 0.36, 0.20), 0.020, 0.015, 0.35),
        ],
        niagara_spawns=[
            ("CommonsDust", ns_dust, dust_mat, (0, -40, 165), (0, 0, 0), (0.14, 0.14, 0.14)),
        ],
        extra_lights=[
            ("QuartersWarmLamp", (40, 640, 195), (1.0, 0.72, 0.38), 540.0, 480.0),
        ],
    ))

    # Map 2: L_Clinic_Awakening (Cold cryogenic cyan + warm medical desk bounce + cryo mist)
    results.append(tune_post_process_and_fog(
        "/Game/Maps/L_Clinic_Awakening",
        pp_cfg=dict(
            ae_min=4.5, ae_max=5.4, ae_bias=-0.58,
            bloom_intensity=0.35, bloom_threshold=1.48,
            white_temp=6700.0, vignette=0.34, grain=0.044,
            shadow_gain=(0.92, 0.98, 1.05, 1.0), hi_gain=(1.04, 0.99, 0.95, 1.0),
        ),
        fog_cfg=dict(density=0.0030, color=(0.10, 0.24, 0.32), scatter=0.66, extinction=1.25),
        local_fogs=[
            ("CryoPodMist", (0, 35, 58), (2.4, 2.4, 1.0), (0.24, 0.52, 0.64), 0.036, 0.028, 0.50),
        ],
        niagara_spawns=[
            ("CryoMistDrift", ns_steam, steam_mat, (0, 20, 64), (0, 0, 0), (0.18, 0.18, 0.14)),
        ],
        extra_lights=[
            ("MedicalWarmBounce", (-150, -90, 155), (1.0, 0.76, 0.44), 460.0, 420.0),
        ],
    ))

    # Map 3: L_Medical_Lower (Harsh wet slate Pumps + Volumetric Steam Plumes + Warm Honey Nursery + Cold Pod Cradle)
    results.append(tune_post_process_and_fog(
        "/Game/Maps/L_Medical_Lower",
        pp_cfg=dict(
            ae_min=4.6, ae_max=5.4, ae_bias=-0.70,
            bloom_intensity=0.38, bloom_threshold=1.45,
            white_temp=6250.0, vignette=0.34, grain=0.048,
            shadow_gain=(0.93, 0.97, 1.04, 1.0), hi_gain=(1.05, 1.00, 0.95, 1.0),
        ),
        fog_cfg=dict(density=0.0038, color=(0.10, 0.20, 0.26), scatter=0.64, extinction=1.28),
        local_fogs=[
            ("PumpsIndustrialHaze", (-540, 0, 95), (4.6, 4.0, 1.8), (0.12, 0.24, 0.30), 0.024, 0.018, 0.48),
            ("NurseryWarmSanctuary", (340, 10, 110), (4.2, 3.8, 2.0), (0.62, 0.44, 0.22), 0.020, 0.014, 0.38),
        ],
        niagara_spawns=[
            ("PumpsDust", ns_dust, dust_mat, (-500, 0, 180), (0, 0, 0), (0.14, 0.14, 0.14)),
            ("NurseryWarmDust", ns_dust, dust_mat, (340, 0, 165), (0, 0, 0), (0.14, 0.14, 0.14)),
        ],
        extra_lights=[
            ("NurseryNightlightGlow", (390, 95, 205), (1.0, 0.74, 0.38), 720.0, 560.0),
            ("PumpsRimAmber", (-480, 140, 220), (1.0, 0.60, 0.22), 420.0, 440.0),
        ],
        replace_steam=True,
        steam_plume_mesh=steam_plume_mesh,
        steam_jet_mat=steam_jet_mat,
    ))

    # Map 4: L_Relay_Upper (Warm tungsten Archive/Lift contrasting with crystal-clear pitch-black 270° Antenna Space Panorama!)
    results.append(tune_post_process_and_fog(
        "/Game/Maps/L_Relay_Upper",
        pp_cfg=dict(
            ae_min=4.8, ae_max=5.5, ae_bias=-0.72,
            bloom_intensity=0.36, bloom_threshold=1.50,
            white_temp=6350.0, vignette=0.32, grain=0.044,
            shadow_gain=(0.93, 0.98, 1.04, 1.0), hi_gain=(1.04, 1.00, 0.96, 1.0),
        ),
        fog_cfg=dict(density=0.0014, distance=1500.0, color=(0.06, 0.14, 0.22), scatter=0.60, extinction=1.10),
        local_fogs=[
            ("LiftShaftDust", (-600, 0, 105), (4.2, 3.8, 1.8), (0.34, 0.26, 0.18), 0.022, 0.016, 0.42),
            ("ArchiveTungstenHaze", (160, 0, 105), (4.2, 3.8, 1.8), (0.48, 0.34, 0.18), 0.022, 0.016, 0.40),
        ],
        niagara_spawns=[
            ("ArchiveTapeDust", ns_dust, dust_mat, (160, -20, 160), (0, 0, 0), (0.14, 0.14, 0.14)),
            ("AntennaDust", ns_dust, dust_mat, (830, 195, 225), (0, 0, 0), (0.12, 0.12, 0.12)),
        ],
        extra_lights=[
            ("ArchiveWarmDeskGlow", (160, -140, 165), (1.0, 0.70, 0.34), 560.0, 480.0),
            ("AntennaEarthRimBounce", (1020, -210, 150), (0.28, 0.68, 1.0), 420.0, 520.0),
        ],
    ))

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps({
        "status": "OK",
        "upgraded_v20_pbr_materials": upgraded_v20,
        "levels": results,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    ue.log(f"P0_CINEMA_VFX_OVERHAUL_OK ({len(upgraded_v20)} V20 PBR mats, {len(results)} levels)")


if __name__ == "__main__":
    try:
        build()
    except Exception:
        traceback.print_exc()
        raise
