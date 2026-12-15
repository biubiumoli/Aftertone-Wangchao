"""UE 5.8 v3.1 UV 365nm Fluorescent Clues, PaperTiltReveal Wiring & 13 Interactive World Toys.

Idempotent, NullRHI-safe script (strictly zero C++ edits under Source/AftertoneUE/):
  1. Extends /Game/V30/MPC_V30_Gameplay:
       - Preserves SteamMistAlpha (0.0) and PaperTiltReveal (0.0)
       - Adds Scalar: UVLightActive (0.0)
       - Adds Vectors: UVLightPos (0,0,0,0), UVLightDir (1,0,0,0)
  2. Wires MPC_V30_Gameplay.PaperTiltReveal into close-up handheld inspect materials
     (M_ChartCarbon, M_ManifestCarbon, M_PassBack_Curled, M_PassBack_Pressed) via
     MP_EMISSIVE_COLOR so oblique cold light makes 00:17 carbon/ink impressions shimmer
     into crisp relief while remaining 100% identical at PaperTiltReveal == 0.0.
  3. Imports 6 RGBA UV fluorescent clue textures + note paper texture into /Game/V31/Textures/
     and 5 beveled world-toy meshes into /Game/V31/Meshes/.
  4. Builds deferred-decal UV shader /Game/V31/Materials/M_V31_UVClue_Master + 6 Material
     Instances (100% invisible when UVLightActive == 0.0; bright cyan-violet fluorescence
     inside the 365nm UV cone dot(dir, UVLightDir) in [0.86, 0.96] & distance < 420 cm).
  5. Places all 6 V31_UV_* decals & 13 V31_Toy_* (+ 4 V31_Toy_Note_*) interactive props
     across L_Act1_Wangchao, L_Clinic_Awakening, L_Medical_Lower, and L_Relay_Upper
     with NO_COLLISION, cast_shadow=False (zero VSM overhead), and exact Tags.
  6. Writes full coordinate & light-pairing manifest to Saved/V31/35_v31_assets_and_manifest.json.

Run via:
  "/Users/Shared/Epic Games/UE_5.8/Engine/Binaries/Mac/UnrealEditor-Cmd" \
    /Users/luolingrui/codex_project/AftertoneUE/AftertoneUE.uproject \
    -run=pythonscript -script=/Users/luolingrui/codex_project/AftertoneUE/Scripts/35_v31_uv_clues_and_world_toys.py \
    -Unattended -NoSplash -NoSound -NullRHI
"""
import json
import traceback
from pathlib import Path
import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
RAW_TEX = ROOT / "RawAssets/V31/Textures"
RAW_MESH = ROOT / "RawAssets/V31/Meshes"
V30_MPC_PATH = "/Game/V30/MPC_V30_Gameplay"
V31_DIR = "/Game/V31"
REPORT = ROOT / "Saved/V31/35_v31_assets_and_manifest.json"

LIB = ue.EditorAssetLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()
MAT_ED = ue.MaterialEditingLibrary
LEVELS = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
ACTORS = ue.get_editor_subsystem(ue.EditorActorSubsystem)
V = ue.Vector
R = ue.Rotator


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


def _c1(mat, val, x, y, desc=""):
    c = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant, x, y)
    c.set_editor_property("r", float(val))
    if desc:
        c.set_editor_property("desc", desc)
    return c


def _c3(mat, rgb, x, y, desc=""):
    c = MAT_ED.create_material_expression(mat, ue.MaterialExpressionConstant3Vector, x, y)
    c.set_editor_property("constant", ue.LinearColor(float(rgb[0]), float(rgb[1]), float(rgb[2]), 1.0))
    if desc:
        c.set_editor_property("desc", desc)
    return c


def _conn(src, src_pin, dst, dst_pin):
    ok = MAT_ED.connect_material_expressions(src, src_pin, dst, dst_pin)
    require(ok, f"Pin connect failed: {src.get_class().get_name()}.{src_pin} -> {dst.get_class().get_name()}.{dst_pin}")


# =============================================================================
# 1. EXTEND /Game/V30/MPC_V30_Gameplay (PRESERVE EXISTING SCALARS + ADD UV PARAMS)
# =============================================================================
def extend_mpc():
    require(LIB.does_asset_exist(V30_MPC_PATH), f"Missing {V30_MPC_PATH}")
    mpc = LIB.load_asset(V30_MPC_PATH)

    # Scalars
    s_by = {str(p.get_editor_property("parameter_name")): p for p in mpc.get_editor_property("scalar_parameters")}
    s_desired = [("SteamMistAlpha", 0.0), ("PaperTiltReveal", 0.0), ("UVLightActive", 0.0)]
    s_out = []
    for pname, val in s_desired:
        sp = s_by.get(pname) or ue.CollectionScalarParameter()
        sp.set_editor_property("parameter_name", ue.Name(pname))
        sp.set_editor_property("default_value", float(val))
        s_out.append(sp)
    for pname, sp in s_by.items():
        if pname not in {d[0] for d in s_desired}:
            s_out.append(sp)
    mpc.set_editor_property("scalar_parameters", s_out)

    # Vectors
    v_by = {str(p.get_editor_property("parameter_name")): p for p in mpc.get_editor_property("vector_parameters")}
    v_desired = [
        ("UVLightPos", ue.LinearColor(0.0, 0.0, 0.0, 0.0)),
        ("UVLightDir", ue.LinearColor(1.0, 0.0, 0.0, 0.0)),
    ]
    v_out = []
    for pname, col in v_desired:
        vp = v_by.get(pname) or ue.CollectionVectorParameter()
        vp.set_editor_property("parameter_name", ue.Name(pname))
        vp.set_editor_property("default_value", col)
        v_out.append(vp)
    for pname, vp in v_by.items():
        if pname not in {d[0] for d in v_desired}:
            v_out.append(vp)
    mpc.set_editor_property("vector_parameters", v_out)

    save(mpc)
    return mpc


