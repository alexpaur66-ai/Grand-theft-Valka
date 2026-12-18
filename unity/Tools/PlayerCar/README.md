# Drive the crossover

New sessions start in the crossover ([PragueGame.PresentDay.cs](../../Assets/PragueDrive/Runtime/PragueGame.PresentDay.cs)). Smoke and batch runs still start in the 1974 Vltava GT, which their scripted checks expect. Hold **Space** to stop, then tap **F5** from inside the car to go through the crossover, the city saloon and the GT. If you were holding a pedal, release it before driving away. The selected car stays with you through recovery, travel and walks. The hill challenge still needs the GT.

- **C** cycles chase, high chase, bonnet and driver’s seat. **B** looks back. **I** toggles the [live centre mirror](../Cabin/ReverseView/README.md) in the driver's seat. The crossover has a higher seat, a moving steering wheel, two analogue gauges and a [backlit cluster](../MotorPool/CrossoverCluster/README.md). Both cars have windscreen droplets and animated wipers. Driving gloves are available in the GT. Rain changes grip and tyre spray. The crossover’s separate pane and linkage are described in [WetCabin](WetCabin/README.md).
- **Z** cycles paint while stopped. The crossover starts in River blue and remembers its own finish for the session. Its finish never overwrites the GT preference.
- **F** steps out and gets in at either clear door. Use **E** beside a door, then walk back along the car to let it swing out. A nearby walker, vehicle or wall can limit the opening.
- **Q** and **E** signal, **H** flashes hazards and **L** switches the headlights. Hold **S** to reverse. Check the white rear lights, brake strip and mirror repeaters with **U** photo mode.

The game loads [Crossover.bytes](../../Assets/PragueDrive/Resources/Car/Crossover.bytes) on first selection. [build.py](build.py) combines the [base adapter](adapter.py), [opening doors and lights](exterior.py) and [interior](cockpit.py) into one PD01 resource. The materials reuse the game’s Traffic/Details atlas and Car/Contact shadow. The cabin uses the existing procedural geometry helpers. All vehicle designs are fictional.

All figures come from the game's own generators and resources. The street cars are rebuilt in memory by [MotorPool/bake.py](../MotorPool/bake.py), which uses the [Fleet](../Fleet/README.md) coach generator. The GT figures are read from [DriveModel.cs](../../Assets/PragueDrive/Simulation/DriveModel.cs) (axle, track, tyre radius, contact box, full lock), [GtCabin.cs](../../Assets/PragueDrive/Cabin/GtCabin.cs) (driver's eye) and `Resources/Car/Vltava.bytes` (body). The cars are fictional, so no figure describes a real vehicle. No Unity editor or player ran for this work.

## Recreate the [stereo comparison](../../../docs/unity/Two-cars.mp3)

```sh
dotnet run -c Release --project unity/Checks/Sound -- --two-cars-wav /tmp/Two-cars.wav
```

Each run lasts 13 seconds with a half-second gap. The crossover uses two firings per crank revolution, a load-dependent intake and a softer cabin. The tyre wash and final drive follow ground speed even after the driver lifts off. The gearbox and shift points are shared. Both cars use the same volume, surface and camera timing.

## Run

Run from the repository root with Python 3, NumPy, Shapely, Pillow and .NET 8.

```sh
python3 unity/Tools/PlayerCar/measure.py --check      # measurements.json is current
python3 -B unity/Tools/PlayerCar/build.py --check
python3 -B -m unittest discover -s unity/Tools/PlayerCar -p 'test_*.py'
python3 -B unity/Tools/metadata.py
for suite in Packs Driving Walking GtDoors GtDoorSound GtPaint Smoke; do
  dotnet run -c Release --project "unity/Checks/$suite" || exit 1
done
dotnet run -c Release --project unity/Checks/Route -- --crossover
dotnet run -c Release --project unity/Checks/Route -- --crossover --wet
```

`measure.py` without `--check` rewrites [measurements.json](measurements.json). Run `build.py` without `--check` to regenerate just the game resource. The check compares the decompressed pack. For a scratch version of the base car alone, run `python3 -B unity/Tools/PlayerCar/adapter.py --out /tmp/playercar/Crossover.bytes`. That intermediate version has 17 batches and 7,592 triangles.

## Base model measurements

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

- **The street cars are blind from inside.** Coach.cabin draws a single-sided inner greenhouse 18–25 mm inside the glass, facing into the car, so a street view through one window meets the far wall. From the driver's seat it covers the windscreen. A ray straight ahead hits it within 1.5 m. The adapter keeps this as a separate `innerShell` part. The final build omits it so open doors reveal the actual interior.
- **The arch liners stop the front wheels at 6–9°.** The liner sits at `(track − 0.148) × scale`. Traffic steers to at most 24° and `MotorPool/check.py` sweeps the wheel against the collision box only, so this does not show on the street. The GT steers to 36.5° at standstill.
- **Traffic wheels sit inboard of the arches.** `TrafficView.Rig` places every hub at half-track 0.680. The bodies draw their arches around hubs at 0.685–0.719. The adapter uses the body's own hub.
- **The saloon** has a half-wheelbase of 1.243 vs 1.240, eye 2.3 cm lower, roof 2 mm higher, road seen 3.91 m vs 3.90 m ahead of the bumper.

