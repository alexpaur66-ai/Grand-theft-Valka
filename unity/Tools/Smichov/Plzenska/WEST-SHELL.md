# Plzeňská 232/4 · set-back roof (tasks 86–88)

Look west from the Štefánikova crossing. The flat roof, long balcony and terrace rail of 23/2 now continue along 232/4 toward the glass building. The 2025 photographs suggest one height across both fronts. The game keeps a 45 cm step because each house follows its own ground level.

| Game id | OSM way | Address | Front towards Plzeňská |
| --- | --- | --- | --- |
| 35184401000471 | [28911639](https://www.openstreetmap.org/way/28911639) | 232/4 | south edge, 21.06 m, (−44.77, 13.44) to (−23.84, 15.73) |

## Evidence (task 86)

Read on 2026-12-16. No pixels are saved, traced or embedded.

| Source | What it supports |
| --- | --- |
| OSM way [28911639](https://www.openstreetmap.org/way/28911639), v8 of 2021-03-09 (© OpenStreetMap contributors, [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)) | `building=residential`, `building:levels=6`, `building:flats=15`, `source=cuzk:ruian`. No `roof:*`, `height` or `roof:levels` tag |
| IPR Praha "Budovy 3D", model 104495, updated 2009-08, from the project's open-data analysis (`analysis/building-heights-measured.csv`, outside the repository; data base © IPR Praha, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)) | **Measured**: flat-roof share 1.00, class *flat*, roof top 25.78 m over the median lidar ground on the outline (23/2: 26.16 m). The highest point can be a lift room or parapet; the model is from 2009 |
| Panoramax [65b0d3a0](https://api.panoramax.xyz/api/collections/effe544b-e339-4e13-96d3-be48a53d1ac0/items/65b0d3a0-83a4-416a-bef3-2a8ba3e14c43), Ondřej Lopatka, 2025-11-22, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Viewed at the 4000 px original, cropped in memory. Taken from the Štefánikova crossing, east of the corner, heading 268°. The north side of Plzeňská at a grazing angle: one plain warm-beige render past a downpipe at about the party wall, the same window rows on both sides of it, a long balcony band on the top full row, and a set-back top floor with a thin rail and small rooftop housings above the coping, all continuous to the glass building at the west end. No pitched roof shows anywhere along the row |
| Panoramax [5e52cbd5](https://api.panoramax.xyz/api/collections/effe544b-e339-4e13-96d3-be48a53d1ac0/items/5e52cbd5-d712-4d42-b531-15e5cfa3a0a1), same author, date and licence, one second later, heading 273° | The same: the stacked balconies of 23/2 in front, then the long top-row balcony band and the top-floor rail running on at one height along the row |

The 2020 Commons photo used for 23/2 (*Anděl in the evening.jpg*) does not show this front: the glass building hides it. Commons answered HTTP 429 during this pass, so no further Commons file was looked up. Panoramax has no frame west of the corner (search box 14.4020–14.4039 E, 50.0712–50.0722 N returned nothing), so every view of 232/4 is oblique from the east.

### Comparison with the earlier generator

| Item | Earlier generator | Evidence | Current treatment |
| --- | --- | --- | --- |
| Roof | tiled hip, eaves 16.25 m, ridge 20.0 m | flat (IPR 2009, photographed 2025) | corrected |
| Upper rows | four, period ornament, belt courses | five plain rows, set-back top floor, as 23/2 | corrected |
| Step at the party wall | coping 2.6 m below 23/2 | one coping line along the row | 0.45 m left (ground pads) |
| Render | seeded `d6d3bc` grey-beige | one render across both fronts | approximate, the 23/2 value `d3b9a2` is reused |
| Shop floor | glazing and BISTRO fascia (tasks 50–52) | not re-read here | unchanged |
| Window rhythm | seven seeded bays of 2.87 m | not countable at this angle | unchanged, **unverified** |
| Small balconies on rows 1–3 at U 4.0–5.5 and 12.7–14.2 m | seeded | none seen at this angle, which cannot rule them out | unchanged, **unverified**, a candidate for a later check |
| Height | ridge at 20.0 m | IPR top 25.78 m | street wall 19.32 m, top floor 22.21 m, about 3.6 m below the measured top |

## Shared upper shell (task 87)

Both addresses use [upper_shell.py](upper_shell.py). The shared estimates are a fifth upper row, 1.6 m setback, 2.85 m top floor, 1.06 m rail and flat roof finish `797975`. The fitted render is `d3b9a2`. Only 23/2 turns the corner onto Štefánikova. On 232/4 the setback, long balcony and terrace rail follow the Plzeňská front alone.

Both blocks have a 3.98 m shop floor and a 3.07 m pitch above it. Their ground levels are 0.901 and 0.448 m. Keeping the storeys and entrances in place leaves a 0.453 m vertical step. The two balcony slabs finish 0.47 m short of the party line on either side. At 232/4 the downpipe sits 0.19 m from that line, leaving 0.21 m between its widest bracket and the slab in plan. The closest new window edge on the front is 1.16 m from the line.

## Checks (task 88)

```sh
python3 unity/Tools/Smichov/Plzenska/check_west_shell.py          # report, prints OK
python3 -I -m unittest discover -s unity/Tools/Smichov/Plzenska -p 'test_*.py'
```

The baseline uses [west_shell.py](west_shell.py) to disable only the 232/4 shell during the checks. The production bake always fits both addresses.

- **Scope.** The four random streams, entrances, bay centres, widths, levels and entry types match the baseline. All 52 ground-floor `FacadeBays` triangles retain their exported positions, normals, texture coordinates and colours. The render changes the plinth tint. No ground-floor triangle disappears. The shortened pilasters and corner blocks add 48 triangles at the dado.
- **Geometry.** Twelve roof-tile triangles become zero. The main and set-back roofs cover their full outlines of 357.2 and 323.5 m². All six upper walls are closed. Of 93 trim pieces, 46 are closed boxes and 47 close against a wall.
- **Overlap.** The 1,252 triangles added by `upper_shell.build` have no vertex more than 2 cm inside a neighbouring footprint below its nominal top. This check excludes the original eaves and trim, and the set-back storeys above those nominal tops. Some internal coping and eaves extend behind the party wall. The two exposed strips on 232/4 are checked from the adjacent terrace and roof with both meshes in place. The exported 23/2 mesh is identical with the west shell enabled and disabled.
- **Sight lines.** Angles are in degrees above eye level. Each ridge angle uses the closest point on the old roof’s highest tile segment. The visibility checks use both meshes, require an outward surface at the probe point and reject blocked rays.

| Eye | Front in plan | Before: eaves, ridge | After: coping, rail, top | Top floor shown over the rail | Seen: top floor, rail, balcony |
| --- | --- | --- | --- | --- | --- |
| lane, GT eye at 10 m | 100 % (23°) | 38.8, 33.2 | 43.9, 45.4, 46.3 | 0.69 m | no, yes, yes |
| lane, GT eye at 15 m | 100 % (32°) | 44.9, 36.7 | 50.0, 51.4, 51.7 | 0.26 m | no, yes, yes |
| lane, GT eye at 20 m | 100 % (46°) | 49.4, 39.4 | 54.5, 55.8, 55.4 | 0 | no, yes, yes |
| lane, GT eye at 30 m | 100 % (75°) | 50.7, 42.2 | 55.7, 57.0, 56.3 | 0 | no, yes, yes |
| Plzeňská zebra, south kerb | 100 % (20°) | 24.9, 23.7 | 29.1, 30.4, 31.8 | 1.12 m | yes, yes, yes |
| tram stop U1040Z1 (Anděl) | 100 % (33°) | 30.5, 28.0 | 35.3, 36.7, 37.7 | 0.72 m | yes, yes, yes |

From the lane the rail hides the middle of the set-back wall. The zebra and tram stop offer clearer views above the rail. These are geometric checks. Native Unity playback remains unverified.

## Still guessed

The setback, top-floor wall height, rail heights and roof finish are the 23/2 estimates. The party-wall position in the photographs is inferred from a downpipe. The window count on 232/4 and the small seeded balconies were not verifiable from the east. The render colour is shared with 23/2, not measured.