# =============================================================================
# 2. WIRE MPC_V30_Gameplay.PaperTiltReveal INTO CARBON / PASS-BACK MATERIALS
# =============================================================================
def wire_paper_tilt_reveal(mpc):
    """Appends non-destructive cold oblique-light sheen driven by PaperTiltReveal to MP_EMISSIVE_COLOR."""
    targets = [
        ("/Game/Props/M15/Materials/M_ChartCarbon", "/Game/Props/M15/Textures/T_Chart_Carbon", (0.28, 0.74, 1.30), 0.72),
        ("/Game/M4/Materials/M_ManifestCarbon", "/Game/M4/Textures/T_Lift_Manifest_Carbon", (0.28, 0.74, 1.30), 0.72),
        ("/Game/Props/M15/Materials/M_PassBack_Curled", "/Game/Props/M15/Textures/T_Pass_Back_Curled", (0.34, 0.76, 1.25), 0.55),
        ("/Game/Props/M15/Materials/M_PassBack_Pressed", "/Game/Props/M15/Textures/T_Pass_Back_Pressed", (0.34, 0.76, 1.25), 0.55),
    ]
    wired = []
    tag = "V31_PaperTiltReveal"
    for mat_path, tex_path, sheen_rgb, gain in targets:
        if not LIB.does_asset_exist(mat_path) or not LIB.does_asset_exist(tex_path):
            continue
        mat = LIB.load_asset(mat_path)
        tex = LIB.load_asset(tex_path)
        # Idempotent: clear any prior V31_PaperTiltReveal emissive branch without touching BaseColor/Normal/Roughness!
        for expr in list(mat.get_editor_property("expressions") if hasattr(mat, "expressions") else []):
            try:
                if str(expr.get_editor_property("desc")) == tag:
                    MAT_ED.delete_material_expression(mat, expr)
            except Exception:
                pass
        # Also safe check via get_material_property_input_node -> if already wired, rebuild cleanly from scratch
        prev_em = MAT_ED.get_material_property_input_node(mat, ue.MaterialProperty.MP_EMISSIVE_COLOR)
        if prev_em is not None:
            try:
                if str(prev_em.get_editor_property("desc")) == tag:
                    # Already wired on prior run; leave cleanly or overwrite MPC link
                    pass
            except Exception:
                pass

        # Create clean isolated emissive reveal branch (zero impact when PaperTiltReveal == 0.0!)
        ox, oy = -1240, 860
        uv = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, ox, oy)
        uv.set_editor_property("desc", tag)
        st = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, ox + 220, oy)
        st.set_editor_property("texture", tex)
        st.set_editor_property("desc", tag)
        _conn(uv, "", st, "UVs")

        # Extract dark-ink / carbon-impression mask: bright where carbon strokes sit (lum < 0.82)
        lum = MAT_ED.create_material_expression(mat, ue.MaterialExpressionDotProduct, ox + 480, oy)
        lum.set_editor_property("desc", tag)
        _conn(st, "RGB", lum, "A")
        _conn(_c3(mat, (0.299, 0.587, 0.114), ox + 320, oy + 120, tag), "", lum, "B")

        sub = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSubtract, ox + 660, oy)
        sub.set_editor_property("desc", tag)
        _conn(_c1(mat, 0.84, ox + 520, oy - 80, tag), "", sub, "A")
        _conn(lum, "", sub, "B")

        mul_k = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, ox + 820, oy)
        mul_k.set_editor_property("desc", tag)
        _conn(sub, "", mul_k, "A")
        _conn(_c1(mat, 2.8, ox + 660, oy + 120, tag), "", mul_k, "B")

        ink_mask = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, ox + 980, oy)
        ink_mask.set_editor_property("desc", tag)
        _conn(mul_k, "", ink_mask, "")

        # Add subtle cold paper sheen floor (0.12) + crisp glowing carbon stroke relief (1.0)
        mask_lift = MAT_ED.create_material_expression(mat, ue.MaterialExpressionLinearInterpolate, ox + 1140, oy)
        mask_lift.set_editor_property("desc", tag)
        _conn(_c1(mat, 0.12, ox + 980, oy - 90, tag), "", mask_lift, "A")
        _conn(_c1(mat, 1.0, ox + 980, oy + 90, tag), "", mask_lift, "B")
        _conn(ink_mask, "", mask_lift, "Alpha")

        # Multiply by MPC_V30_Gameplay.PaperTiltReveal (strictly 0.0 when flat!)
        mpc_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionCollectionParameter, ox + 920, oy + 240)
        mpc_n.set_editor_property("collection", mpc)
        mpc_n.set_editor_property("parameter_name", ue.Name("PaperTiltReveal"))
        mpc_n.set_editor_property("desc", tag)

        rev_sat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, ox + 1160, oy + 240)
        rev_sat.set_editor_property("desc", tag)
        _conn(mpc_n, "", rev_sat, "")

        m1 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, ox + 1340, oy + 80)
        m1.set_editor_property("desc", tag)
        _conn(mask_lift, "", m1, "A")
        _conn(rev_sat, "", m1, "B")

        em_col = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, ox + 1520, oy + 80)
        em_col.set_editor_property("desc", tag)
        _conn(m1, "", em_col, "A")
        _conn(_c3(mat, (sheen_rgb[0] * gain, sheen_rgb[1] * gain, sheen_rgb[2] * gain), ox + 1320, oy - 60, tag), "", em_col, "B")

        require(MAT_ED.connect_material_property(em_col, "", ue.MaterialProperty.MP_EMISSIVE_COLOR),
                f"Connect PaperTiltReveal emissive failed on {mat_path}")
        MAT_ED.recompile_material(mat)
        save(mat)
        wired.append(mat_path)
    return wired


