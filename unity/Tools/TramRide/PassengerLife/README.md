# Motion in the tram cabins

Both services animate four of their original seated riders. A glance lasts several seconds and eases toward the nearest open door. Riders breathe and lean in the coach’s local frame during braking and turns. The aisle-side forearm rises up to 18 mm when longitudinal acceleration is strong. The services use different seeds and share the same simulation clock.

The tram bake retains the original colored geometry and moves the four whole riders into one skin. Added trousers and shoes support all nine seated riders on the original cushions and deck. Only the four marked upper bodies move. The driver, standing rider, rails, seats, window or aisle cameras and folding doors keep their original geometry and poses.

## Live play and F9

Active play advances the riders’ clock and filtered accelerations at 120 Hz. Photo mode and the map stop the simulation. A photo holds the selected pose and distance fade while the lens pivots. F9 stores both services’ clock, speed, door opening and filtered accelerations with the recorded street fleet. It interpolates within each recorded segment, holds across cuts, and returns to the live clock on exit. Boarding, seat selection, input and weather still use the existing paths.

One shared skin adds one draw per coach. Its four bodies, necks and forearms fade into the static pose over 16–28 m from the occupied cabin. Far views skip pose evaluation after the fade. The two tram channels add 24,192 bytes to the fleet tape at its usual capacity. Warm capture and sampling allocate zero managed bytes.

## Cabin lighting

At blue hour and night, the tram’s two ceiling-light rows add warm diffuse light to the deck, seats, grab rails and people. The light falls off with distance from the measured fixtures and near the edge of the cabin. Both coaches use the same local finish and F9 selects the recorded time-of-day preset. Daylight and overcast keep the original shading. The finish uses the existing shader and draw calls, with no additional textures, lamps or shadow passes.

## Verification

From the repository root, with the existing tram bake dependencies:

```sh
python3 -B unity/Tools/Tram/bake.py --coach-only
PYTHONPATH=unity/Tools/TramRide python3 -B unity/Tools/TramRide/PassengerLife/runtime_fit.py
python3 -B unity/Tools/TramRide/test_tram_ride.py
dotnet run --project unity/Tools/Replay/StreetMotion/Replay -c Release
```

The fit check reads the actual skin, cushions and floor from the production coach. It sweeps 65 combinations of the motion limits and checks 6,825 rays from the three stock eyes towards their nearest doors. The 18 soles contact the deck, the narrowest swept aisle half-width is 0.551 m, and the right-side riders stay at least 0.498 m from the door zones. All six boarding paths and three camera positions remain usable. Pass the previous `Tram.bytes` to `runtime_fit.py --reference` to compare original coach faces and shading. The rebake preserves all 26,030 original faces exactly and adds 3,006 faces in the fixed lower bodies.

The [street replay checks](../../Replay/StreetMotion/README.md) also cover live motion at 30, 60 and 144 Hz, both service directions, deterministic seeks after arbitrary jumps, repeated frozen reads and single-tick resumption. Unity’s Windows Mono and editor reference compiles exercise the skin APIs. The actual interactive Unity session remains unverified.

`passenger_life.py`, `riders.json`, `seats.csv`, `bake_hook.py`, `install.py` and the original `Check` project document the initial study. The current bake is built directly by `Tram/bake.py`.
