# Tram ride from Anděl · feasibility study (tasks 128–130)

`tram_ride.py` measures whether the player can board the Smíchov tram at Anděl, ride it in first person and step off at the far end of the run. It reads only committed bakes and changes nothing in the game. The tram, its stops and the foot system are untouched.

| Input | Used for |
| --- | --- |
| `Resources/Transit/Track.csv` | Stop stations, pose and the speed limits |
| `Resources/Transit/Tram.bytes` | Treads, floor, grab poles, seats, riders, glass and folding leaves |
| `Resources/Smichov/Ground.bytes` | Road and pavement heights, static obstacle boxes |
| `Resources/Smichov/WalkSteps.csv` | Existing walkable step regions |
| `Resources/Traffic/Lanes.csv` | Passing-car lanes, as on main `8c3ec68` |
| `Resources/Crowd/Promenades.csv` | Resident walks and waiting spots |

The script follows the rules in the runtime code. Pose and door timing come from `Transit/StreetTram.cs`: the bogie midpoint, `LookRotation` pitch, a 120 Hz tick and the door smoothstep. Footing follows `Walking/WalkModel.cs` and `WalkContacts.cs`: a 0.225 m rise limit, a 0.30 m terrain spread over ±0.25 m, a 0.28 m walker square, 0.08 m probes, the 2 m district inset and the higher step region under the walker's centre. If those files change, rerun the script.

## Run

```sh
python3 -I unity/Tools/TramRide/tram_ride.py           # writes ride.json and doors.csv
python3 -I unity/Tools/TramRide/tram_ride.py --check   # fails if they are stale
python3 -I -B -m unittest discover -s unity/Tools/TramRide -p 'test_*.py'
```

It needs Python 3 and NumPy. A run takes about 40 s on one core. The tests rebuild the report and compare it byte for byte with the committed outputs.

## Axes

World coordinates are district metres: +X east, +Y up, +Z north. Tram-local coordinates follow the coach root in `StreetTram.Place`. Local +X is the door (right) side, +Y is up and +Z is forward. The origin is the midpoint of the two bogie centres at rail-top height, which is ground plus 0.012 m.

| Stop | Station | Root origin (world) | Yaw |
| --- | --- | --- | --- |
| Anděl (U1040Z1 marker) | 1096 | (−22.186, 0.270, −6.575) | 83.39° |
| Far end of the run | 1255 | (58.115, 0.468, −126.948) | 158.91° |

The far end is the southern hold point of the service. The nearest named road in `Smichov/data/roads.json` is Nádražní, 11–12 m away. The route the GT drives is 137 m away, so the far end is off the free-drive route.

## 128 · Boarding at Anděl and landing at the far end

**Measured coach (from `Tram.bytes`, local metres).**
- **Bottom tread:** top 0.538, outer edge at x 1.2375.
- **Upper treads:** 0.724 and 0.908 (the nosing).
- **Floor:** 0.834.
- **Risers inside the coach:** 0.184 m each, so the walking rule allows them.
- **Doorway:** with the leaves fully open, the clear width is 0.95 m (±0.475 m) over 0.95–2.25 m height. That leaves ±0.175 m for the walker's centre.

**Door cycle (simulated with the StreetTram rules).**
- **Anděl:** the coach stops at 2.108 s. Doors are fully open from 3.508 s to 8.367 s, a 4.86 s window. It departs at 9.917 s.
- **Far end:** it stops at 34.6 s. Doors are fully open from 36.0 s to 40.858 s.

Every right-hand door at both stops has a landing on the pavement. `doors.csv` lists them, and `ride.json` has every field. "Rise" is from the landing to the bottom tread.

| Stop | Door z | Landing (world x, y, z) | Inside (world) | Kerb from body side | Rise | Nearest static box | Resident path |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Anděl | −5.4 | −27.277, 0.342, −9.551 | −27.491, 1.153, −7.643 | 0.78 m | 0.467 m | 7.73 m | 1.02 m |
| Anděl | 0 | −21.917, 0.316, −8.899 | −22.127, 1.104, −7.021 | 0.75 m | 0.492 m | 2.78 m | 1.09 m |
| Anděl | 5.4 | −16.555, 0.286, −8.257 | −16.763, 1.055, −6.399 | 0.73 m | 0.523 m | 1.53 m | 1.15 m |
| Far end | −5.4 | 53.867, 0.571, −122.798 | 55.751, 1.289, −122.070 | 0.88 m | 0.434 m | 1.76 m | 117.6 m |
| Far end | 0 | 55.801, 0.590, −127.840 | 57.694, 1.302, −127.108 | 0.89 m | 0.416 m | 3.90 m | 123.0 m |
| Far end | 5.4 | 57.930, 0.601, −132.807 | 59.637, 1.314, −132.146 | 0.69 m | 0.404 m | **0.26 m** | 128.4 m |

**How each landing was checked.**
- The landing sits 0.07 m past the kerb edge, so the whole walker square is on the pavement.
- It passes WalkModel footing on the real ground.
- It is clear of the coach boxes and of every static box.
- Like `TryExit`, it has at least one free 0.55 m escape leg. All six have three: forward, back and outward.

The far end is usable, so no earlier point was needed. The script can search for one with `earlier_point`. Door 5.4 at the far end lands 0.26 m from a 0.25 m square box at (57.316, −132.143). No traffic lane on main comes within 12 m of the coach anywhere on the run. The nearest is Radlická, 162.9 m away.

