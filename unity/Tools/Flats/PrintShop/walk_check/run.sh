#!/bin/sh
# Walk the print shop with the game's own FlatPlan and WalkModel, placed at
# the Anděl flat's door pose (any district pose works; the walker needs one).
# FlatPlan only accepts the keys Hill and City today, so this compiles a
# scratch copy with that one guard removed. Nothing in Assets is edited.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../../.." && pwd)
WORK=$(mktemp -d)
A="$ROOT/Assets/PragueDrive"
sed 's/if (key != "Hill" \&\& key != "City") throw new ArgumentException(nameof(key));//' \
  "$A/Flats/FlatPlan.cs" > "$WORK/FlatPlan.cs"
cp "$HERE/Program.cs" "$WORK/"
cat > "$WORK/walk.csproj" <<XML
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework><LangVersion>9.0</LangVersion></PropertyGroup>
  <ItemGroup>
    <Compile Include="$A/Geography/*.cs;$A/Simulation/*.cs;$A/Wayfinding/*.cs;$A/DistrictMap/*.cs;$A/Walking/*.cs" />
    <Compile Include="$A/StreetNames/StreetNames.cs;$A/StreetSearch/StreetSearch.cs;$A/MapView/MapCamera.cs;$A/Photo/PhotoWalk.cs;$A/Photo/PhotoCamera.cs" />
  </ItemGroup>
</Project>
XML
python3 -B - "$WORK/plan.csv" <<PY
import sys
sys.path.insert(0, "$HERE/..")
import shop
pose = shop.Anchor((-16.572809, 16.570066), (.114324, -.993444), .456, 4.427961, True)
open(sys.argv[1], "w").write(shop.build_room(pose).plan())
PY
dotnet run -c Release --project "$WORK/walk.csproj" -- "$WORK/plan.csv"
