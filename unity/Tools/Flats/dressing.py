"""Furnish each plan. Each occupied footprint follows the visible object."""
import city
import hill
import kitchen

from joinery import (bed, coffee, couch, counter, framed_view, hall, kilim,
                     pendant, pot, receiver, splashback, stool, wardrobe)
from layout import HILL, Mesh, turn_vectors
from shell import divide


def item(room, artist, name, x, z, turn=0):
    """Place a furniture group, contact footprint and any exposed anchors."""
    m = Mesh()
    variant = {"tint": int(room.flat != HILL)} if artist is kitchen else {}
    landmarks = artist.build(name, m, **variant)
    width, depth, _ = artist.SIZES[name]
    if name == "turntable":
        # Encode local XY across the upper face only. The vinyl uses these
        # coordinates to spin its printed label while the needle stays still.
        px, py, pz = landmarks["record_top"]
        for i, (vx, vy, vz) in enumerate(m.vertices):
            if (m.normals[i][1] > .999 and py-.00055 <= vy <= py+.00005
                    and (vx-px)**2 + (vz-pz)**2 <= .15**2):
                m.colors[i] = (round(128+840*(vx-px)), round(128+840*(vz-pz)), 0)
                m.materials[i] = "vinyl"
    room.piece(m, x, z, turn)
    room.block(name, x, z, width, depth, turn)
    return {key: turn_vectors([local], turn)[0] + (x, 0, z)
            for key, local in landmarks.items() if not key.endswith("_aim")}


def garden_flat(room):
    divide(room, "bedroom", -4.85, -3.22, 4.93, 5.075, "#e5d7bc")
    divide(room, "return", -1.96, -1.65, 4.93, 5.075, "#e5d7bc")
    divide(room, "kitchen", -1.78, -1.65, 5.075, 7.75, "#e5d7bc")
    room.mesh.box((-2.59,2.695,5.002), (1.263,.87,.146), "#d9c8b1")
    couch(room, -4.332, 3.722, -90)
    framed_view(room, -4.793, 1.694, 3.647, -90, interactive=True)
    kilim(room, -2.874, 3.518, 2.29, 2.06)
    coffee(room, -2.568, 3.38, -85)
    hall(room, 1.511, 3.42, 90)
    pot(room, -2.294, .843, .96)
    pot(room, .97, .855, .72)
    bed(room, -3.95, 6.622, 1.481)
    wardrobe(room, -2.438, 7.383, 0, 1.057)
    framed_view(room, -3.903, 1.78, 7.708, 0, design="flowers")
    counter(room, -1.30, 6.068, -90, 1.427)
    pot(room, -1.261, 5.515, .466, .942, "#294659", seed=1)
    splashback(room, .074, 7.726, 0)
    stool(room, 1.075, 4.498, 12, "#994737")
    stool(room, 1.101, 6.35, -11, "#994737")
    pendant(room, -2.131, 2.753, 2.341, "#6e8e75")
    pendant(room, .227, 6.46, 2.384, "#9d4533", .221)
    pendant(room, -3.25, 6.14, 2.493, "#cec395", .178)
    item(room, hill, "armchair", -4.09, 1.951, -111)
    player = item(room, hill, "turntable", -1.064, 1.29, 90)
    lamp = item(room, hill, "floor_lamp", -4.48, .965)
    room.task.append(lamp["shade_bottom_centre"] - (0,.021,0))
    room.action("lamp", *lamp["bulb"][[0,2]])
    room.action("music", *player["record_top"][[0,2]])
    item(room, kitchen, "fridge", -1.17, 7.39)
    item(room, kitchen, "sink", -.232, 7.39)
    item(room, kitchen, "stove", .685, 7.39)
    item(room, kitchen, "breakfast", 1.109, 5.425, 90)


def city_flat(room):
    divide(room, "bedroom", -3.95, -1.165, 5.12, 5.28, "#6e9492")
    divide(room, "return", .151, .532, 5.12, 5.28, "#6e9492")
    divide(room, "hall", .395, .532, 5.28, 8.75, "#e4d7bd")
    room.mesh.box((-.507, 2.804, 5.2), (1.317,.932,.16), "#e8d7b6")
    couch(room, -2.468, 4.637, 0)
    framed_view(room, -2.331, 1.734, 5.064, 0, design="camera")
    framed_view(room, .591, 1.584, 6.759, -90, interactive=True)
    hall(room, 3.91, 6.844, 90)
    coffee(room, -1.998, 3.171, -7)
    kilim(room, -1.918, 3.412, 2.707, 1.857)
    pot(room, 1.321, .86, 1.32, tint="#ab6434", seed=2)
    pot(room, 1.093, 8.154, 1.45, tint="#2d4d56", seed=3)
    pot(room, -3.406, 5.881, .81, tint="#795335", seed=4)
    bed(room, -2.689, 7.593, 1.78)
    wardrobe(room, .015, 7.32, 90, 1.736)
    framed_view(room, -2.684, 1.826, 8.69, 0, design="moon")
    counter(room, 3.604, 4.923, 90)
    pot(room, 3.536, 4.453, .478, .94, "#a1513e")
    receiver(room, -1.104, 8.462)
    splashback(room, 3.926, 2.834, 90)
    stool(room, 1.926, 1.611, 3, "#446762")
    stool(room, 1.736, 3.446, -15, "#446762")
    pendant(room, -1.075, 2.73, 2.426, "#1f5153")
    pendant(room, 1.889, 2.528, 2.243, "#ded6b5", .28)
    pendant(room, 2.412, 6.117, 2.651, "#d2af78", .178)
    pendant(room, -1.47, 6.371, 2.566, "#934634", .18)
    desk = item(room, city, "desk", -2.74, .884, 180)
    item(room, city, "chair", -2.46, 1.685, -6)
    item(room, city, "bookcase", -3.725, 2.966, -90)
    room.task.append(desk["lamp_head"] - (0,.023,0))
    room.action("lamp", *desk["lamp_head"][[0,2]])
    room.action("desk", -3.33, 1.0)  # CityDesk contact sheet (Tools/Flats/CityDesk, desk_layout.SHEET_X/Z)
    item(room, kitchen, "fridge", 3.594, 1.582, 90)
    item(room, kitchen, "sink", 3.594, 2.52, 90)
    item(room, kitchen, "stove", 3.594, 3.438, 90)
    item(room, kitchen, "breakfast", 1.836, 2.534, 90)


def furnish(room):
    if room.flat == HILL:
        garden_flat(room)
    else:
        city_flat(room)
