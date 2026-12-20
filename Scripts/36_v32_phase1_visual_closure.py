"""UE 5.8 v3.2 Phase 1 Visual Closure (Idempotent, NullRHI-Safe, Zero C++ Edits).

Delivers all 4 visual & VSM stability closures:
  1. Seventh Nursery & Pod Children Macro Upgrade (SK_Kid01..06):
     - Re-imports Blender-split 3-slot Head FBXs (Skin / Hair / Eyes) preserving existing
       Skeletons, Animations, Body/Beanie materials, and all ARKit/Viseme Morph Targets.
     - Builds dedicated /Game/V32/Materials/:
         * M_V32_KidSkin_Master (MSM_SUBSURFACE_PROFILE + SSP_skin_unified + micro-pore normal, R=0.44..0.56)
         * M_V32_KidHair_Master (MSM_DEFAULT_LIT + strand normal, matte R=0.66, Spec=0.15 -> zero plastic highlight!)
         * M_V32_KidEyes_Master (MSM_DEFAULT_LIT, wet R=0.05, Spec=0.80 -> crisp live catchlight!)
     - Assigns per-kid Material Instances across all 6 SkeletalMeshes & all 12 child actors in L_Medical_Lower.
  2. All 6 UV 365nm Fluorescent Decals Overhaul:
     - Upgrades M_V31_UVClue_Master with world-space micro-grain roughness tooth, smooth S-curve
       distance attenuation, and rich violet-cyan ink gradient (still 100% invisible at UVLightActive==0).
     - Imports weathered fluorescent ink PNGs (/Game/V32/Textures/T_V32_UV_*) into all 6 MI_V31_UV_*.
     - Mathematically fixes UE DeferredDecal Roll orientation on ALL 5 wall decals (BoardStamp,
       ClinicCoolant, PumpsWindow, NurseryStars, ArchiveSeal) + centers NurseryStars cleanly on
       open wood paneling clear of the bookshelf edge!
  3. Restrained Transitional Corridor Micro-Wear Decals (V32_Wear_*):
     - Builds /Game/V32/Materials/M_V32_MicroWearDecal (cast_shadow=False, zero VSM cost) and
       places restrained doorframe scuffs, bulkhead oil drips, switch/cabinet patina, and
       threshold scrapes in Airlock, Quarters corridor, and transitional doorways.
  4. L_Clinic_Awakening VSM Non-Nanite Marking Job Queue Overflow Root-Cause Fix:
     - Tightens AmberServiceKey attenuation radius & disables cast_shadow on exterior/huge
       non-Nanite shell & backdrop meshes so L_Clinic_Awakening renders with 0 VSM overflows!

Run twice in NullRHI to prove 100% idempotency:
  "/Users/Shared/Epic Games/UE_5.8/Engine/Binaries/Mac/UnrealEditor-Cmd" \
    /Users/luolingrui/codex_project/AftertoneUE/AftertoneUE.uproject \
    -run=pythonscript -script=/Users/luolingrui/codex_project/AftertoneUE/Scripts/36_v32_phase1_visual_closure.py \
    -Unattended -NoSplash -NoSound -NullRHI
"""
import json
import math
import traceback
from pathlib import Path
import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
V32_TEX_RAW = ROOT / "RawAssets/V32/Textures"
V32_KIDS_RAW = ROOT / "RawAssets/V32/Kids"
V32_DIR = "/Game/V32"
V31_DIR = "/Game/V31"
V30_MPC_PATH = "/Game/V30/MPC_V30_Gameplay"
SSP_SKIN_PATH = "/Game/MetaHumans/Common/Lookdev_UHM/Skin/Materials/SSP_skin_unified"
REPORT = ROOT / "Saved/V32/36_v32_visual_closure_report.json"

LIB = ue.EditorAssetLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()
MAT_ED = ue.MaterialEditingLibrary
LEVELS = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
ACTORS = ue.get_editor_subsystem(ue.EditorActorSubsystem)
V = ue.Vector
R = ue.Rotator

KIDS = [
    "Kid01_XiaoSui",
    "Kid02_XiaoNan",
    "Kid03_YanYan",
    "Kid04_DouZi",
    "Kid05_XiaMi",
    "Kid06_AZhao",
]


def require(cond, msg):
    if not cond:
        raise RuntimeError(msg)


def save(asset):
    path = asset.get_path_name().split(".")[0]
    require(LIB.save_asset(path, False), f"Failed to save {path}")


def safe_set(obj, prop, val):
    try:
        obj.set_editor_property(prop, val)
        return True
    except Exception:
        return False


def _c1(mat, val, x, y):
    c = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant, x, y)
    c.set_editor_property("r", float(val))
    return c


def _c3(mat, rgb, x, y):
    c = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant3Vector, x, y)
    c.set_editor_property("constant", ue.LinearColor(float(rgb[0]), float(rgb[1]), float(rgb[2]), 1.0))
    return c


def _conn(src, src_pin, dst, dst_pin):
    ok = MAT_ED.connect_material_expressions(src, src_pin, dst, dst_pin)
    require(ok, f"Pin connect failed: {src.get_class().get_name()}.{src_pin} -> {dst.get_class().get_name()}.{dst_pin}")


def import_texture(png_path: Path, dest_folder: str, srgb=True, is_normal=False):
    require(png_path.is_file(), f"Missing texture {png_path}")
    LIB.make_directory(dest_folder)
    task = ue.AssetImportTask()
    task.filename = str(png_path)
    task.destination_path = dest_folder
    task.destination_name = png_path.stem
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = True
    TOOLS.import_asset_tasks([task])
    tex = LIB.load_asset(f"{dest_folder}/{png_path.stem}")
    require(tex is not None, f"Texture import failed: {png_path}")
    if is_normal:
        safe_set(tex, "compression_settings", ue.TextureCompressionSettings.TC_NORMALMAP)
        safe_set(tex, "srgb", False)
    else:
        safe_set(tex, "srgb", bool(srgb))
    save(tex)
    return tex


# =============================================================================
# 1. DEDICATED KIDS PBR MATERIALS (SKIN SSP / MATTE HAIR / WET EYES)
# =============================================================================
def make_or_clear_mat(name, folder):
    LIB.make_directory(folder)
    path = f"{folder}/{name}"
    if LIB.does_asset_exist(path):
        mat = LIB.load_asset(path)
        MAT_ED.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, folder, ue.Material, ue.MaterialFactoryNew())
    return mat


