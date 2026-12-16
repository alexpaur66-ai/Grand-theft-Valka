"""Offline before/after views of the DomovyEdge pass (not Unity captures).

    python3 unity/Tools/Smichov/DomovyEdge/views.py            # write views/*.jpg
    python3 unity/Tools/Smichov/DomovyEdge/views.py --only gate

Uses the numpy rasterizer from Domovy/views.py: baked PD01 packs with their
textures and vertex colours, flat sun shading and haze, no shadows,
reflections or lightmaps. Both halves include Smichov/Domovy. The left half
omits DomovyEdge.bytes, the right half includes it.
"""
import argparse
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / 'Domovy'))
from geometry import RES  # noqa: E402
import domovy  # noqa: E402
import views as base  # noqa: E402  (Domovy/views.py)
import edge  # noqa: E402

OUT = HERE / 'views'

# name: (description, eye x, z, eye height, compass yaw, pitch, hfov)
VIEWS = {
    'stairhead': ('On foot on the Stroupežnického pavement north of E1, looking south', (-36.4, -355.5), 1.6, 165, -6, 62),
    'stairhead-e2': ('On foot west of E2, looking east past the metro sign', (-45.8, -422.0), 1.6, 81, -5, 65),
    'stairhead-road': ('Eye height in a car on Stroupežnického, looking south-west at E1', (-23.6, -352.0), 1.1, 200, -3, 62),
    'gate': ('On foot on the Za Ženskými domovy pavement, looking up the south drive', (-60.2, -428.0), 1.6, 352, 4, 62),
    'stands': ('On foot on the north court path, looking south-east at the cycle stands', (-73.5, -367.5), 1.6, 120, -5, 62),
    'court': ('On foot at the Ostrovského end of the centre path, looking into the north court', (-81.2, -348.6), 1.6, 186, -8, 70),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--only', help='comma-separated view names')
    args = parser.parse_args()
    names = args.only.split(',') if args.only else list(VIEWS)
    ground = domovy.Ground()
    before, after = base.scene([domovy.PACK]), base.scene([domovy.PACK, edge.PACK])
    OUT.mkdir(exist_ok=True)
    for name in names:
        text, (x, z), height, yaw, pitch, fov = VIEWS[name]
        y, _ = ground.height([x], [z])
        position = [x, float(y[0]) + height, z]
        halves = []
        for label, batches in (('before', before), ('with DomovyEdge', after)):
            image, _ = base.render(base.camera(position, yaw, pitch, fov, (640, 360)), batches)
            tile = Image.fromarray((image*255 + .5).astype(np.uint8))
            draw = ImageDraw.Draw(tile)
            draw.rectangle((0, 0, 640, 15), fill=(20, 20, 20))
            draw.text((4, 2), f'Offline geometry check · {label} · {name}', fill=(255, 255, 255))
            halves.append(tile)
        pair = Image.new('RGB', (1280, 360))
        pair.paste(halves[0], (0, 0))
        pair.paste(halves[1], (640, 0))
        pair.save(OUT / f'{name}.jpg', quality=82)
        print(name, text, [round(v, 2) for v in position], yaw)


if __name__ == '__main__':
    main()
