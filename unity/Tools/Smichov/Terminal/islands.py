"""Na Knížecí islands and single-track contact wire.

© OpenStreetMap contributors, ODbL 1.0. terminal.json via Protomaps gives
the platform outlines, three stop points and rail alignment. The local
OverheadEvidence extract has shelter, bench and lit on both 152460891
and 152460911, bin on the northern one only, tactile_paving=no on both.
Ways 915030864 and 914998601 confirm contact line on the western approach.
Its continuation, hardware, shelter sizes, positions and finishes are estimates.
"""
import math
import numpy as np
import shapely as sh

from fixtures import ALLOY, GLASS, INK, PALE, RED, STEEL, TIMBER, ZINC, Scene, rectangle
from geometry import elevation
from surfaces import layer, polygon
from Terminal.shelters import Signs, Station


class IslandSigns(Signs):
    # Crop just the tram pictogram from FixtureSigns, and just the place
    # name (no service number) from Transit/Boards. See Tram/bake.py.
    regions = dict(Signs.regions,
                   tram=(1348.5/2048, 1-245.5/2048, 1619.5/2048, 1-12.5/2048),
                   name=(304/1024, 1-187/512, 956/1024, 1-12/512))


class Islands(Station):
    def at(self, point, yaw):
        self.yaw = yaw
        self.origin(point[0], 0, point[1], yaw, 0)
        return self.base(0, 0)

    def plaque(self, y, z, width):
        # Keep the second sheet in its own label batch.
        self.box(0, y, z, width, width*.268, .12, INK)
        self.section = 1
        for sign in (-1, 1):
            self.face([(x*sign*width, y+v*width, z+sign*.063) for x,v in
                       [(-.49,-.13),(.49,-.13),(.49,.13),(-.49,.13)]], 'ffffff', label='name')
        self.section = 0

    def stop(self, point, yaw, tram):
        self.y = self.at(point, yaw)
        self.block(0, 0, .42, .18)
        self.post(2.56, .055, RED)
        self.tube((0,.73,0), (0,.93,0), .057, PALE, 8)
        self.sign(0, 1.40, 0, .396, .674, .107, 'schedule', STEEL)
        self.box(0, 1.75, 0, .42, .037, .14, ALLOY)
        self.sign(0, 2.73, 0, .72, .62, .12, 'tram' if tram else 'bus', RED)
        self.plaque(2.323, 0, .72)
        self.box(0, 3.05, 0, .745, .04, .16, '90272a')

    def shelter(self, point, yaw, bays):
        """Cantilevered canopy. Local +Z faces the boarding side."""
        y = self.at(point, yaw)
        span = 1.8*bays
        x0 = -span/2
        top = y+2.64
        self.block(0, 0, span+.16, .18)
        for i in range(bays+1):
            x = x0+1.8*i
            foot = self.base(x, 0)
            self.box(x, (top+foot)/2, 0, .089, top-foot+.09, .09, STEEL)
            self.box(x, foot+.065, 0, .16, .25, .16, ALLOY)
            self.box(x, top-.052, .65, .092, .124, 1.82, STEEL)
            self.tube((x,top-.58,0), (x,top-.082,1.14), .034, ALLOY)
        # Glazed roof, rolled edges, red header and a recessed light.
        self.face([(x,top,z) for x,z in [(x0,-.22),(x0,1.55),(-x0,1.55),(-x0,-.22)]],
                  '93b1b8c5', 'glass')
        for z in (-.22, 1.55):
            self.box(0, top-.06, z, span+.24, .20, .09, STEEL)
            self.box(0, top+.04, z, span+.27, .046, .12, ZINC)
            self.box(0, top-.116, z, span+.26, .045, .103, RED)
        self.box(0, top-.122, .66, span, .07, .16, INK)
        self.box(0, top-.166, .66, span-.12, .023, .11, 'ffeecb', 'unlit')
        self.plaque(top-.161, 1.68, 1.54)
        self.box(0, top-.06, 1.596, 1.56, .225, .075, INK)
        self.face([(x,y+h,0) for x,h in [(x0,.24),(-x0,.24),(-x0,2.4),(x0,2.4)]],
                  GLASS, 'glass')
        for h in (.24, 1.18, 1.30, 2.4):
            self.box(0, y+h, 0, span, .035, .043, PALE if 1<h<2 else ALLOY)
        self.sign(x0+.9, y+1.32, 0, 1.02, 1.64, .102, 'poster', INK)
        # Brackets are fixed to the uprights. Keep the standing bay open.
        self.block(.90, .32, span-1.73, .45)
        for i in range(1, bays+1):
            x = x0+1.8*i
            self.box(x, y+.397, .24, .067, .078, .52, STEEL)
            self.tube((x,y+.22,0), (x,y+.39,.40), .027, STEEL)
            self.box(x, y+.65, .074, .059, .45, .083, STEEL)
            if i < bays:
                for j in range(4):
                    self.box(x+.9, y+.46, .164+.104*j, 1.78, .063, .092, TIMBER[j])
                for j in range(2):
                    self.box(x+.9, y+.64+.132*j, .13, 1.78, .103, .049, TIMBER[2-j])

    def mast(self, contact, axis, offset):
        """Single-sided bracket ending at a porcelain dropper."""
        point = contact[[0,2]] + offset*axis[::-1]*[1,-1]
        y = self.at(point, math.degrees(math.atan2(-axis[1], axis[0])))
        top = contact[1]+.52
        self.block(0, 0, .30, .30)
        self.tube((0,y-.09,0), (0,top+1,0), .113, '495656', 9, end=.078, caps=True)
        for lo, hi, r, color in [(-.12,.76,.134,STEEL), (.75,.82,.145,ALLOY),
                                 (1.19,1.31,.119,PALE), (1.32,1.36,.119,RED)]:
            self.tube((0,y+lo,0), (0,y+hi,0), r, color, 9, caps=True)
        self.tube((0,top,0), (0,top,offset+.16), .05, STEEL, 7, caps=True)
        self.tube((0,top+.87,0), (0,top,offset-.25), .019, INK, 5)
        self.tube((0,top,offset), (0,contact[1],offset), .014, INK, 5)
        for h in (.12,.19,.26):
            self.tube((0,top-h,offset), (0,top-h+.049,offset), .062, PALE, 6, caps=True)


