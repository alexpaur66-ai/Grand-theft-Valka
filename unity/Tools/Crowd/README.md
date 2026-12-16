# Smíchov street life

The figures adapt Prague Drive’s original [citizen models](../../../src/citizens/) for Unity. Each of the twelve adult designs has two mesh resolutions. The game reuses the same rig for both. The leather satchel, turned shirt cuffs, adjusted clothing cuts and skin finish are authored in `wardrobe.mjs`. There are no external character models, recordings, names or photographs.

The [map sources](../Smichov/data/SOURCES.md) and attribution apply to pedestrian routes. The layout uses OpenStreetMap contributors’ data via Protomaps under ODbL 1.0. The people, routines, positions on the pavement and groupings are artistic choices.

## Walks beyond the gold line

The district has 208 residents, including 137 walkers. Nine of the walking routes follow the streets around Ženské domovy. From Radlická head east along Ostrovského and turn south onto Stroupežnického to see people approaching from both directions. Two more walkers use the climb on Na Konvářce. Continue south past the Pod Děvínem junction to see another four. The placement is illustrative.

Nine additional residents bring activity closer to the entrances. Four walk along the sides and front of the north court, leaving the central path to the main door open. One pauses beside the bicycle and two chat near the east wing. Two walkers use the pavement near the Anděl E1 and E2 metro signs.

The Crowd check looks for nearby movement from the GT and on foot at eight points away from the original starts. A route reaches an endpoint and reverses on its own pavement. Regenerate the paths after changes to the pavements or collision data, then run both Crowd and FootTraffic.

## Waiting at Na Knížecí

The terminal has 22 passengers. Thirteen wait or chat on three covered bus islands, five use the tram platforms and metro approach, and four wait along Ostrovského. Each bus aisle has a clear path between the bench and the passengers. The Crowd check walks an observer along all three aisles, sampling the actual pavement and people. The [SideStreets check](../../Checks/SideStreets/README.md) also tests the walk from the GT.

## Rebuilding

From the repository root with the project’s Node dependencies and the [Smíchov Python environment](../Smichov/Houses.md) installed, run the following after baking the district. Regenerate routes when the pavement polygons or obstacles change.

```sh
node unity/Tools/Crowd/wardrobe.mjs
python3 unity/Tools/Crowd/routes.py
dotnet run --project unity/Checks/Packs -c Release
dotnet run --project unity/Checks/Crowd -c Release
dotnet run --project unity/Checks/FootTraffic -c Release
```

The results live in `Assets/PragueDrive/Resources/Crowd` under the Unity project. Commit generated files alongside source edits. The tests sample the actual district ground and tram alignment. They check joint transforms across all six starts and simulate a driver approaching a conversation from both directions. A second pass exercises five headings at each resident, including paths that would ordinarily be blocked by buildings.

## Asset conventions

- `Residents.bytes` stores pairs of PD01 batches ordered by style, close first. Integer UV parts carry the two joint IDs and the alpha byte carries the second joint’s weight. `StreetCrowd` extracts these fields, restores opaque alpha and normal UVs, and uploads meshes with Unity bone weights. Load these meshes through this adapter.
- `Cloth.png` is an sRGB atlas. It contains cloth, leather, hair, eye and skin swatches. Preserve its dimensions and mipmaps.
- `Promenades.csv` stores start and end points in east/north metres, and static heading in degrees clockwise from north. Role 0 walks, role 1 waits, and roles 2 and 3 face one another and alternate speaking. Height and build are scale factors. Start is fractional travel along the span. Phase offsets each person’s gait and facial motion.
- `StreetLife` advances on simulation time. It predicts the GT’s path and looks for clear room on the same pavement. When the driver teleports or leaves no room to retreat, it hides overlapping figures until clear. There is no pedestrian impact response or force on the car.
- `Stride` uses distance for the walk cycle. It fits the heel and toe to local ground heights before solving each knee. `Footprints` submits the planted foot and body shadows in a shared transparent mesh.
- Rendering uses the detailed mesh within 20 metres of the car and the lighter mesh out to 120 metres. Beyond 135 metres ordinary walking is suspended. Pedestrians use short local routes and stay off tracks and traffic lanes.

For offline visual inspection, append `-- --pose 0` to the crowd check command. This emits the six starting views’ skin matrices and contact geometry as JSON, with the argument specifying elapsed simulation seconds. This preview data cannot verify Unity’s renderer or measure player performance.
