#!/usr/bin/env python3
"""Run the StreetBay .NET check twice: on this checkout (control, no edits) and on a
scratch copy of the tracked `unity/` tree with install.py applied (STREETBAY defined).
Writes check-main.txt and check-installed.txt beside this file. Needs .NET 8 on PATH.
Run from the repository root:  python3 unity/Tools/Parking/StreetBay/run_check.py
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PROJECT = "unity/Tools/Parking/StreetBay/Check"


def dotnet(root, defines, out):
    cmd = ["dotnet", "run", "-c", "Release", "--project", str(root / PROJECT)]
    if defines:
        cmd.append(f"-p:DefineConstants={defines}")
    r = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
    text = "\n".join(l for l in r.stdout.splitlines() if not l.startswith(("  Determining", "  All projects")))
    (HERE / out).write_text(text + "\n", encoding="utf-8", newline="\n")
    tail = text.strip().splitlines()[-1] if text.strip() else r.stderr[-400:]
    print(f"{out}: exit {r.returncode}: {tail}")
    return r.returncode


def main():
    control = dotnet(ROOT, None, "check-main.txt")
    with tempfile.TemporaryDirectory(prefix="streetbay-") as tmp:
        scratch = Path(tmp)
        archive = subprocess.run(["git", "archive", "HEAD", "unity/Assets/PragueDrive", "unity/Tools/Smichov/data"],
                                 cwd=ROOT, check=True, capture_output=True).stdout
        subprocess.run(["tar", "-x", "-C", str(scratch)], input=archive, check=True)
        shutil.copytree(HERE, scratch / "unity/Tools/Parking/StreetBay",
                        ignore=shutil.ignore_patterns("bin", "obj", "check-*.txt"))
        subprocess.run([sys.executable, "-I", str(scratch / "unity/Tools/Parking/StreetBay/install.py"), "--apply"],
                       cwd=scratch, check=True)
        installed = dotnet(scratch, "TRAM_CHECK%3BSTREETBAY", "check-installed.txt")
    print("control (main) is expected to fail for the crossover and saloon; installed must pass")
    return 0 if installed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
