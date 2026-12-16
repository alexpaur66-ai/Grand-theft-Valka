# Plzeňská 232/4 · roof trial (tasks 86–88)

From the Štefánikova crossing, look west along the north side of Plzeňská. In the game 23/2 ends at a flat roof with a set-back top floor, and next door 232/4 drops 2.6 m to period eaves under a red tiled hip roof. Open photographs from 2025 show no such step: the coping, the long top-row balcony and the terrace rail of the set-back floor run on along 232/4, at one height, to the glass building at the west end of the row. `west_shell.py` is a reversible trial that lends the 23/2 upper shell to 232/4. It is not imported by the bake.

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

### What is first-order wrong, and what is not

| Item | Game on main | Evidence | Status |
| --- | --- | --- | --- |
| Roof | tiled hip, eaves 16.25 m, ridge 20.0 m | flat (IPR 2009, photographed 2025) | **wrong**, corrected in the trial |
| Upper rows | four, period ornament, belt courses | five plain rows, set-back top floor, as 23/2 | **wrong**, corrected in the trial |
| Step at the party wall | coping 2.6 m below 23/2 | one coping line along the row | **wrong**, 0.45 m left (ground pads) |
| Render | seeded `d6d3bc` grey-beige | one render across both fronts | approximate, the 23/2 value `d3b9a2` is reused |
| Shop floor | glazing, BISTRO fascia, dining rooms (tasks 50–52) | not re-read here | unchanged |
| Window rhythm | seven seeded bays of 2.87 m | not countable at this angle | unchanged, **unverified** |
| Small balconies on rows 1–3 at U 4.0–5.5 and 12.7–14.2 m | seeded | none seen at this angle, which cannot rule them out | unchanged, **unverified**, a candidate for a later check |
| Height | street wall 19.32 m, top floor 22.21 m | IPR top 25.78 m | kept inside the 23/2 envelope; 3.6 m below the measured top |

## Trial (task 87)

`west_shell.py` adds no file to the bake and edits no shared generator. Inside `west_shell.trial()`:

- `upper_shell.fit()` accepts 232/4 with the same estimates as 23/2 (five upper rows, 1.6 m setback, 2.85 m top floor, 1.06 m rails, flat roof `797975`) and sets the render to `d3b9a2` after every seeded draw.
- `upper_shell.build()` sends 232/4 to `west_shell.build()`, which sets the top floor back from the Plzeňská front only. `buildings.py` names the wall after the front `turn` whenever a shell is fitted; on 232/4 that wall is the party wall with 23/2, so it gets no rail, balcony or setback, and the top floor stays flush with it.

The storey pitches of the two blocks are equal (3.98 m shop floor, 3.07 m above), so with the trial the only step at the party wall is the 0.45 m difference between their ground pads (0.90 m and 0.45 m in the generator). Closing it would move every level of one block and is not done.

To adopt it, the integrator applies the same three patches in `buildings.py` (or wraps the bake in `trial()`) and rebakes `Houses.bytes`. The lightmap and reflection probes would need the same rebake as for 23/2.

## Checks (task 88)

```sh
python3 unity/Tools/Smichov/Plzenska/check_west_shell.py          # report, prints OK
python3 -I -m unittest discover -s unity/Tools/Smichov/Plzenska -p 'test_*.py'
```

Result at `7efb3a4`:

- **Scope.** Seeded streams, the entrance count, every bay with its centre, width, ground and entry (the thresholds the paths use), all storey levels, the shop rooms, glass and prints are identical. No shop-floor triangle is removed; 48 are added where the quoins and pilasters stop at the dado, as on 23/2.
- **Geometry.** Roof tiles 12 → 0. Main roof 357.2 m² covers the 357.2 m² outline. Top floor 323.5 m², roof 323.5 m², inside the outline, 1.6 m behind the front, all 6 walls closed. One long fifth-row balcony.
- **Heights.** Before: eaves 16.25, ridge 20.0 m. After: street wall 19.32, rail 20.38, top 22.21 m above its ground; the street wall stays inside the 20 m envelope and everything below the measured 25.78 m. Coping step at the party wall −2.62 → +0.45 m.
- **Overlap.** 1,252 trial triangles, none inside a neighbour's outline below its top. 23/2 bakes identically with and without the trial.
- **Sight lines** (degrees above the eye; "seen" is a ray test against both baked blocks):

| Eye | Front in plan | Before: eaves, ridge | After: coping, rail, top | Top floor shown over the rail | Seen: top floor, rail, balcony |
| --- | --- | --- | --- | --- | --- |
| lane, GT eye at 10 m | 100 % (23°) | 38.8, 40.7 | 43.9, 45.4, 46.3 | 0.69 m | no, yes, yes |
| lane, GT eye at 20 m | 100 % (46°) | 49.4, 48.1 | 54.5, 55.8, 55.4 | 0 | no, yes, yes |
| lane, GT eye at 30 m | 100 % (75°) | 50.7, 48.6 | 55.7, 57.0, 56.3 | 0 | no, yes, yes |
| Plzeňská zebra, south kerb | 100 % (20°) | 24.9, 27.6 | 29.1, 30.4, 31.8 | 1.12 m | yes, yes, yes |
| tram stop U1040Z1 (Anděl) | 100 % (33°) | 30.5, 32.3 | 35.3, 36.7, 37.7 | 0.72 m | yes, yes, yes |

  From the lane under the block the top floor hides behind the rail, as on 23/2; it reads from the zebra and the tram stop. The full report has six eyes (`--json`).

Not run: a render or a Unity check. `buildings.py --check --mesh-only` still matches `Houses.bytes`, because the trial is not imported.

## Still guessed

The setback, top-floor wall height, rail heights and roof finish are the 23/2 estimates. The party-wall position in the photographs is inferred from a downpipe. The window count on 232/4 and the small seeded balconies were not verifiable from the east. The render colour is shared with 23/2, not measured.