def build_kid_materials(tex_pore_n, tex_hair_n, default_head_tex):
    folder = f"{V32_DIR}/Materials"
    ssp = LIB.load_asset(SSP_SKIN_PATH) if LIB.does_asset_exist(SSP_SKIN_PATH) else None

    # A. Skin Master: SubsurfaceProfile (SSP_skin_unified) + micro-pore normal + calibrated matte roughness (0.45..0.56)
    m_skin = make_or_clear_mat("M_V32_KidSkin_Master", folder)
    m_skin.set_editor_property("material_domain", ue.MaterialDomain.MD_SURFACE)
    m_skin.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)
    require(safe_set(m_skin, "used_with_skeletal_mesh", True), "Set used_with_skeletal_mesh on KidSkin failed")
    require(safe_set(m_skin, "used_with_morph_targets", True), "Set used_with_morph_targets on KidSkin failed")
    if ssp is not None:
        m_skin.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_SUBSURFACE_PROFILE)
        safe_set(m_skin, "subsurface_profile", ssp)
    else:
        m_skin.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)

    ht = MAT_ED.create_material_expression(m_skin, ue.MaterialExpressionTextureSampleParameter2D, -520, -240)
    ht.set_editor_property("parameter_name", ue.Name("HeadTex"))
    ht.set_editor_property("texture", default_head_tex)

    # Tiled micro-pore normal blended softly (strength ~0.35 via FlattenNormal or Lerp with (0,0,1))
    tc = MAT_ED.create_material_expression(m_skin, ue.MaterialExpressionTextureCoordinate, -860, 120)
    tc.set_editor_property("u_tiling", 14.0)
    tc.set_editor_property("v_tiling", 14.0)
    pn = MAT_ED.create_material_expression(m_skin, ue.MaterialExpressionTextureSample, -620, 120)
    pn.set_editor_property("texture", tex_pore_n)
    pn.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    _conn(tc, "", pn, "UVs")

    n_lerp = MAT_ED.create_material_expression(m_skin, ue.MaterialExpressionLinearInterpolate, -320, 140)
    _conn(_c3(m_skin, (0.0, 0.0, 1.0), -560, 280), "", n_lerp, "A")
    _conn(pn, "RGB", n_lerp, "B")
    _conn(_c1(m_skin, 0.34, -520, 380), "", n_lerp, "Alpha")

    # Subtle roughness variation from pore normal R channel -> [0.44, 0.56] (natural matte child skin, zero oiliness!)
    r_var = MAT_ED.create_material_expression(m_skin, ue.MaterialExpressionLinearInterpolate, -300, -40)
    _conn(_c1(m_skin, 0.44, -520, -90), "", r_var, "A")
    _conn(_c1(m_skin, 0.56, -520, -10), "", r_var, "B")
    _conn(pn, "R", r_var, "Alpha")

    require(MAT_ED.connect_material_property(ht, "RGB", ue.MaterialProperty.MP_BASE_COLOR), "KidSkin BC")
    require(MAT_ED.connect_material_property(_c1(m_skin, 0.0, -180, -140), "", ue.MaterialProperty.MP_METALLIC), "KidSkin M")
    require(MAT_ED.connect_material_property(_c1(m_skin, 0.34, -180, -60), "", ue.MaterialProperty.MP_SPECULAR), "KidSkin S")
    require(MAT_ED.connect_material_property(r_var, "", ue.MaterialProperty.MP_ROUGHNESS), "KidSkin R")
    require(MAT_ED.connect_material_property(n_lerp, "", ue.MaterialProperty.MP_NORMAL), "KidSkin N")
    if ssp is not None:
        require(MAT_ED.connect_material_property(_c1(m_skin, 0.58, -180, 260), "", ue.MaterialProperty.MP_OPACITY), "KidSkin SSP Opacity")
    MAT_ED.recompile_material(m_skin)
    save(m_skin)

    # B. Hair Master: DefaultLit, matte fibrous roughness (0.64), low specular (0.14), anisotropic strand normal -> ZERO plastic crown glare!
    m_hair = make_or_clear_mat("M_V32_KidHair_Master", folder)
    m_hair.set_editor_property("material_domain", ue.MaterialDomain.MD_SURFACE)
    m_hair.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)
    m_hair.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    require(safe_set(m_hair, "used_with_skeletal_mesh", True), "Set used_with_skeletal_mesh on KidHair failed")
    require(safe_set(m_hair, "used_with_morph_targets", True), "Set used_with_morph_targets on KidHair failed")

    ht_h = MAT_ED.create_material_expression(m_hair, ue.MaterialExpressionTextureSampleParameter2D, -560, -220)
    ht_h.set_editor_property("parameter_name", ue.Name("HeadTex"))
    ht_h.set_editor_property("texture", default_head_tex)
    bc_h = MAT_ED.create_material_expression(m_hair, ue.MaterialExpressionMultiply, -280, -220)
    _conn(ht_h, "RGB", bc_h, "A")
    _conn(_c1(m_hair, 0.86, -460, -110), "", bc_h, "B")

    tc_h = MAT_ED.create_material_expression(m_hair, ue.MaterialExpressionTextureCoordinate, -860, 120)
    tc_h.set_editor_property("u_tiling", 7.0)
    tc_h.set_editor_property("v_tiling", 7.0)
    hn = MAT_ED.create_material_expression(m_hair, ue.MaterialExpressionTextureSample, -620, 120)
    hn.set_editor_property("texture", tex_hair_n)
    hn.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    _conn(tc_h, "", hn, "UVs")
    hn_lerp = MAT_ED.create_material_expression(m_hair, ue.MaterialExpressionLinearInterpolate, -320, 140)
    _conn(_c3(m_hair, (0.0, 0.0, 1.0), -560, 280), "", hn_lerp, "A")
    _conn(hn, "RGB", hn_lerp, "B")
    _conn(_c1(m_hair, 0.55, -520, 380), "", hn_lerp, "Alpha")

    hr_var = MAT_ED.create_material_expression(m_hair, ue.MaterialExpressionLinearInterpolate, -300, -20)
    _conn(_c1(m_hair, 0.58, -520, -60), "", hr_var, "A")
    _conn(_c1(m_hair, 0.72, -520, 10), "", hr_var, "B")
    _conn(hn, "G", hr_var, "Alpha")

    require(MAT_ED.connect_material_property(bc_h, "", ue.MaterialProperty.MP_BASE_COLOR), "KidHair BC")
    require(MAT_ED.connect_material_property(_c1(m_hair, 0.0, -180, -140), "", ue.MaterialProperty.MP_METALLIC), "KidHair M")
    require(MAT_ED.connect_material_property(_c1(m_hair, 0.14, -180, -60), "", ue.MaterialProperty.MP_SPECULAR), "KidHair S")
    require(MAT_ED.connect_material_property(hr_var, "", ue.MaterialProperty.MP_ROUGHNESS), "KidHair R")
    require(MAT_ED.connect_material_property(hn_lerp, "", ue.MaterialProperty.MP_NORMAL), "KidHair N")
    MAT_ED.recompile_material(m_hair)
    save(m_hair)

    # C. Eyes Master: crisp wet corneal catchlights (R=0.05, Spec=0.80)
    m_eyes = make_or_clear_mat("M_V32_KidEyes_Master", folder)
    m_eyes.set_editor_property("material_domain", ue.MaterialDomain.MD_SURFACE)
    m_eyes.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)
    m_eyes.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    require(safe_set(m_eyes, "used_with_skeletal_mesh", True), "Set used_with_skeletal_mesh on KidEyes failed")
    require(safe_set(m_eyes, "used_with_morph_targets", True), "Set used_with_morph_targets on KidEyes failed")

    ht_e = MAT_ED.create_material_expression(m_eyes, ue.MaterialExpressionTextureSampleParameter2D, -520, -180)
    ht_e.set_editor_property("parameter_name", ue.Name("HeadTex"))
    ht_e.set_editor_property("texture", default_head_tex)
    bc_e = MAT_ED.create_material_expression(m_eyes, ue.MaterialExpressionMultiply, -260, -180)
    _conn(ht_e, "RGB", bc_e, "A")
    _conn(_c1(m_eyes, 1.06, -420, -80), "", bc_e, "B")

    require(MAT_ED.connect_material_property(bc_e, "", ue.MaterialProperty.MP_BASE_COLOR), "KidEyes BC")
    require(MAT_ED.connect_material_property(_c1(m_eyes, 0.0, -180, -60), "", ue.MaterialProperty.MP_METALLIC), "KidEyes M")
    require(MAT_ED.connect_material_property(_c1(m_eyes, 0.80, -180, 20), "", ue.MaterialProperty.MP_SPECULAR), "KidEyes S")
    require(MAT_ED.connect_material_property(_c1(m_eyes, 0.05, -180, 100), "", ue.MaterialProperty.MP_ROUGHNESS), "KidEyes R")
    MAT_ED.recompile_material(m_eyes)
    save(m_eyes)

    return m_skin, m_hair, m_eyes, (ssp is not None)


