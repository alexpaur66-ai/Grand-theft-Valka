"""Validate an extracted Unity 6000.3 x64 Mono Windows player folder against
this project's own build settings.

Standard library only, offline and read-only: the validator never executes the
build, never follows a symbolic link and only reads directory listings, small
file headers and the project's text settings. Output names paths relative to
the build folder; it never prints the absolute location of either folder.

    python3 -I desktop_layout.py BUILD_DIR [--project UNITY_DIR] [--json] [--strict]

Exit status: 0 no errors, 1 errors (or warnings with --strict), 2 usage.
See README.md for where each expectation comes from and which are assumptions.
"""
import argparse
import json
import os
import re
import stat
import struct
import sys

ERROR, WARNING, OK = 'error', 'warning', 'ok'
MACHINE_X64 = 0x8664
MACHINE_NAMES = {0x014C: 'x86', 0x8664: 'x64', 0xAA64: 'arm64'}
CLI_DIRECTORY = 14  # PE data directory index of the .NET (CLI) header
HEAD_LIMIT = 65536
DEFAULT_PROJECT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))

# Built-in module package -> engine assembly. Unity names module assemblies
# UnityEngine.<Module>Module.dll; the exact names are assumptions (warnings).
MODULE_ASSEMBLIES = {
    'com.unity.modules.animation': 'UnityEngine.AnimationModule.dll',
    'com.unity.modules.audio': 'UnityEngine.AudioModule.dll',
    'com.unity.modules.imageconversion': 'UnityEngine.ImageConversionModule.dll',
    'com.unity.modules.imgui': 'UnityEngine.IMGUIModule.dll',
    'com.unity.modules.jsonserialize': 'UnityEngine.JSONSerializeModule.dll',
    'com.unity.modules.particlesystem': 'UnityEngine.ParticleSystemModule.dll',
    'com.unity.modules.physics': 'UnityEngine.PhysicsModule.dll',
    'com.unity.modules.screencapture': 'UnityEngine.ScreenCaptureModule.dll',
    'com.unity.modules.ui': 'UnityEngine.UIModule.dll',
    'com.unity.modules.uielements': 'UnityEngine.UIElementsModule.dll',
}
PACKAGE_ASSEMBLIES = {
    'com.unity.render-pipelines.universal': (
        'Unity.RenderPipelines.Universal.Runtime.dll', 'Unity.RenderPipelines.Core.Runtime.dll'),
}
# Namespace used by runtime scripts -> class library assembly (any one of).
NAMESPACE_ASSEMBLIES = {
    'System.IO.Compression': ('System.IO.Compression.dll',),
    'System.Numerics': ('System.Numerics.dll', 'System.Numerics.Vectors.dll'),
}
# Present in every Mono player; only the first three are certain (errors).
CORE_ASSEMBLIES = (
    ('mscorlib.dll', ERROR, 'Mono class library'),
    ('UnityEngine.CoreModule.dll', ERROR, 'engine core module'),
    ('Assembly-CSharp.dll', ERROR, 'project scripts (the project has no runtime .asmdef)'),
    ('netstandard.dll', WARNING, '.NET Standard facade'),
    ('System.dll', WARNING, 'class library'),
    ('System.Core.dll', WARNING, 'class library'),
    ('UnityEngine.dll', WARNING, 'engine facade assembly'),
)
EDITOR_ONLY = re.compile(r'^(UnityEditor|Assembly-CSharp-Editor)', re.I)


class Report:
    def __init__(self):
        self.findings = []

    def add(self, status, path, evidence):
        self.findings.append({'status': status, 'path': path, 'evidence': evidence})

    def count(self, status):
        return sum(1 for f in self.findings if f['status'] == status)

    def exit_code(self, strict=False):
        return 1 if self.count(ERROR) or (strict and self.count(WARNING)) else 0


# ---------------------------------------------------------------- project

def _text(path):
    with open(path, encoding='utf-8-sig') as f:
        return f.read()


def _filename(value):
    """A project-derived name must describe a single Windows filename."""
    if (not isinstance(value, str) or not value or value in ('.', '..') or
            value != value.rstrip(' .') or any(c in value for c in '/\\:*?"<>|') or
            any(ord(c) < 32 for c in value)):
        raise ValueError('invalid project filename')
    return value


