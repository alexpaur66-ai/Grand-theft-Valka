import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import route_audit as ra  # noqa: E402


def road(name='A', kind='minor_road', detail='residential', oneway='', access='',
         tunnel=False, bridge=False, xz=((0, 0), (100, 0)), ident=1):
    return {'id': ident, 'name': name, 'kind': kind, 'detail': detail, 'onewayTag': oneway,
            'access': access, 'tunnel': tunnel, 'bridge': bridge, 'oneway': oneway == 'yes',
            'xz': [list(p) for p in xz]}


def make(roads, tram=(), reversed_=False, street='A', route_xz=((0, 0), (50, 0), (100, 0))):
    rows, s = [], 0.0
    for i, (x, z) in enumerate(route_xz):
        if i:
            s += ((x - route_xz[i - 1][0]) ** 2 + (z - route_xz[i - 1][1]) ** 2) ** 0.5
        rows.append({'index': str(i), 's_m': str(s), 'x': str(x), 'z': str(z), 'street': street,
                     'osm_node_id': str(i), 'osm_way_id': '9'})
    return {'route': rows, 'segments': [], 'crossings': [], 'roads': list(roads), 'tram': list(tram),
            'junctions': [], 'transit': {'stops': []}, 'unity': None,
            'ways': [{'properties': {'start_m': 0, 'end_m': s, 'reversed': reversed_}}]}


class MatchTests(unittest.TestCase):
    def test_missing_oneway_is_missing_not_twoway(self):
        _, _, f = ra.audit(make([road()]))
        self.assertEqual([x[0] for x in f], ['missing'])
        self.assertIn('does not establish', f[0][4])

    def test_oneway_yes_is_known_tag_with_hints_only(self):
        _, _, f = ra.audit(make([road(oneway='yes')]))
        self.assertEqual(f[0][0], 'oneway')
        self.assertIn('Inferred hints', f[0][4])
        self.assertIn('with the one-way', f[0][4])

    def test_reversed_geometry_and_way_order_suggest_against(self):
        d = make([road(oneway='yes', xz=((100, 0), (0, 0)))], reversed_=True)
        _, _, f = ra.audit(d)
        self.assertIn('against the one-way', f[0][4])

    def test_disagreeing_hints_are_unresolved(self):
        d = make([road(oneway='yes')], reversed_=True)
        _, _, f = ra.audit(d)
        self.assertIn('unresolved', f[0][4])

    def test_pedestrian_flag_requires_tag(self):
        _, _, f = ra.audit(make([road(kind='path', detail='pedestrian', oneway='no')]))
        self.assertIn('pedestrian', [x[0] for x in f])
        _, _, g = ra.audit(make([road()]))
        self.assertNotIn('pedestrian', [x[0] for x in g])

    def test_access_and_tunnel_only_when_tagged(self):
        _, _, f = ra.audit(make([road(access='private', tunnel=True)]))
        kinds = [x[0] for x in f]
        self.assertIn('access', kinds)
        self.assertIn('tunnel', kinds)
        _, _, g = ra.audit(make([road()]))
        self.assertNotIn('access', [x[0] for x in g])

    def test_unmatched_street_is_ambiguous(self):
        _, _, f = ra.audit(make([road(name='Other')]))
        self.assertEqual(f[0][0], 'ambiguous')

    def test_conflicting_candidates_are_ambiguous(self):
        _, _, f = ra.audit(make([road(oneway='yes', ident=1), road(oneway='no', ident=2)]))
        self.assertEqual(f[0][0], 'ambiguous')

    def test_same_tags_merge_into_one_interval(self):
        _, rr, f = ra.audit(make([road()]))
        self.assertEqual(len(rr), 1)
        self.assertEqual((f[0][1], f[0][2]), (0.0, 100.0))

    def test_nonmatching_distance_is_not_matched(self):
        _, _, f = ra.audit(make([road(xz=((0, 10), (100, 10)))]))
        self.assertEqual(f[0][0], 'ambiguous')


