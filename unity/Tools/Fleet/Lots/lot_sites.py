"""Turn bays.json into Fleet Bay objects for parking.plan().

    parked.extend(lot_bays(parked, ground, route))

Called from the hook in HOOKS.md after the hill and survey cars. It refuses a
stale bays.json instead of moving a car: rerun `lots.py --write` first.
Coordinates are district metres.
"""
import json
import sys
from pathlib import Path

import shapely as sh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from parking import SHAPES, Bay  # noqa: E402


CHUNK = 12   # a mesh batch holds 65,535 vertices; 30 cars in one section overflowed 'Trim' in the dry run


def lot_bays(parked, ground, route):
    models = {m.style: m for m in SHAPES}
    following = max(b.section for b in parked) + 1
    open_chunk = {}   # lot cluster -> [section, cars in it]
    data = json.loads((HERE / "bays.json").read_text(encoding="utf-8"))
    bays = []
    for lot in data["lots"]:
        for row in lot["bays"]:
            chunk = open_chunk.get(lot["section"])
            if chunk is None or chunk[1] >= CHUNK:
                chunk = open_chunk[lot["section"]] = [following, 0]
                following += 1
            chunk[1] += 1
            bay = Bay((row["x"], row["z"]), row["yaw"], models[row["model"]],
                      route.project(sh.Point(row["x"], row["z"])), lot["street"], ground, section=chunk[0])
            if bay.box != row["box"] or not bay.suspend():
                raise ValueError(f'Lot {lot["id"]} bay at {row["x"]}, {row["z"]} is stale: rerun Lots/lots.py --write')
            # .94 to street cars, .70 between the lots' own side-by-side bays (parking.court_bays).
            if (any(bay.outline.distance(other.outline) < .94 for other in parked)
                    or any(bay.outline.distance(other.outline) < .70 for other in bays)):
                raise ValueError(f'Lot {lot["id"]} bay at {row["x"]}, {row["z"]} is too close to another car')
            bays.append(bay)
    return bays
