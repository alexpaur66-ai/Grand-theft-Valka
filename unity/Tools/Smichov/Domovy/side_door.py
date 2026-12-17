"""The modelled secondary entrance on Stroupežnického.

The address is documented. The opening, finish and fittings are estimates
from DomovyThreshold/README.md, where the approach checks can be rebuilt.
"""
import numpy as np

import domovy as D
import portal as P
from buildings import tint

FACE = 1
AXIS = 5.612          # selected model sash slot in wall coordinates
HALF = .90            # half of the clear opening (1.80 m), replaces one ground-row window
JAMB = .24            # stone jamb width, as the Domovy door surrounds
FRONT = P.FRONT       # stone face .155 m, inside Domovy's 0.16 m below head height
BACKING = .045        # dark vestibule plane behind the glass
GLASS_D = .065        # door and transom glass
FRAME_D0, FRAME_D1 = .05, .09
DOOR_H = 2.30         # door head above the threshold
LINTEL_H = .20        # stone lintel between the door and the transom light
FRAME_W, STILE_W = .07, .10
KICK_H = .30
LAMP_HALF, LAMP_D0, LAMP_D1, LAMP_T = .36, .095, .145, .02
MAT_EXTRA, MAT_REACH = .30, 1.60
VESTIBULE = '1d2124'
STONE, JOINT = P.STONE, P.JOINT
FRAME, STEEL = P.DOOR_FRAME, P.STEEL
WARM = 'fff3d4'        # existing LampField lens tint
LAMP_BATCH = 'Domovy · side entry lamp'


class SideDoor:
    def __init__(self, terrain, face, u, head):
        self.terrain, self.face, self.u, self.head = terrain, face, u, head
        x, z = face.xz(u, .3)
        y, kind = terrain.height([x], [z])
        if kind[0] != 2:
            raise ValueError('The Stroupežnického entrance needs pavement at the sill')
        self.ground = float(y[0])
        self.stone = D.Mesh('DomovyThreshold · stone', 'Smichov/FacadeLime')
        self.glass = D.Mesh('DomovyThreshold · glazing', 'Smichov/FacadeBays', .38, .045)
        self.metal = D.Mesh('DomovyThreshold · metal', '', .42, .55)
        self.lamp = D.Mesh(LAMP_BATCH, smoothness=.4)  # same unlit material as Fixtures
        self.paving = D.Mesh('DomovyThreshold · threshold', 'Smichov/Setts', .1)

    def build(self):
        f, u, g = self.face, self.u, self.ground
        a, b = u - HALF, u + HALF
        top = self.head
        foot = g - .05
        # Stone surround: two jambs and a head band at the old window head.
        for u0, u1 in ((a - JAMB, a), (b, b + JAMB)):
            P._part(self.stone, f, u0, u1, foot, top + .15, 0., FRONT, STONE)
        D.box(self.stone, f, a, b, top, top + .15, 0., FRONT, STONE)
        # Base course: a darker stone plinth on each jamb, 0.35 m high.
        for u0, u1 in ((a - JAMB - .005, a), (b, b + JAMB + .005)):
            D.box(self.stone, f, u0, u1, foot, g + .35, FRONT, FRONT + .004, tint(JOINT, .95))
        # Lintel between door and transom.
        lintel0 = g + DOOR_H
        D.box(self.stone, f, a, b, lintel0, lintel0 + LINTEL_H, BACKING, FRONT, STONE)
        # Dark vestibule behind all glass.
        D.rect(self.metal, f, a, b, foot, top, BACKING, VESTIBULE)
        uv = P._glass_uv()
        # Door: outer frame, centre stile, two leaves, kick plates, pulls.
        self.frame(a, b, g, lintel0, centre=True)
        mid = u
        for l0, l1 in ((a + FRAME_W, mid - STILE_W / 2), (mid + STILE_W / 2, b - FRAME_W)):
            D.rect(self.glass, f, l0, l1, g + KICK_H, lintel0 - FRAME_W, GLASS_D, 'ffffff', uv)
            D.box(self.metal, f, l0, l1, g + .005, g + KICK_H, FRAME_D0, FRAME_D1 - .01, STEEL)
        for side in (-1, 1):
            c = mid + side * (STILE_W / 2 + .09)
            D.box(self.metal, f, c - .016, c + .016, g + .85, g + 1.95, FRAME_D1, FRAME_D1 + .045, STEEL)
        # Call panel on the north frame, inside the reveal.
        D.box(self.metal, f, b - FRAME_W - .14, b - FRAME_W - .02, g + 1.15, g + 1.45, FRAME_D1,
              FRAME_D1 + .012, STEEL)
        # Transom light: three panes up to the old window head.
        t0 = lintel0 + LINTEL_H
        self.frame(a, b, t0, top, centre=False)
        third = (b - a - 2 * FRAME_W) / 3
        for i in range(3):
            l0 = a + FRAME_W + i * third + (STILE_W / 2 if i else 0)
            l1 = a + FRAME_W + (i + 1) * third - (STILE_W / 2 if i < 2 else 0)
            D.rect(self.glass, f, l0, l1, t0 + FRAME_W, top - FRAME_W, GLASS_D, 'ffffff', uv)
            if i < 2:
                m = a + FRAME_W + (i + 1) * third
                D.box(self.metal, f, m - STILE_W / 2, m + STILE_W / 2, t0, top, FRAME_D0, FRAME_D1, FRAME)
        # Recessed, outward-canted diffuser under the soffit. LampField
        # reads the four warm vertices as one light, like the north portal.
        back, front = lintel0 - LAMP_T, lintel0 - .004
        lens = [f.at(s, y, d) for s, y, d in (
            (u - LAMP_HALF, back, LAMP_D0), (u + LAMP_HALF, back, LAMP_D0),
            (u + LAMP_HALF, front, LAMP_D1), (u - LAMP_HALF, front, LAMP_D1))]
        self.lamp.polygon(lens, WARM, facing=(0, -1, 0))
        self.anchor = np.asarray(lens).mean(axis=0)
        # Flush sett threshold on the pavement in front.
        self.mat_area, self.mat_laid = D.lay_setts(self.paving, self.terrain, f,
                                                a - MAT_EXTRA, b + MAT_EXTRA, MAT_REACH,
                                                (214, 210, 202))

    def append(self, layer):
        layer.lime(self.face).append(self.stone)
        layer.glazing.append(self.glass)
        layer.metal.append(self.metal)
        layer.paving.append(self.paving)

    def lens(self):
        return dict(self.lamp.export(), mode='unlit')

    def batches(self):
        return [m.export() for m in (self.stone, self.glass, self.metal, self.paving)] + [self.lens()]

    def frame(self, a, b, y0, y1, centre):
        f = self.face
        for u0, u1 in ((a, a + FRAME_W), (b - FRAME_W, b)):
            D.box(self.metal, f, u0, u1, y0, y1, FRAME_D0, FRAME_D1, FRAME)
        D.box(self.metal, f, a + FRAME_W, b - FRAME_W, y1 - FRAME_W, y1, FRAME_D0, FRAME_D1, FRAME)
        if centre:
            D.box(self.metal, f, self.u - STILE_W / 2, self.u + STILE_W / 2, y0, y1 - FRAME_W,
                  FRAME_D0, FRAME_D1, FRAME)
        else:
            D.box(self.metal, f, a + FRAME_W, b - FRAME_W, y0, y0 + FRAME_W, FRAME_D0, FRAME_D1, FRAME)
