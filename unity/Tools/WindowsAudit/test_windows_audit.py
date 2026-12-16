import contextlib
import io
import os
import shutil
import struct
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import windows_audit as wa  # noqa: E402


def pe(machine=0x8664):
    head = bytearray(64)
    head[:2] = b'MZ'
    struct.pack_into('<I', head, 0x3C, 64)
    return bytes(head) + b'PE\0\0' + struct.pack('<H', machine) + b'\0' * 20


def put(root, rel, data=b'x'):
    path = os.path.join(root, *rel.split('/'))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(data)


def make_player(root, stem='Prague Drive', machine=0x8664):
    d = stem + '_Data'
    put(root, stem + '.exe', pe(machine))
    put(root, 'UnityPlayer.dll', pe())
    put(root, wa.CRASH_HANDLER, pe())
    for n in ('mscorlib.dll', 'UnityEngine.CoreModule.dll', 'Assembly-CSharp.dll'):
        put(root, f'{d}/Managed/{n}', b'MZ' + b'\0' * 8)
    for n in ('globalgamemanagers', 'boot.config', 'app.info', 'level0', 'Resources/unity default resources'):
        put(root, f'{d}/{n}')
    put(root, 'MonoBleedingEdge/EmbedRuntime/mono-2.0-bdwgc.dll', pe())
    put(root, 'MonoBleedingEdge/etc/mono/config')
    put(root, 'Notices/CREDITS.txt', b'(c) OpenStreetMap contributors')
    put(root, 'Notices/barlow-OFL.txt')


class AuditTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name

    def folder(self, name='Windows'):
        path = os.path.join(self.tmp, name)
        os.makedirs(path)
        return path

    def statuses(self, report, status):
        return [f for f in report.findings if f.status == status]

    def snapshot(self, root):
        out = {}
        for base, dirs, files in os.walk(root):
            for n in dirs + files:
                p = os.path.join(base, n)
                s = os.lstat(p)
                out[p] = (s.st_size, s.st_mtime_ns)
        return out

    def test_complete_player_passes_with_evidence(self):
        root = self.folder()
        make_player(root)
        r = wa.audit(root)
        self.assertEqual((r.errors, r.warnings), (0, 0), wa.format_text(r))
        paths = {f.path for f in r.findings}
        for needed in ('Prague Drive.exe', 'UnityPlayer.dll', 'Prague Drive_Data',
                       'Prague Drive_Data/Managed/Assembly-CSharp.dll',
                       'MonoBleedingEdge/EmbedRuntime/mono-2.0-bdwgc.dll', 'Notices/CREDITS.txt'):
            self.assertIn(needed, paths)
        self.assertTrue(all(f.evidence for f in r.findings))
        self.assertEqual(r.exit_code(), 0)

    def test_spaces_and_unicode_paths(self):
        root = self.folder('Průzkum Děvín složka')
        make_player(root, stem='Jízda Smíchovem')
        r = wa.audit(root)
        self.assertEqual(r.errors, 0, wa.format_text(r))
        self.assertIn('Jízda Smíchovem.exe', {f.path for f in r.findings})

    def test_exe_only_is_rejected(self):
        root = self.folder()
        put(root, 'Prague Drive.exe', pe())
        r = wa.audit(root)
        self.assertGreaterEqual(r.errors, 4)
        self.assertEqual(r.exit_code(), 1)
        absent = {f.path for f in self.statuses(r, wa.ERROR)}
        self.assertIn('UnityPlayer.dll', absent)
        self.assertIn('Prague Drive_Data', absent)
        self.assertIn('MonoBleedingEdge', absent)

    def test_missing_or_non_directory_folder(self):
        self.assertEqual(wa.audit(os.path.join(self.tmp, 'nope')).errors, 1)
        f = os.path.join(self.tmp, 'file')
        put(self.tmp, 'file')
        self.assertEqual(wa.audit(f).errors, 1)

    def test_empty_folder_has_no_executable(self):
        r = wa.audit(self.folder())
        self.assertEqual([f.check for f in r.findings], ['executable'])
        self.assertEqual(r.errors, 1)

    def test_missing_optional_files_are_warnings(self):
        root = self.folder()
        make_player(root)
        for rel in (wa.CRASH_HANDLER, 'Prague Drive_Data/boot.config', 'MonoBleedingEdge/etc/mono/config'):
            os.remove(os.path.join(root, *rel.split('/')))
        r = wa.audit(root)
        self.assertEqual((r.errors, r.warnings), (0, 3), wa.format_text(r))
        self.assertEqual(r.exit_code(), 0)
        self.assertEqual(r.exit_code(strict=True), 1)

    def test_missing_required_assembly_and_runtime_are_errors(self):
        root = self.folder()
        make_player(root)
        os.remove(os.path.join(root, 'Prague Drive_Data', 'Managed', 'mscorlib.dll'))
        os.remove(os.path.join(root, 'MonoBleedingEdge', 'EmbedRuntime', 'mono-2.0-bdwgc.dll'))
        r = wa.audit(root)
        self.assertEqual({f.path for f in self.statuses(r, wa.ERROR)},
                         {'Prague Drive_Data/Managed/mscorlib.dll',
                          'MonoBleedingEdge/EmbedRuntime/mono-2.0-bdwgc.dll'})

    def test_missing_notices_are_errors(self):
        root = self.folder()
        make_player(root)
        os.remove(os.path.join(root, 'Notices', 'barlow-OFL.txt'))
        put(root, 'Notices/CREDITS.txt', b'')
        r = wa.audit(root)
        self.assertEqual({f.path for f in self.statuses(r, wa.ERROR)},
                         {'Notices/barlow-OFL.txt', 'Notices/CREDITS.txt'})

    def test_credits_without_osm_warns(self):
        root = self.folder()
        make_player(root)
        put(root, 'Notices/CREDITS.txt', b'something else')
        r = wa.audit(root)
        self.assertEqual((r.errors, r.warnings), (0, 1))

    def test_wrong_architecture_and_bad_header(self):
        root = self.folder()
        make_player(root, machine=0x014C)
        r = wa.audit(root)
        self.assertIn('Prague Drive.exe', {f.path for f in self.statuses(r, wa.ERROR)})
        put(root, 'UnityPlayer.dll', b'not an image at all' * 10)
        r = wa.audit(root)
        self.assertIn('UnityPlayer.dll', {f.path for f in self.statuses(r, wa.ERROR)})

    def test_truncated_pe_header(self):
        root = self.folder()
        make_player(root)
        put(root, 'Prague Drive.exe', b'MZ' + b'\0' * 70)
        r = wa.audit(root)
        self.assertTrue(any('PE signature' in f.evidence for f in r.findings))

    def test_il2cpp_player_is_rejected(self):
        root = self.folder()
        make_player(root)
        put(root, 'GameAssembly.dll', pe())
        r = wa.audit(root)
        self.assertIn('GameAssembly.dll', {f.path for f in self.statuses(r, wa.ERROR)})

    def test_bad_managed_image(self):
        root = self.folder()
        make_player(root)
        put(root, 'Prague Drive_Data/Managed/Extra.dll', b'junk')
        r = wa.audit(root)
        self.assertEqual(r.errors, 1)

    def test_symlink_not_followed(self):
        root = self.folder()
        make_player(root)
        target = os.path.join(self.tmp, 'elsewhere.dll')
        put(self.tmp, 'elsewhere.dll', pe())
        os.remove(os.path.join(root, 'UnityPlayer.dll'))
        try:
            os.symlink(target, os.path.join(root, 'UnityPlayer.dll'))
        except (OSError, NotImplementedError):
            self.skipTest('symlinks unavailable')
        r = wa.audit(root)
        self.assertIn('UnityPlayer.dll', {f.path for f in self.statuses(r, wa.ERROR)})

    def _symlink_dir_over(self, root, rel):
        outside = os.path.join(self.tmp, 'outside_' + rel.replace('/', '_'))
        shutil.copytree(os.path.join(root, *rel.split('/')), outside)
        shutil.rmtree(os.path.join(root, *rel.split('/')))
        try:
            os.symlink(outside, os.path.join(root, *rel.split('/')), target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest('symlinks unavailable')

    def test_symlinked_ancestor_directory_is_error(self):
        for rel in ('Notices', 'MonoBleedingEdge/EmbedRuntime', 'Prague Drive_Data/Managed'):
            with self.subTest(rel=rel):
                root = self.folder(rel.replace('/', '_').replace(' ', '_'))
                make_player(root)
                self._symlink_dir_over(root, rel)
                r = wa.audit(root)
                self.assertGreater(r.errors, 0, wa.format_text(r))
                self.assertEqual(wa.audit(root).exit_code(strict=True), 1)
                self.assertTrue(any('symbolic link' in f.evidence for f in self.statuses(r, wa.ERROR)))

    def test_multiple_executables(self):
        root = self.folder()
        make_player(root)
        put(root, 'Other.exe', pe())
        self.assertEqual(wa.audit(root).errors, 0)
        make_player(root, stem='Second')
        r = wa.audit(root)
        self.assertEqual(r.errors, 1)
        self.assertEqual(wa.audit(root, 'Second').errors, 0)
        self.assertEqual(wa.audit(root, 'Missing').errors, 1)

    def test_input_is_not_modified(self):
        root = self.folder()
        make_player(root)
        before = self.snapshot(root)
        wa.audit(root)
        wa.audit(os.path.join(root, 'nope'))
        self.assertEqual(before, self.snapshot(root))

    def test_cli_text_and_json(self):
        root = self.folder()
        make_player(root)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(wa.main([root]), 0)
        self.assertIn('0 error(s), 0 warning(s)', out.getvalue())
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(wa.main([root, '--json']), 0)
        import json
        self.assertEqual(json.loads(out.getvalue())['errors'], 0)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(wa.main([os.path.join(self.tmp, 'nope')]), 1)


    def player(self):
        root = self.folder()
        make_player(root)
        return root

    def test_mono_runtime_must_be_x64(self):
        root = self.player()
        put(root, 'MonoBleedingEdge/EmbedRuntime/mono-2.0-bdwgc.dll', pe(0x014C))
        r = wa.audit(root)
        self.assertIn('MonoBleedingEdge/EmbedRuntime/mono-2.0-bdwgc.dll', {f.path for f in self.statuses(r, wa.ERROR)})
        put(root, 'MonoBleedingEdge/EmbedRuntime/mono-2.0-bdwgc.dll', b'not a pe image')
        self.assertEqual(wa.audit(root).errors, 1)

    def test_empty_level_and_backup_do_not_stand_in_for_scene(self):
        for files in ({'level': b''}, {'levels-backup': b'data'}, {'level': b'', 'levels-backup': b'data'}):
            root = self.folder('W' + '_'.join(sorted(files)))
            make_player(root)
            os.remove(os.path.join(root, 'Prague Drive_Data', 'level0'))
            for n, d in files.items():
                put(root, f'Prague Drive_Data/{n}', d)
            r = wa.audit(root)
            self.assertEqual(r.errors, 0)
            self.assertEqual([f.check for f in self.statuses(r, wa.WARNING)], ['scene data'])
            self.assertEqual(r.exit_code(strict=True), 1)

    def test_empty_levelN_is_error_and_assets_only_is_warning(self):
        root = self.player()
        put(root, 'Prague Drive_Data/level0', b'')
        self.assertIn('Prague Drive_Data/level0', {f.path for f in self.statuses(wa.audit(root), wa.ERROR)})
        os.remove(os.path.join(root, 'Prague Drive_Data', 'level0'))
        put(root, 'Prague Drive_Data/sharedassets0.assets')
        r = wa.audit(root)
        self.assertEqual(r.errors, 0)
        self.assertEqual(len(self.statuses(r, wa.WARNING)), 1)

    def test_uppercase_exe_extension_preserved(self):
        root = self.folder()
        make_player(root)
        os.rename(os.path.join(root, 'Prague Drive.exe'), os.path.join(root, 'Prague Drive.EXE'))
        for name in (None, 'Prague Drive'):
            r = wa.audit(root, name)
            self.assertEqual((r.errors, r.warnings), (0, 0), wa.format_text(r))
            self.assertIn('Prague Drive.EXE', {f.path for f in r.findings})

    def test_audit_root_symlink_rejected(self):
        root = self.player()
        link = os.path.join(self.tmp, 'link')
        os.symlink(root, link)
        r = wa.audit(link)
        self.assertEqual([f.path for f in self.statuses(r, wa.ERROR)], ['.'])
        self.assertIn('symbolic link', r.findings[0].evidence)

    def test_managed_dll_symlink_and_dir_link_not_followed(self):
        root = self.player()
        managed = os.path.join(root, 'Prague Drive_Data', 'Managed')
        os.symlink(os.path.join(root, 'UnityPlayer.dll'), os.path.join(managed, 'Extra.dll'))
        r = wa.audit(root)
        self.assertTrue(any(f.check == 'managed images' and 'Extra.dll' in f.evidence
                            for f in self.statuses(r, wa.ERROR)))

    def test_intermediate_directory_link_not_followed_for_markers_and_files(self):
        root = self.player()
        outside = os.path.join(self.tmp, 'outside')
        put(outside, 'il2cpp_data/x')
        data = os.path.join(root, 'Prague Drive_Data')
        os.symlink(outside, os.path.join(data, 'il2cpp_data_dir'))
        shutil.rmtree(os.path.join(root, 'Notices'))
        os.symlink(outside, os.path.join(root, 'Notices'))
        r = wa.audit(root)
        errs = {f.path for f in self.statuses(r, wa.ERROR)}
        self.assertIn('Notices/CREDITS.txt', errs)
        os.symlink(outside, os.path.join(data, 'x'))
        self.assertEqual(wa._walk(root, 'Prague Drive_Data/il2cpp_data_dir/x')[1], 'Prague Drive_Data/il2cpp_data_dir')

    def test_inaccessible_paths_become_error_entries(self):
        root = self.player()
        real_lstat, real_listdir = os.lstat, os.listdir
        data = os.path.join(root, 'Prague Drive_Data')

        def lstat(p, *a, **k):
            if os.fspath(p) == os.path.join(data, 'globalgamemanagers'):
                raise PermissionError(13, 'Permission denied')
            return real_lstat(p, *a, **k)

        def listdir(p='.'):
            if os.fspath(p) == os.path.join(data, 'Managed'):
                raise PermissionError(13, 'Permission denied')
            return real_listdir(p)

        with mock.patch('os.lstat', lstat), mock.patch('os.listdir', listdir):
            r = wa.audit(root)
        errs = {f.path: f.evidence for f in self.statuses(r, wa.ERROR)}
        self.assertIn('cannot access', errs['Prague Drive_Data/globalgamemanagers'])
        self.assertIn('cannot list', errs['Prague Drive_Data/Managed'])

    def test_inaccessible_root_listing_and_root_stat(self):
        root = self.player()
        with mock.patch('os.listdir', side_effect=PermissionError(13, 'Permission denied')):
            r = wa.audit(root)
        self.assertEqual(r.errors, 1)
        with mock.patch('os.lstat', side_effect=PermissionError(13, 'Permission denied')):
            r = wa.audit(root)
        self.assertEqual(r.errors, 1)
        self.assertIn('cannot access', r.findings[0].evidence)


if __name__ == '__main__':
    unittest.main()
