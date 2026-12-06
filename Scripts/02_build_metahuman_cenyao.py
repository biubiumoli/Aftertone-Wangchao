"""UE 5.8 editor Python. Native preset blend and fitted wardrobe. Explicit Epic cloud opt-in via environment.

Preview-only builds save the editable character. The subsystem's level preview actor is
transient, so only a real assembled Blueprint is placed and advertised to Sequencer.

Manual Epic service recovery after preview_only:
  Open /Game/Characters/CenYao/MHC_CenYao in MetaHuman Creator and sign in.
  Run Create Full Rig and Download Texture Sources, wait for both, save and close
  the character editor. Rerun phase 02 with the default (offline) environment.
  Phase 02 consumes that rig and those textures, performs Assemble, and places CenYao.
  Leave the Assemble button to phase 02 so the Blueprint has verifiable provenance.
"""
import hashlib
import json
import math
import os
import shutil
from pathlib import Path
import sys

import unreal as ue

ROOT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
if ROOT != Path(__file__).resolve().parents[1]:
    raise RuntimeError("Open AftertoneUE before running phase 02.")
sys.path.insert(0, str(ROOT / "Scripts"))
from cenyao_wardrobe import make_jacket
from jacket_materials import assign as assign_materials

RAW = ROOT / "RawAssets"
PRESETS = "/MetaHumanCharacter/Optional/Presets"
BLEND = {"Vivian": .50, "Aera": .30, "Tuya": .10, "Jelena": .10}
TARGET_CM = {"Height": 166.5, "Chest": 83.5, "Underbust": 72., "Waist": 66., "Hip": 92., "Inseam": 73.}
SEQUENCE = "/Game/Cinematics/SEQ_CenYao_Awakening"
WARDROBE = RAW / "Wardrobe"
AUTHOR = "/Game/Characters/CenYao"
CHARACTER = AUTHOR + "/MHC_CenYao"
BP = "/Game/MetaHumans/CenYao/BP_CenYao"
LEVEL = "/Game/Maps/L_Clinic_Awakening"
STATE_FILE = ROOT / "Saved/M1Build/02_metahuman.json"
GROOM = "/MetaHumanCharacter/Optional/Grooms/Bindings/"
WEAR = {
    "Hair": GROOM + "Hair/WI_Hair_M_SideSweptFringe",
    "Eyebrows": GROOM + "Eyebrows/WI_Eyebrows_M_Natural",
    "Eyelashes": GROOM + "Eyelashes/WI_Eyelashes_S_Fine",
    "Outfits": "/MetaHumanCharacter/Optional/Clothing/WI_DefaultGarment",
}
PIGMENT = {"Hair": {"Melanin": .98, "Redness": .01, "Roughness": .26},
           "Eyebrows": {"Melanin": .98, "Redness": .01, "Roughness": .28}}
LIB = ue.EditorAssetLibrary
STAMP = "Aftertone_M1_Input"
OWNER = "Aftertone_M1_Character"
MANUAL_RECOVERY = (f"Open {CHARACTER} in MetaHuman Creator and sign in. Use Create Full Rig "
                   "and Download Texture Sources. Wait for both operations, save and close the character "
                   "editor, then rerun phase 02 with cloud disabled. Phase 02 performs Assemble and places CenYao.")
STATE = {"status": "running", "sequence_ready": False, "character_asset": CHARACTER,
         "map": LEVEL, "cloud_requested": os.environ.get("AFTERTONE_ALLOW_METAHUMAN_CLOUD") == "1"}


def report(status, **details):
    STATE.update(status=status, **details)
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(STATE, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(STATE_FILE)
    ue.log("CenYao M1 | " + status + " | " + str(STATE_FILE))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path, cls):
    obj = LIB.load_asset(path)
    if not isinstance(obj, cls):
        raise RuntimeError(f"Expected {cls.__name__} at {path}, got {obj}")
    return obj


def save(obj):
    if not LIB.save_loaded_asset(obj, only_if_is_dirty=False):
        raise RuntimeError("Failed to save " + obj.get_path_name())


