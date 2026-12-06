"""Offline wardrobe and groom refresh for an already assembled CenYao.

Run in a full editor with -ExecutePythonScript after phase 01. Preserve the
character rig, the assembled Blueprint and any existing actor bindings.
"""
import hashlib
import importlib
import json
import sys
from pathlib import Path

import unreal as ue

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
phase = importlib.import_module("02_build_metahuman_cenyao")


def refresh():
    bp = phase.load(phase.BP, ue.Blueprint)
    char = phase.load(phase.CHARACTER, ue.MetaHumanCharacter)
    fbx = phase.WARDROBE / "CenYao_WorkJacket.fbx"
    manifest = phase.WARDROBE / "jacket.json"
    anchors = phase.RAW / "Environment/clinic_anchors.json"
    # Create a separate fit when the geometry, native body, fitting code, or
    # material inputs change. Existing placed actors keep valid references.
    sources = [fbx, manifest, anchors, phase.ROOT / "Content/Characters/CenYao/MHC_CenYao.uasset",
               SCRIPTS / "02_build_metahuman_cenyao.py", SCRIPTS / "cenyao_wardrobe.py",
               SCRIPTS / "jacket_fit.py", SCRIPTS / "jacket_materials.py", SCRIPTS / "awakening_pose.py"]
    sources.extend(phase.WARDROBE / f"T_Jacket_Canvas_{s}.png" for s in ("BC", "N", "R"))
    token = hashlib.sha256("".join(phase.digest(p) for p in sources).encode()).hexdigest()
    base = phase.AUTHOR + "/Wardrobe/Fit_Polish/" + token[:16]
    folder = base
    retry = 0
    while phase.LIB.does_directory_exist(folder):
        path = folder + "/WI_CenYao_WorkJacket"
        if phase.LIB.does_asset_exist(path):
            item = phase.load(path, ue.MetaHumanWardrobeItem)
            if phase.LIB.get_metadata_tag(item, phase.STAMP) == token:
                break
        # Resume past incomplete fits without replacing packages still in use.
        retry += 1
        folder = f"{base}_{retry}"
    else:
        static = phase.static_fbx(fbx, folder)
        phase.assign_materials(ue, static, folder, phase.WARDROBE, phase.save)
        sub = ue.get_editor_subsystem(ue.MetaHumanCharacterEditorSubsystem)
        was_open = sub.is_object_added_for_editing(char)
        if not was_open and not sub.try_add_object_to_edit(char):
            raise RuntimeError("Could not open the existing native CenYao body for export")
        try:
            stats = {}
            item = phase.make_jacket(ue, char, static, json.loads(manifest.read_text()), folder,
                                     phase.save, stats, json.loads(anchors.read_text())["anchors_cm"])
            phase.LIB.set_metadata_tag(item, phase.STAMP, token)
            phase.LIB.set_metadata_tag(item, "Aftertone_jacket_fit", json.dumps(stats))
            phase.save(item)
        finally:
            if not was_open:
                sub.remove_object_to_edit(char)
    jacket = phase.load(folder + "/SK_CenYao_WorkJacket", ue.SkeletalMesh)
    placed = phase.spawn(bp, jacket=jacket)
    ue.log(f"Refreshed {placed['actor_path']} with {jacket.get_path_name()}")


if __name__ == "__main__":
    refresh()