class TableTests(unittest.TestCase):
    def segrows(self, d, n=None, extra=0):
        rows = []
        m, _, _ = ra.audit(d)
        for x in m:
            rows.append({'index': str(x['index']), 's_m': str(x['s']), 'end_m': str(x['end']),
                         'kind': 'minor_road', 'detail': 'residential', 'oneway': '', 'access': '',
                         'bridge': 'False', 'tunnel': 'False'})
        for k in range(extra):
            rows.append(dict(rows[-1], index=str(len(rows))))
        return m, rows if n is None else rows[:n]

    def test_full_table_agrees(self):
        d = make([road()])
        m, d['segments'] = self.segrows(d)
        self.assertEqual(ra.check_segments_csv(d, m), [])

    def test_header_only_table_is_discrepancy(self):
        d = make([road()])
        m, _ = self.segrows(d)
        d['segments'] = []
        diffs = ra.check_segments_csv(d, m)
        self.assertEqual([x[1] for x in diffs], ['missing row', 'missing row'])
        self.assertIn('agree with stored `segments.csv` on 0 of 2', ra.report(d))

    def test_missing_last_row_is_discrepancy(self):
        d = make([road()])
        m, d['segments'] = self.segrows(d, n=1)
        diffs = ra.check_segments_csv(d, m)
        self.assertEqual([(x[0], x[1]) for x in diffs], [(50.0, 'missing row')])

    def test_extra_row_is_discrepancy(self):
        d = make([road()])
        m, d['segments'] = self.segrows(d, extra=1)
        diffs = ra.check_segments_csv(d, m)
        self.assertEqual([x[1] for x in diffs], ['extra row'])
        self.assertIn('1 extra row(s)', ra.report(d))

    def test_reordered_rows_are_discrepancy(self):
        d = make([road()])
        m, rows = self.segrows(d)
        d['segments'] = [rows[1], rows[0]]
        self.assertEqual([x[1] for x in ra.check_segments_csv(d, m)], ['order', 'order'])


class AbsenceTests(unittest.TestCase):
    def test_absence_claim_is_derived(self):
        text = ra.report(make([road()]))
        self.assertIn('Absent from every matched segment: `access` tags, `bridge=true`, `tunnel=true`.', text)

    def test_changed_access_tag_flips_claim(self):
        d = make([road(access='private')])
        absent, present = ra.absence_claims(d, ra.audit(d)[0])
        self.assertNotIn('`access` tags', absent)
        self.assertEqual(present, ['`access` tags (2 segments)'])
        text = ra.report(d)
        self.assertNotIn('Absent from every matched segment: `access`', text)
        self.assertIn('Present on matched segments: `access` tags (2 segments)', text)

    def test_turn_restriction_claim_is_derived(self):
        d = make([road()])
        self.assertFalse(ra.has_turn_restriction_field(d))
        d['junctions'] = [{'s_m': 0, 'arms': [{'name': 'B', 'restriction': 'no_left_turn'}]}]
        self.assertTrue(ra.has_turn_restriction_field(d))

    def test_oneway_heuristics_not_called_independent(self):
        d = make([road(oneway='yes', xz=((100, 0), (0, 0)))], reversed_=True)
        text = ra.report(d)
        self.assertNotIn('independent hints', text)
        self.assertIn('not independent', text)


class GeometryTests(unittest.TestCase):
    def test_signed_turn(self):
        self.assertAlmostEqual(ra.signed_turn(350, 10), 20)
        self.assertAlmostEqual(ra.signed_turn(10, 350), -20)
        self.assertAlmostEqual(abs(ra.signed_turn(0, 180)), 180)

    def test_crossings_with_route(self):
        pts, rs = [(0, 0), (100, 0)], [0, 100]
        self.assertEqual([round(x) for x in ra.crossings_with_route([(40, -5), (40, 5)], pts, rs)], [40])
        self.assertEqual(ra.crossings_with_route([(40, 5), (40, 9)], pts, rs), [])

    def test_tram_crossing_and_subway_flag(self):
        tram = [road(kind='rail', detail='tram', xz=((50, -5), (50, 5)))]
        c, a = ra.rail_and_tram(make([road()], tram=tram))
        self.assertEqual(len(c), 1)
        self.assertFalse(c[0][1]['tunnel'])
        self.assertTrue(a['tram'])

    def test_proximity_between_vertices_is_found(self):
        # Track near the middle of a 100 m edge; both edge vertices are 50 m away.
        tram = [road(kind='rail', detail='tram', xz=((45, 5), (55, 5)))]
        d = make([road()], tram=tram, route_xz=((0, 0), (100, 0)))
        runs = ra.proximity_runs(d, tram)
        self.assertEqual(len(runs), 1)
        a, b, dmin = runs[0]
        self.assertEqual((a, b), (31.0, 69.0))
        self.assertAlmostEqual(dmin, 5.0)

    def test_separate_runs_stay_separate(self):
        tram = [road(kind='rail', detail='tram', xz=((0, 5), (20, 5)), ident=1),
                road(kind='rail', detail='tram', xz=((70, 5), (100, 5)), ident=2)]
        d = make([road()], tram=tram, route_xz=((0, 0), (100, 0)))
        runs = [(a, b) for a, b, _ in ra.proximity_runs(d, tram)]
        self.assertEqual(runs, [(0.0, 34.0), (56.0, 100.0)])

    def test_stations_include_non_integer_end(self):
        self.assertEqual(ra.route_stations([0.0, 2.5]), [0.0, 1.0, 2.0, 2.5])
        self.assertEqual(ra.route_stations([0.0, 2.0]), [0.0, 1.0, 2.0])

    def test_grade_separated_requires_tag(self):
        d = make([road(), road(name='B', tunnel=True, xz=((30, -5), (30, 5)), ident=2),
                  road(name='C', xz=((60, -5), (60, 5)), ident=3)])
        g = ra.grade_separated(d)
        self.assertEqual([round(s) for s, _ in g], [30])

    def test_heading_changes_finds_right_angle_left_and_right(self):
        right = [(0, 0), (0, 100), (100, 100)]
        left = [(0, 0), (0, 100), (-100, 100)]
        r = ra.heading_changes(make([road()], route_xz=[(0, 0), (0, 50), (0, 100), (50, 100), (100, 100), (150, 100)]),
                               window=20, min_deg=50, step=5)
        self.assertEqual(len(r), 1)
        self.assertGreater(r[0][2], 0)
        l = ra.heading_changes(make([road()], route_xz=[(0, 0), (0, 50), (0, 100), (-50, 100), (-100, 100), (-150, 100)]),
                               window=20, min_deg=50, step=5)
        self.assertLess(l[0][2], 0)
        self.assertTrue(right and left)

    def test_turn_kinds(self):
        d = make([road()])
        d['junctions'] = [{'s_m': 10, 'osm_node_id': 1, 'in_street': 'A', 'out_street': 'B',
                           'bearing_in_deg': 0, 'bearing_out_deg': 90, 'arms': []},
                          {'s_m': 20, 'osm_node_id': 2, 'in_street': 'B', 'out_street': 'B',
                           'bearing_in_deg': 90, 'bearing_out_deg': 0, 'arms': []}]
        kinds = [t['kind'] for t in ra.turns(d)]
        self.assertEqual(kinds, ['turn right', 'turn left'])


class RealDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = ra.load()
        cls.matches, cls.runs, cls.findings = ra.audit(cls.d)

    def test_every_segment_matches_a_named_road(self):
        self.assertEqual(len(self.matches), 182)
        self.assertTrue(all(x['feature'] for x in self.matches))
        self.assertFalse(any(x['ambiguous'] for x in self.matches))

    def test_agrees_with_stored_segments_csv(self):
        self.assertEqual(ra.check_segments_csv(self.d, self.matches), [])

    def test_unity_route_matches_route_csv(self):
        self.assertEqual(ra.check_unity(self.d), [])

    def test_known_intervals(self):
        pedestrian = [f for f in self.findings if f[0] == 'pedestrian']
        self.assertEqual(len(pedestrian), 1)
        self.assertAlmostEqual(pedestrian[0][2], 95.103, places=3)
        missing = [f for f in self.findings if f[0] == 'missing']
        self.assertEqual([(round(f[1]), round(f[2])) for f in missing], [(1417, 2068)])

    def test_no_access_or_tunnel_on_matched_road(self):
        kinds = {f[0] for f in self.findings}
        self.assertFalse(kinds & {'access', 'tunnel', 'bridge'})

    def test_street_order(self):
        self.assertEqual([s['street'] for s in ra.street_runs(self.d['route'])],
                         ['Plzeňská', 'Radlická', 'Křížová', 'Na Konvářce', 'Pod Děvínem'])

    def test_tram_proximity_is_continuous_to_1188(self):
        _, along = ra.rail_and_tram(self.d)
        self.assertEqual((along['tram'][0][0], along['tram'][0][1]), (0.0, 1188.0))
        tram = [f for f in self.d['tram'] if f['detail'] == 'tram']
        for s, expect in ((40, 6.68), (300, 1.79), (1100, 5.97)):
            self.assertAlmostEqual(ra.station_distance(self.d, tram, s), expect, places=2)

    def test_real_absence_claims(self):
        absent, present = ra.absence_claims(self.d, self.matches)
        self.assertEqual(present, [])
        self.assertEqual(len(absent), 3)
        self.assertFalse(ra.has_turn_restriction_field(self.d))

    def test_mrazovka_underpass_found(self):
        stations = [round(s) for s, f in ra.grade_separated(self.d) if 'Mr' in f['name']]
        self.assertEqual(stations, [1084, 1313])

    def test_report_has_attribution_and_is_deterministic(self):
        text = ra.report(self.d)
        self.assertIn('ODbL', text)
        self.assertIn('OpenStreetMap contributors', text)
        self.assertEqual(text, ra.report(ra.load()))

    def test_report_ends_with_one_newline(self):
        text = ra.report(self.d)
        self.assertTrue(text.endswith('\n'))
        self.assertFalse(text.endswith('\n\n'))

    def test_checked_in_results_are_current(self):
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'RESULTS.md')
        with open(path, encoding='utf-8') as f:
            self.assertEqual(f.read(), ra.report(self.d))


if __name__ == '__main__':
    unittest.main()
