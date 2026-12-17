# KonvarceHouse: the Na Konvářce block at station 2,332 (tasks 419–421)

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

**Cost:** 1,805 triangles in 8 batches (render 370, plinth 610, roof 45, glass 130, frame 396, door 2, coping 250, canopy 2), and a 28,955-byte PD01 pack. Colours are vertex colours, so no texture or atlas changes.

`install.py` (dry run by default, `--apply` to write) makes two one-line edits. Each must match exactly once, CRLF is refused and a second run is refused:

1. `Smichov/buildings.py`: add `35184422304275` to the `ANDEL` skip set, so the generator stops drawing its generic shell, raised parts and seeded entrance paths.
2. `MeshPack.cs`: add `"Smichov/KonvarceHouse"` to `MeshCatalog.Required`.

It then writes `Resources/Smichov/KonvarceHouse.bytes`.

I tried it on a scratch worktree of `73f4963`: both anchors matched once, `git diff --check` was clean, a second run refused, and `buildings.py --mesh-only` rebaked with 630 footprints (633 − 3). After applying, run `metadata.py --write` and the street and house checks.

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

The 12 tests check that `selection.json` and `house.json` are current, that the chosen outline is not one already detailed, that the roof top and eave equal the measurement, the triangle budget, the clearances above, the collision rows, and the installer's exact counts, duplicate refusal, CRLF refusal and second-run refusal.

The renders give 48% of the render triangles in sun shadow from the design sun (south-west, 38° up).

## Still needed

- **A real view.** Compare against a dated, reusable photograph before anyone calls this house recognizable. Every façade item above is design.
- **Collisions.** The house walls keep whatever collision the street baker derives from the footprint; check this after removing the generic shell. The garden wall's two collision rows are in `house.json` (`proposed_collisions`) but are not wired into `street.py`.
- **The approach.** The gate opens into the existing Konvarce front-garden planting, not onto a mapped path. A walk link from the road is not modelled.
- **Lighting.** The panes use the pack's `solid` mode. The `EveningRooms` lit-room effect and `FacadeBays` atlas do not apply, so the wet-dusk renders' warm windows are an offline stand-in. Integration should decide whether to move the panes onto the atlas.
- **Not run:** a Unity editor or player check, a WalkModel run at the gate, and the camera-top bounds used by `Konvarce/CameraTops.csv`.

## Sources and licences

- Building model: IPR Praha *Budovy 3D*, sheet Prah 7-3. Datový podklad © IPR Praha, CC BY 4.0.
- Ground: ČÚZK ZABAGED® DMR 5G, sheet PRAH73, CC BY 4.0.
- Outline and tags: © OpenStreetMap contributors, ODbL 1.0. Because `roof.json` clips the model to the OSM outline, treat it as a derived database under ODbL 1.0, like HillHeights.
- Everything else is original design in this folder.
