# Optional precision parking

Tasks 155–157 from [issue #7](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7791220385). A pure C# model, [`Parking/ParkingPlaces.cs`](../../Assets/PragueDrive/Parking/ParkingPlaces.cs), offers three places and scores a park in any of them. The [challenge coordinator](../../Assets/PragueDrive/Runtime/DriveChallenges.cs) starts it when the driver pins a bay and gets within 25 m.

```sh
dotnet run -c Release --project unity/Checks/ParkingPlaces
```

.NET 8, about five seconds. Exit status 1 if any check fails. Output is identical between runs. `PARK_TRACE=1` prints the pose every half second and each contact. The regular CI list includes this suite.

## The places

| Id | Where | Centre x, z | Yaw | Width × length | Direction | Suggested start | Source |
| --- | --- | --- | ---: | --- | --- | --- | --- |
| `radlicka-kerb` | Radlická near Anděl | −200.07, −101.12 | 171.3° | 2.2 × 6.0 m | with traffic, kerb on the right | −199.20, −90.87, yaw 171.3° | [Checks/Parking](../Parking/README.md) space, route station 311 m |
| `pod-devinem-kerb` | Pod Děvínem hill, uphill | −133.61, −1937.45 | −55.3° | 2.2 × 6.0 m | with traffic, kerb on the right | −126.74, −1945.09, yaw −55.3° | Checks/Parking space, route station 2542 m |
| `domovy-sc03` | Ženské domovy south court | −66.281, −409.438 | 261.64° | 2.5 × 5.0 m | either way | −43, −426.15, yaw −100° | [SouthCourt](../../Tools/Smichov/SouthCourt/README.md) bay SC03 |

Yaw is clockwise from north, as `DriveModel`. The kerb places are the gaps behind the game's own parked cars that `Checks/Parking` found. The check re-derives them from `Ground.bytes` and `fleet-collisions.json`: 1.50 m behind the parked car, kerb-side tyres 0.25 m (Radlická) and 0.23 m (Pod Děvínem) off the kerb, and the long kerb edge of the 2.2 m rectangle 0.02 m and 0.00 m inside the kerb. The start is 10 m behind the place centre in the pull-alongside lane, 0.75 m beside the parked row. SC03 is a painted 90° bay, so both nose-in and reverse-in count. Widths and lengths are estimates; whether real parking is allowed at the two kerb places is not known.

Each rectangle is checked empty: 0.62 m (kerb places) and 6.59 m (SC03) from the nearest baked obstacle, and every 0.2 m sample is asphalt or setts.

## The model

`ParkingAttempt.Update(dt, x, z, yaw, speed, contact, paused)` once per frame after `DriveModel.Step`. It uses the live `DriveModel.HalfWidth` and `HalfLength` (0.915 × 2.12 m).

- **Stages.** `Ready` → `Approaching` within 25 m → `Holding` when the whole footprint is inside, within 10° of an accepted heading, below 0.1 m/s and not touching → `Complete` after 1.5 s of hold → `Departed` once the footprint leaves → `Ready` again beyond 30 m. Moving or rolling out during the hold returns to `Approaching` with the hold at zero. No timer, no teleport, no input is taken away.
- **Score**, each 0–100 and averaged: angle (linear to 0 at 10°), position (the smaller of the side and end margins as a share of the slack, doubled, so a centred car scores 100 and a car on a line 0), clean (−34 per contact event, counted on the rising edge), steady (−100 per 5 cm of drift during the hold).
- **Feedback**: `Along`, `Lateral`, `AngleError`, `SideMargin`, `EndMargin`, `Inside`, `FacingReverse`, `HoldProgress`, `Contacts`, and `Cue()` with a short HUD line such as `Back 0.3 m`, `Left 0.3 m`, `Straighten 6° clockwise`, `Hold still 0.8 s`, `Parked · 97`. Left, right, back and forward are from the driver's seat.
- **Time.** Paused or zero-delta frames refresh the feedback only. A frame longer than 0.1 s counts as 0.1 s of hold.
- **Retry and reset.** `Reset()` clears the attempt and keeps `Best`; `ClearBest()` clears both. Departing keeps the last score on screen until the GT is 30 m away, then a new attempt arms on return.

The [HUD](../../Assets/PragueDrive/Runtime/DrivePanel.Challenges.cs) reads the selected bay only. A contact counts for touching an obstacle, a residual impact above 0.01 or leaving the roadway at either kerb place. The test uses wheel centres. SC03 allows its paved entrance apron. The parked score is stored locally on desktop and survives a switch to another pin.

## What runs

The check compiles the production `DriveModel`, `WalkModel`, `DistrictGround`, `FreeDriveMap`, `StreetTram`, `StreetTraffic` and `StreetVehicles` sources unchanged with the baked ground, route, lanes and track, plus the new model. Each frame steps traffic, then `DriveModel.Step`, then the attempt. The GT is placed as `PragueGame.ResetTo` does (walk reset, car reset, `MakeRoom`).

- **Kerb places.** Pure-pursuit pull-alongside in the lane, then the `Checks/Parking` keyboard habit with its learned 60 Hz tuning (full lock, counter-lock 0.55 m early, wheel centred 3.5° before parallel) in manoeuvre mode, then one straight correction leg if the rear axle is more than 0.3 m off.
- **SC03.** The rear-axle waypoints from `Checks/SideStreets/SouthCourt.cs` through the raised gate, reversing in.
- **Matrix.** Each place at 30, 60 and 144 Hz, dry and full rain. At 60 Hz: pause during the hold, roll out during the hold and reverse back, and depart after a success. A deliberate nudge into the parked car ahead at Radlická (60 Hz dry) and Pod Děvínem (144 Hz wet).
- **Synthetic.** Hold timing at 10–240 Hz and with the rate changing every frame, both headings for a bay and one for a kerb space, 0.5 m out, 1.2 m along, 15° off, 30 s of pause, a 5 s hitch, two contact events, departing, re-arming, retry and reset.

## Result on `d19000e`

```
unit  hold completes within one frame of 1.5 s at 10, 30, 60, 144 and 240 Hz; centred park scores 100
unit  mixed 30/144/60 Hz frames complete after 1.514 s
unit  bay accepts both headings (100); kerb space refuses 180° (Straighten 180° clockwise)
unit  0.5 m out: 'Left 0.3 m'; 1.2 m along: 'Back 0.3 m'; 15°: 'Straighten 15° anticlockwise'
unit  30 s paused and a zero delta leave the hold at 1.00 s; a 5 s hitch adds 0.10 s
unit  two touches: contacts 2, clean 32, total 83
unit  depart keeps 100; retry scores 2 completions, best 100; reset keeps best
```

All 29 driven runs pass. Clean parks score 97–100 at the kerb places and 97 at SC03, with no contact, no kerb wheel and at most 8.2 km/h (10.0 km/h while departing SC03). Pausing for 20 s leaves the hold unchanged and the park completes after 1.52 s of unpaused hold. Rolling 1.25 m (kerb) or 1.6 m (SC03) out of the place drops the hold to zero with a `Back` cue; reversing in completes it. Departing keeps the score and re-arms beyond 30 m. Each nudge into the parked car counts one contact (peak impact 0.21 and 0.17) and leaves clean at 66. Rain changed no outcome: the reverse stays under 8.2 km/h.

## Limits

- The [HUD layout](../../../docs/unity/Gt-park.png) was checked offline. Native camera, player input and persistence still need a Windows test.
- SC03 nose-in was tested only in the synthetic case, not driven.
- The drivers are scripted and tuned; a person taps keys less precisely.
- The kerb test uses wheel centres and the surface kind, not tyre width or kerb height.
