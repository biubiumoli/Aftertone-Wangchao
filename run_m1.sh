#!/bin/bash
# Run from a local macOS graphical login after Xcode setup.
set -euo pipefail
root="$(cd "$(dirname "$0")" && pwd)"
project="$root/AftertoneUE.uproject"
engine="${UE58_ROOT:-/Users/Shared/Epic Games/UE_5.8}/Engine"
editor="$engine/Binaries/Mac/UnrealEditor-Cmd"
reports="$root/Saved/M1Build"
mode="${1:-all}"
case "$mode" in all|resume|capture) ;; *)
    echo 'Usage: run_m1.sh [all|resume|capture]' >&2; exit 2 ;;
esac
export DEVELOPER_DIR="${DEVELOPER_DIR:-/Applications/Xcode.app/Contents/Developer}"
mkdir -p "$reports"
"$engine/Build/BatchFiles/Mac/Build.sh" AftertoneUEEditor Mac Development "$project" -NoHotReload
run_step() {
    local script="$1" report="$2" expected="$3"
    local started
    started="$(python3 -c 'import time; print(time.time_ns())')"
    "$editor" "$project" /Engine/Maps/Entry "-ExecutePythonScript=$root/Scripts/$script" \
        -unattended -nop4 -nosplash "-abslog=$reports/${script%.py}.log"
    python3 - "$reports/$report" "$expected" "$started" <<'PY'
import json, sys
from pathlib import Path
p=Path(sys.argv[1])
if not p.is_file() or p.stat().st_mtime_ns < int(sys.argv[3]):
    sys.exit(f'No fresh completion report from the editor: {p}')
r=json.loads(p.read_text())
if r['status']=='preview_only':
    print('Local character preview saved. Open MHC_CenYao and complete Epic Auto-Rig and texture preparation, then run ./run_m1.sh resume.',file=sys.stderr)
    sys.exit(20)
if r['status']!=sys.argv[2]:
    sys.exit(f'{p}: {r}')
print(p.name, r['status'])
PY
}
if [[ "$mode" == all ]]; then
    run_step 01_import_environment_and_build_level.py 01_environment.json built
fi
if [[ "$mode" != capture ]]; then
    run_step 02_build_metahuman_cenyao.py 02_metahuman.json assembled
    run_step 03_build_physical_wakeup_sequence.py 03_sequence.json verified_in_editor
fi
export AFTERTONE_CAPTURE_RUN_ID="m1_$(date -u +%Y%m%dT%H%M%S)_$$"
"$editor" "$project" /Engine/Maps/Entry "-ExecutePythonScript=$root/Scripts/04_capture_audit_views.py" \
    -unattended -nop4 -nosplash -windowed "-abslog=$reports/04_capture_audit_views.log"
python3 "$root/Scripts/04_capture_audit_views.py" --verify "$AFTERTONE_CAPTURE_RUN_ID"