**The walker cannot step up unaided.** The rise to the bottom tread is 0.40–0.52 m, and the footing limit is 0.225 m. The 0.69–0.89 m gap to the kerb is road surface 0.13–0.14 m lower than the kerb, so stepping down into it does not help.

**Tested platform solution: walk regions active only during the dwell.**
- **Tiers:** a kerb-to-sill pad in one or two equal tiers, from the body side (local x 1.24) to the kerb edge.
  - Anděl needs two tiers. Doors −5.4/0/5.4 get heights 0.514/0.685, 0.480/0.644 and 0.444/0.601.
  - The far end needs one tier: 0.782, 0.798 and 0.809.
- **Treads:** the coach treads and floor are added as moving step regions.
- **Test:** the walker's full path from the landing to the interior point (local x 0.45, floor) then passes the unmodified footing rule and arrives on the floor height at all six doors. Without the pads the same path fails at all six.
- **Clear of scenery:** the nearest pad comes 0.75 m from a static box. Exact region rows (x, z, halfWidth, halfLength, yaw, height) are in `ride.json` under `pad_test.pad_regions`.
- **Width:** the regions are the 0.35 m centre corridor. Built geometry would be the full 0.95 m doorway width.
- **Not geometry for the GT:** the pads stand in the road. They should exist only while `Doors == 1`, as walk regions, never as solid geometry for the car.

## 129 · Rider pose

The coach has 22 seat cushions. Nine are taken by the baked riders and one is crowded by the standing rider, which leaves 12 free. Riders were told apart from fittings by the fitting colours in `src/tram.js`. Each pose was scored by casting a fan of 78 rays, ±60° yaw by −20° to +5° pitch, at the side window. The score is the share of rays whose first hit is glass, not a fitting, a rider or a closed leaf.

| Pose | Local eye | World eye at Anděl | Window view | Head to nearest fitting | To nearest rider |
| --- | --- | --- | --- | --- | --- |
| **Seated**, right side facing Zlatý Anděl | (0.834, 1.985, 3.882) | (−18.216, 2.220, −6.954) | 92.3 % | 0.402 m | 0.687 m |
| Standing, aisle | (−0.300, 2.484, 1.600) | (−20.609, 2.740, −6.090) | 75.6 % | 0.139 m | 0.598 m |

[Compare the riding positions](../../../docs/unity/Tram-seats.jpg) in offline Vulkan views of the game assets. A right seat facing 78° right and 7° down frames Zlatý Anděl. A left rear position at (−0.834, 1.985, −4.930) with the camera 70° left and 9° down gives a diagonal view through the turn. From the aisle, face 80° left and 9° down. These are suggested angles relative to the coach.

The torso model checks a 0.20 m radius from the top of the cushion to the eye when seated and from floor to eye when standing. Project the triangles that intersect that height band onto the floor and measure their exact distance to the body axis. The selected seated and standing distances to fittings are 0.282 m and 0.255 m respectively. The former standing spot was only 0.105 m from a fitting. No legs or arm reaches are simulated.

- **Seated eye:** 1.985 is the median crown of the nine seated riders minus 0.11 m. That offset is an approximation, not a measurement.
- **Standing eye:** the floor plus the walker's 1.65 m eye height. The overhead clearance is 0.139 m. Rails still cross the view. A handrail above the centre door also limits standing height during boarding.
- **On a bend:** the pose is rigid in the coach frame, so every clearance in this table holds through the bends.

## 130 · The ride against ground, scenery and traffic

These are 20 Hz samples from the Anděl approach to the end of the far-end dwell, 42.4 s of simulated time.

- **Turning:** the sharpest bend is near station 1126.3, at 18.9°/s of body yaw. The largest lateral acceleration is 1.56 m/s², computed as speed × yaw rate at the bogie midpoint. Pitch stays within 0.69°.
- **Floor above the real ground:** under the seated eye, the floor stays 0.840–0.878 m above the baked ground.
- **Scenery:** the closest static box comes 0.37 m from the coach boxes at station 1133.2, on the right (door) side, at (11.203, −16.525). The seated pick is on the right.
- **Traffic:** the nearest of the eleven lanes is on Radlická, 162.9 m away.

## Conditions found before passenger integration

The notes below describe the original service with a separate walker. [The passenger implementation](../Tram/README.md#ride-in-the-carriage) now uses a faded transfer between those pads, a held stop and a body-free observer aboard. For the ride itself, the actual live actor test is [TramRoundTrip](../../Checks/FootTraffic/TramRoundTrip.cs).

1. **The tram stops for a rider:** `StreetTram.Tick` stops dead when the walker body passed to `Step` overlaps the next pose (`candidate.Occupied(in foot.Body, 0)`). A rider inside the coach always does, and `ride.json` confirms it (`rider_body_stops_tram: true`). While aboard, pass `default` as the walker to `StreetVehicles.Step`.
2. **The walker cannot enter the coach:** `WalkModel` treats the tram's three boxes as moving obstacles. Boarding needs the boxes left out for the boarding walker, together with the dwell-only regions above, or a scripted step like `TryExit`/`TryEnter`.
3. **Boarding time:** the doors are fully open for 4.86 s. At 1.68 m/s, the 1.8–2.1 m from the landing to the inside point takes about 1.2 s.
4. **Holding at the far end:** the service restarts only while both ends are more than 145 m from the GT and the walker. After the rider steps off at the far end, the tram holds there until the player walks away. There is no return trip.
5. **Parked GT:** the tram still yields to the parked GT on the rails.
6. The survey includes all eleven traffic lanes and baked promenade paths. Check the live crowd at the moment of boarding and alighting. A Windows playtest is still needed.
