"""Import all v4.0 C2 mastered in-game voices, radios, and 24 split cinema stems into UE 5.8."""
from __future__ import annotations

import json
from pathlib import Path
import unreal

PROJECT = Path(__file__).resolve().parent.parent

IMPORT_SPECS = [
    # Root wake & clinic clips
    ("RawAssets/Audio/wake_call.wav", "/Game/Audio", "wake_call"),
    ("RawAssets/Audio/awake.wav", "/Game/Audio", "awake"),
    ("RawAssets/Audio/clinic_radio.wav", "/Game/Audio", "clinic_radio"),
    ("RawAssets/Audio/wake_start.wav", "/Game/Audio", "wake_start"),
    ("RawAssets/Audio/wake_grip.wav", "/Game/Audio", "wake_grip"),
    ("RawAssets/Audio/wake_rise.wav", "/Game/Audio", "wake_rise"),
    ("RawAssets/Audio/wake_breath.wav", "/Game/Audio", "wake_breath"),
    # Act 1 / Clinic Voices (11)
    ("RawAssets/Audio/Voices/buoy.wav", "/Game/Audio/Voices", "buoy"),
    ("RawAssets/Audio/Voices/meet.wav", "/Game/Audio/Voices", "meet"),
    ("RawAssets/Audio/Voices/promise.wav", "/Game/Audio/Voices", "promise"),
    ("RawAssets/Audio/Voices/record.wav", "/Game/Audio/Voices", "record"),
    ("RawAssets/Audio/Voices/confide.wav", "/Game/Audio/Voices", "confide"),
    ("RawAssets/Audio/Voices/testimony.wav", "/Game/Audio/Voices", "testimony"),
    ("RawAssets/Audio/Voices/line.wav", "/Game/Audio/Voices", "line"),
    ("RawAssets/Audio/Voices/shoes.wav", "/Game/Audio/Voices", "shoes"),
    ("RawAssets/Audio/Voices/lu_confession.wav", "/Game/Audio/Voices", "lu_confession"),
    ("RawAssets/Audio/Voices/lu_cargo.wav", "/Game/Audio/Voices", "lu_cargo"),
    ("RawAssets/Audio/Voices/port_witness.wav", "/Game/Audio/Voices", "port_witness"),
    # M3 Voices (6)
    ("RawAssets/M3/Audio/Voices/lock.wav", "/Game/Audio/M3/Voices", "lock"),
    ("RawAssets/M3/Audio/Voices/last.wav", "/Game/Audio/M3/Voices", "last"),
    ("RawAssets/M3/Audio/Voices/well.wav", "/Game/Audio/M3/Voices", "well"),
    ("RawAssets/M3/Audio/Voices/nursery.wav", "/Game/Audio/M3/Voices", "nursery"),
    ("RawAssets/M3/Audio/Voices/line.wav", "/Game/Audio/M3/Voices", "line"),
    ("RawAssets/M3/Audio/Voices/shoes.wav", "/Game/Audio/M3/Voices", "shoes"),
    # Radio & Tape broadcasts (7)
    ("RawAssets/Audio/Radio/buoy_loop.wav", "/Game/Audio/Radio", "buoy_loop"),
    ("RawAssets/Audio/Radio/radio_dock.wav", "/Game/Audio/Radio", "radio_dock"),
    ("RawAssets/Audio/Radio/radio_commons.wav", "/Game/Audio/Radio", "radio_commons"),
    ("RawAssets/M3/Audio/Radio/radio_garden.wav", "/Game/Audio/M3/Radio", "radio_garden"),
    ("RawAssets/M3/Audio/Radio/radio_cradle.wav", "/Game/Audio/M3/Radio", "radio_cradle"),
    ("RawAssets/M4/Audio/Radio/radio_antenna.wav", "/Game/Audio/M4/Radio", "radio_antenna"),
    ("RawAssets/M4/Audio/Radio/radio_lift.wav", "/Game/Audio/M4/Radio", "radio_lift"),
]

FILMS = ["intro", "allhands", "lifeline", "nursery", "public", "redacted", "ferrynursery", "ferrywell"]
for fid in FILMS:
    for stem in ("bgm", "sfx", "vo"):
        IMPORT_SPECS.append((f"RawAssets/CinemaAudio/cinema_{fid}_{stem}.wav", "/Game/Audio/Cinema", f"cinema_{fid}_{stem}"))
    IMPORT_SPECS.append((f"RawAssets/CinemaAudio/cinema_{fid}.wav", "/Game/Audio/Cinema", f"cinema_{fid}"))

