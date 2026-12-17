"""A deep, lit bookshop display window on the Stroupežnického front.

Replaces one flat painted pane pair (the KNIHY shop tile, 0.28 m behind the
wall) with real geometry behind the same glass line: a 0.95 m display room,
a timber floor plinth, three shelves of book spines, a low table with
standing and stacked books, two downlights baked into the lining, and small
gilt KNIHY lettering on the glass. Everything sits behind the glazing plane
except the lettering, which lies 4 mm in front of the glass and still inside
the existing recess, so wall contacts and the door do not change.

It only uses batches that the house zone already draws (FacadeLime,
ShopGlass and Showcase), so the material pass count stays the same.
"""

import json
import math
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = json.loads((HERE / 'target.json').read_text(encoding='utf-8'))

ROOM = .95          # design: display depth behind the glass
GLASS = '405763'    # same tint as the existing Showcase glass
LINING = '9c7654'   # design: warm timber lining
SHELF = '5b4331'
GILT = 'c7b089'     # the hotel lettering brass on the same front

# Muted cloth and paper bindings. Original palette, no real covers.
SPINES = ('8a3b2e', '2f4a5c', 'c9b48a', '3f5a3a', '6b2f3f', 'd8cdb3', '41403c',
          'a5733d', '50606b', '9b8f6f', '7c4a2a', 'e3ddc9', '274762')

# 5×5 stroke glyphs in the style of the hotel lettering on the same front.
GLYPHS = {
    'K': ((0, 0, 1, 5), (1, 2, 2, 3), (2, 3, 3, 4), (3, 4, 5, 5), (2, 1, 3, 2), (3, 0, 5, 1)),
    'N': ((0, 0, 1, 5), (4, 0, 5, 5), (1, 3, 2, 4), (2, 2, 3, 3), (3, 1, 4, 2)),
    'I': ((2, 0, 3, 5), (1, 0, 4, 1), (1, 4, 4, 5)),
    'H': ((0, 0, 1, 5), (4, 0, 5, 5), (1, 2, 4, 3)),
    'Y': ((2, 0, 3, 3), (1, 3, 2, 4), (3, 3, 4, 4), (0, 4, 1, 5), (4, 4, 5, 5)),
}


def is_target(section, start, end):
    t = TARGET['module']
    return section == t['edge'] and abs(start-t['u'][0]) < .01 and abs(end-t['u'][1]) < .01


def lining_light(x, y, w, h, spots):
    """Warm falloff from two downlights, baked into vertex colours."""
    energy = .30+.16*y/h
    for lamp in spots:
        fall = h-y-.12
        width = .22+.42*max(0, fall)
        energy += .80*math.exp(-((x-lamp)/width)**2-((fall-.55)/.80)**2)
    return energy


