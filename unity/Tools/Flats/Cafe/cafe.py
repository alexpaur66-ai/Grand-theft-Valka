"""A fictional café in the west ground-floor bays of Plzeňská 232/4.

The origin is the centre of the café door on the inside face of the street
wall. +X runs right as you enter (east, along Plzeňská), +Z into the room,
+Y up. One unit is one metre. The single world anchor is anchor.json; it
only writes the door row of the plan.

The café, its name, its menu, prices, furniture and colours are invented.
There is no brand, logo, lettering or imported picture. Framed prints reuse
the repository's own linocuts.

Cups and plates that appear when an order is ready, or after it is put down
at a table, are separate hidden parts (see ``PARTS``). They are baked with
the room but drawn only when the counter logic shows them.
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
from joinery import framed_view, pendant, pot  # noqa: E402

ANCHOR = HERE / "anchor.json"

# Two seeded bays of 232/4 (U 0.47-3.34 and 3.34-6.22 m from the west end of
# the south edge). The door is the seeded one at the west edge of bay 0, so
# the room runs east (+X) of it.
LEFT, RIGHT, BACK, HEIGHT = -.75, 5.1, 6.4, 3.3
# The façade door panel spans U 0.51-1.64 m: a 1.13 m clear opening.
DOOR_HALF, DOOR_HEAD = .565, 2.3
# Inside faces of the two dining windows: (centre X, sill, head, width).
# The façade glazing runs U 1.67-3.31 and 3.37-6.19 from 0.06 m above each
# bay's pavement; the interior keeps a low sill and a lower head.
WINDOWS = ((1.45, .35, 2.75, 1.5), (3.65, .35, 2.75, 2.66))
ARRIVAL = (0., 1.05, 0.)     # local x, z and yaw offset: facing into the café

# Furniture positions, local metres.
TABLES = ((1.45, 1.15), (3.65, 1.15), (4.45, 2.95), (.3, 5.3))
# Chairs per table: (dx, dz, turn). A chair faces local -Z before its turn.
SIDE, ROW = ((-.5, 0, -90), (.5, 0, 90)), ((0, -.5, 180), (0, .5, 0))
SEATS = (SIDE, SIDE, ROW, SIDE)
COUNTER = (3.45, 4.7, 2.9)          # centre x, centre z, width; depth 0.62
COUNTER_DEPTH = .62
COUNTER_TOP = .95
PICKUP = (2.3, 4.62)                # where a ready order stands on the counter
ORDER = (3.95, COUNTER[1] - COUNTER_DEPTH/2)   # customer side of the till

GRAPHITE = "#3a3e40"     # EATERY_TRIM in Smichov/buildings.py: the façade frame
OAK = "#b58a5c"
WALNUT = "#6b4a33"
CREAM = "#f1e6cf"
PLASTER = "#efe4d0"
SAGE = "#7d8f74"
MARBLE = "#e8e4dc"
STEEL = "#b8bcbd"
INK = "#1d1f22"
PORCELAIN = "#f4f1e8"
COFFEE = "#4a2f20"
CREMA = "#b98a5a"
PASTRY = ("#d9a55a", "#c98d43", "#e2bf7a", "#b8743a")
SERVINGS = ("cup", "pastry", "sandwich")
JAM = ("#8e2a2a", "#e2c35a", "#3a2a5a")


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
    if abs(sqrt(ox*ox + oz*oz) - 1) > 1e-5:
        raise ValueError("outward must be a unit vector")
    return Anchor(tuple(data["door"]), (ox, oz), float(data["approach"]),
                  float(data["floor"]), bool(data.get("placed", False)))


def flat(anchor=None):
    a = anchor or load_anchor()
    return Flat("Cafe", tuple(a.door), tuple(a.outward), a.approach, a.floor,
                LEFT, RIGHT, BACK, HEIGHT, WINDOWS, ARRIVAL)


class CafeRoom(Room):
    """A Room with hidden parts that bake with the room but draw separately."""

    def __init__(self, f):
        super().__init__(f)
        self.parts = []          # (name, Mesh, (x, y, z), turn)

    def part(self, name, model, x, y, z, turn=0):
        self.parts.append((name, model, (x, y, z), turn))

    def full_geometry(self):
        """Room geometry with every part appended, and each part's vertex range."""
        static = self.geometry()
        count = len(static[0])
        saved = list(self._pieces)
        ranges = []
        try:
            for name, model, (x, y, z), turn in self.parts:
                # Parts never shadow the room: they are hidden most of the time.
                self._pieces.append((model, (x, y, z), turn, False, "lamp"))
                ranges.append((name, count, count + len(model.vertices)))
                count += len(model.vertices)
            return self.geometry(), ranges
        finally:
            self._pieces = saved


