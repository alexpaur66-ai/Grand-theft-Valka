#!/usr/bin/env python3
"""Regenerate everything that samples the district ground, in order, and
report what moved in plan.

A ground change (lidar, a stopgap, a new pad, a heights batch) touches every
generator that samples Ground.bytes, geometry.elevation() or a bake made from
them. This script runs the core bake chain in its required order, then every
other generator that has a ``--check`` flag, repeating until no generator is
stale (a fixed point), and lists the changed outputs.

For each changed CSV or JSON output it compares x/z coordinates row by row
(CSV columns named x and z, or X and Z; JSON objects with x and z keys,
``xz`` pairs, and flat ``outline`` lists) and reports the largest horizontal
move. A height-only change shows as 0 m in plan. This is a heuristic: it
cannot see positions stored under other names or inside binary bakes, which
are listed as changed with no plan figure.

    python3 -I unity/Tools/regen_ground.py --report-only out.md   # scratch worktree, no changes here
    python3 -I unity/Tools/regen_ground.py                        # regenerate in this checkout
    python3 -I unity/Tools/regen_ground.py --baseline <commit>    # skip generators already stale there

Generators whose --check already fails at the baseline commit are skipped,
so a pre-existing failure is never rewritten as a side effect.
"""
import argparse
import csv
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Core chain. Order matters: see the "Cascade lessons" in the lidar ground
# report. bank_path and link_furniture after street and before SouthGardens
# and the second fixtures pass; HillGates before the Konvářce layer; the
# Drive link road profile before the street bake that reads it.
CORE = [
    'unity/Tools/Smichov/grading.py --write',
    'unity/Tools/Smichov/buildings.py',
    'unity/Tools/Architecture/distance_art.py',
    'unity/Tools/Smichov/foliage.py',
    'unity/Tools/Smichov/fixtures.py',
    'unity/Tools/Smichov/SouthCourt/court.py',
    'unity/Tools/Smichov/street.py',
    'unity/Tools/Smichov/DriveLinks/link.py',
    'unity/Tools/Architecture/distance.py --linked',
    'unity/Tools/Fleet/build.py',
    'unity/Tools/MotorPool/HillParking/hill_parking.py',
    'unity/Tools/Smichov/LinkFurniture/link_furniture.py',
    'unity/Tools/Smichov/fixtures.py',
    'unity/Tools/Smichov/gardens.py',
    'unity/Tools/Smichov/Terminal/build.py',
    'unity/Tools/Smichov/street.py',
    'unity/Tools/Smichov/banks.py',
    'unity/Tools/Smichov/details.py',
    'unity/Tools/Smichov/Domovy/domovy.py',
    'unity/Tools/Smichov/DomovyStudy/study.py',
    'unity/Tools/Smichov/DomovyEdge/edge.py',
    'unity/Tools/Smichov/DomovyLife/domovy_life.py',
    'unity/Tools/Smichov/BankPath/bank_path.py',
    'unity/Tools/Smichov/SouthGardens/build.py',
    'unity/Tools/Smichov/SouthGardens/evidence.py',
    'unity/Tools/Smichov/HillGates/gates.py',
    'unity/Tools/Smichov/Konvarce/layer.py',
    'unity/Tools/Smichov/HillHomes/draw.py',
    'unity/Tools/Smichov/street.py',
    'unity/Tools/Smichov/DomovyLife/domovy_life.py',
    'unity/Tools/Smichov/SouthCourt/court.py --pack',
    'unity/Tools/Smichov/SouthCourt/drive_plan.py',
    'unity/Tools/Smichov/tactile.py',
    'unity/Tools/Smichov/lightmap.py',
    'unity/Tools/Smichov/atlas.py',
    'unity/Tools/StreetNames/build.py',
    'unity/Tools/Crowd/routes.py',
    'unity/Tools/Traffic/bake.py',
    'unity/Tools/MotorPool/check.py',
]
LAST = 'unity/Tools/metadata.py --write'
CHECK_FLAG = re.compile(r"""add_argument\(\s*['"]--check['"]|['"]--check['"]\s+in\s+sys\.argv""")
TIMEOUT = 900


