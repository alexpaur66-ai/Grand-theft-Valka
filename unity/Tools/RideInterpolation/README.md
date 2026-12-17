# Ride interpolation (tasks 197–199, 245–247)

The GT and crossover advance in 240 Hz physics ticks. At 144 Hz, one video frame can contain a single tick and the next frame can contain two. Drawing the latest tick makes the car appear to speed up and slow down, even with steady controls. [RidePresentation.cs](../../Assets/PragueDrive/Simulation/RidePresentation.cs) draws one tick behind the simulation clock and uses the fractional tick to keep the motion even.

## Reproduce the checks

Run from the repository root with .NET 8 and Python 3.

```sh
dotnet run -c Release --project unity/Tools/RideInterpolation
python3 -B unity/Tools/RideInterpolation/make_traced.py --check
python3 -B unity/Tools/RideInterpolation/make_hooks.py --check
python3 -B unity/Checks/StreetFeel/make_prototype.py --check
dotnet run -c Release --project unity/Checks/StreetFeel
dotnet run -c Release --project unity/Checks/StreetFeel -- --wet
```

- The .NET project compiles the production presentation and drive model directly. It reuses the driver, resampling and jolt metric from [StreetFeel](../../Checks/StreetFeel/README.md). The experimental bump stop stays confined to the StreetFeel prototype.
- `make_traced.py` generates a test-only copy of the four DriveModel source files. The copy reports the pose after every tick and exposes the fractional tick. The check compares all four wheels, steering, body, impacts, bumps and controls with the live model on the same inputs. It then compares each presented frame with interpolation between the last two *actual* ticks.
- `make_hooks.py --check` reads the integrated C# files. It checks that every step updates the presentation once, that resets and successful transitions snap it, and that rendering uses the shared pose. The original `hooks.diff` is a historical proposal. To reproduce it against an earlier checkout use `python3 -B unity/Tools/RideInterpolation/make_hooks.py --source /path/to/bff5178 --check`. The runtime already includes the integration.

The allocation check warms the update loop for 100,000 iterations and then measures all two million subsequent calls. Shorter startup runs on .NET 8 intermittently reported a small allocation early in the window. This measures a running loop. It does not establish startup cost or performance in a Unity player.

## Runtime contract

`PragueGame` calls `Advance(Car, dt)` immediately after `Car.Step` with the same time interval. The presentation mirrors the model's 250 ms clamp and fractional-tick rounding. Simulation, road grip, collisions, traffic, signal requests, scoring and control decisions use the current model. The presentation never writes back.

For a single tick the previous pose is exact. For multiple ticks in one frame, the previous pose is estimated along the chord from the last sample. The estimate uses signed speed and wheel radius to restore whole wheel turns during a stall. Yaw and wheel spin wrap across their angle boundaries. Interpolation adds about 2.1–4.2 ms of average latency compared with drawing the latest tick. On a contact or a return to a safe pose, the display immediately shows the resolved pose.

`Snap` clears the presentation clock at a start, recovery, F5 body change, successful exit and re-entry. Walking, the map, photo mode and lost focus hold the car. Changing the driving camera uses the same held pose and preserves the partial tick. The pose carries the full vehicle body ID. A guard catches an unexpected body change, including GT ↔ saloon, or a jump exceeding 0.25 m per tick plus 5 cm.

The shell carries the doors, dashboard and mirrors. Hubs, calipers, steering rim, gloves, shadow, headlight beam, rain mask, sheltered windscreen, spray, skid endpoints and driving and photo cameras use the same presentation. Speed, dials, indicators, sound and braking remain responsive to the current model. The live mirror keeps its own capture cadence.

## Controlled route results

[results.txt](results.txt) records the .NET run on the outbound gold line with a 48.6 km/h cap. The table counts jolts on StreetFeel’s common 60 Hz comparison clock. Each pair compares the latest tick with the presented pose. The last column gives the maximum horizontal and angular errors against the per-tick trace.

