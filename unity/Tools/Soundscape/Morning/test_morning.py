import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, HERE)
import install  # noqa: E402
import morning_sites  # noqa: E402

FILES = ['unity/Assets/PragueDrive/Sound/DriveSynth.cs',
         'unity/Assets/PragueDrive/Sound/DriveSound.cs'] + install.PROJECTS


class Scratch:
    def __enter__(self):
        self.root = tempfile.mkdtemp(prefix='morning-test-')
        for rel in FILES:
            os.makedirs(os.path.dirname(os.path.join(self.root, rel)), exist_ok=True)
            shutil.copyfile(os.path.join(ROOT, rel), os.path.join(self.root, rel))
        return self.root

    def __exit__(self, *_):
        shutil.rmtree(self.root, ignore_errors=True)


def snapshot(root):
    out = {}
    for d, _, names in os.walk(root):
        for n in names:
            p = os.path.join(d, n)
            out[os.path.relpath(p, root)] = open(p, 'rb').read()
    return out


class MorningTests(unittest.TestCase):
    def test_sites_current(self):
        js, cs = morning_sites.build()
        self.assertEqual(open(os.path.join(HERE, 'sites.json'), encoding='utf-8').read(), js)
        self.assertEqual(open(os.path.join(HERE, 'MorningSites.g.cs'), encoding='utf-8').read(), cs)

    def test_sites_from_repo_data(self):
        data = json.load(open(os.path.join(HERE, 'sites.json'), encoding='utf-8'))
        self.assertEqual(len(data['sparrows']), 6)
        self.assertEqual(len(data['shops']), 3)
        gardens = json.load(open(os.path.join(ROOT, morning_sites.GARDENS)))
        for s in data['sparrows'][2:]:
            self.assertTrue(any(abs(g[0] - s['x']) < 1e-3 and abs(g[1] - s['z']) < 1e-3 for g in gardens))
        for s in data['shops']:
            self.assertLess(abs(s['x']), 60)
            self.assertLess(abs(s['z']), 120)

    def test_dry_run_writes_nothing(self):
        with Scratch() as root:
            before = snapshot(root)
            subprocess.run([sys.executable, '-I', os.path.join(HERE, 'install.py'), '--root', root],
                           check=True, capture_output=True)
            self.assertEqual(snapshot(root), before)

    def test_apply_once_then_refuse(self):
        with Scratch() as root:
            os.makedirs(os.path.join(root, install.SOUND), exist_ok=True)
            edits = install.plan(root)
            self.assertEqual(len(edits), 2 + len(install.PROJECTS))
            subprocess.run([sys.executable, '-I', os.path.join(HERE, 'install.py'), '--root', root, '--apply'],
                           check=True, capture_output=True)
            synth = open(os.path.join(root, install.SOUND, 'DriveSynth.cs'), encoding='utf-8').read()
            self.assertEqual(synth.count('MixMorning(in target, ref l, ref r);'), 1)
            self.assertEqual(synth.count('ClearMorning();'), 2)
            self.assertEqual(synth.count('public MorningListener Morning { get; set; }'), 1)
            for rel in install.PROJECTS:
                text = open(os.path.join(root, rel), encoding='utf-8').read()
                self.assertEqual(text.count('MorningWakeSound.cs'), 1, rel)
            with self.assertRaises(SystemExit):
                install.plan(root)

    def test_refuses_crlf_and_missing_anchor(self):
        with Scratch() as root:
            p = os.path.join(root, install.SOUND, 'DriveSound.cs')
            raw = open(p, 'rb').read()
            open(p, 'wb').write(raw.replace(b'\n', b'\r\n'))
            with self.assertRaises(SystemExit):
                install.plan(root)
            open(p, 'wb').write(raw.replace(b'        public bool Cockpit;\n', b''))
            with self.assertRaises(SystemExit):
                install.plan(root)


if __name__ == '__main__':
    unittest.main()
