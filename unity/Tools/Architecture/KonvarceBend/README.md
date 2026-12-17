# KonvarceBend: the garage row on the Na Konvářce bend (tasks 509–511)

[Tasks 509–511](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7800280202) ask for the most visible remaining generic street-facing pair of Na Konvářce homes or garages beyond the #317 terrace, rebuilt from verified roof and frontage evidence at the real slope. This folder picks the pair, measures it, builds an original replacement and proposes an anchored, reversible installer. Nothing is applied to shared files, and nothing ran in Unity.

![Matched views, today and with this layer](views.jpg)

`views.jpg` is a flat-shaded software render made by `render.py` (game ground plus either an approximation of today's generic shells or this layer), not a Unity frame. The eye is 1.1 m above the drive line at stations 2,185 (uphill) and 2,265 (downhill), turned towards the pair. Neighbours, planting and the cockpit are not drawn.

## Run

Python 3 with numpy and shapely 2 (scipy where `Smichov/geometry.py` needs it; Pillow for `render.py`; pyproj, laspy and lazrs for `measure.py`, as in HillHeights). From the repository root:

```sh
python3 -I unity/Tools/Architecture/KonvarceBend/select_pair.py --check      # selection.json current
python3 unity/Tools/Architecture/KonvarceBend/bend.py --check                 # bend.json current
python3 unity/Tools/Architecture/KonvarceBend/render.py /tmp/views.jpg        # about 7 s
python3 -B -m unittest discover -s unity/Tools/Architecture/KonvarceBend -p 'test_*.py'
python3 unity/Tools/Architecture/KonvarceBend/measure.py \
  --model /path/BD3_Prah_7-3_shp.zip --ground /path/PRAH73.zip --check        # measured.json current
python3 unity/Tools/Architecture/KonvarceBend/install.py                      # dry run of the integration
```

## Which pair and why (509)

`select_pair.py` reuses the plan sight survey of `KonvarceHouse/select_house.py` (Na Konvářce stations 2,068–2,427 every 1 m, uphill and downhill, plan sight lines up to 60 m inside ±50° of the heading, other footprints block; terrain and planting ignored). It drops everything that survey treats as already detailed (HillHomes, HouseEntries entrances, HillGates, HillGarage, ids named in `Smichov/buildings.py`), the #317 terrace (way 50215443) and outlines under 15 m². A pair is two outlines at most 4 m apart, scored by the stations from which either is seen.

Result in [selection.json](selection.json): **OSM way 50215606 (game id `35184422304438`) and way 380929251 (`35184753018083`)**, 3.31 m apart, seen together from 126 m uphill and 105 m downhill (stations 2,098–2,287), 7.17 m and 6.12 m from the drive line. The next pair (50215606 with the touching 380929386) scores 225.

## Evidence

| Item | Status | Value | Source |
| --- | --- | --- | --- |
| Use | mapped | both `building=garage` | OSM via `Survey/garages.csv` (checked 2026-12-16) |
| Outlines | mapped | 287.7 m² (about 47 × 6 m) and 17.9 m² (about 6 × 3 m) | OSM via `Smichov/data/buildings.json` |
| Roof | **measured** | flat; 1.76 m and 1.70 m above the median lidar ground on each outline; roof cover 0.972 and 0.937; model month 2009-08 | IPR Budovy 3D sheet 7-3 + DMR 5G PRAH73 ([measured.json](measured.json)); agrees with the `roof_under_2m` hold in `HillHeights/heights.csv` |
| Ground along the walls | **measured** | 50215606: −2.73 to +3.30 m about the median (about 6 m of fall along the 47 m sides); 380929251: −1.34 to +0.87 m | DMR 5G, 1 m steps per edge in `measured.json` |
| Today in the game | **read from code** | `buildings.json` height 0, so `choose_style` draws a seeded generic height: 11.2 m for 50215606 (a villa shell) and about 2.94 m for 380929251. Computed from the generator's first seeded draw, not decoded from `Houses.bytes` | `Smichov/buildings.py` `choose_style` |
| Door positions, widths, piers, colours, coping | **design** | 2.40 × 2.10 m doors, 2.95 m bays, 0.12 m recess, 0.05 m piers, 0.20 m retaining coping | no photograph or survey of the real fronts was used |

So the largest mismatch here is volume: the game draws an 11.2 m villa where OSM maps a garage whose measured roof is 1.76 m above the median ground.

## The layer (510)

`bend.py` builds both outlines on the game ground (`Smichov/geometry.elevation`, the generator's pad rule for the base):

- **Roof:** a flat slab at the measured height above the game base, with a 0.22 m fascia.
- **Walls:** every outline edge in 0.5 m strips from 0.3 m below the game ground. Where the bank stands higher than the roof the wall becomes a retaining wall that rises 0.20 m above the ground and gets a coping cap.
- **Openings:** a door is placed only where the measured roof leaves at least 2.10 m clear plus a 0.15 m lintel over the highest ground under the opening. The door face is the edge nearest the drive line that has that clearance on its median, otherwise the edge with the most clearance.
- **Result on today's game ground:** one door on the 6 m downhill end of 50215606 (2.55 m clear), none on 380929251. The long street side of 50215606 has too little clearance on the game ground. The game ground on these outlines spans −1.78..+2.33 m and −0.63..+0.49 m about its median, against −2.73..+3.30 and −1.34..+0.87 m in the lidar, so the game terrain is flatter than the real bank here, which hides openings the real slope may allow.

614 triangles in six vertex-coloured batches (Concrete 520, Coping 50, Slab 16, Door 10, Reveal 14, Roof 4); the pack is 9,351 bytes.

### Reversible selection and installer

`install.py` (dry run unless `--apply`; each anchor must match once; refuses a second run and CRLF files):

1. `Smichov/buildings.py`: add the two ids to the `ANDEL` skip set, so the generator stops drawing their generic shells. Removing them restores today's shells.
2. `MeshPack.cs`: add `"Smichov/KonvarceBend"` to `MeshCatalog.Required`.
3. Write `Resources/Smichov/KonvarceBend.bytes` with `bend.py --pack`.

Then `python3 unity/Tools/metadata.py --write` and `python3 unity/Tools/Smichov/buildings.py --mesh-only`.

## Checks (511)

- 8 unit tests pass: outputs current, selection excludes the terrace, roofs face up, all 520 wall triangles face outward, nothing below 2.5 m above the ground stands more than 0.06 m outside the outlines (so the player's 0.28 m square meets the same outline contacts as today), roof heights equal the measured values, doors fit under the roof, installer dry run.
- Scratch copy of main `d314c1a` with the installer applied: both anchors matched once, `git diff --check` clean, second run refused, `metadata.py --write` added 1 GUID and its check then passed. `buildings.py --mesh-only`: 629 footprints, `Houses.bytes` 560,726 → 558,732 triangles and 8,401,625 → 8,363,277 bytes; plus 614 triangles in the new pack.
- Gates and paths: the new geometry stays on the two outlines (within 0.06 m below 2.5 m), so gates and paths outside them are unchanged. Neither outline is a HillGates or HillGarage site.

## Not done or not verified

- No photograph was compared; door positions, number of bays and colours are placeholders. The real fronts may have more doors along the long side.
- The pack loader was not run: whether `MeshCatalog.Required` alone makes the game draw the pack was read from the list, not tested in Unity. Colliders still come from the outlines as today.
- The garage roof below the bank at the uphill end is hidden by the terrain; no roof garden or parapet is modelled.
- Unity editor or player: not run.

## Sources and licences

- Building model: IPR Praha *Budovy 3D*, sheet Prah 7-3. Datový podklad © IPR Praha, CC BY 4.0.
- Ground: ČÚZK ZABAGED® DMR 5G, sheet PRAH73, CC BY 4.0.
- Outlines and tags: © OpenStreetMap contributors, ODbL 1.0. `measured.json` clips the model to OSM outlines; treat it as a derived database under ODbL 1.0, like HillHeights.
- Everything else is original design in this folder.