def read_project(project):
    """Derive the expected player from the project's settings and scripts."""
    settings = _text(os.path.join(project, 'ProjectSettings', 'ProjectSettings.asset'))
    name = re.search(r'^\s*productName:\s*(.+?)\s*$', settings, re.M)
    backend = re.search(r'^\s*scriptingBackend:\s*\n\s*Standalone:\s*(\d+)', settings, re.M)
    version = re.search(r'm_EditorVersion:\s*(\S+)',
                        _text(os.path.join(project, 'ProjectSettings', 'ProjectVersion.txt')))
    manifest = json.loads(_text(os.path.join(project, 'Packages', 'manifest.json')))
    build_cs = os.path.join(project, 'Assets', 'Editor', 'DesktopBuild.cs')
    notices, exe = [], None
    if os.path.isfile(build_cs):
        src = _text(build_cs)
        m = re.search(r'Notices\s*=\s*\{([^}]*)\}', src)
        notices = re.findall(r'"([^"]+)"', m.group(1)) if m else []
        m = re.search(r'StandaloneWindows64:\s*file\s*=\s*"Windows/([^"]+)\.exe"', src)
        exe = m.group(1) if m else None
    namespaces, asmdefs = set(), []
    for base, dirs, files in os.walk(os.path.join(project, 'Assets')):
        dirs[:] = sorted(d for d in dirs if d != 'Editor')  # editor scripts never ship
        for f in sorted(files):
            p = os.path.join(base, f)
            if f.endswith('.cs'):
                namespaces.update(re.findall(r'^\s*using\s+([A-Za-z0-9_.]+)\s*;', _text(p), re.M))
            elif f.endswith('.asmdef'):
                d = json.loads(_text(p))
                if d.get('includePlatforms') != ['Editor']:
                    asmdefs.append(_filename(d['name']) + '.dll')
    return {
        'name': _filename(exe or (name.group(1) if name else None)),
        'product_name': name.group(1) if name else None,
        'backend': int(backend.group(1)) if backend else None,
        'editor_version': version.group(1) if version else None,
        'packages': sorted(manifest.get('dependencies', {})),
        'notices': [_filename(n) for n in notices],
        'namespaces': sorted(namespaces),
        'asmdefs': sorted(asmdefs),
    }


def expected_assemblies(proj):
    """[(alternatives, severity, why)] for the Managed folder."""
    out = [((f,), sev, why) for f, sev, why in CORE_ASSEMBLIES]
    out += [((a,), ERROR, 'runtime .asmdef in Assets') for a in proj['asmdefs']]
    for pkg in proj['packages']:
        if pkg in MODULE_ASSEMBLIES:
            out.append(((MODULE_ASSEMBLIES[pkg],), WARNING, 'module ' + pkg + ' in Packages/manifest.json'))
        for a in PACKAGE_ASSEMBLIES.get(pkg, ()):
            out.append(((a,), WARNING, 'package ' + pkg + ' in Packages/manifest.json'))
    for ns, alts in NAMESPACE_ASSEMBLIES.items():
        if ns in proj['namespaces']:
            out.append((alts, WARNING, 'runtime scripts use ' + ns))
    return out


# ---------------------------------------------------------------- build

def _lstat(path):
    try:
        return os.lstat(path)
    except (FileNotFoundError, NotADirectoryError):
        return None