def run(root, command, timeout=TIMEOUT):
    args = [sys.executable, '-B', *command.split()]
    start = time.time()
    try:
        p = subprocess.run(args, cwd=root, capture_output=True, text=True, errors='replace', timeout=timeout)
        code, tail = p.returncode, (p.stdout + p.stderr).strip().splitlines()[-3:]
    except subprocess.TimeoutExpired:
        code, tail = 124, ['timed out']
    return code, time.time() - start, tail


def checkers(root):
    found = []
    for path in sorted((root / 'unity/Tools').rglob('*.py')):
        if any(part in ('bin', 'obj', '__pycache__', 'node_modules') for part in path.parts):
            continue
        try:
            text = path.read_text(encoding='utf-8')
        except UnicodeDecodeError:
            continue
        if CHECK_FLAG.search(text):
            found.append(path.relative_to(root).as_posix())
    return found


def git(root, *args, binary=False):
    p = subprocess.run(['git', *args], cwd=root, capture_output=True, check=True)
    return p.stdout if binary else p.stdout.decode('utf-8', errors='replace')


def worktree(ref, with_local_changes):
    tmp = Path(tempfile.mkdtemp(prefix='regen-'))
    subprocess.run(['git', 'worktree', 'add', '-q', '--detach', str(tmp), ref], cwd=ROOT, check=True)
    if with_local_changes:
        patch = git(ROOT, 'diff', '--binary', 'HEAD', binary=True)
        if patch:
            subprocess.run(['git', 'apply', '--whitespace=nowarn'], cwd=tmp, input=patch, check=True)
    # Untracked inputs some bakes read (the font files in node_modules).
    if (ROOT / 'node_modules').is_dir():
        (tmp / 'node_modules').symlink_to(ROOT / 'node_modules')
    return tmp


def drop(tmp):
    subprocess.run(['git', 'worktree', 'remove', '--force', str(tmp)], cwd=ROOT, check=False)
    shutil.rmtree(tmp, ignore_errors=True)


def failing_at(ref, names, log):
    tmp = worktree(ref, False)
    try:
        bad = set()
        for name in names:
            code, _, _ = run(tmp, f'{name} --check', timeout=600)
            if code:
                bad.add(name)
        log(f'{len(bad)} of {len(names)} generators already stale or failing at {ref}')
        return bad
    finally:
        drop(tmp)


# ---- plan comparison -------------------------------------------------------

def _csv_points(text):
    rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        return None
    head = [h.strip().lower() for h in rows[0]]
    for xs, zs in (('x', 'z'), ('x_m', 'z_m'), ('eye_x', 'eye_z')):
        if xs in head and zs in head:
            ix, iz = head.index(xs), head.index(zs)
            out = []
            for r in rows[1:]:
                try:
                    out.append((float(r[ix]), float(r[iz])))
                except (ValueError, IndexError):
                    out.append(None)
            return out
    return None


def _json_points(node, path='', out=None):
    out = {} if out is None else out
    if isinstance(node, dict):
        if all(k in node and isinstance(node[k], (int, float)) for k in ('x', 'z')):
            out[path] = [(float(node['x']), float(node['z']))]
        for k, v in node.items():
            if k in ('xz', 'outline') and isinstance(v, list) and v:
                flat = [c for c in (sum(v, []) if isinstance(v[0], list) else v)]
                if all(isinstance(c, (int, float)) for c in flat) and len(flat) % 2 == 0:
                    out[f'{path}/{k}'] = list(zip(flat[0::2], flat[1::2]))
                    continue
            _json_points(v, f'{path}/{k}', out)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _json_points(v, f'{path}[{i}]', out)
    return out


