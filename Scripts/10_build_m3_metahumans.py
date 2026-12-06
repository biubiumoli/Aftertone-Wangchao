"""UE 5.8 Editor Python: Build genuine 4K MetaHuman Blueprints for M3 cast!

Creates native East Asian UE 5.8 MetaHumans matching 4K BP_CenYao quality:
  1. BP_LiangQiu  (保育员梁秋, 172.0 cm, Aoi+Tuya+Sook-ja+Vivian, LowPonytail Groom, damp teal outfit)
  2. BP_XiaoSui   (小穗, 141.5 cm, Aoi+Aera+Vivian youthful blend, BobBangs Groom, warm ivory/teal outfit)
  3. BP_NurseryBoy (苗圃男童原型, 138.0 cm, Kelvin+Aoi+Tuya blend, Short Clean Groom, warm mustard/slate outfit)

Uses UE 5.8 MetaHumanCharacterEditorSubsystem:
  - Always authors & saves native MHC_<Name> preview assets locally first.
  - When AFTERTONE_ALLOW_METAHUMAN_CLOUD=1 (or when DNA + HiRes textures already exist),
    runs request_auto_rigging + request_texture_sources + build_meta_human (HIGH/CINEMATIC)
    and polishes Groom strands & LOD0 defaults identically to BP_CenYao!
"""
import json
import math
import os
from pathlib import Path

import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
REPORT = ROOT / "Saved/M1Build/10_m3_metahumans.json"
PRESETS = "/MetaHumanCharacter/Optional/Presets"
GROOM = "/MetaHumanCharacter/Optional/Grooms/Bindings/"
LIB = ue.EditorAssetLibrary

SPECS = [
    {
        "name": "LiangQiu",
        "base_preset": "Aoi",
        "blend": {"Aoi": 0.42, "Tuya": 0.30, "Sook-ja": 0.18, "Vivian": 0.10},
        "height_cm": 172.0,
        "skin_uv": (0.20, 0.24),
        "face_tex": 17,
        "hair": GROOM + "Hair/WI_Hair_S_LowPonytail",
        "brows": GROOM + "Eyebrows/WI_Eyebrows_M_Natural",
        "lashes": GROOM + "Eyelashes/WI_Eyelashes_S_Fine",
        "hair_pigment": {"Melanin": 0.94, "Redness": 0.02, "Roughness": 0.30},
        "outfit_colors": {
            "PrimaryColorShirt": (0.045, 0.145, 0.155),
            "SecondaryColorShirt": (0.065, 0.195, 0.205),
            "PrimaryColorShort": (0.045, 0.055, 0.065),
        },
    },
    {
        "name": "XiaoSui",
        "base_preset": "Aoi",
        "blend": {"Aoi": 0.55, "Aera": 0.30, "Vivian": 0.15},
        "height_cm": 141.5,
        "skin_uv": (0.15, 0.18),
        "face_tex": 17,
        "hair": GROOM + "Hair/WI_Hair_M_BobBangs",
        "brows": GROOM + "Eyebrows/WI_Eyebrows_S_Thin",
        "lashes": GROOM + "Eyelashes/WI_Eyelashes_S_Fine",
        "hair_pigment": {"Melanin": 0.98, "Redness": 0.01, "Roughness": 0.24},
        "outfit_colors": {
            "PrimaryColorShirt": (0.58, 0.44, 0.24),
            "SecondaryColorShirt": (0.36, 0.26, 0.14),
            "PrimaryColorShort": (0.08, 0.14, 0.18),
        },
    },
    {
        "name": "NurseryBoy",
        "base_preset": "Tuya",
        "blend": {"Tuya": 0.45, "Aoi": 0.35, "Kelvin": 0.20},
        "height_cm": 138.0,
        "skin_uv": (0.19, 0.22),
        "face_tex": 17,
        "hair": GROOM + "Hair/WI_Hair_S_Clean",
        "brows": GROOM + "Eyebrows/WI_Eyebrows_M_Natural",
        "lashes": GROOM + "Eyelashes/WI_Eyelashes_S_Fine",
        "hair_pigment": {"Melanin": 0.97, "Redness": 0.01, "Roughness": 0.28},
        "outfit_colors": {
            "PrimaryColorShirt": (0.14, 0.24, 0.30),
            "SecondaryColorShirt": (0.20, 0.32, 0.38),
            "PrimaryColorShort": (0.06, 0.07, 0.08),
        },
    },
]


