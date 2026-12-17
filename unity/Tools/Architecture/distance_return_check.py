"""Verify the baked return-link terrain and its mapped Distance façades."""
import json
import math
import unittest
from unittest.mock import patch

import numpy as np
import shapely as sh

import distance
from distance_map import Clearance, SITES, boxes, polygon, walls
from distance_return import OFFICE_SILL, SILL_CLEARANCE, WINDOW_SILL, frontage, frontage_area
from DriveLinks.corridor import PINCH, centre, paving
from DriveLinks.link import Ground as SampleGround, load_ground


class Panels:
    def __init__(self, batch=None):
        self.panels = []
        self.batch = batch

    def wall(self, a, b, foot, head, region, color, u0, u1, **kwargs):
        self.panels.append((a, b, foot, head, region))
        if self.batch is not None:
            self.batch.wall(a, b, foot, head, region, color, u0, u1, **kwargs)


def grade_between(profile, start, end):
    t, y = profile
    samples = y[(t > start) & (t < end)]
    endpoints = np.interp([start, end], t, y)
    return min(endpoints.min(), np.min(samples, initial=np.inf)), max(endpoints.max(), np.max(samples, initial=-np.inf))


class FoundationTests(unittest.TestCase):
    def test_narrow_crest_blocks_only_windows_it_reaches(self):
        # The ground is low at the two wall corners and high between them.
        # Averaging only the endpoints would put a bay through the slope.
        a, crest, b, a1, crest1, b1 = [(0, 0, 0), (3, 2.9, 0), (6, 0, 0),
                                        (0, 0, 1), (3, 2.9, 1), (6, 0, 1)]
        terrain = distance.Ground(np.array([(a, a1, crest1), (a, crest1, crest),
                                            (crest, crest1, b1), (crest, b1, b)], dtype=float))
        profile = terrain.edge_profile((0, 0), (6, 0))
        np.testing.assert_allclose(profile[0], [0, .5, 1])
        np.testing.assert_allclose(profile[1], [0, 2.9, 0])
        facade = Panels()
        frontage(facade, (0, 0), (6, 0), profile, 6, 2, 0, 6.2,
                 (220, 210, 200), (177, 169, 161), 0, False, False)
        windows = [panel for panel in facade.panels if panel[-1] == 'flats']
        self.assertEqual(len(windows), 2)
        self.assertTrue(all(3.1 < foot < 3.3 and head <= 6.2 for _, _, foot, head, _ in windows))

    def test_outbuilding_windows_keep_their_scale_on_a_tall_wall(self):
        facade = Panels()
        frontage(facade, (0, 0), (5, 0), (np.array([0., 1.]), np.array([0., 0.])),
                 5, 2, .15, 4.2, (220, 210, 200), (177, 169, 161), 0, False, True)
        windows = [(foot, head) for _, _, foot, head, material in facade.panels if material == 'flats']
        self.assertEqual(len(windows), 2)
        self.assertTrue(all(foot > 1.4 and head - foot <= 1.921 for foot, head in windows))

    def test_daylight_basement_depends_on_local_grade(self):
        facade = Panels()
        profile = (np.array([0., .25, .50, 1.]), np.array([0., 0., 0., 2.7]))
        frontage(facade, (0, 0), (6, 0), profile, 6, 2, 2.1, 8.3,
                 (219, 209, 199), (177, 169, 161), 0, False, False)
        low_windows = [(a, b) for a, b, foot, _, material in facade.panels if material == 'flats' and foot < 2.1]
        self.assertEqual(len(low_windows), 1)
        np.testing.assert_allclose(low_windows[0][0], (0, 0))
        np.testing.assert_allclose(low_windows[0][1], (3, 0))


class BakedReturnTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.area = frontage_area()
        cls.state = Clearance()
        cls.sites = [(record, polygon(record)) for record in json.loads(SITES.read_text(encoding='utf-8'))]
        cls.lots = [(record, lot) for record, lot in cls.sites if cls.area.intersects(lot)]

    def test_asphalt_and_footways_clear_the_retained_walls(self):
        asphalt, apron = paving()
        route = centre()
        pieces, _ = load_ground()
        paved = [tris[:, :, [0, 2]] for kind, tris in pieces if kind < 3]
        pavement = sh.STRtree(sh.polygons(np.concatenate(paved)))
        sample = SampleGround(pieces)
        nearest = {}
        for record, plot in self.lots:
            solid = tuple(boxes(walls(plot)))
            nearest[record['id']] = min(asphalt.distance(box) for box in solid)
            for box in solid:
                self.assertFalse(apron.intersects(box), record['id'])
                self.assertFalse(len(pavement.query(box, predicate='intersects')), record['id'])
        for station in np.arange(4, route.length - 4, 2):
            x, z = route.interpolate(station).coords[0]
            _, kind = sample.sample(x, z)
            self.assertEqual(kind, 0, f'station {station:.1f} m')
        for pinch in PINCH:
            self.assertGreater(nearest[pinch], .24)
        print('Minimum reviewed wall clearances (m):', {ident:round(nearest[ident],3) for ident in PINCH})

    def test_facades_fit_the_baked_terrain(self):
        ground = distance.Ground(self.state.terrain)
        self.assertGreaterEqual(len(self.lots), 14)
        self.assertTrue(set(PINCH) <= {r['id'] for r, _ in self.lots})
        district = distance.District(self.sites, ground)
        district.sites = self.lots  # Keep the full height reference and render only these lots.
        expected_faces = sum(len(ring.coords) - 1 for _, lot in self.lots for ring in [lot.exterior, *lot.interiors])

        def verify_panels(batch, a, b, profile, width, *style):
            face = Panels(batch)
            frontage(face, a, b, profile, width, *style)
            axis = np.asarray(b) - a
            self.assertGreater(style[2], max(profile[1]))  # Top below the eave trim.
            soles = {}
            for p, q, foot, head, material in face.panels:
                start = np.dot(p-a, axis)/width**2
                end = np.dot(q-a, axis)/width**2
                span = start, end
                soles[span] = min(foot, soles.get(span, math.inf))
                if material in ('flats', 'office'):
                    _, highest_bay = grade_between(profile, start, end)
                    sill = OFFICE_SILL if material == 'office' else WINDOW_SILL
                    self.assertGreaterEqual(foot + (head - foot)*sill + 1e-5,
                                            highest_bay + SILL_CLEARANCE)
            for (start, end), foot in soles.items():
                lowest, _ = grade_between(profile, start, end)
                self.assertLess(foot, lowest - .40)

        with patch.object(distance.distance_return, 'frontage', side_effect=verify_panels) as emitted:
            distance.validate(district.build())
            self.assertEqual(emitted.call_count, expected_faces)
        print(f'{len(self.lots)} mapped facades first-floor and basement checks passed')


if __name__ == '__main__':
    unittest.main()
