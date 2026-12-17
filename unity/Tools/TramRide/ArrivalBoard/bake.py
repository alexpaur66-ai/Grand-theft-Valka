"""Bake the production platform displays from original art and the game font."""
import argparse
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
UNITY = HERE.parents[2]
ART = UNITY / 'Assets/PragueDrive/Resources'
sys.path.insert(0, str(UNITY / 'Tools/Smichov'))
from geometry import write_pack


# PlatformScreen row order. Approximate running times appear only while the
# coach is approaching or finishing the scheduled return turnaround.
SCREENS = {
    'Destination': '',
    'Boarding': 'NÁSTUP',
    'AtStop': 'V ZASTÁVCE',
    'Arriving': 'PŘIJÍŽDÍ',
    'PullingIn': 'PŘISTAVUJE SE',
    'Delayed': 'ZDRŽENÍ',
    'OnTrip': 'NA TRASE',
    'OnRequest': 'LZE PŘIVOLAT',
    'Minute': 'cca 1 min',
    'TwoMinutes': 'cca 2 min',
    'ThreeMinutes': 'cca 3 min',
    'MoreThanThreeMinutes': '3+ min',
}


def atlas():
    sheet = Image.new('RGB', (512, 1024), '#11181b')
    title = ImageFont.truetype(str(ART / 'Hud/Barlow-Medium.ttf'), 30)
    status = ImageFont.truetype(str(ART / 'Hud/Barlow-Medium.ttf'), 16)
    for side, destination in enumerate(('NÁDRAŽNÍ', 'ANDĚL')):
        left, top, right, bottom = title.getbbox(destination, anchor='ls')
        if left + 40 < 38 or top + 33 < 3 or right + 40 > 229 or bottom + 33 > 35:
            raise ValueError(f'Clipped destination: {destination}')
        for row, (key, caption) in enumerate(SCREENS.items()):
            face = Image.new('RGB', (240, 56), '#11181b')
            draw = ImageDraw.Draw(face)
            draw.rectangle((1, 1, 238, 54), outline='#233236')
            draw.line((10, 36, 229, 36), fill='#314045')
            # Front of a tram, drawn specifically for this sign.
            icon = '#cfc9b8'
            draw.rounded_rectangle((11, 11, 29, 26), radius=3, fill=icon)
            draw.rectangle((14, 13, 26, 19), fill='#11181b')
            draw.point((15, 23), fill='#11181b')
            draw.point((25, 23), fill='#11181b')
            draw.line((15, 27, 12, 30), fill=icon, width=2)
            draw.line((25, 27, 28, 30), fill=icon, width=2)
            draw.text((40, 33), destination, font=title, fill='#eae3cf', anchor='ls')
            if caption:
                left, top, right, bottom = status.getbbox(caption, anchor='ls')
                if left + 12 < 10 or top + 51 < 36 or right + 12 > 229 or bottom + 51 > 54:
                    raise ValueError(f'Clipped status: {caption}')
                ink = '#e9bb69' if key in ('Boarding', 'Delayed') else '#d8bd8e'
                if key == 'Boarding':
                    draw.rounded_rectangle((8, 38, 81, 53), radius=2, fill='#32291d')
                draw.text((12, 51), caption, font=status, fill=ink, anchor='ls')
            padded = Image.fromarray(np.pad(np.asarray(face), ((8, 8), (8, 8), (0, 0)), mode='edge'))
            sheet.paste(padded, (side * 256, row * 72))
    return sheet


