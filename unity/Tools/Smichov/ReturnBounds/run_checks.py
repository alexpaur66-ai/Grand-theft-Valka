"""Run the existing C# checks that read the district bounds, in a given checkout.

    python3 -I unity/Tools/Smichov/ReturnBounds/run_checks.py --repo <checkout> --out <file.json> [--dotnet PATH]

Records exit code and the last output line of each project. Used before and
after install.py on a scratch copy; nothing in the checkout is changed except
the bin/obj folders that dotnet creates.
"""
import argparse
import json
import subprocess
import time
from pathlib import Path

CHECKS = ['MapView', 'DrivePin', 'ParkingMemory', 'Parking', 'ParkingPlaces', 'Route', 'PedestrianAccess',
          'RecoveryStress', 'Wayfinding', 'StreetSearch', 'DistrictMap', 'FootRoute', 'Walking',
          'DestinationReach', 'Navigation', 'PhotoWalk']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--dotnet', default='dotnet')
    ap.add_argument('--only', nargs='*')
    args = ap.parse_args()
    repo = Path(args.repo).resolve()
    result = {}
    for name in args.only or CHECKS:
        project = repo / 'unity/Checks' / name
        if not project.is_dir():
            result[name] = {'exit': None, 'tail': 'missing'}
            continue
        start = time.time()
        run = subprocess.run([args.dotnet, 'run', '-c', 'Release', '--project', str(project)],
                             cwd=repo, capture_output=True, text=True, timeout=900)
        lines = [l for l in (run.stdout + run.stderr).splitlines() if l.strip()]
        fails = [l for l in lines if l.lstrip().startswith(('FAIL', 'error'))][:5]
        result[name] = {'exit': run.returncode, 'tail': lines[-1] if lines else '',
                        'fails': fails, 'seconds': round(time.time() - start, 1)}
        print(name, run.returncode, result[name]['tail'][:120], flush=True)
    Path(args.out).write_text(json.dumps(result, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