# ------------------------------------------------------------------ shell
def shell(room):
    m = room.mesh
    w, d = RIGHT-LEFT, BACK-FRONT
    room.panel((LEFT, 0, BACK), (w, 0, 0), (0, 0, FRONT-BACK), OAK, "parquet", .08)
    room.panel((LEFT, HEIGHT, FRONT), (w, 0, 0), (0, 0, d), "#fbf3e3", pitch=.124)
    room.panel((RIGHT, 0, BACK), (-w, 0, 0), (0, HEIGHT, 0), PLASTER)
    room.panel((LEFT, 0, BACK), (0, 0, -d), (0, HEIGHT, 0), PLASTER)
    room.panel((RIGHT, 0, FRONT), (0, 0, d), (0, HEIGHT, 0), PLASTER)
    openings = sorted([(u-wd/2, u+wd/2, s, h) for u, s, h, wd in WINDOWS]
                      + [(-DOOR_HALF, DOOR_HALF, 0., DOOR_HEAD)])
    x = LEFT
    for a, b, sill, head in openings:
        if a > x:
            room.panel((x, 0, FRONT), (a-x, 0, 0), (0, HEIGHT, 0), PLASTER)
        if sill > 0:
            room.panel((a, 0, FRONT), (b-a, 0, 0), (0, sill, 0), PLASTER)
        room.panel((a, head, FRONT), (b-a, 0, 0), (0, HEIGHT-head, 0), PLASTER)
        x = b
    room.panel((x, 0, FRONT), (RIGHT-x, 0, 0), (0, HEIGHT, 0), PLASTER)
    for u, sill, head, width in WINDOWS:
        a, b, h = u-width/2, u+width/2, head-sill
        room.panel((a, sill, FRONT), (0, 0, -FRONT-.06), (0, h, 0), PLASTER)
        room.panel((b, sill, -.06), (0, 0, FRONT+.06), (0, h, 0), PLASTER)
        room.panel((a, head, -.06), (width, 0, 0), (0, 0, FRONT+.06), PLASTER)
        m.box((u, sill-.02, .1), (width+.08, .04, .32), WALNUT, "wood", radius=.008)
        m.box((u, head+.03, .23), (width+.16, .06, .04), GRAPHITE, "metal")
    room.panel((-DOOR_HALF, 0, FRONT), (0, 0, -FRONT-.06), (0, DOOR_HEAD, 0), PLASTER)
    room.panel((DOOR_HALF, 0, -.06), (0, 0, FRONT+.06), (0, DOOR_HEAD, 0), PLASTER)
    room.panel((-DOOR_HALF, DOOR_HEAD, -.06), (2*DOOR_HALF, 0, 0), (0, 0, FRONT+.06), PLASTER)
    # Sage wainscot to 1.05 m on the side and back walls, with an oak rail.
    mid, centre = (LEFT+RIGHT)/2, (FRONT+BACK)/2
    for side, x in ((-1, LEFT), (1, RIGHT)):
        m.box((x - side*.012, .525, centre), (.024, 1.05, d), SAGE, "paint")
        m.box((x - side*.022, 1.07, centre), (.044, .04, d), OAK, "wood")
    m.box((mid, .525, BACK-.012), (w-.048, 1.05, .024), SAGE, "paint")
    m.box((mid, 1.07, BACK-.022), (w-.088, .04, .044), OAK, "wood")
    for x0, x1 in ((LEFT+.024, -DOOR_HALF),):
        m.box(((x0+x1)/2, .06, FRONT+.02), (x1-x0, .12, .04), WALNUT, "wood")
    m.box((mid, HEIGHT-.05, BACK-.03), (w, .1, .06), CREAM, "wood")
    for x in (LEFT, RIGHT):
        room.block("wall", x, centre, .032, d+.32)
    for z in (FRONT, BACK):
        room.block("wall", mid, z, w+.32, .032)


