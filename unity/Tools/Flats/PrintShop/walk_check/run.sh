#!/bin/sh
# Compile the production plan, ground, district search and print desk.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../../.." && pwd)
WORK=$(mktemp -d)
cat > "$WORK/NuGet.Config" <<XML
<configuration><packageSources><clear /></packageSources></configuration>
XML
"${DOTNET:-dotnet}" build -c Release "$ROOT/Checks/PrintShop/PrintShop.csproj" \
  --artifacts-path "$WORK/artifacts" --configfile "$WORK/NuGet.Config"
"${DOTNET:-dotnet}" "$WORK/artifacts/bin/PrintShop/release/PrintShop.dll" "$@"
