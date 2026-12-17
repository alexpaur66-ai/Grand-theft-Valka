"""A recessed hi-fi window in one Radlická bay of the corner block (tasks 332–334).

OpenStreetMap node 2822797865 (`shop=hifi`, added in node v2 on 2025-01-25,
last edited in v5 on 2025-11-13, read 2026-12-17) is an address point 2.76 m
behind the fifth display bay of the corner block's Radlická front
(RadlickaCorner, game id 35184402724386). It is the only shop point within
6 m of that bay. See README.md for the evidence, its dates and what is
estimated.

The bay today shows an opaque atlas shop tile on the glass line. `build()`
replaces that one panel with clear shop glass and a 1.20 m deep lit display
behind it: a pair of floor-standing speakers, a low console with a record
player and an amplifier, three fabric wall panels, a ceiling track with two
spots, and the category word HI-FI in raised letters on the back wall. Every
object is an original, generic design. No brand, logo, tenant name or
photograph is used, and nothing claims to show the real interior.

Frame: the generator's `Wall` (U along the counter-clockwise outline, depth d
positive out of the building, y absolute). The display glass stays on the
existing recessed glass line, d = -0.45 m. Nothing is drawn in front of it.

Hook, in RadlickaCorner/corner.py `storefront()` (see INTEGRATION.md):

    if not shop.build(face, left, right, sill, transom, z):
        face.panel(left, right, sill, transom, z, 'e2e0d9', ('shop', display))
"""
from __future__ import annotations

import math

# The fifth bay of the Radlická run, in game metres (outline from
# Smichov/data/buildings.json, bay split by RadlickaCorner/corner.py at main
# 64232c9). Matched to 5 cm so an outline or pier change disables the scene
# instead of misplacing it.
BAY = ((-190.481, -60.711), (-189.789, -65.165))
MATCH = .05

DEEP = 1.20          # display depth behind the glass (estimate)
JAMB = .055          # clear of corner.py's jamb rails (left/right + .03 ± .025)
GLASS = '405763'     # Showcase glass tint from Smichov/buildings.py
LETTERS = 'HI-FI'    # OSM category shop=hifi, not a name or brand

# Colours: original choices, not read from any photograph.
LINING = 'd9d3c7'
PLATFORM = '5b5651'
WALNUT = '5a3a26'
BAFFLE = '1d1f21'
CONE = '2c2f31'
DUSTCAP = '8f9496'
OAK = 'b08a5e'
ALU = 'b7babb'
BLACK = '222324'
AMBER = 'ffb24a'
FELT = '3f4a52'
WARM = 'f5ecd9'
TRACK = '2b2d2e'
LAMP = 'fff1cf'


def _rgb(value):
    return tuple(bytes.fromhex(value)) if isinstance(value, str) else tuple(value)


def _tint(value, k):
    return tuple(max(0, min(255, round(t*k))) for t in _rgb(value))


def matches(face, left, right):
    a, b = face.xz(left), face.xz(right)
    return math.dist(a, BAY[0]) <= MATCH and math.dist(b, BAY[1]) <= MATCH