def cafe_door(room):
    """Inside face of the graphite aluminium door. Its outside is the street's."""
    m = Mesh()
    h, half = DOOR_HEAD - .02, DOOR_HALF
    m.box((0, h/2, .012), (2*half-.02, h, .05), GRAPHITE, "metal")
    m.box((0, 1.2, .043), (2*half-.16, 1.95, .012), "#9fb3b6", "glass")
    m.box((half-.12, 1.05, .1), (.03, .9, .03), STEEL, "metal")
    for y in (.65, 1.45):
        m.box((half-.12, y, .066), (.03, .03, .06), STEEL, "metal")
    for side in (-1, 1):
        m.box((side*(half+.03), h/2+.03, .03), (.08, h+.06, .09), GRAPHITE, "metal")
    m.box((0, h+.06, .03), (2*half+.14, .08, .09), GRAPHITE, "metal")
    room.piece(m, 0, FRONT+.035, 0)
    room.action("exit", 0, FRONT+.04)
    room.rugs.append((0., .85, 1.0, .7))
    m = Mesh()
    m.box((0, .006, 0), (1.0, .012, .7), "#3b3632", "fabric", radius=.004)
    m.box((0, .013, 0), (.86, .003, .56), "#57504a", "fabric")
    room.piece(m, 0, .85, 0)


# ------------------------------------------------------------------ tableware
def cup(m, x, y, z, big=False):
    """A cup on a saucer, filled. Small for espresso, wide for a cappuccino."""
    m.rod((x, y, z), (x, y+.012, z), .075, PORCELAIN, "ceramic", 20, .06)
    r, h = (.045, .07) if big else (.032, .05)
    m.rod((x, y+.012, z), (x, y+.012+h, z), r*.78, PORCELAIN, "ceramic", 18, r)
    m.rod((x, y+.006+h, z), (x, y+.008+h, z), r*.92, CREMA if big else COFFEE, "ceramic", 18)
    m.box((x+r+.012, y+.012+h*.55, z), (.022, .028, .008), PORCELAIN, "ceramic")


def plate(m, x, y, z, kind=0):
    """A small plate with a round pastry (kind 0) or an open sandwich (kind 1)."""
    m.rod((x, y, z), (x, y+.014, z), .11, PORCELAIN, "ceramic", 24, .09)
    if kind == 0:
        m.oval((x, y+.03, z), (.065, .022, .065), PASTRY[0], "paper")
        m.oval((x, y+.048, z), (.026, .009, .026), JAM[0], "paper")
    else:
        m.box((x, y+.024, z), (.15, .02, .07), "#e6cf9a", "paper", 12, .006)
        m.box((x, y+.037, z), (.13, .008, .055), "#e9d7a8", "paper", 12)
        for k, color in enumerate(("#c2554a", "#f1eadb", "#6b8f3e")):
            m.oval((x-.04+k*.04, y+.045, z), (.02, .007, .02), color, "paper")