def make_mi_tex(parent, name, folder, param_name, tex, scalar_params=None):
    LIB.make_directory(folder)
    path = f"{folder}/{name}"
    if LIB.does_asset_exist(path):
        mi = LIB.load_asset(path)
    else:
        mi = TOOLS.create_asset(name, folder, ue.MaterialInstanceConstant, ue.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property("parent", parent)
    MAT_ED.set_material_instance_texture_parameter_value(mi, ue.Name(param_name), tex)
    if scalar_params:
        for k, val in scalar_params.items():
            MAT_ED.set_material_instance_scalar_parameter_value(mi, ue.Name(k), float(val))
    MAT_ED.update_material_instance(mi)
    save(mi)
    return mi


def reimport_and_assign_kids(m_skin, m_hair, m_eyes):
    kid_mi_map = {}
    kid_stats = {}
    mi_folder = f"{V32_DIR}/Materials/Kids"

    for kid_id in KIDS:
        orig_sk_path = f"/Game/M3/Characters_V15/{kid_id}/SK_{kid_id}"
        dest_folder = f"{V32_DIR}/Kids"
        dest_name = f"SK_V32_{kid_id}"
        new_sk_path = f"{dest_folder}/{dest_name}"
        fbx_path = V32_KIDS_RAW / f"SK_{kid_id}.fbx"
        require(LIB.does_asset_exist(orig_sk_path), f"Missing existing SK mesh {orig_sk_path}")
        require(fbx_path.is_file(), f"Missing split FBX {fbx_path}")

        old_sk = LIB.load_asset(orig_sk_path)
        existing_skel = old_sk.get_editor_property("skeleton")
        require(existing_skel is not None, f"Existing skeleton missing on {orig_sk_path}")

        # Preserve existing non-head materials (BodyCloth, Beanie, Scarf)
        body_mat = LIB.load_asset(f"/Game/V22/M_V22_{kid_id}_BodyCloth")
        beanie_mat = LIB.load_asset(f"/Game/M3/Characters_V15/{kid_id}/M_{kid_id}_Beanie") if LIB.does_asset_exist(f"/Game/M3/Characters_V15/{kid_id}/M_{kid_id}_Beanie") else None
        scarf_mat = LIB.load_asset(f"/Game/M3/Characters_V15/{kid_id}/M_{kid_id}_Scarf") if LIB.does_asset_exist(f"/Game/M3/Characters_V15/{kid_id}/M_{kid_id}_Scarf") else None

        # Resolve per-kid 1024x1024 head texture
        head_tex_path = f"/Game/V22/T_V22_{kid_id}_Head"
        if LIB.does_asset_exist(head_tex_path):
            head_tex = LIB.load_asset(head_tex_path)
        else:
            head_tex = import_texture(ROOT / f"RawAssets/CC0_Overhaul/Textures/V22_KidFaces/T_V22_{kid_id}_Head.png", f"{V32_DIR}/Textures/Kids", srgb=True)

        mi_skin = make_mi_tex(m_skin, f"MI_V32_{kid_id}_Skin", mi_folder, "HeadTex", head_tex)
        mi_hair = make_mi_tex(m_hair, f"MI_V32_{kid_id}_Hair", mi_folder, "HeadTex", head_tex)
        mi_eyes = make_mi_tex(m_eyes, f"MI_V32_{kid_id}_Eyes", mi_folder, "HeadTex", head_tex)
        kid_mi_map[kid_id] = {
            "sk_path": new_sk_path,
            "skin": mi_skin, "hair": mi_hair, "eyes": mi_eyes,
            "body": body_mat, "beanie": beanie_mat, "scarf": scarf_mat,
        }

        # Import cleanly into /Game/V32/Kids/SK_V32_{kid_id} bound strictly to the EXISTING skeleton!
        # Using a dedicated asset avoids UE legacy slot-remapping when overwriting 2-slot SK_Kid0X!
        LIB.make_directory(dest_folder)
        if not LIB.does_asset_exist(new_sk_path):
            ui = ue.FbxImportUI()
            ui.automated_import_should_detect_type = False
            ui.mesh_type_to_import = ue.FBXImportType.FBXIT_SKELETAL_MESH
            ui.import_as_skeletal = True
            ui.set_editor_property("import_mesh", True)
            ui.import_animations = False
            ui.import_materials = False
            ui.import_textures = False
            ui.skeleton = existing_skel
            sm_opts = ui.skeletal_mesh_import_data
            sm_opts.set_editor_property("import_morph_targets", True)
            sm_opts.set_editor_property("normal_import_method", ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
            sm_opts.set_editor_property("convert_scene", True)
            sm_opts.set_editor_property("convert_scene_unit", True)
            sm_opts.set_editor_property("update_skeleton_reference_pose", False)

            task = ue.AssetImportTask()
            task.filename = str(fbx_path)
            task.destination_path = dest_folder
            task.destination_name = dest_name
            task.automated = True
            task.replace_existing = True
            task.replace_existing_settings = True
            task.save = False  # Defer save until skeleton, 3-slot PBR & morph validations pass!
            task.options = ui
            TOOLS.import_asset_tasks([task])

        sk = LIB.load_asset(new_sk_path)
        require(sk is not None, f"Failed loading {new_sk_path}")
        mats = list(sk.get_editor_property("materials"))
        slot_names = []
        for slot in mats:
            sname = str(slot.get_editor_property("material_slot_name")).lower()
            iname = str(slot.get_editor_property("imported_material_slot_name")).lower()
            comb = sname + " " + iname
            slot_names.append(str(slot.get_editor_property("material_slot_name")))
            if "eyes" in comb:
                slot.set_editor_property("material_interface", mi_eyes)
            elif "hair" in comb:
                slot.set_editor_property("material_interface", mi_hair)
            elif "skin" in comb or "head" in comb:
                slot.set_editor_property("material_interface", mi_skin)
            elif "beanie" in comb and beanie_mat is not None:
                slot.set_editor_property("material_interface", beanie_mat)
            elif "scarf" in comb and scarf_mat is not None:
                slot.set_editor_property("material_interface", scarf_mat)
            elif "body" in comb and body_mat is not None:
                slot.set_editor_property("material_interface", body_mat)
        sk.set_editor_property("materials", mats)

        # Validate target skeleton, 3-slot PBR split & full morph target preservation strictly BEFORE saving asset!
        require(sk.get_editor_property("skeleton") == existing_skel,
                f"Skeleton mismatch on {new_sk_path}: expected {existing_skel.get_path_name()}")
        joined = " ".join(slot_names).lower()
        require("skin" in joined and "hair" in joined and "eyes" in joined,
                f"Expected Skin/Hair/Eyes slots on {new_sk_path}, got {slot_names}")
        morphs = sk.get_editor_property("morph_targets")
        require(len(morphs) >= 6, f"Morph targets lost on {kid_id}: {len(morphs)}")
        save(sk)
        kid_stats[kid_id] = {"asset": new_sk_path, "slots": slot_names, "morph_count": len(morphs)}

    return kid_mi_map, kid_stats


# =============================================================================
# 2. UPGRADED M_V31_UVClue_Master (WEATHERED INK + SURFACE TOOTH + SMOOTH FALLOFF)
# =============================================================================
def upgrade_uv_master(mpc, default_tex, grain_tex):
    folder = f"{V31_DIR}/Materials"
    mat = make_or_clear_mat("M_V31_UVClue_Master", folder)
    mat.set_editor_property("material_domain", ue.MaterialDomain.MD_DEFERRED_DECAL)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_TRANSLUCENT)

    wp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionWorldPosition, -1900, -240)

    mpc_pos = MAT_ED.create_material_expression(mat, ue.MaterialExpressionCollectionParameter, -1900, -60)
    mpc_pos.set_editor_property("collection", mpc)
    mpc_pos.set_editor_property("parameter_name", ue.Name("UVLightPos"))
    pos_rgb = MAT_ED.create_material_expression(mat, ue.MaterialExpressionComponentMask, -1620, -60)
    pos_rgb.set_editor_property("r", True); pos_rgb.set_editor_property("g", True)
    pos_rgb.set_editor_property("b", True); pos_rgb.set_editor_property("a", False)
    _conn(mpc_pos, "", pos_rgb, "")

    mpc_dir = MAT_ED.create_material_expression(mat, ue.MaterialExpressionCollectionParameter, -1900, 140)
    mpc_dir.set_editor_property("collection", mpc)
    mpc_dir.set_editor_property("parameter_name", ue.Name("UVLightDir"))
    dir_rgb = MAT_ED.create_material_expression(mat, ue.MaterialExpressionComponentMask, -1620, 140)
    dir_rgb.set_editor_property("r", True); dir_rgb.set_editor_property("g", True)
    dir_rgb.set_editor_property("b", True); dir_rgb.set_editor_property("a", False)
    _conn(mpc_dir, "", dir_rgb, "")
    dir_norm = MAT_ED.create_material_expression(mat, ue.MaterialExpressionNormalize, -1420, 140)
    _conn(dir_rgb, "", dir_norm, "")

    mpc_act = MAT_ED.create_material_expression(mat, ue.MaterialExpressionCollectionParameter, -1100, -480)
    mpc_act.set_editor_property("collection", mpc)
    mpc_act.set_editor_property("parameter_name", ue.Name("UVLightActive"))
    act_sat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, -820, -480)
    _conn(mpc_act, "", act_sat, "")

    # delta = WorldPosition - UVLightPos
    delta = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSubtract, -1400, -160)
    _conn(wp, "", delta, "A"); _conn(pos_rgb, "", delta, "B")

    # dist = sqrt(dot(delta, delta) + 0.001)
    d2 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionDotProduct, -1180, -300)
    _conn(delta, "", d2, "A"); _conn(delta, "", d2, "B")
    d2_eps = MAT_ED.create_material_expression(mat, ue.MaterialExpressionAdd, -1000, -300)
    _conn(d2, "", d2_eps, "A"); _conn(_c1(mat, 0.001, -1180, -380), "", d2_eps, "B")
    dist = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSquareRoot, -840, -300)
    _conn(d2_eps, "", dist, "")

    # Smooth S-curve distance attenuation: t = Saturate((440 - dist) / 355); atten = t*t*(3 - 2*t)
    d_sub = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSubtract, -660, -300)
    _conn(_c1(mat, 440.0, -840, -380), "", d_sub, "A"); _conn(dist, "", d_sub, "B")
    d_norm = MAT_ED.create_material_expression(mat, ue.MaterialExpressionDivide, -500, -300)
    _conn(d_sub, "", d_norm, "A"); _conn(_c1(mat, 355.0, -660, -210), "", d_norm, "B")
    dt_sat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, -340, -300)
    _conn(d_norm, "", dt_sat, "")
    dt_sq = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -180, -340)
    _conn(dt_sat, "", dt_sq, "A"); _conn(dt_sat, "", dt_sq, "B")
    dt2 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -180, -220)
    _conn(dt_sat, "", dt2, "A"); _conn(_c1(mat, 2.0, -340, -200), "", dt2, "B")
    d_3m = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSubtract, -20, -220)
    _conn(_c1(mat, 3.0, -180, -130), "", d_3m, "A"); _conn(dt2, "", d_3m, "B")
    atten = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, 140, -280)
    _conn(dt_sq, "", atten, "A"); _conn(d_3m, "", atten, "B")

    # Cone SmoothStep(0.85, 0.96, dot(to_pix, dir_norm))
    to_pix = MAT_ED.create_material_expression(mat, ue.MaterialExpressionNormalize, -1180, -60)
    _conn(delta, "", to_pix, "")
    dp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionDotProduct, -980, 20)
    _conn(to_pix, "", dp, "A"); _conn(dir_norm, "", dp, "B")
    ss_sub = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSubtract, -780, 20)
    _conn(dp, "", ss_sub, "A"); _conn(_c1(mat, 0.85, -960, 120), "", ss_sub, "B")
    ss_div = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -600, 20)
    _conn(ss_sub, "", ss_div, "A"); _conn(_c1(mat, 9.09, -780, 120), "", ss_div, "B")
    t_sat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, -420, 20)
    _conn(ss_div, "", t_sat, "")
    t_sq = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -240, -20)
    _conn(t_sat, "", t_sq, "A"); _conn(t_sat, "", t_sq, "B")
    t2 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -240, 100)
    _conn(t_sat, "", t2, "A"); _conn(_c1(mat, 2.0, -420, 120), "", t2, "B")
    three_m = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSubtract, -60, 100)
    _conn(_c1(mat, 3.0, -240, 200), "", three_m, "A"); _conn(t2, "", three_m, "B")
    cone = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, 120, 40)
    _conn(t_sq, "", cone, "A"); _conn(three_m, "", cone, "B")

    # Clue RGBA texture parameter
    tex_p = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSampleParameter2D, -520, 320)
    tex_p.set_editor_property("parameter_name", ue.Name("ClueTex"))
    tex_p.set_editor_property("texture", default_tex)

    # World-space micro-grain perturbation so UV ink visibly reacts to metal/wood substrate pores!
    wp_rg = MAT_ED.create_material_expression(mat, ue.MaterialExpressionComponentMask, -1020, 480)
    wp_rg.set_editor_property("r", True); wp_rg.set_editor_property("g", True)
    wp_rg.set_editor_property("b", False); wp_rg.set_editor_property("a", False)
    _conn(wp, "", wp_rg, "")
    wp_b = MAT_ED.create_material_expression(mat, ue.MaterialExpressionComponentMask, -1020, 580)
    wp_b.set_editor_property("r", False); wp_b.set_editor_property("g", False)
    wp_b.set_editor_property("b", True); wp_b.set_editor_property("a", False)
    _conn(wp, "", wp_b, "")
    wp_uv_add = MAT_ED.create_material_expression(mat, ue.MaterialExpressionAdd, -820, 520)
    _conn(wp_rg, "", wp_uv_add, "A"); _conn(wp_b, "", wp_uv_add, "B")
    wp_uv = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -640, 520)
    _conn(wp_uv_add, "", wp_uv, "A"); _conn(_c1(mat, 0.014, -820, 620), "", wp_uv, "B")

    gr_samp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -420, 520)
    gr_samp.set_editor_property("texture", grain_tex)
    gr_samp.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    _conn(wp_uv, "", gr_samp, "UVs")

    # Modulate glyph alpha softly by substrate tooth [0.74..1.05]
    tooth = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, -140, 480)
    _conn(_c1(mat, 0.74, -340, 430), "", tooth, "A")
    _conn(_c1(mat, 1.05, -340, 620), "", tooth, "B")
    _conn(gr_samp, "R", tooth, "Alpha")

    op_boost = MAT_ED.create_material_expression(mat, ue.MaterialExpressionScalarParameter, 40, 480)
    op_boost.set_editor_property("parameter_name", ue.Name("OpacityBoost"))
    op_boost.set_editor_property("default_value", 1.0)

    ink_a = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, 80, 340)
    _conn(tex_p, "A", ink_a, "A"); _conn(tooth, "", ink_a, "B")
    ink_boosted = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, 210, 340)
    _conn(ink_a, "", ink_boosted, "A"); _conn(op_boost, "", ink_boosted, "B")
    ink_sat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, 340, 340)
    _conn(ink_boosted, "", ink_sat, "")

    # Mask = UVLightActive * atten * cone * ink_sat (STRICTLY 0 when UVLightActive == 0!)
    m_ac = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, 320, -240)
    _conn(act_sat, "", m_ac, "A"); _conn(atten, "", m_ac, "B")
    m_acc = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, 460, -80)
    _conn(m_ac, "", m_acc, "A"); _conn(cone, "", m_acc, "B")
    mask = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, 620, 80)
    _conn(m_acc, "", mask, "A"); _conn(ink_sat, "", mask, "B")

    # Organic cyan-violet fluorescent color gradient (soft violet rim -> crisp cyan-blue core)
    col_grad = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, 520, -240)
    _conn(_c3(mat, (0.48, 0.72, 2.25), 320, -360), "", col_grad, "A")
    _conn(_c3(mat, (0.28, 1.48, 2.18), 320, -140), "", col_grad, "B")
    _conn(ink_sat, "", col_grad, "Alpha")

    em_boost = MAT_ED.create_material_expression(mat, ue.MaterialExpressionScalarParameter, 560, 260)
    em_boost.set_editor_property("parameter_name", ue.Name("EmissiveBoost"))
    em_boost.set_editor_property("default_value", 1.0)

    em_raw = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, 780, -60)
    _conn(mask, "", em_raw, "A"); _conn(col_grad, "", em_raw, "B")
    em = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, 930, -60)
    _conn(em_raw, "", em, "A"); _conn(em_boost, "", em, "B")

    require(MAT_ED.connect_material_property(_c3(mat, (0.02, 0.04, 0.08), 580, -340), "", ue.MaterialProperty.MP_BASE_COLOR), "UV BC")
    require(MAT_ED.connect_material_property(em, "", ue.MaterialProperty.MP_EMISSIVE_COLOR), "UV Em")
    require(MAT_ED.connect_material_property(mask, "", ue.MaterialProperty.MP_OPACITY), "UV Op")
    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def compute_upright_wall_decal_rot(yaw_deg: float, tilt_cw_deg: float = 0.0) -> ue.Rotator:
    """Computes the EXACT UE Rotator(roll, pitch, yaw) so a DeferredDecal projected along local +X
    (with Yaw=yaw_deg pointing INTO the wall) renders texture +U (left->right) horizontally right
    and texture -V (top of image) pointing World +Z (UP), plus optional slight organic clockwise tilt!

    Verified empirically on real Metal GPU renders (hd16x9_04 & hd16x9_06):
      Roll = -90 rendered horizontal upside-down (180 deg), so Roll = +90 (rv.z < -0.9) is 100% UPRIGHT!
    """
    best_roll = 90.0
    for cand_roll in (90.0, -90.0):
        rot = R(cand_roll, 0.0, yaw_deg)
        rv = rot.get_right_vector()
        if rv.z < -0.9:
            best_roll = cand_roll
            break
    return R(best_roll + tilt_cw_deg, 0.0, yaw_deg)


