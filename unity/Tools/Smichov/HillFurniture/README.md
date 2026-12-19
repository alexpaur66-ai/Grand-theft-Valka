# Street furniture on Pod Závěrkou, upper Na Konvářce and the lanes west of them

Lamps, a hill sign set, recycling bells, bins and two bus stops that the earlier fixture passes left out. They are baked into the same [Fixtures.bytes](../../../Assets/PragueDrive/Resources/Smichov/Fixtures.bytes) by [fixtures.py](../fixtures.py), after every older pass, so the 442 earlier collision rows and the 63 earlier batches are byte for byte unchanged. The 16 new batches are named `Furniture Hill <cell> <material>` (250 m map cells) and come last in the pack.

## What is measured, seen or designed

| Item | Count | Basis |
| --- | ---: | --- |
| Street lamps from OpenStreetMap | 17 | **Mapped.** Nodes 14370152589-92, 14423412816-26, 14492167524 and 14492167529 on Děvínská, Kroupova and the U Dívčích hradů footway. All are `high_pressure_sodium`, so the lens takes the warm game tint. The mapped shape (`bent_mast` for 15, `pole` for 2) is not drawn; every lamp reuses the 5.55 m hill cobra-head. The pole may shift up to 5.4 m to clear the road, a building or a tree. |
| Pod Závěrkou lamps seen in the 2025 aerial | 6 | **Observed.** Pole bases read by eye in the IPR orthophoto ([observed.json](observed.json)), good to about 3 m. They are the poles with a cobra-head arm that stand at the kerb or at the foot of a wall. |
| Pod Závěrkou lamps filling the gaps | 6 | **Placed by design.** Spaced so no gap between neighbours is over 40 m, on the side of the nearest seen pole, 3.9 m from the game street line. Photos c00, c02 and c06 show slim grey poles with one cobra head every 30 to 40 m, but not where. The game has no lamp on Pod Závěrkou from any other pass. |
| Recycling bells | 3 | **Mapped positions** (OSM 12601967354, 12814200333, 14349340783, all glass, paper and plastic; the last also takes beverage cartons). **Designed model:** a row of 3 or 4 upright bells, blue, yellow, green and orange. The colours are the usual Prague fractions, not read from the map. |
| Pod Děvínem A and B bus stops | 2 | **Mapped** (OSM 2148071856 and 2148071857, `bus` 120 per the survey, PID refs U468Z1P and U468Z2P). Stop A is tagged `shelter=yes`, so a glazed shelter stands beside its flag, with legs that follow the steep verge. The existing stop-flag model is used with a new `Pod Děvínem` plate. |
| Signs | 5 poles | **Placed by design** from the photos: a give-way at the start of Pod Závěrkou (c06), a blue P mid street (c02), bend and slippery-road triangles about 36 m before the left hairpin of Na Konvářce (c17; moved back from 24 m to keep a resident walk clear), a give-way where the one-way street ends at Pod Děvínem (c17 only says "at the top") and a truck ban with a "MIMO DOPRAVNÍ OBSLUHU" plate 9 m inside the street at Křížová (c03, c04; the way is tagged `hgv=destination`). None of these positions is mapped, and the photo cameras are not known well enough to match poles. |
| Bins | 2 | **Placed by design:** a brown organic-waste bin on the Pod Závěrkou pavement (c02) and a green bin beside the Křížová stop (c03). |

Two things the brief asked for are not in the pack:

- **Waste basket OSM 13447904241** at (55.5, -2176.4) is in `furniture.json` but 16 m beyond the baked ground edge (z -2160), so no fixture is placed (`waste_basket_outside_ground`).
- **The Pod Děvínem stops stand on bare grass.** The game's Křížová ends at z -2031. Stop B (125.2, -2047.8) lies 17 m past it and stop A (163.1, -2136.3) 105 m past it, 7 to 8 m from where OSM draws the road. The poles keep their mapped positions and face the mapped road bearing, but there is no carriageway or pavement beside them until the street data reaches that far.