def order_parts(room, name, x, y, z):
    """Hidden ``<name> cup``, ``<name> pastry`` and ``<name> sandwich`` parts."""
    for kind in SERVINGS:
        m = Mesh()
        if kind == "cup":
            cup(m, 0, 0, 0, big=True)
        else:
            plate(m, 0, 0, 0, 0 if kind == "pastry" else 1)
        room.part(f"{name} {kind}", m, x, y, z)


# ------------------------------------------------------------------ furniture
def chair(room, x, z, turn):
    """A bentwood-style chair; the sitter faces local -Z before the turn."""
    m = Mesh()
    for sx in (-1, 1):
        m.rod((.17*sx, 0, -.16), (.16*sx, .45, -.15), .014, WALNUT, "wood", 8)
        m.rod((.17*sx, 0, .17), (.16*sx, .9, .2), .014, WALNUT, "wood", 8)
    m.rod((0, .43, 0), (0, .46, 0), .2, WALNUT, "wood", 24)
    m.rod((0, .455, 0), (0, .47, 0), .19, "#6e2f2a", "fabric", 24)
    m.box((0, .78, .19), (.34, .1, .025), WALNUT, "wood", radius=.008)
    m.rod((0, .2, 0), (0, .21, 0), .16, WALNUT, "wood", 20)
    room.piece(m, x, z, turn)
    room.block("chair", x, z, .44, .44, turn)


def bistro_table(room, i, x, z, seats):
    m = Mesh()
    m.rod((0, 0, 0), (0, .02, 0), .22, INK, "metal", 20, .2)
    m.rod((0, .02, 0), (0, .72, 0), .025, INK, "metal", 12)
    m.rod((0, .72, 0), (0, .745, 0), .34, MARBLE, "ceramic", 28)
    m.rod((0, .742, 0), (0, .75, 0), .345, STEEL, "metal", 28)
    # A small vase and a sugar pot keep an empty table from looking unused.
    m.rod((.14, .75, .12), (.14, .87, .12), .022, "#9cb7b0", "glass", 10, .015)
    m.rod((.14, .85, .12), (.16, .95, .1), .003, "#586a36", "paint", 5)
    m.oval((.16, .955, .1), (.018, .012, .018), "#c95a4a", "paper")
    m.rod((-.15, .75, .14), (-.15, .81, .14), .03, PORCELAIN, "ceramic", 14)
    room.piece(m, x, z, 0)
    # The pedestal and knees stop the walker short of the 0.69 m top.
    room.block("table", x, z, .56, .56)
    for dx, dz, turn in seats:
        chair(room, x + dx, z + dz, turn)
    name = f"table{i}"
    room.action(name, x, z)
    order_parts(room, name, x - .08, .75, z - .1)


