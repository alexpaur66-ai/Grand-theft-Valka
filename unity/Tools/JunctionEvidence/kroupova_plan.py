"""Print the north-up Kroupova comparison as SVG. No external libraries."""
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_kroupova as check

# 14 pixels per metre. Upper left of the map is X=-267, Z=-1841.
INK, OLD, NEW, VAN = "#152c3c", "#ffca54", "#ae1352", "#65efe3"
FILL = {"grass": "#c5dfbf", "gravel": "#b6a58e", "asphalt": "#415263",
        "sidewalk": "#d8dbdf", "stone": "#95897e"}


def xy(point):
    x, z = point
    return 32 + (x + 267) * 14, 130 - (z + 1841) * 14


def position(point):
    x, y = xy(point)
    return f"{x:.1f},{y:.1f}"


def area(faces):
    """Draw just the external rings and holes. No hairlines between triangles."""
    edges = check.boundary(faces)
    successor = dict(edges)
    check.require(len(edges) == len(successor), "Review paving loops")
    path = []
    while successor:
        start = p = min(successor)
        ring = []
        while True:
            ring.append(position(p))
            p = successor.pop(p)
            if p == start:
                break
        path.append("M" + " ".join(ring) + "Z")
    return "".join(path)


def line(points, colour, width, dash="none"):
    d = " ".join(position(p) for p in points)
    return f'<path d="M{d}" fill="none" stroke="{colour}" stroke-width="{width}" stroke-dasharray="{dash}"/>'


def dot(p, colour, size, edge=INK):
    x, y = xy(p)
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{size}" fill="{colour}" stroke="{edge}" stroke-width="2.5"/>'


def plan():
    old, new, start, lane, _ = check.traces()
    ground, _ = check.ground()
    game = check.measure(list(old.values()), ground, lane)
    osm = check.measure(list(new.values()), ground, lane)
    junction = check.JUNCTION
    record = check.evidence.load_json(check.evidence.MESH / "junctions.json")
    entry = next(j for j in record["junctions"] if str(j["osm_node_id"]) == junction)
    arm = next(a for a in entry["arms"] if a["name"] == "Kroupova")
    former = arm["xz"][-1]
    displacement = math.dist(old[junction], new[junction])
    paving = [f'<path fill="{FILL[k]}" d="{area(ground[k])}"/>' for k in FILL if ground[k]]
    # The far end of the lane is outside this view.
    visible_lane = lane[:next(i for i, p in enumerate(lane) if xy(p)[0] < 0) + 1]
    features = [
        line(old.values(), INK, 12), line(old.values(), OLD, 8),
        line(new.values(), "white", 7, "13 9"), line(new.values(), NEW, 4, "13 9"),
        line(visible_lane, INK, 8), line(visible_lane, VAN, 4),
        dot(lane[0], VAN, 7),
    ]
    for node in list(old)[1:-1]:
        radius = 9 if node == junction else 6
        features += [dot(old[node], OLD, radius), dot(new[node], NEW, radius, "white")]
    x, y = xy(new[check.INSERTED])
    features.append(f'<path d="M{x:.1f},{y-8:.1f}l8,8 -8,8 -8,-8Z" fill="white" stroke="{NEW}" stroke-width="3"/>')
    fx, fy = xy(former)
    shapes = "\n".join(paving + features)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="884" viewBox="0 0 1280 884"
     font-family="DejaVu Sans, sans-serif" font-size="17" fill="{INK}" stroke-linejoin="round">
