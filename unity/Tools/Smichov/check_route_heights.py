"""Offline checks of the Smíchov road profile, wheel triangles and rendered seams."""
import csv
import gzip
import hashlib
import json
import struct
import sys
import unittest

import numpy as np
import shapely as sh

import grading as gr
import route_heights as model
from geometry import HERE, RES, samples, table

# Preserve the reviewed horizontal street geometry and obstacle layout. A
# deliberate map change requires reviewing and refreshing these two digests.
# Na Knížecí and the south bend of Na Konvářce add 6,402 m² of asphalt.
# Sixteen old shelter walls give way to 144 station and hillside fixtures.
# Three links at Ženské domovy add 5.07 m² of pavement, all roads unchanged.
# At Anděl, 16 recessed edges and 48 post strips replace eight frontage edges.
# Two villa paths and a garage apron add about 5.17 m² on Na Konvářce.
# E2 reroutes a short pavement stub. Roads stay fixed. Ten public-edge boxes
# and 74 garden edges protect the new structures in both neighbourhoods.
# The Radlická service apron gains 63.23 m² of pavement. Four machines,
# the missing lamp and three bus station trees have matching contacts.
# At the south gate, share the apron vertices with both kerbs. The new
# asphalt adds about 529 m² and six parked cars are the only new boxes.
# Inside way 50215454 on Pod Děvínem, 21.37 m² switch from verge and
# pavement to asphalt. The existing carriageway triangles remain unchanged.
# At Ženské domovy, 31.69 m² of verge become setts at the same grade.
# Four mapped kerb openings split only the original sidewalk triangles.
# Two tiles carry the Franty Kocourka to Pod Kesnerkou connector.
PLAN_SHA = 'fed48f207c4340ad30ff6988e45b3aca38e952e410cfb79ce12477e95de1a69b'
# South of Pod Děvínem 38 stone and garden boxes share the camera tops.
# Two tree trunks join the eastern gardens. Every former contact and
# ground triangle is retained.
# The Pod Děvínem garage replaces one wall with two piers. Nový Smíchov
# replaces two facade boxes with four jamb and glazing contacts.
# Four recycling contacts follow the 12,922-row prefix through the six Anděl posts.
PRE_RECYCLING_WALLS_SHA = '02753ec5e19ac13e47654ae56c52cc5896ebea62d53fb66d97dce410837bee1d'
# The four Na Konvářce hatchbacks follow those contacts in fleet order.
PRE_HILL_PARKING_WALLS_SHA = 'ac475bf21c1679cfdd825dde38f4eabb97005445c376b8ff0c94f96aa328b05c'
# The Na Konvářce porch adds one retaining cheek after the existing rows.
PRE_PORCH_WALLS_SHA = '881ead1e38ac325d9726ecaa42b1d28315bcc73f94b037a9819539ba6f8430ee'
# The bend adds two low retaining walls after the porch contact.
PRE_CONNECTOR_WALLS_SHA = 'c761a14ee25d7b82cfdb8a9ccd0ab78bca0ef0e7f5d43ead61067dfbe6a71208'
# Keep the two masonry runs before the nine estimated lamps and one stop bin.
PRE_LINK_FURNITURE_SHA = 'a4e6fd3d7374e51f35f8724635b26c069cfa2a7606c06d11b95476d3ebd767da'
# The five wall lengths, three piers and open leaf follow all 12,965 earlier rows.
PRE_GATE_WALLS_SHA = 'eb56620c356092d18c073c7950c5252aeb28edbab1f4a0452c6e58c14bcd7024'
# The 52 hill furniture boxes (lamps, signs, bins, bells, stops) follow the gates.
PRE_HILL_FURNITURE_SHA = '6d1a61c2e74c2660be1597a3b894a5d3d9fb88ab651db9af0ff69a4f05a0dc49'
# The 80 hill planting trunks follow the furniture and end the stream.
PRE_HILL_PLANTING_SHA = 'd664eade92d3118f60ddf7ef8252ccd4e7884a6719c6f1fedbbfd4086e8fc70c'
# Seven surveyed parked cars on Pod Závěrkou follow the planting. Regenerating the trees against the city lamps
# (#412) and the edge houses (EdgeHouses/) leaves 74 hill planting trunks instead of 80, so this prefix is
# 13,100 rows (it was 13,106 with hash 3daf28e3b649d982662d2e468f16ffc5a14b09c10e5bb130b24c75b0fa050217).
PRE_SURVEY_PARKING_SHA = '1a9c2f35339145a392773798c0ae6facf5ca9586523746088193f9f1c104d770'
# The whole stream. The rows after the surveyed cars are the late fixture rows (corner-shop lockers, city
# lamps) and then the edge-house walls.
WALLS_SHA = 'e63237b9e2d9980504a7be51543444dcadfaa52b87a67aee906a24fdb0632703'


