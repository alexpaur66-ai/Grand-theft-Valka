# Anděl print shop (tasks 212–214)

A fictional, enterable photo print shop for the Anděl end of the district. This folder holds the interior only. The street door pose is a single configurable anchor and is **not placed yet**: the integrator is choosing the reachable shopfront and will send the transform. Exterior display, bakes and integration stay with the integrator.

## What is inside

Local frame as in [the flats](../README.md): origin at the centre of the street door on the inside face of the front wall, +X right as you enter, +Z into the shop, +Y up, metres.

- **Envelope** 4.6 m frontage × 6.0 m deep × 3.2 m high. A 1.0 m door in the middle with a shop window of 1.25 m either side (sill 0.45 m, head 2.55 m).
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
- [anchor.json](anchor.json) is the single world input: door XZ, outward unit vector, approach Y, floor Y and `placed`. It currently holds a placeholder pose with `placed: false`.
- [build_shop.py](build_shop.py) writes `PrintShopPlan.csv` and a floor-plan SVG to `--out`. With `--bake` (Blender 4.3.2) it also writes `PrintShop.bytes` through the flats' own `encode` and light bake, with the print mount as a second part, exactly like `Flats/build.py`.
- [test_shop.py](test_shop.py) checks clearances, the exit and outside view, glow and task light, the photo mount, furniture on the floor, winding, nothing in front of the street wall, determinism and pose independence.
- [walk_check](walk_check) walks the plan with the game's own `FlatPlan` and `WalkModel`.

## Reproduce

From the repository root with NumPy and Shapely, and .NET 8 for the walk:

```sh
python3 -B -m unittest discover -s unity/Tools/Flats/PrintShop
python3 -B unity/Tools/Flats/PrintShop/build_shop.py --out /tmp/printshop
unity/Tools/Flats/PrintShop/walk_check/run.sh
```

The walk places the plan at the Anděl flat's door pose only because `WalkModel` needs a district position. It steers from the arrival to the counter, vitrine, photo wall and light table, checks `FlatPlan.Near` for each, walks back to the door and checks `CanLeave`'s 1.19 m exit reach, and sprints into the side to confirm the walls hold.

## Integration hooks (for the integrator)

1. Put the chosen pose in `anchor.json` (door centre on the street wall's inside face, outward normal towards the street, pavement `approach` Y, shop `floor` Y) and set `placed` to true. Then `build_shop.py --bake --out unity/Assets/PragueDrive/Resources/Flats`.
2. `FlatPlan` accepts only `Hill` and `City` today. It needs a third key (`PrintShop`) with a name and title, and `FlatVisit` a third plan in `AtDoor`. `FlatView` needs a third pack. `CanLeave` applies the Hill-only stair rule; the shop has no stair, so the generic exit reach applies.
3. Actions in the plan: `exit`, `print`, `lamp` (light table), `counter`, `cameras`. The last two are new place names with no behaviour yet.
4. The front wall leaves openings at x = −0.5…0.5 (door, head 2.3 m) and the two windows above. The exterior shopfront must match those openings; if the chosen frontage differs, change `WINDOWS`, `DOOR_HALF` and `DOOR_HEAD` in `shop.py` and rerun the tests.

## Not checked here

No Blender bake or Unity render was run, so lighting and the look of the room are unverified. The opening alignment with a real façade cannot be tested until the pose exists. The glazed door shows only its inside face; what is seen through it depends on the exterior door model.
