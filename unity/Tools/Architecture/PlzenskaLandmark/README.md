# Smíchov synagogue on Plzeňská (tasks 179–181)

OSM way 8111177 (`building=synagogue`, `height=8`, way v13 of 2026-03-01), game id 35184380200009. The previous Smíchov bake rendered an 8 m warm-rendered villa with a camera shop, café and florist and stacked the three mapped parts as flat boxes of 18, 20 and 23 m. The production `Houses.bytes` uses the measured volumes and grey synagogue front from this folder.

## Files

| File | What it is |
| --- | --- |
| [synagogue.py](synagogue.py) | The replacement shell: `fit` / `owns` / `build`, the same contract as `CornerStudy/palace.py` |
| [check_synagogue.py](check_synagogue.py), [synagogue-report.json](synagogue-report.json) | Compares the production bake to the old front and verifies clearances, then writes before/after numbers |
| [heights.py](heights.py), [heights.json](heights.json) | IPR Budovy 3D roof heights over each mapped part, against DMR 5G lidar ground |
| [test_synagogue.py](test_synagogue.py) | Regression tests |

## Heights: 8 m vs 16.9 m vs 23 m

All heights are above the median lidar ground on the outline, the generator's own reference (`top = base + height`). IPR values come from `heights.py` on sheet `BD3_Prah_7-2` (two model buildings, model month 2009-08) and DMR 5G sheet `PRAH72`.

| Region | OSM | Previous game geometry | IPR measured (`heights.json`) | Used here |
| --- | --- | --- | --- | --- |
| Hall, part 462553991 (191 m², the east 17.6 m of the street wall) | `height=18`, `roof:shape=gabled`, `roof:height=2`, `roof:colour=copper` | flat box to 18 m | three roof faces sloping across the street axis, lowest vertices 9.8–9.9 m, ridge 13.57 m | eave 10.0 m, gabled ridge 13.57 m along Plzeňská |
| West block, part 462553992 (104 m², the west 9.3 m of the street wall) | `height=20` | flat box to 20 m | three faces of a pyramid, all from 14.16 to 16.91 m | walls to 14.16 m, flat between the walls and the pyramid |
| Lantern, part 462553993 (64 m², inside the block) | `building:part=roof`, `height=23`, `roof:shape=pyramidal`, copper | flat box to 23 m | same pyramid faces, top 16.64 m inside this part | pyramid 14.18 → 16.88 m |
| Rest of the outline (270 m²) | `height=8` | 8 m, plus shop displays on the front | flat roofs at 7.08 m (73 m²), 9.8 m (19 m²) and 12.94 m (31 m²); 71% covered by a model roof | flat roof at 8 m (OSM) |

**Conclusion.** The 16.9 m in the corner study is the IPR top of the west block's pyramid. OSM's `height=8` matches the low wings and the lowest roof edge (8.27 m in `analysis/building-heights-measured.csv`), but the three mapped parts are 4.4–6.1 m higher than IPR measures them. The previous bake peaked at 23.0 m. This shell peaks at 16.97 m, which is the 16.88 m pyramid plus the generator's ridge cap. The IPR model dates from 2009 and its vertical datum is not stated (see `Tools/HillHeights`).

Not modelled: the 12.94 m and 9.8 m flat roofs in the low region, because the outline has no mapped part for them. They lie behind the hall, away from the street.

## Appearance: evidence and estimates

Photographs: the two Commons files of 7 September 2015 listed as `c-syn1` and `c-syn2` in [CornerStudy/README.md](../CornerStudy/README.md) (ŠJů, CC BY 4.0). That review recorded plain grey render, a sawtooth parapet along the top and tall, narrow, round-arched windows, with no shop windows visible on the Plzeňská wall. Commons answered HTTP 429 during this pass, so I did not view them again. No image is saved, traced or embedded.

