"""Traffic finish for the original CitySaloon, within the study's envelope."""
import math

import numpy as np

from . import city_saloon as saloon
from .city_saloon import BLACK, DASH, Saloon, belt, color, mix, side_x

MIRROR_HEIGHT = .915
BUMPER_HEIGHT = .405
WHEEL_Z = .598


class RoadSaloon(Saloon):
    # Extra samples across the 4 cm shoulder catch the enamel's edge highlight.
    deck_width_samples = np.sort(np.r_[Saloon.deck_width_samples, -.982, -.946, .946, .982])

    def deck(self, z0, z1, crown):
        end = -saloon.L if z0 == -saloon.L else saloon.L
        sign = -1 if end < 0 else 1
        points = []
        for z in np.linspace(z0, z1, 12):
            # Close the deck into the face at the bumper end and into the
            # existing window base at the cabin end.
            crown_scale = min(1., abs(end-z)/.18)
            bevel = min(1., (z-z0)/.15, (z1-z)/.15)
            b = belt(z)
            row = []
            for u in self.deck_width_samples:
                shoulder = 1 - max(0., (abs(u)-.946)/.054)**2
                y = b + crown*crown_scale*(1-u*u) + .013*bevel*shoulder
                # The cap bows out 12 mm at its centre.
                tip = sign*.012*(1-u*u)*(1-crown_scale)
                row.append((u*side_x(z, b), y, z+tip))
            points.append(row)
        self.grid(points, [0, 1, 0], self.paint, 'Paint')

    def lower_body(self):
        super().lower_body()
        seam = mix(self.paint, BLACK, .62)
        for s in (-1, 1):
            for z in (.718, -.014, -.657):
                for lo, hi in ((.251, .496), (.540, float(belt(z))-.024)):
                    points = [[(s*(side_x(at, y)+.003), y, at) for at in (z-.003, z+.003)]
                              for y in (lo, (lo+hi)/2, hi)]
                    self.grid(points, [s, 0, 0], seam, 'Inserts')
            points = [[(s*(side_x(z, y)+.003), y, z) for z in np.linspace(-.657, .718, 9)]
                      for y in (.245, .251)]
            self.grid(points, [s, 0, 0], seam, 'Inserts')

    def faces(self):
        super().faces()
        # Smoked amber lenses are still visible with the indicators dark.
        for e, y0, y1, a, b in ((1, .455, .505, .53, .70), (-1, .59, .73, .61, .73)):
            for s in (-1, 1):
                points = [[(s*x, y, e*(saloon.L+.018)) for x in (a, b)] for y in (y0, y1)]
                self.grid(points, [0, 0, e], color('67442e'), 'Inserts')

    def mirror(self, side):
        z, y = .80, MIRROR_HEIGHT
        x = side_x(z, y)
        profile = ((-.63, -1), (.63, -1), (1, -.62), (1, .62),
                   (.63, 1), (-.63, 1), (-1, .62), (-1, -.62), (-.63, -1))
        # Compact elbow beneath the housing and cut corners on the casing.
        lo, hi = sorted((side*(x-.014), side*(x+.027)))
        self.box((lo, y-.035, z-.020), (hi, y-.015, z+.016), BLACK, 'Inserts')
        ring = [[(side*(x+offset), y+v*.032*scale, z+u*.034*scale) for v, u in profile]
                for offset, scale in ((.012, .72), (.024, 1), (.062, 1), (.075, .69))]
        self.grid(ring, [(0, v, u) for v, u in profile], BLACK, 'Inserts')
        cap = [ring[-1], [((side*(x+.075)), y, z)]*len(profile)]
        self.grid(cap, [side, 0, 0], BLACK, 'Inserts')
        pane = [[(side*(x+dx), y+dy, z-.0345) for dx in (.028, .058)] for dy in (-.018, .018)]
        self.grid(pane, [0, 0, -1], color('a8b6bb'), 'Inserts')

    def cabin(self):
        super().cabin()
        # Two-spoke LHD wheel. The near and far grips match Motor.person.
        x, y = -saloon.TRACK*.52, saloon.BELT+.108
        angles = np.linspace(0, math.tau, 19)
        points = [[(x+r*math.cos(t), y+r*math.sin(t), WHEEL_Z+depth+.22*r*math.sin(t))
                   for t in angles] for r, depth in ((.153, -.012), (.170, 0), (.153, .012), (.138, 0), (.153, -.012))]
        hints = [[(rad*math.cos(t), rad*math.sin(t), nz) for t in angles]
                 for rad, nz in ((0, -1), (1, 0), (0, 1), (-1, 0), (0, -1))]
        self.grid(points, hints, BLACK, 'Inserts')
        for s in (-1, 1):
            lo, hi = sorted((x+s*.035, x+s*.144))
            self.box((lo, y-.022, WHEEL_Z-.009), (hi, y+.004, WHEEL_Z+.009), DASH, 'Inserts')
        self.box((x-.045, y-.040, WHEEL_Z-.020), (x+.045, y+.033, WHEEL_Z+.016), DASH, 'Inserts')
