"""Import the 3 fixed female voices, updated cinema_nursery audio, and all 5 seamless looping adaptive BGM WAVs into UE 5.8."""
from __future__ import annotations
from pathlib import Path
import json
from pathlib import Path
import unreal

PROJECT = Path(__file__).resolve().parent.parent

IMPORTS = [
    # 3 fixed female voices (replacing legacy male-voiced clips)
    (PROJECT / "RawAssets/Audio/wake_call.wav", "/Game/Audio", "wake_call", False),
    (PROJECT / "RawAssets/M3/Audio/Voices/well.wav", "/Game/Audio/M3/Voices", "well", False),
    (PROJECT / "RawAssets/M3/Audio/Voices/nursery.wav", "/Game/Audio/M3/Voices", "nursery", False),
    # Updated cinema_nursery audio (uses female Liang Qiu nursery.wav echo)
    (PROJECT / "RawAssets/CinemaAudio/cinema_nursery.wav", "/Game/Audio/Cinema", "cinema_nursery", False),
    # 5 seamless looping scene-matched cinematic BGM tracks
    (PROJECT / "RawAssets/Audio/BGM/bgm_orbital_drift.wav", "/Game/Audio/BGM", "bgm_orbital_drift", True),
    (PROJECT / "RawAssets/Audio/BGM/bgm_warm_memory.wav", "/Game/Audio/BGM", "bgm_warm_memory", True),
    (PROJECT / "RawAssets/Audio/BGM/bgm_crisis_pulse.wav", "/Game/Audio/BGM", "bgm_crisis_pulse", True),
    (PROJECT / "RawAssets/Audio/BGM/bgm_panorama_orbit.wav", "/Game/Audio/BGM", "bgm_panorama_orbit", True),
    (PROJECT / "RawAssets/Audio/BGM/bgm_epilogue_shore.wav", "/Game/Audio/BGM", "bgm_epilogue_shore", True),
]

tasks = []
for src, dest_dir, name, _loop in IMPORTS:
    assert src.exists(), f"Missing audio source: {src}"
    t = unreal.AssetImportTask()
    t.filename = str(src)
    t.destination_path = dest_dir
    t.destination_name = name
    t.automated = True
    t.replace_existing = True
    t.save = True
    tasks.append(t)

unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)

report = {}
for _src, dest_dir, name, loop in IMPORTS:
    asset_path = f"{dest_dir}/{name}"
    sw = unreal.EditorAssetLibrary.load_asset(asset_path)
    assert sw is not None, f"Failed to load imported sound wave {asset_path}"
    if loop:
        sw.set_editor_property("looping", True)
    dur = float(sw.get_editor_property("duration"))
    unreal.EditorAssetLibrary.save_asset(asset_path, only_if_is_dirty=False)
    report[asset_path] = {"duration_s": round(dur, 2), "looping": loop}
    unreal.log(f"[V20AudioBGM] Imported {asset_path} dur={dur:.2f}s looping={loop}")

out = PROJECT / "Saved/M1Build/21_v20_audio_bgm_report.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps({"status": "ok", "imported": report}, indent=2), encoding="utf-8")
unreal.log(f"[V20AudioBGM] COMPLETE -> {out}")