## Why the crossover

[playercar.rank](playercar.py) first checks body fit and plain panels. This excludes the delivery van, which carries painted bakery lettering. The remaining cars are ranked by the combined change in driver eye and roof height from the GT. The crossover leads with 0.32 m against 0.18 m for the hatchback. Its driver sits 11.3 cm higher than the GT’s. The wheelbase is 4.4% shorter, with a correspondingly smaller turning radius at the same steering angle. The sight distances above refer to the intermediate fascia.

## Base adapter

[adapter.py](adapter.py) rebuilds shape 3 at neutral pose with the MotorPool code and separates the following parts.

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

The game version tapers the underside tray inboard at both axles to clear the tyres. The adjusted wheel arches give an extra 11 mm of clearance under braking on the descent. The front arch liners move inboard from |x| 0.577 to 0.408 m. The virtual steering angle reaches 36.5° at rest. The inside wheel reaches 43.58° because the two front wheels follow different radii. The liner leaves 10 mm beyond the inner edge of the conservative rolling cylinder. The front panes are kept as complete grids, including the upper corners that lean past the B-pillar’s base.

## Final vehicle

| Component | Player model |
| --- | --- |
| Wheel placement | The four hub centres are at x ±0.712785 m and z ±1.18584 m. The rolling radius is 0.32391 m. The same dimensions drive tyre support, banking, pitch, steering, wheel spin, rubber marks, crossing sounds and spray. |
| Handling | The crossover has softer acceleration, with a forward pull coefficient of 5.1 against the GT’s 5.79. It shares the four-speed transmission, engine synth, wet grip, hill hold, slow manoeuvring mode and rear handbrake. |
| Body contacts | Both cars use the same 0.915 × 2.12 m half-extents against walls, traffic and walkers. The level crossover body leaves about 33 mm each side and 144 mm at each end, so swapping requires no repositioning. This horizontal box does not follow body lean or the steered tyres. At full static lock, a tyre shoulder can project about 78 mm past the side. |
| Doors | The front panes, inner trim, handles and mirrors move with the cut panels. Hinges at x ±0.845 m, z 0.765 m swing up to 60°. Door clearance uses the crossover outline and roof height. The glass is fixed in each moving door. |
| Lamps and contact | The door repeaters follow the same signal channel as the fixed indicators. The brake, reverse and front lights have separate renderers. The contact patch follows ground samples. The wheels have no separate brake calipers. |
| Driving view | The eye is at (−0.37065, 1.1982, 0.24705) m. The lens looks down 13° at a 68° vertical field of view. The wheel and needles turn about their own pivots. The 0–120 km/h speedometer and tachometer carry turn, headlight and brake telltales and an amber gear window. The dial backlight brightens with the headlights. The steering rim can obscure the very tips of the lowest ticks. |
| Switch | The game accepts F5 only in driving mode, inside the car, at a combined speed of at most 0.05 m/s including sideways motion and rotation. It keeps the pose, pin, trip, weather and camera mode. It resets the gearbox, pedals, steering, blinkers, wheel phases and suspension contacts. |

## Verification

The adapter tests cover the source measurements, neutral paint, driver separation, pane continuity, wheel stance and inner lock. The exterior and cockpit checks exercise the generated assemblies. [test_runtime.py](test_runtime.py) checks the final resource against the Unity pivots, camera and contact dimensions. The route checks use the selected wheelbase to aim rear-axle pursuit and scale the three-point turn’s approach speed for the same target yaw rate. Their existing contact and stopping tolerances apply to both vehicles.

To check the turning tyres over a full round trip, add `--trace /tmp/crossover.csv` after `--crossover` or `--crossover --wet`, then run `python3 -B unity/Tools/PlayerCar/check_trace.py /tmp/crossover.csv`. The script poses each wheel relative to the tilted body and checks against an inscribed arch radius and the liner. In the 60 Hz dry and wet traces, the tightest radial margin was 8.19 mm under braking on the descent. The smallest inboard margin was 19.49 mm. These are model bounds for the recorded runs. A sharp curb or different steering input can give another pose.

For the [Windows smoke run](../../../docs/WINDOWS.md), append `--prague-crossover` after the output folder or after `--prague-views` if present. The extra sequence follows the timed GT drive. It checks a held pedal, the seat camera, exit, return, pause, photo mode, refusal to swap while moving, recovery and switching back. It produces no extra captures.

In the native player, also try a wet curb, both doors near passing traffic, the moving gauges at night and a switch while parked on Na Konvářce. Check the first-use load time, bonnet clearance, shadows, reflections and text at the target resolution. Offline geometry tests and compile checks cannot verify those views.