def rms(values):
    return np.sqrt(np.mean(values**2))


class ProfileTest(unittest.TestCase):
    def test_only_height_changes(self):
        nodes, s, data = model.inputs()
        y = model.fit(s, *data[:, :2].T, model.END_HEIGHT)
        self.assertEqual((y[0], y[-1]), (0, model.END_HEIGHT))
        self.assertLess(np.abs(np.diff(y)/np.diff(s)).max(), .097)
        self.assertEqual(model.encode(nodes, y), model.ROUTE.read_bytes().replace(b'\r\n', b'\n'))
        for raw, node in zip(table('route.csv'), nodes, strict=True):
            self.assertEqual(dict(raw, y=node['y']), node)

    def test_linear_grade_and_irregular_knots(self):
        s = np.array([0., 3., 66., 70., 140.])
        t = np.arange(0, 140, 4)
        np.testing.assert_array_equal(model.fit(s, t, .05*t, 7.), np.round(.05*s, 3))

    def test_no_steps_gaps_or_misalignment(self):
        nodes, s, data = model.inputs()
        radar = np.array([float(row['y']) for row in nodes])
        for row, col, value in [(10, 0, 36), (123, 1, np.nan), (0, 1, .1),
                                (200, 1, 90), (0, 2, 4.), (400, 3, 6.)]:
            bad = data.copy()
            bad[row, col] = value
            with self.subTest(row=row, col=col), self.assertRaises(ValueError):
                model.check_samples(bad, s, radar)
        with self.assertRaises(ValueError):
            model.check_samples(data[:-1], s, radar)
        segments = table('segments.csv')
        for key, value in [('bridge', 'True'), ('tunnel', 'True'), ('bridge', ''),
                           ('end_m', '0'), ('osm_way_id', '42')]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                model.check_alignment(nodes, [dict(segments[0], **{key: value}), *segments[1:]])


class MeshTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ground = gr.read_ground()
        cls.s, cls.x, cls.y, cls.z = samples().T

    def line(self, distance):
        return np.column_stack([np.interp(distance, self.s, v) for v in (self.x, self.z)])

    def paved_height(self, points):
        g = self.ground
        face, weights = gr.locate(g, points)
        self.assertTrue(np.all(g.kind[face] < 2), 'A wheel or crossing left the paved road')
        return (weights*g.built[face]).sum(axis=1)

    def test_no_horizontal_drift_or_render_gap(self):
        g = self.ground
        names = ('asphalt', 'stone', 'sidewalk', 'grass', 'gravel')
        rendered, footways = [], {}
        with gzip.open(RES / 'Street.bytes', 'rb') as stream:
            magic, length = struct.unpack('<4sI', stream.read(8))
            self.assertEqual(magic, b'PD01')
            for item in json.loads(stream.read(length))['batches']:
                count = item['nv']
                points = np.frombuffer(stream.read(count*12), '<f4').reshape(-1, 3)
                stream.read((12+8*item['hasUV']+4*item['hasColor'])*count)
                indices = np.frombuffer(stream.read(item['ni']*4), '<u4').reshape(-1, 3)
                name = item['name']
                if name.startswith('hill footway '):
                    footways[name.split(' ', 2)[2]] = points[indices]
                elif name.split()[0] in names:
                    rendered.append((name, points[indices]))
        digest = hashlib.sha256()
        first = 0
        with gzip.open(RES / 'Ground.bytes', 'rb') as stream:
            magic, groups, count = struct.unpack('<4sII', stream.read(12))
            self.assertEqual(magic, b'PG01')
            self.assertEqual(groups, len(rendered))
            for name, draw in rendered:
                header = stream.read(5)
                kind, faces = struct.unpack('<BI', header)
                self.assertEqual(kind, names.index(name.split()[0]))
                contact = np.frombuffer(stream.read(36*faces), '<f4').reshape(-1, 3, 3)
                # The hill footway texture partitions the original sidewalk faces.
                hill = footways.pop(name.removeprefix('sidewalk '), None) if kind == 2 else None
                if hill is None:
                    np.testing.assert_array_equal(draw, contact)
                else:
                    triangles = np.concatenate((draw, hill))
                    self.assertEqual(triangles.shape, contact.shape)
                    key = np.dtype('V36')
                    drawn = np.ascontiguousarray(triangles).reshape(-1, 9).view(key).ravel()
                    wheels = np.ascontiguousarray(contact).reshape(-1, 9).view(key).ravel()
                    np.testing.assert_array_equal(np.sort(drawn), np.sort(wheels))
                digest.update(header)
                digest.update(contact[:, :, [0, 2]].tobytes())
                first += faces
            obstacles = stream.read()
        self.assertFalse(footways)
        self.assertEqual(first, len(g.kind))
        self.assertEqual(digest.hexdigest(), PLAN_SHA)
        self.assertEqual(len(obstacles), count*20)
        self.assertEqual(hashlib.sha256(obstacles[:12922*20]).hexdigest(), PRE_RECYCLING_WALLS_SHA)
        self.assertEqual(hashlib.sha256(obstacles[:12926*20]).hexdigest(), PRE_HILL_PARKING_WALLS_SHA)
        self.assertEqual(hashlib.sha256(obstacles[:12930*20]).hexdigest(), PRE_PORCH_WALLS_SHA)
        self.assertEqual(hashlib.sha256(obstacles[:12931*20]).hexdigest(), PRE_CONNECTOR_WALLS_SHA)
        self.assertEqual(hashlib.sha256(obstacles[:12955*20]).hexdigest(), PRE_LINK_FURNITURE_SHA)
        self.assertEqual(hashlib.sha256(obstacles[:12965*20]).hexdigest(), PRE_GATE_WALLS_SHA)
        self.assertEqual(hashlib.sha256(obstacles[:12974*20]).hexdigest(), PRE_HILL_FURNITURE_SHA)
        self.assertEqual(hashlib.sha256(obstacles[:13026*20]).hexdigest(), PRE_HILL_PLANTING_SHA)
        self.assertEqual(hashlib.sha256(obstacles[:13100*20]).hexdigest(), PRE_SURVEY_PARKING_SHA)
        self.assertEqual(hashlib.sha256(obstacles).hexdigest(), WALLS_SHA)
        # A shop recess changes both the car contact and the camera ceiling.
        # Catch stale generated data even if the old pair of files still agree.
        from street import obstacles as generate_walls
        overhead = []
        self.assertEqual(generate_walls(overhead).tobytes(), obstacles, 'Rebuild Ground.bytes')
        self.assertGreater(len(overhead), 0)
        with (RES / 'Overhangs.csv').open(encoding='utf-8-sig', newline='') as f:
            rows = csv.reader(f)
            self.assertEqual(next(rows), ['x', 'z', 'halfWidth', 'halfLength', 'yaw', 'ceiling'])
            self.assertEqual(list(rows), [[f'{v:.6f}' for v in row] for row in overhead],
                             'Rebuild Overhangs.csv from the same frontage as Ground.bytes')
        print(f'{first} street triangles match the wheel mesh, {count} obstacles match the reviewed layout')

    def test_shared_edges_and_curbs(self):
        g = self.ground
        # Unique XZ vertices make an undirected key for each shared edge.
        a, b = g.faces, np.roll(g.faces, -1, axis=1)
        key = np.minimum(a, b)*len(g.vertices)+np.maximum(a, b)
        _, counts = np.unique(key, return_counts=True)
        order = np.argsort(key.ravel(), kind='stable')
        starts = (np.cumsum(counts)-counts)[counts == 2]
        i, j = order[starts], order[starts+1]
        np.testing.assert_array_equal(a.ravel()[i], b.ravel()[j])
        road = np.repeat(g.curb[:, 0] == 0, 3)
        paved = road[i] & road[j]
        curb = road[i] ^ road[j]
        step = np.abs(g.built.ravel()[i]-np.roll(g.built, -1, axis=1).ravel()[j])
        self.assertEqual(step[paved].max(), 0)
        np.testing.assert_allclose(step[curb], gr.CURB, atol=1e-5)
        print(f'{paved.sum()} shared road edges meet, {curb.sum()} curb edges keep the 14 cm step')

    def test_crossings_and_static_landmark(self):
        line = sh.LineString(np.column_stack((self.x, self.z)))
        features = gr.layer('roads')['features']
        strips = [sh.LineString(row['xz']) for row in features]
        parts, index = sh.get_parts(sh.intersection(line, strips), return_index=True)
        points = sh.get_type_id(parts) == 0
        height = self.paved_height(sh.get_coordinates(parts[points]))
        station = sh.line_locate_point(line, parts[points])
        gap = np.abs(height-np.interp(station, self.s, self.y))
        self.assertLess(gap.max(), .15)
        tunnels = sum(features[i]['tunnel'] for i in index[points])
        print(f'{len(height)} map intersections including {tunnels} tunnel crossings, '
              f'max gap from route {gap.max():.3f} m')
        # Andel.bytes has a fixed apron at a 0.3% southward grade.
        blocks = [gr.polygon(site) for site in gr.layer('buildings')
                  if site['id'] in ('35184402725535', '35184402725536')]
        self.assertEqual(len(blocks), 2)
        rim = sh.get_coordinates(sh.segmentize(sh.union_all(blocks).boundary, .25))
        g = self.ground
        faces, weights = gr.locate(g, rim)
        terrain = (g.built[faces]*weights).sum(axis=1)-g.curb[faces, 0]
        err = np.abs(terrain+.003*rim[:, 1]).max()
        self.assertLess(err, .01)
        print(f'Zlatý Anděl perimeter, max apron error {err*1000:.1f} mm')

    def test_terrain_fit_and_wheels(self):
        _, _, data = model.inputs()
        t, dmr = data[:, :2].T
        residual = self.paved_height(self.line(t))-dmr
        grade_error = rms((residual[5:]-residual[:-5])/20)
        self.assertLess(rms(residual), .15)
        self.assertLess(np.abs(residual).max(), .75)
        self.assertLess(grade_error, .01)
        hill = (t >= 1800) & (t <= 2400)
        print(f'Terrain RMS {rms(residual):.3f} m, 1800–2400 m RMS {rms(residual[hill]):.3f} m, '
              f'20 m grade RMS {100*grade_error:.2f} percentage points')
        r = np.r_[np.arange(0, self.s[-1], .25), self.s[-1]]
        centre = self.line(r)
        height = self.paved_height(centre)
        gap = np.abs(height-np.interp(r, self.s, self.y))
        rise = height[-1]-height[0]
        self.assertLess(gap.max(), .15)
        self.assertAlmostEqual(rise, model.END_HEIGHT, delta=.05)
        print(f'Contact rise {rise:.3f} m, max gap {gap.max():.3f} m at {r[gap.argmax()]:.1f} m')
        tangent = self.line(r+gr.AXLE)-self.line(r-gr.AXLE)
        tangent /= np.linalg.norm(tangent, axis=1)[:, None]
        right = tangent[:, ::-1]*[1, -1]
        for offset in (-1.45, 0., 1.45):
            wheels = (centre[:, None, :] + gr.TYRES[:4, :1]*tangent[:, None, :]
                      + (gr.TYRES[:4, 1:]+offset)*right[:, None, :])
            values = self.paved_height(wheels).reshape(-1, 4)
            bank, grade, twist = np.max(np.abs(gr.attitude(values.T)), axis=1)
            self.assertLessEqual(bank, .13)
            self.assertLessEqual(grade, .18)
            self.assertLessEqual(twist, .03)
            print(f'{offset:+.2f} m, bank {bank:.2%}, grade {grade:.2%}, twist {twist*1000:.1f} mm')

    def test_walking_clearance(self):
        sys.path.insert(0, str(HERE.parent))
        from Crowd.routes import seated, surroundings
        _, _, clear = surroundings()
        with (RES.parent / 'Crowd/Promenades.csv').open(encoding='utf-8', newline='') as f:
            paths = list(csv.DictReader(f))
        spans, seats = [], []
        for row in paths:
            if row['role'] == '4':
                seats.append([float(v) for v in row.values()])
                continue
            a, b = [(float(row['x'+n]), float(row['z'+n])) for n in '01']
            span = sh.Point(a) if a == b else sh.LineString([a, b])
            self.assertTrue(clear.covers(span), row)
            spans.append(span)
        # A seated hip should intersect exactly the bench. Re-sample the
        # slat height, leg clearance and pavement under the shoes instead.
        anchors = []
        seated(anchors, spans)
        np.testing.assert_allclose(seats, anchors, rtol=0, atol=.000051)
        print(f'{len(paths)-len(seats)} clear pedestrian paths, {len(seats)} verified seats')


if __name__ == '__main__':
    unittest.main()
