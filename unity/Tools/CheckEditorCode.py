"""Compile the project with a local Unity editor's own compiler and API references.

No editor process or project import. See Tools/Editor/README.md for usage.
"""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def find_data(editor):
    root = editor.expanduser().resolve()
    if root.is_file():
        root = root.parent
    for candidate in (root, root / "Data", root / "Editor/Data", root / "Contents",
                      root / "Unity.app/Contents", root.parent):
        if (candidate / "DotNetSdkRoslyn/csc.dll").is_file():
            return candidate
    sys.exit(f"Missing DotNetSdkRoslyn/csc.dll under {root}. Point --editor at the Unity 6 editor.")


def find_dotnet(data, override):
    if override:
        return override.expanduser().resolve()
    exe = "dotnet.exe" if os.name == "nt" else "dotnet"
    bundled = data / "NetCoreRuntime" / exe
    if bundled.is_file():
        return bundled
    if shutil.which(exe):
        return Path(shutil.which(exe))
    sys.exit("No .NET host found. Use --dotnet to specify its executable.")


def package_references(project, data):
    packages = data / "Resources/PackageManager"
    urp = "com.unity.render-pipelines.universal"
    installed = json.loads((packages / "BuiltInPackages" / urp / "package.json").read_text("utf-8"))["version"]
    requested = json.loads((project / "Packages/manifest.json").read_text("utf-8"))["dependencies"][urp]
    if installed != requested:
        sys.exit(f"Installed URP {installed} differs from requested {requested}.")
    # Unity's 3D template ships compiled assemblies for its bundled URP version.
    # Do not reference the template's Assembly-CSharp or editor scripts.
    templates = packages / "ProjectTemplates/libcache"
    names = ("Unity.RenderPipelines.Universal.Runtime", "Unity.RenderPipelines.Universal.Config.Runtime",
             "Unity.RenderPipelines.Core.Runtime", "Unity.RenderPipelines.Core.Runtime.Shared",
             "Unity.Mathematics", "Unity.Collections", "Unity.Burst")
    for folder in sorted(templates.glob("com.unity.template.3d-cross-platform-*/ScriptAssemblies")):
        refs = [folder / (name + ".dll") for name in names]
        if all(path.is_file() for path in refs):
            print(f"Installed URP {installed}, using {folder.parent.name} assembly metadata.")
            return refs
    sys.exit("Missing URP 3D template assembly cache. Use an editor distribution with the 3D template installed.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--editor", required=True, type=Path, help="Local Unity editor folder or executable")
    parser.add_argument("--dotnet", type=Path, help="Optional .NET host executable, defaults to Unity's runtime")
    parser.add_argument("--project", type=Path, default=Path(__file__).resolve().parents[1],
                        help="Unity project root, defaults to this script's project")
    args = parser.parse_args()
    data = find_data(args.editor)
    project = args.project.resolve()
    dotnet = find_dotnet(data, args.dotnet)
    compiler = data / "DotNetSdkRoslyn/csc.dll"
    env = dict(os.environ, DOTNET_ROLL_FORWARD="Major", DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1")
    print("Unity-provided Roslyn version", flush=True)
    subprocess.run([dotnet, compiler, "-version"], env=env, check=True)

    ns = data / "NetStandard"
    common = [ns / "ref/2.1.0/netstandard.dll", *sorted((ns / "compat/2.1.0/shims").rglob("*.dll")),
              *sorted((ns / "Extensions/2.0.0").glob("*.dll")), *package_references(project, data)]
    editor = data / "Managed/UnityEngine"
    player = data / "PlaybackEngines/WindowsStandaloneSupport/Variations/win64_player_nondevelopment_mono/Data/Managed"
    player_refs = sorted(player.glob("UnityEngine*.dll"))
    editor_refs = sorted(editor.glob("UnityEngine*.dll")) + sorted(editor.glob("UnityEditor*.dll"))
    if not player_refs:
        sys.exit("Missing Windows x64 Mono references. Install Windows Build Support (Mono) for this editor.")
    if not editor_refs:
        sys.exit(f"Missing editor references in {editor}.")
    runtime, tools = [], []
    for src in sorted((project / "Assets").rglob("*.cs")):
        (tools if "Editor" in src.relative_to(project).parts else runtime).append(src)
    if not runtime or not tools:
        sys.exit(f"Expected both runtime and Editor scripts under {project / 'Assets'}.")
    defines = ("UNITY_6000_3;UNITY_6000_3_OR_NEWER;UNITY_6000_0_OR_NEWER;NET_STANDARD_2_1;"
               "NET_STANDARD_2_0;NET_STANDARD;UNITY_64;UNITY_STANDALONE;UNITY_STANDALONE_WIN;"
               "ENABLE_MONO;ENABLE_LEGACY_INPUT_MANAGER;ENABLE_AUDIO")
    platform = "WIN" if os.name == "nt" else "OSX" if sys.platform == "darwin" else "LINUX"

    def compile_group(label, refs, scripts, output, is_editor):
        print(f"{label} ({len(scripts)} scripts)", flush=True)
        symbols = defines + (";UNITY_EDITOR;UNITY_EDITOR_" + platform if is_editor else "")
        # A response file avoids the Windows command length limit for many DLLs.
        rsp = output.with_suffix(".rsp")
        options = ["-nostdlib+", "-langversion:9", "-target:library", "-warn:4", "-warnaserror+",
                   "-deterministic+", "-unsafe-", "-define:" + symbols, f'-out:"{output}"']
        options.extend(f'-reference:"{path}"' for path in common + refs)
        options.extend(f'"{src}"' for src in scripts)
        rsp.write_text("\n".join(options) + "\n", encoding="utf-8")
        result = subprocess.run([dotnet, compiler, "-nologo", "-noconfig", "@" + str(rsp)], env=env, cwd=project)
        if result.returncode:
            sys.exit(result.returncode)
        print(f"PASS {output.name} ({output.stat().st_size} bytes)")

    with tempfile.TemporaryDirectory(prefix="prague-compile-") as work:
        target = Path(work)
        compile_group("Windows x64 Mono player", player_refs, runtime, target / "PragueDrive.Win64.dll", False)
        compile_group("Editor runtime", editor_refs, runtime, target / "Assembly-CSharp.dll", True)
        compile_group("Editor tools", editor_refs + [target / "Assembly-CSharp.dll"], tools,
                      target / "Assembly-CSharp-Editor.dll", True)
    print("Compile-only. Does not verify serialization, graphics, scene bootstrap, linking or player execution.")


if __name__ == "__main__":
    main()
