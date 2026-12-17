"""Original study views of the Radlická wall foot. For the installed Vulkan
comparisons see README.md.

    python3 -B unity/Tools/Smichov/RadlickaEdge/views.py            # write views/*.jpg
    python3 -B unity/Tools/Smichov/RadlickaEdge/views.py --only car

Uses the numpy rasterizer from Domovy/views.py: baked PD01 packs with their
textures and vertex colours, flat sun shading and haze, no shadows,
reflections or lightmaps. Both halves include Smichov/Domovy and the street
packs that Domovy/views.py loads. The right half adds RadlickaEdge.bytes.
"""
import argparse
import math
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / 'Domovy'))
sys.path.insert(0, str(HERE))
import domovy  # noqa: E402
import views as base  # noqa: E402  (Domovy/views.py)
import radlicka_edge as layer  # noqa: E402

OUT = HERE / 'views'
STUDY = HERE / 'RadlickaEdge.bytes'

# name: (description, eye (u, d) on wall 17, eye height, target (u, d, height above ground), hfov)
VIEWS = {
    'pavement': ('On foot on the Radlická pavement, looking across the lawn at the south end',
                 (57.0, 10.6), 1.6, (53.0, 0.0, .6), 62),
    'wall-foot': ('On foot on the strip beside the wall, looking north along the socle',
                  (63.0, 2.2), 1.6, (50.0, 0.0, .3), 62),
    'car': ('Driver eye height in the kerb lane, looking at the south end',
            (44.0, 14.5), 1.1, (56.0, 0.0, 1.2), 62),
}


def pose(ground, f, eye, height, target):
    ex, ez = f.xz(*eye)
    tx, tz = f.xz(target[0], target[1])
    ey = float(ground.height([ex], [ez])[0][0]) + height
    ty = float(ground.height([tx + f.n[0]*.3], [tz + f.n[1]*.3])[0][0]) + target[2]
    dx, dz = tx - ex, tz - ez
    yaw = math.degrees(math.atan2(dx, dz))
    pitch = math.degrees(math.atan2(ty - ey, math.hypot(dx, dz)))
    return [float(ex), ey, float(ez)], yaw, pitch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--only', help='comma-separated view names')
    args = parser.parse_args()
    names = args.only.split(',') if args.only else list(VIEWS)
    ground, f = domovy.Ground(), layer.face()
    if not STUDY.is_file():
        raise SystemExit('Missing original RadlickaEdge study pack')
    before, after = base.scene([domovy.PACK]), base.scene([domovy.PACK, STUDY])
    OUT.mkdir(exist_ok=True)
    for name in names:
        text, eye, height, target, fov = VIEWS[name]
        position, yaw, pitch = pose(ground, f, eye, height, target)
        halves = []
        for label, batches in (('before', before), ('with RadlickaEdge', after)):
            image, _ = base.render(base.camera(position, yaw, pitch, fov, (640, 360)), batches)
            tile = Image.fromarray((image*255 + .5).astype(np.uint8))
            draw = ImageDraw.Draw(tile)
            draw.rectangle((0, 0, 640, 15), fill=(20, 20, 20))
            draw.text((4, 2), f'Offline geometry check · {label} · {name}', fill=(255, 255, 255))
            halves.append(tile)
        pair = Image.new('RGB', (1280, 360))
        pair.paste(halves[0], (0, 0))
        pair.paste(halves[1], (640, 0))
        pair.save(OUT / f'{name}.jpg', quality=88)
        print(name, [round(v, 2) for v in position], round(yaw, 1), round(pitch, 1), '·', text)


if __name__ == '__main__':
    main()