# Looping radio assets should preserve looping=True!
LOOP_ASSETS = {
    "/Game/Audio/clinic_radio",
    "/Game/Audio/Radio/buoy_loop",
    "/Game/Audio/Radio/radio_dock",
    "/Game/Audio/Radio/radio_commons",
    "/Game/Audio/M3/Radio/radio_garden",
    "/Game/Audio/M3/Radio/radio_cradle",
    "/Game/Audio/M4/Radio/radio_antenna",
    "/Game/Audio/M4/Radio/radio_lift",
}

PRESERVE_PROPS = ("looping", "volume", "pitch", "sound_group", "attenuation_settings", "sound_class_object")

# Snapshot existing SoundWave properties before overwrite so re-import never clobbers looping/routing!
preserved_props: dict[str, dict] = {}
for _, dest_path, dest_name in IMPORT_SPECS:
    asset_path = f"{dest_path}/{dest_name}"
    if unreal.EditorAssetLibrary.does_asset_exist(asset_path):
        existing = unreal.EditorAssetLibrary.load_asset(asset_path)
        if existing is not None:
            snap = {}
            for prop in PRESERVE_PROPS:
                try:
                    snap[prop] = existing.get_editor_property(prop)
                except Exception:
                    pass
            preserved_props[asset_path] = snap

tasks = []
for rel_wav, dest_path, dest_name in IMPORT_SPECS:
    wav = PROJECT / rel_wav
    assert wav.exists(), f"Missing WAV for UE import: {wav}"
    t = unreal.AssetImportTask()
    t.filename = str(wav)
    t.destination_path = dest_path
    t.destination_name = dest_name
    t.automated = True
    t.replace_existing = True
    t.save = False
    tasks.append(t)

unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)

results = {}
for _, dest_path, dest_name in IMPORT_SPECS:
    asset_path = f"{dest_path}/{dest_name}"
    sw = unreal.EditorAssetLibrary.load_asset(asset_path)
    assert sw is not None, f"Failed to load imported SoundWave: {asset_path}"

    # Restore preserved properties from pre-existing SoundWave first
    snap = preserved_props.get(asset_path, {})
    for prop, val in snap.items():
        if val is not None:
            try:
                sw.set_editor_property(prop, val)
            except Exception:
                pass

    # Guarantee looping radios stay True and cinema stems stay non-looping + PlayWhenSilent (keeps 3-track sync when muted!)
    if asset_path in LOOP_ASSETS:
        sw.set_editor_property("looping", True)
    elif dest_path == "/Game/Audio/Cinema":
        sw.set_editor_property("looping", False)
        try:
            sw.set_editor_property("virtualization_mode", unreal.SoundVirtualizationMode.PLAY_WHEN_SILENT)
        except Exception:
            pass

    dur = float(sw.get_editor_property("duration"))
    assert dur > 0.5, f"Invalid zero/tiny duration for {asset_path}: {dur}"
    saved_ok = bool(unreal.EditorAssetLibrary.save_loaded_asset(sw, only_if_is_dirty=False))
    if not saved_ok:
        raise RuntimeError(f"save_loaded_asset() returned False for {asset_path}")
    results[asset_path] = round(dur, 3)

# Verify exact duration sync across all 8 films' 3 split tracks
for fid in FILMS:
    d_bgm = results[f"/Game/Audio/Cinema/cinema_{fid}_bgm"]
    d_sfx = results[f"/Game/Audio/Cinema/cinema_{fid}_sfx"]
    d_vo  = results[f"/Game/Audio/Cinema/cinema_{fid}_vo"]
    assert abs(d_bgm - d_sfx) <= 0.05 and abs(d_bgm - d_vo) <= 0.05, f"UE duration mismatch {fid}: {d_bgm}/{d_sfx}/{d_vo}"

out = PROJECT / "Saved/V40/C2_Audio/ue_audio_import_report.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps({"status": "ok", "imported_count": len(results), "durations_s": results}, indent=2), encoding="utf-8")
unreal.log(f"[V40-C2-Audio] SUCCESS imported {len(results)} SoundWaves -> {out}")
