# Hill photo stops

Four extra photo compositions on the hill ([tasks 236–238](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7793044941)): a street silhouette, a close detail and a garden on Na Konvářce and Pod Děvínem, plus an overlook. Every stop is reached on foot from the game's legal `pod-devinem-kerb` parking place. This folder is a proposal only. It does not edit [PhotoWalk/views.csv](../views.csv), `Resources/Smichov/PhotoStops.csv` or any game code.

```sh
python3 -I unity/Tools/PhotoWalk/HillStops/hillstops.py            # rewrite views.csv, guide.csv, summary.json (about 4 min)
python3 -I unity/Tools/PhotoWalk/HillStops/hillstops.py --check    # fail if any is stale
python3 -I -B -m unittest discover -s unity/Tools/PhotoWalk/HillStops
dotnet run -c Release --project unity/Tools/PhotoWalk/HillStops/Reach            # walk check, about 8 s
dotnet run -c Release --project unity/Tools/PhotoWalk/HillStops/Reach -- --write # rewrite reach.csv
```

## The stops

| index | id | Title | Light | Eye X, Y, Z | Aim X, Y, Z | Yaw ° | Pitch ° | Lens mm | Radius m | Tolerance ° | Visible | Walk from parking |
| ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 8 | konvarce-house-row | Na Konvářce houses | blue hour | −43.0, 43.016, −1865.0 | −73.885, 59.63, −1903.387 | 218.82 | −18.63 | 21.1 | 2.0 | 6.35 | 0.242 | 125.8 m |
| 9 | konvarce-stone-wall | Konvářce stone wall | afternoon | 23.0, 35.539, −1879.0 | 34.177, 33.441, −1874.666 | 68.81 | 9.93 | 135.0 | 3.0 | 2.7 | 0.254 | 181.6 m |
| 10 | devinem-garden | Pod Děvínem garden | afternoon | −132.0, 66.184, −1946.0 | −113.704, 63.912, −1942.291 | 78.54 | 6.94 | 31.3 | 1.5 | 5.68 | 0.301 | 7.8 m |
| 11 | devinem-hotel-towers | Hill overlook | blue hour | −94.0, 62.708, −1941.0 | 2020.0, 109.65, −1027.0 | 66.62 | −1.17 | 135.0 | 3.0 | 4.72 | 1.0 | 43.8 m |

- **Street silhouette.** The house fronts of the `Smichov/Houses` tiles above the climb (box x −95…−40, z −1945…−1870), seen from the verge below. Blue hour because in the afternoon preset this view looks 16° from the sun. In blue hour it is 50°.
- **Close detail.** The `Konvarce:Konvářce stone frontage` batch, 12 m away at the longest lens. Positive pitch looks down.
- **Hill garden.** Part of `Gardens:Pod Děvínem garden 26`, a few steps from the parking place. The full plot does not fit even the 18 mm lens, so the target box is a 12 × 12 m part of it.
- **Overlook.** Grand Hotel Prague Towers on the skyline layer, centre (2020, −1027) from [TOWERS.md](../../Architecture/Horizon/TOWERS.md), sample heights 95–124.3 m. The eye is a fixed mark (`radius=0` in the search). The search's first pick, near the route at (−198, −1874), saw the towers through a gap that closed within 0.5–1 m. A separate scan of five areas kept eyes where every walkable point 1 and 2 m away also sees all six points. (−94, −1941) was among the clear ones, and the survey gives it a 3 m radius.

`guide.csv` uses the exact `PhotoStops.csv` header and the checks in `PhotoWalk.Stop`: title ≤ 24 characters, radius 0.5–3 m, lens 18–135 mm and tolerance 0–30°.

## Method

`hillstops.py` passes its own `VIEWS` list to the unchanged `photowalk.build`. This uses the same 17 packs, walkable-eye rules (pavement, grass or gravel 0.75 m from any carriageway, `WalkModel.Footing` flatness), 256 stratified target rays against every mesh triangle, leaf-card accounting, 80 % framing fill, the position-radius ring and the light offsets. See [the PhotoWalk README](../README.md#method). Rays to skyline targets stop at the 780 m far clip, as before.

`Reach/` parks a GT exactly in a `ParkingPlaces.All` rectangle at its centre and yaw, as a completed park. It checks that the rectangle overlaps no baked obstacle, gets out with `WalkModel.TryExit`, plans on a 0.25 m grid with the walker's step, slope, edge and clearance rules, and drives the real `WalkModel` at 60 Hz to the eye. It checks the settled eye height, the surface, the yaw and pitch against the target (within 0.015°) and the lens. The footing, planner and follower are copied unchanged from [Checks/PhotoWalk](../../../Checks/PhotoWalk/Program.cs). Only the walk limit differs: 450 m instead of 160 m. `test_hillstops.py` fails if the copy drifts. All four walks start from `pod-devinem-kerb`. Whether real parking is allowed at that kerb is unknown (see [ParkingPlaces](../../../Checks/ParkingPlaces/README.md)).

## Integration hooks (not applied)

1. Append the four `guide.csv` rows to `Resources/Smichov/PhotoStops.csv` after index 7. Keep indices 0–7 and their titles, so saved bits keep their meaning.
2. `Photo/PhotoWalk.cs`: `const int Count = 8` → `12`. Saved progress is an `int` bit set masked with `(1 << Count) - 1`, so bits 0–7 stay unchanged and the store key `PragueDrive.PhotoWalk.v1` can stay.
3. `bake_guide.py` and the `Checks/PhotoWalk` / `Checks/Photo` expectations of eight views need the same change. `Checks/PhotoWalk` allows 6–10 views, so `Main` would need 12.

## Limits

- Geometry only, as for the first eight. Nothing was rendered, and the Unity editor and player were not run. Crowd, traffic, the player's GT and furnished flats are not in the ray test.
- In the house-row view, 2 % of rays pass only leaf cards. In the stone-wall view, 3.9 % do, and in the garden view, 1.6 %.
- The descriptions in the table and briefs refer to the game's meshes. They are not claims about the real houses, wall or gardens.
- Tower identification and heights come from the repository's Horizon notes. Geography © OpenStreetMap contributors, ODbL 1.0. Terrain © ČÚZK, CC BY 4.0. No new external data.
