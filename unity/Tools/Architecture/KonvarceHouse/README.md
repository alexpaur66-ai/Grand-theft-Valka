# KonvarceHouse: the Na Konvářce block at station 2,332 (tasks 419–421)

## In the game

Coming uphill around the bend on Na Konvářce, look right for the long block
with a clay-tiled hip roof and dark stone base. The existing mosaic path
from the west pavement climbs 3.87 m over about 13 m to the recessed door.
The door stays closed.

The [shipping mesh](frontage.py) keeps the current building base and
fits the clipped 2009 roof surfaces above it. The highest tile sits at
about Y 68.06 m, 3.6 m below the former procedural ridge. The bake closes
the narrow unmeasured strips with extensions of the adjacent roof planes
and keeps the low roof steps. Clay tiles, gutters, pale plaster, stone
window surrounds and two stacks of shallow rails are original design
choices. Windows reuse the existing FacadeBays atlas and its blue-hour
room lighting.

The mapped walls and the existing door approach keep their original
ground and camera contacts. The façade fits the door to the published
terrain at the existing path. The garden wall remains part of the
archived sketch. The bake updates one footprint in three existing
material batches and removes 1,567 triangles overall.

```sh
python3 unity/Tools/Smichov/buildings.py --mesh-only
python3 unity/Tools/Smichov/buildings.py --mesh-only --check
python3 -B -m unittest discover -s unity/Tools/Architecture/KonvarceHouse -p 'test_*.py'
python3 -I unity/Tools/EveningRooms/evening_rooms.py --check
```

## Archived study

[Tasks 419–421](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7798382141) ask for one plain, public-facing building on the Na Konvářce climb that stays in view for a long stretch, rebuilt from reusable evidence as an original, installable layer. This folder picks it, measures its roof, builds the shell and an estimated garden wall, checks clearances, and renders offline views from uphill and downhill. Nothing is applied to shared files, and nothing ran in Unity.

![Uphill and downhill, sun and wet dusk](views.jpg)

The views are flat-shaded software renders made by `render.py`: this shell only, on the game's ground function, with no neighbouring houses, planting, cockpit or Unity lighting. They are not Unity frames.

## Run

Python 3 with numpy and shapely 2 (scipy where `Smichov/geometry.py` needs it; Pillow for `render.py`; pyproj, laspy and lazrs for `measure.py`, as in HillHeights). From the repository root:

```sh
python3 -I unity/Tools/Architecture/KonvarceHouse/select_house.py --check     # selection.json current
python3 unity/Tools/Architecture/KonvarceHouse/house.py --check               # house.json current
python3 unity/Tools/Architecture/KonvarceHouse/render.py /tmp/views.jpg       # about 8 s
python3 -B -m unittest discover -s unity/Tools/Architecture/KonvarceHouse -p 'test_*.py'
python3 unity/Tools/Architecture/KonvarceHouse/measure.py \
  --model /path/BD3_Prah_7-3_shp.zip --ground /path/PRAH73.zip --check       # roof.json current
python3 unity/Tools/Architecture/KonvarceHouse/install.py                     # dry run of the integration
```

`measure.py` reads the same hash-checked archives as `HillHeights` (`HillHeights/sha256.txt`).

## Which building and why (419)

`select_house.py` walks the Na Konvářce drive line from `Route.csv` (stations 2,068–2,427) at 1 m steps, uphill and downhill. A footprint counts as seen from a station when a plan sight line of at most 60 m, inside ±50° of the heading (68° vertical field of view at 16:9), reaches a sample on its wall without crossing another footprint. Terrain, planting and canopies are ignored, so these are plan counts, not views.