class Batch:
    def __init__(self, name, part, texture=''):
        self.name = name
        self.part = part
        self.texture = texture
        self.points = []
        self.normals = []
        self.colors = []
        self.uv = []
        self.indices = []

    def face(self, points, outward, color, uv=None):
        start = len(self.points)
        self.points.extend(points)
        a, b, c = np.array(points[:3])
        normal = np.cross(b - a, c - a)
        normal /= np.linalg.norm(normal)
        reverse = np.dot(normal, outward) < 0
        self.normals.extend([(-normal if reverse else normal)] * len(points))
        self.colors.extend([tuple(bytes.fromhex(color)) + (255,)] * len(points))
        if uv is not None:
            self.uv.extend(uv)
        for i in range(1, len(points) - 1):
            abc = (start, start+i, start+i+1)
            self.indices.extend(abc[::-1] if reverse else abc)

    def cylinder(self, low, high, radius, color):
        sides = np.linspace(0, 2*np.pi, 13)[:-1]
        rim = [(radius*np.cos(a), radius*np.sin(a)) for a in sides]
        for i, (x, z) in enumerate(rim):
            a, b = rim[(i+1) % len(rim)]
            self.face([(x, low, z), (a, low, b), (a, high, b), (x, high, z)], (x+a, 0, z+b), color)
        self.face([(x, high, z) for x, z in rim], (0, 1, 0), color)

    def pack(self):
        return dict(name=self.name, part=self.part, positions=self.points, normals=self.normals,
                    uvs=self.uv or None, colors=self.colors, indices=self.indices, texture=self.texture,
                    mode='unlit' if self.texture else 'solid', metallic=0 if self.texture else .06,
                    smoothness=.23 if self.texture else .31)


def body():
    case = Batch('Powder-coated case', 'Case')
    y, w, h, depth = 2.085, .28, .10, .049
    # Both faces sit within a clipped-corner powder-coated case.
    cut = .018
    ring = [(-w+cut, -h), (w-cut, -h), (w, -h+cut), (w, h-cut),
            (w-cut, h), (-w+cut, h), (-w, h-cut), (-w, -h+cut)]
    for i, (x, dy) in enumerate(ring):
        q, dh = ring[(i+1) % len(ring)]
        case.face([(x,y+dy,-depth), (q,y+dh,-depth), (q,y+dh,depth), (x,y+dy,depth)],
                  (dh-dy, x-q, 0), '415055' if dy > 0 and dh > 0 else '303b3e')
    for sign in (-1, 1):
        case.face([(x, y+dy, sign*depth) for x,dy in ring], (0, 0, sign), '2a3336')

    face = Batch('Double-sided passenger information', 'Screen', 'Transit/PlatformDisplay')
    for sign in (-1, 1):
        x = .261 * -sign
        z = (depth + .001) * sign
        face.face([(-x,y-.084,z), (x,y-.084,z), (x,y+.084,z), (-x,y+.084,z)],
                  (0, 0, sign), 'ffffff', [(0,0), (1,0), (1,1), (0,1)])

    stand = Batch('Nádražní mount', 'Stand')
    stand.cylinder(-.025, 1.997, .038, '526164')
    stand.cylinder(-.015, .095, .056, '394548')
    stand.cylinder(1.945, 2.017, .044, '394548')
    return [b.pack() for b in (case, face, stand)]


def bake(folder):
    source = (ART.parent / 'Transit/PlatformBoard.cs').read_text(encoding='utf-8')
    rows = re.search(r'enum PlatformScreen\s*\{(.*?)\}', source, re.S).group(1)
    if tuple(row.strip() for row in rows.split(',')) != tuple(SCREENS):
        raise ValueError('The atlas rows do not match PlatformScreen')
    folder.mkdir(parents=True, exist_ok=True)
    atlas().save(folder / 'PlatformDisplay.png', optimize=True)
    write_pack(folder / 'PlatformBoard.bytes', body())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--out', type=Path, default=ART / 'Transit')
    args = parser.parse_args()
    if not args.check:
        bake(args.out)
        return
    with TemporaryDirectory() as folder:
        folder = Path(folder)
        bake(folder)
        for copy in sorted(folder.iterdir()):
            original = ART / 'Transit' / copy.name
            if copy.suffix == '.png':
                same = Image.open(copy).tobytes() == Image.open(original).tobytes()
            else:
                same = copy.read_bytes() == original.read_bytes()
            if not same:
                raise SystemExit(f'Stale platform asset: {copy.name}')
    print('Production platform display assets reproduce.')


if __name__ == '__main__':
    main()