def static_fbx(file, folder):
    path = folder + "/" + file.stem
    sha = digest(file)
    if LIB.does_asset_exist(path):
        obj = load(path, ue.StaticMesh)
        if LIB.get_metadata_tag(obj, STAMP) != sha:
            raise RuntimeError(f"Source/asset fingerprint mismatch at {path}. Preserve or move the existing import before rebuilding.")
        return obj
    ui = ue.FbxImportUI()
    ui.automated_import_should_detect_type = False
    ui.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH
    ui.import_as_skeletal = False
    ui.import_animations = False
    ui.import_materials = False
    ui.import_textures = False
    ui.texture_import_data.material_search_location = ue.MaterialSearchLocation.LOCAL
    ui.override_full_name = True
    mesh = ui.static_mesh_import_data
    mesh.combine_meshes = True
    mesh.auto_generate_collision = False
    mesh.remove_degenerates = False
    mesh.build_nanite = False
    mesh.vertex_color_import_option = ue.VertexColorImportOption.REPLACE
    mesh.normal_import_method = ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    mesh.transform_vertex_to_absolute = True
    mesh.convert_scene = False
    mesh.set_editor_property("coordinate_system_policy", ue.CoordinateSystemPolicy.KEEP_XYZ_AXES)
    mesh.force_front_x_axis = False
    mesh.convert_scene_unit = True
    mesh.import_uniform_scale = 1.0
    mesh.import_translation = ue.Vector(0, 0, 0)
    mesh.import_rotation = ue.Rotator()
    mesh.generate_lightmap_u_vs = False
    task = ue.AssetImportTask()
    task.filename, task.destination_path, task.destination_name = str(file), folder, file.stem
    task.factory, task.options = ue.FbxFactory(), ui
    task.automated, task.save = True, False
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    cvar = "Interchange.FeatureFlags.Import.FBX"
    prior = ue.SystemLibrary.get_console_variable_bool_value(cvar)
    try:
        ue.SystemLibrary.execute_console_command(world, cvar + " 0")
        ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    finally:
        ue.SystemLibrary.execute_console_command(world, cvar + (" 1" if prior else " 0"))
    obj = load(path, ue.StaticMesh)
    LIB.set_metadata_tag(obj, STAMP, sha)
    save(obj)
    return obj


def native_coefficients(sub):
    blended = [0.] * 1397
    for name, weight in BLEND.items():
        preset = load(f"{PRESETS}/{name}.{name}", ue.MetaHumanCharacter)
        already_open = sub.is_object_added_for_editing(preset)
        if not already_open and not sub.try_add_object_to_edit(preset):
            raise RuntimeError(f"Cannot read native preset {name}")
        try:
            coefficients = sub.get_face_model_coefficients(preset)
            if len(coefficients) != len(blended) or not all(map(math.isfinite, coefficients)):
                raise ValueError(f"Unexpected native face basis for {name}")
            for i,c in enumerate(coefficients):
                blended[i] += weight*c
        finally:
            if not already_open:
                sub.remove_object_to_edit(preset)
    return blended


def shape(sub, char, coefficients):
    sub.set_face_model_coefficients(char, coefficients)
    sub.commit_face_state(char)
    actual = sub.get_face_model_coefficients(char)
    if len(actual)!=1397 or max(abs(a-b) for a,b in zip(actual,coefficients))>1e-4:
        raise RuntimeError("Native face coefficients failed readback")
    constraints = sub.get_body_constraints(char, False)
    chosen = {}
    updated = []
    for c in constraints:
        name = str(c.name)
        if name in TARGET_CM:
            c.is_active = True
            c.target_measurement = max(c.min_measurement,min(c.max_measurement,TARGET_CM[name]))
            chosen[name] = float(c.target_measurement)
        updated.append(c)
    if "Height" not in chosen:
        raise ValueError("Vivian has no parametric height constraint")
    sub.set_body_constraints(char, updated)
    sub.commit_body_state(char)
    readback = {str(c.name): float(c.target_measurement) for c in sub.get_body_constraints(char, False)
                if str(c.name) in chosen}
    assert abs(readback["Height"] - 166.5) < 1.5, f"Unexpected height readback: {readback['Height']} cm"
    STATE["native_shape"] = {"coefficients":len(actual),"blend":BLEND,"requested_cm":TARGET_CM,
                             "clamped_targets_cm":chosen,
                             "solver_readback_cm":readback}


