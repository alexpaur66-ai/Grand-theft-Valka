"""Paired view of views.csv: live vs replayed joints for each recorded slot.

Usage: python3 -I views.py [views.csv] [views.png]   (needs Pillow)
Each panel is one resident seen from the side (world X across, Y up), with the
live pose as black rings and the replayed pose (interpolated between 30 Hz samples)
as red dots. The last point is the umbrella grip.
"""
import csv
import math
import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))


def main(src, dst):
    slots = {}
    with open(src, newline="") as f:
        for row in csv.DictReader(f):
            key = (int(row["slot"]), int(row["resident"]))
            slots.setdefault(key, {"live": [], "replay": []})[row["source"]].append(
                (float(row["x"]), float(row["y"]), float(row["z"])))
    keys = sorted(slots)
    w, h = 180, 260
    img = Image.new("RGB", (w * max(1, len(keys)), h + 30), "white")
    d = ImageDraw.Draw(img)
    for n, key in enumerate(keys):
        live, rep = slots[key]["live"], slots[key]["replay"]
        cx = sum(p[0] for p in live[:-1]) / (len(live) - 1)
        base = min(p[1] for p in live[:-1])
        err = max(math.dist(a, b) for a, b in zip(live[:-1], rep[:-1]))
        for pts, colour, r, fill in ((live, (0, 0, 0), 4, False), (rep, (210, 30, 30), 2, True)):
            for x, y, _ in pts:
                px = n * w + w / 2 + (x - cx) * 100
                py = h - 10 - (y - base) * 100
                box = (px - r, py - r, px + r, py + r)
                d.ellipse(box, fill=colour) if fill else d.ellipse(box, outline=colour)
        d.text((n * w + 6, h + 4), f"slot {key[0]} id {key[1]}  {err * 1000:.1f} mm", fill=(0, 0, 0))
        d.line((n * w, 0, n * w, h + 30), fill=(200, 200, 200))
    img.save(dst)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "views.csv"),
         sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "views.png"))
