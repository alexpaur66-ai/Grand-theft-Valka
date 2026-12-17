# Anděl print shop (tasks 212–214)

[Look inside Fotografie](../../../../docs/unity/Fotografie-offline.jpg). These offline Vulkan views use the shop meshes and shaders. They show the sample, the camera shelves, both light-table settings and a framed view of the shopfront. A Windows player check is still needed.

A fictional, enterable photo print shop at Anděl. Find **Fotografie** in the district map, get out at the Anděl parking approach and walk to the charcoal sign. Press **E** at the entrance. The door anchor is tied to the existing shopfront in game building 35184401000473. The [runtime notes](HOOKS.md) cover the connection to the exterior and the indoor controller.

## Using the shop (tasks 248–250)

- At the counter press **E** to choose a print. The latest successful in-game photo comes first, followed by up to three earlier photos and the shop sample. **T** previews the next option on the wall and **E** hangs it. **Esc**, stepping away, opening the map or entering photo mode restores the previous print. With no photos in the current session, the shop offers its original 480 × 320 contact-sheet sample.
- **E** at the wall opens an inspection view of the hung print. **E** or **Esc** closes it. **E** by the camera case identifies its display.
- **E** at the light table toggles both its diffuser and task light. **L** controls the ceiling separately. **Y** changes the light outside. Press **E** at the exit to return to the same street landing.
- [The production desk](../../../Assets/PragueDrive/Flats/PrintShopDesk.cs) receives frame handles from `FlatView.KeepPhoto` after successful saves. Travel, recovery and **R** keep those photos and hanging choices for the current session. The original PNG stays in the album when the game closes.

## What is inside

Local frame as in [the flats](../README.md): origin at the centre of the street door on the inside face of the front wall, +X right as you enter, +Z into the shop, +Y up, metres.

- **Envelope** 4.6 m frontage × 6.0 m deep × 3.2 m high, inside the mapped outline of building 35184401000473 (tested). A 1.13 m door in the middle with a shop window of 1.25 m either side (sill 0.45 m, head 2.55 m).
- **Central path** 1.2 m wide from the door to the counter, kept clear by a test.
- **Counter** (2.5 m, petrol blue, walnut top) with a plain till, two trays of print envelopes, a bell and a small glass case of boxed film.
- **Back shelves** with boxed film, canisters and paper/frame samples.
- **Light table** (1.25 × 0.75 m) at the back left: a glowing diffuser with negative strips in sleeves and a loupe. It adds one task light for the bake and the `lamp` action toggles it.
- **Vitrine** on the right wall: three glass shelves of generic, unbadged camera forms (rangefinder, twin-lens box, compact) and film.
- **Photo wall** on the left: the middle frame is the existing interactive print mount (`print` action, 3:2, faces the room at eye level). The other two frames reuse the repository's own `flowers` and `moon` linocuts. A cork rail of blank pinned cards sits above.
- **Window benches** behind both shop windows with an easel print and stacked film boxes. They stay low so the street remains visible.
- Three pendants, a door mat (`rug` row) and the glazed inside face of the shop door.

All objects, colours and layouts are invented. There is no brand name, logo or imported photograph.

## Files

- [shop.py](shop.py) builds the room with the existing `layout.Room`, `Mesh` and joinery helpers. `build_room(anchor)` returns the same geometry for every anchor; only the plan's `door` row changes.
- [anchor.json](anchor.json) is the single world input: door XZ, outward unit vector, approach Y, floor Y and `placed`. It holds the confirmed pose: door plane (−2.056, 0.690, 35.012), landing (−1.966, 0.676, 34.374), floor = sill Y 0.715, outward = (−sin yaw, −cos yaw) for inward yaw −8.053°. The door plane is within 0.1 m of the mapped street face.
- [build_shop.py](build_shop.py) writes `PrintShopPlan.csv` and a floor-plan SVG to `--out`. With `--bake` (Blender 4.3.2), it writes only the CSV and a two-batch `PrintShop.bytes` through the existing flat light bake. [The production pack](../../../Assets/PragueDrive/Resources/Flats/PrintShop.bytes) uses that mode.
- [Runtime/PrintShopDesk.cs](Runtime/PrintShopDesk.cs) records the original counter prototype. The executable uses the production copy under `Assets/PragueDrive/Flats` and its [Unity view adapter](../../../Assets/PragueDrive/Runtime/FlatView.PrintShop.cs).
- [test_shop.py](test_shop.py) checks clearances, the exit and outside view, glow and task light, the photo mount, furniture on the floor, winding, nothing in front of the street wall, determinism and pose independence.
- [Checks/PrintShop](../../../Checks/PrintShop) compiles the production plan, street ground, directory and counter. It walks the door and counter at 30, 60 and 144 Hz and covers the sample, ordering, cancellation, eviction, release callbacks and light-table state.

## Reproduce

From the repository root with NumPy and Shapely, and .NET 8 for the walk:

```sh
python3 -B -m unittest discover -s unity/Tools/Flats/PrintShop
python3 -B unity/Tools/Flats/PrintShop/build_shop.py --out /tmp/printshop
python3 -B unity/Tools/Flats/PrintShop/build_shop.py --bake --out unity/Assets/PragueDrive/Resources/Flats
python3 -B unity/Tools/metadata.py
dotnet run -c Release --project unity/Checks/PrintShop
```

The walk places the plan at the anchor pose. It steers from the arrival to the counter, vitrine, photo wall and light table, checks `FlatPlan.Near` for each, walks back to the door and checks `CanLeave`'s 1.19 m exit reach, and sprints into the side to confirm the walls hold.

The two window openings are an interior reconstruction. The modeled door has opaque glazing. Offline captures cover the street view through both windows and the light table with its task light on and off. A native player run is still needed for the full input, photo-save and audio-device check.

## Counter to both homes

Run `dotnet run -c Release --project unity/Checks/PhotoLoop` with .NET 8. The replay parks on each side, walks through the installed street contacts, crosses the service track from the south and enters the shop. It exercises the sample print, photo selection, cancellation when leaving the preview, two independent orders, changing both home frames and session disposal after seven saves. The test writes small PNG fixtures in its own temporary album.

The replay uses the production walker, flat views, desk, rack, album and map directory. A minimal Unity substitute tracks texture identity and disposal. It cannot verify rendered pixels, live tram timing or physical controller input. In the player, press **T** at the counter, then **Esc**. The wall should show the last confirmed print. Opening the map or camera should also close an unconfirmed preview.