def overhead(scene, track, axis):
    # As in fixtures.Placement.tram_wires, run east to west. Continue through
    # the exact end ring on the clipped piece without duplicating that wire.
    end = track[-1].tolist()
    prior, = [f for f in layer('tram')['features'] if f['xz'][0] == end]
    line = sh.LineString(track)
    # Fit the first two brackets over the south island, the third over its
    # east end, then stay on the narrow pavement south of the curve.
    anchors = [track[3]+axis*d for d in (9, 37, 63)] + [track[1], track[0]]
    stations = [line.project(sh.Point(p)) for p in anchors]
    samples = np.unique(stations + [line.project(p) for p in sh.points(sh.segmentize(line, 7).coords)])
    points = sh.get_coordinates(sh.line_interpolate_point(line, samples))
    x, z = np.vstack([points, prior['xz'][1]]).T
    wire = np.column_stack((x, elevation(x,z)+5.55, z))
    scene.origin(0, 0, 0, 0, 0)
    # Obtain the same oriented rings as Scene.tube and share each one
    # across both adjacent segments, including the seam with Fixtures.
    template = Scene(None)
    template.origin(0, 0, 0, 0, 0)
    rings = [template.tube(a,b,.016,'393835',4)[0] for a,b in zip(wire,wire[1:])]
    for a, b in zip(rings, rings[1:]):
        scene.tube_sides(a,b,'393835')
    scene.face(rings[0][::-1], '393835')
    curve = (track[0]-track[1])/np.linalg.norm(track[0]-track[1])
    for i, index in enumerate(np.searchsorted(samples, stations)):
        scene.mast(wire[index], axis if i < 3 else curve, 5.19 if i < 3 else 2.12)


def build(data, walk, boxes):
    platforms = sh.union_all([polygon(p) for p in data['platforms']])
    stops = {p['id']: np.array([p['x'], p['z']]) for p in data['stops']}
    track = sh.get_coordinates(sh.line_merge(sh.MultiLineString([r['xz'] for r in data['track']])))
    # Measure along the long straight between the two islands, positive east.
    origin = track[3]
    axis = (track[2]-origin)/np.linalg.norm(track[2]-origin)
    yaw = math.degrees(math.atan2(-axis[1], axis[0]))

    def place(s, side):
        return origin+axis*s+axis[::-1]*[-1,1]*side

    scene = Islands(walk)
    scene.labels = IslandSigns()
    # The tram marker is a stop_position on the rail (node 714238255).
    # Slide the sign onto the platform normal to the track.
    scene.stop(place((stops['17592900282671']-origin) @ axis, 2.36), yaw+90, True)
    for key in ('17598127348960', '17598127348961'):
        scene.stop(stops[key], yaw+90, False)
    scene.shelter(place(27, 5.28), yaw+180, 3)
    scene.shelter(place(58, 4.06), yaw, 2)
    scene.shelter(place(20, -7.31), yaw, 3)
    scene.shelter(place(52, -7.55), yaw, 2)
    scene.y = scene.at(place(38, 5.1), yaw)
    scene.block(0, 0, .494, .494)
    scene.bin()
    if any(not platforms.covers(rectangle(*row)) for row in scene.boxes):
        raise ValueError('Check the Na Knížecí platform layout')
    overhead(scene, track, axis)
    pavement = sh.union_all(walk.faces.faces)
    # A seat sits close to its screen. Ignore all matching PG01 rows, including
    # such neighbours, after the first rebake (5 decimals then float32).
    feet = np.array([rectangle(*r) for r in scene.boxes])
    others = boxes[~np.any(sh.hausdorff_distance(boxes[:, None], feet) < .0001, axis=1)]
    paths = [sh.LineString(r['xz']) for key in ('path', 'crossing') for r in data[key]]
    if (not sh.covers(pavement, feet).all() or
            sh.dwithin(sh.union_all([*others, *paths]), feet, .6).any()):
        raise ValueError('Check tram island clearance')

    for (section, material), mesh in scene.batches.items():
        mesh['name'] = 'Na Knížecí islands ' + ('names' if section else material)
        if section and material == 'labels':
            mesh.update(texture='Transit/Boards')
        if material == 'glass':
            mesh.update(doubleSided=True, smoothness=.76)
    return list(scene.batches.values()), scene.boxes
