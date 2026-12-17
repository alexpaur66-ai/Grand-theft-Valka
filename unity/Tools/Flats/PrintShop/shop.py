"""A fictional Anděl print shop in the local frame of its street door.

The origin is the centre of the shop door on the inside face of the street
wall. +X runs right as you enter, +Z into the shop, +Y up. One unit is one
metre. Nothing here depends on where the shop stands in the district: the
single world anchor lives in anchor.json and is only used to write the door
row of the plan (see ``load_anchor``).

Everything is original and invented: the layout, the furniture, the film
boxes and cameras carry no brand names or logos, and no photographs are
imported. Prints on the wall reuse the repository's own linocut artwork.
"""
from dataclasses import dataclass
import json
from math import cos, pi, sin, sqrt
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
FLATS = HERE.parent
sys.path.insert(0, str(FLATS))

from layout import FRONT, Flat, Mesh, Room  # noqa: E402
from joinery import framed_view, pendant  # noqa: E402

ANCHOR = HERE / "anchor.json"

# Shop envelope, local metres. A compact 4.6 m frontage with a central path.
LEFT, RIGHT, BACK, HEIGHT = -2.3, 2.3, 6.0, 3.2
# 1.13 m clear doorway, as measured on the confirmed Fotografie shopfront.
DOOR_HALF, DOOR_HEAD = .565, 2.3
# Two shop windows either side of the door: (centre X, sill, head, width).
WINDOWS = ((-1.45, .45, 2.55, 1.25), (1.45, .45, 2.55, 1.25))
ARRIVAL = (0., 1.05, 0.)     # local x, z and yaw offset: facing into the shop
PATH_HALF = .6               # the central path stays clear 0.6 m either side

WALNUT = "#6b4a33"
OAK = "#b58a5c"
PETROL = "#24545c"
CREAM = "#f1e6cf"
BRASS = "#b69058"
INK = "#1d1f22"
PLASTER = "#ece2cf"
TERRAZZO = "#cfc6b6"
FILM = ("#d7a535", "#a8352b", "#2f5f8a", "#5c7f45", "#e0d7c2", "#3b3a3f")


@dataclass(frozen=True)
class Anchor:
    """Where the door sits in district metres. Keep it the only world input."""
    door: tuple = (0., 0.)
    outward: tuple = (0., -1.)
    approach: float = 0.
    floor: float = 0.
    placed: bool = False


def load_anchor(path=ANCHOR):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    ox, oz = data["outward"]
    length = sqrt(ox*ox + oz*oz)
    if abs(length - 1) > 1e-5:
        raise ValueError("outward must be a unit vector")
    return Anchor(tuple(data["door"]), (ox, oz), float(data["approach"]),
                  float(data["floor"]), bool(data.get("placed", False)))


def flat(anchor=None):
    """A Flats.layout.Flat so the existing build, bake and plan code apply."""
    a = anchor or load_anchor()
    return Flat("PrintShop", tuple(a.door), tuple(a.outward), a.approach, a.floor,
                LEFT, RIGHT, BACK, HEIGHT, WINDOWS, ARRIVAL)


