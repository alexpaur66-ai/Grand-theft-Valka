# Crossover on a wet night (tasks 254–256)

The crossover gets its own wiper linkages and a seat-only wet screen, fitted to its own windscreen. Nothing here is wired into the game yet. The GT's rain code, shaders, bakes and runtime are unchanged.

## What the contracts say today

- **The crossover glass disappears in the seat.** [CrossoverCabin.cs](../../../Assets/PragueDrive/Cabin/CrossoverCabin.cs) deactivates `body/Glass` when the driver's seat view is active. Seen from the seat there is no glass surface for drops to sit on. [WindscreenWater.cs](../../../Assets/PragueDrive/Cabin/WindscreenWater.cs) needs one, so this tool adds a separate `wetScreen` mesh instead of re-enabling the whole greenhouse.
- **GT rain is hard-wired to the GT.** `WiperDrive.Pane`, `Up`, `Out`, `Contact` and `Arm` are GT constants, and `GtCabin` looks up `fixed/lens` and the `spindleL/bladeL/spindleR/bladeR` parts in `Vltava.bytes`. Only the crank (`WiperDrive.Step`, `Sweep`, `Low`, `High`, `SignedSpeed`) is car-independent. The crossover table below plugs into that crank.
- **The windscreen is one bowed grid.** In `Crossover.bytes` it is 6 rows × 9 columns (80 triangles, 1.02 m²). Every row uses the same fractions of its own half-width: 0.672 m at the cowl and 0.579 m at the header. It rises 0.797 m up a rake with `Up` = (0, 0.597, −0.797), and the crown rises up to 47 mm. [wetcabin.py](wetcabin.py) reads it from the pack every run, so a rebake of the crossover shows up as a stale `--check`.

## Result

| | Driver | Passenger |
| --- | ---: | ---: |
| Pivot (car frame, m) | (−0.050, 0.966, 1.003) | (0.575, 0.951, 0.992) |
| Sweep | 110° | 90° |
| Arm (pivot to hinge) | 0.33 m | 0.33 m |
| Blade | 0.52 m | 0.52 m |
| Share of pane swept | 32.5 % | 26.5 % |

Both arms park pointing to −X along the cowl and rise together on the GT's crank, in tandem like the GT. Together they sweep 58.9 % of the pane. The straight-ahead seat ray meets the glass at pane (x −0.371, s 0.177), inside the driver's arc.

The layout is a deterministic grid search, not a copy of any real car. Its constraints:
- blade tips and inner ends stay 3.5 cm inside the side and top edges of the glass;
- the driver's arc covers at least 90 % of a 0.5 × 0.24 m patch around the sightline;
- the two linkages stay at least 3 cm apart in the pane at every one of 101 sweep samples;
- the passenger arm adds the most area.

**Assumptions** (not measured from any vehicle):
- Sweeps are capped at 110°, the GT's 105° plus one search step.
- The pivots sit 4.5 cm up the glass on the lower band, as the GT's sockets do.
- The blade is a straight 0.52 m lip. On this crown its ends hover up to 10.7 mm off the glass at some angles; the GT check allows up to 28 mm. A bowed lip would close that gap.
- The arm and blade meshes are simple original boxes and discs for checking clearance. They are not production art.

### Seat view, all steering and look poses

Rays from the crossover eye (−0.371, 1.198, 0.247), looking 13° down with a 68° vertical field of view at 16:9. They sample 2 cm cells of the pane against the opaque body and cabin and the steering wheel turned through nine rim angles from −438° to +438°. The rim angle is 12 × the 36.5° full lock. Each pose also uses look yaw −39.8°, 0° and +39.8° (the `CabinLook` limit at 16:9) and look pitch −8° and +5°.

- The straight-ahead sightline is never hidden, at any rim angle.
- 57.0–77.8 % of the glass in view is swept, depending on the look direction. The steering wheel never changes a sample: the rim and spokes stay below the glass from this eye.
- **Parked blades are visible.** Only 21.9 % of the parked linkage vertices are hidden by the bonnet, cowl or dash. Unlike the GT, the crossover's cowl does not hide them. Decide in a render whether that matters. Lowering `PIVOT_S` and rerunning moves them down.
- Body pitch and roll turn the eye and the wipers together (`GtCabin.Aim`), so they do not change these numbers.

## Integration snippet (not applied)

[CrossoverWipers.cs](CrossoverWipers.cs) is generated. It holds 101 mount poses per side in the body frame, as `System.Numerics` types like `WiperDrive.Arm`. To use it, copy it to `Assets/PragueDrive/Cabin/` with a `.meta` file, merge the scratch pack batches into `Crossover.bytes` through `PlayerCar/build.py`, then:

```csharp
// CrossoverCabin: mount once, beside the other parts.
spindleL = Mount("spindleL", Vector3.zero); bladeL = Mount("bladeL", Vector3.zero);
spindleR = Mount("spindleR", Vector3.zero); bladeR = Mount("bladeR", Vector3.zero);
wetScreen = root.Find("wetScreen").gameObject;   // seat only: SetActive(active) in SetSeat

// Each frame, from the same WiperDrive the GT uses (one crank, same drive time).
static void SetArm(Transform spindle, Transform blade, bool driver, float sweep)
{
    CrossoverWipers.Pose(driver, sweep, out var p, out var s, out var h, out var b);
    spindle.SetLocalPositionAndRotation(new Vector3(p.X, p.Y, p.Z), new Quaternion(s.X, s.Y, s.Z, s.W));
    blade.SetLocalPositionAndRotation(new Vector3(h.X, h.Y, h.Z), new Quaternion(b.X, b.Y, b.Z, b.W));
}
```

`wetScreen` UV0 holds pane coordinates (x, s) in metres. The drops need the crossover's own `Pane`, `Up`, `Out` and `Contact`. These are the `Pane` class and `swept` in `wetcabin.py`, with the grid and `up`/`out` in `layout.json`. The second hook is to give `WindscreenWater.Build` a pane description instead of the static GT one. That is a shared-runtime change, so it stays with the integrator.

## Run

From the repository root, with Python 3, NumPy and .NET 8:

```sh
python3 -B unity/Tools/PlayerCar/WetCabin/wetcabin.py --check        # layout.json and CrossoverWipers.cs current
python3 -B -m unittest discover -s unity/Tools/PlayerCar/WetCabin -p 'test_*.py'
dotnet run -c Release --project unity/Tools/PlayerCar/WetCabin/Check
python3 -B unity/Tools/PlayerCar/WetCabin/wetcabin.py --pack /tmp/wet/CrossoverWet.bytes   # scratch PD01, 5 batches, 312 triangles
```

Without `--check` the tool rewrites `layout.json` and `CrossoverWipers.cs`. The unit tests check:
- the glass grid against the pack;
- lip contact from −3.5 to +28 mm, the GT's bounds;
- 2 cm inside the pillars and header at all 101 samples;
- no body skin within 10 cm outward of any vertex;
- linkages 2 cm apart;
- the seat-view figures;
- a wet screen that faces the driver.

The .NET check runs the table on the GT's `WiperDrive` at 15, 30, 60 and 144 Hz. It checks the arm frames, a one-way sweep, both stops, no jumps and parking when dry.

Not run: Unity, the editor and any render. Draw cost is only the scratch pack's 312 triangles in 5 batches. The real cost depends on how the integrator merges them.
