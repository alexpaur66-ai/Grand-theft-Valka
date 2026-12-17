"""Run the compiled three-car replay of the Anděl return loop (tasks 470-472).

1. Rebuild loop.json / predicted.json (loop.py) and stop if they changed.
2. Copy main's Simulation sources to a scratch folder and apply the pinned
   #305 saloon installer there (never to the repository).
3. Build Check/ against that scratch copy plus main's DistrictGround.cs and
   replay GT, crossover and saloon over the loop on main's Ground.bytes.

    python3 -B unity/Tools/Smichov/ReturnDrive/run_checks.py [--write]

--write refreshes compiled.json. Needs the .NET 8 SDK on PATH, NumPy and
Shapely. Exit code 1 if a gate check fails (completion, legality, contact,
saloon lock, negative controls, parking); carriageway-margin findings are
recorded but do not fail the run.
"""
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pinned  # noqa: E402

ROOT = pinned.ROOT
ASSETS = ROOT / "unity/Assets/PragueDrive"


def main(argv):
    if subprocess.run([sys.executable, "-B", str(HERE / "loop.py"), "--check"]).returncode:
        raise SystemExit("loop.json or predicted.json is stale: run loop.py")
    pinned.fetch()
    with tempfile.TemporaryDirectory(prefix="return-drive-") as tmp:
        work = pathlib.Path(tmp)
        pinned.extract(pinned.SALOON_DIR, work)
        staged = work / "repo"
        sim = staged / "unity/Assets/PragueDrive/Simulation"
        shutil.copytree(ASSETS / "Simulation", sim, ignore=shutil.ignore_patterns("*.meta"))
        installer = work / pinned.SALOON_DIR / "install.py"
        run = subprocess.run([sys.executable, "-I", "-B", str(installer), "--root", str(staged), "--write"],
                             capture_output=True, text=True)
        print(run.stdout.strip())
        if run.returncode:
            raise SystemExit("pinned #305 installer refused on this main: " + run.stderr)
        proj = work / "check"
        shutil.copytree(HERE / "Check", proj, ignore=shutil.ignore_patterns("bin", "obj"))
        out = work / "compiled.json"
        cmd = ["dotnet", "run", "-c", "Release", f"-p:SimDir={sim}", f"-p:GeoDir={ASSETS / 'Geography'}",
               "--", str(HERE / "loop.json"), str(ASSETS / "Resources/Smichov/Ground.bytes"), str(out)]
        run = subprocess.run(cmd, cwd=proj, capture_output=True, text=True)
        sys.stdout.write(run.stdout)
        sys.stderr.write(run.stderr[-4000:])
        if run.returncode:
            raise SystemExit(f"build or replay failed ({run.returncode})")
        result = json.loads(out.read_text())
        result["main"] = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                                        text=True).stdout.strip()
        if "--write" in argv:
            (HERE / "compiled.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n")
        return 1 if result["gate_failures"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