# ------------------------------------------------------------------ shell
def shell(room):
    m = room.mesh
    w, d = RIGHT-LEFT, BACK-FRONT
    room.panel((LEFT, 0, BACK), (w, 0, 0), (0, 0, FRONT-BACK), TERRAZZO, "tile", .08)
    room.panel((LEFT, HEIGHT, FRONT), (w, 0, 0), (0, 0, d), "#fbf3e3", pitch=.124)
    room.panel((RIGHT, 0, BACK), (-w, 0, 0), (0, HEIGHT, 0), PLASTER)
    room.panel((LEFT, 0, BACK), (0, 0, -d), (0, HEIGHT, 0), "#d9c9a5")
    room.panel((RIGHT, 0, FRONT), (0, 0, d), (0, HEIGHT, 0), PLASTER)
    # Street wall with the door and two shop windows cut out.
    openings = sorted([(u-wd/2, u+wd/2, s, h) for u, s, h, wd in WINDOWS]
                      + [(-DOOR_HALF, DOOR_HALF, 0., DOOR_HEAD)])
    x = LEFT
    for a, b, sill, head in openings:
        room.panel((x, 0, FRONT), (a-x, 0, 0), (0, HEIGHT, 0), PLASTER)
        if sill > 0:
            room.panel((a, 0, FRONT), (b-a, 0, 0), (0, sill, 0), PLASTER)
        room.panel((a, head, FRONT), (b-a, 0, 0), (0, HEIGHT-head, 0), PLASTER)
        x = b
    room.panel((x, 0, FRONT), (RIGHT-x, 0, 0), (0, HEIGHT, 0), PLASTER)
    for u, sill, head, width in WINDOWS:
        a, b, h = u-width/2, u+width/2, head-sill
        # Reveals stop just short of the street pane, as in the flats.
        room.panel((a, sill, FRONT), (0, 0, -FRONT-.06), (0, h, 0), PLASTER)
        room.panel((b, sill, -.06), (0, 0, FRONT+.06), (0, h, 0), PLASTER)
        room.panel((a, head, -.06), (width, 0, 0), (0, 0, FRONT+.06), PLASTER)
        m.box((u, sill-.02, .1), (width+.08, .04, .32), OAK, "wood", radius=.008)
        m.box((u, head+.06, .23), (width+.16, .12, .04), CREAM, "wood")
    # Door reveals and a skirting band around the room.
    room.panel((-DOOR_HALF, 0, FRONT), (0, 0, -FRONT-.06), (0, DOOR_HEAD, 0), PLASTER)
    room.panel((DOOR_HALF, 0, -.06), (0, 0, FRONT+.06), (0, DOOR_HEAD, 0), PLASTER)
    room.panel((-DOOR_HALF, DOOR_HEAD, -.06), (2*DOOR_HALF, 0, 0), (0, 0, FRONT+.06), PLASTER)
    mid, centre = (LEFT+RIGHT)/2, (FRONT+BACK)/2
    for i in (-1, 1):
        m.box((mid+i*(w-.04)/2, .06, centre), (.04, .12, d), WALNUT, "wood")
    m.box((mid, .06, BACK-.02), (w-.08, .12, .04), WALNUT, "wood")
    for x0, x1 in ((LEFT+.04, -DOOR_HALF), (DOOR_HALF, RIGHT-.04)):
        m.box(((x0+x1)/2, .06, FRONT+.02), (x1-x0, .12, .04), WALNUT, "wood")
    m.box((mid, HEIGHT-.05, BACK-.03), (w, .1, .06), CREAM, "wood")
    for x in (LEFT, RIGHT):
        room.block("wall", x, centre, .032, d+.32)
    for z in (FRONT, BACK):
        room.block("wall", mid, z, w+.32, .032)


def shop_door(room):
    """Inside face of a glazed timber shop door. Its outside is the street's."""
    m = Mesh()
    h, half = DOOR_HEAD - .02, DOOR_HALF
    # The slab spans local z -0.013..0.037. Everything a visitor sees from
    # inside the shop (+Z) sits on the room-facing side so it is not hidden.
    m.box((0, h/2, .012), (2*half-.02, h, .05), PETROL, "wood")
    m.box((0, 1.35, .043), (2*half-.28, 1.45, .012), "#9fb9b6", "glass")
    for x in (-(half-.13), half-.13):
        m.box((x, 1.35, .047), (.06, 1.53, .02), "#1b3f45", "wood")
    for y in (.6, 2.1):
        m.box((0, y, .047), (2*half-.18, .06, .02), "#1b3f45", "wood")
    m.box((half-.14, 1.02, .067), (.04, .05, .03), BRASS, "metal")
    m.rod((half-.14, 1.02, .082), (half-.28, 1.02, .082), .015, BRASS)
    m.box((-(half-.18), 2.04, .057), (.06, .1, .04), BRASS, "metal")  # door bell bracket
    m.oval((-(half-.18), 1.98, .077), (.035, .035, .035), BRASS, "metal")
    for side in (-1, 1):
        m.box((side*(half+.03), h/2+.03, .03), (.08, h+.06, .09), CREAM, "wood")
    m.box((0, h+.06, .03), (2*half+.14, .08, .09), CREAM, "wood")
    room.piece(m, 0, FRONT+.035, 0)
    room.action("exit", 0, FRONT+.04)
    room.rugs.append((0., .85, 1.1, .7))
    m = Mesh()
    m.box((0, .006, 0), (1.1, .012, .7), "#4b4038", "fabric", radius=.004)
    m.box((0, .013, 0), (.96, .003, .56), "#6b5b4c", "fabric")
    room.piece(m, 0, .85, 0)


