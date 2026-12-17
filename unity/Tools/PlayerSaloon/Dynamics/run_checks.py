"""Build the drive model twice and compare (tasks 392-394).

1. Baseline: main's Simulation sources, unpatched.
2. Saloon: a scratch copy of the same sources with install.py applied, built
   with SALOON defined so the saloon checks run too.

GT and crossover traces (3 scenarios x 30/60/144 Hz, 17 values per frame)
must hash identically in both builds. Needs the .NET 8 SDK on PATH.

    python3 unity/Tools/PlayerSaloon/Dynamics/run_checks.py [--write]

--write refreshes report.json beside this file.
"""
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]
SIM = ROOT / "unity/Assets/PragueDrive/Simulation"
sys.path.insert(0, str(HERE))
import install  # noqa: E402


def build_and_run(work, sim_dir, saloon):
    proj = work / ("saloon" if saloon else "baseline")
    shutil.copytree(HERE / "Check", proj, ignore=shutil.ignore_patterns("bin", "obj"))
    out = proj / "out"
    cmd = ["dotnet", "run", "-c", "Release", f"-p:SimDir={sim_dir}", "--", str(out)]
    if saloon:
        cmd[4:4] = ["-p:DefineConstants=SALOON"]
    run = subprocess.run(cmd, cwd=proj, capture_output=True, text=True)
    sys.stdout.write(run.stdout)
    sys.stderr.write(run.stderr[-4000:])
    if run.returncode:
        raise SystemExit(f"{proj.name} build or checks failed ({run.returncode})")
    return out


def main():
    write = "--write" in sys.argv
    with tempfile.TemporaryDirectory(prefix="saloon-dyn-") as tmp:
        work = pathlib.Path(tmp)
        staged = work / "repo"
        shutil.copytree(SIM, staged / install.SIM, ignore=shutil.ignore_patterns("*.meta"))
        if install.main(["--root", str(staged), "--write"]):
            raise SystemExit("installer refused")
        base = build_and_run(work, SIM, False)
        sal = build_and_run(work, staged / install.SIM, True)
        a = (base / "traces.txt").read_text().splitlines()
        b = (sal / "traces.txt").read_text().splitlines()
        same = a == b
        print(f"GT/crossover traces identical: {same} ({len(a)} traces)")
        result = json.loads((sal / "saloon.json").read_text())
        report = {
            "base": install.BASE,
            "anchored_edits": sum(len(e) for _, e in install.PLAN),
            "gt_crossover_traces": len(a),
            "gt_crossover_traces_identical": same,
            "trace_hashes": dict(line.split(" ", 1) for line in a),
            "saloon": result,
        }
        if write:
            (HERE / "report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n")
        return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())
