"""Write Assets/PragueDrive/Signals/AndelJunction.cs from the OSM snapshot.

Reads only ../../Tools/JunctionEvidence/osm-extract.json (task 25, OSM API read
of 16 December 2026) and projects nodes with that folder's junction_geo.xz, so
the coordinates are in the game route frame: metres from Anděl, +X east,
+Z north. Standard library only.

    python3 -I unity/Checks/SignalCycles/make_andel.py          # rewrite
    python3 -I unity/Checks/SignalCycles/make_andel.py --check  # fail if stale

Everything in the movement and crossing lists below is a choice of mapped
node sequences. The node ids are OSM evidence; which turns a signal head
controls is read from the ways' oneway and turn:lanes tags, not observed.
"""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
UNITY = HERE.parents[1]
EVIDENCE = UNITY / "Tools/JunctionEvidence"
OUT = UNITY / "Assets/PragueDrive/Signals/AndelJunction.cs"
sys.path.insert(0, str(EVIDENCE))
from junction_geo import xz  # noqa: E402

# Signal groups. Vehicle groups are the four mapped highway=traffic_signals
# nodes (all traffic_signals:direction=forward) on their OSM way.
HEADS = [
    # id, osm node, osm way, name, lanes text (OSM tags of the approach way)
    ("RadlickaSouthbound", 1249876221, 131584577, "Radlická southbound, from the north",
     "lanes=2 turn:lanes=through|through;right"),
    ("PlzenskaWestbound", 1825290980, 464921450, "Plzeňská westbound, from the east (psv only)",
     "lanes=1, motor_vehicle=no psv=yes"),
    ("PlzenskaEastbound", 1825290979, 259732408, "Plzeňská eastbound, from the west",
     "lanes=3 turn:lanes=left|through;right|right"),
    ("RadlickaNorthbound", 5395820612, 559451495, "Radlická northbound, from the south",
     "lanes=2 turn:lanes=through|through"),
]

# Movements: node sequences from the signal node to just past the junction.
MOVES = [
    ("RadlickaSouthbound", "through", [1249876221, 11628004797, 714238179, 1249876215, 172524,
                                       8360768189, 8360768188, 1249876209, 714238167]),
    ("RadlickaSouthbound", "right", [1249876221, 11628004797, 714238179, 1249876215, 8360768185,
                                     1249876258]),
    ("PlzenskaWestbound", "left", [1825290980, 5395820613, 1431536508, 8360768192, 12315836165,
                                   1249876215, 172524, 8360768189, 8360768188, 1249876209,
                                   714238167]),
    ("PlzenskaWestbound", "through", [1825290980, 5395820613, 1431536508, 8360768192,
                                      12315836165, 1249876215, 8360768185, 1249876258]),
    ("PlzenskaEastbound", "right", [1825290979, 1249876229, 1249876209, 714238167]),
    ("PlzenskaEastbound", "through", [1825290979, 1249876229, 1249876209, 8360768191,
                                      8360768190, 4599286302, 9233510758, 1431536506]),
    ("PlzenskaEastbound", "left", [1825290979, 1249876229, 1249876209, 8360768191, 8360768190,
                                   4599286302, 8360768195, 8360768194, 6368312380, 12315836165,
                                   14166296111, 8914921958]),
    ("RadlickaNorthbound", "through", [5395820612, 4599864383, 6594223540, 4599286302,
                                       8360768195, 8360768194, 6368312380, 12315836165,
                                       14166296111, 8914921958]),
    # The game's tram (Transit/Track.csv) takes this turn into Plzeňská.
    ("RadlickaNorthbound", "right", [5395820612, 4599864383, 6594223540, 4599286302, 9233510758,
                                     1431536506]),
    ("RadlickaNorthbound", "uturn", [5395820612, 4599864383, 6594223540, 4599286302, 8360768195,
                                     8360768194, 6368312380, 12315836165, 1249876215,
                                     8360768185, 1249876258]),
]

# Signalled pedestrian crossings (crossing=traffic_signals, footway=crossing ways).
CROSSINGS = [
    ("WalkNorth", "Across Radlická north of the junction (way 963784894)",
     [13105393720, 714238179, 8914921958, 13105393717]),
    ("WalkSouth", "Across Radlická south of the junction (way 539012089)",
     [13105393716, 4599864383, 6594223522, 6594223521, 6594223520, 6594223519, 714238167,
      13105393715]),
    ("WalkEast", "Across Plzeňská east of the junction (ways 141693293 and 135196413)",
     [13105393714, 1431536508, 6594223523, 6594223524, 6594223525, 6594223526, 1431536506,
      13105393713]),
]