It excludes footprints that already have bespoke detail: the houses and doors fitted by `Smichov/HillHomes`, the two `Architecture/HouseEntries` entrances (#301; ways 50215594 and 50215591), the `HillGates` and `HillGarage` sites, and every building id named in `Smichov/buildings.py`. It also leaves out outlines under 60 m² or with a `buildings.json` height of 3 m or less (garages and sheds).

Result in [selection.json](selection.json): **OSM way 50215443, game id `35184422304275`**, seen over 70 m uphill and 70 m downhill (stations 2,276–2,420). Its street façade is 31.17 m long, 17.24 m from the drive line, on the right going uphill. The next candidate is way 50215381 (125 m). A larger raw count (219 m) belongs to way 50215606, which OSM maps as a garage. HillHeights holds that one as `roof_under_2m`.

## Evidence and estimates

| Item | Status | Value | Source |
| --- | --- | --- | --- |
| Outline | mapped | 12-corner outline, 342.5 m² | OSM via `Smichov/data/buildings.json` |
| Use, levels, roof tag | mapped | `building=residential`, `building:levels=5`, `building:flats=8`, `roof:shape=mansard`, RÚIAN building 21927057 | OSM way 50215443 v3 (2025-04-03), read 2026-12-17 ([osm-tags.json](osm-tags.json)) |
| Roof form | **measured** | 13 clipped faces: 10 pitched at 32.8–35.4°, 3 flat. The largest falls to the NE (bearing 59°, 134 m², the street side), the others fall to the SW (240°) or form hipped ends (148°, 332°). Flat pieces at 12.6 m (34 m²) and at 9.94 m (11 m²). No face is steeper than 45°. | Budovy 3D sheet 7-3, model month 2009-08 ([roof.json](roof.json)) |
| Eave, top | **measured** | eave 9.94 m, top 13.93 m above the median lidar ground; roof cover 0.984; model base 0.30 m above the lowest lidar ground | Budovy 3D + DMR 5G PRAH73. Same as the `heights.csv` row (13.9 / 10.0 m) |
| Ground on the outline | measured | −2.02 to +1.43 m about the median | DMR 5G |
| Storeys | **estimate** | raised ground floor 0.45 m, then three storeys of 3.05 m under the eave | fits the measured eave; the five mapped levels probably also count a basement or the roof storey (inference) |
| Windows, bays | **original design** | 1.20 × 1.55 m, sill 0.90 m, bay pitch about 3.4 m, light frames | no view of the real façade was used |
| Entrance | **original design** | one 1.30 × 2.35 m door with a 2 m canopy in the middle bay of the street façade | no door location is mapped |
| Garden wall | **original design** | 1.05 m rendered wall with a coping, 0.30 m thick, 2.40 m in front of the street façade, 1.40 m gate opposite the door | no wall is mapped here |

**The roof tag and the model disagree.** OSM says mansard. The 2009 model shows a hipped roof of about 34° with a small flat top and no steep lower slopes. The model is older than the tag (2025). This layer builds the measured roof and claims nothing about a later change. HillHeights `PICKS.md` already noted that the generator draws 17.0 m plus a 3.45 m mansard rise. This shell ends 3.6 m lower, at the measured 13.93 m.

**No photograph was used.** The Commons metadata saved for the project (`open-data/commons/na-konvarce-files.csv`, outside the repository) was not opened image by image, and no image of this façade was compared. Façade colour, openings, door and wall remain placeholders until someone compares them with a dated, reusable view.

## The layer (420)

`house.py` builds one shell from `roof.json` and the outline:

- **Roof:** each measured face is triangulated with constrained Delaunay inside its clipped polygon and placed on its fitted plane, 45 triangles.
- **Walls:** every outline edge in 0.5 m strips, from 0.3 m below the game ground (a plinth) up to the measured roof along that edge, so the hipped ends close.
- **Openings:** on every wall of 4 m or more, three rows of window panes with frames and sills, drawn just proud of the render (the wall is not cut). The door and canopy sit on the street façade.
- **Garden wall:** two runs either side of the gate, following the ground.

The base level is the median of the game's ground (`Smichov/geometry.elevation`) every 2.5 m on the outline, which is the generator's pad rule. Base y 54.09, eave y 64.03, top y 68.02.

The archived shell has 1,779 triangles in eight vertex-coloured batches.
The façade winding faces outward and the plinth omits faces where the
terrain already meets its cap. The double-sided study preview
regenerates to the same image.

`install.py` reproduces the read-only anchor check for two proposed edits:

1. `Smichov/buildings.py`: add `35184422304275` to the `ANDEL` skip set, so the generator stops drawing its generic shell, raised parts and seeded entrance paths.
2. `MeshPack.cs`: add `"Smichov/KonvarceHouse"` to `MeshCatalog.Required`.

The old proposal produced a separate `KonvarceHouse.bytes` in a scratch
worktree of `73f4963`. The shipped generator instead draws the house in
`Houses.bytes`, retaining the original entrance-path generation.

## Checks (421)

From [house.json](house.json):

| Check | Value |
| --- | ---: |
| Garden wall to nearest existing solid (garden, foliage, fixture, fleet, Konvarce stone and garden rows) | 4.356 m |
| Garden wall to the nearest mapped footway or sidewalk edge (centre line − 1.026 m) | 18.035 m |
| Garden wall to the drive line | 14.548 m |
| Garden wall to other footprints | 15.146 m |
| Player square (0.28 m half-size, world-aligned) clear of the walls in the front garden / gate / landing | 0.668 / 0.318 / 0.218 m |
| Player square walked from the landing through the gate, every 5 cm | ≥ 0.218 m |

The study tests cover the archived inputs, shell and wall winding, bounds,
clearances and proposed collision rows. The production tests cover the
complete roof footprint, street wall winding, continuity around the
openings and alignment with the actual approach and collision rows.

The renders give 48% of the render triangles in sun shadow from the design sun (south-west, 38° up).

## Remaining verification

- **A real view.** Compare against a dated, reusable photograph before anyone calls this house recognizable. Every façade item above is design.
- **Windows player.** Compare the same uphill, downhill and foot approaches in Unity.

## Sources and licences

- Building model: IPR Praha *Budovy 3D*, sheet Prah 7-3. Datový podklad © IPR Praha, CC BY 4.0.
- Ground: ČÚZK ZABAGED® DMR 5G, sheet PRAH73, CC BY 4.0.
- Outline and tags: © OpenStreetMap contributors, ODbL 1.0. Because `roof.json` clips the model to the OSM outline, treat it as a derived database under ODbL 1.0, like HillHeights.
- Everything else is original design in this folder.
