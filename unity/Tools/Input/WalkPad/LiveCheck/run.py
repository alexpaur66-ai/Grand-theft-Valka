"""Compile and exercise production input dispatch using a managed test controller."""
import os
from pathlib import Path
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
ASSETS = HERE.parents[3] / "Assets" / "PragueDrive"

# Sections are copied verbatim from this checkout at test time. Member
# indentation gives us boundaries without interpreting C# strings or braces.
MEMBERS = {
    "PragueGame": {
        "PragueGame": {
            "}": (
                "void Update()", "void ChangeSeat(", "bool EnsureCar(", "bool SwitchVehicle(", "internal void ToggleMap()",
                "internal void Drive()", "void LeavePhoto(", "void CheckMapKeys()",
                "void CloseGt()", "void MoveDoor(", "void Show(",
                "internal static bool Pressed(", "void ResetTo(", "internal void Travel(", "internal void Recover()",
            ),
            "};": ("static readonly KeyCode[] MapKeys =",),
            ";": (
                "internal string CarName =>", "static VehicleBody NextCar(", "GtView gt =>",
                "bool Held(", "internal bool OnFoot =>", "internal bool Indoors =>", "internal bool CanEnter =>",
                "WalkModel Person =>", "readonly System.Collections.Generic.HashSet<KeyCode> heldInMap =",
            ),
        },
        "PragueGame.Tram": {
            "}": ("void TramInput(", "void AdvanceTram("),
            ";": (
                "readonly TramVisit visit =", "TramStopRequest stopRequest;",
                "StreetTram PassengerTram =>", "StreetTram PlatformTram =>",
                "internal bool OnTram =>", "bool InTransit =>", "internal bool AtTerminus =>",
                "const string WaitForSpace =", "const string ClearTheRails =", "const string StepBack =",
            ),
        },
        "PragueGame.Challenges": {"}": ("internal void ClearDestination()",)},
    },
    "PhotoMode": {"PhotoMode": {"}": ("public void Tick(",), ";": ("static bool DesktopPlayer =>",)}},
    "DrivePanel": {"DrivePanel.Explore": {"}": ("internal bool ExploreKeys(",)}},
}


def extract():
    parts = [
        "using System; using UnityEngine; using Transfer = PragueDrive.TramVisit.Transfer;",
        "namespace PragueDrive {",
    ]
    for owner, files in MEMBERS.items():
        access = "public" if owner == "PragueGame" else "internal"
        parts.append(f"{access} sealed partial class {owner} {{")
        for source, groups in files.items():
            name = source + ".cs"
            lines = (ASSETS / "Runtime" / name).read_text(encoding="utf-8-sig").splitlines()
            for boundary, signatures in groups.items():
                for signature in signatures:
                    starts = [i for i, line in enumerate(lines) if line.startswith("        " + signature)]
                    if len(starts) != 1:
                        raise ValueError(f"{name}: expected one member matching {signature!r}, found {len(starts)}")
                    start = starts[0]
                    if boundary == ";":
                        end = next((i for i in range(start, len(lines))
                                    if lines[i].rstrip().endswith(";") or not lines[i].strip()), None)
                    elif boundary == "}" and (start + 1 == len(lines) or lines[start + 1] != "        {"):
                        raise ValueError(f"{name}:{start + 1}: expected a block body after {signature!r}")
                    else:
                        end = next((i for i in range(start + 1, len(lines))
                                    if lines[i] == "        " + boundary), None)
                    if end is None or not lines[end].rstrip().endswith(boundary):
                        raise ValueError(f"{name}:{start + 1}: missing {boundary!r} after {signature!r}")
                    parts.extend((
                        f'#line {start + 1} "{name}"', *lines[start:end + 1], "#line default",
                    ))
        parts.append("}")
    return "\n".join(parts + ["}", ""])


def main():
    try:
        source = extract()
    except (OSError, ValueError) as error:
        raise SystemExit(f"LiveCheck source extraction failed: {error}") from None

    scratch = Path(tempfile.mkdtemp(prefix="prague-walkpad-"))
    print(f"LiveCheck temporary files: {scratch}", flush=True)
    dispatch = scratch / "Dispatch.cs"
    dispatch.write_text(source, encoding="utf-8")
    dotnet = os.environ.get("DOTNET", "dotnet")
    env = dict(os.environ, DOTNET_CLI_HOME=str(scratch), NUGET_PACKAGES=str(scratch / "packages"),
               DOTNET_NOLOGO="1", DOTNET_CLI_TELEMETRY_OPTOUT="1",
               DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1")
    output = scratch / "build"
    build = [dotnet, "build", str(HERE / "LiveCheck.csproj"), "-c", "Release",
             "--artifacts-path", str(output), "--disable-build-servers",
             f"-p:DispatchSource={dispatch}", f"-p:RestoreSources={scratch}", "-p:NuGetAudit=false"]
    try:
        subprocess.run(build, env=env, check=True)
        return subprocess.run([dotnet, str(output / "bin" / "LiveCheck" / "release" / "LiveCheck.dll"),
                               str(ASSETS)], env=env).returncode
    except FileNotFoundError:
        raise SystemExit(f"LiveCheck needs .NET 8. Could not run {dotnet!r}.") from None
    except subprocess.CalledProcessError as error:
        return error.returncode


if __name__ == "__main__":
    raise SystemExit(main())
