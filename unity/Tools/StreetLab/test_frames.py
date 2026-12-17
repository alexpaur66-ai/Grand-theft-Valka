"""Offline tests for frames.py. No network, no fetched pictures needed."""
import csv
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import frames as F  # noqa: E402

DOMOVY = HERE.parent / 'Smichov' / 'DomovyStudy'
DOMOVY_ID = 35184402714333


def square(bid, cx, cz, half):
    """Counterclockwise square footprint in buildings.json form."""
    pts = [cx - half, cz - half, cx + half, cz - half, cx + half, cz + half, cx - half, cz + half]
    return {'id': bid, 'kind': 'building', 'height': 10, 'minHeight': 0, 'outline': pts, 'holes': []}


def edges_of(blds):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / 'b.json'
        p.write_text(json.dumps(blds))
        return F.load_buildings(p)


def pic(x, z, heading, fov=60.0, pid='p'):
    return {'id': pid, 'collection': '', 'x': x, 'z': z, 'heading': heading, 'fov': fov,
            'date': '2026-01-01', 'licence': 'CC-BY-SA-4.0', 'link': ''}


class Projection(unittest.TestCase):
    def test_origin(self):
        x, z = F.to_local(F.ORIGIN_LON, F.ORIGIN_LAT)
        self.assertAlmostEqual(x, 0, places=6)
        self.assertAlmostEqual(z, 0, places=6)

    def test_scale(self):
        # One thousandth of a degree north is about 111.2 m, east about 71.6 m at 50.07 N.
        self.assertAlmostEqual(F.to_local(F.ORIGIN_LON, F.ORIGIN_LAT + 0.001)[1], 111.2, delta=0.2)
        self.assertAlmostEqual(F.to_local(F.ORIGIN_LON + 0.001, F.ORIGIN_LAT)[0], 71.6, delta=0.2)

    def test_matches_survey_wall_points(self):
        # targets.csv stores the wall point nearest the drive, converted with the
        # project's own tangent plane; it must land on that target's outline.
        ids, edges = F.load_buildings()
        index = {b: i for i, b in enumerate(ids)}
        worst = 0.0
        for t in F.load_targets():
            x, z = F.to_local(float(t['longitude']), float(t['latitude']))
            bi = index[int(t['id'])]
            worst = max(worst, min(F._seg_dist(x, z, e[0], e[1], e[2], e[3]) for e in edges if e[4] == bi))
        self.assertLess(worst, 0.1)   # six-decimal degrees are ~0.07 m


class Rays(unittest.TestCase):
    def setUp(self):
        self.ids, self.edges = edges_of([square(1, 0, 20, 5), square(2, 0, 50, 10), square(3, 40, 0, 3)])
        self.grid = F.Grid(self.edges)

    def run_pic(self, p):
        return F.analyse(p, self.ids, self.edges, self.grid)

    def test_facing_wall(self):
        hits, inside = self.run_pic(pic(0, 0, 0))
        self.assertEqual(inside, [])
        self.assertEqual(hits[0]['building'], 1)
        self.assertEqual(hits[0]['walls'], [0])          # south wall, first edge
        self.assertAlmostEqual(hits[0]['nearest_m'], 15.0, delta=0.01)
        self.assertTrue(F.facing(hits[0]))
        # 10 m wall at 15 m subtends 2*atan(5/15) = 36.9 deg; 1-degree rays round it.
        self.assertAlmostEqual(hits[0]['width_deg'], 2 * math.degrees(math.atan(5 / 15)), delta=2.0)

    def test_occlusion(self):
        hits, _ = self.run_pic(pic(0, 0, 0, fov=20))
        self.assertEqual([h['building'] for h in hits], [1])   # 2 is hidden behind 1

    def test_facing_away(self):
        hits, _ = self.run_pic(pic(0, 0, 180))
        self.assertEqual(hits, [])

    def test_grazing_is_not_facing(self):
        # A sight line that meets the east wall of building 3 almost edge-on.
        hits, _ = self.run_pic(pic(46, -40, 360 - math.degrees(math.atan2(3, 42)), fov=1))
        self.assertTrue(hits)
        self.assertGreater(hits[0]['incidence_deg'], F.FACING_DEG)
        self.assertFalse(F.facing(hits[0]))

    def test_range(self):
        hits, _ = self.run_pic(pic(0, -100, 0, fov=10))
        self.assertEqual(hits, [])

    def test_inside_large_footprint(self):
        ids, edges = edges_of([square(9, 0, 0, 150)])
        self.assertEqual(F.inside_any(0, 0, edges), [0])    # 150 m from every wall
        self.assertEqual(F.inside_any(0, 200, edges), [])

    def test_inside_concave(self):
        u = {'id': 7, 'kind': 'building', 'height': 9, 'minHeight': 0, 'holes': [],
             'outline': [0, 0, 30, 0, 30, 30, 20, 30, 20, 10, 10, 10, 10, 30, 0, 30]}
        ids, edges = edges_of([u])
        self.assertEqual(F.inside_any(15, 20, edges), [])     # in the notch
        self.assertEqual(F.inside_any(5, 20, edges), [0])
        self.assertEqual(F.inside_any(25, 20, edges), [0])


