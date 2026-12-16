"""Synthetic fixtures for desktop_layout.py. Passing shows the validator's
logic, not that a real Unity build is valid."""
import contextlib
import io
import json
import os
import struct
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

import desktop_layout as dl

NAME = 'Prague Drive'


def pe(machine=0x8664, cli=False, magic=0x20B):
    """Minimal PE header: DOS stub, COFF header and an optional header with
    16 data directories, the .NET entry set when cli is true."""
    e_lfanew = 0x40
    opt_size = 112 + 16 * 8 if magic == 0x20B else 96 + 16 * 8
    dos = bytearray(0x40)
    dos[0:2] = b'MZ'
    struct.pack_into('<I', dos, 0x3C, e_lfanew)
    coff = b'PE\0\0' + struct.pack('<HHIIIHH', machine, 0, 0, 0, 0, opt_size, 0)
    opt = bytearray(opt_size)
    struct.pack_into('<H', opt, 0, magic)
    count_at, dirs_at = (108, 112) if magic == 0x20B else (92, 96)
    struct.pack_into('<I', opt, count_at, 16)
    if cli:
        struct.pack_into('<II', opt, dirs_at + 14 * 8, 0x2008, 0x48)
    return bytes(dos) + coff + bytes(opt) + b'\0' * 64


def project():
    return {
        'name': NAME, 'product_name': NAME, 'backend': 0, 'editor_version': '6000.3.30f1',
        'packages': ['com.unity.modules.physics', 'com.unity.render-pipelines.universal'],
        'notices': ['CREDITS.txt', 'barlow-OFL.txt'],
        'namespaces': ['System.Numerics', 'UnityEngine'], 'asmdefs': [],
    }


ASSEMBLIES = ('mscorlib.dll', 'netstandard.dll', 'System.dll', 'System.Core.dll', 'UnityEngine.dll',
              'UnityEngine.CoreModule.dll', 'Assembly-CSharp.dll', 'UnityEngine.PhysicsModule.dll',
              'Unity.RenderPipelines.Universal.Runtime.dll', 'Unity.RenderPipelines.Core.Runtime.dll',
              'System.Numerics.dll')


def write(root, rel, data):
    path = os.path.join(root, *rel.split('/'))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(data)


def make_build(root):
    write(root, NAME + '.exe', pe())
    write(root, 'UnityPlayer.dll', pe())
    write(root, 'UnityCrashHandler64.exe', pe())
    write(root, 'MonoBleedingEdge/EmbedRuntime/mono-2.0-bdwgc.dll', pe())
    write(root, 'MonoBleedingEdge/etc/mono/config', b'<configuration/>')
    write(root, 'Notices/CREDITS.txt', b'OpenStreetMap')
    write(root, 'Notices/barlow-OFL.txt', b'OFL')
    data = NAME + '_Data/'
    write(root, data + 'globalgamemanagers', b'x')
    write(root, data + 'boot.config', b'x')
    write(root, data + 'Resources/unity default resources', b'x')
    for a in ASSEMBLIES:
        write(root, data + 'Managed/' + a, pe(machine=0x14C, cli=True, magic=0x10B))


