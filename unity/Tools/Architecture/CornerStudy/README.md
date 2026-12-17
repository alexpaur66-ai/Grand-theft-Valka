# Palác Anděl on Plzeňská

[Compare the frontage from the road and pavement](../../../../docs/unity/Palac-Andel.jpg) · Offline Vulkan views of the actual packs and shaders

Drive west from the Anděl crossing. Look left after the synagogue for Palác Anděl, a commercial building that opened in 2002. Its previous game façade had arched bays and period balconies. Two photographs of its east end support a glass curtain wall above the shops. The study ranks what the driver sees, documents which building was changed and records which measurements are still estimates.

## Files

| File | What it is |
| --- | --- |
| [visibility.py](visibility.py), [visibility.json](visibility.json) | Repeatable ranking of the generated houses by how much of them the GT driver sees between the crossing and the Radlická turn (task 131) |
| [evidence.csv](evidence.csv) | Six frontages: OSM tags, IPR measurement, the previous generator output, what the photographs show, and a change or hold decision |
| [palace.py](palace.py) | The production generator for the Palác Anděl street walls (task 132) |
| [integration.py](integration.py) | Bake generic and measured variants with the production generator |
| [check_palace.py](check_palace.py), [palace-anchors.json](palace-anchors.json) | Builds the new walls against the real generator, checks them and lists anchors, bounds and clearances (task 133) |
| [test_corner_study.py](test_corner_study.py) | Regression tests |

## What the driver sees (task 131)

`visibility.py` imports `Smichov/buildings.py` read-only, so footprints,
ground, eaves and styles are the ones baked into `Houses.bytes`. The eye sits
on the route centreline 1.085 m above the road every 2 m from s 0 to 260 m,
looking ±50° about the travel direction. Walls are cut into 1 m strips; a
strip counts when it faces the eye and the plan sight line misses every other
footprint. The unit is steradian-metres of drive (sr·m). The Zlatý Anděl
landmark is an occluder only, because Architecture/Andel owns it.

| Rank | Frontage (OSM) | Generator today | Out | In |
| --- | --- | --- | --- | --- |
| 1 | Nový Smíchov (way 382843342) | mall, 15 m | 85.7 | 84.4 |
| 2 | Plzeňská / Radlická corner (way 30635554) | period, 23 m, tiled roof | 38.8 | 20.2 |
| 3 | **Palác Anděl** (way 30635555) | period, 20 m, balconies | 26.8 | 19.4 |
| 4 | palác Křižík (relation 15067921) | office, 14 m | 32.4 | 3.2 |
| 5 | Plzeňská 14 hotel (way 30632448) | period, 20 m | 12.3 | 13.5 |
| 8 | Smíchov synagogue (way 8111177) | villa with display cases, 8 m | 5.3 | 4.2 |

This table ranks the original generated frontages used to select the first buildings to replace. The study disables all three replacement passes, including the [stepped Radlická office block](../RadlickaCorner/README.md), to keep that comparison reproducible.

Heights are ignored for occlusion, so a low building hides a taller one
behind it. That understates distant walls. The full list of 26 houses is in
`visibility.json`.

## Evidence

All sources were read on 2026-12-16 and 2026-12-17. No image is saved, traced
or embedded here. Photographs were viewed at 1280 px for proportions only.

