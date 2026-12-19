# Passage data source (W7)

- Source: OpenStreetMap, ways via `api.openstreetmap.org/api/0.6/map?bbox=...` on 2026-12-19. Three calls: `14.395,50.068,14.410,50.076`, `14.393,50.0505,14.410,50.0600`, `14.393,50.0600,14.410,50.0680`.
- Licence: Open Database Licence 1.0. Credit line for the officer to add to the credits: "© OpenStreetMap contributors (ODbL)". Not added to `CREDITS.txt` here (held by #382 and #384).
- Selected: highway footway, path, steps, pedestrian, service (also cycleway, living_street, residential) with `tunnel=building_passage`, or `covered=yes`. Skipped: road tunnels, platforms, `layer` -2 or lower (metro and subway), `access=no|private`, ways under 4 m. 39 ways kept (`passages.csv`, OSM way id in the first column).
- Measured: way positions (from OSM, projected with `Smichov/data/projection.py`). Estimated: width (`HalfWidth` 1.3 m), the reverb times and levels (design values, tuned by ear later). Unknown: wall material and real ceiling height of each passage; the tail is the same stone-tunnel tail everywhere. `covered` ways are arcades and get 0.45 weight.
- The OSM map call is a snapshot of the live database, so a re-run later can differ. `passages.py --check <xml files>` compares against the committed table only for the same snapshot.
- `Sound/PassageEcho.g.cs` is generated from the same rows (outside the strict lock list, same file prefix; named on the PR).
- Not checked by eye: whether each way sits under a building in the game (OSM positions only).

Regenerate: `python3 -I passages.py MAP1.xml MAP2.xml MAP3.xml`