# ------------------------------------------------------------------ props
def film_box(m, x, y, z, color, turn=0, size=(.1, .065, .035)):
    m.box((x, y+size[1]/2, z), size, color, "paper", turn)
    m.box((x, y+size[1]*.62, z-size[2]/2-.001), (size[0]*.8, size[1]*.22, .002), CREAM, "paper", turn)


def canister(m, x, y, z, color):
    m.rod((x, y, z), (x, y+.05, z), .0165, color, "metal", 14)
    m.rod((x, y+.05, z), (x, y+.058, z), .006, "#2a2a2a", "metal", 8)


def camera(m, x, y, z, turn=0, body=INK, kind=0):
    """Generic, unbadged camera forms: a rangefinder, a twin-lens box, a compact."""
    c, s = cos(turn*pi/180), sin(turn*pi/180)
    fx, fz = -s, -c   # local -Z after the turn

    def at(dx, dy, dz):
        return (x + dx*c + dz*s, y+dy, z - dx*s + dz*c)
    if kind == 1:
        m.box(at(0, .07, 0), (.08, .14, .08), body, "paint", turn, .006)
        for dy in (.045, .1):
            a = at(0, dy, -.04)
            m.rod(a, (a[0]+fx*.03, a[1], a[2]+fz*.03), .019, "#2c2c2c", "metal")
            m.rod((a[0]+fx*.03, a[1], a[2]+fz*.03), (a[0]+fx*.032, a[1], a[2]+fz*.032), .013, "#7a8c94", "glass")
        m.box(at(0, .145, 0), (.07, .01, .07), "#3a3a3a", "metal", turn)
        return
    w = .14 if kind == 0 else .11
    m.box(at(0, .04, 0), (w, .075, .035), body, "paint", turn, .008)
    m.box(at(0, .081, 0), (w-.004, .008, .033), "#c9c9c4", "metal", turn)
    a = at(0 if kind else -.012, .04, -.018)
    ln = .04 if kind == 0 else .018
    m.rod(a, (a[0]+fx*ln, a[1], a[2]+fz*ln), .022 if kind == 0 else .016, "#2a2a2a", "metal", 16)
    m.rod((a[0]+fx*ln, a[1], a[2]+fz*ln), (a[0]+fx*(ln+.002), a[1], a[2]+fz*(ln+.002)),
          .015 if kind == 0 else .011, "#6f8390", "glass", 16)
    m.box(at(w/2-.02, .09, 0), (.012, .01, .012), "#c9c9c4", "metal", turn)


def counter(room, x, z, width=2.5):
    """Service counter facing the customer at -Z, with a till and print envelopes."""
    m = Mesh()
    depth = .62
    m.box((0, .45, .02), (width, .9, depth-.04), PETROL, "paint")
    for k in range(int(width/.12)):
        m.box((-width/2+.06+k*.12, .45, -depth/2+.005), (.06, .78, .012), "#2d636c", "paint", radius=.004)
    m.box((0, .06, -depth/2+.04), (width, .12, .06), INK, "wood")
    m.box((0, .925, 0), (width, .05, depth), WALNUT, "wood", radius=.01)
    # A glass case at the customer end: boxed film under glass.
    gx = width/2-.45
    m.box((gx, .97, -.05), (.78, .04, .4), "#3c2a1f", "wood")
    for i in range(6):
        film_box(m, gx-.3+i*.12, .99, -.08+(i % 2)*.08, FILM[i])
    # Open-topped tray: an opaque "glass" lid would hide the film boxes.
    m.box((gx, 1.09, -.26), (.8, .012, .012), BRASS, "metal")
    m.box((gx, 1.09, .16), (.8, .012, .012), BRASS, "metal")
    for dx in (-.4, .4):
        m.box((gx+dx, 1.03, -.05), (.012, .12, .42), BRASS, "metal")
    # Till: a plain box with a key bed, a small display and a paper roll.
    tx = -width/2+.45
    m.box((tx, 1.0, .05), (.36, .1, .34), "#3b3d40", "paint", radius=.01)
    for i in range(4):
        for j in range(3):
            m.box((tx-.1+i*.065, 1.055, -.05+j*.06), (.045, .012, .045), CREAM, "ceramic", radius=.004)
    m.box((tx+.07, 1.14, .14), (.2, .12, .03), "#2a2c2f", "paint", -10)
    m.box((tx+.07, 1.14, .124), (.17, .07, .002), "#9bc4a0", "glass", -10)
    m.rod((tx-.18, 1.0, .19), (tx-.18, 1.0, .1), .04, "#f4efe4", "paper", 16)
    # Two trays of collected prints in plain envelopes, and a bell.
    for k, dx in enumerate((-.05, .25)):
        m.box((dx, .965, .02), (.26, .03, .34), OAK, "wood")
        for j in range(5):
            m.box((dx, .99, -.1+j*.06), (.22, .02+.005*((j+k) % 3), .012), "#f3e3c0", "paper")
    m.rod((.6, .95, -.12), (.6, .955, -.12), .035, "#3a3a3a", "metal", 16)
    m.oval((.6, .975, -.12), (.03, .022, .03), BRASS, "metal")
    room.piece(m, x, z, 0)
    room.block("counter", x, z, width, depth)
    room.action("counter", x, z-depth/2)


