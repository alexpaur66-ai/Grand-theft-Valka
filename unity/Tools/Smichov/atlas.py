"""Render the in-car map from the same ODbL data and smoothed paths as the road.

© OpenStreetMap contributors via Protomaps. See data/SOURCES.md.
The map is north up with the exact same bounds as FreeDriveMap (metres).
"""
import numpy as np
from PIL import Image, ImageDraw
import shapely as sh
from geometry import RES, samples
from surfaces import make_layers, OUTER, layer, polygon

HUD = RES.parent / "Hud"
DARK = "#122029"
WEST, SOUTH, EAST, NORTH = OUTER
PX = 3


def xy(pt):
    return round((pt[0]-WEST)*PX), round((NORTH-pt[1])*PX)


def paint(surface, shape, colour):
    # Draw holes on the same monochrome mask, preserving the previous layers.
    mask = Image.new("1", surface.size)
    pen = ImageDraw.Draw(mask)
    for region in sh.get_parts(shape):
        if not isinstance(region, sh.Polygon) or region.is_empty:
            continue
        pen.polygon([xy(p) for p in region.exterior.coords], fill=1)
        for hole in region.interiors:
            pen.polygon([xy(p) for p in hole.coords], fill=0)
    surface.paste(colour, mask=mask)


def main():
    image = Image.new("RGB", ((EAST-WEST)*PX,(NORTH-SOUTH)*PX), DARK)
    draw = ImageDraw.Draw(image)
    for parcel in layer("landuse"):
        if parcel["kind"] in {"wood","forest","park","grass","scrub","meadow","greenfield","garden"}:
            paint(image, polygon(parcel), "#18343a")
    for x in range(WEST, EAST, 80):
        draw.line([xy((x,SOUTH)), xy((x,NORTH))],fill="#1d3139")
    for z in range(SOUTH, NORTH, 80):
        draw.line([xy((WEST,z)), xy((EAST,z))],fill="#1d3139")
    zones = make_layers()
    paint(image,zones["sidewalk"],"#34454a")
    paint(image,zones["gravel"],"#475054")
    paint(image,zones["road"],"#90a1a1")
    for block in layer("buildings"):
        draw.polygon([xy(p) for p in np.reshape(block["outline"], (-1,2))],
                     fill="#2c3b46", outline="#435158", width=2)
        for hole in block["holes"]:
            draw.polygon([xy(p) for p in np.reshape(hole, (-1,2))],fill=DARK)
    terminal = layer("terminal")
    # The platforms are open beneath the roofs. Show their shape on the
    # pavement, keeping them distinct from solid building footprints.
    for canopy in terminal["bus"] + terminal["metro"]:
        draw.line([xy(p) for p in polygon(canopy).exterior.coords], fill="#607b80", width=2)
    for track in [*layer("tram")["features"], *terminal["track"]]:
        draw.line([xy(p) for p in track["xz"]],fill="#59686D",width=3)
    path = [xy(p) for p in samples()[:, [1,3]]]
    draw.line(path, fill="#392f30", width=15, joint="curve")
    draw.line(path, fill="#ffb452", width=9, joint="curve")
    final = image.resize((image.width//2, image.height//2), Image.Resampling.LANCZOS)
    final.save(HUD/"District.png",optimize=True)

    pointer = Image.new("RGBA", (256,256))
    pen = ImageDraw.Draw(pointer)
    pen.polygon([(128,0),(236,248),(128,206),(20,248)], fill="#0e1a22")
    pen.polygon([(128,32),(210,224),(128,190),(46,224)], fill="#fffdf3")
    pen.polygon([(128,74),(128,175),(69,201)], fill="#45decf")
    pen.polygon([(128,74),(187,201),(128,175)], fill="#1e978d")
    pointer.resize((96,96),Image.Resampling.LANCZOS).save(HUD/"Pointer.png")
    print("Map", final.size, "covers", OUTER)


if __name__ == "__main__":
    main()
