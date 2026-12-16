"""Offline, synthetic-only tests. No external data or credentials."""
import dataclasses
import gzip
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from shapely.geometry import box

import hill_model as hm


def packed_box(dx=0, dy=0, up=0):
    # Wire coordinates are east, height above 180 m, north. 10 x 8 x 7.5 m building.
    verts = np.array([(x + dx, h + up, y + dy) for h in [2000, 2750]
                      for x, y in [(0, 0), (1000, 0), (1000, 800), (0, 800)]], dtype='<i2')
    faces = []
    for a, b, c, d in [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4),
                       (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
        faces.extend([(a, b, c), (a, c, d)])
    return verts[faces]


def synthetic_data(statuses):
    rows, evidence, footprints = [], [], {}
    for way_id, status in enumerate(statuses, start=1):
        key = str(2**45 + way_id)
        rows.append(dict(id=key, zone='A', s_m='10', gap_m='5', tile_height_m='5.0'))
        evidence.append(dict(target_id=key, way_id=str(way_id), status=status, building='house'))
        footprints[key] = box(0, 0, 10, 8)
    profile = [dict(station_m='0', dmr_rel_height_m='0'), dict(station_m='20', dmr_rel_height_m='10')]
    return {'targets.csv': rows, 'building-evidence.csv': evidence, 'route-profile-dmr5g-4m.csv': profile}, footprints


class ModelTests(unittest.TestCase):
    def setUp(self):
        self.triangles = packed_box()
        self.shell = hm.decode_shell(self.triangles, 0, 0, 1, 0, 0)

    def test_box_elevations_and_edges(self):
        group, bad = list(hm.triangle_groups(self.triangles))[0]
        self.assertEqual((len(group), bad), (12, 0))
        self.assertEqual(self.shell.plan.area, 80)
        self.assertEqual((self.shell.low, self.shell.high), (200, 207.5))
        self.assertEqual((self.shell.base_support, self.shell.peak_support), (1, 1))

    def test_only_one_point_in_common(self):
        pair = np.vstack((self.triangles, packed_box(1000, 800, 750)))
        self.assertEqual([len(ids) for ids, _ in hm.triangle_groups(pair)], [12, 12])

    def test_missing_or_repeated_face_is_rejected(self):
        for group in (self.triangles[:-1], np.vstack((self.triangles, self.triangles[:1]))):
            ids, bad = list(hm.triangle_groups(group))[0]
            self.assertEqual(bad, 3)
            shell = hm.decode_shell(group[ids], 0, 0, 1, 0, bad)
            self.assertIn('edge_incidence', hm.assess(self.shell.plan, [shell], [0], [])[2])

    def test_chunk_offsets_signed_coordinates_and_colour_independence(self):
        raw = packed_box(-100, -300).tobytes()
        chunks = [(4000, 4000, 12), (7, 9, 12)]
        for colour in (0, 255):
            blob = (raw + bytes([colour]) * 36) * 2
            found = list(hm.building_shells(blob, chunks, (0, 0, 25, 25)))
            self.assertEqual(len(found), 1)
            self.assertEqual(found[0].chunk, 1)
            self.assertEqual(found[0].plan.bounds, (6, 6, 16, 14))
        for wrong in [blob[:-1], blob + b'0']:
            with self.assertRaises(ValueError):
                list(hm.building_shells(wrong, chunks, (0, 0, 25, 25)))

    def test_ranking_and_adjoining_shell(self):
        outline = box(0, 0, 10, 8)
        trial = dataclasses.replace(self.shell, plan=box(0, 0, 4, 8))
        winning, metrics, flags = hm.assess(outline, [trial, self.shell], [0, 1], [])
        self.assertIs(winning, self.shell)
        self.assertEqual(metrics['runner_iou'], '0.4000')
        self.assertEqual(flags, ['competing_shell'])
        self.assertEqual(hm.assess(outline, [trial], [0], [])[2], ['weak_match'])
        self.assertEqual(hm.assess(outline, [], [], [])[2], ['no_overlap'])
        self.assertEqual(hm.assess(outline, [self.shell], [0], [box(9, 0, 12, 8)])[2], ['shared_outline'])

    def test_rank_changes_after_horizontal_shift(self):
        shifted = dataclasses.replace(self.shell, plan=box(.5, 0, 10.5, 8))
        shells = [self.shell, shifted]
        tree = hm.STRtree([s.plan for s in shells])
        stable, minimum = hm.shifted_rank(self.shell.plan, self.shell, shells, tree)
        self.assertFalse(stable)
        self.assertAlmostEqual(minimum, 71.25 / (160 - 71.25))

    def test_small_peak_and_clipping(self):
        spike = np.array([[[100, 2750, 0], [130, 2750, 0], [120, 2900, 50]]], dtype='<i2')
        augmented = hm.decode_shell(np.vstack((self.triangles, spike)), 0, 0, 1, 0, 0)
        self.assertIn('small_peak', hm.assess(self.shell.plan, [augmented], [0], [])[2])
        for sentinel in [32767, -32768]:
            vertices = self.triangles.copy()
            vertices[0, 0, 1] = sentinel
            shell = hm.decode_shell(vertices, 0, 0, 1, 0, 0)
            self.assertIn('clipped', hm.assess(self.shell.plan, [shell], [0], [])[2])

    def test_deleted_and_duplicated_choices_leave_elevations_blank(self):
        data, footprints = synthetic_data(['deleted', 'alive', 'alive'])
        rows = hm.survey_rows(data, [self.shell], footprints)
        self.assertEqual(rows[0]['flags'], 'deleted_way')
        for row in rows[1:]:
            self.assertIn('repeated_choice', row['flags'])
        for row in rows:
            self.assertEqual(row['status'], 'hold')
            self.assertTrue(all(key not in row for key in hm.ELEVATIONS))

    def test_span_and_road_difference_are_distinct(self):
        data, fp = synthetic_data(['alive'])
        row, = hm.survey_rows(data, [self.shell], fp)
        self.assertEqual(row['status'], 'model_lead')
        self.assertEqual((row['shell_span_m'], row['road_dmr_m'], row['peak_minus_road_m']),
                         ('7.50', '199.45', '8.05'))
        self.assertNotIn('terrain_near_wall_m', row)

    def test_terrain_samples_and_domain(self):
        grid = np.array([[21000, 21100], [21200, 21300]], dtype='<u2')
        step = 250 / 62
        values = hm.sample_grid(grid, np.array([0, 0]), [[0, 0], [step / 4, step / 2]])
        np.testing.assert_allclose(values, [210, 211.25])
        with self.assertRaises(ValueError):
            hm.sample_grid(grid, np.array([0, 0]), [-step, 0])

    def test_keep_data_and_diagnostics_outside_both_checkouts(self):
        with tempfile.TemporaryDirectory() as temp:
            parent = Path(temp)
            data, repo = parent / 'data', parent / 'survey'
            out = data / 'trial.csv'
            hm.private_paths(repo, data, out, True)
            for root in (repo, Path(hm.__file__).resolve().parents[3]):
                with self.assertRaisesRegex(ValueError, 'diagnostic'):
                    hm.private_paths(repo, data, root / 'no.csv', False)
                with self.assertRaisesRegex(ValueError, 'model'):
                    hm.private_paths(repo, root, out, True)
            data.mkdir()
            out.write_text('old result')
            with self.assertRaisesRegex(ValueError, 'fresh'):
                hm.private_paths(repo, data, out, True)
            self.assertEqual(out.read_text(), 'old result')

    def test_wrong_input_digest_or_decompressed_size(self):
        raw = b'unit test'
        gz = gzip.compress(raw)
        with tempfile.TemporaryDirectory() as temp:
            filename = Path(temp) / 'fixture.bin'
            filename.write_bytes(gz)
            digest = hashlib.sha256(gz).hexdigest()
            for length, hash_value in [(len(raw), digest), (len(raw), '0' * 64), (len(raw)-1, digest)]:
                with patch.dict(hm.EXTERNAL, {'fixture.bin': (len(gz), length, hash_value)}):
                    if length == len(raw) and hash_value == digest:
                        self.assertEqual(hm.load_gzip(filename), raw)
                    else:
                        with self.assertRaises(ValueError):
                            hm.load_gzip(filename)


if __name__ == '__main__':
    unittest.main()
