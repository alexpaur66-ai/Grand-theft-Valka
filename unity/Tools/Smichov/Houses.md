# Smíchov houses and shopfronts

At Anděl, look west from the tram stop for the Czech shop signs, hanging blades and striped shades. On Radlická the main façades have projecting stonework, iron balconies, flower boxes, cornices and dormers. The climb towards Pod Děvínem has smaller homes, detached garages, short driveways and pitched roofs.

## Geography and art

The [building outlines and heights](data/SURROUNDINGS.md) come from **© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)** via [Protomaps](https://protomaps.com/), under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Keep attribution and access to the derived data with distributed builds. The [ground model](data/ELEVATION.md) combines a smoothed radar surface and the rise of the [road](data/SOURCES.md).

Of 633 source footprints, 631 are in `Houses.bytes`. Two footprints and their upper sections belong to [Zlatý Anděl](../Architecture/plates.py). The house mesh retains all seven courtyard openings and uses 12 mapped building parts that rise above the main roof. Each is a total height above its base. Their heights are never added together.

The source gives a height for 430 of the 631 houses. Some values may have been estimated from floor counts during tile production. The other 201 use estimates based on footprint area and use along the route. Ground varies across a footprint. The generator samples each perimeter every 2.5 m or closer, extends the walls down past the lowest sample and places the roof relative to the median. On 26 steep sites the base was raised enough for the roof to clear the uphill edge. This grading is an approximation.

Shop types, colours, window layouts, roofs, driveways and gardens are illustrative unless independently recorded in the [façade survey](../Survey/facades.json). The [survey notes](../Survey/NOTES.md) identify 25 of the 104 targets with a cited roof shape. No surveyed façade colour, bay count or storey count is asserted. The [garage survey](../Survey/GARAGES.md) identifies 33 buildings previously classified by estimated size and height alone. These buildings now have 46 closed garage doors. Door count, paint and placement are artistic choices. Other buildings still use the heuristic. The decorative doors preserve the existing paths and collision boxes. Four approaches remain pedestrian width. Generic shop signs imply no particular business at a real address. The artwork contains no copied photograph or proprietary shop logo. The lettering is rendered from the project's [Barlow Condensed](https://github.com/jpt/barlow) 700 font under the SIL Open Font License 1.1.

## Reading the climb

[Compare the two outbuildings on Na Konvářce](../../../docs/unity/Na-Konvarce-sills.jpg). On the upper bank, [way 1375645462](https://www.openstreetmap.org/way/1375645462) supplies a generic building footprint. The original size rule drew two garage doors behind a wall with no drive. A plaster wall with two vents now faces the lawn. On the other side, [way 166807513](https://www.openstreetmap.org/way/166807513) is tagged as a garage. The two closed shutters sit above sloping sills fitted to the game terrain. The short wear marks on the grass are an estimate. The mapped service line ends over 12 m away. The verge still behaves as grass.

The [December 2026 way snapshot](../Survey/Evidence/README.md) adds map tags to the same 104 hillside targets. The [OSM records](../Survey/Evidence/building-evidence.csv) and derived spatial data are © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under ODbL 1.0. [Massing estimates](massing.py) stay separate from the [street-front survey](survey.py). A mapped level can be partly hidden on the uphill side or exposed above a basement downhill.

- All 60 tagged `building:levels` values fit the tile formula of three metres per level plus two. The tile height therefore gives little independent support for the count. The generator uses 48 values to set window rows below the eaves. It keeps the previous estimates for the [12 doubtful entries](../Survey/NOTES.md#doubtful-cadastral-levels) that report one level with at least three flats.
- The 25 previously cited roof tags agree with the new table. At about 2,332 m on the right, the fifth row sits below a mansard with two pitches. The new pyramidal forms at about 2,448, 3,063 and 3,179 m each meet at one point. Around 2,926–2,972 m, look right for a single window row below the parapets.
- Five ways have `roof:levels=1` and two have `roof:levels=2`. The latter use a second line of glazing flush with the roof above the dormers. Both explicit zeros keep their pitches free of attic windows. Missing tags leave attic use unknown. The dormers on the mansard, roof pitches, ridge heights and glazing are artistic choices. The generator allows at least 3.25 m of rise for one mapped roof level and 5.60 m for two. No storey count or dimension here has been verified from the street.
- Ways 50215492 and 50215485 were deleted after the tile snapshot. Until the outlines and collision layer can be refreshed together, their old scenery stays in place and receives no current tags.

The revision changes the geometry of 20 buildings, including 11 changes to window row counts. It keeps the same footprint boundaries, base and gutter heights, door and threshold positions, paths and garden openings. Window and door finishes can vary where the row count changed. Existing mapped upper sections and direct façade observations retain priority. Rebuild the [static reflections](../Editor/Reflections.md) when changing the skyline.

## Runtime assets

| Resource in `Assets/PragueDrive/Resources/Smichov` | Purpose |
| --- | --- |
| `Houses.bytes` | Static PD01 pack with 608,095 triangles across 120 geographical and material batches. The renderer reuses six materials. |
| `FacadeBays.png` | 4096 × 4096 sRGB atlas of 128 window, glazed shop, sign, ornamental panel, garage, doorway and office variants. Eight pixels of padding surround each bay. |
| `FacadeLime.png` | 1024 × 1024 repeating lime render with fine pores and rain streaks. Per-vertex colour adds plaster, trim and foundation tones. |
| `RoofTile.jpg` | 1024 × 1024 repeating clay pantiles tinted per roof plane. |

The [Ženské domovy layer](Domovy/README.md) supplies the residential window openings on the H block. Rebuild it after Houses and the final ground pass. The base mesh retains the doors, plinth and roof.

The bespoke upper floors of 23/2 add two long balconies, 16 fifth-row windows and 11 attic windows. The [Smíchov synagogue](../Architecture/PlzenskaLandmark/README.md) has narrow arched windows and a grey-rendered hall with a stepped parapet.

The Anděl art keys in `buildings.py` give three buildings individual treatments. Shallow segmental arches include separate stone blocks, returns, fanlights and timber glazing bars. Nearer façades have sculpted stone sills, brackets, cornices and short contact shadows. The generator uses a separate decoration seed so that this treatment cannot move doors or their paths.

At Anděl, four detailed display cases open onto the pavement behind fixed glass. From the starting crossing, look north at Plzeňská 23/2 and 232/4 for food service behind flat graphite glazing, with **RESTAURACE** and **BISTRO** fascias and three rooms 2.4 m deep. They contain a window bar, a counter with illustrated menus and two dining tables. OSM maps only fast food and a restaurant there. The [Plzeňská note](Plzenska/README.md) gives the sources and which details are estimated. The glazing at 23/2 turns into Štefánikova. Four furnished bays and two fabric shades lie behind it. The [upper floors](Plzenska/README.md#upper-shell-of-232-tasks-6567) have three short balconies on Plzeňská, a long balcony along each street, a set-back top floor and a flat roof.

From the north end of the Anděl crossing, walk about 29 m north to the charcoal **Fotografie** sign past 23/2. The existing fictional shop on the south-facing edge of OSM way 28911641 now displays both model cameras and five hanging prints in one 84 cm deep case, beside the existing door. The display designs, furniture, lighting and prices are fictional. The prints reuse the game's [Prague print illustrations](../Architecture/README.md) in `Architecture/Prints.jpg`.

The cases share three batches for glass, prints and illuminated details. The generator bakes the lighting on the back panels into vertex colours. Each window has a separate transparent pane with opacity 61/255. The displays use the existing window layout, thresholds and wall collision. The shops remain closed scenery. To check the glass, step sideways past a hanging picture in the afternoon and again at blue hour. It should move against its backing as the reflected street moves across the glass.

Timber panels, brass pulls and glazing seals add close detail to doors. Window treatments combine woven linen, blinds and reflected garden colours. They share a tile set across the district. The patterns are illustrative. The building mesh and opening locations are independent of these finishes.

![Residential panes before and after the interior artwork](../../../docs/unity/Hillside-windows.jpg)

The right column shows the revised panes. From top to bottom the crops are at about 2,359 m, 2,705 m and 2,817 m. The middle pair shows a room behind shutters at blue hour. All six are matched offscreen Vulkan renders.

The sixteen residential window tiles suggest shallow rooms with varied curtains, blinds, books, plants and a table lamp. Each frame style has four variations, so rooms may repeat. Only the colours behind the glass change. These illustrations do not depict actual homes or their occupants. The reflection mask, opening sizes and collision boxes are unchanged.

On Pod Děvínem around 2,690 m, look left for paired steel leaves with stiffeners, vents and worn enamel. At 2,760 m on the right, a green rolling shutter sits beside a glazed sectional door and a pressed steel door. The eight door designs repeat across the district. Their colours and details are illustrative. The garage panes use the existing reflection mask and stay unlit at blue hour.

![Four views of the earlier workshop doors on the left and their revised surfaces on the right](../../../docs/unity/Pod-Devinem-doors.jpg)

The matched offscreen Vulkan views compare the earlier doors on the left with the revised ones on the right. The same materials and geometry now carry eight updated garage tiles. Twelve glass panes in three designs catch reflections. The remaining 120 tiles are unchanged. The opening sizes, collision boundaries and ground contacts are the same.

The solid `FacadeBays` material uses alpha 38 for glazing and 255 for opaque frames, stock signs and masonry. Leave the alpha channel intact without transparency processing. The shader adds angle-dependent reflections to panes over an illustrated interior. Interiors are closed. The separate street bake supplies collision on the mapped wall lines. Sills, projecting signs, shutters and ornamental trim have no additional colliders.

[Compare the same windows and doors in daylight and at dusk](../../../docs/unity/Hillside-details.jpg). The left images use the earlier finishes. The right images show the new atlas. These are external Vulkan views of the same geometry, before refreshing the static reflection atlas.

## Rebuild

Run from the repository root with Python 3.12 in a virtual environment. The full texture pass uses Barlow Condensed from the root lockfile. Runtime play only needs the baked resources.

```sh
npm ci
python3 -m pip install numpy==2.3.5 shapely==2.2.0 Pillow==13.0.0 fonttools==4.61.1
python3 unity/Tools/Smichov/survey.py --require-data
python3 unity/Tools/Smichov/buildings.py
python3 unity/Tools/Smichov/buildings.py --check
python3 unity/Tools/Smichov/check_showcases.py
python3 -I -m unittest discover -s unity/Tools/Smichov/Plzenska -p 'test_*.py'
python3 unity/Tools/Smichov/Plzenska/stefanikova.py
python3 unity/Tools/Smichov/Plzenska/check_upper_shell.py
python3 unity/Tools/Smichov/check_garages.py
python3 unity/Tools/Survey/Evidence/test_building_evidence.py
python3 unity/Tools/Smichov/check_massing.py
python3 unity/Tools/Smichov/check_model_heights.py
python3 unity/Tools/Architecture/distance_art.py
```

`--check` rebuilds in a temporary directory and compares each selected output byte for byte with the installed resources. Use the same platform and dependencies to reproduce encoded image bytes. For layout work, `--mesh-only` skips the texture and font tools and also works with `--check`. The generator checks footprint validity, roof area including holes, winding after float32 conversion and numeric mesh integrity.

The final command repaints `Architecture/DistanceWalls.jpg` from the updated bay and plaster textures. Keep the bay atlas and house mesh together whenever the tile layout changes.

The [survey validator](survey.py) returns optional fields by source ID. `wall` and `roof` tint the mesh, `height_m` overrides the supplied height, and `floors` controls the opening rows. A minimum of 2.35 m per storey limits impossible combinations. `roof_shape` selects flat, hip or gable where mapped upper sections allow it. `bays` applies to the principal street-facing wall if each bay fits at 1.35 m or wider. Confirm the result visually, especially on narrow or heavily segmented façades.

## Measured roof tops

[data/model-heights.csv](data/model-heights.csv) sets the roof top of listed houses from the public 3D building model, measured above the lidar ground by [HillHeights/route_tops.py](../HillHeights/route_tops.py). Batch 1 sets the top only, on 24 route-facing houses on Plzeňská and Radlická (chain 0 to 965 m) and 17 hill houses. Batch 2 sets the top and the measured eave on 31 more (1 on Radlická, 30 on the hill): the gutter goes to the measured eave, the roof runs from there to the top, and the storeys up to the eave follow the storey rule instead of a mapped `building:levels` count. Batch 3 does the same for 11 houses on Pod Závěrkou and Na Konvářce that the house survey of 2026-12-19 found 3 m or more too low, measured by [HillHeights/street_tops.py](../HillHeights/street_tops.py). The tile height still picks the style, colours, pad, ground storey, door pitch and every random draw. `retop()` then moves the gutter and roof by the change in height, keeps the roof rise and refills the upper storeys by the storey rule (3.42 m for period houses, else 3.14 m). It refuses a row with a drawn front or mapped parts, a storey outside 2.35 to 4.3 m, or a top that would need a pad change. A surveyed `height_m` in `facades.json` still wins. Feature thresholds that pick shops, louvres and screens read the tile height (`layout_height`), so doors and bays stay where they were.

[data/model-roofs.csv](data/model-roofs.csv) sets a plain hip, gable or flat roof on 10 houses of those two streets where the leaf-off aerial photo of March 2025 (IPR Praha, CC BY) shows one that differs from the generated roof. It replaces a mapped `roof:shape` hint and the random hip-or-gable pick; a surveyed `roof_shape` in `facades.json` still wins. The random draw still runs, so every later draw stays the same. Complex roofs (cross hips, mansard breaks, roof decks) are not listed because the generator has no such shape.

[check_model_heights.py](check_model_heights.py) bakes each listed house alone. The roof top must lie within 0.1 m of the measured top above the pad, and the style, colours, pad, door pitch and entrances must match the house built without the import. With no data file the generator rebuilds today's `Houses.bytes`. A row is a lead from two overlapping maps, not a verified house. Rows that would change the roof shape (flat against pitched), need a storey count outside 2.35 to 4.3 m, sit lower than today, or block a mapped door are not imported, nor is the held roof-check pick `35184422304309` ([ROOF-CHECK.md](../HillHeights/ROOF-CHECK.md)). Hill heights are measured above lidar ground but stand on the game ground, which on the hill still follows the older terrain. `check_massing.py`, `HillHeights/picks.py` and `roof_check.py` compare the tile-height houses without the import; `check_massing.py` also leaves out the aerial roof shapes. `check_model_heights.py` checks that each aerial roof shape reaches the house.

[Surface generation](surfaces.py) calls `entrance_paths(road)` to align short paths with the same door layout. The first bake produced 189 walkways and drives from the 1.12 km mark onwards. Each runs straight to the first road edge, skips intervening buildings and is merged into the sidewalk layer for rendering and tyre contact. Rebuild street surfaces, foliage and fixtures after changing entrances, bay counts, footprints or terrain.

Inspect a near shop window, a courtyard from above, the sloping garages and the final bends in Unity. The separate WebGL pack inspection checks orientation, colour, atlas registration and overall proportions. It does not measure native Unity performance, material fidelity or controller feel.
