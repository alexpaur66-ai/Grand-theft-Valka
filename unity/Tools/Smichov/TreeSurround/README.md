# Tree surround for Pod Závěrkou and Na Konvářce

`survey.py` writes [../data/trees-surround.json](../data/trees-surround.json), which `foliage.py` reads in `surround_planting()`. See [foliage-design.md](../foliage-design.md) for what the pass adds. Rebuild order is unchanged: foliage, fixtures, street.

Run it only to refresh the data. The inputs are outside the repository:

```sh
python3 survey.py houses.csv aerial-2025/ wide.osm
```

| Layer | Source | Status |
| --- | --- | --- |
| `streets` | OSM ways 27112787, 4672709, 1475113265, 36146454 (© OpenStreetMap contributors, ODbL 1.0) | measured |
| `areas` | OSM scrub, wood and forest polygons within 150 m of those ways | measured outlines. Trees inside them are design. |
| `crowns` | Dark blue-green blobs of at least 9 m² in the March 2025 leaf-off orthophoto (Datový podklad © IPR Praha, CC BY), merged where the 60 m tiles overlap | observed position and radius. Not a species survey. Shadowed hollows and dark shrubs can pass the threshold. |
| `anchors` | Address point of Na Konvářce 20 | measured point. The birch beside it is placed by design. |

Detection uses a 9 px blur, a dark green test (value 38 to 100, green above red by 5, blue within 7 of green), a 1.25 m opening and an area limit. The thresholds were tuned by eye on overlays of the PZ and NK tiles. No photo or aerial crop is committed.

Checks: `python3 foliage.py --check-ground` needs a rebuilt `Ground.bytes` (run `fixtures.py` and `street.py` after this bake). Run the HillGates, Konvarce, HillHomes, SouthGardens, SouthCourt, DomovyLife and TreeStudy tests as well.