def counter(room):
    """Service counter facing the customer at -Z, with a lit pastry case and till."""
    x, z, width = COUNTER
    depth = COUNTER_DEPTH
    m = Mesh()
    top = COUNTER_TOP
    m.box((0, (top-.05)/2, .02), (width, top-.05, depth-.04), GRAPHITE, "paint")
    for k in range(int(width/.1)):
        m.box((-width/2+.05+k*.1, .46, -depth/2+.005), (.05, .8, .012), OAK, "wood", radius=.003)
    m.box((0, .05, -depth/2+.03), (width, .1, .05), INK, "metal")
    m.box((0, top-.025, 0), (width+.02, .05, depth+.02), MARBLE, "ceramic", radius=.008)
    # Pastry case: a lit shelf under an open steel frame. PragueRoom draws
    # "glass" opaque, so the front and top stay open to show the pastries.
    px = -.15
    m.box((px, top+.02, 0), (.9, .04, .44), "#3b3d40", "metal")
    m.box((px, top+.043, 0), (.84, .006, .38), "#fff1d6", "glow")
    for i in range(10):
        dx = -.36 + (i % 5)*.18
        dz = -.09 + (i // 5)*.18
        m.oval((px+dx, top+.07, dz), (.06, .022, .06), PASTRY[i % 4], "paper")
        m.oval((px+dx, top+.09, dz), (.022, .008, .022), JAM[i % 3], "paper")
    m.box((px, top+.34, 0), (.86, .012, .4), "#e6e2da", "metal")
    for side in (-1, 1):
        m.box((px+side*.43, top+.19, .19), (.014, .3, .014), STEEL, "metal")
        m.box((px+side*.43, top+.19, -.19), (.014, .3, .014), STEEL, "metal")
    for i in range(5):
        m.oval((px-.32+i*.16, top+.37, .02), (.055, .02, .055), PASTRY[(i+1) % 4], "paper")
    # Till and card reader at the customer end, a tip jar and stacked saucers.
    tx = .55
    m.box((tx, top+.05, .08), (.32, .1, .3), "#2f3134", "paint", radius=.01)
    m.box((tx, top+.17, .17), (.22, .14, .03), "#2a2c2f", "paint", -12)
    m.box((tx, top+.17, .154), (.19, .09, .002), "#9bc4a0", "glass", -12)
    m.box((tx+.3, top+.04, -.12), (.08, .08, .16), INK, "paint", -20, .01)
    m.rod((1.0, top, -.17), (1.0, top+.13, -.17), .05, "#c8d7d6", "glass", 16)
    for k in range(4):
        m.rod((1.25, top+k*.012, .1), (1.25, top+.01+k*.012, .1), .075, PORCELAIN, "ceramic", 20)
    room.piece(m, x, z, 0)
    room.block("counter", x, z, width, depth)
    room.task.append((x+px, top+.4, z))
    room.action("counter", *ORDER)
    room.action("pickup", PICKUP[0], z - depth/2)
    order_parts(room, "counter", PICKUP[0], top, PICKUP[1] - .05)


def espresso_machine(m, x, y, z):
    """A generic two-group machine facing local -Z, with a grinder beside it."""
    m.box((x, y+.2, z), (.7, .4, .46), STEEL, "metal", radius=.02)
    m.box((x, y+.41, z), (.72, .03, .48), "#2f3134", "metal")
    m.box((x, y+.2, z-.232), (.6, .26, .006), "#8e2f2a", "paint")
    for gx in (-.17, .17):
        m.rod((x+gx, y+.2, z-.24), (x+gx, y+.12, z-.29), .04, STEEL, "metal", 14)
        m.rod((x+gx, y+.11, z-.29), (x+gx, y+.09, z-.29), .04, "#4a4d50", "metal", 14)
        m.rod((x+gx, y+.1, z-.3), (x+gx, y+.1, z-.36), .012, INK, "paint", 8)
        m.box((x+gx, y+.06, z-.17), (.16, .01, .16), "#4a4d50", "metal")
    m.box((x, y+.03, z-.18), (.62, .06, .2), "#55595c", "metal")
    m.rod((x+.33, y+.3, z-.2), (x+.36, y+.12, z-.3), .006, STEEL, "metal", 6)
    for k in range(5):
        m.rod((x-.25+k*.12, y+.425, z), (x-.25+k*.12, y+.47, z), .03, PORCELAIN, "ceramic", 12, .035)
    gx = x + .55
    m.box((gx, y+.12, z), (.18, .24, .22), INK, "paint", radius=.01)
    m.rod((gx, y+.24, z), (gx, y+.3, z), .05, INK, "paint", 14)
    m.rod((gx, y+.3, z), (gx, y+.5, z), .06, "#c8d7d6", "glass", 14, .09)
    m.rod((gx, y+.31, z), (gx, y+.42, z), .055, COFFEE, "paper", 14, .08)


def back_bar(room):
    """Back counter with the machine, cup shelves and a lettering-free menu board."""
    width, depth = 3.0, .6
    x = RIGHT - width/2 - .02
    z = BACK - depth/2 - .01
    m = Mesh()
    m.box((0, .44, 0), (width, .88, depth), "#e9e1d0", "paint")
    m.box((0, .9, 0), (width+.02, .04, depth+.02), MARBLE, "ceramic")
    for k in range(5):
        m.box((-width/2+.3+k*.6, .45, -depth/2-.001), (.5, .7, .004), "#ddd3bf", "paint", radius=.002)
    espresso_machine(m, .35, .92, .06)
    # Jars of beans and a pitcher rinser on the left of the worktop.
    for k in range(3):
        m.rod((-1.15+k*.18, .92, .1), (-1.15+k*.18, 1.1, .1), .06, "#c8d7d6", "glass", 14)
        m.rod((-1.15+k*.18, .93, .1), (-1.15+k*.18, 1.06, .1), .055, ("#3b2418", "#5a3a26", "#2a1a12")[k], "paper", 14)
    m.rod((-.6, .92, -.05), (-.6, 1.06, -.05), .05, STEEL, "metal", 14, .045)
    # Open shelf of cups above, then the menu board.
    for y in (1.45, 1.75):
        m.box((0, y, .12), (width-.2, .03, .3), OAK, "wood")
        for k in range(12):
            cx = -width/2+.25+k*.21
            m.rod((cx, y+.015, .12), (cx, y+.08, .12), .035, PORCELAIN, "ceramic", 12, .045)
    board_y, board_h = 2.3, .75
    m.box((0, board_y, .27), (2.2, board_h, .03), "#2b2e2c", "paint")
    m.box((0, board_y, .283), (2.26, board_h+.06, .012), OAK, "wood")
    for col in (-.55, .55):
        for row in range(5):
            yy = board_y + .26 - row*.13
            m.box((col-.12, yy, .252), (.62, .03, .004), CREAM, "paper")
            m.box((col+.39, yy, .252), (.14, .03, .004), "#d9b45a", "paper")
    room.piece(m, x, z, 0)
    room.block("back bar", x, z, width, depth)


def cup_station(room):
    """Closes the staff side between the counter and the back bar."""
    z0, z1 = COUNTER[1] - COUNTER_DEPTH/2, BACK - .62
    width, depth = .4, z1 - z0
    x = COUNTER[0] - COUNTER[2]/2 - width/2 - .005
    z = (z0 + z1)/2
    m = Mesh()
    m.box((0, .45, 0), (width, .9, depth), GRAPHITE, "paint")
    m.box((0, .92, 0), (width+.02, .04, depth+.02), MARBLE, "ceramic")
    for k in range(3):
        m.rod((0, .94+k*.07, -.15+k*.15), (0, .99+k*.07, -.15+k*.15), .05, PORCELAIN, "ceramic", 14, .055)
    room.piece(m, x, z, 0)
    room.block("cup station", x, z, width, depth)


def wall_art(room):
    x = LEFT + .04
    framed_view(room, x, 1.62, 2.6, -90, design="flowers")
    framed_view(room, x, 1.62, 3.95, -90, design="moon")


def lights(room):
    spots = (*TABLES, COUNTER[:2])
    for (x, z), tint in zip(spots, ("#2d5a60", "#8e2f2a", "#2d5a60", "#8e2f2a", "#e1d6b4")):
        pendant(room, x, z, 2.42, tint, .2)


def build_room(anchor=None):
    room = CafeRoom(flat(anchor))
    shell(room)
    cafe_door(room)
    for i, (x, z) in enumerate(TABLES):
        bistro_table(room, i, x, z, SEATS[i])
    counter(room)
    back_bar(room)
    cup_station(room)
    wall_art(room)
    pot(room, -.42, 3.3, .9, seed=3)
    lights(room)
    return room


PARTS = tuple(f"{name} {kind}" for name in (*(f"table{i}" for i in range(len(TABLES))), "counter")
              for kind in SERVINGS)
