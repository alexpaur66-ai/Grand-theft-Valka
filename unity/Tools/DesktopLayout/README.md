# Verify a Windows player against the current Unity project

A read-only validator for an extracted Unity 6000.3 x64 Mono Windows player folder, such as `unity/Builds/Windows` after **Prague Drive → Build Desktop**. It derives what the folder should hold from this project's own files, then compares. Python 3 standard library only, offline. It never runs the build, never follows a symbolic link and never writes anything. Findings name paths relative to the build folder; the absolute location of the build or project is never printed.

```sh
python3 -I unity/Tools/DesktopLayout/desktop_layout.py "path/to/Windows"
python3 -I unity/Tools/DesktopLayout/desktop_layout.py "path/to/Windows" --json --strict
python3 -I unity/Tools/DesktopLayout/desktop_layout.py "path/to/Windows" --project path/to/unity
```

Exit status is 0 without errors, 1 with errors (or with warnings under `--strict`), 2 when the project settings cannot be read.

## Where the expectations come from

| Project file | What is read | Used for |
| --- | --- | --- |
| `Assets/Editor/DesktopBuild.cs` | Windows output `Windows/Prague Drive.exe`, the `Notices` array | launcher name, `<Name>_Data` folder name, `Notices/*` |
| `ProjectSettings/ProjectSettings.asset` | `productName`, `scriptingBackend: Standalone` (0 = Mono) | fallback name; a non-Mono project is an error |
| `ProjectSettings/ProjectVersion.txt` | `m_EditorVersion` | warning if not 6000.3 |
| `Packages/manifest.json` | built-in modules and URP | expected engine and URP assemblies |
| `Assets/**/*.cs` outside `Editor` folders | `using` namespaces | class-library assemblies such as `System.Numerics` |
| `Assets/**/*.asmdef` (none today) | runtime assembly names | expected `<name>.dll`; editor-only definitions are skipped |

## Checks

| Severity | Check |
| --- | --- |
| error | `<Name>.exe`, `UnityPlayer.dll`, `MonoBleedingEdge/EmbedRuntime/mono-2.0-bdwgc.dll` missing, not a PE image, or not x64 |
| error | `<Name>_Data` missing, or another `*_Data` folder that does not match the launcher |
| error | `Notices/CREDITS.txt`, `Notices/barlow-OFL.txt` missing or empty |
| error | `<Name>_Data/globalgamemanagers` missing or empty; `Managed` missing or empty |
| error | `Managed/mscorlib.dll`, `UnityEngine.CoreModule.dll`, `Assembly-CSharp.dll` missing |
| error | any `Managed/*.dll` without an `MZ`/PE header or without a .NET (CLI) header |
| error | `UnityEditor*` or `Assembly-CSharp-Editor*` in `Managed` |
| error | `GameAssembly.dll` or `<Name>_Data/il2cpp_data` (IL2CPP output) |
| error | any symbolic link anywhere in the folder, or a linked build folder; nothing behind a link is read |
| warning | module assemblies from `manifest.json` (for example `UnityEngine.PhysicsModule.dll`), `Unity.RenderPipelines.Universal.Runtime.dll`, `Unity.RenderPipelines.Core.Runtime.dll`, `netstandard.dll`, `System.dll`, `System.Core.dll`, `UnityEngine.dll`, `System.IO.Compression.dll`, `System.Numerics.dll` (or `System.Numerics.Vectors.dll`) |
| warning | `UnityCrashHandler64.exe` (x64 if present), `MonoBleedingEdge/etc/mono/config`, `<Name>_Data/boot.config`, `<Name>_Data/Resources/unity default resources`; extra launchers |

## Template checks

The header reader identified the launcher, UnityPlayer and Mono x64 runtime supplied with Unity 6000.3.30f1. It also distinguished the 32-bit and ARM64 variants. All 82 engine assemblies in the x64 Mono template had a CLI header. The player template does not contain this game's scripts or the project's imported packages.

## Assumptions and limits

- The first full Windows player check is pending. The assembly names in the warning rows follow Unity's usual naming (`UnityEngine.<Module>Module.dll`, the URP runtime assembly names, the Mono class libraries). They are assumptions, which is why they are warnings. Managed code stripping may legitimately remove some of them. Check them against the first real build and promote or drop rows in `desktop_layout.py`.
- Managed assemblies are normally architecture-neutral PE32 images, so only native files are checked for x64.
- The PE check reads at most 64 KiB of each header. It proves a header, machine type and .NET directory, not a working binary, signature or version.
- Use a trusted project checkout. Pass the real output folder on a local drive. The tool rejects links and Windows reparse points at the folder and below it. Ancestors above the supplied folder are outside the audit. Close the build process before checking so the files stay still.
- [WindowsAudit](../WindowsAudit/README.md) covers much of the same layout with a fixed list. This tool adds the expectations derived from the project settings, the .NET header check and the editor-assembly check. The integrator may prefer to merge the two.

## Test

Synthetic fixtures with minimal PE headers: a valid build, missing project assembly, missing module (warning, fails `--strict`), alternative `System.Numerics` name, wrong architecture (x86, arm64), non-.NET managed file, editor assembly, mismatched data folder, missing launcher and notice, IL2CPP marker, non-Mono project, symlinked file, symlinked directory, symlinked root, and no absolute paths in text or JSON output. One test reads this project's real settings.

```sh
python3 -I -m unittest discover -s unity/Tools/DesktopLayout -p 'test_*.py'
```
