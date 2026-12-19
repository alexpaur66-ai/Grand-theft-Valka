# Plzeňská café (Build 3 gameplay)

A fictional café you can walk into and buy something in. It is the first shop made useful after the owner said the stores "feel empty and useless". Find it by the map search (**café**, **kavárna** or **coffee**), or walk west from the Anděl parking spot along the north pavement of Plzeňská.

## Where it is

- Game building 35184401000471 = OSM way [28911639](https://www.openstreetmap.org/way/28911639), Plzeňská 232/4. Its south edge faces the tram stop (see [Plzenska/README.md](../../Smichov/Plzenska/README.md)).
- The door is the existing seeded shop door of bay 0 (U 0.47–3.34 m from the west end of the south edge). `modern_front()` draws that door panel from U 0.51 to 1.64 m, so the café door centre is U 1.075 m. The door plane is 0.076 m outside the mapped face and the floor is the bay ground + 0.025 m, the same rule that reproduces the confirmed Fotografie door. [anchor.json](anchor.json) holds the pose. The landing height is the baked pavement 0.644 m in front of the door.
- Bays 0 and 1 already show dining glazing with a plain fascia. OSM maps no tenant in this part of the frontage (the burger point is at U ≈ 8.2 m, the Asian restaurant point lies inside 23/2). The street façade, its glazing, door, threshold and collision are unchanged; no house bake was touched.
- The room is 5.85 m along the street (both bays) × 6.15 m deep × 3.3 m high and stays inside the mapped outline (tested).

**Invented:** the café itself, its name ("Kavárna", the plain Czech word), the menu and prices, the furniture, colours and layout. No brand, logo, lettering, real tenant or imported picture. The two framed prints reuse the repository's own linocuts.

## What is inside

Local frame as in [the flats](../README.md): origin at the centre of the street door on the inside face of the front wall, +X right as you enter (east), +Z into the room, metres.

- Door at the west end with a mat, two dining windows to the east (inside faces 0.35–2.75 m).
- Four round marble bistro tables with two chairs each: two in the windows, one by the east wall and one in the back west corner.
- Service counter (2.9 m, graphite and oak slats, marble top) with a lit pastry case, till, tip jar and saucers. The till is the `counter` action; the left end is the `pickup` action.
- Back bar with a generic two-group espresso machine, grinder, bean jars, two shelves of cups and a menu board of blank cream bars. A cup station closes the staff side.
- Sage wainscot, oak rail, parquet floor, five pendants, a plant.
- Hidden parts, baked with the room and drawn only on demand: a cup, a koláč plate and a chlebíček plate on the pickup spot and on each table (`cafe.PARTS`, 15 parts).

## Playing it

[CafeCounter.cs](../../../Assets/PragueDrive/Flats/CafeCounter.cs) holds the logic, [FlatView.Cafe.cs](../../../Assets/PragueDrive/Runtime/FlatView.Cafe.cs) the Unity side.

- **E** at the till opens the menu: espresso 55 Kč, cappuccino 79 Kč, hot chocolate 69 Kč, koláč 45 Kč, chlebíček 49 Kč. **T** shows the next item. **E** pays.
- The order takes 2–9 s and then appears at the end of the counter with a message. **E** there picks it up.
- **E** at a table puts it down. It stays 25–45 s, or **E** again finishes it.
- Walking out while carrying it takes it away. A paid order that is still on the counter waits for the next visit.
- The wallet starts at 400 Kč each session and has no way to earn yet (odd jobs are a later packet). It never goes below zero.

## Files

- [cafe.py](cafe.py) builds the room with the existing `layout.Room`, `Mesh` and joinery helpers.
- [build_cafe.py](build_cafe.py) writes `CafePlan.csv` and a floor-plan SVG to `--out`. With `--bake` (Blender 4.3.2 on `PATH` or in `BLENDER`) it bakes the room and its parts together through the flat light bake, then splits the parts into their own batches of `Cafe.bytes`.
- [test_cafe.py](test_cafe.py) checks clearances, reach, the outside view, lights, hidden parts, the floor and footprints, winding, determinism, pose independence, the anchor and the fit inside 232/4.
- [Checks/Cafe](../../../Checks/Cafe) walks from the Anděl parking spot to the door at 30, 60 and 144 Hz, enters, reaches every action, leaves, walks back and gets into the GT; it checks the map search, the walls, the closed staff side and the counter and wallet logic.

## Reproduce

```sh
python3 -B -m unittest discover -s unity/Tools/Flats/Cafe
python3 -B unity/Tools/Flats/Cafe/build_cafe.py --out /tmp/cafe
BLENDER=/path/to/blender python3 -B unity/Tools/Flats/Cafe/build_cafe.py --bake --out unity/Assets/PragueDrive/Resources/Flats
python3 -B unity/Tools/metadata.py
dotnet run -c Release --project unity/Checks/Cafe
```

## Not yet checked

A Windows player run: the prompts, the cutaway view through the windows, the light from the pastry case and the cups appearing. `PragueGame.cs` and `DrivePanel.cs` changes compile only in Unity. The CI suite list in `.github/workflows/prague-drive.yml` does not include `Cafe` yet; adding it is a CI change for the owner.
