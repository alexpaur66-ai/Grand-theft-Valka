# Prague Drive · A plan for the next district

**Standalone desktop edition 1.0 · 13 December 2026**

The playable unit is one short family story, a photo assignment and a racing course on the same four blocks. The first drive connects a decision at the river to a visible change at the café. The second story puts the player’s own photographs on a screen in Kampa. These two endings give us a way to find out whether people want another chapter here.

![A first-person drive on the tram street](illustrations/cockpit.jpg)

[Driver’s guide](Drivers-Guide.pdf) · [Build and test](../README.md) · [Earlier production study](production-plan.md)

## What to try first

Start a new browser profile and keep the guide closed. Ask a player to choose **Story drive** and meet Valka. Record the first point at which they ask for help. After the run, show the map and let them take the other route.

| Pass | Observe | Decision it supports |
| --- | --- | --- |
| Drive from the tram stop | Do they accelerate, understand the lit turn and brake at the film box? | Adjust controls, corner entry or cues before adding intersections. |
| Choose the second roll | Can they explain the two choices and find the right Kampa gate? | Change the note or route if the decision is easy to miss. |
| Collect the prints | When do they expect the clock to start? Do they see the tram and find the path past the tables? | Keep the last checkpoint fair and preserve a clear sprint line. |
| See the café window | Which print do they remember? Did the detour feel worthwhile? | Choose which family moment to develop next. |
| Run the photo story | Do they frame both views, reach the east gate and recognize their pictures at the screening? | Improve the camera, route or reaction shots where the connection breaks. |
| Race and replay | Can they follow Irena through the first corner, recover, find the replay and save a frame? | Decide which assistance and replay features are worth expanding. |
| Return after a break | Can they resume a checkpoint, find an earned paint and replace a photo in the shop window? | Check whether the district rewards a second visit. |

The Kampa detour adds 272 metres. The timer is limited to the final delivery on foot. Time the crossing only after the player understands the objective. For a repeatable controls comparison, alternate the order of assisted and manual laps between players.

## What evidence counts

Scripted runs exercise controls, dialogue, traffic priority, crossings, objectives, display recovery, split times and persistence. Their clock advances in fixed steps and many intermediate renders are skipped. The camera tools use actual simulation and staged shots with a fixed clock. Those results establish reproducible routes and views. They leave room for physical performance testing, player feedback and an independent content review.

For a **hardware pass**, record the model, CPU, GPU, OS, browser version, resolution, device pixel ratio, graphics detail, weather and assist state. Record loading time on a cold start and after one reload. Warm up once. Repeat the same lap at least three times. Press I and record typical frame rate and 95th-percentile frame interval at the tram stop, the quay turn and the park wall. Compare the same route from chase and cockpit cameras. Capture an unedited lap with sound and include the slowest stretch.

The first targets to evaluate are steady 30 fps on the lowest supported machine and 60 fps on the preferred one. Investigate long stalls even when the average looks good. Check a fixed resolution first, then try adaptive scaling. The counter reports browser frame intervals and average geometry per frame over the same interval. It includes mirrors, shadows and reflections when those passes run. The optional `scripts/graphics-check.py` checks the arithmetic against WebGL submissions at the starting position. A graphics profiler is needed to separate CPU scheduling, simulation, draw submission and GPU cost.

For a **listening pass**, try headphones, small speakers and mono. Drive the same section from the chase camera and cockpit. Listen for the tram before the crossing, for the engine under the music, for gear transitions and for the roof and wipers in rain. Repeat with music off and at a low master level. Check the change from radio to stereo listening, tab hide and return, the end of a song, and the silence after pause.

Use [the playtest record](playtest.md) for one run. Keep personal photographs and exported saves private unless the player explicitly chooses to share them.

## Development order

1. **Validate the drive.** Invite five independent players for a short private trial. Record the first steering problem and first missed prompt. Resolve repeated blockers before expanding the road graph.
2. **Improve a single storefront.** Use licensed, colour-calibrated references of an actual Prague block at known heights and focal lengths. Measure curb heights, façade bays, door recesses and sunlight. Replace one shop section with modular geometry, calibrated roughness, normals and baked interior lighting. Compare matched views and continuous walks under all three skies.
3. **Give the family a consistent visual identity.** Dashboard portraits already work locally. When the family supplies approved artwork, prototype a handoff with recognisable faces, a deliberate glance, believable posture and hand contact. Review it in motion before producing the complete set of characters.
4. **Connect the two stories.** Let a photograph saved or missed on the first drive change a conversation on the way to the screening. Introduce a courtyard only if it creates a second viable approach. Preserve the old save format or provide a tested migration.
5. **Compare engines at equal scope.** Keep one set of measurements, meshes, textures, car dimensions and camera paths. If the browser misses the visual or performance target after optimization, take the same storefront and GT into an Unreal test. Compare rendered frames, 95th-percentile intervals, iteration time, startup time, asset reuse and distribution size before deciding.
6. **Expand the world in playable sections.** Add a junction, a destination and a reason to revisit it together. Verify visibility, navigation, brakes, pedestrian routes, parking and the return trip. Confirm that the old circuit and saves still work.
7. **Prepare for wider distribution.** Check target hardware, keyboard layouts, display scaling, input accessibility, save compatibility, names, music, art provenance and third-party terms. Authorize a public channel separately.

## Integration habits

One owner coordinates shared files, the world origin, road graph and player state. Scene, vehicle, sound and mission work can proceed independently against that interface. Test a completed trip and an interruption path for every new route. Keep a matched camera and a workload measurement for a visual change. For audio changes keep a short trace and preserve the uncompressed master. Retain the last verified playable archive until a clean install of its replacement passes.
