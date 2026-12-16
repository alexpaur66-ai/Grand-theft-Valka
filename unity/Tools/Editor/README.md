# Desktop editor checks

Open the repository’s `unity` folder with [Unity 6000.3.30f1](https://github.com/Unity-Technologies/UnityCsReference/tree/6000.3.30f1). The manifest pins [URP 17.3.0 for Unity 6000.3](https://github.com/Unity-Technologies/Graphics/blob/557f6ac22b948284f57ffae6a789751fd1f63620/Packages/com.unity.render-pipelines.universal/package.json). A fresh import needs access to Unity Package Manager. URP initializes its global settings and default volume profile on first use.

1. Choose **Prague Drive → Open Street**. The scene has an empty hierarchy by design. The game creates the camera, car and streets when Play begins.
2. Choose **Prague Drive → Check Project**. This checks the scene list, renderer, color space, input, imported shaders and game data. Enter Play and check the Console, steering, braking, curb height, sound and camera.
3. In **File → Build Profiles** select Windows x64, macOS or Linux x64. Choose **Prague Drive → Build Desktop**. Keep the whole output folder together when moving a Windows or Linux build.

## Compile scripts without starting Unity

Set `UNITY_EDITOR` to the Unity 6000.3.30f1 editor folder or executable. Use Python 3 and an editor installation with the bundled Universal 3D template and Windows Build Support (Mono). Run from the repository root.

```powershell
py -3 unity/Tools/CheckEditorCode.py --editor "$env:UNITY_EDITOR"
```

```sh
python3 unity/Tools/CheckEditorCode.py --editor "$UNITY_EDITOR"
```

The check uses Unity’s Roslyn compiler, .NET Standard 2.1 references, cached URP libraries and Windows x64 Mono player modules. It compiles the player scripts, editor runtime and editor tools into a temporary directory, then deletes the outputs. Pass `--dotnet` with a .NET host executable to override the bundled host. This checks C# API compatibility only. Run Play and the desktop build below to verify asset import, shaders and gameplay.

## Command line

On Windows, use the [PowerShell handoff](../../../docs/WINDOWS.md) to confirm the exact version and completion of this invocation. Its batch entry points issue a one-time receipt after success. The menu commands and direct calls below still work without this handshake.

Close the interactive editor first. From the repository root, set `UNITY` to the editor executable. Install build support for the requested target. For a Windows player from another operating system, use Windows Build Support (Mono).

```sh
"$UNITY" -batchmode -quit -projectPath "$PWD/unity" -buildTarget StandaloneWindows64 \
  -executeMethod PragueDrive.Editor.DesktopBuild.Check -logFile -
"$UNITY" -batchmode -quit -projectPath "$PWD/unity" -buildTarget StandaloneWindows64 \
  -executeMethod PragueDrive.Editor.DesktopBuild.Build -logFile -
```

| Target | Output under `unity/Builds/` |
| --- | --- |
| `StandaloneWindows64` | `Windows/Prague Drive.exe` |
| `StandaloneOSX` | `macOS/Prague Drive.app` |
| `StandaloneLinux64` | `Linux/Prague Drive.x86_64` |

Check that the intended platform appears in the log. Start the finished player on its target machine and repeat the drive.