class BookWindow:
    def __init__(self, face, art):
        self.face, self.art = face, art
        self.lit = face.batches['Showcase']
        self.glass = face.batches['ShopGlass']

    def quad(self, batch, pts, color, corners=None):
        if corners is None:
            batch.face([self.face.at(*p) for p in pts], color)
        else:
            batch.face([self.face.at(*p) for p in pts], self.art.WHITE, corners=corners)

    def box(self, a, b, y0, y1, back, front, color, lit=True, under=False):
        """Closed box in the lit Showcase batch, light from above and the front."""
        t = self.art.tint
        q = self.quad
        L = self.lit
        if under:
            q(L, ((a, y0, front), (b, y0, front), (b, y0, back), (a, y0, back)), t(color, 1.0))
        q(L, ((a, y0, front), (a, y1, front), (b, y1, front), (b, y0, front)), t(color, 1.0 if lit else .8))
        q(L, ((a, y1, back), (b, y1, back), (b, y1, front), (a, y1, front)), t(color, 1.12 if lit else .9))
        q(L, ((a, y0, back), (a, y1, back), (a, y1, front), (a, y0, front)), t(color, .78))
        q(L, ((b, y0, front), (b, y1, front), (b, y1, back), (b, y0, back)), t(color, .78))

    def build(self, left, right, sill, head, recess):
        art, tint = self.art, self.art.tint
        back = recess-ROOM
        w, h = right-left, head-sill
        spots = (left+w*.28, left+w*.72)
        # Glass in the existing plane, split at the kept centre mullion.
        mid = (left+right)/2
        for a, b in ((left, mid), (mid, right)):
            self.quad(self.glass, ((a, sill, recess), (a, head, recess), (b, head, recess), (b, sill, recess)), GLASS)
        # Back lining, a grid of baked light.
        xs = [left+w*k/16 for k in range(17)]
        ys = [sill+h*k/6 for k in range(7)]
        for x0, x1 in zip(xs, xs[1:]):
            for y0, y1 in zip(ys, ys[1:]):
                corners = [tint(LINING, lining_light(x, y-sill, w, h, spots))
                           for x, y in ((x0, y0), (x0, y1), (x1, y1), (x1, y0))]
                self.quad(self.lit, ((x0, y0, back), (x0, y1, back), (x1, y1, back), (x1, y0, back)), None, corners)
        # Side returns, ceiling and plinth top.
        self.quad(self.lit, ((left, sill, recess), (left, head, recess), (left, head, back), (left, sill, back)), tint(LINING, .62))
        self.quad(self.lit, ((right, sill, back), (right, head, back), (right, head, recess), (right, sill, recess)), tint(LINING, .62))
        self.quad(self.lit, ((left, head, recess), (right, head, recess), (right, head, back), (left, head, back)), tint('3a3029', .9))
        self.quad(self.lit, ((left, sill, back), (right, sill, back), (right, sill, recess), (left, sill, recess)), tint('6b4a33', 1.05))
        # Downlight cans flush in the ceiling.
        for x in spots:
            self.box(x-.07, x+.07, head-.035, head, back+.38, back+.52, 'ffe7bb', under=True)
        rng = random.Random(TARGET['seed'])
        counts = {'spines': 0, 'table_books': 0}
        # Three shelves on the back lining, filled with spines.
        for k in range(3):
            y = sill+.42+k*.46
            if y+.34 > head-.1:
                break
            self.box(left+.06, right-.06, y-.025, y, back, back+.26, SHELF)
            x = left+.09
            while x < right-.12:
                thick = rng.uniform(.022, .055)
                tall = rng.uniform(.19, .31)
                depth = rng.uniform(.15, .22)
                if rng.random() < .06:
                    x += rng.uniform(.03, .09)  # a gap where a book was sold
                    continue
                light = lining_light(x+thick/2-left, y-sill+tall, w, h, [s-left for s in spots])
                color = tint(rng.choice(SPINES), min(1.25, .55+.55*light))
                self.box(x, x+thick, y, y+tall, back+.01, back+.01+depth, color)
                counts['spines'] += 1
                x += thick+.003
        # A low table behind the glass with standing and stacked books.
        t0, t1 = recess-.62, recess-.18
        top = sill+.34
        self.box(left+.25, right-.25, top-.04, top, t0, t1, '4a3426')
        for x in (left+.3, right-.34):
            self.box(x, x+.04, sill, top-.04, t0+.03, t1-.03, '3c2b20')
        x = left+.38
        while x < right-.55:
            if rng.random() < .5:
                # A small stack, flat.
                y = top
                for _ in range(rng.randint(2, 4)):
                    tw, tt = rng.uniform(.15, .21), rng.uniform(.018, .035)
                    self.box(x, x+tw, y, y+tt, t0+.08, t0+.08+rng.uniform(.2, .26), tint(rng.choice(SPINES), 1.1))
                    y += tt
                    counts['table_books'] += 1
                x += .27
            else:
                # A cover standing on a small easel, facing the street.
                bw, bh = rng.uniform(.14, .19), rng.uniform(.2, .27)
                cover = tint(rng.choice(SPINES), 1.15)
                self.box(x, x+bw, top+.01, top+.01+bh, t1-.06, t1-.04, cover)
                self.box(x+bw*.15, x+bw*.85, top+.01+bh*.55, top+.01+bh*.62, t1-.039, t1-.036, tint('efe8d6', 1.0))
                self.box(x+bw/2-.004, x+bw/2+.004, top, top+bh*.7, t1-.12, t1-.06, '2b2520')
                counts['table_books'] += 1
                x += bw+.1
        # Gilt KNIHY on the glass, a design detail; the category is OSM shop=books.
        pitch = .032
        word = 'KNIHY'
        width = (len(word)*6-1)*pitch
        # Wall U runs right to left for someone facing the wall from the
        # street, so lay the word and each glyph out from the high-U end.
        x0 = (left+right)/2+width/2
        y0 = head-.26
        letters = 0
        for i, ch in enumerate(word):
            for a, b, c, d in GLYPHS[ch]:
                self.face.panel(x0-(i*6+c)*pitch, x0-(i*6+a)*pitch, y0+b*pitch, y0+d*pitch, recess+.004, GILT)
                letters += 1
        counts['lettering_strokes'] = letters
        self.counts = counts
        return counts


def claim(face, section, start, end, left, right, sill, head, recess):
    """Called from streetfront.shopfront. Returns True when it built the window."""
    if not is_target(section, start, end):
        return False
    art = sys.modules[type(face).__module__]
    BookWindow(face, art).build(left, right, sill, head, recess)
    return True
