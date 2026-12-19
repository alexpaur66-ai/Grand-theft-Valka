"""Download the five OSM parking polygons and write lots.json.

Needs network access to api.openstreetmap.org. Run only to refresh the data;
the checked-in lots.json is what the placer reads. Data (c) OpenStreetMap
contributors, ODbL 1.0. See SOURCE.md.

    python3 -I unity/Tools/Fleet/Lots/fetch.py
"""
import json
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "Smichov/data"))
import projection  # noqa: E402  (WGS 84 tangent frame used by every district dataset)

WAYS = [691407480, 931718299, 1361268404, 1477394989, 237686866]
API = "https://api.openstreetmap.org/api/0.6/way/{}/full.json"


def fetch(way):
    req = urllib.request.Request(API.format(way), headers={"User-Agent": "grand-theft-valka-lots/1"})
    with urllib.request.urlopen(req, timeout=60) as r:
        elements = json.load(r)["elements"]
    nodes = {e["id"]: e for e in elements if e["type"] == "node"}
    w = next(e for e in elements if e["type"] == "way")
    return {
        "id": way,
        "tags": w["tags"],
        "version": w["version"],
        "timestamp": w["timestamp"],
        "nodes": w["nodes"],
        "lonlat": [[nodes[n]["lon"], nodes[n]["lat"]] for n in w["nodes"]],
        "xz": [[round(v, 3) for v in projection.xz(nodes[n]["lon"], nodes[n]["lat"])] for n in w["nodes"]],
    }


def main():
    old = json.loads((HERE / "lots.json").read_text(encoding="utf-8")) if (HERE / "lots.json").exists() else {}
    keep = {lot["id"]: lot.get("plan", {}) for lot in old.get("lots", [])}
    lots = []
    for way in WAYS:
        lot = fetch(way)
        lot["plan"] = keep.get(way, {})   # design choices stay beside the measured data
        lots.append(lot)
    out = {"source": "OpenStreetMap API 0.6, ways/full", "license": "ODbL 1.0",
           "attribution": "(c) OpenStreetMap contributors", "origin": "projection.py frame, metres, +X east, +Z north",
           "lots": lots}
    (HERE / "lots.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
