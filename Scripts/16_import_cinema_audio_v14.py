"""Re-import all 8 v1.4 cinema audio WAVs into /Game/Audio/Cinema/ cleanly."""
from __future__ import annotations
import json
from pathlib import Path
import unreal

PROJECT = Path(__file__).resolve().parent.parent
WAV_DIR = PROJECT / "RawAssets/CinemaAudio"
DEST = "/Game/Audio/Cinema"
FILMS = ["intro", "allhands", "lifeline", "nursery", "public", "redacted", "ferrynursery", "ferrywell"]

tasks = []
for fid in FILMS:
    wav = WAV_DIR / f"cinema_{fid}.wav"
    assert wav.exists(), f"Missing {wav}"
    t = unreal.AssetImportTask()
    t.filename = str(wav)
    t.destination_path = DEST
    t.destination_name = f"cinema_{fid}"
    t.automated = True
    t.replace_existing = True
    t.save = True
    tasks.append(t)

unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)

results = {}
for fid in FILMS:
    path = f"{DEST}/cinema_{fid}"
    sw = unreal.EditorAssetLibrary.load_asset(path)
    assert sw is not None, f"Failed to load {path}"
    dur = float(sw.get_editor_property("duration"))
    unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)
    results[fid] = round(dur, 2)
    unreal.log(f"[V14Audio] Imported {path} duration={dur:.2f}s")

out = PROJECT / "Saved/M1Build/v14_audio_import_report.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps({"status": "ok", "durations_s": results}, indent=2), encoding="utf-8")
unreal.log(f"[V14Audio] DONE: {out}")
