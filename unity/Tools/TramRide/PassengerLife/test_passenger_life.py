import ast
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import install  # noqa: E402
import passenger_life  # noqa: E402
from bake_hook import rider_mask  # noqa: E402
from tram_ride import read_pack  # noqa: E402

SPEC = json.loads((HERE / 'riders.json').read_text(encoding='utf8'))


class Survey(unittest.TestCase):
    def test_outputs_current(self):
        report, seats = passenger_life.survey()
        self.assertEqual(json.dumps(report, indent=1, ensure_ascii=False) + '\n',
                         (HERE / 'riders.json').read_text(encoding='utf8'))
        self.assertEqual(seats, (HERE / 'seats.csv').read_text(encoding='utf8'))

    def test_seats_preserved(self):
        s = SPEC['seats']
        self.assertEqual(s['free'], s['free_after'])
        self.assertEqual(len(SPEC['riders']), 4)
        self.assertEqual(len({(r['side'], r['seat_z']) for r in SPEC['riders']}), 4)

    def test_pick_takes_whole_riders_and_no_seats(self):
        self.assertEqual(SPEC['pick']['seat_colour_triangles_removed'], 0)
        for r in SPEC['riders']:
            self.assertEqual(r['coat_in_pick'], r['coat_triangles'])
            self.assertEqual(r['overlap_with_other_picks'], 0)

    def test_head_clearances(self):
        for r in SPEC['riders']:
            self.assertGreater(r['head_to_grip_min'], .1)
            self.assertGreater(r['head_to_rail_min'], .1)
            self.assertGreater(r['head_aisle_edge_moving'], .6)

    def test_nearest_door_sightlines_unchanged(self):
        for d in SPEC['door_sightlines']:
            if d['nearest_door']:
                self.assertEqual(d['moving_worst'], d['static'], d)

    def test_limits_match_motion_source(self):
        lim = passenger_life.parse_limits(passenger_life.MOTION.read_text(encoding='utf8'))
        self.assertEqual(lim, SPEC['limits'])
        self.assertLessEqual(lim['MaxGazeYaw'], .5)
        self.assertLessEqual(lim['MaxLeanRoll'], .08)


class Hook(unittest.TestCase):
    def test_bake_hook_matches_survey(self):
        batch = next(b for b in read_pack(passenger_life.PACK) if b['name'] == 'Driver and passengers')
        rgb = np.stack(((batch['rgb'] >> 16) & 255, (batch['rgb'] >> 8) & 255, batch['rgb'] & 255), axis=1)
        mask = rider_mask(batch['P'], batch['I'], rgb)
        self.assertEqual(int(mask.sum()), SPEC['pick']['removed'])


class Installer(unittest.TestCase):
    def scratch(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        for rel in ['unity/Tools/Tram/bake.py']:
            (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, tmp / rel)
        (tmp / 'unity/Assets/PragueDrive/Transit').mkdir(parents=True)
        return tmp

    def test_dry_run_writes_nothing(self):
        tmp = self.scratch()
        before = (tmp / 'unity/Tools/Tram/bake.py').read_bytes()
        install.main(['--root', str(tmp)])
        self.assertEqual(before, (tmp / 'unity/Tools/Tram/bake.py').read_bytes())
        self.assertFalse((tmp / 'unity/Assets/PragueDrive/Transit/PassengerMotion.cs').exists())

    def test_apply_once(self):
        tmp = self.scratch()
        install.main(['--root', str(tmp), '--apply'])
        text = (tmp / 'unity/Tools/Tram/bake.py').read_text(encoding='utf8')
        ast.parse(text)
        self.assertEqual(text.count(install.MARK), 1)
        self.assertTrue((tmp / 'unity/Assets/PragueDrive/Transit/PassengerMotion.cs').exists())
        with self.assertRaises(SystemExit):
            install.main(['--root', str(tmp), '--apply'])

    def test_refuses_crlf(self):
        tmp = self.scratch()
        p = tmp / 'unity/Tools/Tram/bake.py'
        p.write_bytes(p.read_bytes().replace(b'\n', b'\r\n'))
        with self.assertRaises(SystemExit):
            install.main(['--root', str(tmp)])


if __name__ == '__main__':
    unittest.main()
