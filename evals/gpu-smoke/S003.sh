#!/bin/bash
# Phase 5 final GPU smoke (S003): Isaac Sim through the installed sealed_entry, real Risk-Flow-Control.
# Run by the HUMAN as the ordinary user (never root):  bash S003.sh <COMMIT>
# <COMMIT> = the researcher's commit of the Phase 5 files in ~/Repos/Risk-Flow-Control.
# Not a budgeted protected run: the snapshot is exported by the installed checker into a user-owned
# directory; the root-sealed reserve/launch path was already validated in Steps 3.5/3.6.
set -euo pipefail
[ "$(id -u)" -ne 0 ] || { echo "do not run as root"; exit 1; }
COMMIT="${1:?usage: bash S003.sh <COMMIT>}"
REPO="$HOME/Repos/Risk-Flow-Control"
T=/usr/local/lib/research-harness
PY="$HOME/Apps/miniconda3/envs/risk_flow/bin/python"
OUT="$HOME/research-runs/gpu-smoke/S003"
SMOKE_SHA=af5ecc63dad3443ca05e88e9213ff9c985b249dc632f5fdfa50d5b8c3d0b60ca

test ! -e "$OUT"
sha256sum "$T"/contract_check.py "$T"/research_launch.py "$T"/sealed_entry.py
COMMIT=$(git -C "$REPO" rev-parse --verify "$COMMIT^{commit}")
GOT=$(git -C "$REPO" show "$COMMIT:adapters/isaaclab-2.3.2/gpu_smoke.py" | sha256sum | cut -d' ' -f1)
[ "$GOT" = "$SMOKE_SHA" ] || { echo "gpu_smoke.py sha256 mismatch: $GOT"; exit 1; }
echo "gpu_smoke.py: OK"
nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader

mkdir -p "$OUT"
# 1. Snapshot of the main repo at COMMIT (installed checker; refuses if AISL-RL is not at the gitlink or is dirty)
/usr/bin/python3 -I -S -B "$T/contract_check.py" export --repo "$REPO" --commit "$COMMIT" --dest "$OUT/snap"
# 2. Dependency record, as research_launch would pass it
DEPS=$(/usr/bin/python3 -I -S -B -c '
import json, sys; sys.path.insert(0, sys.argv[1]); import contract_check as cc; from pathlib import Path
r = Path(sys.argv[2]); t = cc.commit_tree(r, sys.argv[3])
print(json.dumps([cc.check_dependency(r, p, o.hex()) for p, (m, o) in cc.tree_files(r, t, gitlinks=True).items() if m == cc.GITLINK]))
' "$T" "$REPO" "$COMMIT")
echo "$DEPS" > "$OUT/dependencies.json"

# 3. G1-loco (P01) and G1-fall (P02) through sealed_entry: 2 envs, 64 policy steps each, 900 s cap each
for TASK in G1-loco G1-fall; do
  RUN="$OUT/$TASK"; mkdir "$RUN"
  ( cd "$RUN"
    env -u PYTHONPATH -u PYTHONHOME -u PYTHONSTARTUP \
      RESEARCH_SNAPSHOT="$OUT/snap" RESEARCH_RUN_DIR="$RUN" RESEARCH_DEPENDENCIES="$DEPS" \
      timeout 900 "$PY" -I "$T/sealed_entry.py" \
        --src src --dep "$REPO/AISL-RL/src" --allow "$HOME/Repos/IsaacLab" \
        --check isaaclab --check isaacsim --check torch --check tasks --check lib --check wrapper \
        --cwd-link src -- adapters/isaaclab-2.3.2/gpu_smoke.py \
        --task "$TASK" --num_envs 2 --steps 64 --seed 0 --out "$RUN/out"
  ) > "$RUN.log" 2>&1 && rc=0 || rc=$?
  echo "$TASK rc=$rc"
done
echo "S003 done: $OUT"
