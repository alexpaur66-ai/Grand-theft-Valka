# StreetLab · which open street pictures face our buildings

Tasks 110–112 from [issue #7](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7789312911). One narrowly scoped offline tool, [frames.py](frames.py), that tells a frontage worker within seconds which geotagged street-level pictures actually face a given mapped building, from where, and with which game camera. It replaces the hand searches recorded in [Survey/NOTES.md](../Survey/NOTES.md), [HillHeights/ROOF-CHECK.md](../HillHeights/ROOF-CHECK.md), [Plzenska/WEST-SHELL.md](../Smichov/Plzenska/WEST-SHELL.md) and the camera checks in [DomovyStudy](../Smichov/DomovyStudy/README.md).

```sh
python3 -I unity/Tools/StreetLab/frames.py unity/Tools/Smichov/DomovyStudy/references.json --frames
python3 -I unity/Tools/StreetLab/frames.py <panoramax-search.json> --retrieved YYYY-MM-DD --frames
python3 -I unity/Tools/StreetLab/frames.py <panoramax-search.json> --retrieved YYYY-MM-DD --write   # shortlist.csv, summary.json
python3 -I unity/Tools/StreetLab/frames.py <panoramax-search.json> --retrieved YYYY-MM-DD --check
python3 -I -B -m unittest discover -s unity/Tools/StreetLab -p 'test_*.py'
```

Python 3 standard library only. No runtime, Unity or package dependency. The tool never downloads anything. The tests need no network and no fetched file.

## Inputs

| Input | Where | Use |
| --- | --- | --- |
| Building footprints | `unity/Tools/Smichov/data/buildings.json` (in the repository, © OpenStreetMap contributors, ODbL 1.0) | Walls and occluders in plan view |
| Survey targets | `unity/Tools/Survey/targets.csv` | The 104 hillside targets for the shortlist, and a projection check |
| Drive line | `unity/Assets/PragueDrive/Resources/Smichov/Route.csv` | Route frontage: outlines with a vertex within 25 m |
| Picture list | **either** a `references.json` like DomovyStudy's (in the repository) **or** a Panoramax search response (not stored) | Camera position, compass heading, field of view, date, licence |

To make a Panoramax picture list, request `https://api.panoramax.xyz/api/search?bbox=W,S,E,N&limit=1000` and split any box that returns 1,000 features into quarters until none does. Combine the features by id into one FeatureCollection. The 2026-12-17 run used the box 14.3985–14.4085 E, 50.0530–50.0745 N (the extent of `buildings.json`), took 9 requests and returned 1,485 pictures. That file is not committed. `summary.json` records its SHA-256.

## Method

1. Convert each picture's longitude and latitude to game X and Z with the WGS 84 tangent plane at 14.403841 E, 50.072006 N described in [SOURCES.md](../Smichov/data/SOURCES.md). The test converts all 104 `targets.csv` wall points back onto their own outlines within 0.07 m.
2. Flag pictures whose position falls inside any footprint (exact even-odd test against every wall). Such a camera is indoors, under a passage or misplaced by its GPS. Flagged pictures are listed but left out of the shortlist.
3. Cast a plan-view ray every 1° across the picture's horizontal field of view, centred on its compass heading, out to 80 m. Use the Panoramax `pers:interior_orientation.field_of_view` when present, otherwise 60° (marked `assumed`). Each ray stops at the first wall.
4. For each building a picture reaches: angular width, nearest and median distance, wall indices (outline order, as in DomovyStudy), and the median incidence between the rays and the wall normal.
5. **Seen** means within 60 m and at least 5° wide. **Facing** also needs a median incidence of 60° or less, so grazing views along a street wall do not count.
6. The best frame for a building maximises `min(width, 45°) − 0.5 × incidence − 3 × (8 m − distance, if closer)`, then the newest date.

`shortlist.csv` has one row per survey target (`target` or `target+frontage`) and per other route-frontage building (`frontage`), with the best frame's link, date, licence, game camera X, Z, yaw and horizontal FOV, distance, width, incidence and walls. A frame's link is enough to reach the picture, its author and licence. No image or author name is stored here.

## Validation on our own data

**DomovyStudy (in the repository, five photographs with a heading).** Without any study-specific code the tool reproduces the hand-built study:

- R1 reaches the Ženské domovy outline `35184402714333` on walls 16 and 17, the two walls the study frames, facing at 44°.
- P1 reaches walls 12 and 15. The study frames wall 15. Wall 12 is not among its four named walls.
- R2 reaches wall 17 at 69° incidence, which matches the study's description "at a grazing angle".
- R3 and R4 are flagged as inside a footprint. These are exactly the two cameras the study moved, by 12.0 m and 13.8 m, before it could use them.

**Panoramax, 2026-12-17 (1,485 pictures, fetched as above, not committed).**

| Measure | Result |
| --- | --- |
| Licence on every picture | CC-BY-SA-4.0 |
| Sequences, months | 22 sequences, 2025-10 to 2026-07 |
| Recorded field of view | 72° on 1,475, none on 10 |
| Pictures inside a mapped footprint | 63 (4%). 15 of them inside way 50215582 (`building=industrial`, `layer=1` on OSM). The cause was not checked |
| Within 20 m of the drive line | 167: Křížová 120, Plzeňská 30, Na Konvářce 13, Radlická 4 |
| Buildings seen / facing | 80 / 77 of 633 |
| Route frontage seen / facing | 18 / 18 of 159 |
| Survey targets facing | 3 of 104: all in zone A (`35184538896347`, `35184538896345`, `35184422304415`); none in zones B and C |
| Run time | 2.7 s for 1,485 pictures in this container |

The survey result is the same set of three zone A targets that the manual search in Survey/NOTES.md found with images within 40 m. That earlier search covered 167 images. The tool repeats it for any target in seconds and also gives the wall and camera for each match. For zones B and C, frontage evidence has to come from somewhere other than Panoramax for now.

## Limits

- Plan view only. Building heights, terrain, trees, walls, fences, signs and parked vehicles are ignored. A frame that reaches a wall in plan can still be blocked or blurred in the photograph. The Survey notes describe two such frames for zone A. Open the picture before citing it.
- A picture's position and heading are what the uploader's device recorded. They are not survey values.
- Camera height is not estimated. The shortlist gives X, Z, yaw and horizontal FOV only.
- Panoramax pictures are CC BY-SA 4.0. Use them as references for original geometry, as the project already does. Do not copy imagery into textures.

## Accelerators screened (110–111)

Checked 2026-12-17. "Unverified" means the source could not be reached from this container.

| Candidate | Evidence checked | Verdict |
| --- | --- | --- |
| [Panoramax](https://gitlab.com/panoramax/server/api/-/commit/202489074d59439ace5e77a41731ca37a7a24506) street pictures | Server code MIT (GitLab licence field). Last commit 2026-12-14, `202489074d59`. Every picture in the 2026-12-17 response carries `CC-BY-SA-4.0`. Read over HTTPS as JSON. No package, binary or token involved | **Used here, offline.** Strong on Křížová and lower Na Konvářce, absent from zones B and C. Reference use only: ShareAlike would apply to adapted imagery |
| Wikimedia Commons | Already used through `open-data/commons` and [Architecture/References](../Architecture/References/README.md). Most files record no direction | Use through `references.json` when a file page gives a heading. `frames.py` reads that format directly |
| Mapillary | Needs an access token (Survey/NOTES.md) | Not tried |
| [Quaternius Universal Animation Library](https://quaternius.com/packs/universalanimationlibrary.html) (human motion) | The page states CC0 and "A portion of the kit is completely free". Which clips are in the free portion was not checked. Humanoid FBX, GLB or Blend rig | **Screened out this week.** The crowd is procedural C# ([Stride.cs](../../Assets/PragueDrive/Crowd/Stride.cs)) with no Animator. Adopting clips would be a rig and pipeline migration |
| 100STYLE locomotion data (human motion) | Zenodo returned HTTP 403 to this container | Unverified, not assessed |
| Kenney Car Kit (vehicle art) | kenney.nl returned HTTP 403 to this container | Unverified, not assessed |
| OSM2World, UnityGLTF and others | Already reviewed in [UNITY-RESEARCH.md](../../../docs/UNITY-RESEARCH.md) | No change |

## Attribution

Map data © OpenStreetMap contributors, ODbL 1.0. `shortlist.csv` links Panoramax pictures, each under its own licence (CC BY-SA 4.0 for every row as of 2026-12-17). Credit the author shown on the picture page when citing one.