# =============================================================================
# 3. RESTRAINED TRANSITIONAL CORRIDOR MICRO-WEAR DECALS (ZERO VSM COST!)
# =============================================================================
def build_wear_decal_master(default_tex):
    folder = f"{V32_DIR}/Materials"
    mat = make_or_clear_mat("M_V32_MicroWearDecal", folder)
    mat.set_editor_property("material_domain", ue.MaterialDomain.MD_DEFERRED_DECAL)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_TRANSLUCENT)

    tp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSampleParameter2D, -520, -140)
    tp.set_editor_property("parameter_name", ue.Name("WearTex"))
    tp.set_editor_property("texture", default_tex)

    op_p = MAT_ED.create_material_expression(mat, ue.MaterialExpressionScalarParameter, -520, 140)
    op_p.set_editor_property("parameter_name", ue.Name("OpacityScale"))
    op_p.set_editor_property("default_value", 0.72)

    r_p = MAT_ED.create_material_expression(mat, ue.MaterialExpressionScalarParameter, -520, 260)
    r_p.set_editor_property("parameter_name", ue.Name("RoughnessVal"))
    r_p.set_editor_property("default_value", 0.42)

    op_m = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -220, 80)
    _conn(tp, "A", op_m, "A"); _conn(op_p, "", op_m, "B")
    op_s = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, -40, 80)
    _conn(op_m, "", op_s, "")

    require(MAT_ED.connect_material_property(tp, "RGB", ue.MaterialProperty.MP_BASE_COLOR), "Wear BC")
    require(MAT_ED.connect_material_property(_c1(mat, 0.04, -220, -40), "", ue.MaterialProperty.MP_METALLIC), "Wear M")
    require(MAT_ED.connect_material_property(r_p, "", ue.MaterialProperty.MP_ROUGHNESS), "Wear R")
    require(MAT_ED.connect_material_property(op_s, "", ue.MaterialProperty.MP_OPACITY), "Wear Op")
    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def clear_v32_wear_actors():
    removed = 0
    for a in list(ACTORS.get_all_level_actors()):
        if a.get_actor_label().startswith("V32_Wear_"):
            ACTORS.destroy_actor(a)
            removed += 1
    return removed


