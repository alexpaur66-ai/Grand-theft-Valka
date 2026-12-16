"""Synthetic-fixture tests. No network and no real survey files.

    python3 -I -m unittest discover -s unity/Tools/TerrainSources -p 'test_*.py'
"""
import contextlib
import io
import json
import math
import os
import struct
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import terrain_sources as ts  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROUTE = os.path.join(HERE, '..', 'Smichov', 'data', 'route.csv')

# PROJ 9.8.1 (pyproj 3.8.0), pipeline "Inverse of S-JTSK to WGS 84 (1) + Krovak
# East North", run 2026-12-16 outside the repository. lon, lat -> east, north.
PROJ_REFERENCE = [
    ((14.403841, 50.072006), (-744278.8655, -1044546.1247)),
    ((14.401554, 50.057914), (-744655.1131, -1046076.3889)),
    ((15.0, 49.5), (-710167.2705, -1113291.8805)),
    ((18.0, 49.8), (-491207.1861, -1103726.1232)),
    ((12.5, 50.2), (-876728.2060, -1010168.5263)),
]

# A made-up route: three nodes south-west of Prague centre, 0 to about 600 m.
SYNTH_NODES = [(14.4100, 50.0600, 0.0), (14.4130, 50.0620, 6.0), (14.4160, 50.0605, 9.0)]


def write_route(path, nodes=SYNTH_NODES):
    o = ts.wgs84_to_sjtsk(nodes[0][0], nodes[0][1])
    rows, s, prev = [], 0.0, None
    for i, (lon, lat, y) in enumerate(nodes):
        x, z = ts.xz(lon, lat)
        if prev:
            s += math.hypot(x - prev[0], z - prev[1])
        prev = (x, z)
        rows.append(f'{i},{s:.3f},{x:.3f},{y:.3f},{z:.3f},{lon},{lat},,,Synthetic,0,')
    with open(path, 'w', encoding='utf-8') as f:
        f.write('index,s_m,x,y,z,longitude,latitude,osm_node_id,osm_way_id,street,heading_deg,branches\n')
        f.write('\n'.join(rows) + '\n')
    return o


def plane(e, n, e0, n0):
    """Synthetic bare ground: 240 m at the origin, rising 2 % to the north and 1 % to the east."""
    return 240.0 + 0.02 * (n - n0) + 0.01 * (e - e0)


def grid_points(box, spacing, height, cls=2, hole=None):
    pts = []
    e = box[0]
    while e <= box[2]:
        n = box[1]
        while n <= box[3]:
            if not (hole and hole[0] <= e <= hole[2] and hole[1] <= n <= hole[3]):
                pts.append((e, n, height(e, n), cls))
            n += spacing
        e += spacing
    return pts


def geokeys(projected=5514, vertical=8357, vertical_units=9001):
    keys = [(1024, 0, 1, 1), (3072, 0, 1, projected), (3076, 0, 1, 9001)]
    if vertical:
        keys += [(4096, 0, 1, vertical), (4099, 0, 1, vertical_units)]
    payload = struct.pack('<4H', 1, 1, 0, len(keys)) + b''.join(struct.pack('<4H', *k) for k in keys)
    return ('LASF_Projection', 34735, payload)


