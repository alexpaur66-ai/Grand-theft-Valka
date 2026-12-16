"""Offline tests for roof_check.py. The rules use plain values; the last tests read committed files."""
import csv
import io
import json
import math
import unittest
from pathlib import Path

import roof_check as rc

HERE = Path(__file__).resolve().parent


def rows(ridge=0.2, eave=-0.2, approaches=('uphill', 'downhill')):
    return [{'approach': a, 'trial_ridge_error_m': ridge, 'trial_eave_error_m': eave} for a in approaches]


def summary(**change):
    s = dict(model_ridge_axis_deg=80.0, game_ridge_axis_deg=85.0, whatif_top=14.3, whatif_eave=10.2)
    s.update(change)
    return s


class Rules(unittest.TestCase):
    def test_all_three_checks_pass(self):
        self.assertTrue(all(rc.verdict(rows(), summary()).values()))

    def test_fit_needs_both_approaches_within_limit(self):
        self.assertFalse(rc.verdict(rows(ridge=0.51), summary())['nominal_height_fit'])
        self.assertFalse(rc.verdict(rows(eave=-0.51), summary())['nominal_height_fit'])
        self.assertFalse(rc.verdict(rows(approaches=('uphill',)), summary())['nominal_height_fit'])

    def test_fit_uses_unrounded_finite_errors(self):
        self.assertTrue(rc.verdict(rows(ridge=0.50), summary())['nominal_height_fit'])
        self.assertFalse(rc.verdict(rows(ridge=0.504), summary())['nominal_height_fit'])
        self.assertFalse(rc.verdict(rows(eave=float('nan')), summary())['nominal_height_fit'])

    def test_model_shift_is_a_sensitivity_range(self):
        low, high = rc.trial_model_shift(rows(ridge=0.38, eave=0.06))
        self.assertAlmostEqual(low, -0.12)
        self.assertAlmostEqual(high, 0.56)
        self.assertIsNone(rc.trial_model_shift(rows(ridge=0.6, eave=-0.6)))

    def test_ridge_axis_folds_at_180_degrees(self):
        self.assertTrue(rc.verdict(rows(), summary(model_ridge_axis_deg=178.0, game_ridge_axis_deg=3.0))['ridge_orientation'])
        self.assertFalse(rc.verdict(rows(), summary(game_ridge_axis_deg=170.0))['ridge_orientation'])

    def test_height_m_must_build_both_heights(self):
        self.assertFalse(rc.verdict(rows(), summary(whatif_eave=12.16))['reachable_with_height_m'])
        self.assertFalse(rc.verdict(rows(), summary(whatif_top=13.7))['reachable_with_height_m'])

    def test_geometry_helpers(self):
        self.assertAlmostEqual(rc.bearing(1, 0), 90.0)
        self.assertAlmostEqual(rc.bearing(0, -1), 180.0)
        self.assertAlmostEqual(rc.axis(260.0), 80.0)
        self.assertAlmostEqual(rc.segment_distance((0, 1), (-1, 0), (1, 0)), 1.0)
        self.assertAlmostEqual(rc.segment_distance((3, 0), (-1, 0), (1, 0)), 2.0)
        self.assertAlmostEqual(rc.ring_distance((0, 0), [(-1, -1), (1, -1), (1, 2), (-1, 2)]), 1.0)


class Committed(unittest.TestCase):
    def test_measured_file(self):
        data = json.loads((HERE / 'roof-check.json').read_text(encoding='utf-8'))
        self.assertEqual(data['target_id'], rc.TARGET)
        self.assertGreater(data['model_top_m'], data['model_eave_m'])
        self.assertGreater(math.dist(*data['ridge']), 0)
        expected = {f'{a}:{s:g}' for a, stations in rc.APPROACHES.items() for s in stations}
        self.assertEqual(set(data['eye_ground_bpv_m']), expected)
        self.assertIn('IPR Prague data source', data['source'])
        self.assertEqual(data['model_vertical_datum'], rc.MODEL_VERTICAL_DATUM)
        self.assertNotIn('top_bpv_m', data)

    def test_table_has_both_approaches(self):
        text = (HERE / 'roof-check.csv').read_text(encoding='utf-8')
        table = list(csv.DictReader(io.StringIO(''.join(l for l in text.splitlines(True) if not l.startswith('#')))))
        self.assertEqual({r['approach'] for r in table}, set(rc.APPROACHES))
        self.assertEqual(len(table), sum(len(s) for s in rc.APPROACHES.values()))
        self.assertIn('Verdict: hold.', text)
        self.assertIn('Datum sensitivity:', text)
        self.assertEqual(tuple(table[0]), rc.COLUMNS)
        self.assertIn('house_centre_in_horizontal_fov', table[0])
        self.assertNotIn('in_seat_view', table[0])

    def test_table_is_current(self):
        try:
            import numpy, shapely, PIL  # noqa: F401  (the generator needs them)
        except ImportError as missing:
            self.skipTest(f'generator dependency missing: {missing.name}')
        self.assertEqual(rc.main(['--check']), 0)


if __name__ == '__main__':
    unittest.main()