class Inputs(unittest.TestCase):
    def test_geojson(self):
        doc = {'features': [
            {'id': 'b', 'collection': 'c', 'geometry': {'type': 'Point', 'coordinates': [F.ORIGIN_LON, F.ORIGIN_LAT]},
             'properties': {'view:azimuth': 370, 'datetime': '2026-03-20T10:00:00+00:00', 'license': 'CC-BY-SA-4.0',
                            'pers:interior_orientation': {'field_of_view': 72}}},
            {'id': 'a', 'collection': 'c', 'geometry': {'type': 'Point', 'coordinates': [F.ORIGIN_LON, F.ORIGIN_LAT]},
             'properties': {'view:azimuth': 90}},
            {'id': 'z', 'geometry': {'type': 'Point', 'coordinates': [14.4, 50.07]}, 'properties': {}},
        ]}
        pics = F.pictures_from_geojson(doc)
        self.assertEqual([p['id'] for p in pics], ['a', 'b'])     # sorted, no azimuth dropped
        self.assertIsNone(pics[0]['fov'])
        self.assertEqual(pics[1]['fov'], 72.0)
        self.assertEqual(pics[1]['heading'], 10.0)
        self.assertEqual(pics[1]['date'], '2026-03-20')
        self.assertTrue(pics[1]['link'].endswith('/collections/c/items/b'))

    def test_projection_limits(self):
        ids, walls = F.load_buildings()
        grid = F.Grid(walls)
        for fov in (0, -20, 361, math.inf, math.nan):
            with self.assertRaises(ValueError):
                F.analyse(pic(0, 0, 0, fov=fov), ids, walls, grid)
        F.analyse(pic(0, 0, 0, fov=.25), ids, walls, grid)

    def test_csv_external_text(self):
        with self.assertRaises(ValueError):
            F.write_csv([{'licence': '  =1+1'}], [])
        self.assertIn('-1.5', F.write_csv([{'camera_x': -1.5}], []))

    def test_build_is_deterministic(self):
        doc = {'features': [
            {'id': 'p%d' % i, 'collection': 'c',
             'geometry': {'type': 'Point', 'coordinates': [14.4025 + i * 1e-4, 50.0688]},
             'properties': {'view:azimuth': 30 * i, 'license': 'CC-BY-SA-4.0'}} for i in range(12)]}
        ids, edges = F.load_buildings()
        targets, route = F.load_targets(), F.load_route()
        a = F.build(F.pictures_from_geojson(doc), ids, edges, targets, route)
        b = F.build(list(reversed(F.pictures_from_geojson(doc))), ids, edges, targets, route)
        self.assertEqual(F.write_csv(a[0], []), F.write_csv(b[0], []))
        self.assertEqual(a[1], b[1])
        self.assertEqual(a[1]['targets'], 104)
        self.assertEqual(a[1]['pictures_without_recorded_fov'], 12)
        self.assertEqual(len(a[0]), 104 + sum(1 for r in a[0] if r['set'] == 'frontage'))


