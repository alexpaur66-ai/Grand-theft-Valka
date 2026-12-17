"""Offline before/after views of the threshold cluster (not Unity captures).

    python3 -I unity/Tools/Smichov/DomovyThreshold/views.py     # about 1 minute, writes views/*.jpg

Uses the numpy rasterizer from Domovy/views.py: flat sun shading, haze, no
shadows, reflections, lightmaps or night lighting. The left half is the
current main packs. The right half swaps Domovy.bytes for the recipe bake
and adds DomovyThreshold.bytes. The dusk half darkens the right image and
draws the lamp batch at full brightness: a placement check, not a lighting
preview.
"""
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / 'Domovy'))
sys.path.insert(0, str(HERE))
import domovy as D  # noqa: E402
import views as base  # noqa: E402  (Domovy/views.py)
import recipe  # noqa: E402
import threshold as T  # noqa: E402

OUT = HERE / 'views'
SIZE = (640, 360)


def eyes(cluster):
    f, u = cluster.face, cluster.u
    stop = T.node('bus stop W')['xz']
    return {
        'kerb': ('From the stop W kerb strip, looking west across the verge', (-18.3, stop[1])),
        'north': ('On the Stroupežnického pavement, walking south toward the stop', tuple(f.xz(u + 14, 2.0))),
        'near': ('On the pavement in front of the door', tuple(f.xz(u - 3.5, 4.0))),
    }


def main():
    batches, result, layer, cluster = T.generate()
    patched = recipe.patched_batches(result['recipe'])
    extra = [D.RES / 'DomovyEdge.bytes', D.RES / 'DomovyLife.bytes']
    before = base.scene([D.PACK, *extra])
    after = base.scene(extra) + patched + batches
    lamp_names = {b['name'] for b in batches if 'lamp' in b['name']}
    OUT.mkdir(exist_ok=True)
    f, u, g = cluster.face, cluster.u, cluster.ground
    for name, (text, (x, z)) in eyes(cluster).items():
        y, _ = layer.ground.height([x], [z])
        eye = np.array([x, float(y[0]) + 1.6, z])
        target = np.array(f.at(u, g + 1.9, 0.))
        v = target - eye
        yaw = float(np.degrees(np.arctan2(v[0], v[2])))
        pitch = float(np.degrees(np.arctan2(v[1], np.hypot(v[0], v[2]))))
        cam = base.camera(eye, yaw, pitch, 55, SIZE)
        tiles = []
        img_after, depth = base.render(cam, after)
        lit = base.render(cam, after + [dict(b, colors=np.tile([255, 0, 255, 255], (len(b['positions']), 1)).astype(np.uint8))
                                         for b in batches if b['name'] in lamp_names])[0]
        lamp_mask = np.abs(lit - img_after).sum(-1) > .3
        dusk = img_after * np.array([.16, .17, .24])
        dusk[lamp_mask] = (1., .94, .80)
        for label, img in (('current main', base.render(cam, before)[0]), ('with threshold', img_after),
                           ('dusk placement', dusk)):
            tile = Image.fromarray((np.clip(img, 0, 1) * 255 + .5).astype(np.uint8))
            draw = ImageDraw.Draw(tile)
            draw.rectangle((0, 0, SIZE[0], 15), fill=(20, 20, 20))
            draw.text((4, 2), f'Offline geometry check · {label} · {name}', fill=(255, 255, 255))
            tiles.append(tile)
        out = Image.new('RGB', (SIZE[0] * 3, SIZE[1]))
        for i, tile in enumerate(tiles):
            out.paste(tile, (i * SIZE[0], 0))
        out.save(OUT / f'{name}.jpg', quality=85)
        print(name, text)


if __name__ == '__main__':
    main()
