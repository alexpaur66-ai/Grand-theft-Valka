# Smíchov street life

The figures adapt Prague Drive’s original [citizen models](../../../src/citizens/) for Unity. Each of the twelve adult designs has two mesh resolutions. The game reuses the same rig for both. The leather satchel, turned shirt cuffs, adjusted clothing cuts and skin finish are authored in `wardrobe.mjs`. There are no external character models, recordings, names or photographs.

The [map sources](../Smichov/data/SOURCES.md) and attribution apply to pedestrian routes. The layout uses OpenStreetMap contributors’ data via Protomaps under ODbL 1.0. The people, routines, positions on the pavement and groupings are artistic choices.

## Faces at walking distance

The near meshes for the cap, auburn bob, long waves and silver crop now have separate hairlines, ears, eyelids and mouth contours. [portrait.mjs](portrait.mjs) shapes the existing head, jaw and eyelid joints. It keeps both blink poses and the same draw count. The wardrobe changes from 244,770 triangles to 241,422 across the 24 stored near and far batches. The number drawn on a frame depends on distance, visibility and outfits.

[Daylight](../../../docs/unity/Resident-close-day.jpg) · [Blue hour](../../../docs/unity/Resident-close-blue.jpg) · [Walk at 4 m](../../../docs/unity/Resident-walk-waves-4m.webp) · [Walk at 8 m](../../../docs/unity/Resident-walk-silver-8m.webp)

The left side of each pair shows the original. The right uses the new mesh with the same camera and animation pose. These are offline Vulkan views of the game art. Check eyelids, neck seams and the transition to the simpler distant meshes in the player. Map data © OpenStreetMap contributors (ODbL 1.0), adapted terrain © ČÚZK, 2026 (CC BY 4.0).

## Tailored jacket at walking distance

The wavy-haired resident in glasses and a rust tie wears the same slate wool
at both distances. Within 20 m the jacket has a rolled collar, a folded
pocket square and turned shirt cuffs. The derby shoes have a separate heel
and stitched welt. The 20-joint rig, cloth atlas and draw count are shared
with the other outfits. This adds 1,348 triangles to the close mesh, bringing
it to 18,784. The 1,576-triangle distance mesh keeps the rounded shoulder
profile. The Crowd check verifies the baked detail and the distance switch.
[Original clothing study](NearWardrobe/README.md)

## Walks beyond the gold line

The district has 221 residents, including 142 walkers and three seated people. Twelve of the walking routes follow the streets around Ženské domovy. One passes the first two benches on Radlická, keeping clear of the occupied third bench. From Radlická head east along Ostrovského and turn south onto Stroupežnického to see people approaching from both directions. Continue uphill on Na Konvářce or south past the Pod Děvínem junction to find other walking routes.

Nine additional residents bring activity closer to the entrances. Four walk along the sides and front of the north court. One pauses beside the bicycle and two chat near the east wing. Two walkers use the pavement near the Anděl E1 and E2 metro signs.

Three more, from [DomovyLife](DomovyLife/README.md), are appended as rows 213–215 so every earlier index stays the same. One walks the central court path from Ostrovského and turns back 1.04 m short of the main door. One walks past the north wall of the E2 stairhead and one waits south-west of the E2 mouth, facing the opening. The Crowd check fails if the original 213 rows change or a span comes within 1.0 m of the main door.

The five [HillLife](HillLife/README.md) routines occupy rows 216–220. Two residents walk the grades, one waits at an overlook and two talk beside the left garden opening on Na Konvářce at route 2,198–2,204 m. The hill study checks the pair's side of the road and the passage alongside them. `routes.py` reads the hill rows from `HillLife.csv` when generating the production crowd.

Six more hill walkers arrive from Křížová and the Pod Děvínem junction and are not table rows. [`HillInflow`](../HillInflow/README.md) drives them as waiting-route residents on the mapped pavements, the 70-step stair and Pod Závěrkou, so `Promenades.csv` keeps every row and index.

The Crowd check looks for nearby movement from the GT and on foot at eight points away from the original starts. A route reaches an endpoint and reverses on its own pavement. Regenerate the paths after changes to the pavements or collision data, then run both Crowd and FootTraffic.

## Waiting at Na Knížecí

The terminal has 23 passengers. Fourteen wait on three covered bus islands, including one seated passenger on the north island, five use the tram platforms and metro approach, and four wait along Ostrovského. Each bus aisle has a clear path between the bench and the passengers. The Crowd check walks an observer along all three aisles, sampling the actual pavement and people. The [SideStreets check](../../Checks/SideStreets/README.md) also tests the walk from the GT.

## Seating

[Compare the three benches before and after the seating pass](../../../docs/unity/Smichov-benches.jpg). The pictures use the game's meshes and shaders in an offline Vulkan render. Watch the passenger at Na Knížecí lower a wrist after checking the time. The pose follows the original watch on the rolled sleeve.

The three seats are on Radlická beside Ženské domovy, north of the Anděl crossing and on the north bus island at Na Knížecí. Each seated resident uses a different outfit without a bag. The bench locations and heights refer to the game models. Occupancy is illustrative.