def las_bytes(points, version=(1, 2), fmt=1, vlrs=(), compressed=False, scale=0.01):
    """Minimal valid LAS 1.2 or 1.4 file; with compressed=True only the header is real."""
    size = ts.POINT_SIZE[fmt]
    hsize = 375 if version >= (1, 4) else 227
    vlr_blob = b''
    for user, rec, payload in vlrs:
        vlr_blob += struct.pack('<H16sHH32s', 0, user.encode(), rec, len(payload), b'') + payload
    if compressed:
        vlr_blob += struct.pack('<H16sHH32s', 0, b'laszip encoded', 22204, 0, b'')
    offset = hsize + len(vlr_blob)
    xs, ys, zs = [p[0] for p in points], [p[1] for p in points], [p[2] for p in points]
    ox, oy = math.floor(min(xs)), math.floor(min(ys))
    h = bytearray(hsize)
    h[0:4] = b'LASF'
    h[24], h[25] = version
    struct.pack_into('<HII', h, 94, hsize, offset, len(vlrs) + int(compressed))
    h[104] = fmt | (0x80 if compressed else 0)
    struct.pack_into('<HI', h, 105, size, len(points) if len(points) < 2 ** 32 else 0)
    struct.pack_into('<6d', h, 131, scale, scale, scale, ox, oy, 0.0)
    struct.pack_into('<6d', h, 179, max(xs), min(xs), max(ys), min(ys), max(zs), min(zs))
    if hsize == 375:
        struct.pack_into('<Q', h, 247, len(points))
    body = bytearray()
    if not compressed:
        for x, y, z, c in points:
            rec = bytearray(size)
            struct.pack_into('<3i', rec, 0, round((x - ox) / scale), round((y - oy) / scale), round(z / scale))
            rec[16 if fmt >= 6 else 15] = c
            body += rec
    return bytes(h) + vlr_blob + bytes(body)


class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name
        self.route = os.path.join(self.dir, 'route.csv')
        self.origin = write_route(self.route)
        rows = ts.read_route(self.route)
        self.samples = ts.densify(rows, 5.0)
        e = [p['east'] for p in self.samples]
        n = [p['north'] for p in self.samples]
        self.box = [min(e) - 30, min(n) - 30, max(e) + 30, max(n) + 30]
        self.height = lambda e_, n_: plane(e_, n_, *self.origin)

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, name, data):
        path = os.path.join(self.dir, name)
        with open(path, 'wb') as f:
            f.write(data)
        return path

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ts.main(list(argv))
        return code, out.getvalue(), err.getvalue()


class Geodesy(unittest.TestCase):
    def test_matches_proj_within_a_millimetre_scale(self):
        for (lon, lat), (e, n) in PROJ_REFERENCE:
            got = ts.wgs84_to_sjtsk(lon, lat)
            self.assertLess(abs(got[0] - e), 0.005, (lon, lat))
            self.assertLess(abs(got[1] - n), 0.005, (lon, lat))

    def test_round_trip(self):
        for (lon, lat), _ in PROJ_REFERENCE:
            back = ts.sjtsk_to_wgs84(*ts.wgs84_to_sjtsk(lon, lat))
            self.assertLess(abs(back[0] - lon) * 71000, 0.01)
            self.assertLess(abs(back[1] - lat) * 111000, 0.01)

    def test_axes_are_east_north_negative(self):
        a = ts.wgs84_to_sjtsk(14.40, 50.06)
        b = ts.wgs84_to_sjtsk(14.41, 50.06)    # further east
        c = ts.wgs84_to_sjtsk(14.40, 50.07)    # further north
        self.assertTrue(a[0] < 0 and a[1] < 0)
        self.assertGreater(b[0] - a[0], 650)
        self.assertGreater(c[1] - a[1], 1000)

    def test_game_frame_origin(self):
        x, z = ts.sjtsk_to_game(*ts.wgs84_to_sjtsk(ts.ORIGIN_LON, ts.ORIGIN_LAT))
        self.assertLess(math.hypot(x, z), 0.01)

    def test_axis_conventions(self):
        self.assertEqual(ts.classify_axes(-745000, -1046000, -742500, -1044000)['convention'], 'EPSG:5514')
        swapped = ts.classify_axes(742500, 1044000, 745000, 1046000)
        self.assertEqual(ts.to_5514(swapped, 743000, 1045000), (-743000, -1045000))
        southing_first = ts.classify_axes(1044000, 742500, 1046000, 745000)
        self.assertEqual(ts.to_5514(southing_first, 1045000, 743000), (-743000, -1045000))
        unknown = ts.classify_axes(458000, 5545000, 460000, 5547000)   # UTM-like
        self.assertIsNone(unknown['to_5514'])
        with self.assertRaises(ValueError):
            ts.to_5514(unknown, 0, 0)


