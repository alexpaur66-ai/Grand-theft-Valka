# Prague Drive · Anděl to Dívčí hrady

**Goal** — Get in the Vltava GT at Anděl, choose a line through Smíchov and drive uphill to Pod Děvínem in one session. Explore at your own pace. The street layout, landmarks and the way the car reacts to the curb matter more than new missions.

[How to contribute](../CONTRIBUTING.md) · [Open work](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues) · [Reviews](https://github.com/alexpaur66-ai/Grand-theft-Valka/pulls)

[Windows setup handoff](WINDOWS.md) · [Printable route map](maps/Smichov-drive.pdf) · [Offline interactive map](maps/Smichov-drive.html) · [Hillside survey](CLAUDE-TONIGHT.md) · [Unity tools and tests](UNITY-RESEARCH.md)

![Anděl to Pod Děvínem route and estimated elevation profile](maps/Smichov-drive.png)

## First two walk-in interiors

The first two homes are the [Na Konvářce garden flat](unity/Na-Konvarce-flat.jpg) and the [Anděl photographer’s flat](unity/Andel-flat.jpg). Follow the [walkthrough](../unity/Tools/Flats/README.md) in both directions. Check the five hillside steps, footsteps over both rugs, music, lamps, the return to the parked GT and [a framed street photo](unity/Smichov-prints.jpg). Confirm these in the Windows player before repeating the pattern elsewhere. Keep real street registration separate from invented domestic layouts.

## Tram passenger trial

[Walk from the parked GT to Anděl and back from Nádražní](unity/Tram-walk-back.jpg). The [measured boarding points](../unity/Tools/TramRide/README.md) now support a [one-way passenger ride](../unity/README.md#ride-from-anděl-to-nádražní) with three views and a stop chime. C# replays complete the loop on foot, including a missed departure. If every door is blocked, the tram holds the rider safely. On Windows, check the transfer fade, door timing, HUD scale, a photo during the turn, sound over pause and the walk back at street level.

After stepping off the tram or leaving a flat, use **M** then **Home** to plan the walk to the parked car. The district map and walking HUD show the same path to a usable door. The [return tests](../unity/Checks/FootRoute/README.md) include live traffic and the crossover.

## Covered parking on the hill

Search for [the garage](unity/Pod-Devinem-garage-map.jpg) on Pod Děvínem, reverse [under the raised shutter](unity/Pod-Devinem-garage.jpg), get out, walk to the street and return to the car. Both vehicles completed [384 scripted visits in total](../unity/Tools/Smichov/HillGarage/README.md). Try the [interior](unity/Pod-Devinem-garage-inside.jpg) with a controller and check camera clearance, traffic and the exit prompt in a Windows player. The footprint is mapped. The workshop finish and open door are fictional.

## After the first drive

The player recognized Anděl but found the stores different from the real corner. Na Konvářce and the area by Ženské domovy felt empty. Keep the route recognizable while filling in these specific places.

1. Start on Na Konvářce. Compare the [frontage survey](unity/Na-Konvarce-survey.jpg) with the [new gardens](unity/Smichov-gardens.jpg). Keep the 22 openings and check the raised door, service drive and view toward the [railway](unity/Na-Konvarce-south.jpg).
2. Search for `zenske domy`. Follow Ostrovského to the [north court](unity/Smichov-gardens.jpg) and [Na Knížecí](unity/Smichov-extensions.jpg). The [public edge](../unity/Tools/Smichov/DomovyEdge/README.md) keeps both metro entrances at street level. Verify the walking routes and turning room at the raised gate.
3. Check both sides of the first tram crossing. Compare [Zlatý Anděl](unity/Smichov-frontages.jpg) with the opposite row on [Plzeňská by day](unity/Plzenska-shops.jpg) and at [blue hour](unity/Plzenska-blue-hour.jpg). Check the [evidence and estimates](../unity/Tools/Smichov/Plzenska/README.md) before changing any shop.
4. Walk west to the [entrance of Nový Smíchov](unity/Novy-Smichov-entrance.jpg) and the [Smíchov synagogue](unity/Smichov-synagogue.jpg). Check the recessed glazing from both sides, then the skyline from tram height. The [entrance study](../unity/Tools/Architecture/NovySmichov/README.md) uses older photographs. The [synagogue study](../unity/Tools/Architecture/PlzenskaLandmark/README.md) separates measured roof heights from estimated openings and colours.
5. Walk north from the east end of the tram stop via the Anděl crossing to [Fotografie](unity/Fotografie-dusk.jpg). The [two cameras and five prints](../unity/Tools/Smichov/Houses.md) now fit one display near the gallery. The shop is fictional. Its doorway faces south at X −2.056, Z 35.012, with a pavement landing at X −1.966, Z 34.374. Use that doorway for the planned walk-in shop.

The [three-place film and route guide](unity/Smichov-street-life.md) show this pass with the game’s geometry, shaders and sound in an offline renderer. Test all three places at walking speed in the native build before drawing conclusions about density or frame rate.

| Return visit | What to check in the player | Evidence |
| --- | --- | --- |
| Na Konvářce | From start 4, follow the mint pin past the right turn, park by the gate and walk to both upper doors. Check step height, collision at the letterbox and camera movement on the bank. | [Gates](unity/Na-Konvarce-gates.jpg) · [Stairs](unity/Na-Konvarce-doors.jpg) |
| Ženské domovy | From start 2, turn onto Ostrovského. Check the west wing, name and entry lighting. Try the two marked parking manoeuvres and walk from the terminal to the court. | [Facade study](../unity/Tools/Smichov/DomovyStudy/README.md) · [Parking](unity/Domovy-parking.md) · [Passenger](unity/Na-Knizeci-bench.jpg) |
| Anděl | Compare the short balconies on Plzeňská and long balcony on the return. Check reflections, seats and the bar as the camera moves past the glass at dusk. | [Corner](unity/Andel-roofline.jpg) · [Dining rooms](unity/Andel-dining.jpg) |

The [hilltop view](../unity/Tools/Architecture/Horizon/RIDGE.md) has three repeatable camera positions. At the south end of Na Konvářce, check that the spires clear the garage as you walk north. In a Windows player, compare the cost of looking over the valley with looking back up the road in all three weather settings. Check the [station roofs](unity/Na-Knizeci-canopies.jpg) in daylight and the [new balcony](unity/Plzenska-row.jpg) from the tram tracks at Anděl. These changes came after the film.

Send new dated references and hold decisions through [issue 7](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7). Keep guessed details identified as estimates in the local studies.

## What is settled

- Start with free driving. Keep other campaign ideas in the backlog. The prototype's fictional four blocks are useful references for visuals, sound and tests.
- Trial Unity 6 LTS with the Universal Render Pipeline on Windows. Keep the Unity work isolated from the browser game until we can compare both on a real computer. Start with keyboard and mouse.
- Follow the mapped Anděl to Pod Děvínem connection first. Match each building to evidence as it becomes available. Karmelitská and other districts can wait.
- Start from the present-day street network with the original 1974 GT. Check the intended period with the project owner before finalizing period-specific scenery.
- Do not use paid assets or upload private family material. Keep license and source notes with each new dataset.

## Route to check

The first line follows 183 mapped points over about 3.2 km. Distances below are measured along that line. It is a game layout, not a verified driving itinerary. In particular, access around the tram and pedestrian area at Anděl needs review.

| Approx. distance | Place | What to check in the game |
| --- | --- | --- |
| 0 m | Anděl, Plzeňská | Tram corridor, shopfronts and the starting view |
| 215 m | Radlická | Road width and the left turn out of Plzeňská |
| 1,271 m | Křížová | The junction, railway and changes in grade |
| 2,068 m | Na Konvářce | Turning space and the start of the residential climb |
| 2,427 m | Pod Děvínem | Street signs, narrower road and walls |
| 2,644 m | Kroupova | Tight bend and sight lines in both directions |
| 3,199 m | K Závěrce | Turn around and drive the same route back |

Street lines derived from [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), via [the Prague street extract](https://github.com/krystofskala/prague-tracking/blob/7d57d4bb87211c3514802fc505affb4e7d49e40a/App/Resources/prague_streets.json). The extract gives names and points. The fitted rise is 92.3 m. [Route heights](../unity/Tools/Smichov/data/ELEVATION.md) use interpolated terrain from ČÚZK, 2026 ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)) and surrounding radar terrain from NASA/NGA SRTM. Ramps and curbs still need verification. The [road notes](../unity/Tools/Smichov/data/ROADS.md) explain width assumptions and access restrictions. The [633 mapped outlines](../unity/Tools/Smichov/data/SURROUNDINGS.md) place buildings, with façade details still under review.

## Next playtest

Use the [Windows handoff](WINDOWS.md) on a licensed editor. The first Windows build, on Unity 6000.3.30f1, succeeded on 2026-12-17 (details under Still open). The remaining first pass should include [three comparable images from the player](WINDOWS.md#compare-three-views-from-the-windows-build). The [film](unity/Smichov-ascent.md) shows the visual target for the first playtest. It uses external rendering and a fixed clock.

| Run | What to test | Evidence to keep |
| --- | --- | --- |
| First launch | Done 2026-12-17: the project imported, the x64 player built and the built-in [startup check](WINDOWS.md#windows-player-smoke-test) passed. Repeat after fixes and on a clean machine. | Sanitized result, build revision and whether the game starts outside the editor |
| Uphill | Select Dívčí hrady on the map and drive from Anděl. Try the kerb, the first turn and a side street. | Any unexpected steering, wrong directions, collisions or floating wheels |
| Wet return | Start at Pod Děvínem, turn on F3 rain and watch the road from the driver’s seat. Try a wet stop, wipers, mirror and the radio. | Resolution, median and 95th percentile frame times, first-use stutter and any sound dropouts |
| On foot | Stop at Anděl, step out, walk to the shops, take a photo and return through the other door. | Obstructed entrances, camera clipping and whether the saved image matches the view |

Record fresh timings after changing the weather or mirror. Keep captures, player logs and personal paths local. Use [issue #7](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7) for a summary and link the code under test.

## Order of work

These are targets for the first two weeks. Each step has a playable or verifiable result. Keep the earlier step open when its test fails.

| Target | Work | Evidence needed to finish |
| --- | --- | --- |
| Days 1–2 | Trace the connection and record the origin, scale, elevations, cross streets and data rights. | Plot the route. Flag gaps, pedestrian sections and estimates. Match junctions to source coordinates. |
| Days 2–4 | Set up the Unity project, the GT, a chase camera, input, engine sound and wheel contact. | Open in the specified editor. Steer, brake, reverse, climb a curb with one side and rejoin without snapping to a lane. |
| Days 4–6 | Connect the road, inclines, intersections and collision geometry. | Drive both ways. Test the tight bend, a three-point turn, a wall, a sidewalk and a recovery. No gaps, drops or invisible curb walls. |
| Day 7 | Compare a desktop build to the browser reference. | Record the device, frame times, steering feedback, route continuity and any obstacles. Review before expanding scope. |
| Days 8–10 | Match the highest-priority landmarks and building lines at Anděl, the climb and Pod Děvínem. | Pair each claimed match with a permitted reference, estimated date and matching camera angle. Track missing or generic fronts separately. |
| Days 11–12 | Improve street surfaces, sound, traffic interactions and camera behavior. | Recheck the complete route and extreme steering. Add traffic only where its lanes and crossings work. |
| Days 13–14 | Package a candidate and run a clean-machine test. | A tester can start, drive the route, return, reset and quit. Report frame times, outstanding visual discrepancies and known limits. |

## How to track progress

Use a linked issue for each independent change. Record the branch, owner, files, evidence and next step in the issue or PR. For a merge that changes the plan, update this page. The older [browser notes](prague-drive.md) and [production study](production-plan.md) are history, not the current work queue.

**Verified baseline** — The browser game at [f26028b](https://github.com/alexpaur66-ai/Grand-theft-Valka/commit/f26028bcf6246dcc6cc75c0b5717b24f80f81192) passed 140 tests from a clean GitHub clone. Its rebuilt HTML matched the tested download. A controlled browser playtest drove to Kampa, entered the park and took a photograph.

**Unity trial** — [The project](../unity/README.md) has a continuous district, free steering, curb contacts, four camera positions including the [driver’s seat](../unity/Tools/Cabin/README.md), [a searchable district map](../unity/README.md#pick-a-destination), six starts, stereo engine and tram sound, a working tram, parked vehicles, [eleven moving cars](../unity/Tools/Traffic/README.md) and animated residents. Pause to inspect frame times from that drive. The simulation exercises the complete drive both ways, with keyboard and analog inputs. [Four matched views](unity/Smichov-comparison.jpg) show the first art revision using the project shaders in an external renderer.

**What to compare** — Start a drive and search for `radlicka`. Then use the [district directory](../unity/Checks/DestinationReach/REPORT.md) to try a side street, a precise stop and a position without a supported route. Check the [headlamp reflections](unity/Smichov-lamps.png) and [turn signal sound](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/GT-indicators.mp3) in the player. The [audio report](../unity/Checks/MixTransitions/REPORT.md) covers transitions in the synthesizer. Keep the [roof shortlist](../unity/Tools/RoofCoverage/README.md) separate from confirmed architectural details.

**First Windows build (2026-12-17)** — Unity 6000.3.30f1 built a Windows x64 player. `CheckEditorCode` compiled all three assemblies with 0 errors and 0 C# warnings. The build is about 628 MB and took about 3 minutes. The player's built-in smoke test passed with 0 runtime errors and no missing-shader pixels. Eight “potentially uninitialized variable” shader warnings remain, and a fix is in progress. The same day, #357 (IPR Praha Budovy 3D credit), #358 (Group A installs) and #359 (Group A saloon: rear-view lens, door voicings, wet screen) merged into main.

**Still open** — Measure frame times on the target PC with vsync off; none are recorded yet. Run the manual play tests: uphill, wet return and on foot. Fix the shader warnings. Review the turns, road access, slopes and side streets. [PR #6](https://github.com/alexpaur66-ai/Grand-theft-Valka/pull/6) contributed 25 roof shapes across 104 survey candidates. [PR #10](https://github.com/alexpaur66-ai/Grand-theft-Valka/pull/10) identifies 33 garages from explicit map tags. The appearance of individual buildings still needs independent evidence. Use [issue #7](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7) for assignments and reports.
