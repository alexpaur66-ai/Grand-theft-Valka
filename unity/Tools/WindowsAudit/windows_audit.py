"""Read-only audit of an extracted Unity 6 x64 Mono Windows player folder.

Standard library only. The audit never executes, installs, fetches or writes
anything. It only lists directories and reads small file headers.

    python3 -I windows_audit.py "path/to/Windows" [--name "Prague Drive"] [--json] [--strict]

Exit status: 0 no errors, 1 errors (or warnings with --strict), 2 usage.
See README.md for the sources and assumptions behind the required paths.
"""
import argparse
import json
import os
import re
import stat
import struct
import sys

ERROR = 'error'
WARNING = 'warning'
OK = 'ok'

CRASH_HANDLER = 'UnityCrashHandler64.exe'
NOTICES = ('CREDITS.txt', 'barlow-OFL.txt')
MACHINE_X64 = 0x8664
MACHINE_NAMES = {0x014C: 'x86', 0x8664: 'x64', 0xAA64: 'arm64'}

# (relative path under <Name>_Data, severity when absent, kind, why)
DATA_FILES = (
    ('Managed', ERROR, 'dir', 'managed assemblies for the Mono scripting backend'),
    ('Managed/mscorlib.dll', ERROR, 'file', 'Mono class library'),
    ('Managed/UnityEngine.CoreModule.dll', ERROR, 'file', 'Unity engine core module'),
    ('Managed/Assembly-CSharp.dll', ERROR, 'file', 'compiled project scripts'),
    ('globalgamemanagers', ERROR, 'file', 'global player settings'),
    ('Resources/unity default resources', ERROR, 'file', 'built-in engine resources'),
    ('boot.config', WARNING, 'file', 'player boot configuration'),
    ('app.info', WARNING, 'file', 'company and product name'),
)
# Relative to the player root.
ROOT_FILES = (
    ('UnityPlayer.dll', ERROR, 'file', 'Unity player runtime'),
    ('MonoBleedingEdge', ERROR, 'dir', 'embedded Mono runtime'),
    ('MonoBleedingEdge/EmbedRuntime/mono-2.0-bdwgc.dll', ERROR, 'file', 'Mono runtime library'),
    ('MonoBleedingEdge/etc/mono/config', WARNING, 'file', 'Mono configuration'),
    (CRASH_HANDLER, WARNING, 'file', 'Unity crash handler'),
)
# Root files that must also be x64 PE images.
PE_RUNTIME = ('UnityPlayer.dll', 'MonoBleedingEdge/EmbedRuntime/mono-2.0-bdwgc.dll')
# Scene files written by the player build: level0, level1, ...
LEVEL_RE = re.compile(r'level\d+$')
# Present only in IL2CPP players; this audit targets the Mono backend.
IL2CPP_MARKERS = ('GameAssembly.dll', '{data}/il2cpp_data')


class Finding:
    def __init__(self, check, status, path, evidence):
        self.check, self.status, self.path, self.evidence = check, status, path, evidence

    def as_dict(self):
        return {'check': self.check, 'status': self.status, 'path': self.path, 'evidence': self.evidence}


class Report:
    def __init__(self, root):
        self.root = root
        self.findings = []

    def add(self, check, status, path, evidence):
        self.findings.append(Finding(check, status, path, evidence))

    def count(self, status):
        return sum(1 for f in self.findings if f.status == status)

    @property
    def errors(self):
        return self.count(ERROR)

    @property
    def warnings(self):
        return self.count(WARNING)

    def exit_code(self, strict=False):
        return 1 if self.errors or (strict and self.warnings) else 0


class AccessError(Exception):
    """A path exists but cannot be examined (permissions, loops, I/O)."""

    def __init__(self, exc):
        super().__init__(exc.strerror or str(exc))
        self.reason = exc.strerror or str(exc)


def _lstat(path):
    """lstat, or None if the path is absent. Other failures raise AccessError."""
    try:
        return os.lstat(path)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError as exc:
        raise AccessError(exc)


def _walk(root, rel):
    """lstat each component of rel under root. Returns (stat, bad_rel).

    Stops at the first symbolic link, or at a non-directory ancestor, without
    looking inside it. bad_rel names that component; stat is None if absent.
    """
    parts = rel.split('/')
    path = root
    for i, part in enumerate(parts):
        path = os.path.join(path, part)
        st = _lstat(path)
        if st is None:
            return None, None
        here = '/'.join(parts[:i + 1])
        if stat.S_ISLNK(st.st_mode):
            return st, here
        if i < len(parts) - 1 and not stat.S_ISDIR(st.st_mode):
            return st, here
    return st, None


