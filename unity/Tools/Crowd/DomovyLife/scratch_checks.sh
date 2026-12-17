#!/bin/sh
# Run existing crowd checks against Promenades.csv + rows.csv in a scratch
# output folder. The committed Promenades.csv is not modified.
# Usage: sh unity/Tools/Crowd/DomovyLife/scratch_checks.sh [scratch-dir]
set -eu
root=$(cd "$(dirname "$0")/../../../.." && pwd)
out=${1:-/tmp/domovylife}
here="$root/unity/Tools/Crowd/DomovyLife"
for check in Crowd FootTraffic Umbrellas; do
    dir="$out/$check"
    dotnet build -c Release -nologo -v q -o "$dir" "$root/unity/Checks/$check" >/dev/null
    { cat "$root/unity/Assets/PragueDrive/Resources/Crowd/Promenades.csv"; tail -n +2 "$here/rows.csv"; } > "$dir/Promenades.csv"
    echo "== $check with $(($(wc -l < "$dir/Promenades.csv") - 1)) residents"
    (cd "$dir" && dotnet "$check.dll")
done
