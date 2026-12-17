"""Use the original tram's board layout for the return and empty runs."""
import argparse
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ART = Path(__file__).resolve().parents[3] / 'Assets/PragueDrive/Resources'


def render(destination, empty):
    with Image.open(ART / 'Transit/Boards.png') as source:
        image = source.convert('RGB')
    draw = ImageDraw.Draw(image)
    font = ART / 'Hud/BarlowCondensed-SemiBold.ttf'

    def line(caption, x, y, size, color):
        face = ImageFont.truetype(str(font), size)
        a, b, c, d = draw.textbbox((0, 0), caption, font=face)
        draw.text((x - (a + c) / 2, y - (b + d) / 2), caption, color, face)

    draw.rectangle((234, 0, 1023, 200), '#222622')
    line(destination, 631, 100, 118 if empty else 148, '#ffe6af')
    draw.rectangle((0, 201, 512, 377), '#bd2228')
    line('7248', 256, 290, 166, '#ffecca')
    if empty:
        draw.rectangle((0, 0, 224, 200), '#222622')
        line('–', 119, 101, 197, '#ffde9a')
        draw.rectangle((513, 201, 1023, 511), '#ffedc8')
        line('–', 768, 352, 310, '#ac2129')
    png = BytesIO()
    image.save(png, format='PNG', optimize=True)
    return png.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    for name, destination, empty in [('ReturnBoards', 'ANDĚL', False), ('EmptyBoards', 'MIMO PROVOZ', True)]:
        path = ART / f'Transit/{name}.png'
        data = render(destination, empty)
        if check:
            if Image.open(path).tobytes() != Image.open(BytesIO(data)).tobytes():
                raise SystemExit(f'Stale board: {path.name}')
        else:
            path.write_bytes(data)


if __name__ == '__main__':
    main()