## Signs and the atlas

Six new tiles are drawn for this project as generic Czech-style pictograms: give way, left bend, slippery road and a truck ban in a red ring, plus a plain "MIMO DOPRAVNÍ OBSLUHU" plate and a `Pod Děvínem` stop plate. They use fixed free slots in the corner of [FixtureSigns.png](../../../Assets/PragueDrive/Resources/Smichov/FixtureSigns.png) (`Labels.FIXED`), so no older tile moved. The parking sign reuses the existing `P` tile. Official sign numbers are not asserted. The signs are cut to their outline (triangle or disc) with a bare galvanized back.

`fixtures.py --keep-atlas` keeps the committed pixels for every older tile. Use it on a machine without DejaVu Sans Condensed Bold. This build used Liberation Sans Bold for the two lettered new tiles (the plate and the stop plate); a rebuild with the DejaVu face changes only those two.

## Files

| File | Role |
| --- | --- |
| [evidence.json](evidence.json) | The 23 OSM nodes (id, version, position, kept tags; no user or changeset fields). Stop rows also hold the bearing of Křížová (OSM way 22091658) and the side the road is on. |
| [observed.json](observed.json) | Six lamp poles from the orthophoto, with image name and pixel. The images are not in the repository. |
| [placements.json](placements.json) | Lamp, sign and bin rows derived by [hill.py](hill.py) from `roads.json`, with `basis` and a note on each. |
| [test_hill.py](test_hill.py) | Checks the evidence, the derived files, lamp spacing, collision clearance and the atlas slots. |
| [Atmosphere check](../../../Checks/Atmosphere/Program.cs) | Expects the 29 hill lamps after the nine return-street lamps and a lens near each mapped lamp. |

The 23 mapped nodes are also in [furniture.json](../data/furniture.json) (id = OSM node + 2^44, as for the other points). The generic pass in `fixtures.py` skips them; the hill pass places them. `extract_surroundings.py` would drop them, so run `hill.py --furniture` after a re-extract.

## Rebuild and check

```sh
cd unity/Tools/Smichov
python3 HillFurniture/hill.py --furniture      # placements.json and the furniture.json rows
python3 fixtures.py --keep-atlas               # Fixtures.bytes, FixtureSigns.png, fixture-collisions.json
python3 HillFurniture/hill.py --check
python3 -B -m unittest discover -s HillFurniture
python3 -I Konvarce/frontage.py --check        # the frontage survey counts every fixture
dotnet run -c Release --project ../../Checks/Atmosphere
```

The new fixture boxes (52 rows at the end of `fixture-collisions.json`) are inputs to `street.py`, `lightmap.py`, `Fleet/parking.py`, `Architecture/distance_map.py` and `Konvarce/frontage.py`. Re-run `street.py` and `lightmap.py` to bake their contact shading and driving surface; nothing here does that. The Konvářce frontage survey outputs are unchanged: the green-bin position was chosen so no 1 m frontage sample changes. `Fleet/parking.py` would choose different cars if re-run, because the new boxes and the two bus-stop rows join its exclusion list; the baked fleet overlaps none of the new boxes.

## Limits

- Pole positions marked design are not surveyed. Sign pictograms, bell colours, lamp heights and bin models are original drawings, not copies of any real object.
- The game street line is up to several metres off the real carriageway in places (for example the east end of Pod Závěrkou), so a pole read from the orthophoto sits at its real position but its place beside the game road can differ.
- No on-site survey and no Street View image was used. Photos c00 to c17 are only described in the survey sheets; none is in the repository.
- A Unity editor or player run was not possible. The Atmosphere check exercises the lamp selector on the new pack; sign facing, pole footing on the steep verges and night appearance are unchecked in the game.

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Datový podklad © IPR Praha, orthophoto March 2025, [CC BY](https://opendata.geoportalpraha.cz/datasets/58f81453af4143b8be33d7dbab9dd387).
