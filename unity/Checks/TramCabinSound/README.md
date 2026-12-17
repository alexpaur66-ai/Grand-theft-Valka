# Tram cabin sound · tasks 161–163

`Assets/PragueDrive/Sound/TramCabinSound.cs` provides the original passenger sound for the Anděl service, with coach body resonance, light wheel clatter, a firmer strike as each axle passes a mapped way joint, a soft flange hiss and body groan in bends, and a two-tone stop-request chime. It uses no recordings, sampled voices or speech, and adds no sound files. The [game mixer](../../Assets/PragueDrive/Sound/DriveSynth.cs) combines it with the door motors, street sounds and bell.

## Run

```sh
cd unity/Checks/TramCabinSound
dotnet run -c Release                          # study + 28 checks; fails if TrackFeatures.csv is stale
dotnet run -c Release -- --write               # rewrite TrackFeatures.csv after Track.csv or StreetTram changes
dotnet run -c Release -- --wav /tmp/tram.wav   # 115 s preview: southern start to the Anděl doors (do not commit)
```

Needs the .NET 8 SDK. No Unity editor or player was run for this change.

## 161 · Study of the Anděl track

`TrackFeatures.csv` is generated from committed data only: `Resources/Transit/Track.csv` (1266 one-metre rows), `Resources/Smichov/Ground.bytes` for rail height (ground + 0.012 m, as `StreetTram.Road`) and speeds from the real `StreetTram` service stepped at 60 Hz with the GT parked away from the rails. `speed_to_andel` is the peak on the leg from the southern start to the Anděl stop, `speed_from_andel` on the leg from Anděl to the far end. `axle_ms` and `bogie_ms` are the gaps between wheel strikes at that speed.

**Axle layout.** From the trucks in `src/tram.js`: bogies at ±3.35 m, axles at ±0.76 m within each, so axles at −4.11, −2.59, +2.59 and +4.11 m. One joint gives four strikes with gaps of 1.52 m, 5.18 m and 1.52 m of travel.

**Way joints.** The five interior points where `Tools/Tram/bake.py` joins mapped OSM tram ways. Each lies 0.00–0.03 m from the track. They stand in for turnouts or crossings and are not surveyed rail joints.

| Station | Where | Speed | Strike gaps |
| --- | --- | --- | --- |
| 511.5 | (−125.97, −425.56) | 11.60 m/s towards Anděl | 131 / 447 ms |
| 902.8 | (−201.25, −42.67) | 5.82 m/s | 261 / 891 ms |
| 940.6 | (−176.46, −20.63) | 6.39 m/s | 238 / 810 ms |
| 1105.2 | (−13.25, −5.54) | 4.72 m/s leaving Anděl | 322 / 1097 ms |
| 1147.0 | (19.17, −26.21) | 8.03 m/s leaving Anděl | 189 / 645 ms |

**Bends** (curvature over the 8.22 m between outer axles, at least 4 m tighter than 150 m radius): the sharpest are 918–937 (radius 14.5 m, 4.19 m/s, right-hand), 1126–1150 (16.9 m, 4.79 m/s, right-hand, just after Anděl) and 12–19 (31.3 m, left-hand, at the southern start). The full list is in the CSV.

**Crests and sags** (smoothed rail top standing at least 0.10 m above or below both points 25 m away): one crest at station 588, (−149.66, −353.35), 0.26 m, passed at 9.73 m/s. No sag meets the threshold. All 1266 rows lie on the ground model.

**Plain-track clatter.** There is no evidence of rail-joint spacing on this line, so `JointSpacing` defaults to 0 (welded rail, no periodic joints). Light clatter is a seeded irregular tick about every 1.6 m of travel, which is a design value.

## 162 · Sound and inputs

All tunings are design values, not measurements of a real coach.

| Part | Driven by | Notes |
| --- | --- | --- |
| Coach resonance | `Speed` | Noise through a speed-dependent low-pass into body modes at 58, 117 and 236 Hz. A quiet stopped floor (about −49 dBFS RMS), lower again with doors open. About −27 dBFS RMS at 8 m/s and −25 dBFS at 11.6 m/s. |
| Wheel clatter and strikes | `Station` | Strikes are timed per axle by station, so the gaps follow real travel. Strength rises with speed. Nearer axles to `Seat` are louder. |
| Bend | `Turn`, `Speed` | Starts at 120 m radius, full at 25 m, needs motion. Flange hiss (2.35 and 3.12 kHz) leans to the outer rail, plus a 171 Hz groan. |
| Stop request | `Chimes` | 932 Hz then 699 Hz, 290 ms apart, 6 ms attack and 0.38 s decay with a soft third partial. Peak about −20 dBFS. |

## 163 · What the checks cover

- Stopped against moving: +21.4 dB at 8 m/s; line speed is 2.4 dB above 8 m/s; peak −14.5 dBFS at 11.6 m/s.
- Four axle strikes per way joint with the expected gaps when the game publishes at 10, 60 and 144 Hz into 512-frame blocks.
- A 50 m station jump across a joint adopts quietly.
- Request once: the latch accepts 1 of 3 presses, refuses with the doors open and re-arms once they open. One press gives exactly one two-tone chime.
- Pause cuts every voice, including a chime in flight. Resume and `Reset` do not replay it. Zero or NaN gain mutes.
- 22.05, 44.1 and 96 kHz are within ±1.5 dB of 48 kHz. Mono gets the average, extra channels are untouched, and `Mix` only adds.
- No allocation over 2000 blocks, including chime, pauses, joints and `TramCabinTrack.Turn`.

The preview peaks at −9.0 dBFS (the 11.6 m/s joint at station 511.5) and runs about −25 to −28 dBFS RMS while moving.

## Standalone interface

The following sketch demonstrates the isolated synthesizer. The live integration in [DriveSound](../../Assets/PragueDrive/Sound/DriveSound.cs) also transforms the stereo axes, buffers events and ramps the Road and Master levels. The [full mixer replay](../Sound/TramRide.cs) uses the two passenger camera angles and checks the departure and arrival times.

Game thread, once:

```csharp
var cabinTrack = new TramCabinTrack(Resources.Load<TextAsset>("Transit/Track").text);
TramStopRequest request = default;
```

Game thread, every frame while the player rides (StreetTram members are internal, same assembly):

```csharp
request.Update(tram.Doors);
if (pressedStopButton) request.Press(tram.Doors);   // true = accepted, light the request lamp
var cabin = new TramCabinInput(tram.Speed, tram.Station, cabinTrack.Turn(tram.Station),
    tram.Doors, request.Chimes, seat);               // seat: rider's local z, −7..7 m
// publish `cabin` by value with the other audio frame data
```

Audio thread:

```csharp
var cabinSound = new TramCabinSound(sampleRate, TramCabinTrack.WayJoints);  // once
cabinSound.Mix(data, channels, cabin, mix.Gain(MixBus.Road) * riding, paused);
```

`riding` is 0 when the player is not aboard; that mutes and clears it. Call `cabinSound.Reset()` and `request.Clear()` on a teleport or a new game. The existing `TramDoorSound` and the bell still describe the doors and the exterior. If they are heard from inside, their gain is a separate decision.
