"""Offline tests. Synthetic shapes and a small synthetic scene, plus the committed table. No external data."""
import csv
import hashlib
import importlib.util
import io
import struct
import tempfile
import unittest
import zipfile
from pathlib import Path

try:
    import numpy as np
    from shapely.geometry import box

    import hill_heights as hh
except ImportError as error:
    raise unittest.SkipTest(f'These tests need NumPy, Shapely and pyproj: {error}')

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent


def ring(x0, y0, x1, y1, height):
    """Clockwise rectangle. height is a number or a function of x and y."""
    level = height if callable(height) else (lambda x, y: height)
    return [(x, y, level(x, y)) for x, y in [(x0, y0), (x0, y1), (x1, y1), (x1, y0), (x0, y0)]]


def shapefile(records):
    """Write a minimal PolygonZ .shp and .dbf pair. A record with no rings is a null shape."""
    body = b''
    for number, (_, rings) in enumerate(records, 1):
        if rings is None:
            content = struct.pack('<i', 0)
        else:
            rings = [np.asarray(r, dtype=float) for r in rings]
            points = np.vstack(rings)
            starts = np.cumsum([0] + [len(r) for r in rings[:-1]])
            x, y, z = points.T
            content = struct.pack('<i4d2i', 15, x.min(), y.min(), x.max(), y.max(), len(rings), len(points))
            content += starts.astype('<i4').tobytes() + points[:, :2].astype('<f8').tobytes()
            content += struct.pack('<2d', z.min(), z.max()) + z.astype('<f8').tobytes()
            content += struct.pack('<2d', 0, 0) + np.zeros(len(points), '<f8').tobytes()
        body += struct.pack('>2i', number, len(content) // 2) + content
    shp = (struct.pack('>i', 9994) + bytes(20) + struct.pack('>i', (100 + len(body)) // 2)
           + struct.pack('<2i', 1000, 15) + bytes(64) + body)
    columns = [('ID_BUD', b'N', 10), ('TYP', b'C', 20), ('AKTUALIZAC', b'C', 6)]
    size, head = 1 + sum(n for *_, n in columns), 32 + 32 * len(columns) + 1
    dbf = struct.pack('<4BIHH', 3, 123, 4, 6, len(records), head, size) + bytes(20)
    for name, kind, width in columns:
        dbf += name.encode().ljust(11, b'\0') + kind + bytes(4) + bytes([width, 0]) + bytes(14)
    dbf += b'\r'
    for attributes, _ in records:
        dbf += b' ' + b''.join(str(attributes[name]).encode().rjust(width) for name, _, width in columns)
    return shp, dbf


def model(*groups):
    """groups: (key, month, slab ring, roof rings, detail rings)."""
    records = []
    for key, month, slab, roofs, details in groups:
        base = dict(ID_BUD=key, AKTUALIZAC=month)
        records.append(({**base, 'TYP': 'Zakladova deska'}, [slab]))
        records.append(({**base, 'TYP': 'Stena'}, [ring(0, 0, 1, 0.001, 1)]))
        records += [({**base, 'TYP': 'Strecha'}, [r]) for r in roofs]
        records += [({**base, 'TYP': 'Detail'}, [r]) for r in details]
    shp, dbf = shapefile(records)
    return hh.model_buildings(hh.read_polygonz(shp, dbf, (-1e9, -1e9, 1e9, 1e9)))


def gable(x0, y0, x1, y1, eave, ridge):
    middle = (y0 + y1) / 2
    def south(x, y): return eave + (ridge - eave) * (y - y0) / (middle - y0)
    def north(x, y): return eave + (ridge - eave) * (y1 - y) / (y1 - middle)
    return [ring(x0, y0, x1, middle, south), ring(x0, middle, x1, y1, north)]


def slope(xy):
    """Ground rises a quarter metre per metre north, from 100 m at y = 0."""
    return 100 + 0.25 * np.asarray(xy, dtype=float).reshape(-1, 2)[:, 1]


def rows_for(outlines, buildings, ground=slope, deleted=()):
    alive = {key: key not in deleted for key in outlines}
    return hh.survey_rows(list(outlines), alive, outlines, buildings, ground)


def steep(xy):
    """Ground rises two metres per metre north, from 100 m at y = 0."""
    return 100 + 2 * np.asarray(xy, dtype=float).reshape(-1, 2)[:, 1]


def outline_ring(points, height):
    """Closed ring through the given plan points. height is a function of x and y."""
    return [(x, y, height(x, y)) for x, y in [*points, points[0]]]


HOUSE = ('7', '200908', ring(0, 0, 10, 8, 100), gable(0, 0, 10, 8, 106, 109), [])
FLAT_118 = ('7', '200908', ring(0, 0, 10, 8, lambda x, y: 100 + 2 * y), [ring(0, 0, 10, 8, 118)], [])
# A roof face that overlaps the outline box(0, 0, 10, 8) south of y = 3 and, from outside,
# touches it only at the corner (10, 8) or along the edge from (8, 8) to (10, 8).
TOUCH_POINT = [(0, 0), (0, 3), (11, 3), (11, 9), (10, 8), (10, 10), (12, 10), (12, 0)]
TOUCH_LINE = [(0, 0), (0, 3), (11, 3), (11, 9), (10, 8), (8, 8), (8, 10), (12, 10), (12, 0)]
# Flat roof at 106 whose northern strip is kept only as a fifth of the outline. Moved half a
# metre south, the outline keeps less than a fifth of it and loses that cover.
SLIVER = ('7', '200908', ring(0, 0, 40, 8, 100),
          [ring(0, 0, 10, 6.35, 106), ring(0, 6.35, 40, 8, 106), ring(10, 0, 40, 6.35, 106)], [])


class ShapefileTests(unittest.TestCase):
    def test_rings_attributes_null_shapes_and_box_filter(self):
        hole = ring(2, 2, 4, 4, 5)[::-1]
        shp, dbf = shapefile([
            (dict(ID_BUD=12, TYP='Strecha', AKTUALIZAC='200908'), [ring(0, 0, 10, 8, 5), hole]),
            (dict(ID_BUD=13, TYP='Stena', AKTUALIZAC='201007'), None),
            (dict(ID_BUD=14, TYP='Detail', AKTUALIZAC='202003'), [ring(100, 100, 101, 101, 9)]),
        ])
        found = list(hh.read_polygonz(shp, dbf, (-1, -1, 50, 50)))
        self.assertEqual(len(found), 1)
        attributes, rings = found[0]
        self.assertEqual(attributes, dict(ID_BUD='12', TYP='Strecha', AKTUALIZAC='200908'))
        self.assertEqual([r.shape for r in rings], [(5, 3), (5, 3)])
        np.testing.assert_array_equal(rings[0], np.array(ring(0, 0, 10, 8, 5), dtype=float))
        self.assertEqual(hh.ring_plan(rings).area, 80 - 4)
        self.assertEqual([a['ID_BUD'] for a, _ in hh.read_polygonz(shp, dbf, (-1e9, -1e9, 1e9, 1e9))], ['12', '14'])

    def test_damaged_files_are_rejected(self):
        shp, dbf = shapefile([(dict(ID_BUD=1, TYP='Strecha', AKTUALIZAC='200908'), [ring(0, 0, 1, 1, 5)])])
        everything = (-1e9, -1e9, 1e9, 1e9)
        wrong_type = shp[:32] + struct.pack('<i', 5) + shp[36:]
        last_height = len(shp) - (8 * 5 + 16) - 8   # before the measure range and five measures
        missing_height = shp[:last_height] + struct.pack('<d', float('nan')) + shp[last_height + 8:]
        for bad_shp, bad_dbf in [(shp[:-8], dbf), (shp + bytes(8), dbf), (wrong_type, dbf),
                                 (missing_height, dbf), (shp, dbf[:-3]), (b'', dbf)]:
            with self.assertRaises(ValueError):
                list(hh.read_polygonz(bad_shp, bad_dbf, everything))

    def test_ring_direction_decides_shell_or_hole(self):
        shell = np.array(ring(0, 0, 10, 8, 5), dtype=float)
        self.assertEqual(hh.ring_plan([shell[::-1]]).area, 80)
        self.assertEqual(hh.ring_plan([shell, np.array(ring(20, 0, 22, 2, 5), dtype=float)]).area, 84)


class FaceTests(unittest.TestCase):
    def test_plane_fit_slope_and_vertical_faces(self):
        face = hh.make_face([np.array(ring(0, 0, 10, 4, lambda x, y: 6 + 0.75 * y), dtype=float)])
        self.assertAlmostEqual(face.slope, 0.75)
        self.assertLess(face.misfit, 1e-9)
        np.testing.assert_allclose(face.heights([(3, 0), (9, 4), (5, 2)]), [6, 9, 7.5])
        wall = np.array([(0, 0, 0), (0, 0, 3), (5, 0, 3), (5, 0, 0), (0, 0, 0)], dtype=float)
        self.assertIsNone(hh.make_face([wall]))
        bent = np.array(ring(0, 0, 10, 4, 6), dtype=float)
        bent[1, 2] += 1
        self.assertGreater(hh.make_face([bent]).misfit, hh.PLANAR)

    def test_buildings_need_a_base_and_a_roof_and_known_types(self):
        self.assertEqual(len(model(HOUSE)), 1)
        self.assertEqual(model(('7', '200908', ring(0, 0, 10, 8, 100), [], [])), [])
        shp, dbf = shapefile([(dict(ID_BUD=1, TYP='Komin', AKTUALIZAC='200908'), [ring(0, 0, 1, 1, 5)])])
        with self.assertRaisesRegex(ValueError, 'Unknown feature type'):
            hh.model_buildings(hh.read_polygonz(shp, dbf, (-9, -9, 9, 9)))


class MeasureTests(unittest.TestCase):
    def test_gable_house_on_a_slope(self):
        row, = rows_for({'a': box(0, 0, 10, 8)}, model(HOUSE))
        self.assertEqual(row, dict(
            target_id='a', status='lead', confidence='high', flags='', top_m='8.0', eave_m='5.0', low_m='5.0',
            flat_share='0.00', ground_bpv_m='101.0', ground_low_m='-1.0', ground_high_m='1.0', base_gap_m='0.0',
            roof_cover='1.00', iou='1.00', spill='0.00', buildings='1', shared='1', model_month='200908'))

    def test_eave_ignores_a_small_low_roof_and_details_stay_out_of_the_top(self):
        porch = ring(0, 0, 2, 2, 103)
        main = [ring(2, 0, 10, 8, 107), ring(0, 2, 2, 8, 107)]
        tower = ring(4, 4, 5, 5, 112)
        house = ('7', '200908', ring(0, 0, 10, 8, 100), [porch, *main], [tower])
        row, = rows_for({'a': box(0, 0, 10, 8)}, model(house))
        self.assertEqual((row['top_m'], row['eave_m'], row['low_m'], row['flat_share']), ('6.0', '6.0', '2.0', '1.00'))
        self.assertEqual((row['confidence'], row['flags']), ('high', 'detail_above_roof'))

    def test_slivers_of_a_neighbouring_roof_do_not_raise_the_top(self):
        tall = ('8', '200908', ring(9.7, 0, 20, 8, 100), [ring(9.7, 0, 20, 8, 120)], [])
        row, = rows_for({'a': box(0, 0, 10, 8)}, model(HOUSE, tall))
        self.assertEqual((row['status'], row['top_m'], row['buildings']), ('lead', '8.0', '1'))
        stepped = ('7', '201007', ring(0, 0, 20, 8, 100), [ring(0, 0, 10, 8, 104), ring(10, 0, 20, 8, 107)], [])
        row, = rows_for({'a': box(1.5, 0, 10.3, 8)}, model(stepped))
        self.assertEqual((row['status'], row['top_m'], row['roof_cover']), ('lead', '3.0', '0.97'))

    def test_one_model_building_under_two_outlines(self):
        stepped = ('7', '201007', ring(0, 0, 20, 8, 100), [ring(0, 0, 10, 8, 104), ring(10, 0, 20, 8, 107)], [])
        low, high = rows_for({'a': box(1.5, 0, 8.5, 8), 'b': box(11.5, 0, 18.5, 8)}, model(stepped))
        self.assertEqual((low['top_m'], high['top_m']), ('3.0', '6.0'))
        for row in (low, high):
            self.assertEqual((row['confidence'], row['shared']), ('medium', '2'))
            self.assertEqual(row['flags'], 'shared_model_building|loose_outline|covers_other_outlines')

    def test_top_that_depends_on_half_a_metre_is_held(self):
        stepped = ('7', '201007', ring(0, 0, 20, 8, 100), [ring(0, 0, 10, 8, 104), ring(10, 0, 20, 8, 107)], [])
        row, = rows_for({'a': box(8, 0, 10, 8)}, model(stepped))
        self.assertEqual((row['status'], row['flags']), ('hold', 'moves_with_outline'))

    def test_flat_roof_on_a_steep_slope_moves_with_the_ground(self):
        # Roof at 118 m everywhere, so the absolute top never moves. The median ground on the
        # outline is 108 m. Half a metre north or south it moves by 1 m, and so does the top above it.
        outline = box(0, 0, 10, 8)
        buildings = model(FLAT_118)
        tree = hh.STRtree([b.plan for b in buildings])
        samples, level = hh.ground_samples(outline, steep)
        self.assertEqual(level, 108.0)
        self.assertEqual(hh.ground_samples(hh.translate(outline, 0, hh.SHIFT), steep)[1], 109.0)
        self.assertEqual(hh.drift(outline, 118.0, level, buildings, tree, steep), ['moves_with_outline'])
        level_ground = lambda xy: np.full(len(xy), 100.0)
        self.assertEqual(hh.drift(outline, 118.0, 100.0, buildings, tree, level_ground), [])
        row, = rows_for({'a': outline}, buildings, steep)
        self.assertEqual((row['status'], row['flags'], row['roof_cover']), ('hold', 'moves_with_outline', '1.00'))
        self.assertFalse(any(row.get(column) for column in hh.HEIGHTS))
        row, = rows_for({'a': outline}, buildings, slope)
        self.assertEqual((row['status'], row['top_m'], row['ground_bpv_m']), ('lead', '17.0', '101.0'))

    def test_moved_outline_that_loses_roof_cover_is_held(self):
        row, = rows_for({'a': box(0, 0, 10, 8)}, model(SLIVER))
        self.assertEqual((row['status'], row['flags'], row['roof_cover']), ('hold', 'low_shifted_cover', '1.00'))
        self.assertFalse(any(row.get(column) for column in hh.HEIGHTS))

    def test_shift_with_no_common_area_is_held(self):
        for width in (hh.SHIFT, hh.SHIFT / 2):
            with self.subTest(width=width):
                narrow = ('7', '200908', ring(0, 0, width, 8, 100), [ring(0, 0, width, 8, 108)], [])
                row, = rows_for({'a': box(0, 0, width, 8)}, model(narrow))
                self.assertEqual((row['status'], row['flags']), ('hold', 'low_shifted_cover'))
                self.assertFalse(any(row.get(column) for column in hh.HEIGHTS))

    def test_isolated_touches_stay_out_of_the_roof_extrema(self):
        outline = box(0, 0, 10, 8)
        for plan in (TOUCH_POINT, TOUCH_LINE):
            with self.subTest(len(plan)):
                face = hh.make_face([np.array(outline_ring(plan, lambda x, y: 104 + 0.5 * y), dtype=float)])
                self.assertEqual(face.plan.intersection(outline).geom_type, 'GeometryCollection')
                (piece, _, low, high), = hh.roof_pieces(outline, [face])
                self.assertEqual((piece.geom_type, piece.area), ('Polygon', 30.0))
                self.assertAlmostEqual(low, 104.0)
                self.assertAlmostEqual(high, 105.5)   # 108 at the touch, which is not roof over the outline
        self.assertTrue(hh.polygonal(hh.Point(0, 0).buffer(1).intersection(hh.Point(5, 0))).is_empty)
        self.assertEqual(hh.polygonal(box(0, 0, 2, 2).union(box(3, 0, 4, 1))).area, 5.0)

    def test_two_model_buildings_and_two_months_under_one_outline(self):
        left = ('7', '200908', ring(0, 0, 5, 8, 100), [ring(0, 0, 5, 8, 106)], [])
        right = ('8', '201612', ring(5, 0, 10, 8, 100), [ring(5, 0, 10, 8, 108)], [])
        row, = rows_for({'a': box(0, 0, 10, 8)}, model(left, right))
        self.assertEqual((row['top_m'], row['eave_m'], row['buildings'], row['model_month']),
                         ('7.0', '5.0', '2', '200908|201612'))
        self.assertEqual((row['confidence'], row['flags']), ('medium', 'several_model_buildings|mixed_model_months'))

    def test_holds_leave_every_height_blank(self):
        def twisted(x, y): return 106 + x * y / 20
        cases = {
            'moves_with_outline': (box(0, 0, 10, 8), model(FLAT_118), steep, ()),
            'low_shifted_cover': (box(0, 0, 10, 8), model(SLIVER), slope, ()),
            'no_model_building': (box(50, 50, 60, 58), model(HOUSE), slope, ()),
            'low_roof_cover': (box(0, 0, 10, 13), model(HOUSE), slope, ()),
            'deleted_way': (box(0, 0, 10, 8), model(HOUSE), slope, ('a',)),
            'roof_under_2m': (box(0, 0, 10, 8), model(('7', '200908', ring(0, 0, 10, 8, 100),
                                                        [ring(0, 0, 10, 8, 102.5)], [])), slope, ()),
            'base_far_from_ground': (box(0, 0, 10, 8), model(HOUSE), lambda xy: slope(xy) + 3.5, ()),
            'bent_roof_face': (box(0, 0, 10, 8), model(('7', '200908', ring(0, 0, 10, 8, 100),
                                                         [ring(0, 0, 10, 8, twisted)], [])), slope, ()),
        }
        for flag, (outline, buildings, ground, deleted) in cases.items():
            with self.subTest(flag):
                row, = rows_for({'a': outline}, buildings, ground, deleted)
                self.assertEqual((row['status'], row['confidence'], row['flags']), ('hold', '', flag))
                self.assertFalse(any(row.get(column) for column in hh.HEIGHTS))

    def test_ground_outside_the_survey_is_an_error(self):
        def nowhere(xy):
            hh.check(False, 'Ground sample outside the lidar TIN')
        with self.assertRaisesRegex(ValueError, 'outside the lidar TIN'):
            rows_for({'a': box(0, 0, 10, 8)}, model(HOUSE), nowhere)

    def test_alignment_reports_and_limits_the_offset(self):
        buildings = model(*[(str(i), '200908', ring(20 * i + 0.1, 0, 20 * i + 10.1, 8, 100),
                             [ring(20 * i + 0.1, 0, 20 * i + 10.1, 8, 105)], []) for i in range(4)])
        tree = hh.STRtree([b.plan for b in buildings])
        outlines = [box(20 * i, 0, 20 * i + 10, 8) for i in range(4)]
        east, north, pairs = hh.alignment(outlines, buildings, tree)
        self.assertEqual((round(east, 6), round(north, 6), pairs), (0.1, 0.0, 4))
        with self.assertRaisesRegex(ValueError, 'misaligned'):
            hh.alignment([box(20 * i - 1, 0, 20 * i + 9, 8) for i in range(4)], buildings, tree)


class InputTests(unittest.TestCase):
    def test_archive_and_member_hashes(self):
        with tempfile.TemporaryDirectory() as temp:
            archive = Path(temp) / 'sheet.zip'
            with zipfile.ZipFile(archive, 'w') as bundle:
                bundle.writestr('a.shp', b'shape')
                bundle.writestr('a.dbf', b'table')
            good = {'sheet.zip': hashlib.sha256(archive.read_bytes()).hexdigest(),
                    'a.shp': hashlib.sha256(b'shape').hexdigest(), 'a.dbf': hashlib.sha256(b'table').hexdigest()}
            self.assertEqual(hh.checked_members(archive, ('a.shp', 'a.dbf'), good), [b'shape', b'table'])
            for name in good:
                with self.assertRaisesRegex(ValueError, name):
                    hh.checked_members(archive, ('a.shp', 'a.dbf'), {**good, name: '0' * 64})
            with self.assertRaisesRegex(ValueError, 'No recorded hash'):
                hh.checked_members(archive, ('a.shp',), {'a.shp': good['a.shp']})
            self.assertEqual(sorted(p.name for p in Path(temp).iterdir()), ['sheet.zip'])

    def test_recorded_hashes_cover_every_input(self):
        names = set(hh.manifest())
        self.assertEqual(names, {hh.MODEL_ZIP, hh.MODEL_STEM + '.shp', hh.MODEL_STEM + '.dbf',
                                 hh.GROUND_ZIP, hh.GROUND_LAZ})
        self.assertTrue(all(len(digest) == 64 for digest in hh.manifest().values()))

    def test_game_metres_reach_the_czech_grid_through_the_project_frame(self):
        spec = importlib.util.spec_from_file_location('projection', TOOLS / 'Smichov/data/projection.py')
        projection = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(projection)
        for lon, lat in [(14.403841, 50.072006), (14.404879, 50.055189), (14.3990, 50.0560)]:
            east, north = projection.xz(lon, lat)
            np.testing.assert_allclose(hh.to_czech([east, north])[0], hh.CZECH.transform(lon, lat), atol=0.002)
        x, y = hh.CZECH.transform(14.404879, 50.055189)
        self.assertTrue(hh.SHEET[0] < x < hh.SHEET[2] and hh.SHEET[1] < y < hh.SHEET[3])

    def test_lidar_ground_is_a_linear_surface_inside_the_points(self):
        if not (importlib.util.find_spec('laspy') and importlib.util.find_spec('scipy')):
            self.skipTest('laspy and SciPy are only needed with the real tile')
        import laspy
        cloud = laspy.create(point_format=6, file_version='1.4')
        cloud.header.scales = [0.01, 0.01, 0.01]
        grid = np.array([(x, y) for x in range(0, 50, 5) for y in range(0, 50, 5)], dtype=float)
        cloud.x, cloud.y, cloud.z = grid[:, 0], grid[:, 1], slope(grid)
        buffer = io.BytesIO()
        cloud.write(buffer)
        ground, count = hh.lidar_ground(buffer.getvalue(), (0, 0, 30, 30))
        self.assertEqual(count, 49)
        np.testing.assert_allclose(ground([(7.5, 10), (20, 22)]), [102.5, 105.5])
        with self.assertRaisesRegex(ValueError, 'outside the lidar TIN'):
            ground([(40, 40)])


class WriterTests(unittest.TestCase):
    def test_written_table_round_trips_with_its_credit(self):
        rows = rows_for({'a': box(0, 0, 10, 8), 'b': box(50, 50, 60, 58)}, model(HOUSE))
        text = hh.table_text(rows)
        self.assertTrue(text.startswith('# Building heights adapted from IPR Praha • Budovy 3D • '
                                        'data base © IPR Praha • CC BY 4.0. IPR Prague data source.'))
        self.assertEqual(hh.differences(hh.read_table(text), rows), [])
        self.assertEqual(hh.read_table(text)[1]['top_m'], '')

    def test_check_rejects_lost_credits_and_misaligned_rows(self):
        rows = rows_for({'a': box(0, 0, 10, 8)}, model(HOUSE))
        text = hh.table_text(rows)
        self.assertIn('clipping outlines © OpenStreetMap contributors', text)
        self.assertIn('Datový podklad © IPR Praha', text)
        with self.assertRaisesRegex(ValueError, 'credits'):
            hh.read_table(text.replace('ODbL 1.0', ''))
        with self.assertRaisesRegex(ValueError, 'columns'):
            hh.read_table(text.replace('top_m,eave_m', 'top_m,top_m'))
        for bad in (text.rstrip() + ',extra', text.rstrip().rsplit(',', 1)[0]):
            with self.assertRaisesRegex(ValueError, 'number of fields'):
                hh.read_table(bad)

    def test_differences_allow_one_last_digit_only(self):
        old = [dict(target_id='a', status='lead', top_m='8.0', iou='0.90', flags='')]
        self.assertEqual(hh.differences(old, [dict(old[0], top_m='8.1', iou='0.91')]), [])
        self.assertEqual(len(hh.differences(old, [dict(old[0], top_m='8.2')])), 1)
        self.assertEqual(len(hh.differences(old, [dict(old[0], status='hold', top_m='')])), 2)
        with self.assertRaises(ValueError):
            hh.differences(old, [])

    def test_differences_need_exact_model_building_counts(self):
        old = [dict(target_id='a', status='lead', top_m='8.0', roof_cover='0.95', buildings='1', shared='2')]
        self.assertEqual(hh.differences(old, [dict(old[0], top_m='7.9', roof_cover='0.96')]), [])
        for column, value in (('buildings', '2'), ('buildings', '0'), ('shared', '1'), ('shared', '3')):
            with self.subTest(column=column, value=value):
                self.assertEqual(hh.differences(old, [dict(old[0], **{column: value})]),
                                 [f'a {column}: {old[0][column]!r} became {value!r}'])
        self.assertEqual(hh.MEASURED, hh.COLUMNS[4:15])
        self.assertNotIn('buildings', hh.MEASURED)
        self.assertNotIn('shared', hh.MEASURED)


class SyntheticSceneTests(unittest.TestCase):
    """A reduced example of the whole path: hash-checked archives, the shapefile reader, the
    lidar TIN and the table check, over four small synthetic houses. Built in a temporary folder."""

    def test_scene_from_archives(self):
        if not (importlib.util.find_spec('laspy') and importlib.util.find_spec('scipy')):
            self.skipTest('laspy and SciPy are only needed with the real tile')
        import laspy

        def ground_z(x, y):   # steep west of x = 50, gentle east of it
            return np.where(x < 50, 100 + 2 * y, 100 + 0.25 * y)

        def east(rings, dx):
            return [[(x + dx, y, z) for x, y, z in r] for r in rings]

        flat = ('1', '200908', ring(0, 0, 10, 8, lambda x, y: ground_z(x, y)), [ring(0, 0, 10, 8, 118)], [])
        house = ('2', '200908', *east([HOUSE[2]], 100), east(HOUSE[3], 100), [])
        sliver = ('3', '200908', *east([SLIVER[2]], 200), east(SLIVER[3], 200), [])
        touch = ('4', '201007', ring(300, 0, 310, 8, 100),
                 [ring(300, 3, 310, 8, 106),
                  outline_ring([(x + 300, y) for x, y in TOUCH_POINT], lambda x, y: 105 + 0.17 * y)], [])
        shp, dbf = shapefile([record for group in (flat, house, sliver, touch) for record in
                              [(dict(ID_BUD=group[0], AKTUALIZAC=group[1], TYP='Zakladova deska'), [group[2]])]
                              + [(dict(ID_BUD=group[0], AKTUALIZAC=group[1], TYP='Strecha'), [r]) for r in group[3]]])
        grid = np.array([(x, y) for x in range(-20, 361, 4) for y in range(-20, 31, 4)], dtype=float)
        cloud = laspy.create(point_format=6, file_version='1.4')
        cloud.header.scales = [0.001, 0.001, 0.001]
        cloud.x, cloud.y, cloud.z = grid[:, 0], grid[:, 1], ground_z(grid[:, 0], grid[:, 1])
        las = io.BytesIO()
        cloud.write(las)
        outlines = {'flat': box(0, 0, 10, 8), 'house': box(100, 0, 110, 8),
                    'sliver': box(200, 0, 210, 8), 'touch': box(300, 0, 310, 8)}
        with tempfile.TemporaryDirectory() as temp:
            model_zip, ground_zip = Path(temp) / 'model.zip', Path(temp) / 'ground.zip'
            with zipfile.ZipFile(model_zip, 'w') as bundle:
                bundle.writestr('m.shp', shp)
                bundle.writestr('m.dbf', dbf)
            with zipfile.ZipFile(ground_zip, 'w') as bundle:
                bundle.writestr('g.las', las.getvalue())
            digest = lambda raw: hashlib.sha256(raw).hexdigest()
            expected = {'model.zip': digest(model_zip.read_bytes()), 'ground.zip': digest(ground_zip.read_bytes()),
                        'm.shp': digest(shp), 'm.dbf': digest(dbf), 'g.las': digest(las.getvalue())}
            buildings = hh.model_buildings(hh.read_polygonz(*hh.checked_members(model_zip, ('m.shp', 'm.dbf'), expected),
                                                            (-50, -50, 400, 50)))
            ground, count = hh.lidar_ground(*hh.checked_members(ground_zip, ('g.las',), expected), (-50, -50, 400, 50))
        self.assertEqual((len(buildings), count), (4, len(grid)))
        rows = hh.survey_rows(list(outlines), dict.fromkeys(outlines, True), outlines, buildings, ground)
        got = {row['target_id']: row for row in rows}
        self.assertEqual((got['flat']['status'], got['flat']['flags']), ('hold', 'moves_with_outline'))
        self.assertEqual((got['sliver']['status'], got['sliver']['flags']), ('hold', 'low_shifted_cover'))
        self.assertEqual((got['house']['status'], got['house']['top_m'], got['house']['ground_bpv_m']),
                         ('lead', '8.0', '101.0'))
        # The touching face reaches 106.36 m at the corner (310, 8). Over the outline it stays below
        # the flat roof at 106 m, so the top is 106 m less the 101 m median ground.
        self.assertEqual((got['touch']['status'], got['touch']['top_m'], got['touch']['buildings']),
                         ('lead', '5.0', '1'))
        table = hh.read_table(hh.table_text(rows))
        self.assertEqual(hh.differences(table, rows), [])
        table[2]['shared'] = '2'
        self.assertEqual(hh.differences(table, rows), ["sliver shared: '2' became '1'"])


@unittest.skipUnless((HERE / 'heights.csv').exists(), 'heights.csv is not in this checkout')
class TableTests(unittest.TestCase):
    def setUp(self):
        self.text = (HERE / 'heights.csv').read_text(encoding='utf-8')
        self.rows = hh.read_table(self.text)

    def test_committed_table_lists_the_survey_targets_once_in_order(self):
        with (TOOLS / 'Survey/targets.csv').open(encoding='utf-8', newline='') as source:
            targets = [row['id'] for row in csv.DictReader(source)]
        self.assertEqual([row['target_id'] for row in self.rows], targets)
        self.assertEqual(len(set(targets)), 104)
        self.assertEqual(tuple(self.rows[0]), hh.COLUMNS)
        self.assertEqual(self.text.splitlines()[:len(hh.HEADER)], list(hh.HEADER))

    def test_committed_holds_are_blank_and_leads_are_complete(self):
        with (TOOLS / 'Survey/Evidence/building-evidence.csv').open(encoding='utf-8', newline='') as source:
            deleted = {row['target_id'] for row in csv.DictReader(source) if row['status'] != 'alive'}
        for row in self.rows:
            with self.subTest(row['target_id']):
                if row['status'] == 'hold':
                    self.assertTrue(row['flags'])
                    self.assertFalse(row['confidence'] or any(row[c] for c in hh.HEIGHTS) or row['model_month'])
                    self.assertEqual(row['flags'] == 'deleted_way', row['target_id'] in deleted)
                else:
                    self.assertEqual(row['status'], 'lead')
                    self.assertIn(row['confidence'], ('high', 'medium'))
                    top, eave, low = (float(row[c]) for c in ('top_m', 'eave_m', 'low_m'))
                    self.assertTrue(hh.LOWEST <= top <= 120 and low <= eave <= top)
                    self.assertGreaterEqual(float(row['roof_cover']), hh.COVER)
                    self.assertLessEqual(abs(float(row['base_gap_m'])), hh.BASE)
                    self.assertRegex(row['model_month'], r'^\d{6}(\|\d{6})*$')

    def test_committed_cells_hold_only_ids_known_words_and_numbers(self):
        for row in self.rows:
            with self.subTest(row['target_id']):
                self.assertRegex(row['target_id'], r'^[1-9][0-9]{13}$')
                allowed = hh.HOLDS if row['status'] == 'hold' else hh.NOTES
                self.assertTrue(set(filter(None, row['flags'].split('|'))) <= set(allowed))
                for column in hh.MEASURED:
                    self.assertRegex(row[column], r'^(-?[0-9]+(\.[0-9]+)?)?$')
                for column in ('buildings', 'shared'):
                    self.assertRegex(row[column], r'^([0-9]+)?$')


if __name__ == '__main__':
    unittest.main()