def clear_generated():
    levels = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    if not levels.load_level(LEVEL):
        raise RuntimeError(f"Could not open {LEVEL} to release old actor bindings")
    for actor in actors.get_all_level_actors():
        if actor.get_actor_label()=="CenYao" and not actors.destroy_actor(actor):
            raise RuntimeError("Failed to remove old clinic CenYao actor")
    if not levels.save_current_level():
        raise RuntimeError("Failed to save released clinic bindings")
    if LIB.does_asset_exist(SEQUENCE) and not LIB.delete_asset(SEQUENCE):
        raise RuntimeError("Could not release old awakening sequence")
    assembled = BP.rsplit("/",1)[0]
    if LIB.does_directory_exist(assembled) and not LIB.delete_directory(assembled):
        raise RuntimeError("Could not remove old assembled CenYao")


def clear_fits():
    folder=AUTHOR+"/Wardrobe/"
    for path in LIB.list_assets(folder, recursive=False, include_folder=True):
        directory=str(path).rstrip("/")
        if directory.startswith(folder+"Fit_") and LIB.does_directory_exist(directory):
            for asset in LIB.list_assets(directory, recursive=True, include_folder=False):
                LIB.delete_asset(asset)
            if not LIB.delete_directory(directory):
                if LIB.does_asset_exist(CHARACTER):
                    raise RuntimeError(f"Could not remove {directory} while {CHARACTER} exists")
                stale = ROOT / "Content/Characters/CenYao/Wardrobe" / Path(directory).name
                if stale.exists():
                    shutil.rmtree(stale)


def look(sub, char, jacket):
    skin = char.skin_settings.copy()
    skin.skin.u, skin.skin.v = 0.17, 0.20
    skin.skin.roughness, skin.skin.face_texture_index, skin.skin.body_texture_index = 0.96, 17, 1
    # The native skin accent controls are centered at 0.5. Use a small localized
    # change in complexion under the eyes, keeping the lash line independent.
    skin.accents.under_eye.lightness = 0.47
    skin.accents.under_eye.saturation = 0.48
    skin.accents.under_eye.redness = 0.51
    skin.freckles.mask = ue.MetaHumanCharacterFrecklesMask.TYPE1
    skin.freckles.density, skin.freckles.strength = 0.10, 0.08
    char.preview_material_type = ue.MetaHumanCharacterSkinPreviewMaterial.EDITABLE
    sub.commit_skin_settings(char, skin)
    eyes = char.eyes_settings.copy()
    for eye in (eyes.eye_left, eyes.eye_right):
        eye.iris.primary_color_u, eye.iris.primary_color_v = 0.10, 0.24
        eye.iris.secondary_color_u, eye.iris.secondary_color_v = 0.14, 0.30
        eye.iris.global_tint = ue.LinearColor(0.36, 0.22, 0.14, 1)
    sub.commit_eyes_settings(char, eyes)
    viewport = char.get_editor_property("viewport_settings")
    viewport.always_use_hair_cards = False
    char.set_editor_property("viewport_settings", viewport)

    coll = sub.get_preview_collection(char)
    inst = coll.default_instance
    items = {slot: load(asset, ue.MetaHumanWardrobeItem) for slot, asset in WEAR.items()}
    items["SkeletalMesh"] = jacket
    keys = {}
    for slot, item in items.items():
        key = coll.try_add_item_from_wardrobe_item(slot, item)
        if key is None:
            raise RuntimeError(f"Unable to register {item.get_name()} in {slot}")
        inst.set_single_slot_selection(slot, key)
        keys[slot] = key
    sub.on_edit_preview_collection(char)
    sub.assemble_for_preview(char)
    colors = {**PIGMENT,
              "Outfits": {"PrimaryColorShirt": (0.028, 0.031, 0.035),
                          "SecondaryColorShirt": (0.045, 0.047, 0.050),
                          "PrimaryColorShort": (0.030, 0.034, 0.038)}}
    for slot, settings in colors.items():
        values = {str(p.name): p for p in inst.get_instance_parameters(ue.MetaHumanPaletteItemPath(item_key=keys[slot]))}
        for name, value in settings.items():
            p = values[name]
            ok = p.set_color(ue.LinearColor(*value, 1)) if isinstance(value, tuple) else p.set_float(value)
            if not ok:
                raise RuntimeError(f"Failed to set {slot}.{name}")
    sub.on_edit_preview_collection(char)
    sub.assemble_for_preview(char)
    selected = {str(row.selection.slot_name): row.selection.selected_item for row in
                char.internal_collection.default_instance.get_slot_selection_data()}
    for slot, key in keys.items():
        if slot not in selected or not selected[slot].references_same_asset(key):
            raise RuntimeError(f"Preview edit was not committed to the character's {slot} slot")
    STATE["wardrobe"] = {k: v.get_path_name() for k, v in items.items()}


