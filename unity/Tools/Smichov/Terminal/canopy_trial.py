"""Reversible trial: flat opaque bus canopies with red steelwork at Na Knížecí.

Evidence (see CANOPY-TRIAL.md): Wikimedia Commons photographs of the bus
station taken 4 June 2014 and 11 September 2021 show flat, opaque canopies
with a grey fascia band over a red edge beam, red round columns and a dark
soffit with tube lights. The installed generator (shelters.py) draws a
glazed roof that pitches to a central zinc gutter on blue-grey masts.

This module only reads shelters.py. It changes the roof, the four masts per
canopy and the steel beams of the three bus canopies. Every other part,
including the metro stairheads, furniture, signs, lights, obstacle boxes and
waiting positions, is drawn by the unchanged shelters.Station code. Nothing
here writes or bakes a file. Heights, fascia depth and the exact red and grey
come from the existing palette and remain estimates.
"""
import numpy as np

from fixtures import INK, ZINC
from Terminal import shelters
from Terminal.shelters import BUS, METRO, RED, RIM, STEEL, Station

# Fascia band, red edge beam and soffit, measured down from the canopy top.
FASCIA = (-.40, .05)
BEAM = (-.56, -.40)
SOFFIT = -.34


class TrialStation(Station):
    """Bus canopies follow the photographs. Metro stairheads are unchanged."""

    def roof(self, top, count, metro=False):
        if metro:
            return super().roof(top, count, metro=True)
        length, half = self.length, self.half
        over = .05
        # Opaque deck, then a continuous fascia with the red beam below it.
        self.box(length/2, top-.02, 0, length+2*over, .06, 2*(half+over), ZINC)
        self.face([(0, top+SOFFIT, -half), (length, top+SOFFIT, -half),
                   (length, top+SOFFIT, half), (0, top+SOFFIT, half)], INK)
        for (lo, hi), color in ((FASCIA, ZINC), (BEAM, RED)):
            h = hi - lo
            y = top + (lo+hi)/2
            for side in (-1, 1):
                self.box(length/2, y, side*(half+over-.05), length+2*over, h, .10, color)
            for end in (-over+.05, length+over-.05):
                self.box(end, y, 0, .10, h, 2*(half+over)-.2, color)

    def site(self, polygon, metro):
        super().site(polygon, metro)
        self.trial = not metro

    def mast(self, x, z, top):
        # Red round columns on the bus canopies, installed masts elsewhere.
        if not self.trial:
            return super().mast(x, z, top)
        y = self.base(x, z)
        self.block(x, z, .47, .47)
        self.box(x, y+.04, z, .47, .37, .47, shelters.ALLOY)
        self.tube((x, y+.20, z), (x, top, z), .155, RED, 10)
        for h, r, d, band in [(.25, .201, .18, INK), (1.22, .16, .13, shelters.PALE),
                              (1.38, .16, .05, RED)]:
            self.tube((x, y+h, z), (x, y+h+d, z), r, band, 10, caps=True)

    def bus(self, bays):
        # Same layout as Station.bus. Only the beam colours differ.
        length = self.length
        spacing = length / (3*bays)
        if bays == 3:
            self.half -= .13
        z = 1.56
        supports = [(i+.5)*spacing for i in range(3*bays)]
        top = max(self.base(x, z) for x in supports) + 4.70
        self.roof(top, 6*bays)
        for end in (0, length):
            self.box(end, top-.35, 0, .18, .16, 2*self.half, RED)
            self.box(end, top-.39, 0, .19, .035, 2*self.half-.02, RED)
        for index, x in enumerate(supports):
            self.mast(x, z, top-.38)
            self.box(x, top-.45, 0, .19, .23, 2*self.half, RED)
            self.box(x, top-.553, 0, .23, .052, 2*self.half+.022, RIM)
            for d in (-1.88, 2.22):
                self.tube((x, top-1.67, z), (x, top-.49, d), .084, RIM, 8)
            self.box(x, top-.58, -.52, .29, .08, 1.86, INK)
            if index % 3 == 1:
                self.bay_light(x, top-.629)
            else:
                self.box(x, top-.629, -.52, .22, .025, 1.74, 'fff3d4', 'unlit')
        for i in range(bays):
            x = (3*i+1)*spacing
            self.furniture(x, z, occupied=bays == 3 and i == 1)
            for offset in (-.29, .29):
                self.box(x+offset, top-.79, -.44, .045, 1.1, .045, STEEL)
            self.sign(x, top-1.67, -.44, 1.12, .96, .13, 'bus', RED)
            self.box(x, top-1.18, -.44, 1.18, .052, .20, STEEL)
        if bays == 3:
            self.annex(top)


def build(footprints, y):
    """Drop-in for shelters.build with the trial canopies."""
    scene = TrialStation(y)
    for key in BUS:
        scene.site(footprints[key], False)
        scene.bus(3 if key == BUS[-1] else 2)
    for key, number in METRO.items():
        scene.site(footprints[key], True)
        scene.metro(number)
    for (section, material), mesh in scene.batches.items():
        site = 'Anděl' if section else 'Na Knížecí'
        mesh['name'] = f'{site} canopies {material}'
        if material == 'lens':
            mesh.update(name='Terminal edge Furniture bay lights', mode='unlit')
        elif material == 'glass':
            mesh.update(doubleSided=True, smoothness=.77)
    return list(scene.batches.values()), scene.boxes


if __name__ == '__main__':
    print(__doc__)
    print('Run check_canopy_trial.py to compare this trial with the installed canopies.')
