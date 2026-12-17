"""Offline tests for replay.py. Synthetic inputs only: no network, no fetched file."""
import copy
import io
import json
import math
import sys
import tempfile
import unittest
import urllib.error
from email.message import Message
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import replay as R  # noqa: E402

F = R.F


def feat(pid, lon=14.404, lat=50.06, az=90, fov=72, date='2026-02-27T10:00:00Z', **extra):
    p = {'view:azimuth': az, 'datetime': date, 'license': 'CC-BY-SA-4.0'}
    if fov is not None:
        p['pers:interior_orientation'] = {'field_of_view': fov}
    p.update(extra)
    return {'type': 'Feature', 'id': pid, 'collection': 'c1',
            'geometry': {'type': 'Point', 'coordinates': [lon, lat]}, 'properties': p}


def to_lonlat(x, z):
    """Invert frames.to_local by Newton steps (synthetic test positions only)."""
    lon, lat = F.ORIGIN_LON, F.ORIGIN_LAT
    for _ in range(8):
        ex, ez = F.to_local(lon, lat)
        lon += (x - ex) / 71590.0
        lat += (z - ez) / 111200.0
    return lon, lat


class Normalize(unittest.TestCase):
    def test_keeps_only_public_projection_fields(self):
        f = feat('a', exif={'Make': 'x'}, **{'original_file:name': 'IMG.jpg'})
        f['providers'] = [{'name': 'Someone', 'roles': ['producer']}]
        recs, rej, flags = R.normalize([f])
        self.assertEqual(set(recs[0]), set(R.FIELDS))
        self.assertNotIn('Someone', json.dumps(recs))
        self.assertNotIn('IMG', json.dumps(recs))
        self.assertEqual(recs[0]['date'], '2026-02-27')

    def test_rejects_missing_and_invalid_heading(self):
        bad = [feat('a', az=None), feat('b', az='east'), feat('c', az=float('nan')),
               feat('d', az=True)]
        recs, rej, _ = R.normalize(bad)
        self.assertEqual(recs, [])
        self.assertEqual(rej['no_heading'], 1)
        self.assertEqual(rej['heading_invalid'], 3)

    def test_frames_would_have_dropped_missing_heading_silently(self):
        # frames.py skips such pictures without counting them; replay counts them.
        self.assertEqual(F.pictures_from_geojson({'features': [feat('a', az=None)]}), [])

    def test_ambiguous_field_of_view(self):
        recs, rej, flags = R.normalize([feat('a', fov=None), feat('b', fov=0), feat('c', fov=400),
                                        feat('d', fov='wide'), feat('e', fov=72)])
        self.assertEqual([r['id'] for r in recs], ['a', 'e'])
        self.assertEqual(rej['fov_invalid'], 3)
        self.assertEqual(flags['fov_missing'], 1)
        strict, rej2, flags2 = R.normalize([feat('a', fov=None), feat('e', fov=72)], strict=True)
        self.assertEqual([r['id'] for r in strict], ['e'])
        self.assertEqual(rej2['fov_missing'], 1)
        self.assertEqual(flags2['fov_missing'], 0)

    def test_rejects_bad_positions(self):
        f1 = feat('a'); f1['geometry'] = {'type': 'LineString', 'coordinates': [[0, 0], [1, 1]]}
        f2 = feat('b', lon=200)
        f3 = feat('c'); f3['geometry'] = None
        recs, rej, _ = R.normalize([f1, f2, f3, {'properties': {}}])
        self.assertEqual(recs, [])
        self.assertEqual(rej['no_position'], 3)
        self.assertEqual(rej['no_id'], 1)

    def test_duplicates(self):
        a = feat('a')
        recs, rej, _ = R.normalize([a, copy.deepcopy(a)])
        self.assertEqual(len(recs), 1)               # same picture from two tiles
        recs, rej, _ = R.normalize([a, feat('a', az=91), feat('b')])
        self.assertEqual([r['id'] for r in recs], ['b'])
        self.assertEqual(rej['conflicting_duplicate'], 1)