| Key | Source | Date | Licence | Used for |
| --- | --- | --- | --- | --- |
| c-syn1 | [Smíchov, Plzeňská, synagoga a Zlatý Anděl.jpg](https://commons.wikimedia.org/wiki/File:Smíchov,_Plzeňská,_synagoga_a_Zlatý_Anděl.jpg), ŠJů | 7 September 2015 | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0) | Palác Anděl east end, synagogue |
| c-syn2 | [Smíchov, Plzeňská, synagoga a Zlatý Anděl, autobus X-9.jpg](https://commons.wikimedia.org/wiki/File:Smíchov,_Plzeňská,_synagoga_a_Zlatý_Anděl,_autobus_X-9.jpg), ŠJů | 7 September 2015 | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0) | the same, a few metres apart |
| OSM | Ways 30635555, 30635554, 8111177, 30632448, 382843342 and relation 15067921 from api.openstreetmap.org, © OpenStreetMap contributors, [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) | read 2026-12-17 | ODbL 1.0 | tags, start dates |
| IPR | IPR Praha *Budovy 3D*, measured against DMR 5G lidar ground in the project's open-data analysis (`analysis/building-heights-measured.csv`, outside the repository). Data base © IPR Praha | models 2009-08 (Křižík 2010-07) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | roof top, lowest roof edge, flat share |

**Direction, inferred.** Neither file states a direction. Both show tram
tracks, Zlatý Anděl behind the synagogue and, by the bus, a small street
plate that appears to read Stroupežnického. Zlatý Anděl lies east of the synagogue in the map, so the
camera looks east along Plzeňská and the glass block on the right is on the
south side, west of the synagogue. The OSM way next to the synagogue on that
side is Palác Anděl. This is an inference from the map, not a stated fact.

**What the photographs show of Palác Anděl:** its east end only, at a grazing
angle. Full-height glazing with thin light mullions on the upper floors, a
tall shop floor behind a dark column at the corner, and a dark band over the
shop glazing. The roof is out of frame, and so are the west part of the
front and the mapped 23 m section.

**Not used.** *Andel City.jpg* (Kucmel007, 2008-12-26, CC BY-SA 3.0) shows a
glass block with a curved top storey and coordinates near the synagogue. The
file does not say whether these are the camera or the subject, so it is not
attributed to Palác Anděl. Its curved top matches the rounded east end of the
mapped 23 m section, which is noted here as a coincidence to check, not as
evidence. *Andel-Zlaty Andel.jpg* (2007, from Stroupežnického) would cover the
Zlatý Anděl return. Commons answered HTTP 429 for it and for the file pages
during this pass, and the Panoramax search API answered HTTP 500 for every
query on 2026-12-17, so neither was checked.

## The change (task 132)

`palace.py` replaces only the two street walls of Palác Anděl: the 47.1 m
Plzeňská front and the 16.3 m east return. It also draws the mapped 23 m
section as a set-back glass storey. The footprint, the 20 m street-wall
height, the ground pad and every collision row stay as they are.

| Item | Status | Value |
| --- | --- | --- |
| Front and return positions | measured (OSM outline) | see anchors below |
| 20 m street wall, 23 m section | mapped (OSM levels and building:part, as the generator uses them) | unchanged |
| Glass curtain wall over a shop floor, dark band, dark corner column | photographed 2015, east end only | drawn along the whole front: **inferred** for the west part |
| Shop floor 4.6 m, fascia 4.0–4.6 m, five rows of 3.08 m | estimate | fits the 20 m envelope |
| Mullion module about 1.35 m, 0.07 m wide, 0.12 m proud | estimate | not counted from the photographs |
| Seven round columns 0.56 m across, shop glazing 0.95 m behind them | estimate | |
| East return | no view | same curtain wall, plain dark cladding at street level: **inferred** |
| Colours | approximate, read by eye | glass in cool grey variations, spandrels `495660`, metal `a4aaac`, dark `2c3133` |

The existing shop atlas supplies unbranded merchandise behind the dark columns. Window lighting, door pulls, mullion detail and the three illustrative shop entrances are game art. No tenant names, signs or brands are inferred. One lighting group spans two or three upper panes, with small differences in the blinds. The opaque strips across the slab edges use the cladding material to avoid stretching a single lit room across the wall.

**Not changed, with reasons.** IPR measures the roof top at 29.99 m and the
lowest roof edge at 21.39 m above the lidar ground, against the generator's
20 m street wall and 23 m section. Its 2009 model classes the roof as pitched
(flat share 0.08), while OSM says `roof:shape=flat`. The two disagree and no
photograph shows the top, so the massing is held.

### Integration contract

The shared [house generator](../../Smichov/buildings.py) calls `palace.fit` on construction. The layout queries keep the original descriptors. The standard cladding pass uses `regular_walls()` to skip the two measured faces, then calls `palace.build` once. The ranking and baseline comparison use `palace_front=False` to reproduce the original design.

`fit()` sets `rise = 0` and clears `building.parts`, so `upper_storeys()` does
not draw the 23 m section a second time. Skipping the two walls also skips
their seeded draws, so the remaining back walls of this one building take
different seeded windows. No other footprint changes: the tests bake the two
neighbours with and without the hooks and compare every vertex.
The offline comparison also checked the packed triangles. All 580,038 triangles outside the local rectangle retained the same geometry and attributes.

## Anchors, bounds and clearances (task 133)

From `palace-anchors.json`, game metres (+X east, +Y up, +Z north). Y is the
building's ground pad (median ground on the outline), 1.895 m.

| Anchor | Value |
| --- | --- |
| Front, east end → west end | (−93.349, −21.987) → (−140.201, −26.965), outward (−0.106, 0.994), 47.12 m |
| Return, south end → north end | (−90.469, −38.072) → (−93.349, −21.987), outward (0.984, 0.176), 16.34 m |
| Columns (centres, front) | x −93.709 … −139.765 at 7.72 m spacing, 0.36 m behind the line |
| Fascia top / coping top / glass section top | y 6.495 / 22.185 / 24.895 |
| Bounds of the new geometry | x −140.201…−90.351, y 1.022…24.895, z −44.449…−21.868 |
| Furthest point outside the footprint | 0.12 m (mullion caps) |
| Inside a neighbouring footprint | 0 m. The mapped outlines overlap the corner block by up to 0.15 m at the west end, so the front stops short there |
| Nearest collision row | 1.31 m from a fixture at −120.25, −23.20, measured from the outer caps to the circumscribed circle of the collision box |
| Nearest furniture point | tree 3.86 m, street lamp 4.58 m, waste basket 4.61 m |
| Nearest sidewalk line / Plzeňská carriageway line / tram line | 1.51 / 4.79 / 7.26 m |
| Triangles added | 3,186 in the dedicated layer. The generic walls they replace are skipped |

## Checks

```sh
python3 unity/Tools/Architecture/CornerStudy/visibility.py          # ranking table
python3 unity/Tools/Architecture/CornerStudy/visibility.py --check  # visibility.json current
python3 unity/Tools/Architecture/CornerStudy/check_palace.py        # builds, asserts, prints OK
python3 unity/Tools/Architecture/CornerStudy/check_palace.py --check
python3 -I -m unittest discover -s unity/Tools/Architecture/CornerStudy -p 'test_*.py'
```

`check_palace.py` runs `Batch.export()` on every batch, which rejects
inverted or non-planar faces as the bake does. It also checks that every
glass panel faces out, that the shop soffit faces down, that nothing rises
above the coping on the street walls and that nothing enters a neighbouring
footprint. The dependencies are those of `Smichov/buildings.py` (numpy,
shapely 2.2, Pillow).

## Holds and next steps

- **Corner block (way 30635554)**, the second most visible: IPR measures a
  flat roof (share 1.00) where the game has a 3.75 m tiled roof, and OSM
  gives a 2003 start. No view of its façade was found. One dated
  photograph would let the same module cover it.
- **Synagogue (way 8111177)**: the 2015 files show a plain grey render, a
  sawtooth parapet and tall round-arched windows, and no shop windows are
  visible on the Plzeňská wall. IPR measures the top at 16.9 m against the game's 8 m. Review the existing ARCADE geometry in `buildings.py` before changing the massing.
- **Nový Smíchov**, the most visible frontage, is already a modern mall and
  was not compared in this pass.
