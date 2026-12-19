#!/usr/bin/env bash
# One command for every Unity-side check: metadata, generator --check runs,
# Python unittests and every unity/Checks/*/*.csproj. Prints a pass/fail table
# and which suites CI (.github/workflows/prague-drive.yml) does not run.
#
#   unity/Tools/run_checks.sh                 everything
#   unity/Tools/run_checks.sh --only dotnet   one group: meta | gen | py | dotnet
#   unity/Tools/run_checks.sh --skip dotnet   leave a group out (repeatable)
#   unity/Tools/run_checks.sh --filter Cafe   only items whose name contains Cafe
#   Needs python3 with shapely, scipy, numpy, pillow for the full Python set (else those show SKIP).
#   unity/Tools/run_checks.sh --tools         also build/run the Tools/**/*.csproj CI runs
#   unity/Tools/run_checks.sh --keep-going    (default) ; --fail-fast stops at first failure
#   JOBS=4 unity/Tools/run_checks.sh          parallel jobs (default 1)
#
# Read-only on the repo apart from bin/obj build output. Exit 1 if any item fails.
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"
export PATH="${DOTNET_ROOT:-/tmp/dn/sdk}:$PATH"
WF=.github/workflows/prague-drive.yml
ONLY=""; SKIP=" "; FILTER=""; TOOLS=0; FAILFAST=0; JOBS="${JOBS:-1}"
while [ $# -gt 0 ]; do
  case "$1" in
    --only) ONLY="$2"; shift ;;
    --skip) SKIP="$SKIP$2 "; shift ;;
    --filter) FILTER="$2"; shift ;;
    --tools) TOOLS=1 ;;
    --fail-fast) FAILFAST=1 ;;
    --keep-going) FAILFAST=0 ;;
    -h|--help) sed -n 2,15p "$0"; exit 0 ;;
    *) echo "unknown option $1" >&2; exit 2 ;;
  esac; shift
done
want() { [ -z "$ONLY" ] || [ "$ONLY" = "$1" ]; [ $? -eq 0 ] && case "$SKIP" in *" $1 "*) return 1 ;; esac; }
LOGDIR="$(mktemp -d)"; RES="$LOGDIR/results.tsv"; : >"$RES"

# name|group|command   (one per line)
ITEMS="$LOGDIR/items.txt"; : >"$ITEMS"
add() { [ -n "$FILTER" ] && [[ "$1" != *"$FILTER"* ]] && return; printf '%s|%s|%s\n' "$1" "$2" "$3" >>"$ITEMS"; }

if want meta; then add metadata meta "python3 unity/Tools/metadata.py"; fi
if want gen; then
  # Generators CI runs in --check mode or as plain checks, taken from the workflow.
  add terrain-evidence gen "python3 -I unity/Tools/TerrainEvidence/test_terrain_evidence.py"
  add probe-positions gen "python3 -I unity/Tools/Editor/probe_positions.py"
  add bake_guide gen "python3 -I unity/Tools/PhotoWalk/bake_guide.py --check"
  add make_prototype gen "python3 -I unity/Checks/StreetFeel/make_prototype.py --check"
  add make_traced gen "python3 -I unity/Tools/RideInterpolation/make_traced.py --check"
  add make_hooks gen "python3 -I unity/Tools/RideInterpolation/make_hooks.py --check"
  add smichov-survey gen "python3 unity/Tools/Smichov/survey.py && python3 unity/Tools/Smichov/check_survey.py"
  add streetnames-build gen "python3 unity/Tools/StreetNames/build.py --check"
fi
if want py; then
  # Every directory holding test_*.py, run as its own unittest discovery.
  while IFS= read -r d; do
    add "py:${d#unity/Tools/}" py "python3 -I -B -m unittest discover -s $d -p 'test_*.py'"
  done < <(find unity -name 'test_*.py' -not -path '*/node_modules/*' -printf '%h\n' | sort -u)
  for d in RouteLandmarks PlayerReport; do add "py:$d" py "python3 -I -m unittest discover -s unity/Tools/$d"; done
fi
if want dotnet; then
  if ! command -v dotnet >/dev/null; then echo "dotnet not found (install .NET 8 or set DOTNET_ROOT)"; fi
  for p in unity/Checks/*/*.csproj; do add "dotnet:$(basename "$(dirname "$p")")" dotnet "dotnet run --configuration Release --project $p"; done
  if [ "$TOOLS" = 1 ]; then
    for p in unity/Tools/RideInterpolation unity/Tools/PlayerCar/WetCabin/Check unity/Tools/PhotoWalk/HillStops/Reach; do
      add "dotnet:tools/${p#unity/Tools/}" dotnet "dotnet run --configuration Release --project $p"; done
  fi
fi

run_one() {
  IFS='|' read -r name group cmd <<<"$1"
  safe="${name//[^A-Za-z0-9_.-]/_}"; log="$LOGDIR/$safe.log"
  start=$(date +%s)
  if timeout "${ITEM_TIMEOUT:-900}" bash -c "$cmd" >"$log" 2>&1; then st=PASS
  elif grep -q "No module named" "$log"; then st=SKIP   # missing Python package, not a code failure
  else st=FAIL; fi
  printf '%s\t%s\t%s\t%ss\t%s\n' "$st" "$group" "$name" "$(( $(date +%s) - start ))" "$log" >>"$RES"
  printf '%-4s %-6s %s\n' "$st" "$group" "$name" >&2
}
export -f run_one; export LOGDIR RES
if [ "$FAILFAST" = 1 ] || [ "$JOBS" = 1 ]; then
  while IFS= read -r line; do
    run_one "$line"
    [ "$FAILFAST" = 1 ] && grep -q '^FAIL' "$RES" && break
  done <"$ITEMS"
else
  xargs -P "$JOBS" -d '\n' -I{} bash -c 'run_one "$1"' _ {} <"$ITEMS"
fi

echo; echo "== Results =="; printf '%-5s %-7s %-45s %s\n' RESULT GROUP NAME TIME
sort -t$'\t' -k1,1r -k2,2 -k3,3 "$RES" | awk -F'\t' '{printf "%-5s %-7s %-45s %s\n",$1,$2,$3,$4}'
pass=$(grep -c '^PASS' "$RES"); fail=$(grep -c '^FAIL' "$RES"); skip=$(grep -c '^SKIP' "$RES")
echo; echo "passed $pass, failed $fail, skipped $skip  (logs: $LOGDIR)"
if [ "$skip" -gt 0 ]; then
  echo "skipped = missing Python package:"; grep -h "No module named" "$LOGDIR"/*.log | sort | uniq -c
  echo "(pip install shapely scipy numpy pillow)"
fi
if [ "$fail" -gt 0 ]; then
  echo; echo "== Failures (first error line) =="
  grep '^FAIL' "$RES" | while IFS=$'\t' read -r _ _ name _ log; do
    echo "- $name: $(grep -m1 -E 'Error|error|FAIL|Traceback|Unhandled' "$log" | cut -c1-200)  [$log]"
  done
fi

if want dotnet && [ -f "$WF" ]; then
  echo; echo "== Checks/* suites CI does not run =="
  ci=$(grep -oE "for suite in [^;]*;" "$WF" | head -1 | tr -d ";")
  for p in unity/Checks/*/*.csproj; do
    s="$(basename "$(dirname "$p")")"
    case " $ci " in *" $s "*) ;; *) grep -q "Checks/$s" "$WF" || echo "- $s" ;; esac
  done
fi
[ "$fail" -eq 0 ]