def _link(st):
    # A Windows directory junction can be a directory according to st_mode.
    return stat.S_ISLNK(st.st_mode) or bool(
        getattr(st, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def _head(path, n=HEAD_LIMIT):
    flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_BINARY', 0)
    try:
        with os.fdopen(os.open(path, flags), 'rb') as f:
            return f.read(n)
    except OSError:
        return None


def pe_info(data):
    """Return (machine, has_cli_header, problem) from the first bytes of a file."""
    if not data or data[:2] != b'MZ':
        return None, False, 'no MZ header'
    if len(data) < 0x40:
        return None, False, 'truncated DOS header'
    pe = struct.unpack_from('<I', data, 0x3C)[0]
    if pe + 24 > len(data) or data[pe:pe + 4] != b'PE\0\0':
        return None, False, 'no PE signature'
    machine, = struct.unpack_from('<H', data, pe + 4)
    opt_size, = struct.unpack_from('<H', data, pe + 20)
    opt = pe + 24
    if opt_size < 2 or opt + opt_size > len(data):
        return machine, False, 'truncated optional header'
    magic, = struct.unpack_from('<H', data, opt)
    count_at, dirs_at = {0x10B: (92, 96), 0x20B: (108, 112)}.get(magic, (None, None))
    if count_at is None or count_at + 4 > opt_size:
        return machine, False, 'unknown or incomplete optional header'
    count, = struct.unpack_from('<I', data, opt + count_at)
    entry = opt + dirs_at + CLI_DIRECTORY * 8
    if count <= CLI_DIRECTORY or entry + 8 > opt + opt_size:
        return machine, False, None
    rva, size = struct.unpack_from('<II', data, entry)
    return machine, bool(rva and size), None


class Build:
    """Read-only view of the build folder that never passes a symbolic link."""

    def __init__(self, root, report):
        self.root, self.report = root, report

    def stat(self, rel):
        """lstat every component of rel: None if absent, False at a link."""
        path, st = self.root, None
        for part in rel.split('/'):
            path = os.path.join(path, part)
            st = _lstat(path)
            if st is None:
                return None
            if _link(st):
                return False  # reported once by scan_links
        return st

    def listdir(self, rel):
        st = self.stat(rel) if rel else None
        if rel and not (st and stat.S_ISDIR(st.st_mode)):
            return []
        try:
            return sorted(os.listdir(os.path.join(self.root, rel)))
        except OSError as exc:
            self.report.add(ERROR, rel or '.', 'cannot list: ' + type(exc).__name__)
            return []

    def head(self, rel):
        return _head(os.path.join(self.root, rel))


def check_native(build, rel, severity, why):
    st = build.stat(rel)
    if st is False:
        return
    if st is None or not stat.S_ISREG(st.st_mode):
        build.report.add(severity, rel, 'missing: ' + why)
        return
    machine, _, problem = pe_info(build.head(rel))
    if problem:
        build.report.add(ERROR, rel, 'not a Windows image: ' + problem)
    elif machine != MACHINE_X64:
        build.report.add(ERROR, rel, 'wrong architecture %s, expected x64' % MACHINE_NAMES.get(machine, hex(machine)))
    else:
        build.report.add(OK, rel, 'x64 PE image, %d bytes' % st.st_size)


def check_file(build, rel, severity, why):
    st = build.stat(rel)
    if st is False:
        return
    if st is None or not stat.S_ISREG(st.st_mode):
        build.report.add(severity, rel, 'missing: ' + why)
    elif st.st_size == 0:
        build.report.add(ERROR, rel, 'empty file: ' + why)
    else:
        build.report.add(OK, rel, '%d bytes' % st.st_size)


def scan_links(build):
    """Visit directories iteratively. Reparse points are leaves."""
    pending = ['']
    while pending:
        rel = pending.pop()
        for entry in build.listdir(rel):
            child = rel + '/' + entry if rel else entry
            st = _lstat(os.path.join(build.root, child))
            if st is None:
                build.report.add(ERROR, child, 'entry disappeared during inspection')
            elif _link(st):
                build.report.add(ERROR, child, 'symbolic link or reparse point, not followed')
            elif stat.S_ISDIR(st.st_mode):
                pending.append(child)


def validate(root, proj):
    report = Report()
    try:
        _filename(proj['name'])
        for notice in proj['notices']:
            _filename(notice)
        # lstat("link/") may resolve the last link on POSIX.
        return _validate(os.path.normpath(root), proj, report)
    except ValueError:
        report.add(ERROR, '.', 'invalid path or project filename')
    except OSError as exc:
        # Native exception text can contain an absolute path.
        report.add(ERROR, '.', 'cannot inspect the package: ' + type(exc).__name__)
    return report


def _validate(root, proj, report):
    st = _lstat(root)
    if st is None or _link(st) or not stat.S_ISDIR(st.st_mode):
        report.add(ERROR, '.', 'build folder is missing, not a directory or a symbolic link')
        return report
    if proj['backend'] not in (0, None):
        report.add(ERROR, 'ProjectSettings', 'scripting backend is not Mono; this validator covers Mono only')
    if proj['backend'] is None:
        report.add(WARNING, 'ProjectSettings', 'could not verify the Standalone scripting backend')
    if proj['editor_version'] and not proj['editor_version'].startswith('6000.3.'):
        report.add(WARNING, 'ProjectSettings', 'editor %s is not 6000.3; expectations may differ' % proj['editor_version'])
    name = proj['name']
    build = Build(root, report)
    scan_links(build)
    top = build.listdir('')

    exes = [e for e in top if e.lower().endswith('.exe') and e.lower() != 'unitycrashhandler64.exe']
    datas = [d for d in top if d.endswith('_Data')]
    for extra in (e for e in exes if e != name + '.exe'):
        report.add(WARNING, extra, 'launcher not named after the build output in DesktopBuild.cs')
    data = name + '_Data'
    for extra in (d for d in datas if d != data):
        report.add(ERROR, extra, 'data folder does not match launcher %s.exe' % name)

    check_native(build, name + '.exe', ERROR, 'player launcher')
    check_native(build, 'UnityPlayer.dll', ERROR, 'Unity player runtime')
    check_native(build, 'MonoBleedingEdge/EmbedRuntime/mono-2.0-bdwgc.dll', ERROR, 'embedded Mono runtime')
    check_native(build, 'UnityCrashHandler64.exe', WARNING, 'crash handler (assumption)')
    check_file(build, 'MonoBleedingEdge/etc/mono/config', WARNING, 'Mono configuration (assumption)')
    for notice in proj['notices']:
        check_file(build, 'Notices/' + notice, ERROR, 'notice copied by DesktopBuild.cs')
    for marker in ('GameAssembly.dll', data + '/il2cpp_data'):
        if build.stat(marker):
            report.add(ERROR, marker, 'IL2CPP output in a Mono build')

    st = build.stat(data)
    if not (st and stat.S_ISDIR(st.st_mode)):
        if st is not False:
            report.add(ERROR, data, 'missing data folder matching the launcher')
        return report
    check_file(build, data + '/globalgamemanagers', ERROR, 'player settings')
    check_file(build, data + '/Resources/unity default resources', WARNING, 'built-in resources (assumption)')
    check_file(build, data + '/boot.config', WARNING, 'boot configuration (assumption)')

    managed = data + '/Managed'
    present = build.listdir(managed)
    if not present:
        report.add(ERROR, managed, 'missing or empty managed assembly folder')
        return report
    for alts, severity, why in expected_assemblies(proj):
        found = [a for a in alts if a in present]
        if not found:
            report.add(severity, managed + '/' + alts[0],
                       'missing (%s)%s' % (why, '; or ' + ', '.join(alts[1:]) if alts[1:] else ''))
    for dll in (f for f in present if f.lower().endswith('.dll')):
        rel = managed + '/' + dll
        st = build.stat(rel)
        if not st or not stat.S_ISREG(st.st_mode):
            if st is not False:
                report.add(ERROR, rel, 'expected a regular assembly file')
            continue
        if EDITOR_ONLY.match(dll):
            report.add(ERROR, rel, 'editor-only assembly in a player build')
        _, cli, problem = pe_info(build.head(rel))
        if problem:
            report.add(ERROR, rel, 'not an assembly: ' + problem)
        elif not cli:
            report.add(ERROR, rel, 'PE image without a .NET header')
        else:
            report.add(OK, rel, '.NET assembly, %d bytes' % st.st_size)
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('build', help='extracted Windows player folder')
    ap.add_argument('--project', default=DEFAULT_PROJECT, help='Unity project folder (default: this repository)')
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--strict', action='store_true', help='fail on warnings too')
    args = ap.parse_args(argv)
    try:
        proj = read_project(args.project)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print('cannot read project settings: %s' % type(exc).__name__, file=sys.stderr)
        return 2
    if not proj['name']:
        print('cannot find the product or build name in the project', file=sys.stderr)
        return 2
    report = validate(args.build, proj)
    if args.json:
        print(json.dumps({'name': proj['name'], 'errors': report.count(ERROR), 'warnings': report.count(WARNING),
                          'findings': report.findings}, indent=1, ensure_ascii=False))
    else:
        for f in report.findings:
            if f['status'] != OK:
                print('%-7s %s: %s' % (f['status'], f['path'], f['evidence']))
        print('%s: %d errors, %d warnings, %d ok' % (proj['name'], report.count(ERROR),
                                                    report.count(WARNING), report.count(OK)))
    return report.exit_code(args.strict)


if __name__ == '__main__':
    sys.exit(main())