# =============================================================================
# 3. IMPORT TEXTURES & TOY MESHES + BUILD UV DEFERRED DECAL SHADER
# =============================================================================
def import_texture(png_path: Path, dest_folder: str):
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
    safe_set(tex, "srgb", True)
    save(tex)
    return tex


def import_mesh(fbx_path: Path, dest_folder: str, slot_mats: dict):
    require(fbx_path.is_file(), f"Missing mesh {fbx_path}")
    LIB.make_directory(dest_folder)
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
    task.filename = str(fbx_path)
    task.destination_path = dest_folder
    task.destination_name = fbx_path.stem
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = True
    task.options = ui
    TOOLS.import_asset_tasks([task])

    sm = LIB.load_asset(f"{dest_folder}/{fbx_path.stem}")
    require(sm is not None, f"Mesh import failed: {fbx_path}")
    for idx, slot in enumerate(sm.get_editor_property("static_materials")):
        sname = "".join(ch for ch in str(slot.get_editor_property("material_slot_name")).lower() if ch.isalnum())
        iname = "".join(ch for ch in str(slot.get_editor_property("imported_material_slot_name")).lower() if ch.isalnum())
        for key, mobj in slot_mats.items():
            if key in sname or key in iname:
                sm.set_material(idx, mobj)
                break
    sm.set_editor_property("light_map_coordinate_index", 1)
    save(sm)
    return sm


