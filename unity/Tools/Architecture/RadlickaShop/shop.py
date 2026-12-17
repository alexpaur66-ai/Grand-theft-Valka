"""A recessed hi-fi window in one Radlická bay of the corner block (tasks 332–334).

The projected OpenStreetMap category point 2822797865 is 2.76 m behind
the selected game bay on Radlická. The display and the choice of bay are
original interpretations. See README.md for the geographic evidence.

`build()` replaces one atlas panel with a clear pane and a 1.20 m deep
display. The speaker cabinets, record player, amplifier and sleeves
use the two existing unlit display and glass batches.

Frame: the generator's `Wall` (U along the counter-clockwise outline, depth d
positive out of the building, y absolute). The display glass stays on the
existing recessed glass line, d = -0.45 m. Nothing is drawn in front of it.

Hook, in RadlickaCorner/corner.py `storefront()` (see INTEGRATION.md):

    if entry or not shop.build(face, left, right, sill, transom, z):
        face.panel(left, right, sill, transom, z, 'e2e0d9', ('shop', display))
"""
from __future__ import annotations

import math
from collections import defaultdict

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
SIGN_INSET = .25     # close to the pane so the glazing bars cover less of the sign
SIGN_Y = 1.83
CONSOLE_TOP = .68

# Colours: original choices, not read from any photograph.
LINING = 'ae9f8d'
PLATFORM = '807263'
WALNUT = '775038'
BAFFLE = '1d1f21'
CONE = '2c2f31'
DUSTCAP = '8f9496'
OAK = 'b8956b'
ALU = 'b7babb'
BLACK = '222324'
AMBER = 'ffb24a'
FELT = '35383a'
WARM = 'e6d6b4'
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
        energy = .49
        for sx in self.spots:
            r2 = (x - sx)**2 + (self.h - y)**2*.19 + (d - (self.back + .53))**2*.85
            energy += .65*math.exp(-r2/.91)
        return energy

    def quad(self, pts, color, *, shade=True):
        corners = [_tint(color, self.light(*p) if shade else 1) for p in pts]
        self.lit.face([self.at(*p) for p in pts], (255, 255, 255), corners=corners)
        self.triangles += 2

    def tri(self, pts, color, *, shade=True):
        corners = [_tint(color, self.light(*p) if shade else 1) for p in pts]
        self.lit.face([self.at(*p) for p in pts], (255, 255, 255), corners=corners)
        self.triangles += 1

    def box(self, x0, x1, y0, y1, d0, d1, color, *, bottom=False, back=False, sides=True, shade=True):
        """Axis box in the bay frame, faces outward. d0 < d1 (d1 is nearer the street)."""
        top, side = color, _tint(color, .86)
        self.quad(((x0, y0, d1), (x0, y1, d1), (x1, y1, d1), (x1, y0, d1)), color, shade=shade)
        self.quad(((x0, y1, d1), (x0, y1, d0), (x1, y1, d0), (x1, y1, d1)), top, shade=shade)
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
    def floor(self, pts):
        colors = []
        for x, y, d in pts:
            low = .25*math.exp(-((x/.81)**4 + ((d-self.back-.43)/.26)**4))
            for cabinet in self.speakers:
                low += .34*math.exp(-(((x-cabinet)/.27)**2 + ((d-self.back-.68)/.25)**2))
            colors.append(_tint(PLATFORM, (1-low)*self.light(x, y, d)))
        self.lit.face([self.at(*p) for p in pts], (255, 255, 255), corners=colors)
        self.triangles += 2

    @property
    def speakers(self):
        return (-self.w+.56, self.w-.56)

    def shell(self):
        w, h, f, b = self.w, self.h, self.front, self.back
        n = 6
        xs = [-w + 2*w*i/n for i in range(n+1)]
        ys = [h*i/4 for i in range(5)]
        for x0, x1 in zip(xs, xs[1:]):
            for y0, y1 in zip(ys, ys[1:]):
                self.quad(((x0, y0, b), (x0, y1, b), (x1, y1, b), (x1, y0, b)), LINING)
        ds = [b + (f-b)*i/3 for i in range(4)]
        floor_x = [-w + 2*w*i/18 for i in range(19)]
        floor_d = [b + (f-b)*i/5 for i in range(6)]
        for d0, d1 in zip(floor_d, floor_d[1:]):
            for x0, x1 in zip(floor_x, floor_x[1:]):
                self.floor(((x0, 0, d1), (x0, 0, d0), (x1, 0, d0), (x1, 0, d1)))
        for d0, d1 in zip(ds, ds[1:]):
            for x0, x1 in zip(xs, xs[1:]):
                self.quad(((x0, h, d0), (x0, h, d1), (x1, h, d1), (x1, h, d0)), LINING)     # ceiling, down
            for y0, y1 in zip(ys, ys[1:]):
                self.quad(((-w, y0, d1), (-w, y1, d1), (-w, y1, d0), (-w, y0, d0)), LINING)  # left, +x
                self.quad(((w, y0, d0), (w, y1, d0), (w, y1, d1), (w, y0, d1)), LINING)      # right, -x

    def speaker(self, x):
        w, d0, d1 = .147, self.back + .47, self.back + .83
        self.box(x-w, x+w, .037, 1.14, d0, d1, WALNUT)
        self.box(x-w+.014, x+w-.014, .077, 1.10, d1, d1 + .009, BAFFLE, sides=False)
        face = d1 + .010
        for y, r in ((.96, .031), (.73, .089), (.48, .089)):
            self.disc(x, y, face, r+.018, _tint(DUSTCAP, .62), n=16)
            self.disc(x, y, face+.002, r, CONE, n=16)
            self.disc(x, y, face+.004, r*.28, DUSTCAP, n=8)
        self.box(x-.077, x+.077, .175, .202, d1+.009, d1+.012, '101214', sides=False)
        self.box(x-.017, x+.017, .109, .126, d1+.009, d1+.013, ALU, sides=False)
        for dx in (-.108, .108):
            self.box(x+dx-.019, x+dx+.019, 0, .037, d0+.031, d0+.073, ALU)
            self.box(x+dx-.019, x+dx+.019, 0, .037, d1-.073, d1-.031, ALU)

    def console(self):
        d0, d1, top = self.back + .16, self.back + .75, CONSOLE_TOP
        self.box(-.91, .91, 0, .07, d0+.035, d1-.072, TRACK)
        self.box(-.97, .97, .07, top-.045, d0, d1, WALNUT, bottom=True)
        self.box(-1.0, 1.0, top-.045, top, d0-.018, d1+.022, OAK)
        for x0, x1, color in ((-.91, -.315, '876140'), (-.295,.295,'926847'), (.315,.91,'826041')):
            self.box(x0, x1, .147, .587, d1, d1+.01, color, sides=False)
        for x in (-.61, 0, .61):
            self.box(x-.056, x+.056, .507, .522, d1+.01, d1+.024, ALU)
        # Turntable plinth, platter rim, vinyl, labels and tonearm.
        self.box(-.81, -.23, top, top+.067, d0+.10, d1-.035, BLACK)
        self.box(-.78, -.26, top+.067, top+.076, d0+.12, d1-.05, '444544', sides=False)
        x, d, y = -.56, d0+.338, top+.076
        self.puck(x, y, d, .180, .023, ALU)
        self.puck(x, y+.023, d, .166, .006, '1e2427', n=24)
        self.puck(x, y+.029, d, .121, .0015, '27292c', n=24)
        self.puck(x, y+.031, d, .045, .003, 'ad624b', n=14)
        self.puck(x, y+.034, d, .009, .006, ALU, n=8)
        ax, ad = -.305, d0+.448
        self.puck(ax, y, ad, .026, .054, ALU, n=10)
        self.box(ax-.009, ax+.008, y+.042, y+.052, d0+.25, ad+.019, ALU)
        self.box(ax-.047, ax+.006, y+.032, y+.054, d0+.237, d0+.27, BLACK)
        # Two separates with a dark vent, knobs and small illuminated meters.
        front = d1-.052
        self.box(.11, .76, top, top+.100, d0+.124, front, BLACK)
        self.box(.13, .74, top+.100, top+.231, d0+.14, front-.05, ALU)
        self.box(.15, .72, top+.232, top+.236, d0+.155, front-.077, BAFFLE, sides=False)
        self.box(.184, .485, top+.14, top+.192, front-.05, front-.047, TRACK, sides=False)
        for x in (.205,.353):
            self.box(x, x+.109, top+.153, top+.176, front-.047, front-.044, AMBER, shade=False)
        for x in (.538,.67):
            self.disc(x, top+.165, front-.046, .027, BLACK, n=14)
            self.disc(x, top+.165, front-.044, .019, ALU, n=14)
        self.box(.162, .211, top+.034, top+.048, front, front+.003, 'ce794d', shade=False)

    def records(self):
        for x, color, paper, label in ((-1.20, '36566d', 'b18c5e', 'dcb16a'),
                                       (1.14, '814f3c', 'd5baa0', 'dfd6b6')):
            y, front = .211, self.back+.86
            self.box(x-.223, x+.223, 0, y, front-.35, front+.092, TRACK)
            self.box(x-.171, x+.171, y, y+.33, front-.058, front, paper, back=True)
            self.box(x-.157, x+.157, y+.036, y+.303, front, front+.003, color, sides=False)
            self.disc(x-.027, y+.177, front+.005, .080, BLACK)
            self.disc(x-.027, y+.177, front+.007, .039, label)
            self.box(x+.060, x+.138, y+.055, y+.065, front+.003, front+.007, label, sides=False)

    def panels(self):
        # Walnut diffusion slats over dark fabric, with visible edges at a glancing angle.
        for x in (-.86, 0, .86):
            self.box(x-.39, x+.39, .54, self.h-.10, self.back, self.back+.019, FELT)
            for j in range(10):
                u = x-.352 + .076*j
                color = ('806047','956b48','a17a54','8c6446')[j%4]
                self.box(u, u+.048, .58, self.h-.14, self.back+.019, self.back+.047, color)

    def sign(self):
        """A suspended category sign with raised 0.24 m letters."""
        H, s, gap = .24, .045, .07
        glyph = {'H': .17, 'I': s, '-': .12, 'F': .14}
        width = sum(glyph[c] for c in LETTERS) + gap*(len(LETTERS)-1)
        x = -width/2
        y0, panel_d = SIGN_Y, self.front - SIGN_INSET
        self.box(x-.106, -x+.106, y0-.059, y0+H+.059, panel_d-.035, panel_d, FELT, bottom=True)
        for pin in (-.367, .367):
            self.box(pin-.008, pin+.008, y0+H+.059, self.h, panel_d-.025, panel_d-.009, TRACK)
        d0, d1 = panel_d, panel_d + .018
        for c in LETTERS:
            gw = glyph[c]
            if c == 'H':
                self.box(x, x+s, y0, y0+H, d0, d1, WARM, shade=False)
                self.box(x+gw-s, x+gw, y0, y0+H, d0, d1, WARM, shade=False)
                self.box(x+s, x+gw-s, y0+(H-s)/2, y0+(H+s)/2, d0, d1, WARM, shade=False)
            elif c == 'I':
                self.box(x, x+s, y0, y0+H, d0, d1, WARM, shade=False)
            elif c == '-':
                self.box(x, x+gw, y0+(H-s)/2, y0+(H+s)/2, d0, d1, WARM, shade=False)
            elif c == 'F':
                self.box(x, x+s, y0, y0+H, d0, d1, WARM, shade=False)
                self.box(x+s, x+gw, y0+H-s, y0+H, d0, d1, WARM, shade=False)
                self.box(x+s, x+gw*.8, y0+(H-s)/2+.01, y0+(H+s)/2+.01, d0, d1, WARM, shade=False)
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
        self.records()
        for x in self.speakers:
            self.speaker(x)
        self.track()
        return self.triangles


def build(face, left, right, sill, transom, recess):
    """Draw the scene if this is the surveyed bay. Returns the triangle count, or 0."""
    if not matches(face, left, right):
        return 0
    scene = Scene(face, left, right, sill, transom, recess)
    return scene.build(left, right, sill, transom, recess)


def roof(face, left, right, transom, recess):
    """Rain coverage within the display lining, wholly behind the pane."""
    x, z = face.xz((left+right)/2, recess-DEEP/2)
    return (x, z, DEEP/2, (right-left)/2-JAMB, math.degrees(math.atan2(face.tx, face.tz)), transom)


def roofs():
    """Bake just the fitted corner to read the installed display's overhang."""
    import buildings as art
    from RadlickaCorner import corner

    city = art.City()
    for i, (record, shape) in enumerate(city.parcels):
        if record['id'] == corner.KEY:
            house = art.Building(record, shape, city.parts[i], city, defaultdict(art.Batch))
            house.bake()
            return house.radlicka['display_roofs']
    return []