class Route(Fixture):
    def test_densify_spacing_and_ends(self):
        rows = ts.read_route(self.route)
        gaps = [b['s'] - a['s'] for a, b in zip(self.samples, self.samples[1:])]
        self.assertLessEqual(max(gaps), 5.0 + 1e-9)
        self.assertEqual(self.samples[-1]['s'], rows[-1]['s'])
        with self.assertRaises(ValueError):
            ts.densify(rows, 0)

    def test_extent_contains_every_sample(self):
        ext = ts.route_extent(ts.read_route(self.route), margin=20)
        b = ext['epsg5514_east_north']
        for p in self.samples:
            self.assertTrue(b[0] + 20 - 0.01 <= p['east'] <= b[2] - 20 + 0.01)
            self.assertTrue(b[1] + 20 - 0.01 <= p['north'] <= b[3] - 20 + 0.01)

    def test_rejects_bad_route(self):
        bad = os.path.join(self.dir, 'bad.csv')
        write_route(bad, [SYNTH_NODES[0]])
        with self.assertRaises(ValueError):
            ts.read_route(bad)

    @unittest.skipUnless(os.path.exists(REPO_ROUTE), 'repo route not present')
    def test_repo_route_lies_in_dmr5g_sheets_72_and_73(self):
        # Header boxes of PRAH72 and PRAH73 as read on 2026-12-16 (files not in the repo).
        sheets = {'PRAH72': (-745000, -1046000, -742500, -1044000),
                  'PRAH73': (-745000, -1048000, -742500, -1046000)}
        for p in ts.densify(ts.read_route(REPO_ROUTE), 25.0):
            self.assertTrue(any(b[0] <= p['east'] <= b[2] and b[1] <= p['north'] <= b[3]
                                for b in sheets.values()), p['s'])


class Las(Fixture):
    def test_las12_header_crs_and_points(self):
        pts = grid_points(self.box, 3.0, self.height)
        data = las_bytes(pts, vlrs=[geokeys()])
        h = ts.read_las_header(data)
        self.assertEqual((h['version'], h['point_format'], h['compressed'], h['point_count']), ('1.2', 1, False, len(pts)))
        crs = ts.crs_from_vlrs(h['vlrs'])
        self.assertEqual(crs['ProjectedCSType'], 5514)
        self.assertEqual(crs['VerticalCSType'], 8357)
        back = list(ts.iter_las_points(data, h))
        self.assertEqual(len(back), len(pts))
        self.assertAlmostEqual(back[5][0], pts[5][0], places=2)
        self.assertAlmostEqual(back[5][2], pts[5][2], places=2)
        self.assertEqual(back[5][3], 2)

    def test_las14_format6_class_byte(self):
        pts = grid_points(self.box, 6.0, self.height, cls=8)
        data = las_bytes(pts, version=(1, 4), fmt=6)
        h = ts.read_las_header(data)
        self.assertEqual(h['point_count'], len(pts))
        self.assertEqual({p[3] for p in ts.iter_las_points(data, h)}, {8})

    def test_laz_header_only(self):
        pts = grid_points(self.box, 10.0, self.height)
        data = las_bytes(pts, version=(1, 4), fmt=6, compressed=True)
        h = ts.read_las_header(data)
        self.assertTrue(h['compressed'])
        self.assertEqual(h['point_format'], 6)
        with self.assertRaises(ValueError):
            list(ts.iter_las_points(data, h))
        item, got = ts.load_source(self.put('DMR5G_test.laz', data))[0]
        self.assertIsNone(got)
        self.assertEqual(item['kind']['verdict'], 'terrain')
        self.assertIn('assumption', item['kind']['evidence'])
        self.assertEqual(item['vertical']['source'], 'assumption')

    def test_truncated_and_garbage(self):
        pts = grid_points(self.box, 10.0, self.height)
        data = las_bytes(pts)
        with self.assertRaises(ValueError):
            list(ts.iter_las_points(data[:-5], ts.read_las_header(data)))
        with self.assertRaises(ValueError):
            ts.read_las_header(b'not a las file' * 30)