def _open(path):
    """Open for reading without following a final symbolic link where the OS can."""
    flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_BINARY', 0)
    return os.fdopen(os.open(path, flags), 'rb')


def _read_head(path, n):
    try:
        with _open(path) as f:
            return f.read(n)
    except OSError:
        return None


def pe_machine(path):
    """Return (machine, problem). Reads only the DOS and COFF headers."""
    try:
        with _open(path) as f:
            head = f.read(64)
            if len(head) < 64 or head[:2] != b'MZ':
                return None, 'missing MZ header'
            f.seek(struct.unpack_from('<I', head, 0x3C)[0])
            coff = f.read(6)
    except (OSError, OverflowError):
        return None, 'unreadable'
    if len(coff) < 6 or coff[:4] != b'PE\0\0':
        return None, 'missing PE signature'
    return struct.unpack_from('<H', coff, 4)[0], None


def _check_entry(report, root, rel, severity, kind, why, label):
    path = os.path.join(root, *rel.split('/'))
    try:
        st, bad = _walk(root, rel)
    except AccessError as exc:
        report.add(label, ERROR, rel, f'cannot access: {exc.reason}')
        return None
    if st is None:
        report.add(label, severity, rel, f'absent; needed for {why}')
        return None
    if bad is not None:
        if stat.S_ISLNK(st.st_mode):
            what = 'symbolic link' if bad == rel else f'symbolic link at {bad}'
            report.add(label, ERROR, rel, what + '; links are not followed in a distributable folder')
        else:
            report.add(label, ERROR, rel, f'{bad} is not a directory')
        return None
    if kind == 'dir':
        if not stat.S_ISDIR(st.st_mode):
            report.add(label, ERROR, rel, 'expected a directory')
            return None
        report.add(label, OK, rel, f'directory present ({why})')
        return path
    if not stat.S_ISREG(st.st_mode):
        report.add(label, ERROR, rel, 'expected a regular file')
        return None
    if st.st_size == 0:
        report.add(label, ERROR, rel, 'file is empty')
        return None
    report.add(label, OK, rel, f'{st.st_size} bytes ({why})')
    return path


def _check_pe(report, root, rel, label):
    path = os.path.join(root, *rel.split('/'))
    machine, problem = pe_machine(path)
    if problem:
        report.add(label, ERROR, rel, f'not a Windows executable image: {problem}')
    elif machine != MACHINE_X64:
        name = MACHINE_NAMES.get(machine, hex(machine))
        report.add(label, ERROR, rel, f'PE machine is {name}, expected x64 (0x8664)')
    else:
        report.add(label, OK, rel, 'PE header, machine x64 (0x8664)')


def _is_real_dir(path):
    try:
        st = _lstat(path)
    except AccessError:
        return False
    return st is not None and stat.S_ISDIR(st.st_mode)


def find_executable(report, root, name):
    """Return the detected executable file name (case preserved), or None."""
    entries = _listdir(report, root, '.')
    if entries is None:
        return None
    exes = []
    for e in sorted(entries):
        if e.lower().endswith('.exe') and e != CRASH_HANDLER:
            try:
                if _lstat(os.path.join(root, e)) is not None:
                    exes.append(e)
            except AccessError as exc:
                report.add('executable', ERROR, e, f'cannot access: {exc.reason}')
    if name:
        match = [e for e in exes if e == name + '.exe'] or [e for e in exes if e[:-4] == name]
        if not match:
            report.add('executable', ERROR, name + '.exe', 'absent; no executable with the requested name')
            return None
        return match[0]
    if not exes:
        report.add('executable', ERROR, '.', 'no player executable (*.exe) in the folder')
        return None
    paired = [e for e in exes if _is_real_dir(os.path.join(root, e[:-4] + '_Data'))]
    if len(paired) == 1:
        return paired[0]
    if not paired and len(exes) == 1:
        return exes[0]
    report.add('executable', ERROR, '.', 'cannot choose between executables ' + ', '.join(exes)
               + '; pass --name')
    return None