class Scene:
    """Local x from the bay middle along U, y up from the sill, d out of the wall."""

    def __init__(self, face, left, right, sill, transom, glass):
        self.face = face
        self.lit = face.batches['Showcase']
        self.glass_batch = face.batches['ShopGlass']
        self.mid = (left + right) / 2
        self.w = (right - left) / 2 - JAMB
        self.h = transom - sill
        self.y0 = sill
        self.front = glass - .002
        self.back = glass - DEEP
        self.spots = (-self.w*.5, self.w*.5)
        self.triangles = 0

    # -- primitives -------------------------------------------------------
    def at(self, x, y, d):
        return self.face.at(self.mid + x, self.y0 + y, d)

    def light(self, x, y, d):
        """Baked energy at a point: ambient plus two ceiling spots aimed down and back."""
        energy = .42
        for sx in self.spots:
            r2 = (x - sx)**2 + (self.h - y)**2*.35 + (d - (self.back + .45))**2
            energy += .78*math.exp(-r2/1.1)
        return energy

    def quad(self, pts, color, *, shade=True):
        corners = [_tint(color, self.light(*p) if shade else 1) for p in pts]
        self.lit.face([self.at(*p) for p in pts], (255, 255, 255), corners=corners)
        self.triangles += 2

    def tri(self, pts, color, *, shade=True):
        corners = [_tint(color, self.light(*p) if shade else 1) for p in pts]
        self.lit.face([self.at(*p) for p in pts], (255, 255, 255), corners=corners)
        self.triangles += 1

    def box(self, x0, x1, y0, y1, d0, d1, color, *, bottom=False, back=False, sides=True):
        """Axis box in the bay frame, faces outward. d0 < d1 (d1 is nearer the street)."""
        top, side = color, _tint(color, .86)
        self.quad(((x0, y0, d1), (x0, y1, d1), (x1, y1, d1), (x1, y0, d1)), color)        # front
        self.quad(((x0, y1, d1), (x0, y1, d0), (x1, y1, d0), (x1, y1, d1)), top)          # top
        if sides:
            self.quad(((x0, y0, d0), (x0, y1, d0), (x0, y1, d1), (x0, y0, d1)), side)     # left
            self.quad(((x1, y0, d1), (x1, y1, d1), (x1, y1, d0), (x1, y0, d0)), side)     # right
        if bottom:
            self.quad(((x0, y0, d0), (x0, y0, d1), (x1, y0, d1), (x1, y0, d0)), side)
        if back:
            self.quad(((x1, y0, d0), (x1, y1, d0), (x0, y1, d0), (x0, y0, d0)), side)

    def disc(self, x, y, d, r, color, n=12):
        """Flat disc facing the street."""
        ring = [(x + r*math.sin(2*math.pi*k/n), y + r*math.cos(2*math.pi*k/n)) for k in range(n)]
        for k in range(n):
            (ax, ay), (bx, by) = ring[k], ring[(k+1) % n]
            self.tri(((x, y, d), (ax, ay, d), (bx, by, d)), color)

    def puck(self, x, y, d, r, h, color, n=16):
        """Upright cylinder lying on y (record platter, knob caps): top and rim."""
        ring = [(x + r*math.sin(2*math.pi*k/n), d + r*math.cos(2*math.pi*k/n)) for k in range(n)]
        for k in range(n):
            (ax, ad), (bx, bd) = ring[k], ring[(k+1) % n]
            self.tri(((x, y+h, d), (bx, y+h, bd), (ax, y+h, ad)), color)
            # Only the street half of the rim can be seen.
            if (ad + bd)/2 >= d - 1e-9:
                self.quad(((ax, y, ad), (ax, y+h, ad), (bx, y+h, bd), (bx, y, bd)), _tint(color, .8))

    # -- the display -----------------------------------------------------
    def shell(self):
        w, h, f, b = self.w, self.h, self.front, self.back
        n = 6
        xs = [-w + 2*w*i/n for i in range(n+1)]
        ys = [h*i/4 for i in range(5)]
        for x0, x1 in zip(xs, xs[1:]):
            for y0, y1 in zip(ys, ys[1:]):
                self.quad(((x0, y0, b), (x0, y1, b), (x1, y1, b), (x1, y0, b)), LINING)
        ds = [b + (f-b)*i/3 for i in range(4)]
        for d0, d1 in zip(ds, ds[1:]):
            for x0, x1 in zip(xs, xs[1:]):
                # The local (U, y, d) frame is left-handed, see Wall: these windings face up and down.
                self.quad(((x0, 0, d1), (x0, 0, d0), (x1, 0, d0), (x1, 0, d1)), PLATFORM)   # floor, up
                self.quad(((x0, h, d0), (x0, h, d1), (x1, h, d1), (x1, h, d0)), LINING)     # ceiling, down
            for y0, y1 in zip(ys, ys[1:]):
                self.quad(((-w, y0, d1), (-w, y1, d1), (-w, y1, d0), (-w, y0, d0)), LINING)  # left, +x
                self.quad(((w, y0, d0), (w, y1, d0), (w, y1, d1), (w, y0, d1)), LINING)      # right, -x

    def speaker(self, x):
        w, d0, d1 = .11, self.back + .38, self.back + .70
        self.box(x-w, x+w, .02, 1.02, d0, d1, WALNUT)
        self.box(x-w+.012, x+w-.012, .06, .98, d1, d1 + .004, BAFFLE, sides=False)
        face = d1 + .005
        for y, r in ((.86, .026), (.66, .076), (.42, .076)):
            self.disc(x, y, face, r + .012, _tint(BAFFLE, 1.3))
            self.disc(x, y, face + .002, r, CONE)
            self.disc(x, y, face + .004, r*.32, DUSTCAP, n=8)
        for dx in (-.08, .08):             # four feet
            self.box(x+dx-.015, x+dx+.015, 0, .02, d0+.03, d0+.06, ALU, sides=False)
            self.box(x+dx-.015, x+dx+.015, 0, .02, d1-.06, d1-.03, ALU, sides=False)

    def console(self):
        d0, d1 = self.back + .10, self.back + .52
        self.box(-.70, .70, 0, .45, d0, d1, OAK)
        self.box(-.70, .70, .14, .145, d1, d1 + .002, _tint(OAK, .7), sides=False)   # drawer line
        for x in (-.35, .35):
            self.box(x-.06, x+.06, .27, .285, d1, d1 + .012, ALU)                     # pulls
        # Record player: plinth, platter, label, arm.
        self.box(-.62, -.17, .45, .53, d0 + .03, d0 + .39, BLACK)
        self.puck(-.43, .53, d0 + .21, .150, .022, '2a2a2a')
        self.puck(-.43, .552, d0 + .21, .045, .002, 'c8553d', n=10)
        self.box(-.23, -.21, .53, .56, d0 + .30, d0 + .33, ALU)
        self.box(-.31, -.22, .556, .562, d0 + .12, d0 + .32, ALU, sides=False)
        # Amplifier: case, amber window, two knobs.
        self.box(.12, .58, .45, .56, d0 + .05, d0 + .37, ALU)
        self.box(.28, .42, .50, .53, d0 + .37, d0 + .372, AMBER, sides=False)
        for x in (.18, .52):
            self.disc(x, .505, d0 + .373, .022, BLACK, n=10)

    def panels(self):
        for x in (-1.05, 0, 1.05):
            self.box(x-.32, x+.32, 1.12, 1.70, self.back, self.back + .04, FELT)

    def sign(self):
        """HI-FI in raised letters, 0.24 m tall, 0.045 m strokes, on a dark band on the back wall."""
        H, s, gap = .24, .045, .07
        glyph = {'H': .17, 'I': s, '-': .12, 'F': .14}
        width = sum(glyph[c] for c in LETTERS) + gap*(len(LETTERS)-1)
        x = -width/2
        y0 = 1.86
        # A dark felt band behind the letters keeps them readable on the light lining.
        self.box(x - .12, -x + .12, y0 - .08, y0 + H + .08, self.back, self.back + .03, FELT)
        d0, d1 = self.back + .03, self.back + .055
        for c in LETTERS:
            gw = glyph[c]
            if c == 'H':
                self.box(x, x+s, y0, y0+H, d0, d1, WARM)
                self.box(x+gw-s, x+gw, y0, y0+H, d0, d1, WARM)
                self.box(x+s, x+gw-s, y0+(H-s)/2, y0+(H+s)/2, d0, d1, WARM)
            elif c == 'I':
                self.box(x, x+s, y0, y0+H, d0, d1, WARM)
            elif c == '-':
                self.box(x, x+gw, y0+(H-s)/2, y0+(H+s)/2, d0, d1, WARM)
            elif c == 'F':
                self.box(x, x+s, y0, y0+H, d0, d1, WARM)
                self.box(x+s, x+gw, y0+H-s, y0+H, d0, d1, WARM)
                self.box(x+s, x+gw*.8, y0+(H-s)/2+.01, y0+(H+s)/2+.01, d0, d1, WARM)
            x += gw + gap

    def track(self):
        h = self.h
        d = self.back + .45
        self.box(-self.w + .15, self.w - .15, h - .035, h, d - .02, d + .02, TRACK, bottom=True)
        for x in self.spots:
            self.box(x - .04, x + .04, h - .16, h - .035, d - .04, d + .04, TRACK, bottom=False)
            # The lens faces down and back, as a flat bright quad under the can.
            self.quad(((x-.032, h-.161, d-.032), (x-.032, h-.161, d+.032),
                       (x+.032, h-.161, d+.032), (x+.032, h-.161, d-.032)), LAMP, shade=False)

    def glass(self, left, right, sill, transom, recess):
        face = self.face
        pts = (face.at(left, sill, recess), face.at(left, transom, recess),
               face.at(right, transom, recess), face.at(right, sill, recess))
        self.glass_batch.face(pts, GLASS)
        self.triangles += 2

    def build(self, left, right, sill, transom, recess):
        self.glass(left, right, sill, transom, recess)
        self.shell()
        self.panels()
        self.sign()
        self.console()
        for x in (-self.w + .42, self.w - .42):
            self.speaker(x)
        self.track()
        return self.triangles


def build(face, left, right, sill, transom, recess):
    """Draw the scene if this is the surveyed bay. Returns the triangle count, or 0."""
    if not matches(face, left, right):
        return 0
    scene = Scene(face, left, right, sill, transom, recess)
    return scene.build(left, right, sill, transom, recess)