| Item | Status | Value |
| --- | --- | --- |
| Street wall line, hall/block split along it | measured (OSM outline and parts) | 26.84 m; hall 0–17.6 m, block 17.6–26.8 m from the east corner |
| Eaves, ridge, pyramid | measured (IPR, above) | see table |
| Grey render, no shopfronts | photographed 2015 (earlier review) | colour `a4a6a2` read by eye: **estimate** |
| Sawtooth parapet on the hall | photographed 2015 (earlier review) | drawn as stepped teeth 1.10 m pitch, 0.55 m high, 0.30 m thick: **form and size estimated** |
| Round-arched windows | photographed 2015 (earlier review) | 5 on the hall, 2 on the block, 1.05 m wide, sill 3.10 m, crown 9.10 m: **count and size estimated** |
| Two windows over the portal | **estimate** | sills raised to 3.90 m so they clear the portal's head band |
| Glazing | **estimate** | one frosted grille treatment across all seven arches, sampled from the glazed upper panel of the existing façade atlas. This keeps the glass reflective without showing apartments inside the synagogue. |
| Portal | position from the generator's own seeded door bay (u 10.48 m), 1.60 × 3.10 m plain dark door: **estimate** | no door is documented in the evidence |
| Roof colour | OSM `roof:colour=copper` | tone `7a6a5c` is a guess; patina is not known |
| Side and rear walls | no view | plain render to the height of the volume behind them |

No shop displays, signs, lettering, religious symbols or imported photographs are drawn.

## Walkway (task 181)

The former ARCADE front puts displays, awnings and cases up to **0.93 m** in front of the wall, onto a pavement whose nearest line is 1.72 m from the wall. The shell keeps everything within **0.08 m** of the street wall (0.145 m anywhere on the outline, at the plinth corners). It also removes 1,492 display triangles. Nearest collision row: 2.48 m. Tram track: 7.29 m. No arcade is drawn, so the walkway problem does not arise. Both approach directions see the front (`views` in the report; front-facing cosine 0.21–0.51 at 34–62 m).

## Production bake

1. End of `Building.__init__`: `self.landmark = synagogue.fit(self, record['id'])` (import `from PlzenskaLandmark import synagogue` next to `CornerStudy.palace`).
2. In `Building.regular_walls()`: also skip walls where `self.landmark and synagogue.owns(self.landmark, face)`. This applies to every outline wall, so the ARCADE `shopfront` and `Showcase` code never runs for this building.
3. End of `Building.bake()`: `if self.landmark: synagogue.build(self, sys.modules[__name__])`.

The footprint, ground pad (`base` 0.386 m), collision rows and portal layout are retained. The existing 16-triangle flat roof covers the low wings at 8 m.

The baseline test still draws the `ARCADE` version. The detailed version uses a single front junction at the common boundary of the hall and west block, with an inset plaster backing behind the east gable's eave seam.

The synagogue uses 1,656 triangles, down from 22,096. It uses the existing `FacadeLime`, `FacadeBays` and `RoofTile` materials.

`entrance_paths()` skips buildings with route chain under 1120 m. The street bake therefore uses no path for this building, and the portal position is cosmetic.

## Checks

```sh
python3 unity/Tools/Smichov/buildings.py --mesh-only --check
python3 unity/Tools/Architecture/PlzenskaLandmark/check_synagogue.py --check
python3 -I -m unittest discover -s unity/Tools/Architecture/PlzenskaLandmark -p 'test_*.py'
python3 -I unity/Tools/Architecture/PlzenskaLandmark/heights.py --model BD3_Prah_7-2_shp.zip --ground PRAH72.zip --check
```

The checks run `Batch.export()` on every batch, which rejects inverted or non-planar faces. They also assert that:

- no shop display is drawn;
- the top is within 0.1 m of the pyramid apex;
- nothing extends more than 0.16 m outside the footprint or 0.02 m into a neighbour;
- every front pane faces the street;
- no collision row touches the front;
- both approach directions see it;
- openings are at least 0.2 m apart.

[Compare the old and new hall](../../../../docs/unity/Smichov-synagogue.jpg) from the pavement and the tram. The offline Vulkan renderer used the game’s geometry and shaders. A test for daylight leaking through the joints found zero gaps across 48 samples at the east eave and 112 at the west block. A Unity Editor or player test is still needed.

## Sources

- OSM ways 8111177, 462553991, 462553992, 462553993 from api.openstreetmap.org, read 2026-12-17. © OpenStreetMap contributors, ODbL 1.0.
- IPR Praha *Budovy 3D*, sheet Prah 7-2, CC BY 4.0, "Datový podklad © IPR Praha".
- ČÚZK DMR 5G, sheet PRAH72.
- Photographs `c-syn1`/`c-syn2`: see CornerStudy.
