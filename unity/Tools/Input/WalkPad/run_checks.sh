#!/usr/bin/env bash
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd)
dotnet=${DOTNET:-dotnet}
export DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1

"$dotnet" run -c Release --project "$here/Replay"
"$dotnet" run -c Release --project "$here/../../../Checks/WindowsXboxInput"