class TerrainVersusSurface(Fixture):
    def test_verdicts(self):
        ground = grid_points(self.box, 6.0, self.height)
        roofs = [(e, n, z + 15.0, 6) for e, n, z, _ in ground[::7]]
        trees = [(e, n, z + 8.0, 5) for e, n, z, _ in ground[3::11]]
        cases = {'ground.las': (ground, 'terrain'), 'mixed.las': (ground + roofs + trees, 'mixed'),
                 'roofs.las': (roofs, 'surface')}
        for name, (pts, want) in cases.items():
            item, _ = ts.load_source(self.put(name, las_bytes(pts)))[0]
            self.assertEqual(item['kind']['verdict'], want, name)

    def test_profile_ignores_roofs_and_trees(self):
        ground = grid_points(self.box, 4.0, self.height)
        roofs = [(e + 1, n + 1, z + 15.0, 6) for e, n, z, _ in ground[::3]]
        _, pts = ts.load_source(self.put('mixed.las', las_bytes(ground + roofs)))[0]
        terrain = ts.terrain_points(pts)
        self.assertEqual(len(terrain), len(ground))
        rows = ts.profile(self.samples, terrain, 6.0)
        for r, s in zip(rows, self.samples):
            self.assertAlmostEqual(r['source_abs_m'], self.height(s['east'], s['north']), delta=0.05)

    def test_unclassified_xyz_relies_on_name(self):
        txt = '\n'.join(f'{e:.2f} {n:.2f} {z:.2f}' for e, n, z, _ in grid_points(self.box, 10.0, self.height))
        item, _ = ts.load_source(self.put('DSM_tile.xyz', ('x y z\n' + txt).encode()))[0]
        self.assertEqual(item['kind']['verdict'], 'surface')
        item, _ = ts.load_source(self.put('tile.xyz', txt.encode()))[0]
        self.assertEqual(item['kind']['verdict'], 'unknown')


