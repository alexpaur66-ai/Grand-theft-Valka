"""Test-only reference for the Na Knížecí bus canopies before the roof trial."""
import numpy as np

from fixtures import ALLOY, GLASS, INK, PALE, ZINC
from Terminal.shelters import RED, RIM, STEEL, Station


class PreviousStation(Station):
    """Reuse the station layout and give the bus islands their former roof."""

    bus_steel = STEEL

    def windbreak(self, x, y, z):
        for u in (-2.25, 0, 2.25):
            base = self.base(x+u, z)-.15
            self.box(x+u, (y+2.35+base)/2, z, .09, y+2.35-base, .1, STEEL)
        self.face([(x+u,y+v,z) for u,v in [(-2.25,.25),(2.25,.25),(2.25,2.25),(-2.25,2.25)]],
                  GLASS, 'glass')
        for h in (.25, 1.2, 1.31, 2.26):
            self.box(x, y+h, z, 4.52, .035, .045, PALE if 1<h<2 else ALLOY)

    def roof(self, top, count, metro=False):
        if metro:
            return super().roof(top, count, metro=True)
        length, half = self.length, self.half
        profile = [(0, -.26), (.25, -.26), (1, -.01)]
        for side in (-1, 1):
            for i, ((a, dy), (b, ey)) in enumerate(zip(profile, profile[1:])):
                za, zb = side*a*half, side*b*half
                ya, yb = top+dy, top+ey
                if i == 0:
                    self.box(length/2, ya-.06, zb/2, length, .12, abs(zb), ALLOY)
                else:
                    self.face([(0,ya,za),(0,yb,zb),(length,yb,zb),(length,ya,za)][::side],
                              '96c0c6a9', 'glass')
                for j, x in enumerate(np.linspace(0, length, count+1)):
                    main = j%2 == 1
                    depth = .17 if main else .08
                    self.rib(x, (ya+.03-depth, za), (yb+.03-depth, zb),
                             .12 if main else .06, depth, STEEL if main else ALLOY)
                self.box(length/2, yb-.035, zb, length+.1, .1, .075, RIM)
            self.box(length/2, yb-.16, zb, length+.14, .36, .12, STEEL)
            self.box(length/2, yb+.025, zb, length+.16, .055, .15, ZINC)
            self.box(length/2, yb-.23, zb, length+.15, .057, .14, RED)
        self.box(length/2, top+profile[0][1]-.02, 0, length+.145, .13, .16, INK)