def audit(root, name=None):
    """Audit one extracted player folder and return a Report. Never modifies it."""
    root = os.fspath(root)
    report = Report(root)
    try:
        st = _lstat(root)
    except AccessError as exc:
        report.add('player folder', ERROR, '.', f'cannot access: {exc.reason}')
        return report
    if st is None or not (stat.S_ISDIR(st.st_mode) or stat.S_ISLNK(st.st_mode)):
        report.add('player folder', ERROR, '.', 'not an existing directory')
        return report
    if stat.S_ISLNK(st.st_mode):
        report.add('player folder', ERROR, '.', 'audit root is a symbolic link; pass the real directory')
        return report
    exe = find_executable(report, root, name)
    if exe is None:
        return report
    data = exe[:-4] + '_Data'
    if _check_entry(report, root, exe, ERROR, 'file', 'player launcher', 'executable'):
        _check_pe(report, root, exe, 'executable image')
    for rel, severity, kind, why in ROOT_FILES:
        path = _check_entry(report, root, rel, severity, kind, why, 'runtime')
        if path and rel in PE_RUNTIME:
            _check_pe(report, root, rel, 'runtime image')
    if _check_entry(report, root, data, ERROR, 'dir', 'player data folder', 'data folder'):
        for rel, severity, kind, why in DATA_FILES:
            _check_entry(report, root, f'{data}/{rel}', severity, kind, why, 'data')
        try:
            mst, mbad = _walk(root, f'{data}/Managed')
        except AccessError:
            mst, mbad = None, None   # already reported by the entry check
        if mst is not None and mbad is None and stat.S_ISDIR(mst.st_mode):
            _check_managed(report, os.path.join(root, data, 'Managed'), f'{data}/Managed')
        if _is_real_dir(os.path.join(root, data)):
            _check_scenes(report, root, data)
    for marker in IL2CPP_MARKERS:
        rel = marker.format(data=data)
        try:
            found = _walk(root, rel)[0] is not None
        except AccessError:
            found = False
        if found:
            report.add('scripting backend', ERROR, rel, 'IL2CPP marker found; this audit expects a Mono player')
    _check_notices(report, root)
    return report


def _listdir(report, path, rel):
    """Names in a directory, or None after recording an error entry."""
    try:
        return os.listdir(path)
    except OSError as exc:
        report.add('directory listing', ERROR, rel, f'cannot list: {exc.strerror or exc}')
        return None


def _check_scenes(report, root, data):
    names = _listdir(report, os.path.join(root, data), data)
    if names is None:
        return
    good = 0
    for n in sorted(names):
        if LEVEL_RE.fullmatch(n):
            if _check_entry(report, root, f'{data}/{n}', ERROR, 'file', 'scene data', 'scene'):
                good += 1
    if not good:
        near = sorted(n for n in names if n.startswith('level') and not LEVEL_RE.fullmatch(n))
        extra = ('; ignored ' + ', '.join(near)) if near else ''
        report.add('scene data', WARNING, data,
                   'no non-empty levelN file (level0, level1, ...)' + extra
                   + '; some Unity versions or settings may store scenes differently, so verify by running')


def _check_managed(report, managed, rel):
    names = _listdir(report, managed, rel)
    if names is None:
        return
    dlls = [n for n in names if n.lower().endswith('.dll')]
    bad = []
    for n in sorted(dlls):
        try:
            st = _lstat(os.path.join(managed, n))
        except AccessError:
            st = None
        if st is None or not stat.S_ISREG(st.st_mode):
            bad.append(n + (' (symbolic link or not a regular file)' if st is not None else ' (inaccessible)'))
        elif _read_head(os.path.join(managed, n), 2) != b'MZ':
            bad.append(n)
    if bad:
        report.add('managed images', ERROR, rel, 'not .NET/PE images: ' + ', '.join(bad))
    else:
        report.add('managed images', OK, rel, f'{len(dlls)} assemblies start with MZ')


def _check_notices(report, root):
    for n in NOTICES:
        rel = f'Notices/{n}'
        path = _check_entry(report, root, rel, ERROR, 'file', 'project licence notice', 'notice')
        if path and n == 'CREDITS.txt':
            text = _read_head(path, 1 << 20) or b''
            if b'OpenStreetMap' not in text:
                report.add('notice content', WARNING, rel, 'no OpenStreetMap attribution found')


def format_text(report):
    lines = [f'Audit of {report.root}']
    for f in report.findings:
        lines.append(f'[{f.status.upper():7}] {f.check}: {f.path} - {f.evidence}')
    lines.append(f'{report.errors} error(s), {report.warnings} warning(s)')
    return '\n'.join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(description='Read-only audit of an extracted Unity Windows x64 Mono player folder.')
    p.add_argument('folder')
    p.add_argument('--name', help='executable name without .exe (default: detect)')
    p.add_argument('--json', action='store_true', help='print findings as JSON')
    p.add_argument('--strict', action='store_true', help='exit 1 on warnings too')
    args = p.parse_args(argv)
    report = audit(args.folder, args.name)
    if args.json:
        out = {'root': report.root, 'errors': report.errors, 'warnings': report.warnings,
               'findings': [f.as_dict() for f in report.findings]}
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(format_text(report))
    return report.exit_code(args.strict)


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main())