def polish_groom_assets():
    folder = BP.rsplit("/", 1)[0] + "/Grooms"
    hair = load(folder + "/Hair_M_SideSweptFringe", ue.GroomAsset)
    groups = [g.copy() for g in hair.get_editor_property("hair_groups_physics")]
    if not groups:
        raise RuntimeError("Side-swept hair has no physics groups")
    for group in groups:
        solver = group.get_editor_property("solver_settings").copy()
        solver.set_editor_property("enable_simulation", False)
        group.set_editor_property("solver_settings", solver)
    hair.set_editor_property("hair_groups_physics", groups)
    if any(g.get_editor_property("solver_settings").get_editor_property("enable_simulation")
           for g in hair.get_editor_property("hair_groups_physics")):
        raise RuntimeError("Side-swept hair solver writeback failed")
    # Full root coverage on crown parting (eliminates bald-spot glare) while keeping fine wispy bang tips.
    try:
        rgroups = [g.copy() for g in hair.get_editor_property("hair_groups_rendering")]
        for i, rg in enumerate(rgroups):
            gs = rg.get_editor_property("geometry_settings").copy()
            for prop, val in (("hair_width", 0.0115), ("hair_width_override", True),
                              ("hair_root_scale", 1.70), ("hair_tip_scale", 0.40)):
                try:
                    gs.set_editor_property(prop, val)
                except Exception as exc:
                    ue.log_warning(f"Hair geometry_settings.{prop} skipped: {exc}")
            rg.set_editor_property("geometry_settings", gs)
            ss = rg.get_editor_property("shadow_settings").copy()
            for prop, val in (("hair_shadow_density", 0.85), ("hair_raytracing_radius_scale", 1.0)):
                try:
                    ss.set_editor_property(prop, val)
                except Exception as exc:
                    ue.log_warning(f"Hair shadow_settings.{prop} skipped: {exc}")
            rg.set_editor_property("shadow_settings", ss)
        hair.set_editor_property("hair_groups_rendering", rgroups)
        g0 = hair.get_editor_property("hair_groups_rendering")[0]
        ue.log(f"Hair_M_SideSweptFringe tuned: width={g0.get_editor_property('geometry_settings').get_editor_property('hair_width'):.4f}, "
               f"root={g0.get_editor_property('geometry_settings').get_editor_property('hair_root_scale'):.2f}, "
               f"tip={g0.get_editor_property('geometry_settings').get_editor_property('hair_tip_scale'):.2f}, "
               f"shadow_density={g0.get_editor_property('shadow_settings').get_editor_property('hair_shadow_density'):.2f}")
    except Exception as exc:
        ue.log_warning(f"Hair rendering_settings tuning skipped: {exc}")
    save(hair)

    brows = load(folder + "/Eyebrows_M_Natural", ue.GroomAsset)
    groups = [group.copy() for group in brows.get_editor_property("hair_groups_rendering")]
    if not groups:
        raise RuntimeError("Natural eyebrows have no rendering groups")
    for group in groups:
        geometry = group.get_editor_property("geometry_settings").copy()
        geometry.set_editor_property("hair_width", max(geometry.get_editor_property("hair_width"), 0.0085))
        geometry.set_editor_property("hair_width_override", True)
        group.set_editor_property("geometry_settings", geometry)
    brows.set_editor_property("hair_groups_rendering", groups)
    for group in brows.get_editor_property("hair_groups_rendering"):
        geometry = group.get_editor_property("geometry_settings")
        if not geometry.get_editor_property("hair_width_override") or geometry.get_editor_property("hair_width") < 0.0085 - 1e-7:
            raise RuntimeError("Natural eyebrow strand width writeback failed")
    save(brows)
    mel = ue.MaterialEditingLibrary
    # Native palette parameter names differ from their shader parameter names.
    names = {"Melanin": "hairMelanin", "Redness": "hairRedness", "Roughness": "HairRoughness"}
    instances = {"Hair": ["MI_WI_Hair_M_SideSweptFringe_" + suffix for suffix in ("Hair", "Hair_Cards", "Hair_Helmet")],
                 "Eyebrows": ["MI_WI_Eyebrows_M_Natural_" + suffix for suffix in ("Hair", "Facial_Hair")]}
    for slot, assets in instances.items():
        for asset in assets:
            mi = load(folder + "/" + asset, ue.MaterialInstanceConstant)
            available = {str(p).lower() for p in mel.get_scalar_parameter_names(mi)}
            for param, value in PIGMENT[slot].items():
                shader_name = names[param]
                if shader_name.lower() not in available:
                    if asset.endswith("_Hair") and not asset.endswith("_Facial_Hair"):
                        raise RuntimeError(f"Missing strand shader parameter {asset}.{shader_name}")
                    continue
                # UE 5.8's setter returns false even on success. Read the effective value.
                mel.set_material_instance_scalar_parameter_value(mi, shader_name, value)
                if abs(mel.get_material_instance_scalar_parameter_value(mi, shader_name) - value) > 1e-5:
                    raise RuntimeError(f"Pigment readback failed for {asset}.{shader_name}")
            save(mi)


