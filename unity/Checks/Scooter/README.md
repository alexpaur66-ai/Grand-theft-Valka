# Shared e-scooters (packet N6)

Generic shared e-scooters with no real brand stand at six spots along the drive. On foot, walk up to one and press **E** to unlock it. Ride with **W** (go), **S** (brake; held at a standstill it walks the scooter backwards) and **A**/**D** to steer (the arrow keys work too). Press **E** again at or below about 8 km/h to step off and leave the scooter wherever you are. Drag with a mouse button to look around; the view settles forward again. Nothing is saved between launches. There is no police response.

**Every position, price and physics number here is a design value.** None comes from a real operator, tariff or scooter.

## Design values

| What | Value |
| --- | --- |
| Unlock | 20 Kč, paid at once |
| Riding | 5 Kč per started minute, paid when the ride ends. A new minute only starts if the wallet still covers it; otherwise the ride ends and the scooter is left there. |
| Top speed | 20 km/h on asphalt and pavement, held on the flat and downhill. 15 km/h on setts, 12 km/h on gravel, 8 km/h on grass. |
| Motor | 1.6 m/s² from a standstill, then power-limited (4.5 W/kg). About 7 s to 20 km/h on the flat; a 12 % hill holds it to about 12 km/h. |
| Brake | 4 m/s² |
| Size | 0.6 × 1.2 m box, 0.9 m wheelbase, 0.2 m wheels, bar at 1.08 m |
| Kerbs | The front wheel climbs a step up to 0.15 m (the three kerbs measured in `Ground.bytes` on Plzeňská and Křížová were 0.14 m) and loses speed doing it: 20 → 15 km/h. Anything over 0.04 m needs a run-up of at least 0.9 m/s (3 km/h). It rides off a drop of up to 0.32 m. Higher steps stop it. |
| Crash | Hitting a wall, a post, a standing car or a too-high step faster than 4.2 m/s (15 km/h) throws the rider off. Slower, it bumps and stops. At a shallow angle it glances off and runs on along the wall. |
| Hit by a car | Any car moving faster than 0.8 m/s that touches the scooter knocks the rider off, whoever moved into whom. |
| Fall | The view topples to the ground in 0.45 s, stays down, and the walker stands up beside the scooter after 2.2 s. The scooter lies on its side until someone stands it up again (E, a new unlock). |
| Livery | A made-up plum and warm-white two-tone with no name or logo |

## Docks

Six spots, 14 scooters, standing side by side 0.75 m apart along the street. They were picked by scanning `Ground.bytes` near these route stations for flat, clear pavement with no obstacle within 0.9 m. They are not any operator's real parking spots.

| Dock | Position (x, z) | Scooters |
| --- | --- | --- |
| Plzeňská at Anděl | (-29.7, 6.8) | 3 |
| Plzeňská, west | (-117.7, -5.7) | 2 |
| Radlická | (-148.2, -391.1) | 2 |
| Křížová corner | (121.6, -1014.2) | 3 |
| Křížová | (149.6, -1528.4) | 2 |
| Na Konvářce | (92.6, -1817.7) | 2 |

## How it works

- `Vehicles/Scooter/ScooterModel.cs` is the physics, Unity-free, at a fixed 120 Hz: speed-limited motor, brake, bicycle steering (30° lock at a standstill, 9° at 20 km/h), the front wheel taking kerbs, and boxes for the `Ground.bytes` obstacles and the live traffic boxes (`StreetVehicles.Boxes`). It never moves into a car, so an overlap at the start of a frame means a car moved into it.
- `ScooterFleet.cs` holds the docks, the scooters, the fare and one ride at a time.
- `ScooterView.cs` builds one small mesh in code (deck, wheels, stem, bar, lamps) and draws every scooter with it, on `Shaders/PragueSurface`.
- `ScooterRunner.cs` is created by `Runtime/PragueGame.Scooter.cs` after the scene loads (not in Smoke or batch runs, not with `--prague-smoke`). It runs after `PragueGame.Update` (execution order 100) and draws the unlock prompt and a small ride panel (speed, minutes, fare so far).
- `PragueGame.cs` is **not** edited and no hook is needed. While riding, the player stays "on foot" for the rest of the game: after the game's own walking step, the bridge moves the walker to the scooter (`WalkModel.Arrive`) and places the camera. Traffic, the crowd, signals, the guide and the minimap therefore all see the rider where the scooter is.
- If the game takes the player elsewhere while riding (into a car, a flat, a tram, onto a bench, or a travel/recovery jump), the scooter is left standing where it was and the ride is paid.
- E is shared with the other foot actions. The scooter offers itself only where nothing else wants E: no door, bench, flat, tram, locker, crossing button, own car, parked car (#405) or kiosk (N4) within reach. Stepping off with E follows the same rule.
- Off-switch: `PragueGame.SharedScooters = false`.

## Key map

`keymap-rows.diff` (in this folder) updates `unity/Tools/KeyMap/keymap.json`: the line counts for W, S, A, D, the four arrows and E, and the action text for W, S, A, D and E on foot. It was made against main c5c36fa. Until the integration officer applies it, `python3 unity/Tools/KeyMap/keymap.py check` reports the new reads. With it applied, the check and `test_keymap.py` pass. No new key is used.

## Known limits

- Keyboard only. The pad's sticks and buttons are read inside `PragueGame.cs`, which this packet may not edit.
- Pedestrians are not knocked down by the scooter. The crowd is given the walker's body, which sits where the scooter is; whether residents get out of the way in time at scooter speed needs the PC check.
- Riding slowly past a parked car shows its break-in prompt (#405 does not know about the scooter). E there starts the break-in, not stepping off; once you are in the car, the scooter is left standing.
- Riding past a kiosk (N4) shows its prompt, and E there buys a snack rather than stepping off.
- No scooter sound yet.
- A topple of the view, not a ragdoll. The W2 ragdoll (#434) has merged, but it drives crowd residents' rigs (`StreetLife.Resident` and `Stride`), and the first-person player has no drawn body to fall. Showing the rider as a ragdoll would need a third-person body and camera for the fall; `ThrowRider` in `PragueGame.Scooter.cs` is the place to start it.
- Traffic brakes for the walker, so cars rarely hit a rider who stays in a lane. Hits mostly happen when the rider cuts into a moving car.
- Not compiled in the Unity editor. The Unity-side files compiled with no errors against the UnityEngine 2021.3 reference modules (NuGet `UnityEngine.Modules` 2021.3.33) with stubs for URP types, which is a different editor version from the project's.

## The check

`dotnet run -c Release --project unity/Checks/Scooter` compiles the production `ScooterModel`, `ScooterFleet`, `Wallet`, `DistrictGround` and `FreeDriveMap` unchanged and checks:

- every dock on the real ground: on pavement, clear of obstacles, a walker can stand within reach, level;
- unlock, ride 30 s along Plzeňská, brake, step off beside the scooter, the scooter is offered again where it was left and unlocks again; too little money refuses the unlock and charges nothing;
- the 20 km/h cap on the flat, with the throttle open down a 20 % hill and coasting down it; a 12 % hill slows it; setts hold 15 km/h; walking it backwards;
- kerbs: a 0.14 m kerb climbed at 20 km/h, refused at 2 km/h, a 0.03 m lip at 2 km/h, a 0.30 m step at 9 km/h (stop) and at 20 km/h (thrown off), riding off a kerb, and the real 0.14 m kerb on Plzeňská at x ≈ -25.9;
- the fare: unlock plus started minutes, and a ride that ends when the wallet cannot cover the next minute;
- hits: a car at 29 km/h into a standing rider, riding into the side of a crossing car, rolling into a standing car at 5 km/h (bump only), a wall at 19 km/h (thrown) and at 7 km/h (bump), and a 30° glance along a wall;
- a ride from the Anděl dock along the drive route to the start of Křížová with a simple look-ahead rider, on the real ground with its static obstacles (no traffic).

The prompt, the ride panel, the drawn scooters, the rider camera and the fall need the Windows player check.

## PC check

Ride from Anděl to Křížová. On the way: unlock at the Anděl dock, climb a kerb, cut close to a moving car once, step off and on again, and check that the scooters look right standing, ridden and lying.
