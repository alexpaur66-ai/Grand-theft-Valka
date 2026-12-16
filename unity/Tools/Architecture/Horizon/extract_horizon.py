"""Reproduce the Na Konvářce scene edge. Map data © OpenStreetMap contributors via Protomaps, ODbL 1.0."""
import argparse
import csv
import json
from pathlib import Path
import sys

from shapely.geometry import LineString, box

HERE = Path(__file__).resolve().parent
SOUTH = (-113.36, -2310, 151, -2160)
JOIN = (-113.36, -2160, 54, -2098)


def extract(archive, data):
    sys.path.insert(0, str(data.resolve()))
    import roads
    base = json.loads((data / "roads.json").read_text(encoding="utf-8"))
    terminal = json.loads((data / "terminal.json").read_text(encoding="utf-8"))
    with (data / "route.csv").open(encoding="utf-8") as file:
        route = LineString([(float(r["x"]), float(r["z"])) for r in csv.DictReader(file)])
    window = box(*SOUTH).union(box(*JOIN)).difference(route.buffer(150))
    # Checks the pinned archive digest, clips tile buffers and projects with projection.py.
    features = roads.features(archive, data / "route.csv", clip=window)
    by_id = {}
    for f in features:
        by_id.setdefault(f["id"], []).append(f)
        assert all(window.distance(roads.Point(pt)) <= 0.008 for pt in f["xz"])
    assert by_id[35184408235286] == terminal["south"]
    assert len(features) == 17
    assert sum([47.23, -2172.41] in f["xz"] for f in features) == 3
    assert sum([-54.78, -2231.83] in f["xz"] for f in features) == 2
    old_ends = {(f["id"], tuple(pt)) for f in base["features"] for pt in (f["xz"][0], f["xz"][-1])}
    joined = {f["detail"] for f in features for pt in (f["xz"][0], f["xz"][-1])
              if (f["id"], tuple(pt)) in old_ends}
    assert joined == {"rail", "residential", "sidewalk", "steps"}
    assert sum((f["id"], tuple(pt)) in old_ends for f in features
               for pt in (f["xz"][0], f["xz"][-1])) == 5
    bridge, = (f for f in features if f["bridge"])
    assert bridge["kind"] == "rail"
    assert LineString(bridge["xz"]).crosses(LineString(by_id[35184398371630][0]["xz"]))
    output = {k: base[k] for k in ("source", "license", "attribution", "origin", "convention")}
    return dict(output, features=features)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", type=Path)
    cli.add_argument("data", type=Path, help="directory with the game's roads.py, projection.py, route.csv, roads.json and terminal.json")
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    result = extract(args.archive, args.data)
    file = HERE / "horizon.json"
    text = json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n"
    if args.check:
        if file.read_bytes() != text.encode("utf-8"):
            raise SystemExit("horizon.json differs from the archived extract")
    else:
        file.write_bytes(text.encode("utf-8"))
    print(len(result["features"]), "lines,", sum(len(f["xz"]) for f in result["features"]), "points, five matches to roads.json and one full match to terminal.json")
