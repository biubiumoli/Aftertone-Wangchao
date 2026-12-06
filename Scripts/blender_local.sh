#!/bin/bash
set -eu
root="$(cd "$(dirname "$0")/.." && pwd)"
scratch="$root/Saved/M1Build"
mkdir -p "$scratch"/{prefs,tmp,resources,home,cache}
if [[ ! -f "$scratch/prefs/userpref.blend" && -f "$root/../.phase1a/config/preferences/userpref.blend" ]]; then
  cp "$root/../.phase1a/config/preferences/userpref.blend" "$scratch/prefs/"
fi
export HOME="$scratch/home" TMPDIR="$scratch/tmp/" BLENDER_USER_CONFIG="$scratch/prefs" BLENDER_USER_RESOURCES="$scratch/resources" XDG_CACHE_HOME="$scratch/cache" PYTHONDONTWRITEBYTECODE=1
exec /Applications/Blender.app/Contents/MacOS/Blender -b --disable-autoexec --python-exit-code 1 "$@"
