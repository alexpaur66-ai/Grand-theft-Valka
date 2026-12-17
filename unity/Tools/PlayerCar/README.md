# A second player car (tasks 164–166)

This folder compares the five MotorPool street cars with the Vltava GT, picks one to become a second car the player can drive, and builds a player-detail version of it in a scratch pack. Nothing here is loaded by the game. No pack is committed, and no fleet, traffic, physics or view code is changed.

All figures come from the game's own generators and resources. The street cars are rebuilt in memory by [MotorPool/bake.py](../MotorPool/bake.py), which uses the [Fleet](../Fleet/README.md) coach generator. The GT figures are read from [DriveModel.cs](../../Assets/PragueDrive/Simulation/DriveModel.cs) (axle, track, tyre radius, contact box, full lock), [GtCabin.cs](../../Assets/PragueDrive/Cabin/GtCabin.cs) (driver's eye) and `Resources/Car/Vltava.bytes` (body). The cars are fictional, so no figure describes a real vehicle. No Unity editor or player ran for this work.

## Run

From the repository root, with Python 3, NumPy, Shapely and Pillow (as for MotorPool):

```sh
python3 unity/Tools/PlayerCar/measure.py --check      # measurements.json is current
python3 -m unittest discover -s unity/Tools/PlayerCar -p 'test_*.py'
python3 unity/Tools/PlayerCar/adapter.py --out /tmp/playercar/Crossover.bytes
```

`measure.py` without `--check` rewrites [measurements.json](measurements.json). The adapter writes a PD01 pack (17 batches, 7,576 triangles) to the scratch path. It is byte-identical on every run.

## 164 · Measurements

Half-dimensions in metres, car frame +X right, +Y up, +Z forward, origin on the road between the axles. Body extents include mirrors and bumpers and exclude wheels. "Road ahead of bumper" is how far ahead of the front bumper the driver first sees the road, looking straight ahead over the bonnet and fascia from the eye. For the street cars it is measured with the single-sided inner greenhouse removed (see below) and with the adapter's fascia in place. "Lock at liner" is the steer angle at which the inner edge of a front tyre reaches the arch liner. "Radius" is the bicycle-model radius at the rear-axle centre at the GT's 36.5° standstill lock.

| Car | Half-width | Half-length | Roof | Half-wheelbase | Half-track | Tyre | Eye height | Road ahead of bumper | Lock at liner | Radius |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Vltava GT | 0.909 | 2.135 | 1.334 | 1.240 | 0.766 | 0.309 | 1.085 | 3.90 | – | 3.35 |
| Hatchback | 0.864 | 1.899 | 1.450 | 1.163 | 0.685 | 0.291 | 1.153 | 2.66 | 9.4° | 3.14 |
| Saloon | 0.888 | 2.105 | 1.336 | 1.243 | 0.714 | 0.295 | 1.062 | 3.91 | 7.5° | 3.36 |
| Estate | 0.873 | 2.113 | 1.417 | 1.220 | 0.699 | 0.297 | 1.099 | 2.71 | 5.9° | 3.30 |
| **Crossover** | 0.882 | 1.976 | 1.538 | 1.186 | 0.713 | 0.324 | 1.198 | 2.59 | 6.6° | 3.21 |
| Delivery van | 0.890 | 2.072 | 1.709 | 1.294 | 0.719 | 0.299 | 1.327 | 2.78 | 5.7° | 3.50 |

The GT's contact box is half-width 0.915 and half-length 2.12. All five bodies fit inside it.

Findings:

- **The street cars are blind from inside.** Coach.cabin draws a single-sided inner greenhouse 18–25 mm inside the glass, facing into the car, so a street view through one window meets the far wall. From the driver's seat it covers the windscreen: a ray straight ahead hits it within 1.5 m. The adapter keeps it as a separate `innerShell` part that the player view must hide.
- **The arch liners stop the front wheels at 6–9°.** The liner sits at `(track − 0.148) × scale`. Traffic steers to at most 24° and `MotorPool/check.py` sweeps the wheel against the collision box only, so this does not show on the street. The GT steers to 36.5° at standstill.
- **Traffic wheels sit inboard of the arches.** `TrafficView.Rig` places every hub at half-track 0.680. The bodies draw their arches around hubs at 0.685–0.719. The adapter uses the body's own hub.
- **The saloon is nearly a GT copy in driving terms**: half-wheelbase 1.243 vs 1.240, eye 2.3 cm lower, roof 2 mm higher, road seen 3.91 m vs 3.90 m ahead of the bumper.

## Choice: the crossover

The ranking in `playercar.rank` uses three rules, in order. The body must fit the GT's contact box, so the drive contacts need no new size. The panels must be plain so a material colour can paint them; this excludes the van, whose rear sides carry the lettering of a fictional bakery. Among the rest, the candidate with the largest change in eye plus roof height wins.

The crossover wins by a clear margin (0.32 m combined against 0.18 m for the hatchback). It seats the driver 11.3 cm higher than the GT and shows the road 1.3 m closer to the nose. It has the largest tyre (0.324 m) and the shortest wheelbase, giving a 4% smaller turning radius at the same lock. Its half-wheelbase is 4.4% shorter than the GT's, so handling changes; with per-car values in `DriveModel` (below) that costs no extra work. The weighting is our judgement. The table lets you choose another shape with `adapter.py` by changing `CHOSEN`.