class DatumAndUnits(Fixture):
    def test_units_by_range(self):
        self.assertIn('above sea level', ts.vertical_datum({}, [186.0, 310.0], 'LAS')['units'])
        self.assertIn('relative', ts.vertical_datum({}, [0.0, 92.0], 'LAS')['units'])
        self.assertIn('centimetres', ts.vertical_datum({}, [18600.0, 31000.0], 'LAS')['units'])
        self.assertIn('implausible', ts.vertical_datum({}, [610.0, 1020.0], 'LAS')['units'])

    def test_embedded_datum_preferred(self):
        v = ts.vertical_datum({'VerticalCSType': 8357}, [200.0, 250.0], 'LAS')
        self.assertEqual(v['source'], 'embedded GeoTIFF key')
        self.assertIn('Bpv', v['datum'])
        v = ts.vertical_datum({'VerticalCSType': 5705}, [200.0, 250.0], 'LAS')
        self.assertEqual(v['datum'], 'EPSG:5705 Baltic 1977 height')
        v = ts.vertical_datum({'WKT': 'VERT_CS["Baltic 1957 height"]'}, [200.0, 250.0], 'LAS')
        self.assertEqual(v['source'], 'embedded WKT')
        self.assertEqual(v['datum'], 'Baltic 1957 height')
        v = ts.vertical_datum({}, [200.0, 250.0], 'LAS')
        self.assertEqual(v['source'], 'assumption')
        self.assertEqual(v['units_source'], 'assumption')

    def test_vertical_units_use_embedded_metadata_before_range(self):
        v = ts.vertical_datum({'VerticalUnits': 9002}, [200.0, 250.0], 'LAS')
        self.assertEqual(v['units'], 'EPSG:9002 foot')
        self.assertFalse(v['metres'])
        wkt = 'COMPD_CS["test",PROJCS["Krovak",UNIT["metre",1]],VERT_CS["datum",UNIT["foot",0.3048]]]'
        v = ts.vertical_datum({'WKT': wkt}, [200.0, 250.0], 'LAS')
        self.assertEqual(v['units'], 'foot')
        self.assertFalse(v['metres'])

    def test_identified_surface_source_gives_no_terrain_profile(self):
        txt = '\n'.join(f'{e:.2f} {n:.2f} {z + 15:.2f}' for e, n, z, _ in grid_points(self.box, 4.0, self.height))
        found = ts.load_source(self.put('DSM_tile.xyz', txt.encode()))
        self.assertEqual(found[0][0]['kind']['verdict'], 'surface')
        self.assertEqual(ts.source_terrain_points(found), [])
        code, _, err = self.run_cli('profile', self.put('DSM_tile.xyz', txt.encode()), '--route', self.route, '--summary')
        self.assertEqual(code, 2)
        self.assertIn('no readable terrain points', err)
        # An unclassified LAS with a surface name is excluded the same way.
        las = las_bytes([(e, n, z + 15, 0) for e, n, z, _ in grid_points(self.box, 4.0, self.height)])
        self.assertEqual(self.run_cli('profile', self.put('DMP_tile.las', las), '--route', self.route)[0], 2)
        # Unclassified data with an unknown name is still used, and a terrain source wins pooling.
        self.assertEqual(self.run_cli('profile', self.put('tile.xyz', txt.encode()), '--route', self.route)[0], 0)
        ground = ts.load_source(self.put('DMR_ok.xyz', txt.encode()))
        self.assertEqual(len(ts.source_terrain_points(ground + found)), len(ground[0][1]))


