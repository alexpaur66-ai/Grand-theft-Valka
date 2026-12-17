# Hill photo stops

Four photo stops on Na Konvářce and Pod Děvínem. Search for `photo` or `foto` on the map, or search by the titles below. The pin marks the place to stand. The Pod Děvínem kerb bay in the game's parking guide gives a tested walking route to all four. At the mark, press **U**, then **F** to frame it. [Camera controls and saving](../README.md).

The wall, garden and overlook offer **Pin nearby road** while driving. When you get out, the pin returns to the camera mark. **Na Konvářce houses** shows a direct distance from the road.

```sh
python3 -I unity/Tools/PhotoWalk/HillStops/hillstops.py            # rewrite views.csv, guide.csv, summary.json (about 4 min)
python3 -I unity/Tools/PhotoWalk/HillStops/hillstops.py --check    # fail if any is stale
python3 -I unity/Tools/PhotoWalk/bake_guide.py                    # export the twelve stops
python3 -I -B -m unittest discover -s unity/Tools/PhotoWalk/HillStops
dotnet run -c Release --project unity/Tools/PhotoWalk/HillStops/Reach            # walk check, about 8 s
dotnet run -c Release --project unity/Tools/PhotoWalk/HillStops/Reach -- --write # rewrite reach.csv
```

[Four hill compositions](../../../../docs/unity/Smichov-hill-views.jpg) · [Viewfinder at Pod Děvínem](../../../../docs/unity/Pod-Devinem-viewfinder.jpg)

The gallery uses the original district geometry at the twelve-stop guide's camera positions in an offline Vulkan renderer. The viewfinder is an offline HUD layout. Animation, lighting and window size in the player can change the final frame.

## The stops

| index | id | Title | Light | Eye X, Y, Z | Aim X, Y, Z | Yaw ° | Pitch ° | Lens mm | Radius m | Tolerance ° | Visible | Walk from parking |
| ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 8 | konvarce-house-row | Na Konvářce houses | blue hour | −43.0, 43.016, −1865.0 | −73.885, 59.63, −1903.387 | 218.82 | −18.63 | 21.1 | 2.0 | 6.35 | 0.242 | 125.8 m |
| 9 | konvarce-stone-wall | Konvářce stone wall | afternoon | 23.0, 35.539, −1879.0 | 34.177, 33.441, −1874.666 | 68.81 | 9.93 | 135.0 | 3.0 | 2.7 | 0.254 | 179.9 m |
| 10 | devinem-garden | Pod Děvínem garden | afternoon | −132.0, 66.184, −1946.0 | −113.704, 63.912, −1942.291 | 78.54 | 6.94 | 31.3 | 1.5 | 5.68 | 0.301 | 7.8 m |
| 11 | devinem-hotel-towers | Hill overlook | blue hour | −94.0, 62.708, −1941.0 | 2020.0, 109.65, −1027.0 | 66.62 | −1.17 | 135.0 | 3.0 | 4.72 | 1.0 | 43.8 m |

- **Na Konvářce houses.** The blue-hour frame looks up from the grass through the lit apartment façades above the climb. The photographed `Smichov/Houses` tiles lie in x −95…−40, z −1945…−1870.
- **Konvářce stone wall.** The long lens picks out the red coping and piers of `Konvarce:Konvářce stone frontage` from 12 m away.
- **Pod Děvínem garden.** Low garden walls and red roofs step down towards the valley. A 12 × 12 m part of `Gardens:Pod Děvínem garden 26` anchors the frame a few steps from the parking bay.
- **Overlook.** Grand Hotel Prague Towers on the skyline layer, centre (2020, −1027) from [TOWERS.md](../../Architecture/Horizon/TOWERS.md), sample heights 95–124.3 m. The eye is a fixed mark (`radius=0` in the search). The search's first pick, near the route at (−198, −1874), saw the towers through a gap that closed within 0.5–1 m. A separate scan of five areas kept eyes where every walkable point 1 and 2 m away also sees all six points. (−94, −1941) was among the clear ones, and the survey gives it a 3 m radius.

`guide.csv` uses the exact `PhotoStops.csv` header and the checks in `PhotoWalk.Stop`: title ≤ 24 characters, radius 0.5–3 m, lens 18–135 mm and tolerance 0–30°.

## Method

`hillstops.py` passes its four views to the shared survey. It uses the same 17 packs, walkable-eye rules (pavement, grass or gravel 0.75 m from any carriageway, `WalkModel.Footing` flatness), 256 stratified target rays against every mesh triangle, leaf-card accounting, 80 % framing fill, the position-radius ring and the light offsets. Rays to skyline targets stop at the 780 m far clip. [Survey method](../README.md#method).

`Reach/` parks a GT at the centre and yaw of a `ParkingPlaces.All` bay. It checks contact with the baked obstacles, gets out with `WalkModel.TryExit`, plans on a 0.25 m grid with the walker's step, slope, edge and clearance rules, and moves the actual `WalkModel` at 60 Hz to the eye. It checks the settled eye height, the surface, the yaw and pitch against the target (within 0.015°) and the lens. The planner and follower use the same rules as [Checks/PhotoWalk](../../../Checks/PhotoWalk/Program.cs). The four replays in [reach.csv](reach.csv) start from `pod-devinem-kerb`. [Parking bay notes](../../../Checks/ParkingPlaces/README.md).

## Album compatibility

`bake_guide.py` appends these four rows at indices 8–11. The original rows still own bits 0–7 in `PragueDrive.PhotoWalk.v1`. The [Photo check](../../../Checks/Photo/Postcards.cs) restores every valid eight-stop mask and verifies that new and old marks can be saved together.

## Limits

- All four marks were rendered at 16:9 from the exact guide positions and lenses with the game packs and resident poses. The ray test measures static geometry. Windows player composition and screenshot capture still need a live check.
- In the house-row view, 2 % of rays pass only leaf cards. In the stone-wall view, 3.9 % do, and in the garden view, 1.6 %.
- The table and briefs describe the game's models. Tower identification and heights come from the repository's Horizon notes. Geography © OpenStreetMap contributors, ODbL 1.0. Terrain © ČÚZK, CC BY 4.0.
