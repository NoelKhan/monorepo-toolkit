#!/usr/bin/env bash
# End-to-end: the committed sample outputs are reproducible, and a freshly scaffolded
# project passes its own CI and the toolkit's checks. Usage: ci/e2e.sh <python> <out-dir>
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${1:-python3}
OUT=${2:-$(mktemp -d)}
export MRT_PYTHON="$PY"

echo "-- sample outputs"
"$PY" scripts/build_examples.py --check

echo "-- scaffold -> own CI -> health/score gates"
work="$OUT/e2e-scaffold"
rm -rf "$work"
mkdir -p "$work"
bin/mrt scaffold python-package demo-pkg --root "$work" --into packages --var author=CI
PYTHON="$PY" "$work/packages/demo-pkg/ci/run.sh"
printf '{"projects": ["packages/*"]}\n' >"$work/monorepo-toolkit.json"
bin/mrt score --root "$work" --fail-under 80
bin/mrt health --root "$work" --no-git --fail-under 80

echo "-- gates trip on the sample's known problems"
if bin/mrt graph --root examples/sample-monorepo --fail-on-cycle >/dev/null; then
  echo "expected --fail-on-cycle to fail on the sample's billing/notify cycle" >&2
  exit 1
fi
echo "e2e ok"
