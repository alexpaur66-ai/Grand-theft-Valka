#!/bin/sh
# Run the existing checks on the combined production crowd in a scratch folder.
# Usage: sh unity/Tools/Crowd/DomovyLife/scratch_checks.sh [scratch-dir]
set -eu
root=$(cd "$(dirname "$0")/../../../.." && pwd)
out=${1:-/tmp/domovylife}
table="$root/unity/Assets/PragueDrive/Resources/Crowd/Promenades.csv"
for check in Crowd FootTraffic Umbrellas; do
    dir="$out/bin/$check/release"
    dotnet build -c Release -nologo -v q --artifacts-path "$out" "$root/unity/Checks/$check" >/dev/null
    cmp "$table" "$dir/Promenades.csv"
    echo "== $check with $(($(wc -l < "$dir/Promenades.csv") - 1)) residents"
    (cd "$dir" && dotnet "$check.dll")
done