def polish_component(comp, name, jacket, hide):
    if isinstance(comp, ue.GroomComponent) and comp.groom_asset:
        comp.modify()
        gname = comp.groom_asset.get_name().lower()
        if "peachfuzz" in gname or name.lower() == "fuzz":
            # Hide facial peachfuzz Groom to prevent muddy micro-shadow darkening on forehead/cheeks.
            comp.set_visibility(False)
            comp.set_hidden_in_game(True)
            comp.set_cast_shadow(False)
            return False
        if "eyebrows" in gname or "eyelashes" in gname:
            comp.set_cast_shadow(False)
        if "sidesweptfringe" in gname:
            settings = comp.get_editor_property("simulation_settings").copy()
            solver = settings.get_editor_property("solver_settings").copy()
            if (not settings.get_editor_property("override_settings") or
                    solver.get_editor_property("enable_simulation")):
                solver.set_editor_property("enable_simulation", False)
                settings.set_editor_property("solver_settings", solver)
                settings.set_editor_property("override_settings", True)
                comp.set_editor_property("simulation_settings", settings)
                # Editing a placed component can reconstruct its owning actor.
                return True
        if comp.get_editor_property("use_cards"):
            comp.set_editor_property("use_cards", False)
    elif isinstance(comp, ue.LODSyncComponent):
        if comp.get_editor_property("forced_lod") != 0:
            comp.modify()
            comp.set_editor_property("forced_lod", 0)
    elif isinstance(comp, ue.SkeletalMeshComponent):
        mesh = comp.get_skeletal_mesh_asset()
        if name.lower() == "skeletalmesh1" and jacket:
            comp.modify()
            if mesh != jacket:
                comp.set_skeletal_mesh_asset(jacket)
            if comp.get_editor_property("override_materials"):
                comp.set_editor_property("override_materials", [])
        elif mesh and mesh.get_name() == "MHC_CenYao_Outfits":
            comp.modify()
            comp.set_visibility(False)
            comp.set_hidden_in_game(True)
            for index in range(comp.get_num_materials()):
                comp.set_material(index, hide)


def actor_components(actor):
    return {comp.get_name(): comp for comp in actor.get_components_by_class(ue.ActorComponent)}


def polish_blueprint(bp, jacket, hide):
    subsystem = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
    data_lib = ue.SubobjectDataBlueprintFunctionLibrary
    names = set()
    bp.modify()
    for handle in subsystem.k2_gather_subobject_data_for_blueprint(bp):
        data = data_lib.get_data(handle)
        name = str(data_lib.get_variable_name(data))
        if name not in {"Hair", "Eyebrows", "Eyelashes", "Fuzz", "LODSync", "SkeletalMesh", "SkeletalMesh1"}:
            continue
        # For inherited SCS nodes UE creates an override owned by this Blueprint.
        comp = data_lib.get_object_for_blueprint(data, bp) or data_lib.get_associated_object(data)
        if not isinstance(comp, ue.ActorComponent) or comp.get_outermost() != bp.get_outermost():
            continue
        names.add(name)
        if polish_component(comp, name, jacket, hide):
            polish_component(comp, name, jacket, hide)
    ue.BlueprintEditorLibrary.compile_blueprint(bp)
    cdo = ue.get_default_object(LIB.load_blueprint_class(BP))
    cdo.modify()
    for name, comp in actor_components(cdo).items():
        names.add(name)
        if polish_component(comp, name, jacket, hide):
            polish_component(comp, name, jacket, hide)
    if not {"SkeletalMesh", "SkeletalMesh1", "Hair", "LODSync"} <= names:
        raise RuntimeError(f"Could not resolve CenYao Blueprint component defaults: {names}")
    save(bp)