def back_shelves(room, x, width=2.4):
    """Film, paper and frames on open shelves on the back wall behind the counter."""
    m = Mesh()
    depth = .34
    for side in (-1, 1):
        m.box((side*(width/2-.02), 1.1, 0), (.04, 2.2, depth), WALNUT, "wood")
    for k, y in enumerate((.1, .55, 1.0, 1.45, 1.9, 2.2)):
        m.box((0, y, 0), (width, .03, depth), OAK, "wood")
        if k in (1, 2, 3):
            for i in range(17):
                film_box(m, -width/2+.12+i*.128, y+.015, -.06, FILM[(i*5+k) % 6])
            for i in range(6):
                canister(m, -width/2+.18+i*.4, y+.015, .08, FILM[(i+k) % 6])
        if k == 4:
            for i in range(7):
                m.box((-width/2+.2+i*.33, y+.2, -.02), (.26, .36, .03), "#e9dfcc", "paper", radius=.003)
                m.box((-width/2+.2+i*.33, y+.2, -.037), (.2, .29, .002),
                      ("#7c8f8a", "#a68566", "#5f6c7c", "#b9a98b")[i % 4], "paper")
    m.box((0, .05, 0), (width, .1, depth), INK, "wood")
    room.piece(m, x, BACK-depth/2-.005, 0)
    room.block("shelves", x, BACK-depth/2-.005, width, depth)


def light_table(room, x, z, width=1.25, depth=.75):
    """A lit viewing table for negatives and slides, with a loupe and strips."""
    m = Mesh()
    top = .9
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.box((sx*(width/2-.04), .42, sz*(depth/2-.04)), (.05, .84, .05), WALNUT, "wood")
    m.box((0, .2, 0), (width-.1, .03, depth-.1), OAK, "wood")
    for i in range(4):
        film_box(m, -.4+i*.25, .215, 0, FILM[i+1], size=(.2, .09, .2))
    m.box((0, top-.04, 0), (width, .08, depth), WALNUT, "wood", radius=.01)
    # The glowing diffuser sits in a shallow rebate inside the frame.
    m.box((0, top+.001, 0), (width-.12, .004, depth-.12), "#fbf6e8", "glow")
    for side in (-1, 1):
        m.box((side*(width/2-.03), top+.006, 0), (.06, .012, depth), WALNUT, "wood")
        m.box((0, top+.006, side*(depth/2-.03)), (width-.12, .012, .06), WALNUT, "wood")
    # Negative strips in clear sleeves: dark frames laid on the lit glass.
    for row in range(3):
        zz = -.17 + row*.17
        m.box((-.05, top+.005, zz), (.86, .002, .045), "#d9e2e0", "glass")
        for k in range(6):
            m.box((-.43+k*.152, top+.007, zz), (.13, .002, .034),
                  ("#3b2c22", "#4a382a", "#2f241c")[(k+row) % 3], "paper")
    a = (.42, top+.012, .2)
    m.rod(a, (a[0], a[1]+.06, a[2]), .022, "#2b2b2b", "metal", 16, .018)
    m.rod((a[0], a[1]+.06, a[2]), (a[0], a[1]+.064, a[2]), .018, "#c7d5d8", "glass", 16)
    m.box((.45, top+.008, -.25), (.12, .004, .09), "#e6dbc4", "paper", 20)
    # Default glow mapping is the lamp swatch: the diffuser follows the same
    # switch as the table's task light, not the ceiling.
    room.piece(m, x, z, 0)
    room.block("light table", x, z, width, depth)
    room.task.append((x, top+.06, z))
    room.action("lamp", x, z-depth/2)


