# Windows package audit

A read-only check of an extracted Unity 6 x64 Mono Windows player folder, such as `unity/Builds/Windows` after **Prague Drive → Build Desktop**. It lists directories and reads file headers only. It never runs the player, installs anything, uses the network, records telemetry or writes to the folder. Python 3 standard library only.

```sh
python3 -I unity/Tools/WindowsAudit/windows_audit.py "path/to/Windows"
python3 -I unity/Tools/WindowsAudit/windows_audit.py "path/to/Windows" --name "Prague Drive" --json --strict
```

Exit status is 0 without errors, 1 with errors (or warnings under `--strict`) and 2 for bad arguments. Each finding gives the path, the status (`ok`, `warning` or `error`) and the evidence: size, header check or why it was needed. Paths with spaces and non-ASCII characters are supported. A folder holding only the executable fails because the runtime, data folder, Mono runtime and notices are all errors.

## Checks

| Severity if absent | Path under the player folder |
| --- | --- |
| error | `<Name>.exe` (PE image, machine x64) |
| error | `UnityPlayer.dll` (PE image, machine x64) |
| error | `<Name>_Data/` with `Managed/mscorlib.dll`, `Managed/UnityEngine.CoreModule.dll`, `Managed/Assembly-CSharp.dll`, `globalgamemanagers`, `Resources/unity default resources` |
| error | `MonoBleedingEdge/EmbedRuntime/mono-2.0-bdwgc.dll` |
| error | `Notices/CREDITS.txt`, `Notices/barlow-OFL.txt` (non-empty) |
| warning | `UnityCrashHandler64.exe`, `<Name>_Data/boot.config`, `<Name>_Data/app.info`, `MonoBleedingEdge/etc/mono/config`, no `level*` or `*.assets` scene files |
| warning | `Notices/CREDITS.txt` lacks the text "OpenStreetMap" |
| error | any `*.dll` in `Managed/` not starting with `MZ`; `GameAssembly.dll` or `<Name>_Data/il2cpp_data` (IL2CPP, not Mono); symbolic links (the file itself or any ancestor directory, checked component by component; nothing behind a link is read); empty required files |

The executable is detected as the single `*.exe` other than the crash handler, preferring one with a matching `_Data` folder. Pass `--name` if several are present.

## Sources and assumptions

- The layout follows Unity's standalone Windows player: launcher executable, `UnityPlayer.dll`, `<Name>_Data` with `Managed`, and `MonoBleedingEdge` for the Mono backend. This is the layout the author knows from Unity players generally. It was not checked against a real Unity 6.3 build here, because no editor was available. Treat the exact file names under `_Data`, `Managed` and `MonoBleedingEdge` as assumptions and adjust the tables in `windows_audit.py` after the first real Windows build.
- The notice names and location come from [DesktopBuild.cs](../../Assets/Editor/DesktopBuild.cs), which copies `CREDITS.txt` and `barlow-OFL.txt` to `Notices/` beside the executable. The build output name `Prague Drive.exe` comes from the same file.
- Fixtures in the tests are synthetic stand-ins with minimal PE headers. Passing them shows the audit logic works, not that a real build is valid.
- The audit does not verify assembly contents, signatures, versions, hashes, shaders or that the player starts. Run the player on Windows as described in [the Windows handoff](../../../docs/WINDOWS.md).

## Test

```sh
cd unity/Tools/WindowsAudit && python3 -I -m unittest
```