def spawn(bp, token=None, jacket=None):
    levels = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    hide = load("/Game/MetaHumans/Common/Materials/M_Hide", ue.MaterialInterface)
    polish_groom_assets()
    polish_blueprint(bp, jacket, hide)
    if not levels.load_level(LEVEL):
        raise RuntimeError(f"Run phase 01 first. Could not load {LEVEL}")
    matches = [a for a in actors.get_all_level_actors() if a.get_actor_label() == "CenYao"]
    klass = LIB.load_blueprint_class(BP)
    if len(matches)>1 or (matches and matches[0].get_class()!=klass):
        for old in matches:
            if not actors.destroy_actor(old):
                raise RuntimeError("Could not release previous CenYao actor")
        matches=[]
    origin = json.loads((RAW / "Environment/clinic_anchors.json").read_text())["anchors_cm"]["pelvis_supine"]
    actor = matches[0] if matches else actors.spawn_actor_from_class(klass, ue.Vector(*origin), ue.Rotator())
    if not actor:
        raise RuntimeError("Unable to spawn the assembled MetaHuman actor")
    actor.set_actor_label("CenYao")
    actor.modify()
    # Fetch a fresh component for every edit. Construction-script component wrappers
    # captured before property edits can already refer to pending-kill UObjects.
    for name in actor_components(actor):
        comp = actor_components(actor)[name]
        if polish_component(comp, name, jacket, hide):
            polish_component(actor_components(actor)[name], name, jacket, hide)
    meshes = {c.get_name().lower(): c for c in actor.get_components_by_class(ue.SkeletalMeshComponent)}
    required = [meshes.get(name) for name in ("body", "face")]
    if not all(c and c.get_skeletal_mesh_asset() for c in required):
        raise RuntimeError("The assembled actor must include populated Face and Body skeletal components")
    groom_components = [c for c in actor.get_components_by_class(ue.GroomComponent) if c.groom_asset]
    if len(groom_components) < 3:
        raise RuntimeError(f"Expected hair, brow and eyelash groom components, found {len(groom_components)}")
    hair = next((c for c in groom_components if "sidesweptfringe" in c.groom_asset.get_name().lower()), None)
    if not hair:
        raise RuntimeError("Assembled actor lost the side-swept hair groom")
    curve_count = sum(g.get_editor_property("num_curves") for g in hair.groom_asset.get_editor_property("hair_groups_info"))
    lod_zero = [group.get_editor_property("LODs")[0].get_editor_property("geometry_type")
                for group in hair.groom_asset.get_editor_property("HairGroupsLOD")]
    if curve_count <= 0 or ue.GroomGeometryType.STRANDS not in lod_zero:
        raise RuntimeError(f"Hair requires strand curves at LOD 0: {curve_count=}, {lod_zero=}")
    settings = hair.get_editor_property("simulation_settings")
    if (not settings.get_editor_property("override_settings") or
            settings.get_editor_property("solver_settings").get_editor_property("enable_simulation") or
            any(g.get_editor_property("use_cards") for g in groom_components)):
        raise RuntimeError("Placed groom overrides failed readback")
    syncs = actor.get_components_by_class(ue.LODSyncComponent)
    if not syncs or any(sync.get_editor_property("forced_lod") != 0 for sync in syncs):
        raise RuntimeError("Placed LODSync must force LOD 0")
    clothing = meshes["skeletalmesh1"].get_skeletal_mesh_asset()
    if not clothing or "workjacket" not in clothing.get_name().lower() or (jacket and clothing != jacket):
        raise RuntimeError("Assembled actor lost the weighted work jacket")
    outfits = [c for c in meshes.values() if c.get_skeletal_mesh_asset() and
               c.get_skeletal_mesh_asset().get_name() == "MHC_CenYao_Outfits"]
    if (len(outfits) != 1 or outfits[0].is_visible() or not outfits[0].get_editor_property("hidden_in_game")
            or not outfits[0].get_num_materials() or
            any(m != hide for m in outfits[0].get_materials())):
        raise RuntimeError("Default assembled outfit is still visible")
    if not levels.save_current_level():
        raise RuntimeError(f"Failed to save {LEVEL}")
    if token is not None:
        LIB.set_metadata_tag(bp, STAMP, token)
        save(bp)
    return {"actor_label": actor.get_actor_label(), "actor_path": actor.get_path_name(),
            "blueprint": BP, "hair_curves": curve_count, "face_body": [c.get_skeletal_mesh_asset().get_path_name() for c in required],
            "grooms": [c.groom_asset.get_path_name() for c in groom_components]}


