"""Compare the old opaque and installed low-alpha instrument lenses offline."""
import argparse
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from assembly import HERE, batches
import raster
import scene
from seat_views import camera


def lens_panel():
    _, cabin = batches()
    lens = next(batch for batch in cabin if batch['name'] == 'Glass')
    alpha = float(lens['colors'][0,3]) / 255.
    sc = scene.assemble(kmh=47, fuel=.68, temp=.42, include_body=False, cabin_batches=cabin)
    cam = camera(16, 9, 3., pitch=14.)
    solid = sc['kind'] != 1
    pane = sc['kind'] == 1
    rgb, depth, _ = raster.rasterize(cam, sc['tri'][solid], sc['col'][solid], unlit=sc['kind'][solid] == 2)
    left = rgb.copy()
    right = rgb.copy()
    mask = raster.blend_glass(cam, sc['tri'][pane], sc['col'][pane], left, depth, alpha=1.)
    # At the near-normal dashboard angle the shader scales opacity by 1.30.
    raster.blend_glass(cam, sc['tri'][pane], sc['col'][pane], right, depth, alpha=1.30*alpha)
    yy, xx = np.where(mask)
    bounds = (xx.min()-35, yy.min()-38, xx.max()+36, yy.max()+39)
    return [Image.fromarray(image.astype('u1')).crop(bounds) for image in (left, right)], alpha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    panels, alpha = lens_panel()
    width, height = (value*2 for value in panels[0].size)
    result = Image.new('RGB', (width*2+54, height+123), '#182028')
    draw = ImageDraw.Draw(result)
    fonts = HERE.parents[2]/'Assets/PragueDrive/Resources/Hud'
    heading = ImageFont.truetype(str(fonts/'BarlowCondensed-SemiBold.ttf'), 34)
    label = ImageFont.truetype(str(fonts/'Barlow-Medium.ttf'), 20)
    draw.text((18,10), 'Saloon instrument lenses', font=heading, fill='#f5f1e8')
    values = ('Previous vertices · alpha 255', f'Installed vertices · alpha {round(alpha*255)}')
    for x, panel, name in zip((18, width+36), panels, values):
        draw.text((x,58), name, font=label, fill='#e1ddda')
        result.paste(panel.resize((width,height), Image.Resampling.NEAREST), (x,90))
    draw.text((18,height+97), 'Same cabin and camera · offline lens blend', font=label, fill='#b4c2ca')
    args.out.parent.mkdir(parents=True, exist_ok=True)
    result.save(args.out)


if __name__ == '__main__':
    main()
