# PlachtyCorner: the corner house at Svornosti × Jindřicha Plachty (tasks 458–460)

![Approach views, day and dusk: driver on Svornosti before the right turn, and the Jindřicha Plachty pavement](views.jpg)

The views are offline renders from `render.py`: a NumPy z-buffer with the shipped Smíchov textures and simple sun shading. They have no URP lighting, shadows, fog or the evening-room shader. Neighbours are grey blocks at their measured tops. **Not a Unity frame.**

## Which building

On the 652 m legal return chosen in #324 (pinned head `9ee85cdb84f1da1e83e0dce709e3aa67d7d9913d`), the route turns right from Svornosti (south) into Jindřicha Plachty (west) at OSM node 25675241. The inside corner of that turn is **OSM way 49353987**, game id **35184421442819** (2^45 + way id). It faces the driver for the whole approach down Svornosti and stays beside the car through the turn. The address points beside it share conscription number 887 on both streets (Svornosti 887/21, Jindřicha Plachty 887/12), so it is one corner house with two street faces. The ID was posted on issue #7 so that 455–457 leaves it out.

Today the game draws it as a coarse 14 m shell in `Architecture/distance-sites.json`. It is not in `Smichov/data/buildings.json`.

## Measured, approximate, design

| | Value | Kind |
| --- | --- | --- |
| Outline | 6 corners; Jindřicha Plachty wall 19.82 m, Svornosti wall 21.53 m | Measured (OSM, RÚIAN-sourced building) |
| Eave | 16.9 m above median lidar ground | Measured (`heights.json`, IPR model 2009-08 + DMR 5G) |
| Roof top | 20.4 m | Measured |
| Roof form | no flat part (flat share 0.00) | Measured |
| Roof shape | hipped height field, eave to top at the plan's deepest point (26.9°) | Approximate: built from the measured eave and top, not from the model's faces |
| Ground under the outline | −0.1 … +0.1 m about the median (lidar) | Measured |
| Levels | 4 (OSM tag) | Mapped, not checked |
| Storeys | ground 4.40 m (0.55 m socle), three upper 4.167 m | Design: chosen so four storeys reach the measured eave |
| Bays, depths, doors, cornice, colours | see `corner.json` → `design` | Design |
| Uses | no shop, amenity, office or craft is mapped on any of the four corner houses | OSM read 2026-12-17 08:11 UTC |

Because nothing is mapped, the sign plates are blank dark panels with no text. The shopfront glazing reuses atlas tile `shop` 15, a shelf display with generic goods. It is a placeholder and does not claim what is sold there. No photograph of this house was compared: the façade is original and unverified.

## What it builds (`corner.py`)

- **Jindřicha Plachty face:** four shopfronts recessed 0.35 m with reveals, sills and blank sign plates, plus a shop door in the bay next to the corner, recessed 0.45 m.
- **Svornosti face:** four shopfronts and a central house door, 1.4 m wide.
- **Both street faces, upper floors:** 1.30 × 2.10 m windows recessed 0.22 m, with sills and head mouldings. A string course at 4.4 m, and a two-step cornice of 0.25 m and 0.45 m at the eave.
- **Bands round the corner:** the socle, string course and cornice continue round the street corner through 16 corner blocks.
- **Back and party walls:** the same windows on upper floors, recessed 0.15 m, with a plain ground floor.
- **Roof:** the hipped roof in the `RoofTile` texture.
- **Size:** three batches using the shipped Smíchov materials: 2,488 `FacadeLime`, 152 `FacadeBays` and 256 `RoofTile` triangles, **2,896 in all**. The PD01 pack is about 43 KB. `Smichov/buildings.py` is imported read only for `Batch`, `Wall` and the atlas tiles.

## Checks (`checks.py` → `checks.json`, against the pinned #324 prototype)

- **Wall cover:** both street walls are 100 % covered by wall or recessed glazing from −0.6 m to the eave at 2 cm cells, with 0 empty cells.
- **Winding:** 0 wall triangles face inward, and 0 roof triangles face down. Batch export also passed its planarity check.
- **Contacts:** nothing below 2.5 m sticks out more than 0.06 m from the outline (the socle and sills), so walking contacts stay the same.
- **Doors:** the shop door is 1.2 m wide and the house door 1.4 m. A 0.28 m world-aligned player square (`WalkContacts.cs`) fits on a landing 0.02 m clear of every projection. The landing is 100 % on paving once the proposed forecourt is added; without it, it is 0 %.
- **Pavement gap:** #324's footway stops 1.645 m short of the walls. `checks.json` → `forecourt` is a **proposed 71.35 m² paving polygon** between that footway and the two street walls. It is handed to 452–454, which owns the surface partition, and is not built here.
- **Turn clearance:** the building, including projections, is 2.968 m from the #324 road and 5.865 m from the route centre line. That leaves 4.965 m from a 0.90 m half-width car body on the centre line. It does not overlap the road or footway.
- **Base height:** the shipped terrain under the outline corners ranges from 1.853 to 2.406 m (`Smichov/geometry.elevation`). The installer sets the floor base to the highest value, and the 0.6 m socle covers the 0.55 m fall. 452–454 will regrade this ground, so re-run the pack step after that.

```sh
python3 -I -B -m unittest discover -s unity/Tools/Architecture/PlachtyCorner -p 'test_*.py'   # 13 tests
python3 -B unity/Tools/Architecture/PlachtyCorner/corner.py --check
git fetch origin 9ee85cdb84f1da1e83e0dce709e3aa67d7d9913d && mkdir -p /tmp/r324 && \
  git archive 9ee85cdb84f1da1e83e0dce709e3aa67d7d9913d unity/Tools/Smichov/AndelReturn | tar -x -C /tmp/r324
python3 -B unity/Tools/Architecture/PlachtyCorner/checks.py --route /tmp/r324/unity/Tools/Smichov/AndelReturn/prototype.geojson --check
python3 -B unity/Tools/Architecture/PlachtyCorner/render.py --route /tmp/r324/unity/Tools/Smichov/AndelReturn/prototype.geojson
# needs numpy, shapely, pyproj, scipy, laspy+lazrs and the two archives (sha256.txt):
python3 -B unity/Tools/Architecture/PlachtyCorner/measure.py --model BD3_Prah_7-2_shp.zip --ground PRAH72.zip --check
```

`snapshot.py` rebuilds `osm-snapshot.json` from an OSM API download of bbox 14.4078,50.0700,14.4098,50.0714. Run it with `python3 -I`. It keeps buildings, highways and address points within 45 m of the junction, with allowlisted tags only, and no user or changeset fields.

## Integration (`install.py`, not applied)

Dry run by default. Each anchor must match exactly once. A second run and CRLF files are refused.

1. `Packs/MeshPack.cs`: adds `"Architecture/PlachtyCorner"` after `"Architecture/Distance"` in the required catalogue.
2. `Runtime/PragueGame.cs`: loads it right after `Architecture/Distance`.
3. `Architecture/distance-sites.json`: drops the coarse shell row for `35184421442819`.
4. Writes `Resources/Architecture/PlachtyCorner.bytes` at the terrain base.

Then run the shared bakes:

```sh
python3 unity/Tools/Architecture/PlachtyCorner/install.py --apply
python3 unity/Tools/metadata.py --write
python3 unity/Tools/Architecture/distance_map.py      # regenerates distance-collisions.json
python3 unity/Tools/Architecture/distance.py          # rebakes Distance.bytes
```

**Expected result**, tried on a scratch copy of main `cdf4b6a`:

- 3 files edited (+2/−2 lines) and `git diff --check` clean.
- `PlachtyCorner.bytes`: 3 batches, 2,896 triangles, 43,271 bytes.
- `metadata.py`: 1 GUID added.
- `distance_map.py`: 1,282 plots and 4,218 wall segments.
- `distance.py`: 51 batches, 190,753 triangles. `Distance.bytes` goes from 2,927,477 to 2,926,835 bytes.
- A final `metadata.py` adds 0 GUIDs.

The shell's collision rows disappear with that rebake. The six wall rows for this house are in `corner.json` → `collisions`, in the same format. They still need adding to a collision source; I did not pick one, because that is a shared file.

## Still needed

- Unity editor or player run, C# compile and a real frame. None of these was run.
- **Evening light:** the evening-room shader does not apply, because the windows are atlas glazing in this pack's own batches. The dusk glow in `views.jpg` exists only in the offline render.
- **Forecourt paving:** the 71 m² gap between #324's footway and the walls needs building (452–454).
- **Collisions:** the six wall rows need wiring in.
- **Field check:** the real shopfronts, entrances, roof pitch and colours should be compared with a photograph or survey.
- **Neighbours:** the party wall on the west side and the courtyard walls are plain. The neighbouring houses stay as distance shells unless 455–457 promotes them.

## Sources and licences

- Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0: `osm-snapshot.json`, the outline and everything derived from it.
- Datový podklad © IPR Praha: Budovy 3D, sheet Prah 7-2, CC BY 4.0 (`heights.json`).
- ČÚZK, 2026, ZABAGED® DMR 5G sheet PRAH72, CC BY 4.0 (`heights.json`).
- The archive hashes in `sha256.txt` are the same as for AndelFronts.
- Route prototype: #324 at `9ee85cd`, ODbL. It is read from temporary space, and its SHA-256 is in `checks.json`.
- Textures: the shipped, generated Smíchov `FacadeBays`, `FacadeLime` and `RoofTile`, used by reference only.
