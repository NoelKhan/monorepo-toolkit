#!/usr/bin/env bash
# Refresh examples/self-made/: the toolkit run on the Self-made monorepo it lives in.
# Usage: scripts/snapshot-self-made.sh   (from a Self-made checkout; outputs are dated snapshots)
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
top=$(git -C "$here" rev-parse --show-toplevel)
if [ "$top" = "$here" ]; then echo "not inside the Self-made monorepo; nothing to snapshot" >&2; exit 1; fi
cfg="$here/examples/self-made/monorepo-toolkit.json"
out="$here/examples/self-made"
day=$(date +%Y-%m-%d)
mrt() { "$here/bin/mrt" "$@" --root "$top" --config "$cfg"; }
mrt projects --out "$out/projects.txt"
mrt graph --out "$out/graph.txt"
mrt apis -f md --out "$out/apis.md"
mrt health -f md --now "$day" --out "$out/health.md"
mrt score -f md --out "$out/score.md"
mrt report --now "$day" --title "Self-made monorepo report" --generated "$day" --out "$out/report.html"
