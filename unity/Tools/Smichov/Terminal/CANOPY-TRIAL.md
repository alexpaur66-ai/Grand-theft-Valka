# Na Knížecí bus canopies and windbreaks

Historical photos inform the native Na Knížecí bus canopies in [shelters.py](shelters.py). The three main island roofs now use flat opaque decks, grey fascia, red edge beams and red round masts. [canopy_trial.py](canopy_trial.py) retains the previous glazed bus roofs for the offline comparison in [check_canopy_trial.py](check_canopy_trial.py). Both use the same station layout, ground and waiting positions.

## Sources

All files are on Wikimedia Commons. They are cited by link only and none is copied into the repository. Dates are the capture dates in the file metadata, read on 16 December 2026.

| File | Taken | Licence | Author on Commons | What it shows |
|---|---|---|---|---|
| [Na Knižecí (001).jpg](https://commons.wikimedia.org/wiki/File:Na_Kni%C5%BEec%C3%AD_(001).jpg) | 2021-09-11 | CC BY-SA 4.0 | Juandev | Flat canopy, grey fascia over red beam, red columns, dark soffit with tube lights, second canopy of the same design behind |
| [Na Knižecí (031).jpg](https://commons.wikimedia.org/wiki/File:Na_Kni%C5%BEec%C3%AD_(031).jpg) | 2021-09-11 | CC BY-SA 4.0 | Juandev | Pedestrian view under a canopy: mesh soffit, tube lights, red columns, red-framed glazed back wall, stop flag with bay plate "2" |
| [Na Knižecí (024).jpg](https://commons.wikimedia.org/wiki/File:Na_Kni%C5%BEec%C3%AD_(024).jpg) | 2021-09-11 | CC BY-SA 4.0 | Juandev | Canopy edge from the bus lane, same fascia and beam |
| [Na Knižecí (063).jpg](https://commons.wikimedia.org/wiki/File:Na_Kni%C5%BEec%C3%AD_(063).jpg) | 2021-09-11 | CC BY-SA 4.0 | Juandev | Canopy from the tram street behind construction fencing |
| [Na Knižecí (008).jpg](https://commons.wikimedia.org/wiki/File:Na_Kni%C5%BEec%C3%AD_(008).jpg), [(016)](https://commons.wikimedia.org/wiki/File:Na_Kni%C5%BEec%C3%AD_(016).jpg) | 2021-09-11 | CC BY-SA 4.0 | Juandev | Red window frames on a concrete plinth with a timber ledge |
| [Na Knižecí (040).jpg](https://commons.wikimedia.org/wiki/File:Na_Kni%C5%BEec%C3%AD_(040).jpg) | 2021-09-11 | CC BY-SA 4.0 | Juandev | Separate small shelter by the tracks with a post-mounted stop flag, bay plate "5" |
| [Smíchov, Na Knížecí, stání 1 a 2.jpg](https://commons.wikimedia.org/wiki/File:Sm%C3%ADchov,_Na_Kn%C3%AD%C5%BEec%C3%AD,_st%C3%A1n%C3%AD_1_a_2.jpg) | 2014-03-31 | CC BY-SA 4.0 | ŠJů | Same canopy design seven years earlier |
| [Smíchov, Na Knížecí, stání 3 - 5.jpg](https://commons.wikimedia.org/wiki/File:Sm%C3%ADchov,_Na_Kn%C3%AD%C5%BEec%C3%AD,_st%C3%A1n%C3%AD_3_-_5.jpg) | 2014-03-31 | CC BY-SA 4.0 | ŠJů | Stop flag at bay 3: bus pictogram, name plate, square bay number plate |
| [Praha, Na Knížecí, stání 2 - 5.jpg](https://commons.wikimedia.org/wiki/File:Praha,_Na_Kn%C3%AD%C5%BEec%C3%AD,_st%C3%A1n%C3%AD_2_-_5.jpg) | 2014-06-04 | CC BY 4.0 | ŠJů | Red canopy edge and columns beside the bays |

Footprints remain © OpenStreetMap contributors, ODbL 1.0. On 16 December 2026 the OSM API still returned the three roofs as `building=roof`, `layer=1`, ways 779837363 and 779837364 (last edit 2020-10-16) and 779837365 (last edit 2021-03-09). These are the vector features 35185151926195–197.

## Findings, dated

- **Roof profile and structure, 2014 and 2021.** The photographed main canopies have flat opaque decks, a grey fascia above a red edge beam, red round columns and dark soffits carrying strip lights. The ground dimensions, clear heights, exact finishes and material of the fascia remain estimates.
- **Bay identifiers, 2014 and 2021.** The photos show bus stop flags with square numbered plates, including bay 3 and a separate small shelter at bay 5. This change retains the seven existing suspended signs and their reading clearance. It adds no posts or stops.
- **Back walls, 2021.** The red frames, concrete plinths and timber ledges on seven glass windbreaks follow the 2021 views. Four panes fit into each frame. The fittings, bench and bag stay in their original positions.
- **Coverage of the evidence.** The photographs establish the historical design across several views, with construction fencing in one 2021 view. The camera angles do not identify each of the three mapped roof polygons individually. The 2026 map still carries the three elevated footprints. Whether the historical canopies remain on site today is unverified.

## Native geometry and checks

The main island decks use the installed mast-height datum of the highest support base plus 4.70 m. The fascia rises 0.05 m above that datum. Its outer corners stay inside the mapped roofs, with a 0.05 m overhang around the original island rectangle. Each main island retains six, six or nine masts. The third island's annex, metro stairheads and thresholds, waiting positions, obstacle rows, all light geometry and fixtures retain their previous geometry. The red paint follows the historical design. Its exact colour and the band dimensions are illustrative.

Run the in-memory comparison from the repository root:

```sh
python3 unity/Tools/Smichov/Terminal/check_canopy_trial.py
```

It generates both roof types through the same native station layout. The check compares obstacle rows and untouched meshes exactly, measures plan coverage for each roof, and clips roof triangles against the baked pavement to find minimum overhead clearance. It clips the station geometry against each parked bus envelope and compares those heights with the actual posed roof mesh. Neither bus physically overlaps a canopy in plan. A conservative envelope allows an additional 1.55 m of clearance on each side.

| Main island roof ID | Previous → flat plan coverage | Previous → flat lowest roof underside over pavement |
| --- | ---: | ---: |
| `35185151926195` | 175.444 → 173.770 m² | 4.276 → 4.067 m |
| `35185151926196` | 184.356 → 182.689 m² | 4.235 → 4.027 m |
| `35185151926197` | 294.655 → 292.079 m² | 4.129 → 3.920 m |

All 14 waiting points remain covered. The first parked bus's envelope has no roof above it. The second keeps 1.101 m of clearance above the roof of the actual bus. Of 56 passenger sight lines, 14 were already blocked. Of 42 driver-to-sign rays from three lane starts at 1.20 m and 2.14 m eye heights, 12 were already blocked. The new canopy blocks no additional rays.

The seven windbreaks fit at least 4.98 mm inside their existing obstacles to the precision of the check. The plinths extend at least 58 mm below the paving, including on the downhill side. The dark infill panels have recessed joints. Their spacing, colours and the details of the timber ledges are estimates.

The station keeps nine batches and 63 obstacle rows. Including the new panels and windbreaks, its geometry drops from 19,652 to 18,860 triangles. The full pack falls from 95,419 to 94,627 triangles in 40 batches. See the [day](../../../../docs/unity/Na-Knizeci-canopies.jpg) and [evening](../../../../docs/unity/Na-Knizeci-night.jpg) comparisons. The images use the game geometry and shaders in offline Vulkan. The measurements cover roof panels and bus clearances. The roof minima in the table exclude lights, braces, suspended signs and furniture.