def load_typed(path, cls):
    obj = LIB.load_asset(path)
    if not isinstance(obj, cls):
        raise RuntimeError(f"Expected {cls.__name__} at {path}, got {obj}")
    return obj


def save(obj):
    if not LIB.save_loaded_asset(obj, only_if_is_dirty=False):
        raise RuntimeError("Failed to save " + obj.get_path_name())


def blend_face(sub, blend_dict):
    out = [0.0] * 1397
    for name, w in blend_dict.items():
        preset = load_typed(f"{PRESETS}/{name}.{name}", ue.MetaHumanCharacter)
        opened = sub.try_add_object_to_edit(preset)
        try:
            coeffs = sub.get_face_model_coefficients(preset)
            for i, c in enumerate(coeffs):
                out[i] += w * c
        finally:
            if opened:
                sub.remove_object_to_edit(preset)
    return out


def find_wi(preferred_path, fallback_substr):
    if LIB.does_asset_exist(preferred_path):
        return load_typed(preferred_path, ue.MetaHumanWardrobeItem)
    folder = preferred_path.rsplit("/", 1)[0]
    for ap in LIB.list_assets(folder, recursive=False):
        if fallback_substr.lower() in ap.lower() and "/WI_" in ap:
            return load_typed(ap.split(".")[0], ue.MetaHumanWardrobeItem)
    for ap in LIB.list_assets(folder, recursive=False):
        if "/WI_" in ap:
            return load_typed(ap.split(".")[0], ue.MetaHumanWardrobeItem)
    raise RuntimeError(f"No WardrobeItem found near {preferred_path}")


def polish_assembled_bp(bp_path):
    bp = load_typed(bp_path, ue.Blueprint)
    subsys = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
    data_lib = ue.SubobjectDataBlueprintFunctionLibrary
    bp.modify()
    for handle in subsys.k2_gather_subobject_data_for_blueprint(bp):
        data = data_lib.get_data(handle)
        name = str(data_lib.get_variable_name(data))
        comp = data_lib.get_object_for_blueprint(data, bp) or data_lib.get_associated_object(data)
        if not isinstance(comp, ue.ActorComponent) or comp.get_outermost() != bp.get_outermost():
            continue
        if isinstance(comp, ue.GroomComponent) and comp.groom_asset:
            gname = comp.groom_asset.get_name().lower()
            comp.modify()
            if "peachfuzz" in gname or name.lower() == "fuzz":
                comp.set_visibility(False)
                comp.set_hidden_in_game(True)
                comp.set_cast_shadow(False)
            elif "eyebrows" in gname or "eyelashes" in gname:
                comp.set_cast_shadow(False)
            else:
                # Disable hair physics solver for rock-solid zero-jitter real-time rendering
                try:
                    settings = comp.get_editor_property("simulation_settings").copy()
                    solver = settings.get_editor_property("solver_settings").copy()
                    solver.set_editor_property("enable_simulation", False)
                    settings.set_editor_property("solver_settings", solver)
                    settings.set_editor_property("override_settings", True)
                    comp.set_editor_property("simulation_settings", settings)
                except Exception:
                    pass
            try:
                comp.set_editor_property("use_cards", False)
            except Exception:
                pass
        elif isinstance(comp, ue.LODSyncComponent):
            comp.modify()
            comp.set_editor_property("forced_lod", 0)
    ue.BlueprintEditorLibrary.compile_blueprint(bp)
    save(bp)