class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.join(self.tmp.name, 'Wíndows build')
        make_build(self.root)
        self.managed = NAME + '_Data/Managed/'

    def tearDown(self):
        self.tmp.cleanup()

    def run_check(self, proj=None):
        return dl.validate(self.root, proj or project())

    def problems(self, report, status=dl.ERROR):
        return {f['path']: f['evidence'] for f in report.findings if f['status'] == status}

    def test_valid_build_passes_strict(self):
        report = self.run_check()
        self.assertEqual(self.problems(report), {})
        self.assertEqual(self.problems(report, dl.WARNING), {})
        self.assertEqual(report.exit_code(strict=True), 0)

    def test_missing_project_assembly_is_error(self):
        os.remove(os.path.join(self.root, self.managed + 'Assembly-CSharp.dll'))
        self.assertIn(self.managed + 'Assembly-CSharp.dll', self.problems(self.run_check()))

    def test_directory_is_not_an_assembly(self):
        rel = self.managed + 'Assembly-CSharp.dll'
        path = os.path.join(self.root, rel)
        os.rename(path, os.path.join(self.tmp.name, 'expected.dll'))
        os.mkdir(path)
        self.assertIn(rel, self.problems(self.run_check()))

    def test_file_is_not_a_data_folder(self):
        rel = NAME + '_Data'
        os.rename(os.path.join(self.root, rel), os.path.join(self.tmp.name, 'original'))
        write(self.root, rel, b'file')
        self.assertIn(rel, self.problems(self.run_check()))

    def test_truncated_runtime_header(self):
        write(self.root, 'UnityPlayer.dll', pe()[:90])
        self.assertIn('UnityPlayer.dll', self.problems(self.run_check()))

    def test_project_names_stay_inside_the_package(self):
        for bad in ('../Other', 'D:Other', r'Notices\\old', 'n:stream', '.', '..', 'old.'):
            for k, v in [('name', bad), ('notices', [bad])]:
                with self.subTest(k=k, v=v), patch.object(dl, '_lstat') as access:
                    report = self.run_check(dict(project(), **{k: v}))
                    self.assertEqual(report.exit_code(), 1)
                    access.assert_not_called()

    def test_permission_error_is_reported_without_private_path(self):
        with patch.object(dl, '_lstat', side_effect=PermissionError(self.tmp.name)):
            report = self.run_check()
        self.assertEqual(report.exit_code(), 1)
        self.assertNotIn(self.tmp.name, json.dumps(report.findings))

    def test_windows_reparse_directory_is_not_entered(self):
        junction = SimpleNamespace(st_mode=dl.stat.S_IFDIR, st_file_attributes=0x400)
        real = dl._lstat
        def simulated(path):
            return junction if os.path.basename(path) == 'Managed' else real(path)
        with patch.object(dl, '_lstat', side_effect=simulated):
            report = self.run_check()
        self.assertIn(self.managed.rstrip('/'), self.problems(report))
        self.assertFalse(any(f['path'].startswith(self.managed) for f in report.findings))

    def test_missing_module_is_warning_and_fails_strict(self):
        os.remove(os.path.join(self.root, self.managed + 'UnityEngine.PhysicsModule.dll'))
        report = self.run_check()
        self.assertEqual(report.exit_code(), 0)
        self.assertIn(self.managed + 'UnityEngine.PhysicsModule.dll', self.problems(report, dl.WARNING))
        self.assertEqual(report.exit_code(strict=True), 1)

    def test_numerics_alternative_accepted(self):
        os.rename(os.path.join(self.root, self.managed + 'System.Numerics.dll'),
                  os.path.join(self.root, self.managed + 'System.Numerics.Vectors.dll'))
        self.assertEqual(self.problems(self.run_check(), dl.WARNING), {})

    def test_wrong_architecture(self):
        write(self.root, NAME + '.exe', pe(machine=0x14C))
        write(self.root, 'UnityPlayer.dll', pe(machine=0xAA64))
        errors = self.problems(self.run_check())
        self.assertIn('x86', errors[NAME + '.exe'])
        self.assertIn('arm64', errors['UnityPlayer.dll'])

    def test_managed_file_without_dotnet_header(self):
        write(self.root, self.managed + 'Assembly-CSharp.dll', pe(cli=False))
        write(self.root, self.managed + 'UnityEngine.dll', b'not a dll')
        errors = self.problems(self.run_check())
        self.assertIn('.NET', errors[self.managed + 'Assembly-CSharp.dll'])
        self.assertIn('MZ', errors[self.managed + 'UnityEngine.dll'])

    def test_editor_assembly_rejected(self):
        write(self.root, self.managed + 'UnityEditor.dll', pe(machine=0x14C, cli=True, magic=0x10B))
        self.assertIn('editor-only', self.problems(self.run_check())[self.managed + 'UnityEditor.dll'])

    def test_data_folder_must_match_launcher(self):
        os.rename(os.path.join(self.root, NAME + '_Data'), os.path.join(self.root, 'Other_Data'))
        errors = self.problems(self.run_check())
        self.assertIn(NAME + '_Data', errors)
        self.assertIn('Other_Data', errors)

    def test_missing_launcher_and_notice(self):
        os.remove(os.path.join(self.root, NAME + '.exe'))
        os.remove(os.path.join(self.root, 'Notices/barlow-OFL.txt'))
        errors = self.problems(self.run_check())
        self.assertIn(NAME + '.exe', errors)
        self.assertIn('Notices/barlow-OFL.txt', errors)

    def test_il2cpp_marker_rejected(self):
        write(self.root, 'GameAssembly.dll', pe())
        self.assertIn('GameAssembly.dll', self.problems(self.run_check()))

    def test_non_mono_project_rejected(self):
        proj = project()
        proj['backend'] = 1
        self.assertIn('ProjectSettings', self.problems(self.run_check(proj)))

    @unittest.skipUnless(hasattr(os, 'symlink'), 'needs symlinks')
    def test_symlinks_reported_and_not_followed(self):
        outside = os.path.join(self.tmp.name, 'outside')
        make_build(outside)
        target = os.path.join(self.root, self.managed + 'Assembly-CSharp.dll')
        os.remove(target)
        os.symlink(os.path.join(outside, self.managed + 'Assembly-CSharp.dll'), target)
        os.symlink(os.path.join(outside, 'Notices'), os.path.join(self.root, 'Linked'))
        errors = self.problems(self.run_check())
        self.assertIn('symbolic link', errors[self.managed + 'Assembly-CSharp.dll'])
        self.assertIn('symbolic link', errors['Linked'])
        self.assertFalse(any(p.startswith('Linked/') for p in errors))

    @unittest.skipUnless(hasattr(os, 'symlink'), 'needs symlinks')
    def test_symlinked_build_root_rejected(self):
        link = os.path.join(self.tmp.name, 'link')
        os.symlink(self.root, link)
        for suffix in ('', os.sep):
            report = dl.validate(link + suffix, project())
            self.assertEqual([f['path'] for f in report.findings], ['.'])

    def test_output_has_no_absolute_paths(self):
        os.remove(os.path.join(self.root, 'UnityPlayer.dll'))
        for extra in ([], ['--json']):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = dl.main([self.root] + extra)
            self.assertEqual(code, 1)
            self.assertNotIn(self.tmp.name, out.getvalue())
        json.loads(out.getvalue())


class RealProject(unittest.TestCase):
    def test_reads_this_projects_settings(self):
        proj = dl.read_project(dl.DEFAULT_PROJECT)
        self.assertEqual(proj['name'], NAME)
        self.assertEqual(proj['backend'], 0)
        self.assertTrue(proj['editor_version'].startswith('6000.3.'))
        self.assertEqual(proj['notices'], ['CREDITS.txt', 'barlow-OFL.txt'])
        names = [alts[0] for alts, _, _ in dl.expected_assemblies(proj)]
        self.assertIn('Unity.RenderPipelines.Universal.Runtime.dll', names)
        self.assertIn('UnityEngine.PhysicsModule.dll', names)
        self.assertNotIn('UnityEditor.dll', names)


if __name__ == '__main__':
    unittest.main()