| Rate | GT jolts | Crossover jolts | GT / crossover errors |
|---|---|---|---|
| 30 Hz | 0 → 0 | 0 → 0 | 0.38 mm 0.37° / 0.35 mm 0.36° |
| 59.94 Hz | 38 → 0 | 40 → 0 | 0.18 mm 0.19° / 0.24 mm 0.04° |
| 60 Hz | 0 → 0 | 0 → 0 | 0.22 mm 0.20° / 0.19 mm 0.19° |
| 75 Hz | 136 → 0 | 142 → 0 | 0.19 mm 0.20° / 0.18 mm 0.11° |
| 90 Hz | 149 → 0 | 154 → 0 | 0.17 mm 0.09° / 0.16 mm 0.09° |
| 119.88 Hz | 38 → 0 | 38 → 0 | 0.13 mm 0.07° / 0.13 mm 0.02° |
| 120 Hz | 0 → 0 | 0 → 0 | 0.13 mm 0.07° / 0.13 mm 0.07° |
| 143.856 Hz | 112 → 0 | 118 → 0 | 0.12 mm 0.06° / 0.12 mm 0.06° |
| 144 Hz | 90 → 0 | 97 → 0 | 0.13 mm 0.06° / 0.13 mm 0.07° |
| 165 Hz | 117 → 0 | 119 → 0 | 0.12 mm 0.04° / 0.12 mm 0.05° |
| 200 Hz | 108 → 0 | 105 → 0 | 0.12 mm 0.04° / 0.12 mm 0.04° |
| 240 Hz | 0 → 0 | 0 → 0 | 0.00 mm 0.00° / 0.00 mm 0.00° |

The [crossover’s progressive stops](HillBump/README.md) lowered the peak at route metre 2,307.4 from 5.740 to 2.225 m/s² in the 200 Hz run. The highest reference peak on that drive now occurs at metre 2,394.3. It measures 2.554 m/s² in the tick trace and 2.609 m/s² in the displayed pose. The suspension study also measures the downhill return, separately from the outbound table.

The check now compares the peak against the independent trace at the same display instants and one-tick delay. It keeps the limit at the greater of 4 m/s² and 1.25 times that reference. Displayed jolts may exceed neither the tick count nor the reference count. At 144 and 200 Hz the unfiltered control must still fail. These runs use static obstacles. Dynamic traffic and real display timing remain to be checked in the player.

- **Wet driving.** Both 144 Hz wet route runs arrived without impacts. Final position, heading and speed matched the runs without presentation exactly. Maximum horizontal error was 0.13 mm, maximum height error 0.58 mm.
- **Replay.** [WetReplay.cs](WetReplay.cs) drives both vehicles over a synthetic 15 cm step, under a roof and onto a braking strip. It checks sub-tick frames, the wiper clock, recorded poses, wet rear contact patches, an attempted moving swap, stepping out and back in through a usable door, and two stopped body changes with wetness preserved.
- **Discontinuities.** All 467 GT and 440 crossover impact frames showed the resolved pose. Parking while the suspension was still settling removed a potential 1.73° pitch mismatch on foot. The guard caught a deliberately missed body change and a 140 m teleport.
- **Frame pacing.** An irregular sequence with pauses and stalls produced 59 raw jolts and four presented jolts. A repeated run returned the same pose hash. Two million presentation calls allocated zero bytes in the .NET test.

## Player verification

The [Unity compiler check](../Editor/README.md) covers Windows Mono and the Editor assemblies. The Windows smoke run verifies the moving driver's eye and a frozen pose during map and photo transitions. Include `--prague-crossover` to repeat the moving seat check after a body change.

In a player, drive over a kerb and through the garage threshold in rain. Check the view from the seat and bonnet, hold rear view, cycle the cameras and return from a photo. Watch for a one-frame jump in the rim, shadow, tyres or headlight beam. Enable the GT mirror and check its first image after a recovery. Play mode, live rendering and target-device frame timing still need a licensed Unity run.
