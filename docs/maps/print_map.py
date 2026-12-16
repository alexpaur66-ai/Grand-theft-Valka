#!/usr/bin/env python3
"""Print Smichov-drive.html as a PNG and a linked PDF, offline.

Run python3 docs/maps/print_map.py docs/maps/Smichov-drive.html with Noto Sans, Noto
Sans Mono, Inkscape and PyMuPDF installed.  The map data, per-street distances,
terrain source links and elevation chart come from the embedded HTML dataset.
"""
from bisect import bisect_right
from html import escape
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import fitz


def read_map(path):
    raw = path.read_text(encoding='utf-8').split('const data=', 1)[1].split(';\nconst $=', 1)[0]
    data = json.loads(raw)
    assert len(data['route']) == 183 and data['junctions'][-1] == [182, 'K Závěrce']
    return data


paper = '#0a171f'
text = '#fff8e9'
grey = '#b3cbcf'
axis = '#334f5a'
panel = '#102430'
gold = '#ffc14d'
mint = '#72e4ce'
ink = '#081921'
body = 'Noto Sans'
mono = 'Noto Sans Mono'


class DriveMap:
    def __init__(self, data):
        self.data = data
        self.route = data['route']
        self.distances = [p['s_m'] for p in self.route]
        self.names = dict(data['junctions'])
        self.climb = next(k for k, v in self.names.items() if v == 'Na Konvářce')
        self.net = self.route[-1]['y'] - self.route[0]['y']
        self.s = ['<svg xmlns="http://www.w3.org/2000/svg" width="1536" height="1110">']
        self.emit = self.s.append

    def label(self, x, y, title, height, color=text, anchor='start', weight=700,
              font=body, tracking=0, halo=0):
        if halo > 0:
            self.label(x, y, title, height, color, anchor, weight, font, tracking, -halo)
        stroke = f' stroke="{paper}" stroke-linejoin="round" stroke-width="{-halo}"' if halo < 0 else ''
        self.emit(f'<text x="{x}" y="{y}" fill="{color}" font-family="{font}" font-weight="{weight}" '
                  f'font-size="{height}" text-anchor="{anchor}" letter-spacing="{tracking}"{stroke}>{escape(title)}</text>')

    def heading(self, x, y, title, color=text, anchor='start'):
        self.label(x, y, title, 14, color, anchor, font=mono, tracking=1.2)

    def dot(self, x, y, color, radius=5.5):
        self.emit(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{radius}" fill="{color}" stroke="{ink}" stroke-width="3"/>')

    @staticmethod
    def path(coords):
        return 'M' + ' '.join(f'{x:.2f},{y:.2f}' for x, y in coords)

    def line(self, coords, color=axis, width=1, more=''):
        self.emit(f'<path d="{self.path(coords)}" stroke="{color}" stroke-width="{width}" fill="none" '
                  f'stroke-linejoin="round" stroke-linecap="round" {more}/>')

    def header(self):
        self.emit(f'<rect width="1536" height="1110" fill="{paper}"/>')
        for i, col in enumerate(['#ff623e', '#ff9138', gold]):
            self.emit(f'<path d="M{46+i*15} 57 l5 -15 h11 l-5 15 Z" fill="{col}"/>')
        self.heading(105, 55, 'PRAGUE DRIVE / SMÍCHOV · PRAHA 5', gold)
        self.label(44, 119, 'Anděl to Pod Děvínem', 54, tracking=-1.8)
        fields = [(900, 'ROUTE LENGTH', f'{self.distances[-1]/1000:.2f} km'),
                  (1115, 'NET RISE', f'+{self.net:.1f} m'),
                  (1315, 'MAPPED POINTS', str(len(self.route)))]
        for x, key, val in fields:
            self.heading(x, 65, key, grey)
            self.label(x, 116, val, 40, tracking=-1)
        self.line([(48, 149), (1488, 149)])
        self.heading(48, 186, '01  THE WHOLE DRIVE')
        self.heading(682, 186, 'NORTH UP', grey, 'end')
        self.heading(718, 186, '02  THE FINAL CLIMB')
        self.heading(1486, 186, 'DETAIL', grey, 'end')

    def arrow(self, at, pts, factor):
        j = bisect_right(self.distances, at)
        i = j-1
        ratio = (at-self.distances[i])/(self.distances[j]-self.distances[i])
        x0, y0 = pts[i]
        x1, y1 = pts[j]
        x, y = x0+(x1-x0)*ratio, y0+(y1-y0)*ratio
        angle = math.degrees(math.atan2(y1-y0, x1-x0))
        self.emit(f'<g transform="translate({x} {y}) rotate({angle}) scale({factor})">')
        shape = [(-3.5,-5.6), (2.5,0), (-3.5,5.6)]
        self.line(shape, ink, 10)
        self.line(shape, gold if i < self.climb else mint, 4.5)
        self.emit('</g>')

    def atlas(self, detail):
        if detail:
            left, top, w, h = 718, 205, 770, 495
            tx, ty, scale, grid, key = 1142, -1320, 1.0, 100, 'detail'
        else:
            left, top, w, h = 48, 205, 636, 780
            tx, ty, scale, grid, key = 392, 258, .34, 250, 'overall'
        rect = f'<rect x="{left}" y="{top}" width="{w}" height="{h}" rx="15"/>'
        self.emit(f'<defs><clipPath id="{key}">{rect}</clipPath></defs>')
        self.emit(f'<g clip-path="url(#{key})"><g fill="{panel}">{rect}</g>')
        right, bottom = left+w, top+h

        def project(x, z):
            return tx+x*scale, ty-z*scale

        def visible(coords):
            xx, yy = zip(*coords)
            return max(xx)+10 > left and min(xx)-10 < right and max(yy)+10 > top and min(yy)-10 < bottom

        # Plan grid and ground layers. All 2D map features are projected in metres.
        for i in range(-26, 10):
            x, y = project(i*grid, i*grid)
            if left < x < right:
                self.line([(x, top), (x, bottom)], '#213a44')
            if top < y < bottom:
                self.line([(left, y), (right, y)], '#213a44')
        for kind, color in [('landuse', '#163433'), ('buildings', '#2e4955' if detail else '#233f4b')]:
            for obj in self.data[kind]:
                if kind == 'landuse' and obj['kind'] not in ('grassland', 'grass', 'scrub', 'garden', 'forest',
                                                             'village_green', 'park', 'playground', 'allotments', 'meadow'):
                    continue
                polygon = ''
                for ring in [obj['outline'], *obj.get('holes', [])]:
                    pts = [project(x, z) for x, z in zip(ring[::2], ring[1::2])]
                    if not visible(pts) and not polygon:
                        break
                    polygon += self.path(pts)+'Z'
                if polygon:
                    self.emit(f'<path d="{polygon}" fill="{color}" fill-rule="evenodd"/>')
        for road in self.data['roads']:
            if road['tunnel']:
                continue
            if road['kind'] == 'major_road':
                width = 6.5
            elif road['kind'] == 'minor_road':
                width = 1.7 if road['detail'] == 'service' else 3.5
            elif road['detail'] == 'pedestrian':
                width = 2.5
            else:
                continue
            pts = [project(x, z) for x, z in road['xz']]
            if pts and visible(pts):
                self.line(pts, '#3e5c68' if detail else '#385361', max(.75, width*scale))
        pts = [project(p['x'], p['z']) for p in self.route]
        self.line(pts, ink, 13 if detail else 11)
        self.line(pts[:self.climb+1], gold, 6.5 if detail else 5.5)
        self.line(pts[self.climb:], mint, 6.5 if detail else 5.5)
        for s in ([1990, 2160, 2510, 2790, 3015, 3160] if detail else [45, 434, 688, 1640, 1950, 2880]):
            self.arrow(s, pts, 1.05 if detail else .96)
        if detail:
            labels = [(182, 900, 250, 'end'), (168, 1168, 282, 'start'), (162, 1080, 374, 'end'),
                      (96, 1315, 475, 'start'), (137, 885, 650, 'end'), (146, 863, 562, 'end')]
            self.label(1331, 375, 'Křížová', 18, gold, halo=5)
            self.label(784, 454, 'DÍVČÍ HRADY', 14, '#99bbb9', font=mono, tracking=1.2, halo=4)
        else:
            labels = [(0, 465, 242, 'start'), (17, 252, 285, 'end'), (31, 414, 388, 'start'),
                      (41, 226, 497, 'end'), (61, 512, 589, 'start'), (96, 499, 882, 'start'),
                      (137, 218, 945, 'end'), (182, 202, 794, 'end')]
            self.heading(100, 442, 'SMÍCHOV', '#80a19f')
            self.heading(108, 645, '← RADLICE', '#80a19f')
            self.heading(525, 733, 'PRAHA 5', '#80a19f')
        for i, x, y, anchor in labels:
            px, py = pts[i]
            color = gold if i < self.climb else mint
            dx = 1 if anchor == 'end' else -1
            self.line([(px, py), (x+dx*25, py), (x+dx*11, y-5)], color, 1.4)
            self.dot(px, py, color)
            self.label(x, y, self.names[i], 17 if detail else 21, anchor=anchor, halo=5)
            if not detail:
                self.label(x, y+23, f'{self.distances[i]/1000:.2f} km', 15, color, anchor, halo=4)
        span, x, y = (100, 1298, 669) if detail else (200, 539, 954)
        x1, mid = x+span*scale, x+span*.5*scale
        self.line([(x, y-6), (x, y), (x1, y), (x1, y-6)], text, 1.4)
        self.line([(mid, y-5), (mid, y)], text, 1.4)
        self.label(x1+10, y+4, f'{span} m', 14, grey, weight=500)
        self.emit('</g>')

    def chart(self):
        self.heading(718, 745, '03  THE ELEVATION PROFILE')
        self.heading(1486, 745, 'METRES ABOVE ANDĚL', grey, 'end')
        sx = lambda s: 722 + 716*s/self.distances[-1]
        sy = lambda y: 952 - 157*y/100
        for height in range(0, 101, 25):
            y = sy(height)
            self.line([(sx(0), y), (1438, y)])
            self.label(1452, y+5, str(height), 15, grey)
        for km in range(4):
            x = sx(km*1000)
            self.line([(x, sy(0)), (x, sy(100))], more='stroke-dasharray="2 6"')
            self.label(x, sy(0)+24, f'{km} km', 15, grey, 'middle' if km else 'start', weight=500)
        profile = [(sx(p['s_m']), sy(p['y'])) for p in self.route]
        for pts, color in [(profile[:self.climb+1], gold), (profile[self.climb:], mint)]:
            polygon = pts + [(pts[-1][0], sy(0)), (pts[0][0], sy(0))]
            self.emit(f'<path d="{self.path(polygon)}Z" fill="{color}" opacity=".13"/>')
            self.line(pts, color, 4)
        for idx, name, offset, anchor in [(0, 'Anděl', 2, 'start'), (self.climb, 'Na Konvářce', -10, 'end'),
                                          (146, 'Kroupova', -9, 'end'), (-1, f'+{self.net:.1f} m', -11, 'end')]:
            x, y = profile[idx]
            color = mint if idx else gold
            self.dot(x, y, color, 6)
            self.label(x+offset, y-(20 if idx == -1 else 14), name, 16, color, anchor, halo=4)

    def footer(self):
        self.line([(48, 1012), (1488, 1012)])
        self.label(48, 1048, '© OpenStreetMap contributors · ODbL 1.0', 18)
        self.label(48, 1077, 'openstreetmap.org/copyright  ·  Game map only. Access rules are omitted.', 16, grey, weight=500)
        self.label(1488, 1048, 'Terrain from ČÚZK, 2026 · DMR 5G · CC BY 4.0', 18, anchor='end')
        self.label(1488, 1077, 'Heights sampled and smoothed  ·  cuzk.gov.cz  ·  creativecommons.org/licenses/by/4.0',
                   16, grey, 'end', weight=500)

    def draw(self):
        self.header()
        self.atlas(False)
        self.atlas(True)
        self.chart()
        self.footer()
        return '\n'.join(self.s + ['</svg>'])

    def link_pdf(self, src, out):
        terrain = self.data['terrain']
        links = {'OpenStreetMap contributors': self.data['attribution'], 'openstreetmap.org/copyright': self.data['attribution'],
                 'ODbL 1.0': self.data['license'], 'ČÚZK, 2026': terrain['terms'], 'DMR 5G': terrain['metadata'],
                 'CC BY 4.0': terrain['license'], 'creativecommons.org/licenses/by/4.0': terrain['license'], 'cuzk.gov.cz': terrain['terms']}
        with fitz.open(src) as pdf:
            page = pdf[0]
            for token, uri in links.items():
                found = page.search_for(token)
                assert len(found) == 1, (token, found)
                page.insert_link(dict(kind=fitz.LINK_URI, uri=uri, **{'from': found[0]}))
            pdf.set_metadata({'title': 'Prague Drive · Anděl to Pod Děvínem',
                              'subject': self.data['source'] + ' · ' + terrain['credit'] + ' · ' + self.data['vertical']})
            pdf.save(str(out), garbage=4, deflate=True, no_new_id=True)


def print_map(path):
    art = DriveMap(read_map(path))
    with tempfile.TemporaryDirectory() as tmp:
        svg = Path(tmp) / 'route.svg'
        pdf = Path(tmp) / 'route.pdf'
        svg.write_text(art.draw(), encoding='utf-8')
        opts = {'env': dict(os.environ, SOURCE_DATE_EPOCH='1797379200'), 'check': True}
        subprocess.run(['inkscape', str(svg), f'--export-filename={pdf}'], **opts)
        art.link_pdf(pdf, path.with_suffix('.pdf'))
        subprocess.run(['inkscape', str(svg), '--export-width=1920',
                        f'--export-filename={path.with_suffix(".png")}'], **opts)


if __name__ == '__main__':
    print_map(Path(sys.argv[1]))
