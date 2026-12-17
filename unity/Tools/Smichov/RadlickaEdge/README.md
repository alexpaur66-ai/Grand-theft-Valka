# Ženské domovy · Radlická wall foot and lawn edge

Astra tasks 368–370 on [issue #7](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7796935026). A render-only layer for the bare foot of the west wing's Radlická face (wall 17 of OSM way 30625501), with flush edging along the lawn in front of it. Coordinates are metres from the route origin (`data/projection.py`), +X east, +Z north. On wall 17, `u` runs from the north corner (−118.32, −359.39) south to (−108.14, −422.21) and `d` points out from the wall. **Measured** means read from committed game packs or projected from OSM. **Observed** means seen in a cited photo, approximately. **Inferred** means chosen here.

```sh
python3 -m pip install numpy==2.3.5 shapely==2.2.0 scipy Pillow==13.0.0   # as Domovy and DomovyLife
python3 -I unity/Tools/Smichov/RadlickaEdge/radlicka_edge.py            # write RadlickaEdge.bytes (about 1 s)
python3 -I unity/Tools/Smichov/RadlickaEdge/radlicka_edge.py --check
python3 -I unity/Tools/Smichov/RadlickaEdge/measure.py                  # write report.json (about 4 s)
python3 -I unity/Tools/Smichov/RadlickaEdge/measure.py --check
python3 -I -B -m unittest discover -s unity/Tools/Smichov/RadlickaEdge -v   # 11 tests, about 4 s
python3 -I unity/Tools/Smichov/RadlickaEdge/views.py                    # about 47 s, rewrites views/*.jpg
```

The generator reads the committed `Domovy.bytes`, `Ground.bytes`, `Domovy/tints.csv` and `data/buildings.json`. Rebuild after any rebake of Domovy or Ground; `--check` and the tests catch stale output. Nothing in `Resources`, no shared generator and no collision row is changed by this PR.

## 368 · Where the edge is sparse

**Survey.** Re-running the [DomovyLife survey](../DomovyLife/README.md) on main `5c8d8d5` (`domovy_life.py --survey`) gives the same ranking as its committed table: 2,717 of 5,193 walkable cells within 18 m of the complex are dead (no upright game geometry within 3 m). Patch 4, 323 m² at X −127.5…−114.5, Z −405.5…−364.5, is the Radlická verge in front of the west wing. Patches 1–3 are on the Stroupežnického and court sides, which the task keeps out of scope.

**What the wall foot shows today (measured).** The Domovy render on wall 17 is one band whose underside is level at Y 6.915 m from u 3.39 to 63.45. The baked ground beside the wall falls from 6.80 m at the north corner to 5.58 m at the south corner. Below the render only the plain `Houses.bytes` shell is drawn, at `d` 0, from 0.15 m tall at the north end to 1.33 m at the south end. Its lowest sashes start 1.14 m above the ground at the north end.

**Ground in front (measured, `Ground.bytes`).** Pavement (kind 2) for the first 2.85 m from the wall (the urban pavement buffer, see [DomovyStudy](../DomovyStudy/README.md#where-the-pavement-comes-from)), then grass (kind 3) to about 9–13 m, then the Radlická pavement, then the road from about 10 m out at the south end.

**Mapped objects (OSM, [`sources.json`](sources.json), retrieved 17 December 2026).**

| Object | OSM | Position | In the game |
| --- | --- | --- | --- |
| Lawn O1, `landuse=grass` | way 318903077 v4 | façade to Radlická pavement | Grass, with the 2.85 m pavement strip along the wall |
| Radlická sidewalk, `surface=asphalt`, `lit=yes` | way 141693321 | west of the lawn | Pavement |
| Three benches with backrests | nodes 13994521897, 13994533902, 13994533907 | (−128.96, −376.77), (−127.32, −381.20), (−126.06, −385.47) | Already in `Fixtures` (furniture ids 17606180566313, 17606180578318, 17606180578323) |
| Waste basket | node 13994533905 | (−132.53, −367.05) | Already in `Fixtures` |
| Street lamp | node 13173129272 | (−120.97, −409.02) | Already in `Fixtures` |
| Catenary mast | node 13173129273 | (−125.92, −394.07) | Listed by [OverheadEvidence](../../OverheadEvidence/README.md); not checked here |
| Three parcel lockers and a vending cabinet | nodes 12071914369–71, 13994533913 | north corner, (−130.7…−124.7, −374.1…−362.3) | Not drawn. Branded commercial units; left out |

No entrance, steps or tree is mapped in the area X −140…−100, Z −430…−355 (`entrances_steps_trees_in_area` is empty). No stop is on this stretch: Na Knížecí W is 86 m away on Stroupežnického. DomovyStudy's 2014 photos R1 and R2 ([Commons, ŠJů, CC BY-SA 4.0](../DomovyStudy/README.md#references-68)) show semi-basement windows at grade on this face (finding F2, approximate) and a plain kerb edge to the lawn with no fence or hedge (F11, approximate). They were not re-viewed for this pass, no image was stored, and no Panoramax picture lies on Radlická (DomovyStudy search of 2026-12-16).

## 369–370 · What the layer draws

From u 4.0 (1.08 m south of the generator door at u 1.67–2.92 and clear of its threshold) to 0.25 m before the south corner, 59.4 m in all.

- **Stone socle (inferred).** 126 coursed slabs on the `Granite` texture, 0.06 m proud of the shell, 0.5 m courses counted down from the render underside, 1.2 m slabs with alternate courses offset by half, 8 mm open joints over a dark mortar plane 0.02 m proud. The render, 0.101 m proud, overhangs the top course by 4 cm. Slabs run 5 cm below their local ground. Height follows the falling street: 0.15 m at u 4, 1.33 m at the south corner.
- **Semi-basement windows at grade (observed presence, inferred everything else).** One opening under each ground-floor window axis where the socle leaves at least 0.40 m between 0.30 m above the highest ground under the sill and 0.20 m below the render. That gives eight, at u 47.3–62.8, the south end, where the street has dropped: 0.90 m wide, 0.44–0.70 m high. Each has a projecting stone sill (0.10 m deep, 1.0 m long), a dark steel frame with a centre mullion, dark glass 12 mm proud of the shell, stone reveal linings, six round bars and two flat rails. The 20 axes further north get no opening, because the socle there is under 0.9 m tall.
- **Lawn edging (observed plain edge, inferred granite).** A 0.10 m strip centred on each pavement/grass boundary in `Ground.bytes`, sampled every 0.5 m: one run along the wall strip (u 4–63) and three along the Radlická pavement side (u 7–12.5, 14–44.5, 45–63). It lies 7.5–8.1 mm above the baked ground over its whole area.

Colours: stone `b9b6ae`, sills slightly lighter, reveal linings darker, steel `2c2f30`, glass `1f2628`, joints `4a4b48`, edging `a9a7a1`. All are inferred.

## Measured results ([`report.json`](report.json))

| | |
| --- | --- |
| Pack | `RadlickaEdge.bytes`, PD01, 4 batches, 3,210 triangles, 6,872 vertices, 47,870 bytes |
| Batches | socle and sills (`Smichov/Granite`) 1,580; joints (vertex colour) 122; semi-basement windows (vertex colour, metallic 0.35) 1,056; lawn edging (`Smichov/Granite`) 452 |
| Deepest element below head height | 0.100 m from the wall (sill). Domovy's limit is 0.16 m |
| Highest element | 1.333 m above the local ground, everything stays under the render underside |
| Edging | 7.5–8.1 mm above the ground at 7 points per triangle (limit 4–12 mm) |
| Walk clearance | No `Crowd/Promenades.csv` route comes within 0.67 m of the wall zone; the nearest is 8.68 m away. No collision row is needed: nothing stands more than 0.16 m out from the wall or more than 12 mm above the paving |
| Rain cover | None. The layer adds no canopy or overhang a walker could shelter under |
| Protected places | Nearest geometry is 38.9 m from the mapped north entrance, 69.6 m from E2, 82.8 m from E1 and 86.3 m from Na Knížecí W. The Stroupežnického side door (#263, #279) is on the opposite wing |
| Dead ground | 2,717 → 2,714 cells; the verge patch 323 → 321 m². The socle is upright geometry within 3 m of only the wall strip, while most of the patch is lawn 3–10 m out |

The last row is the main limit: this pass makes the wall foot read as built, as the views show, but the open lawn stays empty by the survey's measure. Filling it needs a mapped object, and OSM maps none there.

## Views

[`views/`](views) holds three before/after pairs from the offline numpy renderer in `Domovy/views.py` (flat sun shading, no shadows, reflections or lightmaps; not Unity captures):

- `wall-foot`: on foot on the strip beside the wall at the south corner, looking north along the socle;
- `pavement`: on foot on the Radlická pavement, looking across the lawn at the south end;
- `car`: driver eye height in the kerb lane, looking at the south end.

## Integration

[`hooks.diff`](hooks.diff) is a zero-context diff against `5c8d8d5`: one entry in `MeshCatalog.Required` and one `art.Load` beside `Smichov/DomovyLife` in loading step 4.

```sh
git apply --unidiff-zero unity/Tools/Smichov/RadlickaEdge/hooks.diff
cp unity/Tools/Smichov/RadlickaEdge/RadlickaEdge.bytes unity/Assets/PragueDrive/Resources/Smichov/
python3 unity/Tools/metadata.py --write          # adds RadlickaEdge.bytes.meta
python3 unity/Tools/metadata.py
dotnet run -c Release --project unity/Checks/Packs
```

Run in a scratch checkout of `5c8d8d5`: `git diff --check` clean, the diff applied, `metadata.py` added one GUID and then passed, and `Checks/Packs` passed with `decoded and checked winding in Smichov/RadlickaEdge.bytes  4 batches, 6872 vertices, 3210 triangles` and `required mesh packs and texture references`. The PhotoWalk scene list (`Tools/PhotoWalk/world.py`) does not include the pack; add it there if a photo check should see it.

## Limits

- Nothing ran in Unity or the player. Shading of the dark glass and steel under the street shader is unverified.
- Socle, its coursing, window count, positions, sizes, grille and every colour are inferred. Only the presence of semi-basement windows and the plain lawn edge come from the 2014 photos.
- The layer follows today's Domovy render underside and `Ground.bytes`. A change to either needs a rebuild; the tests fail on stale output.
- The mapped lawn reaches within 0.71–0.91 m of the wall, but the game draws 2.85 m of pavement there. This pass does not move that edge; the edging follows the game's boundary.

## Sources

- Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). [`snapshot.py`](snapshot.py) writes `sources.json` from an API download; it keeps ids, versions, dates, projected coordinates and only the tags read here, and leaves out names, brands, contacts and contributor names.
- Photo evidence is cited through [DomovyStudy](../DomovyStudy/README.md) (findings F2, F11). No photograph is copied.
- Textures: existing `Smichov/Granite`. Everything else is vertex colour.