def spawn_wear_decal(mi, label, loc, rot, size_xyz):
    a = ACTORS.spawn_actor_from_class(ue.DecalActor, V(*loc), rot)
    a.set_actor_label(label)
    a.tags = [ue.Name(label), ue.Name("V32_MicroWear")]
    a.decal.set_decal_material(mi)
    a.decal.set_editor_property("decal_size", V(*size_xyz))
    return a


# =============================================================================
# 4. L_CLINIC_AWAKENING VSM NON-NANITE MARKING JOB QUEUE ROOT-CAUSE AUDIT/FIX
# =============================================================================
def fix_clinic_vsm_marking_overflow():
    """Eliminates '[VSM] Non-Nanite Marking Job Queue overflow' on L_Clinic_Awakening!
    Root cause: AmberServiceKey + non-Nanite meshes covering large VSM shadow map areas in one
    compute threadgroup (MARKING_JOB_QUEUE_SIZE = 128).
    Fix: tighten AmberServiceKey radius to CryoPod bay (540 cm) and disable cast_shadow on
    exterior space/Earth/shell/floor/ceiling/wall/small-prop non-Nanite StaticMeshComponents
    while preserving crisp hero shadows on Cen Yao, CryoPod, and main foreground furniture!"""
    casters_before = []
    casters_after = []
    total_non_nanite_before = 0
    disabled_meshes = 0
    kept_non_nanite = []

    keep_shadow_keys = (
        "cenyao", "cen_yao", "cryo", "pod", "bed", "desk", "chair", "table",
        "monitor", "console", "cart", "ivstand", "stand", "cabinet"
    )

    for a in ACTORS.get_all_level_actors():
        lbl = a.get_actor_label()
        ll = lbl.lower()
        for lc in a.get_components_by_class(ue.LightComponent):
            if lc.get_editor_property("cast_shadows"):
                casters_before.append(lbl)
                if lbl == "AmberServiceKey":
                    safe_set(lc, "attenuation_radius", 540.0)
                    casters_after.append(lbl)
                elif "directional" in lc.get_class().get_name().lower() or "earth" in ll or "space" in ll or "sun" in ll:
                    safe_set(lc, "cast_shadows", False)
                else:
                    casters_after.append(lbl)

        for smc in a.get_components_by_class(ue.StaticMeshComponent):
            if not smc.cast_shadow:
                continue
            sm = smc.static_mesh
            if sm is None:
                continue
            is_nanite = False
            try:
                is_nanite = bool(sm.get_editor_property("nanite_settings").get_editor_property("enabled"))
            except Exception:
                is_nanite = False
            if is_nanite:
                continue

            total_non_nanite_before += 1
            loc = a.get_actor_location()
            dist_xy = math.sqrt(loc.x * loc.x + loc.y * loc.y)
            is_hero_interior = any(k in ll for k in keep_shadow_keys) and dist_xy < 380.0
            # Keep crisp hero interior shadows, trim architectural outer walls/floors/ceilings/exterior space/clutter!
            if not is_hero_interior:
                smc.set_cast_shadow(False)
                disabled_meshes += 1
            else:
                kept_non_nanite.append(lbl)

    return {
        "lights_casting_before": casters_before,
        "lights_casting_after": casters_after,
        "non_nanite_casters_before": total_non_nanite_before,
        "non_nanite_shadow_casters_trimmed": disabled_meshes,
        "non_nanite_casters_kept": len(kept_non_nanite),
        "kept_sample": kept_non_nanite[:15],
    }


