#!/usr/bin/env bash
# WalkPad checks. Run from the repository root: unity/Tools/Input/WalkPad/run_checks.sh
# 1. Replay against the shipped adapter.
# 2. Apply hooks/WindowsXboxInput.diff to a scratch copy, rerun the existing
#    unity/Checks/WindowsXboxInput check on it, then the replay including the adapter checks.
# Nothing in the repository is modified.
set -euo pipefail
root=$(git rev-parse --show-toplevel)
here="$root/unity/Tools/Input/WalkPad"
dotnet=${DOTNET:-dotnet}
export DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1

"$dotnet" run -c Release --project "$here/Replay"

scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
mkdir -p "$scratch/unity/Assets/PragueDrive/Runtime" "$scratch/unity/Checks"
for d in InputProfile Simulation Walking Geography; do cp -r "$root/unity/Assets/PragueDrive/$d" "$scratch/unity/Assets/PragueDrive/"; done
mkdir -p "$scratch/unity/Tools/Input/WalkPad"
cp "$here/WalkPad.cs" "$scratch/unity/Tools/Input/WalkPad/"
cp -r "$here/Replay" "$scratch/unity/Tools/Input/WalkPad/"
cp "$root/unity/Assets/PragueDrive/Runtime/WindowsXboxInput.cs" "$scratch/unity/Assets/PragueDrive/Runtime/"
cp -r "$root/unity/Checks/WindowsXboxInput" "$scratch/unity/Checks/"
rm -rf "$scratch"/unity/Checks/WindowsXboxInput/{bin,obj} "$scratch"/unity/Tools/Input/WalkPad/Replay/{bin,obj}
(cd "$scratch" && git init -q && git apply --unidiff-zero "$here/hooks/WindowsXboxInput.diff" &&
 git add -A && git diff --cached --check)
echo "hook diff applies cleanly and passes git diff --check"
"$dotnet" run -c Release --project "$scratch/unity/Checks/WindowsXboxInput"
"$dotnet" run -c Release --project "$scratch/unity/Tools/Input/WalkPad/Replay" -p:AdapterPatched=true