class Hash(unittest.TestCase):
    def test_order_extras_and_duplicates_do_not_change_hash(self):
        a, b = feat('a'), feat('b', az=10)
        h1 = R.records_hash(R.normalize([a, b])[0])
        b2 = copy.deepcopy(b); b2['properties']['exif'] = {'k': 1}; b2['links'] = []
        h2 = R.records_hash(R.normalize([b2, a, copy.deepcopy(a)])[0])
        self.assertEqual(h1, h2)

    def test_any_kept_field_changes_hash(self):
        base = R.records_hash(R.normalize([feat('a')])[0])
        for change in ({'az': 91}, {'fov': 60}, {'lon': 14.40401}, {'date': '2026-02-28'}):
            self.assertNotEqual(base, R.records_hash(R.normalize([feat('a', **change)])[0]), change)


class Cache(unittest.TestCase):
    def test_refuses_repository_paths(self):
        with self.assertRaises(ValueError):
            R.write_cache(HERE / 'cache.json', [], {}, {}, {})

    def test_round_trip(self):
        recs, rej, flags = R.normalize([feat('a', fov=None), feat('b')])
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'c.json'
            R.write_cache(p, recs, rej, flags, {'source': 'test'})
            back, _, flags2, kind = R.load_input(p)
            self.assertEqual(kind, 'cache')
            self.assertEqual(back, recs)
            self.assertEqual(flags2['fov_missing'], 1)
            doc = json.loads(p.read_text())
            doc['pictures'][0][4] = 5
            p.write_text(json.dumps(doc))
            with self.assertRaises(ValueError):
                R.load_input(p)                   # edited cache fails its hash
            with self.assertRaises(ValueError):
                R.load_input(p, strict=True)      # even if that picture would be excluded

    def test_cache_preserves_rejections_and_strict_filters_once(self):
        raw = [feat('ok'), feat('a', az=None), feat('b', fov=None),
               feat('c'), feat('c', az=18), feat('d', fov=-1)]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'c.json'
            full = R.normalize(raw)
            strict = R.normalize(raw, strict=True)
            R.write_cache(p, *full, {})
            self.assertEqual(full, R.load_input(p)[:3])
            self.assertEqual(strict, R.load_input(p, strict=True)[:3])
            R.write_cache(p, *strict, {})
            self.assertEqual(strict, R.load_input(p, strict=True)[:3])
            self.assertEqual(strict, R.load_input(p)[:3])

    def test_invalid_cached_counts(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'c.json'
            for counts in [{'no_heading': -1}, {'no_id': True}, {'id': 1}, []]:
                R.write_cache(p, [], counts, {}, {})
                with self.assertRaisesRegex(ValueError, 'rejection counts'):
                    R.load_input(p)


class FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class FakeAPI:
    """Serves synthetic pictures by box; records every URL it was asked for."""

    def __init__(self, pics, limit=R.PAGE_LIMIT, fail=()):
        self.pics, self.limit, self.fail, self.urls, self.agents = pics, limit, list(fail), [], []

    def __call__(self, req, timeout=None):
        self.urls.append(req.full_url)
        self.agents.append(req.get_header('User-agent'))
        if self.fail:
            code, ra = self.fail.pop(0)
            h = Message()
            if ra is not None:
                h['Retry-After'] = ra
            raise urllib.error.HTTPError(req.full_url, code, 'x', h, None)
        q = dict(kv.split('=') for kv in req.full_url.split('?', 1)[1].split('&'))
        w, s, e, n = (float(v) for v in q['bbox'].replace('%2C', ',').split(','))
        got = [f for f in self.pics if w <= f['geometry']['coordinates'][0] <= e
               and s <= f['geometry']['coordinates'][1] <= n][:int(q['limit'])]
        return FakeResp(json.dumps({'type': 'FeatureCollection', 'features': got}).encode())


class Fetch(unittest.TestCase):
    BOX = (14.40, 50.06, 14.41, 50.07)

    def grid(self, n):
        return [feat('p%04d' % i, lon=14.40 + 0.01 * (i % 40 + 0.5) / 40,
                     lat=50.06 + 0.01 * (i // 40 + 0.5) / (n / 40 + 1)) for i in range(n)]

    def test_splits_full_tiles_and_stays_on_origin(self):
        old = R.PAGE_LIMIT
        R.PAGE_LIMIT = 100
        try:
            api = FakeAPI(self.grid(240))
            sleeps = []
            feats, n = R.fetch(self.BOX, 'test-agent', opener=api, sleep=sleeps.append)
        finally:
            R.PAGE_LIMIT = old
        recs, _, _ = R.normalize(feats)
        self.assertEqual(len(recs), 240)              # nothing lost, border duplicates collapse
        self.assertEqual(n, 5)                       # one full box, then four quarters
        self.assertTrue(all(u.startswith(R.SEARCH + '?') for u in api.urls))
        self.assertEqual(set(api.agents), {'test-agent'})
        self.assertEqual(sleeps, [R.DELAY_S] * 4)

    def test_request_ceiling(self):
        old = (R.PAGE_LIMIT, R.MAX_REQUESTS)
        R.PAGE_LIMIT, R.MAX_REQUESTS = 1, 3
        try:
            with self.assertRaises(RuntimeError):
                R.fetch(self.BOX, 'ua', opener=FakeAPI(self.grid(50)), sleep=lambda s: None)
        finally:
            R.PAGE_LIMIT, R.MAX_REQUESTS = old

    def test_retry_after_then_success(self):
        api = FakeAPI(self.grid(10), fail=[(429, '7'), (503, None)])
        sleeps = []
        feats, n = R.fetch(self.BOX, 'ua', opener=api, sleep=sleeps.append)
        self.assertEqual(len(feats), 10)
        self.assertEqual(sleeps, [7.0, 4.0])          # Retry-After honoured, then 2^2 backoff

    def test_retry_ceiling_and_client_errors(self):
        api = FakeAPI([], fail=[(429, '1')] * R.MAX_ATTEMPTS)
        with self.assertRaises(urllib.error.HTTPError):
            R.fetch(self.BOX, 'ua', opener=api, sleep=lambda s: None)
        self.assertEqual(len(api.urls), R.MAX_ATTEMPTS)
        api = FakeAPI([], fail=[(403, None)])
        with self.assertRaises(urllib.error.HTTPError):
            R.fetch(self.BOX, 'ua', opener=api, sleep=lambda s: None)
        self.assertEqual(len(api.urls), 1)            # no retry on 4xx other than 429

    def test_retry_after_is_capped(self):
        sleeps = []
        R.fetch(self.BOX, 'ua', opener=FakeAPI([], fail=[(429, '99999')]), sleep=sleeps.append)
        self.assertEqual(sleeps, [R.RETRY_AFTER_CAP_S])

    def test_bounded_response(self):
        old = R.MAX_BYTES
        R.MAX_BYTES = 50
        try:
            with self.assertRaises(ValueError):
                R.fetch(self.BOX, 'ua', opener=FakeAPI(self.grid(5)), sleep=lambda s: None)
        finally:
            R.MAX_BYTES = old

    def test_scope_checks(self):
        for box in ((14.0, 50.0, 14.2, 50.1), (14.41, 50.06, 14.40, 50.07)):
            with self.assertRaises(ValueError):
                R.fetch(box, 'ua', opener=FakeAPI([]), sleep=lambda s: None)
        with self.assertRaises(ValueError):
            R.fetch(self.BOX, ' ', opener=FakeAPI([]), sleep=lambda s: None)


class Replay(unittest.TestCase):
    """One original synthetic picture placed square-on to a real survey target."""

    TARGET = 35184538896347

    def synthetic(self, dist=20.0, fov=72):
        ids, edges = F.load_buildings()
        t = next(r for r in F.load_targets() if int(r['id']) == self.TARGET)
        px, pz = F.to_local(float(t['longitude']), float(t['latitude']))
        bi = ids.index(self.TARGET)
        e = min((e for e in edges if e[4] == bi),
                key=lambda e: F._seg_dist(px, pz, e[0], e[1], e[2], e[3]))
        ex, ez = e[2] - e[0], e[3] - e[1]
        ln = math.hypot(ex, ez)
        nx, nz = ez / ln, -ex / ln                    # one of the two normals
        cx, cz = px + nx * dist, pz + nz * dist
        if F.inside_any(cx, cz, edges):
            nx, nz, cx, cz = -nx, -nz, px - nx * dist, pz - nz * dist
        heading = math.degrees(math.atan2(-nx, -nz)) % 360
        lon, lat = to_lonlat(cx, cz)
        return feat('synthetic-1', lon=lon, lat=lat, az=heading, fov=fov)

    def test_inverse_projection(self):
        lon, lat = to_lonlat(123.4, -1850.0)
        x, z = F.to_local(lon, lat)
        self.assertAlmostEqual(x, 123.4, delta=0.01)
        self.assertAlmostEqual(z, -1850.0, delta=0.01)

    def test_synthetic_picture_wins_its_target(self):
        recs, _, _ = R.normalize([self.synthetic()])
        rows, summary = R.run(recs)
        row = next(r for r in rows if r['target_id'] == self.TARGET)
        self.assertEqual(row['best_frame'], 'synthetic-1')
        self.assertEqual(row['fov_source'], 'recorded')
        self.assertLessEqual(row['incidence_deg'], 20.0)   # median over the rays, not the centre ray
        self.assertAlmostEqual(row['distance_m'], 20.0, delta=1.0)
        self.assertGreaterEqual(summary['targets_facing'], 1)   # neighbours in the row also face it
        self.assertGreater(row['frames_facing'], 0)
        self.assertEqual(summary['pictures'], 1)

    def test_missing_fov_is_assumed_not_recorded(self):
        recs, _, flags = R.normalize([self.synthetic(fov=None)])
        rows, summary = R.run(recs)
        row = next(r for r in rows if r['target_id'] == self.TARGET)
        self.assertEqual((row['fov_source'], row['hfov_deg']), ('assumed', '60'))
        self.assertEqual(summary['pictures_without_recorded_fov'], 1)

    def test_compare_reports_drift_against_committed(self):
        recs, _, _ = R.normalize([self.synthetic()])
        rows, summary = R.run(recs)
        base_rows, base_summary = R.committed()
        d = R.compare(rows, summary, base_rows, base_summary)
        fields = {f['field'] for f in d['summary_fields']}
        self.assertIn('pictures', fields)
        self.assertGreater(d['winner_changes'], 0)
        changed = {c['target_id']: c for c in d['rows']}
        self.assertEqual(changed[str(self.TARGET)]['best_frame'][1], 'synthetic-1')

    def test_compare_is_clean_on_identical_decision(self):
        recs, _, _ = R.normalize([self.synthetic()])
        rows, summary = R.run(recs)
        text_rows = list(R.csv.DictReader(io.StringIO(R._rows_text(rows))))
        d = R.compare(rows, summary, text_rows, dict(summary, input_sha256='x', retrieved='y'))
        self.assertEqual((d['summary_fields'], d['rows'], d['winner_changes']), ([], [], 0))

    def test_diff_records(self):
        a = R.normalize([feat('a'), feat('b')])[0]
        b = R.normalize([feat('a', az=1), feat('c')])[0]
        self.assertEqual(R.diff_records(a, b), {'added': 1, 'removed': 1, 'changed': 1})


class Expected(unittest.TestCase):
    def test_expected_matches_committed_summary(self):
        exp = json.loads(R.EXPECTED.read_text())
        _, base = R.committed()
        self.assertEqual(exp['summary'], {k: v for k, v in base.items() if k not in R.SKIP})
        self.assertEqual(exp['records'], base['pictures'])
        self.assertEqual(exp['flags']['fov_missing'], base['pictures_without_recorded_fov'])
        self.assertRegex(exp['normalized_sha256'], '^[0-9a-f]{64}$')

    def test_expected_winners_match_shortlist(self):
        import hashlib
        rows, _ = R.committed()
        winners = [(int(r['target_id']), r['best_frame']) for r in rows]
        w = hashlib.sha256(json.dumps(winners, separators=(',', ':')).encode()).hexdigest()
        self.assertEqual(w, json.loads(R.EXPECTED.read_text())['winners_sha256'])


if __name__ == '__main__':
    unittest.main()