class Coverage(Fixture):
    def test_full_and_gap(self):
        full = grid_points(self.box, 4.0, self.height)
        found = ts.load_source(self.put('full.las', las_bytes(full)))
        self.assertEqual(ts.coverage(self.samples, found, 5.0)['fraction'], 1.0)
        mid = self.samples[len(self.samples) // 2]
        hole = [mid['east'] - 25, mid['north'] - 25, mid['east'] + 25, mid['north'] + 25]
        holed = grid_points(self.box, 4.0, self.height, hole=hole)
        found = ts.load_source(self.put('holed.las', las_bytes(holed)))
        cov = ts.coverage(self.samples, found, 5.0)
        self.assertLess(cov['fraction'], 1.0)
        self.assertEqual(len(cov['gaps_s_m']), 1)
        a, b = cov['gaps_s_m'][0]
        self.assertTrue(a < mid['s'] < b)
        self.assertLess(b - a, 80)

    def test_header_box_only_for_laz(self):
        half = [self.box[0], self.box[1], (self.box[0] + self.box[2]) / 2, self.box[3]]
        data = las_bytes(grid_points(half, 20.0, self.height), version=(1, 4), fmt=6, compressed=True)
        cov = ts.coverage(self.samples, ts.load_source(self.put('west.laz', data)), 5.0)
        self.assertEqual(cov['test'], 'inside header bounding box only')
        self.assertTrue(0 < cov['fraction'] < 1)
        self.assertEqual(cov['gaps_s_m'][-1][1], round(self.samples[-1]['s'], 1))

    def test_laz_box_not_cancelled_by_small_readable_las(self):
        laz = las_bytes(grid_points(self.box, 20.0, self.height), version=(1, 4), fmt=6, compressed=True)
        small_box = [self.box[0], self.box[1], self.box[0] + 40, self.box[1] + 40]
        small = las_bytes(grid_points(small_box, 4.0, self.height))
        laz_path, las_path = self.put('full.laz', laz), self.put('small.las', small)
        alone = ts.coverage(self.samples, ts.load_source(laz_path), 5.0)
        self.assertEqual(alone['fraction'], 1.0)
        both = ts.coverage(self.samples, ts.load_source(laz_path) + ts.load_source(las_path), 5.0)
        self.assertEqual(both['fraction'], 1.0)
        code = self.run_cli('inspect', laz_path, las_path, '--route', self.route, '--require-full')[0]
        self.assertEqual(code, 0)

    def test_zip_and_swapped_axes(self):
        pts = grid_points(self.box, 5.0, self.height)
        txt = '\n'.join(f'{-e:.2f};{-n:.2f};{z:.2f}' for e, n, z, _ in pts)   # positive Y/X columns
        path = os.path.join(self.dir, 'sheet.zip')
        with zipfile.ZipFile(path, 'w') as z:
            z.writestr('readme.pdf', b'%PDF')
            z.writestr('tile.xyz', txt)
        found = ts.load_source(path)
        self.assertEqual(len(found), 1)
        item, got = found[0]
        self.assertEqual(item['axes']['to_5514'], 'east = -x, north = -y')
        self.assertAlmostEqual(item['bbox_5514'][0], pts[0][0], places=1)
        self.assertEqual(ts.coverage(self.samples, found, 5.0)['fraction'], 1.0)


class Profile(Fixture):
    def test_recovers_plane_and_reports_offsets(self):
        pts = grid_points(self.box, 3.0, self.height)
        rows = ts.profile(self.samples, pts, 5.0)
        summary = ts.profile_summary(rows)
        first, last = self.samples[0], self.samples[-1]
        want = self.height(last['east'], last['north']) - self.height(first['east'], first['north'])
        self.assertAlmostEqual(summary['source_end_minus_start_m'], want, delta=0.05)
        self.assertAlmostEqual(summary['repo_end_minus_start_m'], 9.0, places=2)
        self.assertEqual(rows[0]['diff_m'], 0.0)
        self.assertEqual(summary['with_height'], len(rows))

    def test_missing_heights_are_none(self):
        mid = self.samples[len(self.samples) // 2]
        hole = [mid['east'] - 30, mid['north'] - 30, mid['east'] + 30, mid['north'] + 30]
        rows = ts.profile(self.samples, grid_points(self.box, 3.0, self.height, hole=hole), 4.0)
        self.assertTrue(any(r['source_rel_m'] is None for r in rows))
        self.assertLess(ts.profile_summary(rows)['with_height'], len(rows))
        with self.assertRaises(ValueError):
            ts.profile(self.samples, [(0.0, 0.0, 0.0, 2)], 4.0)

    def test_partial_profile_compares_equal_spans_and_grade_stays_inside_coverage(self):
        rows = [{'s_m': s, 'source_rel_m': h, 'repo_rel_m': y, 'diff_m': None if h is None else h - y}
                for s, h, y in [(0, None, 0), (10, 4, 4), (20, None, 8), (30, 44, 12),
                                (40, 46, 16), (50, None, 20)]]
        summary = ts.profile_summary(rows)
        self.assertEqual(summary['height_span_s_m'], [10, 40])
        self.assertEqual(summary['source_end_minus_start_m'], 42)
        self.assertEqual(summary['repo_end_minus_start_m'], 12)
        self.assertEqual(summary['steepest_grade_pct'], 20.0)
        self.assertEqual(summary['steepest_at_s_m'], 30)
        self.assertEqual(summary['steepest_span_m'], 10)
        self.assertIsNone(ts.profile_summary(rows[:4])['steepest_grade_pct'])


class Cli(Fixture):
    def test_extent(self):
        code, out, _ = self.run_cli('extent', self.route, '--margin', '10')
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)['margin_m'], 10.0)

    def test_inspect_and_require_full(self):
        las = self.put('g.las', las_bytes(grid_points(self.box, 4.0, self.height), vlrs=[geokeys()]))
        code, out, _ = self.run_cli('inspect', las, '--route', self.route, '--require-full')
        self.assertEqual(code, 0)
        report = json.loads(out)
        self.assertEqual(report['sources'][0]['embedded_crs']['ProjectedCSType'], 5514)
        half = [self.box[0], self.box[1], (self.box[0] + self.box[2]) / 2, self.box[3]]
        part = self.put('p.las', las_bytes(grid_points(half, 4.0, self.height)))
        self.assertEqual(self.run_cli('inspect', part, '--route', self.route, '--require-full')[0], 1)

    def test_profile_csv_and_errors(self):
        las = self.put('g.las', las_bytes(grid_points(self.box, 4.0, self.height)))
        code, out, _ = self.run_cli('profile', las, '--route', self.route, '--step', '20')
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith('s_m,source_abs_m,repo_rel_m,source_rel_m,diff_m\n'))
        laz = self.put('x.laz', las_bytes(grid_points(self.box, 20.0, self.height), compressed=True))
        code, _, err = self.run_cli('profile', laz, '--route', self.route)
        self.assertEqual(code, 2)
        self.assertIn('decompress', err)
        self.assertEqual(self.run_cli('inspect', os.path.join(self.dir, 'missing.las'), '--route', self.route)[0], 2)

    def test_profile_rejects_non_metre_heights(self):
        feet = self.put('g.las', las_bytes(grid_points(self.box, 4.0, self.height),
                                           vlrs=[geokeys(vertical_units=9002)]))
        code, _, err = self.run_cli('profile', feet, '--route', self.route)
        self.assertEqual(code, 2)
        self.assertIn('foot', err)
        dmr = self.put('DMR.xyz', ''.join(f"{s['east']} {s['north']} 24000\n" for s in self.samples).encode())
        code, _, err = self.run_cli('profile', dmr, '--route', self.route)
        self.assertEqual(code, 2)
        self.assertIn('centimetres', err)

    def test_profile_prefers_identified_terrain_sources(self):
        west, south, east, north = self.box
        middle_east = (west + east) / 2
        ground = grid_points([west, south, middle_east, north], 4.0, self.height)
        unclassified = grid_points([middle_east, south, east, north], 4.0, self.height)
        dtm = self.put('DTM.xyz', ''.join(f'{e} {n} {z}\n' for e, n, z, _ in unclassified).encode())
        dsm = self.put('DSM.xyz', ''.join(f'{e} {n} {z + 10}\n' for e, n, z, _ in unclassified).encode())
        unknown = self.put('tile.xyz', ''.join(f'{e} {n} {z + 10}\n' for e, n, z, _ in unclassified).encode())
        las = self.put('ground.las', las_bytes(ground))
        self.assertEqual(self.run_cli('profile', dsm, '--route', self.route)[0], 2)
        code, expected, _ = self.run_cli('profile', las, dtm, '--route', self.route, '--summary')
        self.assertEqual(code, 0)
        summary = json.loads(expected)
        self.assertEqual(summary['with_height'], summary['samples'])
        code, mixed, _ = self.run_cli('profile', las, dtm, dsm, unknown, '--route', self.route, '--summary')
        self.assertEqual(code, 0)
        self.assertEqual(mixed, expected)


class Records(unittest.TestCase):
    def test_sources_keep_rights_text(self):
        by_id = {s['id']: s for s in ts.SOURCES}
        self.assertEqual(by_id['cuzk-dmr5g']['rights_verbatim'], 'žádné podmínky neplatí')
        for key in ('ipr-dtm', 'ipr-dsm'):
            self.assertEqual(by_id[key]['rights_verbatim'], 'CC BY')
            self.assertEqual(by_id[key]['credit'], 'data base © IPR Praha')
        self.assertEqual(by_id['ipr-dsm']['kind'], 'surface')
        for s in ts.SOURCES:
            self.assertTrue(s['feed'].startswith('https://'))


if __name__ == '__main__':
    unittest.main()
