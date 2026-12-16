# The view from Na Konvářce

At the south end of the climb, look east over the garages toward Pankrác. A few steps along the pavement reveal the two spires at Vyšehrad to the northeast. [Compare the skyline from the same cameras](../../../../docs/unity/Na-Konvarce-skyline.jpg). The comparisons use the game's meshes and shaders in offline Vulkan. The desktop player's appearance and frame rate still need to be checked.

The comparison uses 1,216 × 684 views with four samples per pixel and identical camera positions, weather, street models, animation time and residents. The 25 pairs include nine control views at Anděl, Na Knížecí and the hillside garden. The three controls in each of the three weather settings matched byte for byte. The other sixteen pairs show the effect of the sky and haze together.

The far clip of the driving camera stays at 780 m. The existing terrain, streets, buildings, trees and collisions still determine the foreground. In clear weather from the hill, the surface shader thins the middle-distance fog toward the east. Full fog resumes before the far clip. The sky behind it uses views of the river, slopes, distant housing and prominent buildings. These are scenic layers. The opposite bank has no roads you can drive on.

## Landmarks to look for

| Eye in game X, Y, Z metres | Bearing clockwise from north | What to expect |
| --- | ---: | --- |
| 34.2, 54.157, −2108.19 | 99° | City Tower and the paired wings at Pankrác. City Empiria is largely hidden by City Tower. |
| 32.697, 54.129, −2104.482 | 37.5° | The two spires of the Basilica of Saints Peter and Paul above the Vyšehrad bluff. Four metres back along this pavement the garage hides them. |
| 44.375, 54.126, −2115.82 | 63° | Grand Hotel Prague Towers, at a lower apparent height to the north. |

The trees, individual windows, lit rooms, roofs, cliffs and evening lighting are original interpretations. The layers shift relative to each other as you move. Buildings in the same layer cannot move independently. Foreground geometry can hide landmarks, and the horizon dissolves into haze outside the covered angles. It is designed for the road and hillside pavement. Long zooms and unusually high viewpoints can expose the simplifications.

## Sources and reconstruction

Geography © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) via [Protomaps](https://protomaps.com/), replication timestamp 2026-10-07T04:00:00Z. The derived map data are available under the [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The [archive and dependencies](../../Smichov/data/SURROUNDINGS.md) and [HGT source](../../Smichov/data/ELEVATION.md) give the pinned inputs. NASA/NGA SRTM was collected in February 2000 and distributed by USGS as public domain. The precise radar product revision of this copy is unknown. The playable route uses separate adapted ČÚZK data, 2026, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

- [Eight distant sections](ridge.csv) contain 1,376 raw SRTM heights in metres. Columns 518, 523, 527, 532, 540, 549, 556 and 568 of N50E014 run from 1,992 to 4,975 m east. Each CSV line holds rows 1015–1186 in north-to-south order. The shader interpolates on each plane and takes the highest view slope across the planes at three depths. It uses the game's 195.654 m datum.
- [Five high-rise groups](TOWERS.md) use fifteen oriented slabs. Projecting each part from its mapped centre keeps their bearings separate as the camera moves. The lowest shapes continue 30 m below their estimated bases to hide gaps against the coarse radar surface. The hill masks those lower edges. A rooftop step, window or reflection can differ from its modern appearance.
- [Four nearer sections](VLTAVA.md) give 512 interpolated heights between 1,150 and 1,850 m east. [1,713 outline rings](LOWRISE.md) supply the buildings along those sections. The outlines project onto their nearest plane from the first eye above. Unknown heights use 9 m for 235 rings. The generator sinks the lower part of each mass by 35% of its height, capped at 5 m, since radar includes vegetation and roof returns. Tree cover and colour vary by a fixed seed. The coarse presence flags in the section data are available for inspection. Rendering uses the actual outline rings.
- [Vyšehrad](VYSEHRAD.md) occupies a separate layer near X 982. The marked bluff and church have their own plans and estimated base. The locations and top heights of the two spires come from the map. The taper, roof pitch, colour and exposed cliff heights are estimates.
- [101 water sections](WATER.md) preserve up to four intervals along X every 50 m. The shader interpolates their endpoints from the east bank westward. Branching channels, shallow edges and narrow islands are approximate. A single water plane at game Y −6.5 m avoids spurious radar heights over the Vltava. Shoreline trees follow the outer edge with one refinement for oblique rays.

## Texture and draw cost

`Smichov/ValleyAtlas.png` is an 8 MiB uncompressed RGBA8 lookup in the player. Keep it linear, bilinear filtered, clamped and free of mipmaps. Colour conversion, block compression, resizing or mip reduction would corrupt its numerical rows. Row numbers below count from the top of the PNG.

| Rows | Channels |
| --- | --- |
| 0–7 | R and G store each radar height and its next neighbour minus 128 m. Interpolation after decoding avoids one-metre steps. |
| 8–9 | West and east endpoints of up to four channels in RGBA, in 4.5 m units. Missing channels collapse to a point. |
| 10–31 | Broken line of bank vegetation. |
| 32–151, 152–271, 272–391, 392–511 | Eastward sections at 1,150, 1,390, 1,620 and 1,850 m. The first 256 columns of the first band also hold the separate Vyšehrad layer outside its regular mask. |

The visible bands store premultiplied daylight tone, warm tint, evening light and coverage. The sky shader uses the existing sky pass. There are no extra scene objects, collision rows or per-frame CPU builds. A branch skips the lookup outside the visible sector. Shader cost depends on how much horizon is visible.

## Rebuild and verify

With the [district Python environment](../../Smichov/data/SURROUNDINGS.md), use the commands below from the repository root. The first group needs no external data.

```sh
cd unity/Tools/Architecture/Horizon
python3 -B ridge.py
python3 -B valley.py --check
python3 -B test_ridge.py
python3 -B test_silhouette.py
python3 -B test_valley.py
python3 -IB test_sky_import.py
```

The last check runs the same asset validator as CI in a temporary project. It tests a missing asset pair, incorrect PNG layout and changed import settings. Open **Prague Drive → Check Project** in Unity to test the imported texture, including desktop platform overrides. Both desktop build entry points run that check.

From that same folder, the optional source audit uses local files. The archive commands verify hashes and compare the extracted data with the committed files.

```sh
map=/path/to/prague.pmtiles
hgt=/path/to/N50E014.hgt
python3 -B towers.py "$map" "$hgt" --check
python3 -B vysehrad.py "$map" "$hgt" --check
python3 -B water_profile.py "$map" --check
python3 -B vltava.py "$map" "$hgt" --check
python3 -B lowrise.py "$map" --check
python3 -B ridge.py "$hgt"
python3 -B check_ridge.py "$hgt"
```

To regenerate the extracts, omit `--check` from the five map calls. Then run `python3 -B ridge.py "$hgt" --write` to refresh the CSV and tower constants, followed by `python3 -B valley.py` to bake the texture. Re-run the first group and `python3 -B ../../metadata.py`.

At 165 eyes across 165,165 rays, the eight terrain sections differed from the densely sampled radar surface by a median 0.014°, 95th percentile 0.134° and maximum 0.327°. At the 63° overlook, a second comparison of 1,281 directions at 1088 × 612 found a maximum vertical difference of 3.334 pixels. This measures the approximation of that elevation grid. Trees, modern roofs and real-world camera registration remain independent sources of error.