def build():
    report("running")
    content = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.engine_plugins_dir())) / "MetaHuman/MetaHumanCharacter/Content/Optional"
    attributes = content/"TextureSynthesis/TS-1.3-F_UE_res-1024_nchr-153/texture_attributes.json"
    attr = json.loads(attributes.read_text())["attributes"]
    STATE["skin_texture_17"] = {k:int(v["values"][17]) for k,v in attr.items()}
    if STATE["skin_texture_17"]["Face Stubble"] != 0:
        raise ValueError("Installed MetaHuman texture 17 is not stubble-free")
    jacket_file,manifest_file=WARDROBE/"CenYao_WorkJacket.fbx",WARDROBE/"jacket.json"
    manifest=json.loads(manifest_file.read_text())
    anchor_file=RAW/"Environment/clinic_anchors.json"
    inputs=[Path(__file__), attributes, jacket_file, manifest_file, anchor_file]
    inputs += [ROOT/"Scripts"/n for n in ("cenyao_wardrobe.py","jacket_materials.py","jacket_fit.py","awakening_pose.py")]
    inputs += [content/"Presets"/(n+".uasset") for n in BLEND]
    inputs += [WARDROBE/f"T_Jacket_Canvas_{suffix}.png" for suffix in ("BC","N","R")]
    token=hashlib.sha256("".join(digest(p) for p in inputs).encode()).hexdigest()
    STATE["fingerprint"]=token
    sub=ue.get_editor_subsystem(ue.MetaHumanCharacterEditorSubsystem)
    char=load(CHARACTER,ue.MetaHumanCharacter) if LIB.does_asset_exist(CHARACTER) else None
    fresh=not char or LIB.get_metadata_tag(char,STAMP)!=token
    if fresh:
        coefficients=native_coefficients(sub)
        for path in WEAR.values():
            load(path,ue.MetaHumanWardrobeItem)
        if char:
            # Keep a package-level backup of the entire original character AND its fitted dependencies.
            # Removing an old fit with live references would invalidate an in-editor duplicate.
            from datetime import datetime
            import shutil
            content_dir=ROOT/"Content"
            archive=ROOT/"Saved/CharacterBackups"/datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            shutil.copytree(content_dir/"Characters/CenYao",archive/"Characters/CenYao")
            STATE["previous_authoring_backup"]=str(archive)
        clear_generated()
        if char:
            if sub.is_object_added_for_editing(char):
                sub.remove_object_to_edit(char)
            if not LIB.delete_asset(CHARACTER):
                raise RuntimeError("Could not replace stale authoring character")
            char = None
            ue.SystemLibrary.collect_garbage()
        clear_fits()
        static_path=AUTHOR+"/Wardrobe/"+jacket_file.stem
        if LIB.does_asset_exist(static_path) and LIB.get_metadata_tag(load(static_path,ue.StaticMesh),STAMP)!=digest(jacket_file):
            if not LIB.delete_asset(static_path):
                raise RuntimeError("Could not replace prior jacket import")
        char=LIB.duplicate_asset(f"{PRESETS}/Vivian.Vivian", CHARACTER)
        if not isinstance(char,ue.MetaHumanCharacter):
            raise RuntimeError("Could not duplicate Vivian into the project")
    if not sub.is_object_added_for_editing(char) and not sub.try_add_object_to_edit(char):
        raise RuntimeError(f"Could not edit {CHARACTER}")
    saved = not fresh
    try:
        if fresh:
            shape(sub,char,coefficients)
            folder=AUTHOR+"/Wardrobe"
            jacket_mesh=static_fbx(jacket_file,folder)
            assign_materials(ue,jacket_mesh,folder,WARDROBE,save)
            STATE["jacket_fit"]={}
            jacket=make_jacket(ue,char,jacket_mesh,manifest,folder+"/Fit_"+token[:10],save,
                               STATE["jacket_fit"],json.loads(anchor_file.read_text())["anchors_cm"])
            look(sub, char, jacket)
            LIB.set_metadata_tag(char, STAMP, token)
            for key in ("native_shape","wardrobe","jacket_fit"):
                LIB.set_metadata_tag(char,"Aftertone_"+key,json.dumps(STATE[key]))
            save(char)
            saved=True
        else:
            for key in ("native_shape","wardrobe","jacket_fit"):
                STATE[key]=json.loads(LIB.get_metadata_tag(char,"Aftertone_"+key))
            sub.assemble_for_preview(char)
        STATE["local_preview_saved"] = True
        bp = LIB.load_asset(BP) if LIB.does_asset_exist(BP) else None
        if bp and LIB.get_metadata_tag(bp, STAMP) == token:
            report("assembled", sequence_ready=True, **spawn(bp, token))
            return
        if STATE["cloud_requested"]:
            if not char.get_editor_property("bHasFaceDNABlendshapes"):
                rig = ue.MetaHumanCharacterAutoRiggingRequestParams()
                rig.blocking, rig.report_progress, rig.rig_type = True, False, ue.MetaHumanRigType.JOINTS_AND_BLEND_SHAPES
                sub.request_auto_rigging(char, rig)
                save(char)
                if not char.get_editor_property("bHasFaceDNABlendshapes"):
                    raise RuntimeError("Epic did not return a face rig. " + MANUAL_RECOVERY)
            if not char.has_high_resolution_textures:
                textures = ue.MetaHumanCharacterTextureRequestParams()
                textures.blocking, textures.report_progress = True, False
                sub.request_texture_sources(char, textures)
                save(char)
        STATE["high_resolution_textures"] = bool(char.has_high_resolution_textures)
        STATE["face_dna_blendshapes"] = bool(char.get_editor_property("bHasFaceDNABlendshapes"))
        if not (STATE["high_resolution_textures"] and STATE["face_dna_blendshapes"] and sub.can_build_meta_human(char)):
            if STATE["cloud_requested"]:
                sub.can_build_meta_human(char, True)
                raise RuntimeError("Epic service preparation did not complete. The local preview is saved. " + MANUAL_RECOVERY)
            report("preview_only", reason="Native assembly needs face DNA and high-resolution texture sources.",
                   manual_recovery=MANUAL_RECOVERY)
            return
        if bp:
            clear_generated()
        LIB.set_metadata_tag(char, OWNER, token)
        save(char)
        params = ue.MetaHumanCharacterEditorBuildParameters()
        params.pipeline_type = ue.MetaHumanDefaultPipelineType.CINEMATIC
        params.pipeline_quality = ue.MetaHumanQualityLevel.CINEMATIC
        params.absolute_build_path, params.common_folder_path = "/Game/MetaHumans", "/Game/MetaHumans/Common"
        params.name_override = "CenYao"
        # This project assembles a single hero LOD.
        params.enable_wardrobe_item_validation = False
        try:
            sub.build_meta_human(char, params)
        except RuntimeError as exc:
            lines = [line for line in str(exc).splitlines() if line.strip()]
            if not lines or not all("/Game/MetaHumans/Common/Face/" in line
                                    and "Cannot break link" in line and "RerouteNode" in line
                                    for line in lines):
                raise
            ue.log_warning(f"Checking assembled Blueprint after ControlRig warnings: {exc}")
            bp = ue.load_asset(BP)
            if not isinstance(bp, ue.Blueprint):
                raise
        else:
            bp = load(BP, ue.Blueprint)
        if not LIB.save_directory("/Game/MetaHumans", only_if_is_dirty=False, recursive=True):
            raise RuntimeError("Failed to save assembled /Game/MetaHumans packages")
        report("assembled", sequence_ready=True, **spawn(bp, token))
    finally:
        if sub.is_object_added_for_editing(char):
            sub.remove_object_to_edit(char)
        if fresh and not saved:
            LIB.delete_asset(CHARACTER)


if __name__ == "__main__":
    try:
        build()
    except Exception as exc:
        report("failed", sequence_ready=False, error=str(exc))
        raise
