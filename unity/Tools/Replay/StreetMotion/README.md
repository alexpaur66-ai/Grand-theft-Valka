# Street traffic in instant replay

F9 and Xbox LB show the eleven recorded lane cars and both tram services during the same ten-second replay as the player car. Playback uses the recorded route position, wheels, weather, brake lamps, indicators and tram doors. Residents remain hidden and audio pauses. Walking and tram riding retain their live controls.

[See the saloon and tram headlights in replay](../../../../docs/unity/F9-street-motion.jpg). These paired views use recorded actor poses rendered offline.

## Recording and playback

- Each lane keeps its own slot and model ID. The Ostrovského saloon is `m5` and shares audio model 1. The recorded world clock sets the flasher phase and the same view code fits the four wheels to the district surface. The tape interpolates position, the shortest yaw turn, steering and cumulative wheel distance.
- Each coach stores station, door opening, brake, direction and destination state. Its own track and bogie fit determine pitch, lamps, overhead shoe and contact shadow. The reverse coach draws its active beam at the trailing end of the forward-facing shell. Both service beams and their directions follow the replay even while parked. The same sample carries the [riders’ motion state](../../TramRide/PassengerLife/README.md), including idle glances while the coach is stopped.
- Hides, respawns, recoveries and long frame gaps keep separate segments. Sampling holds the previous pose until the cut. Lamps are discrete events and survive thinning. Entering or leaving a car, changing bodies or cycling paint clears both recordings. Travel and recovery during one drive keep the history on each side of the cut.
- The playback code moves view transforms. It never steps traffic, wakes a car or changes tram or walking state. Exiting restores the live view, including tram lights, and the next driving step starts without replay time. The same paired tapes are used after walking and on both vehicles.
- The fleet tape reserves 288,053 bytes for 755 samples in a 12-second window at the 60 Hz design rate. The draw path reads data into two reused arrays. Stationary actors reuse their existing transform and mesh updates.

The [production tape](../../../Assets/PragueDrive/Replay/StreetMotionTape.cs), [capture adapter](../../../Assets/PragueDrive/Replay/StreetMotionCapture.cs) and [F9 wiring](../../../Assets/PragueDrive/Runtime/PragueGame.Replay.cs) are used by the game. The original proposal copies and [`hooks.diff`](hooks.diff) are the study archive for `5c8d8d5`. The replay project now compiles the production sources.

## Verification

```sh
dotnet run --project unity/Tools/Replay/StreetMotion/Replay -c Release
dotnet run --project unity/Tools/Replay/LookBack/Replay -c Release
```

The [recording results](results.csv) compare each sampled model, lamp state, visibility, position, steering and wheel distance against independent snapshots of the live fleet on 600-second replays. At 30 and 60 Hz, the production-rate tape reproduced the drawn positions exactly. At 144 Hz, its largest errors were 0.0734 m along the lane, 0.0035 m across it and 0.0645 m along a tram track. Interpolation smooths poses that the simulation updates at 120 Hz. No out-of-window, visibility, model or lamp mismatches occurred in any replay. Six thousand warmed records and reads allocated zero managed bytes.

The focused tests cover a reverse scrub through an outward tram stop, actual boarding and release before the return coach's empty reverse, the right-hand indicator on saloon `m5`, repeated seeks, night and daylight, the GT and crossover, and re-entry after walking at 91.5 m. The saloon records 764.3 m of wheel travel and the highest lane spans 13.58 m of elevation in one visible run. Thirty seconds of unrecorded time, explicit recovery cuts and offstage/respawn boundaries leave the live state intact. The tests also confirm that seeking and exiting leave the city frozen and that the first live tick receives no catch-up time.

The Unity reference compile passed for Windows x64 Mono and editor assemblies. The headless checks and offline render exercise the recorded states and both light channels. Interactive Unity play remains unverified.
