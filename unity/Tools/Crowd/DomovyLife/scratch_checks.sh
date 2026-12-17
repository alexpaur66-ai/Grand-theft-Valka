#!/bin/sh
# Run the existing crowd checks against the production Promenades.csv with
# rows.csv appended only if the table does not already end with those rows
# (it does since tasks 224–226). The committed Promenades.csv is not modified.
# Usage: sh unity/Tools/Crowd/DomovyLife/scratch_checks.sh [scratch-dir]
set -eu
root=$(cd "$(dirname "$0")/../../../.." && pwd)
out=${1:-/tmp/domovylife}
here="$root/unity/Tools/Crowd/DomovyLife"
table="$root/unity/Assets/PragueDrive/Resources/Crowd/Promenades.csv"
extra=$(($(wc -l < "$here/rows.csv") - 1))
for check in Crowd FootTraffic Umbrellas; do
    dir="$out/$check"
    dotnet build -c Release -nologo -v q -o "$dir" "$root/unity/Checks/$check" >/dev/null
    if [ "$(tail -n "$extra" "$table")" = "$(tail -n +2 "$here/rows.csv")" ]; then
        cp "$table" "$dir/Promenades.csv"
    else
        { cat "$table"; tail -n +2 "$here/rows.csv"; } > "$dir/Promenades.csv"
    fi
    echo "== $check with $(($(wc -l < "$dir/Promenades.csv") - 1)) residents"
    (cd "$dir" && dotnet "$check.dll")
done
