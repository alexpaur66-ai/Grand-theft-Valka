"""Compare production to a pinned, independent two-car simulation with .NET 8.

Works from a source ZIP. --study replays the original anchored edit in a
temporary directory as a separate third build. --write records only live.json.
"""
import argparse
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
GAME = HERE.parents[3] / 'unity/Assets/PragueDrive'
sys.path.insert(0, str(HERE))  # Allow isolated Python (-I) in CI.
import install  # noqa: E402
import saloon_baseline  # noqa: E402


def build(work, profile, sim=None):
    print(f'Building {profile}', flush=True)
    proj = work / profile
    shutil.copytree(HERE / 'Check', proj, ignore=shutil.ignore_patterns('bin', 'obj'))
    out = proj / 'out'
    cmd = ['dotnet', 'run', '-c', 'Release', f'-p:Profile={profile}']
    cmd.append(f'-p:Game={GAME}' if sim is None else f'-p:SimDir={sim}')
    run = subprocess.run([*cmd, '--', str(out)], cwd=proj)
    if run.returncode:
        raise SystemExit(f'{profile} build or checks failed ({run.returncode})')
    return out


def traces(out):
    rows = (out / 'traces.txt').read_text().splitlines()
    result = dict(line.split(' ', 1) for line in rows)
    expected = {f'{body}_{run}_{hz}hz' for body in ('gt', 'crossover')
                for run in ('weave', 'hill', 'reverse') for hz in (30, 60, 144)}
    if set(result) != expected or len(rows) != len(expected):
        raise SystemExit('Missing, duplicate or unexpected trace')
    return result


def compare(reference, out):
    other = traces(out)
    changed = [k for k in reference if other[k] != reference[k]]
    if changed:
        raise SystemExit(f'{out.parent.name} trace differences: {", ".join(changed)}')
    print(f'{out.parent.name} matches {len(reference)} two-car traces', flush=True)
    return json.loads((out / 'saloon.json').read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study', action='store_true', help='also run the original #305 experiment')
    parser.add_argument('--write', action='store_true', help='refresh live.json on success')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='saloon-dyn-') as tmp:
        work = pathlib.Path(tmp)
        baseline = work / 'Original'
        saloon_baseline.restore(baseline)
        reference = traces(build(work, 'Baseline', baseline))
        result = compare(reference, build(work, 'Live'))
        if args.study:
            staged = work / 'repo'
            saloon_baseline.restore(staged / install.SIM)
            if install.main(['--root', str(staged), '--write']):
                raise SystemExit('Historical installer refused')
            study = compare(reference, build(work, 'Study', staged / install.SIM))
            recorded = json.loads((HERE / 'report.json').read_text())
            if set(study) != set(recorded['saloon']):
                raise SystemExit('Study metrics differ from the original packet')
            print('Study metrics', json.dumps(study, indent=1))
        if args.write:
            data = {'baseline': saloon_baseline.BASE, 'matching_two_car_traces': len(reference),
                    'saloon': result}
            (HERE / 'live.json').write_text(json.dumps(data, indent=1) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