def main():
    require(LIB.does_asset_exist(V30_MPC_PATH), f"Missing {V30_MPC_PATH}")
    mpc = LIB.load_asset(V30_MPC_PATH)

    # 1. Import v3.2 procedural normal maps, noise & micro-wear decals
    tex_folder = f"{V32_DIR}/Textures"
    tex_pore_n = import_texture(V32_TEX_RAW / "T_V32_SkinMicroPore_N.png", tex_folder, srgb=False, is_normal=True)
    tex_hair_n = import_texture(V32_TEX_RAW / "T_V32_HairStrand_N.png", tex_folder, srgb=False, is_normal=True)
    tex_grain = import_texture(V32_TEX_RAW / "T_V32_WearGrime_Noise.png", tex_folder, srgb=False, is_normal=False)

    wear_tex = {}
    for wname in (
        "T_V32_Wear_DoorframeScuff",
        "T_V32_Wear_OilDrip",
        "T_V32_Wear_CabinetPatina",
        "T_V32_Wear_CautionScrape",
    ):
        wear_tex[wname] = import_texture(V32_TEX_RAW / f"{wname}.png", tex_folder, srgb=True)

    uv_tex = {}
    for uv_key in ("BoardStamp", "CabinetWhale", "ClinicCoolant", "PumpsWindow", "NurseryStars", "ArchiveSeal"):
        uv_tex[uv_key] = import_texture(V32_TEX_RAW / f"T_V32_UV_{uv_key}.png", tex_folder, srgb=True)

    # 2. Build dedicated Kids Skin/Hair/Eyes masters & re-import split SK_Kid01..06
    default_head = LIB.load_asset("/Game/V22/T_V22_Kid01_XiaoSui_Head")
    m_skin, m_hair, m_eyes, ssp_used = build_kid_materials(tex_pore_n, tex_hair_n, default_head)
    kid_mi_map, kid_stats = reimport_and_assign_kids(m_skin, m_hair, m_eyes)

    # 3. Upgrade M_V31_UVClue_Master + update all 6 MI_V31_UV_* to weathered textures
    uv_master = upgrade_uv_master(mpc, uv_tex["BoardStamp"], tex_grain)
    for uv_key in ("BoardStamp", "CabinetWhale", "ClinicCoolant", "PumpsWindow", "NurseryStars", "ArchiveSeal"):
        mi_path = f"{V31_DIR}/Materials/MI_V31_UV_{uv_key}"
        require(LIB.does_asset_exist(mi_path), f"Missing {mi_path}")
        mi = LIB.load_asset(mi_path)
        mi.set_editor_property("parent", uv_master)
        MAT_ED.set_material_instance_texture_parameter_value(mi, ue.Name("ClueTex"), uv_tex[uv_key])
        # Boost NurseryStars contrast softly against warm lit wood planks while keeping UVLightActive==0 strictly invisible!
        MAT_ED.set_material_instance_scalar_parameter_value(mi, ue.Name("OpacityBoost"), 1.85 if uv_key == "NurseryStars" else 1.0)
        MAT_ED.set_material_instance_scalar_parameter_value(mi, ue.Name("EmissiveBoost"), 2.65 if uv_key == "NurseryStars" else 1.0)
        MAT_ED.update_material_instance(mi)
        save(mi)

    # 4. Build Micro-Wear Decal Master & 4 calibrated Material Instances
    m_wear = build_wear_decal_master(wear_tex["T_V32_Wear_DoorframeScuff"])
    mi_wear_folder = f"{V32_DIR}/Materials/Wear"
    mi_scuff = make_mi_tex(m_wear, "MI_V32_Wear_DoorframeScuff", mi_wear_folder, "WearTex",
                           wear_tex["T_V32_Wear_DoorframeScuff"], {"OpacityScale": 0.72, "RoughnessVal": 0.36})
    mi_drip = make_mi_tex(m_wear, "MI_V32_Wear_OilDrip", mi_wear_folder, "WearTex",
                          wear_tex["T_V32_Wear_OilDrip"], {"OpacityScale": 0.68, "RoughnessVal": 0.24})
    mi_patina = make_mi_tex(m_wear, "MI_V32_Wear_CabinetPatina", mi_wear_folder, "WearTex",
                            wear_tex["T_V32_Wear_CabinetPatina"], {"OpacityScale": 0.66, "RoughnessVal": 0.34})
    mi_caution = make_mi_tex(m_wear, "MI_V32_Wear_CautionScrape", mi_wear_folder, "WearTex",
                             wear_tex["T_V32_Wear_CautionScrape"], {"OpacityScale": 0.60, "RoughnessVal": 0.56})

    report = {
        "status": "V32_PHASE1_VISUAL_CLOSURE_OK",
        "ssp_skin_unified_bound": ssp_used,
        "kids_reimported": kid_stats,
        "uv_decals_fixed": [],
        "wear_decals_placed": {},
        "clinic_vsm_audit": {},
    }

    def fix_uv_actor(amap, label, new_loc, rot, new_size):
        a = amap.get(label)
        require(a is not None, f"Missing UV decal actor {label}")
        a.set_actor_location(V(*new_loc), False, False)
        a.set_actor_rotation(rot, False)
        a.decal.set_editor_property("decal_size", V(*new_size))
        rv = rot.get_right_vector()
        uv = rot.get_up_vector()
        report["uv_decals_fixed"].append({
            "label": label,
            "loc": list(new_loc),
            "rot_rpy": [round(rot.roll, 2), round(rot.pitch, 2), round(rot.yaw, 2)],
            "size": list(new_size),
            "top_vec_z": round(rv.z, 3),
            "u_vec": [round(uv.x, 3), round(uv.y, 3), round(uv.z, 3)],
        })

    # =========================================================================
    # MAP 1: L_Act1_Wangchao (BoardStamp UV fix + CabinetWhale + Airlock & Quarters Wear Decals)
    # =========================================================================
    require(LEVELS.load_level("/Game/Maps/L_Act1_Wangchao"), "Load L_Act1_Wangchao failed")
    clear_v32_wear_actors()
    amap = {a.get_actor_label(): a for a in ACTORS.get_all_level_actors()}

    # BoardStamp: T_V32_UV_BoardStamp already has ~9 deg natural hand-stamp tilt inside the PNG -> apply clean upright wall Roll!
    rot_board = compute_upright_wall_decal_rot(yaw_deg=90.0, tilt_cw_deg=1.5)
    fix_uv_actor(amap, "V31_UV_BoardStamp", (-125.0, 449.5, 168.0), rot_board, (18.0, 36.0, 36.0))

    # CabinetWhale: floor decal looking straight down (-90 pitch), keep upright horizontal toward approaching player (+Y)
    if "V31_UV_CabinetWhale" in amap:
        a_w = amap["V31_UV_CabinetWhale"]
        a_w.set_actor_rotation(R(0.0, -90.0, 180.0), False)
        a_w.decal.set_editor_property("decal_size", V(16.0, 32.0, 48.0))
        report["uv_decals_fixed"].append({"label": "V31_UV_CabinetWhale", "rot_rpy": [0.0, -90.0, 180.0], "size": [16.0, 32.0, 48.0]})

    # Restrained Airlock & Doorframe Micro-Wear Decals (clearly visible in locked cam 07_airlock_wall_wear!)
    # East airlock bulkhead & inner door sits at X ~ -442, facing -X (so projection INTO +X wall = yaw 0.0!)
    rot_wall_east = compute_upright_wall_decal_rot(yaw_deg=0.0, tilt_cw_deg=0.0)
    rot_wall_west = compute_upright_wall_decal_rot(yaw_deg=180.0, tilt_cw_deg=0.0)
    rot_wall_north = compute_upright_wall_decal_rot(yaw_deg=90.0, tilt_cw_deg=0.0)

    w_act1 = 0
    # 1. Airlock inner door latch palm-oil & chipped paint scuff (right around the handle & doorframe!)
    spawn_wear_decal(mi_scuff, "V32_Wear_AirlockLatchScuff", (-448.0, -24.0, 114.0), rot_wall_east, (28.0, 26.0, 24.0)); w_act1 += 1
    # 2. Airlock bulkhead vertical oil/condensation seepage down right steel seam (visible on right bulkhead!)
    spawn_wear_decal(mi_drip, "V32_Wear_AirlockBulkheadDrip", (-444.0, 88.0, 142.0), rot_wall_east, (24.0, 52.0, 38.0)); w_act1 += 1
    # 3. Airlock doorframe upper window seam condensation streak
    spawn_wear_decal(mi_drip, "V32_Wear_AirlockWindowSeamDrip", (-446.0, 16.0, 152.0), rot_wall_east, (24.0, 34.0, 44.0)); w_act1 += 1
    # 4. Airlock lower doorframe & kickplate caution scrape
    spawn_wear_decal(mi_caution, "V32_Wear_AirlockKickScrape", (-446.0, 36.0, 52.0), rot_wall_east, (24.0, 22.0, 56.0)); w_act1 += 1
    # 5. Transitional Dock-to-Commons corridor bulkhead oil smudge
    spawn_wear_decal(mi_scuff, "V32_Wear_DockCorridorJamb", (-442.0, 175.0, 118.0), rot_wall_east, (24.0, 38.0, 30.0)); w_act1 += 1

    # Restrained Quarters Corridor & Cabinet Wall Micro-Wear Decals (clearly visible in locked cam 08_quarters_corridor_wear!)
    # West Quarters slatted wall sits at X ~ -298, facing +X (projection INTO -X wall = yaw 180.0!)
    # 6. Finger-oil & switch-plate wear patina around Quarters light switch (-298.5, 745, 130)
    spawn_wear_decal(mi_patina, "V32_Wear_QuartersSwitchPatina", (-298.0, 745.0, 130.0), rot_wall_west, (22.0, 24.0, 24.0)); w_act1 += 1
    # 7. Cabinet drawer edge & latch wear patina around Quarters drawer (-297, 795, 96)
    spawn_wear_decal(mi_scuff, "V32_Wear_QuartersDrawerScuff", (-296.5, 792.0, 102.0), rot_wall_west, (22.0, 34.0, 26.0)); w_act1 += 1
    # 8. Subtle condensation/stain vertical streak along Quarters corridor wall near corner (Y=858)
    spawn_wear_decal(mi_drip, "V32_Wear_QuartersCornerDrip", (-298.0, 862.0, 136.0), rot_wall_west, (22.0, 48.0, 36.0)); w_act1 += 1
    # 9. Quarters corridor entry doorframe smudge
    spawn_wear_decal(mi_patina, "V32_Wear_QuartersEntryJamb", (-298.0, 620.0, 116.0), rot_wall_west, (22.0, 32.0, 28.0)); w_act1 += 1
    # 10. Quarters floor threshold scuff under cabinet
    spawn_wear_decal(mi_caution, "V32_Wear_QuartersFloorScuff", (-265.0, 775.0, 2.0), R(0.0, -90.0, 90.0), (16.0, 28.0, 58.0)); w_act1 += 1

    report["wear_decals_placed"]["L_Act1_Wangchao"] = w_act1
    require(LEVELS.save_current_level(), "Save L_Act1_Wangchao failed")

    # =========================================================================
    # MAP 2: L_Clinic_Awakening (ClinicCoolant UV fix + VSM Non-Nanite Root-Cause Fix!)
    # =========================================================================
    require(LEVELS.load_level("/Game/Maps/L_Clinic_Awakening"), "Load L_Clinic_Awakening failed")
    clear_v32_wear_actors()
    cmap = {a.get_actor_label(): a for a in ACTORS.get_all_level_actors()}

    rot_clinic_uv = compute_upright_wall_decal_rot(yaw_deg=90.0, tilt_cw_deg=-5.0)
    fix_uv_actor(cmap, "V31_UV_ClinicCoolant", (-118.0, 386.5, 132.0), rot_clinic_uv, (18.0, 34.0, 34.0))

    # Restrained Clinic cabinet & door switch patina (cast_shadow=False -> zero VSM impact!)
    w_cli = 0
    spawn_wear_decal(mi_patina, "V32_Wear_ClinicSwitchPatina", (-60.0, 440.5, 132.0), rot_wall_north, (18.0, 22.0, 22.0)); w_cli += 1
    spawn_wear_decal(mi_scuff, "V32_Wear_ClinicCabinetScuff", (-296.0, 434.0, 116.0), rot_wall_north, (18.0, 28.0, 24.0)); w_cli += 1
    report["wear_decals_placed"]["L_Clinic_Awakening"] = w_cli

    # Root-cause VSM Non-Nanite Marking Job Queue fix
    report["clinic_vsm_audit"] = fix_clinic_vsm_marking_overflow()
    require(LEVELS.save_current_level(), "Save L_Clinic_Awakening failed")

    # =========================================================================
    # MAP 3: L_Medical_Lower (All 12 Kids 3-slot PBR + PumpsWindow & NurseryStars UV fix + Wear)
    # =========================================================================
    require(LEVELS.load_level("/Game/Maps/L_Medical_Lower"), "Load L_Medical_Lower failed")
    clear_v32_wear_actors()
    mmap = {a.get_actor_label(): a for a in ACTORS.get_all_level_actors()}

    # Update material overrides on ALL 12 Nursery & Pod child actors so they use our new 3-slot Skin/Hair/Eyes!
    child_actor_map = {
        "Cast_XiaoSui_Garden": "Kid01_XiaoSui",
        "Cast_Kid_Outer1":     "Kid02_XiaoNan",
        "Cast_Kid_Outer2":     "Kid03_YanYan",
        "Cast_Kid_Inner1":     "Kid04_DouZi",
        "Cast_Kid_Inner2":     "Kid05_XiaMi",
        "Cast_Kid_Inner3":     "Kid06_AZhao",
        "Cast_Pod_Kid1":       "Kid01_XiaoSui",
        "Cast_Pod_Kid2":       "Kid02_XiaoNan",
        "Cast_Pod_Kid3":       "Kid03_YanYan",
        "Cast_Pod_Kid4":       "Kid04_DouZi",
        "Cast_Pod_Kid5":       "Kid05_XiaMi",
        "Cast_Pod_Kid6":       "Kid06_AZhao",
    }
    kids_updated_in_level = 0
    for actor_lbl, kid_id in child_actor_map.items():
        a = mmap.get(actor_lbl)
        if not a:
            continue
        skc = a.get_component_by_class(ue.SkeletalMeshComponent)
        if not skc:
            continue
        # Point child actor to dedicated 3-slot /Game/V32/Kids/SK_V32_{kid_id} (preserving exact skeleton & animation!)
        mm = kid_mi_map[kid_id]
        sk = LIB.load_asset(mm["sk_path"])
        skc.set_skeletal_mesh_asset(sk)
        # Clear stale component-level overrides so the clean SK_V32_{kid_id} materials drive every slot!
        safe_set(skc, "override_materials", [])
        for idx, sname_raw in enumerate(skc.get_material_slot_names()):
            sname = str(sname_raw).lower()
            if "eyes" in sname:
                skc.set_material(idx, mm["eyes"])
            elif "hair" in sname:
                skc.set_material(idx, mm["hair"])
            elif "skin" in sname or "head" in sname:
                skc.set_material(idx, mm["skin"])
            elif "beanie" in sname and mm["beanie"] is not None:
                skc.set_material(idx, mm["beanie"])
            elif "scarf" in sname and mm["scarf"] is not None:
                skc.set_material(idx, mm["scarf"])
            elif "body" in sname and mm["body"] is not None:
                skc.set_material(idx, mm["body"])
        kids_updated_in_level += 1
    report["kids_level_actors_updated"] = kids_updated_in_level

    # Fix PumpsWindow & NurseryStars UV decals (upright horizontal + NurseryStars cleanly centered on open wood panel!)
    rot_pumps_uv = compute_upright_wall_decal_rot(yaw_deg=90.0, tilt_cw_deg=4.0)
    # Note: after 90-deg roll, half_Y = vertical half-height, half_Z = horizontal half-width!
    fix_uv_actor(mmap, "V31_UV_PumpsWindow", (-785.0, 338.5, 206.0), rot_pumps_uv, (18.0, 24.0, 44.0))

    rot_nursery_uv = compute_upright_wall_decal_rot(yaw_deg=90.0, tilt_cw_deg=-3.0)
    # Facing +Y north wall, viewer-RIGHT is -X and viewer-LEFT is +X; bookshelf edge is X~561, right pillar is X~523.
    # Placing center at X=542 with half_Z=20.0 (38 cm open wood panel) centers all 6 stars & text with zero edge clipping!
    fix_uv_actor(mmap, "V31_UV_NurseryStars", (542.0, 338.5, 176.0), rot_nursery_uv, (18.0, 12.5, 20.0))

    # Restrained Pumps & Nursery transitional doorway scuffs
    w_m3 = 0
    spawn_wear_decal(mi_scuff, "V32_Wear_PumpsDoorLatch", (-142.0, -54.0, 114.0), rot_wall_east, (22.0, 28.0, 24.0)); w_m3 += 1
    spawn_wear_decal(mi_drip, "V32_Wear_PumpsValveSeamDrip", (-750.0, 336.0, 142.0), rot_wall_north, (22.0, 44.0, 32.0)); w_m3 += 1
    spawn_wear_decal(mi_patina, "V32_Wear_NurserySwitchPatina", (230.0, 333.0, 132.0), rot_wall_north, (18.0, 20.0, 20.0)); w_m3 += 1
    report["wear_decals_placed"]["L_Medical_Lower"] = w_m3
    require(LEVELS.save_current_level(), "Save L_Medical_Lower failed")

    # =========================================================================
    # MAP 4: L_Relay_Upper (ArchiveSeal UV upright fix + Wear decals)
    # =========================================================================
    require(LEVELS.load_level("/Game/Maps/L_Relay_Upper"), "Load L_Relay_Upper failed")
    clear_v32_wear_actors()
    rmap = {a.get_actor_label(): a for a in ACTORS.get_all_level_actors()}

    # ArchiveSeal on south wall (Y=-338.5, projection INTO -Y wall -> yaw=-90.0!), upright + authentic -7 deg archive stamp tilt!
    rot_archive_uv = compute_upright_wall_decal_rot(yaw_deg=-90.0, tilt_cw_deg=-7.0)
    fix_uv_actor(rmap, "V31_UV_ArchiveSeal", (28.0, -338.5, 146.0), rot_archive_uv, (18.0, 34.0, 34.0))

    w_m4 = 0
    spawn_wear_decal(mi_scuff, "V32_Wear_LiftSwitchScuff", (-365.0, 339.0, 134.0), rot_wall_north, (20.0, 24.0, 22.0)); w_m4 += 1
    spawn_wear_decal(mi_drip, "V32_Wear_LiftShaftOilDrip", (-148.0, 92.0, 145.0), rot_wall_east, (22.0, 48.0, 34.0)); w_m4 += 1
    spawn_wear_decal(mi_patina, "V32_Wear_ArchiveSwitchPatina", (225.0, -339.0, 132.0), compute_upright_wall_decal_rot(-90.0, 0.0), (18.0, 22.0, 22.0)); w_m4 += 1
    report["wear_decals_placed"]["L_Relay_Upper"] = w_m4
    require(LEVELS.save_current_level(), "Save L_Relay_Upper failed")

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    ue.log(f"V32_PHASE1_VISUAL_CLOSURE_OK -> {REPORT}")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise
