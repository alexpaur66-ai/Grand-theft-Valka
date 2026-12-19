# Lamps and doorway light on the Anděl return (tasks 482–484)

Nineteen district street lamps along the 652 m public return (Na Bělidle → Staropramenná → Vrázova → Svornosti → Jindřicha Plachty → Nádražní) and two warm door lenses at the Svornosti / Jindřicha Plachty corner. Every lamp position is an estimate; see the evidence below.

![Night plan, before and after](night-plan.png)

`night-plan.png` is an offline plan view of the lamp term from `PragueSurface.shader` (diffuse on an upward normal, no paint or specular) with `LampField`'s eight-slot selection, camera 1.6 m above each sample. It is not a Unity frame.

## Evidence (OpenStreetMap API, read 2026-12-17 08:33 UTC)

[`osm-evidence.json`](osm-evidence.json) keeps, within 40 m of the pinned route centreline, every `highway=street_lamp` node, every `entrance` node and the `lit` tag of each highway way ([`fetch_osm.py`](fetch_osm.py)). Addresses, user names and changeset ids are dropped.

- **Mapped lamps:** one, node 12898793770, 29.3 m off the route near station 609. It is not on a route leg, so it is recorded and not built.
- **`lit=yes`:** Na Bělidle, Staropramenná (two of its ways), Svornosti, Jindřicha Plachty, Nádražní, Bozděchova. `lit` untagged: Vrázova (27112458) and Staropramenná ways 27889956 and 106483723.
- **Entrances:** none mapped within 40 m. The two door lenses use the #337 door positions.

So lighting exists on most legs, but no post position is mapped. Every post here is a design placement at the district spacing.

## Placement rules

- Model: the standard 7.30 m district lamp, `fixtures.Scene.lamp()`, unchanged. Contact box 0.147 m half-size and footing at `elevation + CURB`, as `fixtures.lighting()`.
- Spacing 32 m along the centreline (the district infill spacing), alternating sides where possible; each slot may move ±8 m or change side.
- Post centre 0.35 m behind the #324 road edge, box wholly on the #324 footway or the #337 forecourt, at least 0.05 m off the road. Arm points over the road.
- Kept clear: 12 m around each of the 7 route junctions (sight discs and the corners where #339 saw cars run 0.4–0.5 m wide), 4 m from each #334 zebra, 3 m from each #337 door landing, 16 m from any existing lamp.
- Player: a 0.396 m circle (the 0.28 m world-aligned square at any heading) must fit on paving behind each post without touching a mapped wall (#333 outlines, #337 corner).
- Door lenses: one 0.8 m downward lens in a dark housing 2.86 m above each #337 door landing, 0.14 m off the wall. The lens colour `fff3d4` is one `LampField` already collects.

Result: 19 posts (stations 16–624 m), 2 door lenses. Rejected candidates by reason are in `results.json` (43 no player passage, 31 junction disc, 8 no road edge, 4 off footway, 1 zebra).

## Measured (`results.json`)

| | Value |
| --- | ---: |
| New triangles | 6,564 (6,332 solid, 232 unlit) |
| New batches in `Fixtures.bytes` | 2 (63 → 65); no UVs, no texture |
| `LampField` lenses | 125 → 146 |
| Contact rows from `street.obstacles()` | 12,974 → 12,993 (appended last) |
| Shader lamp slots | 8, unchanged |
| Lamps within 52 m of any route point | before 0, after max 7 (never more than 8) |
| Route centreline samples under 0.02 diffuse | 100 % → 31.8 % |
| Nearest post box to the road | 0.127 m |
| Saloon traffic box on the centreline to a post | ≥ 2.17 m |
| Existing lenses within 80 m of the route | 6, all ≥ 112 m from the centreline |

**Old pixels:** on 5,173 shipped-ground samples within 25 m of a new lamp, 0 get darker by more than 0.01 and 1,495 get brighter (max +1.08, next to the new posts). No existing lamp loses its shader slot because none was in range before.

CPU: `LampField.Select` loops over all lenses each frame; 21 more entries (146 instead of 125) is +17 % of that loop. Not profiled.

## Run

Python 3 with numpy, shapely, scipy and Pillow. The pinned commits must be in the local git store (`git fetch origin agent/449-andel-return agent/452-return-grade agent/461-return-markings agent/455-return-houses agent/458-plachty-corner`).

```sh
S=unity/Tools/Smichov/ReturnLighting
python3 -I $S/fetch_osm.py south.osm north.osm      # refresh osm-evidence.json (raw extracts not committed)
python3 -B $S/return_lighting.py                    # placements.json, results.json
python3 -B $S/return_lighting.py --check
python3 -B $S/views.py                              # night-plan.png
python3 -B -m unittest discover -s $S -p 'test_*.py'
```

Pins (`pinned.py`, read with `git archive`, SHA-256 in `results.json`): #324 `9d8869c` (route contract v1), #336 `4aa8b4a`, #334 `f3c67f2`, #333 `b0830f5`, #337 `e71cffd`.

## Integration (`install.py`, not applied)

Two anchored edits, each must match once; dry run by default; refuses a second run, Windows line endings and a missing anchor.

```sh
python3 -B unity/Tools/Smichov/ReturnLighting/install.py --apply
cd unity/Tools/Smichov && python3 -B fixtures.py && python3 -B street.py
```

- `fixtures.py`: appends the two batches after the LinkFurniture batches.
- `street.py`: appends the 19 post contacts after the HillGates rows.

Tried on a scratch copy of main `6f03d24`: both anchors matched once, `git diff --check` clean (+7 lines). `fixtures.py` ran with `--font DejaVuSans-Bold.ttf` (the default condensed font is not in this container). The first 63 batches are identical to a control bake without the installer (positions, normals, indices, colours), and that control is identical to the shipped `Fixtures.bytes` geometry. `street.obstacles()` returns 12,993 rows with the 19 posts last. `metadata.py` adds 0 GUIDs.

Bake order: install after #324 (road and footway) and #336 (ground), so footings follow the regraded ground. The six posts at stations 276–342 m stand beyond today's ground edge at x = 336 and need the X = 408 boundary.

## Not done or not verified

- Unity not run; no GPU frames, no profiling.
- `lightmap.py` contact shading is not hooked (LinkFurniture does hook it); add `contacts()` to its `posts` line if wanted.
- The game shades with the 8 nearest lamps; at 7 lamps within 52 m the route stays under the limit, but the slot fade still applies.
- Real post positions, heights and lamp types on these streets were not surveyed or compared with photos.
- Door lens heights use the landing elevation, not the #337 pack lift.

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) (`osm-evidence.json`, `placements.json`). Route, footway and corner geometry come from the pinned PRs above.