class DomovyStudy(unittest.TestCase):
    """The tool must agree with the hand-built Ženské domovy study (tasks 68-70)."""

    @classmethod
    def setUpClass(cls):
        doc = json.loads((DOMOVY / 'references.json').read_text(encoding='utf-8'))
        cls.pics = {p['id']: p for p in F.pictures_from_references(doc)}
        cls.ids, cls.edges = F.load_buildings()
        cls.grid = F.Grid(cls.edges)
        with open(DOMOVY / 'views.csv', newline='', encoding='utf-8') as f:
            cls.views = list(csv.DictReader(f))

    def hits(self, ref):
        return F.analyse(self.pics[ref], self.ids, self.edges, self.grid)

    def test_r1_faces_radlicka_wing(self):
        hits, inside = self.hits('R1')
        self.assertEqual(inside, [])
        self.assertEqual(hits[0]['building'], DOMOVY_ID)
        self.assertEqual(hits[0]['walls'], [16, 17])
        self.assertTrue(F.facing(hits[0]))

    def test_p1_faces_north_court_side(self):
        hits, _ = self.hits('P1')
        self.assertEqual(hits[0]['building'], DOMOVY_ID)
        self.assertIn(15, hits[0]['walls'])

    def test_r2_is_grazing(self):
        # The study describes R2 as showing the west wing "at a grazing angle".
        hits, _ = self.hits('R2')
        dom = [h for h in hits if h['building'] == DOMOVY_ID]
        self.assertEqual(dom[0]['walls'], [17])
        self.assertGreater(dom[0]['incidence_deg'], F.FACING_DEG)

    def test_missing_fov_covers_all_five_cameras(self):
        pictures, _ = F.load_pictures(DOMOVY / 'references.json')
        ids, edges = F.load_buildings()
        _, summary = F.build(pictures, ids, edges, F.load_targets(), F.load_route())
        self.assertEqual(summary['pictures_inside_a_footprint'], 2)
        self.assertEqual(summary['pictures_without_recorded_fov'], 5)

    def test_inside_flags_match_cameras_the_study_moved(self):
        moved = {v['ref'] for v in self.views if float(v['moved_m']) > 0}
        flagged = {ref for ref in self.pics if self.hits(ref)[1]}
        self.assertEqual(moved, {'R3', 'R4'})
        self.assertEqual(flagged, moved)

    def test_framed_walls_agree(self):
        # Every Domovy wall this tool reaches first from an unmoved camera is a
        # wall the study's ±30 deg plan check also frames.
        framed = {(v['ref'], int(v['wall'])) for v in self.views if float(v['framed']) > 0}
        named = {int(v['wall']) for v in self.views}
        for ref in ('R1', 'R2', 'P1'):
            for h in self.hits(ref)[0]:
                if h['building'] == DOMOVY_ID:
                    for w in set(h['walls']) & named:
                        self.assertIn((ref, w), framed)


class Committed(unittest.TestCase):
    def test_shortlist_header_and_links(self):
        text = F.SHORTLIST.read_text(encoding='utf-8')
        self.assertIn('Links only', text)
        rows = list(csv.DictReader(l for l in text.splitlines() if not l.startswith('#')))
        self.assertEqual(sum(1 for r in rows if r['set'] != 'frontage'), 104)
        for r in rows:
            if r['best_frame']:
                self.assertTrue(r['link'].startswith('https://api.panoramax.xyz/api/collections/'))
                self.assertEqual(r['licence'], 'CC-BY-SA-4.0')
                self.assertLessEqual(float(r['distance_m']), F.SEEN_M)
        summary = json.loads(F.SUMMARY.read_text(encoding='utf-8'))
        self.assertEqual(summary['targets'], 104)
        self.assertEqual(summary['input_sha256'], text.split('Input sha256 ')[1].split(',')[0])


if __name__ == '__main__':
    unittest.main()