def load():
    ex = json.loads((EVIDENCE / "osm-extract.json").read_text("utf-8"))
    nodes = ex["nodes"]

    def p(nid):
        n = nodes[str(nid)]
        return xz(n["lon"], n["lat"])
    return ex, p


def check_ways(ex):
    """Every consecutive node pair must be adjacent on some mapped way."""
    pairs = set()
    for w in ex["ways"].values():
        ns = [int(n) for n in w["nodes"]]
        for a, b in zip(ns, ns[1:]):
            pairs.add((a, b))
            pairs.add((b, a))
    for name, seq in [(f"{g}.{m}", s) for g, m, s in MOVES] + [(c, s) for c, _, s in CROSSINGS]:
        for a, b in zip(seq, seq[1:]):
            if (a, b) not in pairs:
                raise SystemExit(f"{name}: {a}->{b} is not a mapped way segment")
    for gid, node, way, _, _ in HEADS:
        if str(node) not in ex["ways"][str(way)]["nodes"]:
            raise SystemExit(f"{gid}: node {node} not on way {way}")
        tags = ex["nodes"][str(node)]["tags"]
        if tags.get("highway") != "traffic_signals" or tags.get("traffic_signals:direction") != "forward":
            raise SystemExit(f"{gid}: node {node} is not a forward traffic signal")


def f(v):
    return f"{v:.2f}f"


def render():
    ex, p = load()
    check_ways(ex)
    out = []
    w = out.append
    w("// <auto-generated> by unity/Checks/SignalCycles/make_andel.py from")
    w("// unity/Tools/JunctionEvidence/osm-extract.json. Do not edit by hand.")
    w("// © OpenStreetMap contributors, ODbL 1.0 (derived database).")
    w("// Metres from Anděl, +X east, +Z north (game route frame).")
    w("namespace PragueDrive.Signals")
    w("{")
    w("    public static partial class AndelJunction")
    w("    {")
    w("        public const string Snapshot = \"OSM API 0.6, 2026-12-16 04:16:46-04:17:07 UTC\";")
    w("        public static readonly SignalHead[] Heads =")
    w("        {")
    for gid, node, way, name, lanes in HEADS:
        seq = [int(n) for n in ex["ways"][str(way)]["nodes"]]
        i = seq.index(node)
        a = p(seq[i - 1] if i > 0 else node)
        b = p(seq[i + 1] if i + 1 < len(seq) else node)
        if i == 0:
            a = p(node)
        x, z = p(node)
        travel = math.degrees(math.atan2(b[0] - a[0], b[1] - a[1])) % 360  # 0 = north, 90 = east
        faces = (travel + 180) % 360  # the lamps face oncoming traffic
        w(f"            new SignalHead(\"{gid}\", {node}L, {way}L, \"{name}\", \"{lanes}\", "
          f"{f(x)}, {f(z)}, {f(round(travel, 1))}, {f(round(faces, 1))}),")
    w("        };")
    w("        public static readonly Movement[] Moves =")
    w("        {")
    for gid, kind, seq in MOVES:
        pts = ", ".join(f"{f(x)}, {f(z)}" for x, z in map(p, seq))
        ids = ", ".join(f"{n}L" for n in seq)
        w(f"            new Movement(\"{gid}\", \"{kind}\", new long[] {{ {ids} }},")
        w(f"                new float[] {{ {pts} }}),")
    w("        };")
    w("        public static readonly Crossing[] Crossings =")
    w("        {")
    for cid, name, seq in CROSSINGS:
        pts = ", ".join(f"{f(x)}, {f(z)}" for x, z in map(p, seq))
        ids = ", ".join(f"{n}L" for n in seq)
        w(f"            new Crossing(\"{cid}\", \"{name}\", new long[] {{ {ids} }},")
        w(f"                new float[] {{ {pts} }}),")
    w("        };")
    w("    }")
    w("}")
    return "\n".join(out) + "\n"


def main(argv):
    text = render()
    if "--check" in argv:
        if not OUT.exists() or OUT.read_text("utf-8") != text:
            print(f"{OUT.relative_to(UNITY)} is stale; run make_andel.py")
            return 1
        print("AndelJunction.cs is current")
        return 0
    OUT.write_text(text, "utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(UNITY)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