def vitrine(room, z, length=1.6, depth=.45):
    """A glass case on the right wall with original camera forms and film."""
    m = Mesh()
    m.box((0, .35, 0), (length, .7, depth), WALNUT, "wood")
    m.box((0, .72, 0), (length+.02, .04, depth+.02), OAK, "wood")
    for k, y in enumerate((.74, 1.12, 1.5)):
        m.box((0, y, 0), (length-.06, .012, depth-.04), "#d4e1df", "glass")
        for i in range(5):
            dx = -length/2+.2+i*.3
            if (i+k) % 2:
                camera(m, dx, y+.006, 0, 0, ("#1d1f22", "#6b6f72", "#3a2e28")[(i+k) % 3], (i+k) % 3)
            else:
                canister(m, dx-.04, y+.006, .05, FILM[(i+k) % 6])
                film_box(m, dx+.05, y+.006, -.05, FILM[(i+2*k) % 6])
    # No front pane: PragueRoom.hlsl draws "glass" opaque, which would hide
    # the cameras from the aisle. Thin brass rails mark the open case front.
    for y in (.93, 1.31, 1.69):
        m.box((0, y, -depth/2+.01), (length-.04, .012, .012), BRASS, "metal")
    for dx in (-length/2+.01, length/2-.01):
        m.box((dx, 1.33, 0), (.02, 1.22, depth), BRASS, "metal")
    m.box((0, 1.95, 0), (length+.02, .04, depth+.02), OAK, "wood")
    room.piece(m, RIGHT-depth/2-.01, z, 90)
    room.block("vitrine", RIGHT-depth/2-.01, z, length, depth, 90)
    room.action("cameras", RIGHT-depth-.2, z)


def window_bench(room, u, width=1.15, depth=.45):
    """Low plinth behind a shop window: an easel print and stacked film."""
    m = Mesh()
    m.box((0, .2, 0), (width, .4, depth), CREAM, "wood", radius=.01)
    m.box((0, .41, 0), (width+.02, .02, depth+.02), OAK, "wood")
    for i in range(4):
        film_box(m, -width/2+.15+i*.13, .42, .1, FILM[i], size=(.11, .07, .04))
    m.rod((.25, .42, .12), (.25, 1.0, -.02), .01, WALNUT, "wood", 8)
    for dx in (.1, .4):
        m.rod((dx, .42, -.1), (.25, 1.0, -.02), .01, WALNUT, "wood", 8)
    m.box((.25, .78, -.06), (.36, .46, .02), "#f2ead8", "paper", 0, .004)
    m.box((.25, .79, -.072), (.3, .36, .002), "#8b9a94", "paper")
    camera(m, -.3, .42, -.05, 180, INK, 1)
    room.piece(m, u, FRONT+depth/2+.06, 0)
    room.block("window bench", u, FRONT+depth/2+.06, width, depth)


def photo_wall(room):
    """The customer wall: one frame takes the player's latest photograph.

    Two more frames carry the repository's original linocuts. A cork rail
    leaves a strip of pinned blank card for later prints.
    """
    x = LEFT + .04
    framed_view(room, x, 1.62, 2.15, -90, design="flowers")
    framed_view(room, x, 1.62, 3.55, -90, interactive=True)
    framed_view(room, x, 1.62, 4.95, -90, design="moon")
    m = Mesh()
    m.box((0, 0, 0), (3.6, .34, .02), "#b48a5e", "wood")
    for i in range(14):
        m.box((-1.62+i*.25, .01, -.012), (.16, .11 + .02*(i % 2), .003), "#f6f0e2", "paper")
        m.oval((-1.62+i*.25, .07, -.016), (.008, .008, .008), ("#a8352b", "#2f5f8a")[i % 2], "metal")
    room.piece(m, LEFT+.012, 3.55, -90, y=2.38)


def lights(room):
    for z, tint in ((1.6, "#2d5a60"), (3.3, "#e1d6b4"), (4.9, "#2d5a60")):
        pendant(room, 0., z, 2.42, tint, .2)


def build_room(anchor=None):
    room = Room(flat(anchor))
    shell(room)
    shop_door(room)
    for u, _, _, _ in WINDOWS:
        window_bench(room, u)
    photo_wall(room)
    vitrine(room, 2.75)
    counter(room, 1.0, 4.55)
    back_shelves(room, 1.0)
    light_table(room, -1.55, BACK-.375-.02)
    lights(room)
    return room
