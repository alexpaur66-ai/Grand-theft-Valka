"""Offline checks for the DMR 5G terrain evidence (stdlib only)."""
import csv
import hashlib
from pathlib import Path
import runpy
import tempfile
import math
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
HEADER = ['station_m', 'dmr_rel_height_m', 'repo_rel_height_m', 'repo_minus_dmr_m']


def rows():
    with open(os.path.join(HERE, 'route-profile-dmr5g-4m.csv'), encoding='utf-8') as f:
        lines = f.read().splitlines()
    assert lines[0].startswith('#')
    return lines[0], list(csv.DictReader(lines[1:]))


class InputSheets(unittest.TestCase):
    def test_known_pair_only_and_stable_order(self):
        tools = runpy.run_path(os.path.join(HERE, 'derive_profile.py'))
        check = tools["checked_sheets"]
        with tempfile.TemporaryDirectory() as folder:
            a, b, hashes = (Path(folder) / n for n in ("PRAH72.laz", "PRAH73.laz", "sha256.txt"))
            a.write_bytes(b"a")
            b.write_bytes(b"b")
            hashes.write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n"
                                      for p in (a, b)), encoding="utf-8")
            self.assertEqual(check([b, a], hashes), [a, b])
            for paths in ([a], [a, a], [a, b, b]):
                self.assertRaises(ValueError, check, paths, hashes)
            b.write_bytes(b"different release")
            self.assertRaisesRegex(ValueError, "SHA-256 mismatch", check, [a, b], hashes)


class ProfileCsv(unittest.TestCase):
    def test_header_and_attribution(self):
        comment, data = rows()
        self.assertEqual(list(data[0].keys()), HEADER)
        for word in ('CC BY 4.0', 'ČÚZK', 'Modification'):
            self.assertIn(word, comment)
        self.assertIn('"ČÚZK, 2026"', comment)
        self.assertNotIn('[rok]', comment)
        self.assertNotIn('[year]', comment)

    def test_stations_monotone_4m(self):
        _, data = rows()
        self.assertEqual(len(data), 800)
        st = [float(r['station_m']) for r in data]
        self.assertEqual(st[0], 0.0)
        for a, b in zip(st, st[1:]):
            self.assertAlmostEqual(b - a, 4.0, places=6)

    def test_difference_column_consistent(self):
        _, data = rows()
        for r in data:
            d = float(r['repo_rel_height_m']) - float(r['dmr_rel_height_m'])
            self.assertAlmostEqual(d, float(r['repo_minus_dmr_m']), delta=0.0015)

    def test_quoted_numbers(self):
        _, data = rows()
        dmr = [float(r['dmr_rel_height_m']) for r in data]
        repo = [float(r['repo_rel_height_m']) for r in data]
        diff = [float(r['repo_minus_dmr_m']) for r in data]
        self.assertAlmostEqual(dmr[-1], 92.2, delta=0.05)
        self.assertAlmostEqual(repo[-1], 87.7, delta=0.05)
        self.assertAlmostEqual(math.sqrt(sum(d * d for d in diff) / len(diff)), 3.47, delta=0.005)
        self.assertAlmostEqual(sum(diff) / len(diff), 1.20, delta=0.005)
        self.assertAlmostEqual(min(diff), -5.41, delta=0.005)
        self.assertAlmostEqual(max(diff), 7.98, delta=0.005)
        self.assertAlmostEqual(max(abs(b - a) for a, b in zip(dmr, dmr[1:])), 0.62, delta=0.01)
        self.assertAlmostEqual(max((b - a) / 4 * 100 for a, b in zip(repo, repo[1:])), 11.1, delta=0.1)
        # Documented mismatch: note says about 15.4 %, adjacent 4 m samples give about 15.6 %.
        steep = max((b - a) / 4 * 100 for a, b in zip(dmr, dmr[1:]))
        self.assertAlmostEqual(steep, 15.6, delta=0.1)


class Hashes(unittest.TestCase):
    def test_sha256_file(self):
        with open(os.path.join(HERE, 'sha256.txt'), encoding='utf-8') as f:
            entries = [l.split() for l in f if l.strip()]
        self.assertEqual(sorted(n for _, n in entries),
                         ['PRAH72.laz', 'PRAH72.zip', 'PRAH73.laz', 'PRAH73.zip'])
        for h, _ in entries:
            self.assertRegex(h, r'^[0-9a-f]{64}$')

    def test_readme_contains_hashes(self):
        with open(os.path.join(HERE, 'README.md'), encoding='utf-8') as f:
            readme = f.read()
        with open(os.path.join(HERE, 'sha256.txt'), encoding='utf-8') as f:
            for l in f:
                if l.strip():
                    self.assertIn(l.split()[0], readme)


class Readme(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(HERE, 'README.md'), encoding='utf-8') as f:
            self.text = f.read()

    def test_attribution_and_licence_conflict(self):
        for s in ('CC BY 4.0', '„ČÚZK, [rok]“', 'žádné podmínky neplatí',
                  'Which statement governs is not verified', 'S-JTSK', 'EPSG:5514', 'Bpv',
                  'Modification statement'):
            self.assertIn(s, self.text)

    def test_flag_sections_present(self):
        for s in ('### Bridges', '### Tunnels and culverts', '### Cuts, embankments',
                  '### Tram and platforms', 'plausible but not proven'):
            self.assertIn(s, self.text)

    def test_exact_feeds_years_and_endpoint(self):
        for s in ('datasetFeeds/CZ-00025712-CUZK_DMR5G-SJTSK_PRAH72.xml',
                  'datasetFeeds/CZ-00025712-CUZK_DMR5G-SJTSK_PRAH73.xml',
                  '2026-01-19T13:57:54+02:00', '2025-10-26', 'CZ-CUZK-DMR5G-V',
                  '`ČÚZK, 2026`', 's 3196 m', 's 3198.884 m', '## Reproducing the CSV',
                  '## Road surfaces near Radlická and Kroupova'):
            self.assertIn(s, self.text)
        self.assertNotIn('retrieved ~02:40', self.text)

    def test_derivation_script_is_local_only(self):
        with open(os.path.join(HERE, 'derive_profile.py'), encoding='utf-8') as f:
            src = f.read()
        for mod in ('urllib', 'requests', 'http.client', 'socket'):
            self.assertNotIn('import ' + mod, src)
        self.assertIn("'EPSG:5514'", src)
        self.assertIn('LinearNDInterpolator', src)

    def test_no_raw_data_committed(self):
        names = os.listdir(HERE)
        self.assertFalse([n for n in names if n.lower().endswith(('.laz', '.las', '.zip'))])


if __name__ == '__main__':
    unittest.main()
