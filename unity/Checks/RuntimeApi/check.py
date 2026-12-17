#!/usr/bin/env python3
"""Compile the engine-independent runtime scripts against .NET Standard 2.1.

Unity 6 compiles the game scripts against the .NET Standard 2.1 API, but the
C# checks in unity/Checks run on .NET 8, which has more API (MathF.Tau,
Math.Clamp overloads, newer collection methods and so on). Code that uses
.NET 5+ API passes every offline check and then fails in the Unity editor.

This check builds every script under unity/Assets as one netstandard2.1
library, C# 9 (Unity 6's language version), except:

- scripts in an Editor folder (Unity compiles those into a separate
  editor-only assembly), and
- scripts that name UnityEngine or UnityEditor, plus the scripts that need
  their types: partial parts of the same type, and scripts whose only errors
  are missing types, names or namespaces declared in those excluded scripts.

Every other compile error is reported. It builds twice: as the Windows editor
(UNITY_EDITOR, UNITY_STANDALONE_WIN) and as the Windows player
(UNITY_STANDALONE_WIN). Warnings are ignored, as in Unity.

Run from anywhere with the .NET 8 SDK on PATH (the first run restores the
netstandard2.1 reference pack from NuGet):

    python3 unity/Checks/RuntimeApi/check.py          # exit 1 on compile errors
    python3 unity/Checks/RuntimeApi/check.py --list   # also list every script

It does not replace a Unity compile: scripts that use UnityEngine are not
covered, and Unity's own compiler and settings are not used.
"""
import argparse
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
from xml.sax.saxutils import escape

ROOT = pathlib.Path(__file__).resolve().parents[3]
ASSETS = ROOT / "unity" / "Assets"
CONFIGS = {
    "editor": "UNITY_EDITOR;UNITY_STANDALONE_WIN",
    "player": "UNITY_STANDALONE_WIN",
}
ENGINE = re.compile(r"\bUnity(?:Engine|Editor)\b")
DECLARED = re.compile(r"\b(?:class|struct|interface|enum|record)\s+(\w+)")
PARTIAL = re.compile(r"\bpartial\s+(?:class|struct|interface|record)\s+(\w+)")
ERROR = re.compile(r"^\s*(?P<file>[^\s(][^(]*?\.cs)\(\d+,\d+\): error (?P<code>CS\d+): (?P<msg>.*?)(?: \[[^\]]*\])?$")
MISSING = {  # error codes whose message names a missing type, namespace or name
    "CS0246": re.compile(r"The type or namespace name '(\w+)"),
    "CS0234": re.compile(r"The type or namespace name '(\w+)' does not exist in the namespace"),
    "CS0103": re.compile(r"The name '(\w+)' does not exist"),
}


def read(path):
    return path.read_text(encoding="utf-8-sig")


def project(files, defines):
    items = "\n".join(f'    <Compile Include="{escape(str(f))}" />' for f in files)
    return f"""<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <TargetFramework>netstandard2.1</TargetFramework>
    <LangVersion>9.0</LangVersion>
    <Nullable>disable</Nullable>
    <AllowUnsafeBlocks>true</AllowUnsafeBlocks>
    <EnableDefaultCompileItems>false</EnableDefaultCompileItems>
    <GenerateDocumentationFile>false</GenerateDocumentationFile>
    <DefineConstants>$(DefineConstants);{defines}</DefineConstants>
  </PropertyGroup>
  <ItemGroup>
{items}
  </ItemGroup>
</Project>
"""


def build(work, files, defines):
    (work / "RuntimeApi.csproj").write_text(project(files, defines), encoding="utf-8")
    result = subprocess.run(
        ["dotnet", "build", str(work), "-c", "Release", "-nologo", "-clp:NoSummary"],
        cwd=work, capture_output=True, text=True)
    errors = {}
    for line in result.stdout.splitlines() + result.stderr.splitlines():
        m = ERROR.match(line)
        if m:
            errors[(m["file"], line.strip())] = (pathlib.Path(m["file"]), m["code"], m["msg"])
    if result.returncode != 0 and not errors:
        sys.exit("dotnet build failed without compile errors:\n" + result.stdout[-3000:] + result.stderr[-3000:])
    return list(errors.values())


def missing_name(code, msg):
    pattern = MISSING.get(code)
    if not pattern:
        return None
    m = pattern.search(msg)
    return m.group(1) if m else None


def check(config, defines, scripts, engine, work):
    excluded = {f: "names UnityEngine or UnityEditor" for f in engine}
    engine_types = {"UnityEngine", "UnityEditor"}
    for f in engine:
        engine_types |= set(DECLARED.findall(read(f)))
    engine_partials = {t for f in engine for t in PARTIAL.findall(read(f))}
    while True:
        for f in scripts:
            if f in excluded:
                continue
            shared = set(PARTIAL.findall(read(f))) & engine_partials
            if shared:
                excluded[f] = f"partial part of {', '.join(sorted(shared))}"
        kept = [f for f in scripts if f not in excluded]
        errors = build(work, kept, defines)
        dependent = {}
        for path, code, msg in errors:
            name = missing_name(code, msg)
            if name in engine_types:
                dependent.setdefault(path.resolve(), set()).add(name)
        real = [e for e in errors if e[0].resolve() not in dependent]
        if not dependent:
            return kept, excluded, real
        for f, names in dependent.items():
            excluded[f] = "needs " + ", ".join(sorted(names))
            engine_types |= set(DECLARED.findall(read(f)))
            engine_partials |= set(PARTIAL.findall(read(f)))


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--list", action="store_true", help="list compiled and excluded scripts")
    args = parser.parse_args()
    if not shutil.which("dotnet"):
        sys.exit("dotnet is not on PATH (needs the .NET 8 SDK)")
    scripts = sorted(p.resolve() for p in ASSETS.rglob("*.cs") if "Editor" not in p.relative_to(ASSETS).parts)
    engine = [f for f in scripts if ENGINE.search(read(f))]
    failed = False
    with tempfile.TemporaryDirectory(prefix="runtime-api-") as tmp:
        for config, defines in CONFIGS.items():
            work = pathlib.Path(tmp) / config
            work.mkdir()
            kept, excluded, real = check(config, defines, scripts, engine, work)
            print(f"{config}: {len(kept)} of {len(scripts)} runtime scripts compiled for netstandard2.1, "
                  f"{len(excluded)} excluded, {len(real)} errors")
            for path, code, msg in sorted(real, key=lambda e: (str(e[0]), e[1], e[2])):
                print(f"  {path.resolve().relative_to(ROOT)}: {code}: {msg}")
            if args.list:
                for f in kept:
                    print(f"  compiled  {f.relative_to(ROOT)}")
                for f in sorted(excluded):
                    print(f"  excluded  {f.relative_to(ROOT)}  ({excluded[f]})")
            failed |= bool(real)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