def plan_move(old, new, name):
    """(largest move m, count moved > 1 cm, note) or None when not comparable."""
    pairs = []
    if name.endswith('.csv'):
        a, b = _csv_points(old), _csv_points(new)
        if a is None or b is None:
            return None
        if len(a) != len(b):
            return (math.nan, 0, f'rows {len(a)} -> {len(b)}')
        pairs = [(p, q) for p, q in zip(a, b) if p and q]
    elif name.endswith('.json'):
        try:
            a, b = _json_points(json.loads(old)), _json_points(json.loads(new))
        except json.JSONDecodeError:
            return None
        if not a and not b:
            return None
        if set(a) != set(b):
            return (math.nan, 0, f'positioned items {len(a)} -> {len(b)}')
        for key in a:
            if len(a[key]) != len(b[key]):
                return (math.nan, 0, f'{key}: points {len(a[key])} -> {len(b[key])}')
            pairs += list(zip(a[key], b[key]))
    else:
        return None
    moves = [math.hypot(q[0]-p[0], q[1]-p[1]) for p, q in pairs]
    return (max(moves, default=0.0), sum(m > .01 for m in moves), '')


def changed_report(root, base):
    names = [n for n in git(root, 'diff', '--name-only', base).splitlines() if n]
    lines = []
    for name in names:
        try:
            old_bytes = git(root, 'show', f'{base}:{name}', binary=True)
        except subprocess.CalledProcessError:
            lines.append((name, 'new file', ''))
            continue
        path = root / name
        if not path.exists():
            lines.append((name, 'deleted', ''))
            continue
        try:
            old = old_bytes.decode('utf-8')
            new = path.read_text(encoding='utf-8')
        except UnicodeDecodeError:
            lines.append((name, 'binary', 'no plan figure'))
            continue
        move = plan_move(old, new, name)
        if move is None:
            lines.append((name, 'changed', 'no x/z found'))
        elif move[2]:
            lines.append((name, 'COUNT CHANGED', move[2]))
        else:
            lines.append((name, f'{move[0]:.3f} m' if move[0] > .01 else 'height only',
                          f'{move[1]} items moved > 1 cm' if move[1] else ''))
    return lines


# ---- main -------------------------------------------------------------------

def regenerate(root, skip, log):
    for command in CORE:
        code, secs, tail = run(root, command)
        log(f'core {command}: exit {code} in {secs:.0f} s' + ('' if not code else f' :: {" | ".join(tail)}'))
    names = [n for n in checkers(root) if n not in skip]
    for sweep in range(1, 4):
        stale = []
        for name in names:
            code, _, _ = run(root, f'{name} --check', timeout=600)
            if code:
                stale.append(name)
        log(f'sweep {sweep}: {len(stale)} stale')
        if not stale:
            break
        for name in stale:
            code, secs, tail = run(root, name)
            log(f'  regenerate {name}: exit {code} in {secs:.0f} s' + ('' if not code else f' :: {" | ".join(tail)}'))
    else:
        log('still stale after 3 sweeps: ' + ', '.join(stale))
    code, _, tail = run(root, LAST)
    log(f'{LAST}: exit {code}')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--report-only', metavar='OUT', help='work in a scratch worktree and write the report here')
    ap.add_argument('--baseline', help='skip generators whose --check already fails at this commit')
    ap.add_argument('--compare', default='HEAD', help='commit the plan report compares against (default HEAD)')
    args = ap.parse_args(argv)
    notes = []

    def log(text):
        notes.append(text)
        print(text, flush=True)

    skip = failing_at(args.baseline, checkers(ROOT), log) if args.baseline else set()
    root = worktree('HEAD', True) if args.report_only else ROOT
    try:
        regenerate(root, skip, log)
        lines = changed_report(root, args.compare)
    finally:
        if args.report_only:
            drop(root)
    out = ['# Ground regeneration report', '', f'Compared with {args.compare}.', '',
           '| Output | Largest move in plan | Note |', '|---|---|---|']
    out += [f'| `{n}` | {m} | {t} |' for n, m, t in lines]
    out += ['', '## Log', ''] + [f'- {n}' for n in notes]
    text = '\n'.join(out) + '\n'
    if args.report_only:
        Path(args.report_only).write_text(text, encoding='utf-8')
    else:
        print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
