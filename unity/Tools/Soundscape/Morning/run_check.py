#!/usr/bin/env python3
"""Build two scratch checkouts of HEAD, install the layer in one, and compare.

1. base: pristine `unity/` from HEAD. installed: the same plus install.py --apply.
2. Build Check/Program.cs against each (MORNING defined only on installed).
   The HASH lines of the existing looks must match exactly.
3. Run unity/Checks/Sound and unity/Checks/MixTransitions on both and compare
   their output with timing lines removed.
4. With --clips, render the A/B clips and encode them to MP3 with ffmpeg.

Needs the .NET 8 SDK (DOTNET, default /tmp/dn/sdk/dotnet). Writes
check-output.txt next to this script. Nothing in the repository is changed.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..', '..', '..'))
DOTNET = os.environ.get('DOTNET', '/tmp/dn/sdk/dotnet')
TIMING = re.compile(r'\b\d+(\.\d+)?\s*(ms|µs|us|s)\b|elapsed|Elapsed|time', re.I)


def sh(cmd, cwd, env=None, check=True):
    r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)
    if check and r.returncode != 0:
        sys.stdout.write(r.stdout + r.stderr)
        raise SystemExit(f'failed: {" ".join(cmd)}')
    return r


def scratch(where, install):
    os.makedirs(where)
    archive = subprocess.run(['git', 'archive', 'HEAD', 'unity'], cwd=ROOT, capture_output=True, check=True).stdout
    subprocess.run(['tar', '-x', '-C', where], input=archive, check=True)
    # Commit-independent: use this folder's working copy of the layer.
    if install:
        sh([sys.executable, '-I', os.path.join(HERE, 'install.py'), '--root', where, '--apply'], ROOT)
        sh([sys.executable, '-I', '-B', os.path.join(where, 'unity/Tools/metadata.py'), '--write'], where)
    proj = os.path.join(where, 'unity/Checks/MorningWake')
    os.makedirs(proj)
    text = open(os.path.join(where, 'unity/Checks/Sound/Sound.csproj'), encoding='utf-8').read()
    if install:
        text = text.replace('<DefineConstants>TRAM_CHECK</DefineConstants>',
                            '<DefineConstants>TRAM_CHECK;MORNING</DefineConstants>')
    text = text.replace('<TreatWarningsAsErrors>true</TreatWarningsAsErrors>',
                        '<TreatWarningsAsErrors>true</TreatWarningsAsErrors>\n    <NoWarn>CS0649</NoWarn>')
    open(os.path.join(proj, 'MorningWake.csproj'), 'w', encoding='utf-8').write(text)
    shutil.copyfile(os.path.join(HERE, 'Check/Program.cs'), os.path.join(proj, 'Program.cs'))


def run(where, project, env=None):
    env = dict(os.environ, DOTNET_CLI_TELEMETRY_OPTOUT='1', DOTNET_NOLOGO='1', **(env or {}))
    r = sh([DOTNET, 'run', '-c', 'Release', '--project', project], where, env, check=False)
    return r.returncode, r.stdout + r.stderr


def stable(text):
    return [l for l in text.splitlines() if l.strip() and not TIMING.search(l) and 'warn' not in l.lower()]


def main(argv):
    clips = '--clips' in argv
    tmp = tempfile.mkdtemp(prefix='morning-')
    base, inst = os.path.join(tmp, 'base'), os.path.join(tmp, 'installed')
    scratch(base, False)
    scratch(inst, True)
    lines = []
    rc0, out0 = run(base, 'unity/Checks/MorningWake')
    env = {'MORNING_CLIPS': os.path.join(tmp, 'clips')} if clips else None
    rc1, out1 = run(inst, 'unity/Checks/MorningWake', env)
    h0 = [l for l in out0.splitlines() if l.startswith('HASH')]
    h1 = [l for l in out1.splitlines() if l.startswith('HASH')]
    if rc1 != 0 or rc0 != 0:
        sys.stdout.write(out0[-3000:] + '\n----\n' + out1[-6000:])
    lines.append(f'== MorningWake check, pristine (exit {rc0})')
    lines += h0
    lines.append(f'== MorningWake check, installed (exit {rc1})')
    lines += [l for l in out1.splitlines() if l.strip() and 'warn' not in l.lower()]
    same = h0 == h1 and len(h0) == 12
    lines.append(f'{"PASS" if same else "FAIL"} existing looks bit-identical: {len(h0)} hashes, '
                 f'{sum(a == b for a, b in zip(h0, h1))} equal')
    ok = rc0 == 0 and rc1 == 0 and same
    for project in ('unity/Checks/Sound', 'unity/Checks/MixTransitions'):
        ra, oa = run(base, project)
        rb, ob = run(inst, project)
        eq = stable(oa) == stable(ob)
        lines.append(f'{"PASS" if eq and ra == rb == 0 else "FAIL"} {project}: exit {ra} / {rb}, '
                     f'{len(stable(ob))} non-timing lines, identical: {eq}')
        ok &= eq and ra == rb == 0
    if clips and os.path.isdir(os.path.join(tmp, 'clips')):
        out = os.path.join(HERE, 'clips')
        os.makedirs(out, exist_ok=True)
        for name in sorted(os.listdir(os.path.join(tmp, 'clips'))):
            src = os.path.join(tmp, 'clips', name)
            dst = os.path.join(out, name.replace('.f32', '.mp3'))
            sh(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', '48000', '-ac', '2', '-i', src,
                '-b:a', '64k', '-map_metadata', '-1', '-fflags', '+bitexact', dst], ROOT)
            lines.append(f'clip {os.path.basename(dst)}: {os.path.getsize(dst)} B '
                         '(first half layer off, second half on, same inputs)')
    text = '\n'.join(lines) + '\n'
    open(os.path.join(HERE, 'check-output.txt'), 'w', encoding='utf-8', newline='\n').write(text)
    sys.stdout.write(text)
    shutil.rmtree(tmp, ignore_errors=True)
    raise SystemExit(0 if ok else 1)


if __name__ == '__main__':
    main(sys.argv[1:])