def build_note_mat(note_tex):
    folder = f"{V31_DIR}/Materials"
    path = f"{folder}/M_V31_NotePaper"
    LIB.make_directory(folder)
    if LIB.does_asset_exist(path):
        mat = LIB.load_asset(path)
        MAT_ED.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset("M_V31_NotePaper", folder, ue.Material, ue.MaterialFactoryNew())
    mat.set_editor_property("material_domain", ue.MaterialDomain.MD_SURFACE)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
    st = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSample, -420, -140)
    st.set_editor_property("texture", note_tex)
    require(MAT_ED.connect_material_property(st, "RGB", ue.MaterialProperty.MP_BASE_COLOR), "Note BC")
    require(MAT_ED.connect_material_property(_c1(mat, 0.0, -240, 20), "", ue.MaterialProperty.MP_METALLIC), "Note M")
    require(MAT_ED.connect_material_property(_c1(mat, 0.84, -240, 120), "", ue.MaterialProperty.MP_ROUGHNESS), "Note R")
    require(MAT_ED.connect_material_property(_c1(mat, 0.14, -240, 220), "", ue.MaterialProperty.MP_SPECULAR), "Note S")
    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def build_uv_decal_master(mpc, default_tex):
    """Builds /Game/V31/Materials/M_V31_UVClue_Master (MD_DEFERRED_DECAL + BLEND_TRANSLUCENT).

    Formula:
      delta = WorldPosition - UVLightPos.RGB
      dist  = length(delta)
      dir   = normalize(delta)
      cone  = SmoothStep(0.86, 0.96, dot(dir, normalize(UVLightDir.RGB)))
      atten = Saturate(1.0 - dist / 420.0)
      Mask  = UVLightActive * cone * atten * ClueTex.A
      MP_OPACITY        = Mask
      MP_EMISSIVE_COLOR = Mask * (0.35, 1.40, 2.20)
    Strictly 100% invisible (Opacity=0, Emissive=0) whenever UVLightActive == 0.0!
    """
    folder = f"{V31_DIR}/Materials"
    path = f"{folder}/M_V31_UVClue_Master"
    LIB.make_directory(folder)
    if LIB.does_asset_exist(path):
        mat = LIB.load_asset(path)
        MAT_ED.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset("M_V31_UVClue_Master", folder, ue.Material, ue.MaterialFactoryNew())

    mat.set_editor_property("material_domain", ue.MaterialDomain.MD_DEFERRED_DECAL)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_TRANSLUCENT)

    # WorldPosition & MPC UVLightPos / UVLightDir / UVLightActive
    wp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionWorldPosition, -1820, -240)

    mpc_pos = MAT_ED.create_material_expression(mat, ue.MaterialExpressionCollectionParameter, -1820, -60)
    mpc_pos.set_editor_property("collection", mpc)
    mpc_pos.set_editor_property("parameter_name", ue.Name("UVLightPos"))
    pos_rgb = MAT_ED.create_material_expression(mat, ue.MaterialExpressionComponentMask, -1540, -60)
    pos_rgb.set_editor_property("r", True); pos_rgb.set_editor_property("g", True)
    pos_rgb.set_editor_property("b", True); pos_rgb.set_editor_property("a", False)
    _conn(mpc_pos, "", pos_rgb, "")

    mpc_dir = MAT_ED.create_material_expression(mat, ue.MaterialExpressionCollectionParameter, -1820, 140)
    mpc_dir.set_editor_property("collection", mpc)
    mpc_dir.set_editor_property("parameter_name", ue.Name("UVLightDir"))
    dir_rgb = MAT_ED.create_material_expression(mat, ue.MaterialExpressionComponentMask, -1540, 140)
    dir_rgb.set_editor_property("r", True); dir_rgb.set_editor_property("g", True)
    dir_rgb.set_editor_property("b", True); dir_rgb.set_editor_property("a", False)
    _conn(mpc_dir, "", dir_rgb, "")
    dir_norm = MAT_ED.create_material_expression(mat, ue.MaterialExpressionNormalize, -1340, 140)
    _conn(dir_rgb, "", dir_norm, "")

    mpc_act = MAT_ED.create_material_expression(mat, ue.MaterialExpressionCollectionParameter, -1100, -440)
    mpc_act.set_editor_property("collection", mpc)
    mpc_act.set_editor_property("parameter_name", ue.Name("UVLightActive"))
    act_sat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, -820, -440)
    _conn(mpc_act, "", act_sat, "")

    # delta = WorldPosition - UVLightPos
    delta = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSubtract, -1340, -160)
    _conn(wp, "", delta, "A"); _conn(pos_rgb, "", delta, "B")

    # dist = sqrt(dot(delta, delta) + 0.001)
    d2 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionDotProduct, -1140, -280)
    _conn(delta, "", d2, "A"); _conn(delta, "", d2, "B")
    d2_eps = MAT_ED.create_material_expression(mat, ue.MaterialExpressionAdd, -980, -280)
    _conn(d2, "", d2_eps, "A"); _conn(_c1(mat, 0.001, -1140, -360), "", d2_eps, "B")
    dist = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSquareRoot, -820, -280)
    _conn(d2_eps, "", dist, "")

    # atten = Saturate(1 - dist / 420.0)
    dist_n = MAT_ED.create_material_expression(mat, ue.MaterialExpressionDivide, -640, -280)
    _conn(dist, "", dist_n, "A"); _conn(_c1(mat, 420.0, -820, -200), "", dist_n, "B")
    att_raw = MAT_ED.create_material_expression(mat, ue.MaterialExpressionOneMinus, -480, -280)
    _conn(dist_n, "", att_raw, "")
    atten = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, -320, -280)
    _conn(att_raw, "", atten, "")

    # dir = normalize(delta); cone = SmoothStep(0.86, 0.96, dot(dir, UVLightDir))
    to_pix = MAT_ED.create_material_expression(mat, ue.MaterialExpressionNormalize, -1140, -80)
    _conn(delta, "", to_pix, "")
    dp = MAT_ED.create_material_expression(mat, ue.MaterialExpressionDotProduct, -940, 20)
    _conn(to_pix, "", dp, "A"); _conn(dir_norm, "", dp, "B")

    # SmoothStep(0.86, 0.96, x): t = Saturate((x - 0.86) / 0.10); t*t*(3 - 2*t)
    ss_sub = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSubtract, -760, 20)
    _conn(dp, "", ss_sub, "A"); _conn(_c1(mat, 0.86, -940, 120), "", ss_sub, "B")
    ss_div = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -600, 20)
    _conn(ss_sub, "", ss_div, "A"); _conn(_c1(mat, 10.0, -760, 120), "", ss_div, "B")
    t_sat = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSaturate, -440, 20)
    _conn(ss_div, "", t_sat, "")
    t_sq = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -280, -20)
    _conn(t_sat, "", t_sq, "A"); _conn(t_sat, "", t_sq, "B")
    t2 = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, -280, 100)
    _conn(t_sat, "", t2, "A"); _conn(_c1(mat, 2.0, -440, 120), "", t2, "B")
    three_m = MAT_ED.create_material_expression(mat, ue.MaterialExpressionSubtract, -120, 100)
    _conn(_c1(mat, 3.0, -280, 200), "", three_m, "A"); _conn(t2, "", three_m, "B")
    cone = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, 40, 40)
    _conn(t_sq, "", cone, "A"); _conn(three_m, "", cone, "B")

    # Texture Parameter for per-clue RGBA fluorescent glyph
    tex_p = MAT_ED.create_material_expression(mat, ue.MaterialExpressionTextureSampleParameter2D, -440, 320)
    tex_p.set_editor_property("parameter_name", ue.Name("ClueTex"))
    tex_p.set_editor_property("texture", default_tex)

    # Mask = UVLightActive * cone * atten * ClueTex.A
    m_ac = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, 160, -220)
    _conn(act_sat, "", m_ac, "A"); _conn(atten, "", m_ac, "B")
    m_acc = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, 320, -100)
    _conn(m_ac, "", m_acc, "A"); _conn(cone, "", m_acc, "B")
    mask = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, 480, 40)
    _conn(m_acc, "", mask, "A"); _conn(tex_p, "A", mask, "B")

    # High-saturation cyan-violet fluorescence (0.35, 1.4, 2.2) * Mask -> Emissive
    em = MAT_ED.create_material_expression(mat, ue.MaterialExpressionMultiply, 680, -80)
    _conn(mask, "", em, "A"); _conn(_c3(mat, (0.35, 1.40, 2.20), 480, -220), "", em, "B")

    require(MAT_ED.connect_material_property(_c3(mat, (0.02, 0.04, 0.08), 480, -340), "", ue.MaterialProperty.MP_BASE_COLOR), "UV BC")
    require(MAT_ED.connect_material_property(em, "", ue.MaterialProperty.MP_EMISSIVE_COLOR), "UV Em")
    require(MAT_ED.connect_material_property(mask, "", ue.MaterialProperty.MP_OPACITY), "UV Op")

    MAT_ED.recompile_material(mat)
    save(mat)
    return mat