## 165 · Player-detail adapter

[adapter.py](adapter.py) rebuilds shape 3 at neutral pose with the MotorPool code and these changes:

| Part (pack `part`) | Batches | What it is |
| --- | --- | --- |
| `body` | `Paint` | Plain panels drawn in white times the baked shading, so the material colour paints the car. 2,112 triangles. |
| `body` | `Fittings` | Chrome, rubber and lamp housings that were drawn with the paint material. They keep their colours. |
| `body` | `Inserts`, `Glass` | Trim, wheel wells, grille and the fixed glass. |
| `windowL`, `windowR` | one glass batch each | The front door panes, ahead of the B-pillar seam. Lowered by their own height, the top sits at the belt and the bottom stays above the sill. |
| `cabin` | one batch | The MotorPool seats, steering wheel, dash bar and headlining, plus an original fascia board, a two-dial binnacle and a centre column. |
| `driver` | one batch | The seated driver figure only. The passenger is left out. |
| `innerShell` | one batch | The inward-facing greenhouse described above. Hide it when the camera is inside. |
| `front`, `stop`, `turnL`, `turnR` | unlit | The MotorPool lamps unchanged: headlamps, stop strips with the high stop lamp, both indicator sets with mirror repeaters. |
| `wheelFL` … `wheelRR` | one batch each | Wheels centred on their own hub, as in MotorPool. Hubs at x ±0.7128, z ±1.1858, radius 0.3239. |

The front arch liners move inboard from |x| 0.577 to 0.431 m, 10 mm clear of the inner tyre edge at 36.5°. The turned tyre's fore-aft reach (0.319 m) stays inside the arch radius (0.372 m). Nothing is copied from the GT model, its cockpit or its badges. The proportions are unchanged.

## 166 · Tests

`test_playercar.py` runs offline in about two seconds:

- GT reference values are parsed from the C# source (1.24 / 0.766 / 0.309, eye, 36.5° lock).
- Part contract: exact part set, glass and unlit modes, at most 9,000 triangles (the MotorPool per-car budget).
- Winding: every triangle agrees with its vertex normals.
- Determinism: two builds give the same decompressed pack bytes and unique part/name pairs.
- Paint: every `Paint` vertex is neutral; `Paint` has over five times the triangles of `Fittings`.
- Driver separation: the driver's skin colour appears in the `driver` part and nowhere else.
- Contact: every non-wheel vertex lies inside the GT's 0.915 × 2.12 contact box.
- Stance and lock: tyre radius and hub centring, liner clearance at 36.5°, no old liner vertex left at the front, tyre inside the arch opening.
- Sight line: straight ahead is clear, the road shows closer to the nose than from the GT, at least 0.1 m above the eye to the headlining, and the `innerShell` alone blocks the view within 1.5 m.
- Door panes: each lies on its own side, ahead of the B-pillar, and drops clear into the door.

## Game changes needed

None of these are made here. They are listed for whoever wires the car in.

1. **No new contact dimensions are needed** if the crossover keeps the GT's box (0.915 × 2.12). It is 3.3 cm wider and 14.4 cm longer per side than the body. A tight box would be 0.882 × 1.976 plus a margin, which would be new.
2. `DriveModel.Axle`, `Track` and `TyreRadius` are constants. Outside `DriveModel` they are read in `DriveRide`, `GtView`, `GtSkids`, `RailSound` and `StreetShower`; `HalfWidth` and `HalfLength` are read in further files such as `StreetLife`, `WalkModel`, `StreetTraffic` and `StreetTram`. A second car needs per-car values: 1.1858, 0.7128 and 0.3239.
3. `GtCabin.Eye` would become (−0.371, 1.198, 0.247) for the crossover, from the seated figure's eyes. `GtCabin` loads the separate `Cabin/Cockpit` pack; the crossover would use its own `cabin` part instead, or a new cockpit bake. Glove, column and fascia angles in `GtCabin` are GT-specific.
4. `GtView` loads `Car/Vltava` and drives GT part names. The crossover pack has no `doorL`/`doorR` (doors do not open), no `reverse` lamps and no brake calipers. A view must map `front`, `stop`, `turnL`, `turnR`, the window parts and `innerShell`.
5. A resource bake to `Resources/Car/` with its `.meta`, and an entry in `Packs/MeshPack.cs`. Those are shared files and stay with the integrator.
6. Contact shadow: the pack carries none. MotorPool's `contact` patch or the GT's shadow would need scaling to 0.7128 × 1.1858.

## Limits

- The eye point is the eye midpoint of the MotorPool driver figure, not a tuned camera.
- The sight test is one straight-ahead vertical plane. Side and mirror visibility were not measured.
- The fascia and binnacle are simple boxes and discs. There are no gauges that move.
- Window panes are moved straight down in the test; a real drop path would follow the B-pillar lean.
- No Unity editor, player or physics run checked the car.
