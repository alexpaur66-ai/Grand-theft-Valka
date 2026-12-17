"""Skyline geometry against the embedded terrain, independent of lighting.

Check the sky pass in isolation. Buildings in the foreground may still hide
a tower, and the five mapped groups can overlap one another in projection.
"""
import json
import math
from itertools import product
from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ridge  # noqa: E402


OVERLOOKS = ((34.2, 54.157, -2108.19), (44.375, 54.126, -2115.82), (18., 54.835, -2060.))
EYES = OVERLOOKS + tuple(product((44.375 + i*50 for i in range(-2, 3)),
                                 (4.126, 54.126, 104.126),
                                 (-2115.82 + i*100 for i in range(11))))


def interval(eye, slab):
    """Extreme ray.z / ray.x at the four oriented plan corners."""
    x, z, _, _, ax, az, bx, bz = slab
    q = [(z + i*az + j*bz - eye[2]) / (x + i*ax + j*bx - eye[0])
         for i, j in product((-1, 1), repeat=2)]
    return min(q), max(q)


class SilhouetteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = json.loads(Path(ridge.__file__).resolve().with_name('towers.json').read_text(encoding='utf-8'))
        shader = ridge.SHADER.read_text(encoding='utf-8')
        cls.profile = ridge.samples()
        cls.datum = data['datum_m']
        # Use the actual rounded centres, heights and half-axes sent to Slab.
        section = shader[shader.index(ridge.SKYLINE):shader.index(ridge.LAST)]
        rows = re.findall(r'float4\(([^)]+)\),\s*float4\(([^)]+)\)', section)
        slabs = [tuple(map(float, (a + ',' + b).split(','))) for a, b in rows]
        parts = [(site, part) for site in data['towers'] for part in site['parts']]
        cls.items = list(zip(parts, slabs, strict=True))
        cls.east = [round((c/1200 - .403841)*71590, 4) for c in ridge.COLUMNS]

    def crest(self, eye, q):
        """Highest terrain slope dy/dx on a ray through the eight sections."""
        x, y, z = eye
        slopes = []
        for i, east in enumerate(self.east):
            row = (.927994 - (z + (east-x)*q)/111230)*1200 - ridge.ROWS.start
            self.assertTrue(0 <= row < len(ridge.ROWS)-1)
            k = i*len(ridge.ROWS) + int(row)
            a, b = self.profile[k:k+2]
            height = a + (b-a)*(row-int(row)) + 128 - self.datum
            slopes.append((height-y)/(east-x))
        return max(slopes)

    def test_projected_edges_and_visibility(self):
        for (site, part), slab in self.items:
            x, _, bottom, top = slab[:4]
            for eye in EYES:
                dx = x - eye[0]
                left, right = interval(eye, slab)
                plan = [(pz-eye[2])/(px-eye[0]) for px, pz in part['outline']]
                # The box fills stepped corners. Bound the edge error in
                # metres on its projection plane, including 0.1 m rounding.
                for q, edge in ((left, min(plan)), (right, max(plan))):
                    self.assertLess(abs(q-edge)*dx, 10, (site['name'], eye))
                for q in (left, (left+right)/2, right):
                    # EastBank's early-outs must admit both edges.
                    self.assertTrue(-1.04 < q < 2.13)
                    self.assertTrue(-6711 < eye[2]+(self.east[-1]-eye[0])*q < 9138)
                    self.assertTrue(abs(eye[2]+(2340-eye[0])*q+2480) < 390 or
                                    abs(eye[2]+(2020-eye[0])*q+1030) < 130)
                    high = (top-eye[1])/dx
                    length = math.sqrt(1+q*q+high*high)
                    self.assertGreater(1/length, .37)
                    self.assertLess(high/length, .14)
                    crest = self.crest(eye, q)
                    # In the three reference views every band reaches above
                    # the bank. Elsewhere the ridge can hide lower floors.
                    if eye in OVERLOOKS or top == site['top_y']:
                        self.assertGreater(high, crest, (site['name'], eye))
                    if part['bottom_y'] == site['base_y']:
                        # The base must end inside the fully masked region.
                        low = (bottom-eye[1])/dx
                        self.assertGreater((crest-low)/math.sqrt(1+q*q+low*low), .008,
                                           (site['name'], eye))

    def test_landmarks_stay_in_their_shader_sector(self):
        # Include a margin around the walk boundary and beyond the east-bank
        # camera gate. For each slab corner, its ratio is extremal at one of
        # these eye corners because all towers are east of the camera.
        eyes = product((-450., 360.), (54.,), (-2180., -630.))
        for eye in eyes:
            for (site, _), slab in self.items:
                for ratio in interval(eye, slab):
                    pankrac = eye[2] + (2340-eye[0])*ratio + 2480
                    hotel = eye[2] + (2020-eye[0])*ratio + 1030
                    # Reserve 32 m beyond the plan edge for soft coverage.
                    if site['id'] == 'grand-hotel-prague-towers':
                        self.assertLess(abs(hotel) + 32, 130, (site['name'], eye))
                        self.assertGreater(abs(pankrac) - 32, 390, (site['name'], eye))
                    else:
                        self.assertLess(abs(pankrac) + 32, 390, (site['name'], eye))

    def test_upper_bands_have_support(self):
        for (site, part), slab in self.items:
            if part['bottom_y'] == site['base_y']:
                continue
            below = [b for (s, _), b in self.items if s is site and b[3] == slab[2]]
            for eye in EYES:
                left, right = interval(eye, slab)
                overlap = 0
                for other in below:
                    # Slab expands its lower edge by .55 span. Use the
                    # narrowest possible span, even at high output resolution.
                    gap = ((slab[2]-eye[1])/(slab[0]-eye[0]) -
                           (other[3]-eye[1])/(other[0]-eye[0]))
                    if gap <= .55*1.5*.00085:
                        a, b = interval(eye, other)
                        overlap = max(overlap, min(right, b)-max(left, a))
                self.assertGreater(overlap/(right-left), .75, (site['name'], eye))


if __name__ == '__main__':
    unittest.main()