<title>Kroupova and Pod Děvínem, game surface and December 2026 OSM line</title>
<desc>The game bends early. The revised line reaches the Kroupova asphalt, turns sharply to the right and crosses the game's sidewalk and grass before rejoining the road.</desc>
<defs><clipPath id="frame"><rect x="32" y="130" width="868" height="686" rx="9"/></clipPath></defs>
<rect width="1280" height="884" fill="#fafaf7"/>
<text x="32" y="53" font-size="35" font-weight="bold">Kroupova and Pod Děvínem</text>
<text x="1248" y="50" text-anchor="end" font-size="16" letter-spacing="2">SMÍCHOV   /   NODE {junction}</text>
<path d="M32 96h52" stroke="{INK}" stroke-width="10"/><path d="M32 96h52" stroke="{OLD}" stroke-width="6"/>
<text x="96" y="102">Game route</text>
<path d="M245 96h50" stroke="{NEW}" stroke-width="5" stroke-dasharray="12 7"/>
<text x="306" y="102">OSM · 16 Dec 2026</text>
<path d="M516 96h50" stroke="{INK}" stroke-width="9"/><path d="M516 96h50" stroke="{VAN}" stroke-width="5"/>
<text x="578" y="102">Van path</text>
<g clip-path="url(#frame)">
{shapes}
<path d="M{fx-7:.1f},{fy-7:.1f}l14,14m-14,0l14,-14" stroke="white" stroke-width="4"/>
<g fill="none" stroke="{INK}" stroke-width="1.7">
<path d="M{position(former)}L160,184H180"/>
<path d="M{position(new[check.INSERTED])}L448,273H426"/>
<path d="M{position(new[junction])}L400,538H361"/>
<path d="M{position(lane[0])}L463,635H443"/>
<path d="M{position(old[junction])}L732,540H754"/>
<path d="M{position(old['638320958'])}L655,247H682"/>
<path d="M{position(old['1997004989'])}L662,419H682"/>
</g>
<g font-size="16" font-weight="bold">
<text x="188" y="181">Former way endpoint</text><text x="188" y="203" font-weight="normal">{arm["osm_node_ids"][-1]}</text>
<text x="417" y="269" text-anchor="end">Added node</text><text x="417" y="291" text-anchor="end" font-weight="normal">{check.INSERTED}</text>
<text x="350" y="534" text-anchor="end">December junction</text><text x="350" y="556" text-anchor="end" font-weight="normal">{start+osm.to_junction:,.1f} m</text>
<text x="434" y="641" text-anchor="end">Van path starts</text>
<text x="732" y="516">Game junction</text><text x="763" y="546" font-weight="normal">{start+game.to_junction:,.1f} m</text>
<text x="692" y="242">638320958</text><text x="692" y="265" font-weight="normal">{math.dist(old["638320958"], new["638320958"]):.2f} m shift</text>
<text x="692" y="415">1997004989</text><text x="692" y="438" font-weight="normal">{math.dist(old["1997004989"], new["1997004989"]):.2f} m shift</text>
</g>
<g font-size="18" fill="white" letter-spacing="1">
<text transform="translate(188 251) rotate(35.2)">Kroupova</text>
<text transform="translate(733 644) rotate(37.4)">Pod Děvínem</text>
</g>
<path d="M855,185l-11,27 11,-5 11,5Z"/><text x="855" y="177" text-anchor="middle" font-weight="bold">N</text>
<path d="M63,772v10h140v-10m-70,0v10" fill="none" stroke="{INK}" stroke-width="3"/>
<g text-anchor="middle"><text x="63" y="763">0</text><text x="133" y="763">5</text><text x="203" y="763">10 m</text></g>
</g>
<g transform="translate(936 130)">
<g font-size="15" letter-spacing="1.6" font-weight="bold">
<text y="24">JUNCTION SHIFT</text><text y="198">OFF THE GAME ASPHALT</text>
<text y="371">VAN PATH SEPARATION</text><text y="547">EXISTING GROUND</text></g>
<g font-size="40" font-weight="bold">
<text y="78">{displacement:.2f} m</text><text y="252" fill="{NEW}">{osm.off_asphalt:.2f} m</text>
<text y="425">{osm.van_gap:.2f} m</text></g>
<text y="111">The new point lies on Kroupova.</text>
<text y="137">The first right turn changes</text>
<text y="163">from {game.turn:.2f}° to {osm.turn:.2f}°.</text>
<text y="285">After the bend, the new line</text>
<text y="311">runs across {osm.covered["sidewalk"]:.2f} m of sidewalk</text>
<text y="337">and {osm.covered["grass"]:.2f} m of grass.</text>
<text y="458">The game route stays {game.van_gap:.2f} m</text>
<text y="484">away. The new line comes</text>
<text y="510">within {osm.van_gap:.2f} m of the van path.</text>
<rect y="570" width="24" height="24" fill="{FILL["asphalt"]}"/><text x="36" y="588">Asphalt</text>
<rect x="155" y="570" width="24" height="24" fill="{FILL["sidewalk"]}"/><text x="191" y="588">Sidewalk</text>
<rect y="609" width="24" height="24" fill="{FILL["grass"]}"/><text x="36" y="627">Grass</text>
<rect x="155" y="609" width="24" height="24" fill="{FILL["gravel"]}"/><text x="191" y="627">Gravel</text>
<text y="679" font-size="15">Junction distances start at Anděl.</text>
</g>
<text x="32" y="856" font-size="15">© OpenStreetMap contributors · openstreetmap.org/copyright · ODbL 1.0</text>
<text x="1248" y="856" text-anchor="end" font-size="15">Game surface · Ground.bytes · No ground survey</text>
</svg>"""


if __name__ == "__main__":
    sys.stdout.buffer.write((plan() + "\n").encode("utf-8"))
