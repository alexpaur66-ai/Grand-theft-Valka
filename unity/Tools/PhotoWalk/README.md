# Photo walks

Twelve photographic views you can reach on foot in Anděl, Ženské domovy, Na Knížecí, Na Konvářce and Pod Děvínem. Use **M**, **Tab** and **/** to search for `photo` or `foto`. The pin is where you can stand. Park clear of tracks and traffic, leave the car and follow the last metres on foot. The camera prompt appears within 1–3 m of the intended view. See the [four uphill stops](HillStops/README.md) for their locations and walks from Pod Děvínem.

Press **U**. Aim by hand or use **F** to frame the subject from your actual eye position. Adjust the lens and roll if you wish. The light is a suggestion. Cycle **Y** before entering photo mode to match it, or make your own version in rain. Time stops while composing.

Press **Space** to save a PNG in the [desktop player](../Photo/README.md). A view counts once when a save succeeds from the marked area with the subject framed. The camera checks the aim and focal length. The atlas marks each collected view as **Saved**. The PNG stays in the local screenshots folder. The collection uses one bit per mark in Unity's local preferences and keeps progress from the eight-stop guide.

[Compare the two Anděl framings](Andel-photo-refit.jpg). The glass prow is visible from the opposite pavement and the bakery doors from the same side of Plzeňská. The offline Vulkan views use the current metal profiles. Buildings are fixed. Passing traffic may briefly cross the frame in the game. Existing photo IDs and album positions stay the same.

## Reproduce the survey

```sh
python3 -I unity/Tools/PhotoWalk/photowalk.py            # rewrite views.csv and summary.json (about 2.5 min)
python3 -I unity/Tools/PhotoWalk/photowalk.py --check    # fail if either is stale
python3 -I unity/Tools/PhotoWalk/bake_guide.py           # write the small in-game CSV
python3 -I unity/Tools/PhotoWalk/bake_guide.py --check   # compare that CSV to the survey
python3 -I -B -m unittest discover -s unity/Tools/PhotoWalk   # check framing, map data and area sampling
dotnet run -c Release --project unity/Checks/PhotoWalk         # reach with WalkModel, about 15 s
dotnet run -c Release --project unity/Checks/PhotoWalk -- --write   # rewrite reach.csv
```

The visibility surveys need Python 3 and NumPy. The game export only needs Python 3 and joins this survey with [the uphill guide](HillStops/guide.csv). All geometry comes from the repository. Keep the indices in `bake_guide.py` and the uphill guide stable for existing photo collections. Run the [Photo](../../Checks/Photo/Postcards.cs) and [DistrictMap](../../Checks/DistrictMap/Program.cs) checks for the camera, progress and map integration.

## The original eight views

[Open the original eight-camera contact sheet](../../../docs/unity/Smichov-photo-walk.jpg). It pairs the same places in different light and shows the two long-lens compositions from Na Konvářce. The table below includes the two refitted Anděl views. Rendered offline in Vulkan at the surveyed positions. Map © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0. Adapted local terrain © ČÚZK, 2026, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Distant terrain uses NASA/NGA SRTM.

| id | Light | Landmark | Eye X, Y, Z | Aim X, Y, Z | Yaw ° | Pitch ° | VFOV ° | Lens mm | Radius m | Tolerance ° | Visible | Light offset ° |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| andel-golden-corner | afternoon | Zlatý Anděl | −50.0, 2.746, 4.0 | −20.93, 12.656, −19.933 | 129.46 | −14.74 | 46.02 | 28.3 | 1.5 | 4.25 | 0.352 | 105.5 |
| andel-shopfronts-dusk | blue hour | Zlatý Anděl | −5.3, 1.837, −10.2 | −6.709, 2.066, −17.268 | 191.27 | −1.82 | 48.21 | 26.8 | 1.0 | 4.41 | 0.652 | 77.7 |
| domovy-letters-dusk | blue hour | Ženské domovy | −77.5, 7.8, −364.0 | −76.655, 8.038, −373.774 | 175.06 | −1.39 | 34.0 | 39.2 | 2.0 | 3.26 | 0.734 | 93.9 |
| domovy-court-wing | afternoon | Ženské domovy | −71.0, 7.976, −345.0 | −57.114, 16.353, −353.939 | 122.77 | −26.9 | 67.38 | 18.0 | 2.0 | 3.96 | 0.926 | 112.2 |
| knizeci-red-canopies | afternoon | Na Knížecí bus station | 50.5, 2.98, −406.0 | 46.666, 5.967, −365.659 | 354.57 | −4.22 | 41.24 | 31.9 | 1.0 | 5.63 | 0.102 | 119.6 |
| knizeci-bay-lights-night | moonlight | Na Knížecí bus station | 62.0, 3.441, −331.0 | 53.166, 5.827, −366.294 | 194.05 | −3.75 | 34.76 | 38.3 | 1.5 | 5.1 | 0.414 | 136.1 |
| konvarce-vysehrad | afternoon | Vyšehrad basilica | 31.697, 54.235, −2104.482 | 982.335, 82.35, −842.76 | 37.0 | −1.02 | 10.16 | 135.0 | 1.0 | 4.71 | 1.0 | 162.0 |
| konvarce-pankrac-dusk | blue hour | City Tower, Pankrác | 34.2, 54.157, −2108.19 | 2315.0, 155.05, −2405.5 | 97.43 | −2.51 | 10.16 | 135.0 | 3.0 | 4.4 | 1.0 | 171.6 |

The briefs, details, surfaces and lit fractions are in the CSV. [reach.csv](reach.csv) lists, for each view, the parked GT pose, the walk from its door and where the game's walker settled.

At Anděl, use the opposite pavement to frame the full glass prow over the shopfronts in afternoon light. For the blue-hour entrance view, stand on the bakery side of Plzeňská and aim toward the aluminium door, painted steel kick plates and lit soffit. Both marks sample the packed shop metal profiles and retain their album slots.

## Conventions

- Metres, +X east, +Y up, +Z north, the same as `Route.csv`.
- `yaw_deg` is a compass bearing clockwise from north. `pitch_deg` is Unity's Euler X, so **positive looks down** and the views above, all negative, look up. Set the on-foot camera with `Quaternion.Euler(pitch_deg, yaw_deg, 0)`, as `PragueGame.Follow` already does with the walker's `Pitch` and `Yaw`. Every pitch is within the walker's ±82°.
- `eye_y` is the baked ground (`Ground.bytes`, with `WalkSteps.csv` treads) plus `WalkModel.EyeHeight` 1.65 m. `ground_y` and `surface` are what `DistrictGround.Sample` returns there.
- `vfov_deg` is vertical at 16:9. `focal_mm` is the `PhotoCamera` lens that gives it on its 24 mm sensor height, clamped to 18–135 mm. Without photo mode the on-foot camera is fixed at 67°.
- `position_radius_m`: from every walkable point on that ring around the eye (eight directions), aimed at the same target with the same lens, the landmark keeps at least 80 % of its visible share and stays wholly in frame. `angular_tolerance_deg`: the aim may be off by this much in any direction with every visible sample still inside the frame.
- `light_offset_deg` is the horizontal angle between the view and the light preset's sun or moon: 0 shoots into it, 180 has it behind the camera. `lit_fraction` is the share of visible landmark faces turned toward it. The presets are the directional light rotations in `PragueGame.cs` (afternoon) and `PragueAtmosphere.cs` (blue hour, moonlight). `lamp_samples` counts visible samples on lamp batches.

## Method

1. **World.** The static packs that `PragueGame.cs` loads into the street, in the same order, and the walker's `Ground.bytes`. The tests compare the catalog with the runtime order.
2. **Landmark.** Each view names batches of one public landmark and a box around the part to photograph. A seeded draw places one ray in each of 256 equal intervals of the cumulative triangle area. A large face can receive many rays even if there are fewer than 256 faces. Inside each chosen face the point is uniform by area. The search uses 64 intervals per candidate. A point counts only from the side its pack normal faces. The two hill views use the skyline layer's mapped positions from [Horizon](../Architecture/Horizon/VYSEHRAD.md): the two spire axes from 72 to 92 m and the upper half of City Tower.
3. **Search.** For four views, compare eyes on a 1 m grid within 6–12 m of the starting point. Four compositions keep a fixed eye after visual inspection. The two Anděl views frame the glass prow and the bakery entrance from their respective pavements. At Ženské domovy the entire name should clear the lamp. At Na Knížecí the bus and red roof should both be visible. Fixed marks pass the same geometry and framing tests. A candidate must stand on pavement, grass or gravel at least 0.75 m from any asphalt or setts, inside the district edge, clear of the baked contact boxes, and on ground flat enough for `WalkModel.Footing`. The landmark's visible part must fit the widest lens with 2° to spare. The best candidate sees the largest share of the landmark, with half a point off for each ray that only passes leaf cards.
4. **Occlusion.** Straight rays from the eye to each point against every triangle in their cone. Leaf cards are alpha-cut, so a ray crossing only leaves counts as visible but is reported in `leaf_fraction`. Skyline rays stop at the 780 m far clip, beyond which the sky shader draws the layer.
5. **Framing.** Aim at the mean of the visible points. The lens makes the visible extent fill 80 % of the binding side.
6. **Reach.** [Checks/PhotoWalk](../../Checks/PhotoWalk/Program.cs) parks a GT on baked asphalt clear of every contact box within 45 m, gets out with `WalkModel.TryExit`, plans a path on a 0.25 m grid with the walker's own step, slope, edge and clearance rules, then drives the real `WalkModel` along it at 60 Hz. It also checks the eye height after the walker settles, the surface, that `System.Numerics` yaw-pitch-roll (the same ZXY order as Unity) points at the target within 0.015°, and that the lens matches the FOV.

## Evidence on framing

- **Matches an independent finding.** [VYSEHRAD.md](../Architecture/Horizon/VYSEHRAD.md) says the garage hides both spires from (34.2, 54.157, −2108.19) and both clear it about four metres along at (32.697, 54.129, −2104.482). The ray test agrees at both eyes: a `Distance` building 12.3 m away blocks every spire ray from the first, and none is blocked from the second. The chosen eye is 1 m west of the second, on the verge, because the pavement there is within 0.75 m of the road. Its radius is only 1 m.
- **Entrance sight line.** The [Ženské domovy entrance view](../Smichov/Domovy/views.py) stands at (−77.5, −363.5) facing 190°. The final mark is half a metre farther south. Aiming at 175.06° puts the lit doors below the raised name.
- **Afternoon sun.** The sun is low in the south-west. The view across the court faces the east wing to keep the sun behind the photographer. All four afternoon views point more than 90° away from the sun.
- **Preview.** We compared the eight marks in offline Vulkan renders at a 16:9 aspect ratio using the game geometry, shaders and lighting presets. The Windows player still needs a visual check, especially with a taller window or residents in front of the lens.

## Limits

- The ray test is geometry only. It leaves out the furnished flats that `FlatView` adds, the crowd, moving traffic, the tram and the player's own GT. It ignores transparency except leaf cards, lighting and fog. Shop glass counts as opaque, as the game draws it.
- The skyline targets are tested against meshes only. Whether the sky shader's own radar ridge hides them is taken from [RIDGE.md](../Architecture/Horizon/RIDGE.md). The spires span about 1.4°, so even the longest lens leaves them small.
- "Visible" is the share of all 256 points. A building's back and roof can never be seen, so 0.2–0.8 is a good view of a large landmark.
- The parked GT positions in reach.csv are clear baked asphalt. The check does not drive the car there.
- Briefs and details describe the game's geometry. They do not claim anything about the real buildings beyond what their source notes say.
- CI checks the production guide, progress and search for all twelve marks, and replays the original eight walks. The [uphill replay](HillStops/README.md#method) checks the four additional approaches from the kerb bay. Re-run the visibility surveys locally when geometry or lighting changes.

## Sources

Landmark names come from the repository's own records: [Zlatý Anděl](../Architecture/References/andel-bays.md), [Ženské domovy](../Smichov/Domovy/README.md) (OSM way 30625501), [Na Knížecí](../Smichov/Terminal/README.md), [Vyšehrad](../Architecture/Horizon/VYSEHRAD.md) and [City Tower](../Architecture/Horizon/TOWERS.md). Geography © OpenStreetMap contributors, ODbL 1.0. No new external data was used.