Rebuild the routes after changes to `Fixtures.bytes`, `Terminal.bytes` or `Ground.bytes`. The generator reads the flat timber slats, measures their top above the pavement at the hip position and checks that a 42 cm wide area from 32 to 73 cm in front of the hip is paved and clear of obstacles. The hip lies inside the supporting bench box. Other pedestrian routes must stay clear of both the hip and legs.

## Collecting a parcel

Near the [three mapped lockers on Radlická](../Smichov/Terminal/README.md#radlická-approach-and-waiting-areas) one customer faces the angled cabinet. The customer looks down, unfolds the left arm, taps twice and settles into a resting pose. The eight-second cycle uses the same skeleton at both mesh resolutions. The screen position and viewing direction are part of the checked pose. The route generator reserves a clear standing place without moving the original 212 residents.

## Conversations

The arm and head gestures also control a quiet layer of wordless sound. Each nearby speaker contributes to a single stereo signal according to distance and listener direction. Either person stepping away or being hidden by the simulation silences that pair. The audible range ends at 14 m. This estimate does not include intervening walls. Listening from the driver’s seat reduces the level further. Use the **Street** control in the mixer to adjust it.

Run `dotnet run -c Release --project unity/Checks/Sound -- --murmur-wav preview.wav` for six seconds at a real pair of game coordinates on the bus island. The listener turns in place. The command also saves `preview.isolated.wav`, the sample difference against an otherwise identical mix with the conversation input disabled. The sound is synthesized, with no words or recordings.

## Umbrellas in the rain

[Street and pose comparisons](../../../docs/unity/Smichov-umbrellas.jpg) · [Watch the lift](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Plzenska-umbrella.mp4)

Of 183 walkers and people waiting, 95 carry an umbrella once it rains. The umbrellas are original geometry written in [Umbrellas.cs](../../Assets/PragueDrive/Crowd/Umbrellas.cs). Six colourways share eight curved panels with a scalloped hem, ribs, ferrules, a darker underside, a runner and a J-handle. The far version uses 136 triangles, and the detailed one uses about 2,550. The game builds the meshes when the crowd loads.

**Which hand.** Both detail levels use one rig. Styles 1, 5 and 9 carry the tote from joint 5 in the left fist. The other nine styles have both hands free. The right hand is therefore free for every style, and the umbrella always goes there. Conversation partners gesture with either hand, and the seated people and the parcel customer use both arms, so only roles 0 and 1 carry one. The far mesh has no separate fingers and its mitten follows joint 14.

**Pose.** `Stride.Solve` takes the arm progress and opening from `Umbrellas.Arm` and `Umbrellas.Open`. The arm comes forward and opens the umbrella in front, tilted away from the face. It lifts it over the head and settles into the carry with the wrist in front of the chest and the shaft leaning about 7° back. The two satchel styles (3 and 8) swing the hand out past the bag on the right hip first. The fist closes around a 19 mm grip at the gap between the palm and the curled fingers, as measured in `Residents.bytes`. A deploy value of zero leaves every joint exactly as before.

**Rain timing.** PragueGame sets `StreetCrowd.Rain` to the shower level before stepping or resetting the crowd. The crowd keeps its own `Wetness`. It rises over 10 simulated seconds and falls over 20, so people open umbrellas one after another and keep them up briefly after the rain stops. Each person opens theirs in about 1.2 seconds. With no time step, nothing moves.

The arm starts forward before the prop appears. At 12.5% of the arm motion the folded shaft clears clothing by the leg. The same threshold hides the prop as it comes down. An offline triangle sweep checked the opening and closing motion, including near and far clothing. The gallery and silent 20 fps clip use real C# poses, game shaders, a controlled camera and Vulkan offscreen. The clip follows one walker for 44 frames at three simulation ticks per frame. Check silhouette changes and contact with surrounding objects in the player.

Run `dotnet run --project unity/Checks/Umbrellas -c Release` to print the hand survey and check the umbrellas. The check covers the canopy and frame geometry at both levels, the deterministic selection and a dry pose that matches the original bit for bit. It also covers the grip, head and chest clearance through every stage of opening, stability over the stride, and pausing mid-opening. It does not test the canopies against shop awnings, trees or other people, and it does not use the Unity renderer.

## Street people around Anděl

A crowd built with `streetPeople: true` (`StreetCrowd`, `DomovyWaiting` and `StreetLife` constructors) adds 14 people who live on or drift along the pavements within 160 m of the Anděl junction (-30, -8): five sitting on flattened cardboard against a wall with a paper cup in front, three asleep on their side on a mat with a rolled bag for a pillow, three drifting slowly along a short line with frequent stops (one in four stops is long, and they may nod off standing), and three hanging about a 2.2 m beat by a wall near the Anděl tram stop or the junction. They are invented game characters: no real people, routines or photographs.

**Switch.** `StreetCrowd.StreetPeople` (and `StreetLife.StreetPeople`) wakes or puts them to sleep live, like the companion tiers. Default off. Switched off, every other resident moves bit for bit as in a crowd built without them; the Crowd check compares 20 s at every start with a car sweeping past.

**Rows.** They are appended after the surveyed, companion and Na Knížecí waiting rows (`StreetPeopleStart`), so no earlier index changes. Roles: 6 sitting rough, 7 sleeping, 8 drifting, 9 loitering. 6 and 7 are anchored like a bench sitter: their contact box covers the body and belongings, the player on foot walks round it, and they hide while a car or the walker overlaps them (no knockdown). 8 and 9 walk, give way and can be knocked down like everyone else. Nobody nearby flees from them and they do not turn their heads while asleep.

**Placement.** Deterministic, computed when the crowd loads from the district ground: the face of a thin wall box on a public pavement (open pavement runs out to a street within 9 m and a surveyed route passes within 14 m), every footprint sample on the pavement, 2.6 m from the tram, clear of district boxes, at least 0.9 m from every surveyed or companion walking line, with a passing lane in front, and spaced apart. Drifters take part of a surveyed route on their own parallel line, checked like a companion line. The radius, the two gathering points and the counts are constants in `StreetLife.cs`. Doorways are not in the ground data, so a sitter can end up beside a shop door; check in the player.

**Look.** They reuse the twelve outfits (no tote or tailored jacket for people sitting or lying) with a worn material: the same atlas, darkened and dulled (`_BaseColor` 0.60/0.565/0.52, smoothness 0.07). The belongings in `StreetProps.cs` are original vertex-coloured geometry (cardboard, mat, rolled bag, cup, holdall, carrier bags), one static mesh per person, about 2,500 triangles in all, shown within 120 m while street people are on. A sleeper has no footprint shadow; the mat stands in for it. Replays draw them in the worn material; belongings stay as scenery.

**Poses.** Sitting rough uses the bench solve on the cardboard with a hunched spine, arms round the raised knees and the head low, looking up now and then (attention can turn it to the player). Sleeping lays that curled pose on its right side about the heading and rests the lowest joint 7 cm above the mat. Drifters and loiterers stoop, sway from foot to foot while still, and drop the head when nodding. The check verifies finite poses over a minute, ankles and hips above the pavement, knees above the hips, the sleeper inside its place and above the mat, belongings inside the place and on the pavement, drifters both standing and walking, no walker stepping into a place, and give-way for all six walkers. It does not check the meshes against each other (hands against knees, head against the pillow) or the Unity renderer.

Run `dotnet run --project unity/Checks/Crowd -c Release -- --street-people` to list the people and the pose extremes.

## Rebuilding

From the repository root with the project’s Node dependencies and the [Smíchov Python environment](../Smichov/Houses.md) installed, run the following after baking the district. Regenerate routes when the pavement polygons or obstacles change.

```sh
node unity/Tools/Crowd/wardrobe.mjs
python3 unity/Tools/Crowd/routes.py
dotnet run --project unity/Checks/Packs -c Release
dotnet run --project unity/Checks/Crowd -c Release
dotnet run --project unity/Checks/FootTraffic -c Release
dotnet run --project unity/Checks/Umbrellas -c Release
```

The results live in `Assets/PragueDrive/Resources/Crowd` under the Unity project. Commit generated files alongside source edits. The tests sample the actual district ground and tram alignment. They check joint transforms across all six starts and simulate a driver approaching a conversation from both directions. A second pass exercises five headings at each resident, including paths that would ordinarily be blocked by buildings.

## Asset conventions

- `Residents.bytes` stores pairs of PD01 batches ordered by style, close first. Integer UV parts carry the two joint IDs and the alpha byte carries the second joint’s weight. `StreetCrowd` extracts these fields, restores opaque alpha and normal UVs, and uploads meshes with Unity bone weights. Load these meshes through this adapter.
- `Cloth.png` is an sRGB atlas. It contains cloth, leather, hair, eye and skin swatches. Preserve its dimensions and mipmaps.
- `Promenades.csv` stores start and end points in east/north metres, and static heading in degrees clockwise from north. Role 0 walks, role 1 waits, and roles 2 and 3 face one another and alternate speaking. Height and build are scale factors. For role 4 both points mark the seated hip projected onto the pavement, the heading faces out of the seat, speed is zero and start stores seat height above the pavement in metres. Role 5 places a customer at the service screen with zero travel. For other roles start is fractional travel along the span. Phase offsets each person’s gait and facial motion.
- `StreetLife` advances on simulation time. It predicts the GT’s path and looks for clear room on the same pavement. When the driver teleports or leaves no room to retreat, it hides overlapping figures until clear. There is no pedestrian impact response or force on the car.
- `Stride` uses distance for the walk cycle. It fits the heel and toe to local ground heights before solving each knee. `Footprints` submits the planted foot and body shadows in a shared transparent mesh.
- Rendering uses the detailed mesh within 20 metres of the player and the lighter mesh out to 120 metres. Beyond 135 metres ordinary walking is suspended. Pedestrians use short local routes and stay off tracks and traffic lanes.

For offline visual inspection, append `-- --pose 0` to the crowd check command. This emits the six starting views’ skin matrices and contact geometry as JSON, with the argument specifying elapsed simulation seconds. This preview data cannot verify Unity’s renderer or measure player performance.