def make_uv_mi(master, name, tex):
    folder = f"{V31_DIR}/Materials"
    path = f"{folder}/{name}"
    if LIB.does_asset_exist(path):
        mi = LIB.load_asset(path)
    else:
        mi = TOOLS.create_asset(name, folder, ue.MaterialInstanceConstant, ue.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property("parent", master)
    MAT_ED.set_material_instance_texture_parameter_value(mi, ue.Name("ClueTex"), tex)
    MAT_ED.update_material_instance(mi)
    save(mi)
    return mi


# =============================================================================
# 4. LEVEL PLACEMENT HELPERS (IDEMPOTENT V31_* CLEANUP, ZERO VSM OVERHEAD)
# =============================================================================
def clear_v31_actors():
    removed = 0
    for a in list(ACTORS.get_all_level_actors()):
        if a.get_actor_label().startswith("V31_"):
            ACTORS.destroy_actor(a)
            removed += 1
    return removed


def spawn_uv_decal(mi, label, flag_id, loc, rot_rpy, size_xyz):
    a = ACTORS.spawn_actor_from_class(ue.DecalActor, V(*loc), R(*rot_rpy))
    a.set_actor_label(label)
    a.tags = [ue.Name(label), ue.Name(flag_id), ue.Name("V31_UV_Clue")]
    a.decal.set_decal_material(mi)
    a.decal.set_editor_property("decal_size", V(*size_xyz))
    return a


def spawn_toy(sm, label, extra_tags, loc, rot_rpy=(0, 0, 0), scale=1.0, movable=False):
    sc = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
    a = ACTORS.spawn_actor_from_class(ue.StaticMeshActor, V(*loc), R(*rot_rpy))
    a.set_actor_label(label)
    a.tags = [ue.Name(label)] + [ue.Name(t) for t in extra_tags]
    smc = a.static_mesh_component
    smc.set_mobility(ue.ComponentMobility.MOVABLE if movable else ue.ComponentMobility.STATIC)
    smc.set_static_mesh(sm)
    smc.set_world_scale3d(V(*sc))
    smc.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
    smc.set_cast_shadow(False)  # Strictly zero VSM overhead!
    return a


def tag_lights(amap, light_labels, toy_tag):
    found = []
    for ll in light_labels:
        la = amap.get(ll)
        if la:
            tlist = [str(t) for t in la.tags]
            if toy_tag not in tlist:
                la.tags = list(la.tags) + [ue.Name(toy_tag)]
            found.append(ll)
    return found


def main():
    # 1. Extend MPC_V30_Gameplay
    mpc = extend_mpc()

    # 2. Wire PaperTiltReveal into close-up carbon & pass-back materials
    paper_mats_wired = wire_paper_tilt_reveal(mpc)

    # 3. Import UV & note textures
    uv_tex_names = [
        "T_V31_UV_BoardStamp",
        "T_V31_UV_CabinetWhale",
        "T_V31_UV_ClinicCoolant",
        "T_V31_UV_PumpsWindow",
        "T_V31_UV_NurseryStars",
        "T_V31_UV_ArchiveSeal",
    ]
    uv_tex = {n: import_texture(RAW_TEX / f"{n}.png", f"{V31_DIR}/Textures") for n in uv_tex_names}
    note_tex = import_texture(RAW_TEX / "T_V31_NotePaper.png", f"{V31_DIR}/Textures")

    # 4. Build UV master decal shader + 6 Material Instances + Note material
    uv_master = build_uv_decal_master(mpc, uv_tex["T_V31_UV_BoardStamp"])
    uv_mis = {
        "V31_UV_BoardStamp": make_uv_mi(uv_master, "MI_V31_UV_BoardStamp", uv_tex["T_V31_UV_BoardStamp"]),
        "V31_UV_CabinetWhale": make_uv_mi(uv_master, "MI_V31_UV_CabinetWhale", uv_tex["T_V31_UV_CabinetWhale"]),
        "V31_UV_ClinicCoolant": make_uv_mi(uv_master, "MI_V31_UV_ClinicCoolant", uv_tex["T_V31_UV_ClinicCoolant"]),
        "V31_UV_PumpsWindow": make_uv_mi(uv_master, "MI_V31_UV_PumpsWindow", uv_tex["T_V31_UV_PumpsWindow"]),
        "V31_UV_NurseryStars": make_uv_mi(uv_master, "MI_V31_UV_NurseryStars", uv_tex["T_V31_UV_NurseryStars"]),
        "V31_UV_ArchiveSeal": make_uv_mi(uv_master, "MI_V31_UV_ArchiveSeal", uv_tex["T_V31_UV_ArchiveSeal"]),
    }
    m_note = build_note_mat(note_tex)

    # 5. Import 5 world-toy meshes reusing existing photoreal CinemaPBR / V20 materials
    m_chassis = LIB.load_asset("/Game/CinemaPBR/PropMaterials/M_PropChassis") or LIB.load_asset("/Game/V20/Materials/M_V20_DarkSteel")
    m_dark = LIB.load_asset("/Game/CinemaPBR/PropMaterials/M_PropDark") or LIB.load_asset("/Game/V20/Materials/M_V20_ConsoleBody")
    m_chrome = LIB.load_asset("/Game/CinemaPBR/PropMaterials/M_PropChrome") or LIB.load_asset("/Game/Props/M15/Materials/M_DoorHardware")
    m_brass = LIB.load_asset("/Game/CinemaPBR/PropMaterials/M_PropBrass") or LIB.load_asset("/Game/V20/Materials/M_V20_Brass")
    m_amber = LIB.load_asset("/Game/CinemaPBR/PropMaterials/M_PropAmberGlow")
    m_cyan = LIB.load_asset("/Game/CinemaPBR/PropMaterials/M_PropCyanGlow") or LIB.load_asset("/Game/V240/Materials/M_V240_CyanLed")
    toy_slots = {
        "toychassis": m_chassis,
        "toydark": m_dark,
        "toychrome": m_chrome,
        "toybrass": m_brass,
        "toyamberglow": m_amber,
        "toycyanglow": m_cyan,
        "toynotepaper": m_note,
    }
    sm_switch = import_mesh(RAW_MESH / "SM_V31_WallSwitch.fbx", f"{V31_DIR}/Meshes", toy_slots)
    sm_door = import_mesh(RAW_MESH / "SM_V31_CabinetDoor.fbx", f"{V31_DIR}/Meshes", toy_slots)
    sm_note = import_mesh(RAW_MESH / "SM_V31_NoteCard.fbx", f"{V31_DIR}/Meshes", toy_slots)
    sm_radio = import_mesh(RAW_MESH / "SM_V31_OrbitalRadio.fbx", f"{V31_DIR}/Meshes", toy_slots)
    sm_mist = import_mesh(RAW_MESH / "SM_V31_MistButton.fbx", f"{V31_DIR}/Meshes", toy_slots)

    manifest = {
        "status": "V31_UV_CLUES_AND_TOYS_OK",
        "mpc_path": V30_MPC_PATH,
        "mpc_scalars": ["SteamMistAlpha", "PaperTiltReveal", "UVLightActive"],
        "mpc_vectors": ["UVLightPos", "UVLightDir"],
        "paper_tilt_reveal_materials": paper_mats_wired,
        "uv_master_material": f"{V31_DIR}/Materials/M_V31_UVClue_Master",
        "uv_clues": [],
        "world_toys": {
            "lamp_switches": [],
            "cabinet_doors": [],
            "radios": [],
            "mist_buttons": [],
        },
    }

    # =========================================================================
    # MAP 1: L_Act1_Wangchao (2 UV clues, 2 lamp switches, 2 cabinet doors, 2 radios)
    # =========================================================================
    require(LEVELS.load_level("/Game/Maps/L_Act1_Wangchao"), "Load L_Act1_Wangchao failed")
    clear_v31_actors()
    amap = {a.get_actor_label(): a for a in ACTORS.get_all_level_actors()}

    # UV Clues
    spawn_uv_decal(uv_mis["V31_UV_BoardStamp"], "V31_UV_BoardStamp", "uv_board",
                   (-125.0, 449.5, 168.0), (0, 0, 90), (18, 36, 36))
    manifest["uv_clues"].append({
        "label": "V31_UV_BoardStamp", "flag": "uv_board", "map": "/Game/Maps/L_Act1_Wangchao",
        "world_loc": [-125.0, 449.5, 168.0], "surface_normal": [0, -1, 0],
        "text": "货运组转乘单 +6 / 站时 00:17",
    })

    spawn_uv_decal(uv_mis["V31_UV_CabinetWhale"], "V31_UV_CabinetWhale", "uv_whale",
                   (-165.0, 905.0, 2.0), (0, -90, 90), (16, 48, 32))
    manifest["uv_clues"].append({
        "label": "V31_UV_CabinetWhale", "flag": "uv_whale", "map": "/Game/Maps/L_Act1_Wangchao",
        "world_loc": [-165.0, 905.0, 2.0], "surface_normal": [0, 0, 1],
        "text": "鲸肚子下面 · 折叠气囊",
    })

    # Lamp Switches
    spawn_toy(sm_switch, "V31_Toy_Lamp_Dock", ["V31_Toy_Lamp"], (-560.0, 258.5, 134.0), (0, 0, 0))
    p_dock = tag_lights(amap, ["CinemaSpot_DockTealEntry", "DockOverhead"], "V31_Toy_Lamp_Dock")
    manifest["world_toys"]["lamp_switches"].append({
        "label": "V31_Toy_Lamp_Dock", "map": "/Game/Maps/L_Act1_Wangchao",
        "world_loc": [-560.0, 258.5, 134.0], "paired_lights": p_dock,
    })

    spawn_toy(sm_switch, "V31_Toy_Lamp_Quarters", ["V31_Toy_Lamp"], (-298.5, 745.0, 130.0), (0, 0, 90))
    p_qtr = tag_lights(amap, ["CC0_Spot_QuartersWarmLampSpot", "QuartersDeskLamp"], "V31_Toy_Lamp_Quarters")
    manifest["world_toys"]["lamp_switches"].append({
        "label": "V31_Toy_Lamp_Quarters", "map": "/Game/Maps/L_Act1_Wangchao",
        "world_loc": [-298.5, 745.0, 130.0], "paired_lights": p_qtr,
    })

    # Hinged Cabinet Doors + tucked Note Cards (MOVABLE for smooth 78° SetActorRelativeRotation!)
    spawn_toy(sm_door, "V31_Toy_Door_DockLocker", ["V31_Toy_Door"], (-742.0, 257.0, 118.0), (0, 0, 0), movable=True)
    spawn_toy(sm_note, "V31_Toy_Note_DockLocker", ["V31_Toy_Note"], (-720.0, 258.2, 120.0), (0, 0, 0))
    manifest["world_toys"]["cabinet_doors"].append({
        "label": "V31_Toy_Door_DockLocker", "note_label": "V31_Toy_Note_DockLocker",
        "map": "/Game/Maps/L_Act1_Wangchao", "world_loc": [-742.0, 257.0, 118.0],
        "closed_yaw": 0.0, "open_yaw_delta": 78.0,
    })

    spawn_toy(sm_door, "V31_Toy_Door_QuartersDrawer", ["V31_Toy_Door"], (-297.0, 795.0, 96.0), (0, 0, 90), movable=True)
    spawn_toy(sm_note, "V31_Toy_Note_QuartersDrawer", ["V31_Toy_Note"], (-298.2, 817.0, 98.0), (0, 0, 90))
    manifest["world_toys"]["cabinet_doors"].append({
        "label": "V31_Toy_Door_QuartersDrawer", "note_label": "V31_Toy_Note_QuartersDrawer",
        "map": "/Game/Maps/L_Act1_Wangchao", "world_loc": [-297.0, 795.0, 96.0],
        "closed_yaw": 90.0, "open_yaw_delta": 78.0,
    })

    # 2 Orbital FM Radios
    spawn_toy(sm_radio, "V31_Toy_Radio_Quarters", ["V31_Toy_Radio"], (-222.0, 565.0, 80.0), (0, 0, 75))
    manifest["world_toys"]["radios"].append({
        "label": "V31_Toy_Radio_Quarters", "map": "/Game/Maps/L_Act1_Wangchao",
        "world_loc": [-222.0, 565.0, 80.0],
    })

    spawn_toy(sm_radio, "V31_Toy_Radio_Commons", ["V31_Toy_Radio"], (64.0, -322.0, 96.0), (0, 0, 168))
    manifest["world_toys"]["radios"].append({
        "label": "V31_Toy_Radio_Commons", "map": "/Game/Maps/L_Act1_Wangchao",
        "world_loc": [64.0, -322.0, 96.0],
    })
    require(LEVELS.save_current_level(), "Save L_Act1_Wangchao failed")

    # =========================================================================
    # MAP 2: L_Clinic_Awakening (1 UV clue, 1 lamp switch, 1 cabinet door)
    # =========================================================================
    require(LEVELS.load_level("/Game/Maps/L_Clinic_Awakening"), "Load L_Clinic_Awakening failed")
    clear_v31_actors()
    cmap = {a.get_actor_label(): a for a in ACTORS.get_all_level_actors()}

    spawn_uv_decal(uv_mis["V31_UV_ClinicCoolant"], "V31_UV_ClinicCoolant", "uv_clinic",
                   (-118.0, 386.5, 132.0), (0, 0, 90), (18, 34, 34))
    manifest["uv_clues"].append({
        "label": "V31_UV_ClinicCoolant", "flag": "uv_clinic", "map": "/Game/Maps/L_Clinic_Awakening",
        "world_loc": [-118.0, 386.5, 132.0], "surface_normal": [0, -1, 0],
        "text": "7号苗圃 · 三短一长 · 左手握不住裸缆",
    })

    spawn_toy(sm_switch, "V31_Toy_Lamp_Clinic", ["V31_Toy_Lamp"], (-60.0, 441.0, 132.0), (0, 0, 0))
    p_cli = tag_lights(cmap, ["V30_Clinic_DeskWarmAccent", "P0_MoodLight_MedicalWarmBounce"], "V31_Toy_Lamp_Clinic")
    manifest["world_toys"]["lamp_switches"].append({
        "label": "V31_Toy_Lamp_Clinic", "map": "/Game/Maps/L_Clinic_Awakening",
        "world_loc": [-60.0, 441.0, 132.0], "paired_lights": p_cli,
    })

    spawn_toy(sm_door, "V31_Toy_Door_ClinicCabinet", ["V31_Toy_Door"], (-300.0, 433.5, 118.0), (0, 0, 0), movable=True)
    spawn_toy(sm_note, "V31_Toy_Note_ClinicCabinet", ["V31_Toy_Note"], (-278.0, 434.8, 120.0), (0, 0, 0))
    manifest["world_toys"]["cabinet_doors"].append({
        "label": "V31_Toy_Door_ClinicCabinet", "note_label": "V31_Toy_Note_ClinicCabinet",
        "map": "/Game/Maps/L_Clinic_Awakening", "world_loc": [-300.0, 433.5, 118.0],
        "closed_yaw": 0.0, "open_yaw_delta": 78.0,
    })
    require(LEVELS.save_current_level(), "Save L_Clinic_Awakening failed")

    # =========================================================================
    # MAP 3: L_Medical_Lower (2 UV clues, 1 lamp switch, 1 mist spray button)
    # =========================================================================
    require(LEVELS.load_level("/Game/Maps/L_Medical_Lower"), "Load L_Medical_Lower failed")
    clear_v31_actors()
    mmap = {a.get_actor_label(): a for a in ACTORS.get_all_level_actors()}

    spawn_uv_decal(uv_mis["V31_UV_PumpsWindow"], "V31_UV_PumpsWindow", "uv_pumps",
                   (-785.0, 338.5, 206.0), (0, 0, 90), (18, 46, 24))
    manifest["uv_clues"].append({
        "label": "V31_UV_PumpsWindow", "flag": "uv_pumps", "map": "/Game/Maps/L_Medical_Lower",
        "world_loc": [-785.0, 338.5, 206.0], "surface_normal": [0, -1, 0],
        "text": "V-01 / V-03 间歇泄压窗 3.4s",
    })

    spawn_uv_decal(uv_mis["V31_UV_NurseryStars"], "V31_UV_NurseryStars", "uv_nursery",
                   (558.0, 338.5, 178.0), (0, 0, 90), (18, 44, 28))
    manifest["uv_clues"].append({
        "label": "V31_UV_NurseryStars", "flag": "uv_nursery", "map": "/Game/Maps/L_Medical_Lower",
        "world_loc": [558.0, 338.5, 178.0], "surface_normal": [0, -1, 0],
        "text": "六个人一起走",
    })

    spawn_toy(sm_switch, "V31_Toy_Lamp_NurseryGrow", ["V31_Toy_Lamp"], (230.0, 333.5, 132.0), (0, 0, 0))
    p_grow = tag_lights(mmap, ["V30_Nursery_GrowSpot", "CinemaSpot_GardenHeroGold"], "V31_Toy_Lamp_NurseryGrow")
    manifest["world_toys"]["lamp_switches"].append({
        "label": "V31_Toy_Lamp_NurseryGrow", "map": "/Game/Maps/L_Medical_Lower",
        "world_loc": [230.0, 333.5, 132.0], "paired_lights": p_grow,
    })

    spawn_toy(sm_mist, "V31_Toy_Mist_Nursery", ["V31_Toy_Mist"], (182.0, 238.5, 76.0), (0, 0, 0))
    manifest["world_toys"]["mist_buttons"].append({
        "label": "V31_Toy_Mist_Nursery", "map": "/Game/Maps/L_Medical_Lower",
        "world_loc": [182.0, 238.5, 76.0], "planter_center": [145.0, 274.0, 96.0],
    })
    require(LEVELS.save_current_level(), "Save L_Medical_Lower failed")

    # =========================================================================
    # MAP 4: L_Relay_Upper (1 UV clue, 2 lamp switches, 1 cabinet door)
    # =========================================================================
    require(LEVELS.load_level("/Game/Maps/L_Relay_Upper"), "Load L_Relay_Upper failed")
    clear_v31_actors()
    rmap = {a.get_actor_label(): a for a in ACTORS.get_all_level_actors()}

    spawn_uv_decal(uv_mis["V31_UV_ArchiveSeal"], "V31_UV_ArchiveSeal", "uv_archive",
                   (28.0, -338.5, 146.0), (0, 0, -90), (18, 34, 34))
    manifest["uv_clues"].append({
        "label": "V31_UV_ArchiveSeal", "flag": "uv_archive", "map": "/Game/Maps/L_Relay_Upper",
        "world_loc": [28.0, -338.5, 146.0], "surface_normal": [0, 1, 0],
        "text": "00:17 原盘拆封 · 08.0s 童声保护界",
    })

    spawn_toy(sm_switch, "V31_Toy_Lamp_Archive", ["V31_Toy_Lamp"], (225.0, -339.5, 132.0), (0, 0, 180))
    p_arc = tag_lights(rmap, ["CC0_Spot_ArchiveWarmKey", "P0_MoodLight_ArchiveWarmDeskGlow"], "V31_Toy_Lamp_Archive")
    manifest["world_toys"]["lamp_switches"].append({
        "label": "V31_Toy_Lamp_Archive", "map": "/Game/Maps/L_Relay_Upper",
        "world_loc": [225.0, -339.5, 132.0], "paired_lights": p_arc,
    })

    spawn_toy(sm_switch, "V31_Toy_Lamp_Lift", ["V31_Toy_Lamp"], (-365.0, 339.5, 134.0), (0, 0, 0))
    p_lift = tag_lights(rmap, ["CC0_Spot_LiftAmberRake", "LiftOverhead"], "V31_Toy_Lamp_Lift")
    manifest["world_toys"]["lamp_switches"].append({
        "label": "V31_Toy_Lamp_Lift", "map": "/Game/Maps/L_Relay_Upper",
        "world_loc": [-365.0, 339.5, 134.0], "paired_lights": p_lift,
    })

    spawn_toy(sm_door, "V31_Toy_Door_ArchiveCabinet", ["V31_Toy_Door"], (530.0, 338.0, 118.0), (0, 0, 0), movable=True)
    spawn_toy(sm_note, "V31_Toy_Note_ArchiveCabinet", ["V31_Toy_Note"], (552.0, 339.2, 120.0), (0, 0, 0))
    manifest["world_toys"]["cabinet_doors"].append({
        "label": "V31_Toy_Door_ArchiveCabinet", "note_label": "V31_Toy_Note_ArchiveCabinet",
        "map": "/Game/Maps/L_Relay_Upper", "world_loc": [530.0, 338.0, 118.0],
        "closed_yaw": 0.0, "open_yaw_delta": 78.0,
    })
    require(LEVELS.save_current_level(), "Save L_Relay_Upper failed")

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    ue.log(f"V31_UV_CLUES_AND_TOYS_OK -> {REPORT}")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise
