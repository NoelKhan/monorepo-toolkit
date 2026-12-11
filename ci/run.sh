#!/usr/bin/env bash
# shellcheck disable=SC2329  # stage_* functions are called indirectly
# monorepo-toolkit local CI. Usage: ci/run.sh [--fast]   (STAGES=a,b to pick stages)
#   full : preflight, static, unit, e2e, selfmade (selfmade skips outside the Self-made monorepo)
#   fast : preflight, static, unit
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
ROOT=$PWD
FAST=0
for a in "$@"; do
  case "$a" in
    --fast) FAST=1 ;;
    -h|--help) sed -n 2,4p "$0"; exit 0 ;;
    *) echo "unknown option: $a" >&2; exit 64 ;;
  esac
done
if [ -n "${STAGES:-}" ]; then
  IFS=',' read -r -a RUN_STAGES <<<"$STAGES"
elif [ "$FAST" = 1 ]; then
  RUN_STAGES=(preflight static unit)
else
  RUN_STAGES=(preflight static unit e2e selfmade)
fi

RUN_ID="$(date +%Y%m%d-%H%M%S)"
OUT="$ROOT/.data/ci/$RUN_ID"
mkdir -p "$OUT"
PY="${MRT_CI_PYTHON:-$ROOT/.venv/bin/python}"
BASE_PY="${MRT_BASE_PYTHON:-python3}"
export PYTHONPYCACHEPREFIX="$ROOT/.data/pycache"
export PIP_CACHE_DIR="$ROOT/.data/pip-cache"
RESULTS=()
FAILED=0

stage_preflight() {
  if [ ! -x "$PY" ]; then
    echo "creating .venv from $BASE_PY"
    "$BASE_PY" -m venv "$ROOT/.venv" || return 1
    PY="$ROOT/.venv/bin/python"
  fi
  "$PY" -c 'import sys; assert sys.version_info >= (3, 9), sys.version; print(sys.version)' || return 1
  # Test-only tools; the toolkit itself needs nothing beyond the standard library.
  if ! "$PY" -c 'import pytest, pyflakes' 2>/dev/null; then
    "$PY" -m pip install -q pytest pyflakes || return 1
  fi
}

stage_static() {
  "$PY" -m compileall -q src tests scripts || return 1
  "$PY" -m pyflakes src tests scripts || return 1
  if command -v shellcheck >/dev/null; then shellcheck ci/*.sh bin/mrt; else echo "shellcheck not installed; skipped"; fi
}

stage_unit() {
  "$PY" -m pytest -q -p no:cacheprovider
}

stage_e2e() {
  "$ROOT/ci/e2e.sh" "$PY" "$OUT"
}

# The toolkit's first real user: the Self-made monorepo this project lives in.
stage_selfmade() {
  local top
  top=$(git -C "$ROOT" rev-parse --show-toplevel 2>/dev/null) || true
  if [ -z "$top" ] || [ "$top" = "$ROOT" ] || [ ! -f "$ROOT/examples/self-made/monorepo-toolkit.json" ]; then
    echo "SKIP: not inside the Self-made monorepo"
    return 0
  fi
  local cfg="$ROOT/examples/self-made/monorepo-toolkit.json"
  MRT_PYTHON="$PY" "$ROOT/bin/mrt" projects --root "$top" --config "$cfg" >"$OUT/selfmade-projects.txt" || return 1
  MRT_PYTHON="$PY" "$ROOT/bin/mrt" report --root "$top" --config "$cfg" --out "$OUT/selfmade-report.html" || return 1
  echo "$(wc -l <"$OUT/selfmade-projects.txt" | tr -d ' ') projects; report at $OUT/selfmade-report.html"
}

for s in "${RUN_STAGES[@]}"; do
  if ! declare -F "stage_$s" >/dev/null; then echo "unknown stage: $s" >&2; exit 64; fi
  printf '== %s\n' "$s"
  start=$(date +%s)
  stage_"$s" >"$OUT/$s.log" 2>&1
  rc=$?
  dur=$(( $(date +%s) - start ))
  status=pass
  if [ $rc -eq 0 ] && grep -q '^SKIP:' "$OUT/$s.log"; then status=skip; fi
  if [ $rc -ne 0 ]; then status=fail; FAILED=1; fi
  tail -n 3 "$OUT/$s.log" | sed 's/^/   /'
  printf '   -> %s (%ss)\n' "$status" "$dur"
  RESULTS+=("$s|$status|$dur")
  [ $rc -ne 0 ] && break
done

{
  echo "# monorepo-toolkit CI $RUN_ID"
  echo
  echo "| stage | result | seconds |"
  echo "|---|---|---|"
  for r in "${RESULTS[@]}"; do IFS='|' read -r n st d <<<"$r"; echo "| $n | $st | $d |"; done
} >"$OUT/report.md"
{
  printf '{"run":"%s","ok":%s,"stages":[' "$RUN_ID" "$([ $FAILED = 0 ] && echo true || echo false)"
  sep=""
  for r in "${RESULTS[@]}"; do IFS='|' read -r n st d <<<"$r"; printf '%s{"name":"%s","result":"%s","seconds":%s}' "$sep" "$n" "$st" "$d"; sep=","; done
  printf ']}\n'
} >"$OUT/report.json"
echo "report: $OUT/report.md"
exit $FAILED