def build_one(sub, spec, allow_cloud):
    name = spec["name"]
    author_dir = f"/Game/Characters/{name}"
    char_path = f"{author_dir}/MHC_{name}"
    bp_path = f"/Game/MetaHumans/{name}/BP_{name}"
    LIB.make_directory(author_dir)

    if LIB.does_asset_exist(char_path):
        char = load_typed(char_path, ue.MetaHumanCharacter)
        fresh = False
    else:
        char = LIB.duplicate_asset(f"{PRESETS}/{spec['base_preset']}.{spec['base_preset']}", char_path)
        fresh = True

    if not sub.is_object_added_for_editing(char):
        if not sub.try_add_object_to_edit(char):
            raise RuntimeError(f"Cannot edit {char_path}")

    info = {"name": name, "char_path": char_path, "bp_path": bp_path}
    try:
        if fresh:
            coeffs = blend_face(sub, spec["blend"])
            sub.set_face_model_coefficients(char, coeffs)
            sub.commit_face_state(char)

            constraints = sub.get_body_constraints(char, False)
            updated = []
            for c in constraints:
                if str(c.name) == "Height":
                    c.is_active = True
                    c.target_measurement = max(c.min_measurement, min(c.max_measurement, spec["height_cm"]))
                    info["height_cm"] = round(float(c.target_measurement), 1)
                updated.append(c)
            sub.set_body_constraints(char, updated)
            sub.commit_body_state(char)

            skin = char.skin_settings.copy()
            skin.skin.u, skin.skin.v = spec["skin_uv"]
            skin.skin.roughness = 0.94
            skin.skin.face_texture_index = spec["face_tex"]
            skin.skin.body_texture_index = 1
            char.preview_material_type = ue.MetaHumanCharacterSkinPreviewMaterial.EDITABLE
            sub.commit_skin_settings(char, skin)

            eyes = char.eyes_settings.copy()
            for eye in (eyes.eye_left, eyes.eye_right):
                eye.iris.primary_color_u, eye.iris.primary_color_v = 0.10, 0.24
                eye.iris.secondary_color_u, eye.iris.secondary_color_v = 0.14, 0.30
                eye.iris.global_tint = ue.LinearColor(0.32, 0.19, 0.12, 1.0)
            sub.commit_eyes_settings(char, eyes)

            viewport = char.get_editor_property("viewport_settings")
            viewport.always_use_hair_cards = False
            char.set_editor_property("viewport_settings", viewport)

            coll = sub.get_preview_collection(char)
            inst = coll.default_instance
            items = {
                "Hair": find_wi(spec["hair"], "Bob" if "Bob" in spec["hair"] else "Clean"),
                "Eyebrows": find_wi(spec["brows"], "Natural"),
                "Eyelashes": find_wi(spec["lashes"], "Fine"),
                "Outfits": load_typed("/MetaHumanCharacter/Optional/Clothing/WI_DefaultGarment", ue.MetaHumanWardrobeItem),
            }
            keys = {}
            for slot, item in items.items():
                k = coll.try_add_item_from_wardrobe_item(slot, item)
                if k is not None:
                    inst.set_single_slot_selection(slot, k)
                    keys[slot] = k
            sub.on_edit_preview_collection(char)
            sub.assemble_for_preview(char)

            colors = {
                "Hair": spec["hair_pigment"],
                "Eyebrows": spec["hair_pigment"],
                "Outfits": spec["outfit_colors"],
            }
            for slot, settings in colors.items():
                if slot not in keys:
                    continue
                vals = {str(p.name): p for p in inst.get_instance_parameters(ue.MetaHumanPaletteItemPath(item_key=keys[slot]))}
                for pname, pval in settings.items():
                    if pname not in vals:
                        continue
                    if isinstance(pval, tuple):
                        vals[pname].set_color(ue.LinearColor(*pval, 1.0))
                    else:
                        vals[pname].set_float(pval)
            sub.on_edit_preview_collection(char)
            sub.assemble_for_preview(char)
            save(char)
            info["fresh_authored"] = True

        # Request Epic cloud auto-rig + high-res textures if enabled
        if allow_cloud:
            if not bool(char.get_editor_property("bHasFaceDNABlendshapes")):
                rig = ue.MetaHumanCharacterAutoRiggingRequestParams()
                rig.blocking = True
                rig.report_progress = False
                rig.rig_type = ue.MetaHumanRigType.JOINTS_AND_BLEND_SHAPES
                sub.request_auto_rigging(char, rig)
                save(char)
            if not bool(char.has_high_resolution_textures):
                tex = ue.MetaHumanCharacterTextureRequestParams()
                tex.blocking = True
                tex.report_progress = False
                sub.request_texture_sources(char, tex)
                save(char)

        has_dna = bool(char.get_editor_property("bHasFaceDNABlendshapes"))
        has_tex = bool(char.has_high_resolution_textures)
        can_b = bool(sub.can_build_meta_human(char))
        info.update(has_dna=has_dna, has_hires_tex=has_tex, can_build=can_b)

        if has_dna and has_tex and can_b:
            # Wipe any broken empty shell folder from prior -NullRHI attempt so GPU TextureGraph builds fresh!
            mh_dir = f"/Game/MetaHumans/{name}"
            if LIB.does_directory_exist(mh_dir) and not LIB.does_asset_exist(f"{mh_dir}/Face/SKM_MHC_{name}_FaceMesh"):
                for ap in LIB.list_assets(mh_dir, recursive=True, include_folder=False):
                    LIB.delete_asset(ap)
            params = ue.MetaHumanCharacterEditorBuildParameters()
            params.pipeline_type = ue.MetaHumanDefaultPipelineType.CINEMATIC
            params.pipeline_quality = ue.MetaHumanQualityLevel.HIGH
            params.absolute_build_path = "/Game/MetaHumans"
            params.common_folder_path = "/Game/MetaHumans/Common"
            params.name_override = name
            params.enable_wardrobe_item_validation = False
            sub.build_meta_human(char, params)
            face_ok = LIB.does_asset_exist(f"{mh_dir}/Face/SKM_MHC_{name}_FaceMesh")
            body_ok = LIB.does_asset_exist(f"{mh_dir}/Body/SKM_MHC_{name}_BodyMesh")
            if LIB.does_asset_exist(bp_path) and face_ok and body_ok:
                polish_assembled_bp(bp_path)
                LIB.save_directory(mh_dir, only_if_is_dirty=False, recursive=True)
                info["status"] = "assembled_4k_verified"
                info["face_mesh"] = f"{mh_dir}/Face/SKM_MHC_{name}_FaceMesh"
                info["body_mesh"] = f"{mh_dir}/Body/SKM_MHC_{name}_BodyMesh"
            else:
                raise RuntimeError(f"{name}: MetaHuman build incomplete (bp={LIB.does_asset_exist(bp_path)}, face={face_ok}, body={body_ok})")
        else:
            info["status"] = "preview_only_needs_epic_cloud"
    finally:
        if sub.is_object_added_for_editing(char):
            sub.remove_object_to_edit(char)
    return info


def main():
    allow_cloud = os.environ.get("AFTERTONE_ALLOW_METAHUMAN_CLOUD", "0") == "1"
    sub = ue.get_editor_subsystem(ue.MetaHumanCharacterEditorSubsystem)
    results = []
    for spec in SPECS:
        results.append(build_one(sub, spec, allow_cloud))
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps({"allow_cloud": allow_cloud, "characters": results}, indent=2, ensure_ascii=False), encoding="utf-8")
    ue.log("M3 MetaHumans report: " + json.dumps(results, ensure_ascii=False))
    if os.environ.get("AFTERTONE_QUIT_AFTER_MH", "0") == "1":
        try:
            ue.SystemLibrary.execute_console_command(None, "QUIT_EDITOR")
        except Exception:
            pass


if __name__ == "__main__":
    main()
