"""Original proof sheet shown on the Anděl desk when no print exists yet.

Deterministic, procedural, no photographs or fonts: three film strips of two
frames each with sprocket holes, edge ticks for frame numbers and abstract
roof-line silhouettes. Aspect matches the sheet (0.22 x 0.28 m).

    python3 -B unity/Tools/Flats/CityDesk/proof_strip.py [--check]
"""
import argparse
import hashlib
import io
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'CityDeskProof.png')
W, H = 352, 448          # 0.22 x 0.28 m at 1600 px/m


def render():
    rng = np.random.default_rng(500)
    img = np.full((H, W, 3), (236, 230, 214), np.uint8)       # paper
    strip_h = 128
    for s in range(3):
        y0 = 24 + s * (strip_h + 16)
        img[y0:y0 + strip_h, 12:W - 12] = (34, 31, 28)        # film base
        for x in range(18, W - 18, 14):                       # sprockets
            img[y0 + 5:y0 + 11, x:x + 7] = (210, 204, 190)
            img[y0 + strip_h - 11:y0 + strip_h - 5, x:x + 7] = (210, 204, 190)
        for f in range(2):
            n = s * 2 + f
            fx0, fy0 = 22 + f * 158, y0 + 16
            fw, fh = 150, 96
            yy, xx = np.mgrid[0:fh, 0:fw]
            sky = 150 + 70 * (1 - yy / fh) + 6 * np.sin(xx / 9.0 + n)
            frame = np.repeat(sky[..., None], 3, 2)
            # Abstract roof line: stepped blocks with pitched tops.
            x = 0
            while x < fw:
                bw = int(rng.integers(14, 34))
                bh = int(rng.integers(26, 70))
                pitch = int(rng.integers(0, 12))
                for i in range(bw):
                    top = fh - bh - (pitch - abs(i - bw // 2) * pitch // max(1, bw // 2))
                    frame[max(0, top):, x + i if x + i < fw else fw - 1] = 70 + 10 * (n % 3)
                x += bw
            frame[fh - 8:] = 55
            img[fy0:fy0 + fh, fx0:fx0 + fw] = np.clip(frame, 0, 255).astype(np.uint8)
            for k in range(n + 1):                             # frame number ticks
                img[y0 + strip_h - 14:y0 + strip_h - 12, fx0 + 4 + 5 * k:fx0 + 7 + 5 * k] = (226, 180, 70)
    # Grease-pencil circle on frame 4 (the pick).
    cy, cx, r = 24 + (strip_h + 16) + 16 + 48, 180 + 75, 62
    yy, xx = np.mgrid[0:H, 0:W]
    ring = np.abs(np.hypot(yy - cy, (xx - cx) * .78) - r) < 1.6
    img[ring] = (196, 48, 40)
    return Image.fromarray(img, 'RGB')


def png_bytes():
    buf = io.BytesIO()
    render().save(buf, 'PNG')
    return buf.getvalue()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    data = png_bytes()
    if a.check:
        ok = os.path.exists(OUT) and open(OUT, 'rb').read() == data
        print(('current ' if ok else 'STALE   ') + 'CityDeskProof.png ' + hashlib.sha256(data).hexdigest()[:12])
        return 0 if ok else 1
    with open(OUT, 'wb') as f:
        f.write(data)
    print(len(data), hashlib.sha256(data).hexdigest())
    return 0


if __name__ == '__main__':
    sys.exit(main())
