# Hill courts: two quiet corners get a sound (tasks 266–268)

[Tasks 266–268](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7794378040) ask for an original, low-cost procedural sound layer at two quiet spots: by the Na Konvářce gates and on the Ženské domovy court. This folder is standalone. Nothing in `Assets/` changes; [HOOKS.md](HOOKS.md) is the recipe for wiring it into the shared `DriveSynth`.

```sh
python3 -I unity/Tools/Soundscape/HillCourts/survey.py            # rewrite spots.csv (stdlib only, ~2 s)
python3 -I unity/Tools/Soundscape/HillCourts/survey.py --check    # fail if spots.csv is stale
dotnet run -c Release --project unity/Tools/Soundscape/HillCourts/Check                       # 23 checks
dotnet run -c Release --project unity/Tools/Soundscape/HillCourts/Check -- --wav /tmp/walk.wav  # 70 s audition
```

## 266 · Where the ambience is sparse

`survey.py` uses the game's own source positions and the level formulas of the runtime sound code, for the full potential of each local source at a point (a car, tram or talking pair at its nearest position, a full speaking turn):

| Source | Data | Formula copied from |
| --- | --- | --- |
| Passing cars | `Resources/Traffic/Lanes.csv`, nearest lane segment | `PassingCar.cs` `TrafficListener.Hear` |
| Tram | `Resources/Transit/Track.csv` | `DriveSynth.cs` `DriveFrame.SetTram` |
| Garden birds | the two fixed anchors in `GardenBirdSound.cs` | `GardenBirdAt` |
| Parked bus | grille anchor in `ParkedBusSound.cs` | `BusListener.At` |
| Conversations | role 2/3 rows of `Resources/Crowd/Promenades.csv` | `StreetLife.Conversations` |

The broad valley and street bed (`Hill`, `ValleyPan`), generic birds, rain and the distant city clock play everywhere and are left out. Results are in [spots.csv](spots.csv) (`local` is the sum; 1.0 is one source at full level):

| Place | Lane | Cars | Garden birds | Tram, bus, talk | Local |
| --- | ---: | ---: | ---: | ---: | ---: |
| W3 arched gate, Na Konvářce | 12.4 m | 0.34 | 0.98 | 0 | 1.32 |
| E3 gate, Na Konvářce | 7.8 m | 0.52 | 0.99 | 0 | 1.51 |
| W5 log store (new garden source) | 13.3 m | 0.32 | 0.53 | 0 | 0.85 |
| Ženské domovy court path centre | 18.3 m | 0.22 | 0 | tram 0.08 | 0.30 |
| Court-side window (new court source) | 29.1 m | 0.11 | 0 | tram 0.09 | 0.20 |

**Findings.**
- The **Ženské domovy court** is the sparser spot: no garden bird, no talking pair within 14 m, the nearest lane 18–29 m away and the tram track about 60 m. Apart from the street bed, a walker on the central path hears only distant cars.
- At the **Na Konvářce gates** the only local sound is the existing pair of garden birds (`BendBird` 2.1 m from the E3 gate, `GateBird` 3.9 m from the W3 gate leaf). They sing a phrase and an answer every 13–26 s. Na Konvářce is a light lane, so in between a walker there hears mostly the bed. A third voice right at a gate would crowd the birds, so the hill layer sits in the garden behind W3, at the W5 log store, 26.1 m from the W3 gate leaf.
- The "quietest" grid points in `spots.csv` ignore building footprints. Some lie inside houses or the Domovy block and only show the trend away from the road.

## 267 · The layer

[HillCourtsSound.cs](HillCourtsSound.cs) is plain C# in `namespace PragueDrive`, with the same shape as `CityClockSound`: a `HillCourtsListener` built on the game thread from the AudioListener position and right vector, and a `HillCourtsSound` rendered on the audio thread with `MixInto(Span<float>, channels, listener, gain, paused)`.

| Place | Anchor | Reach | What you hear | Phrase | Rest between phrases |
| --- | --- | ---: | --- | --- | --- |
| Garden with the log store, behind the W3 gate | W5 log store, (18.902, −2100.420). Installed geometry from `Smichov/SouthGardens` | 42 m | Split logs dropped onto a stack (woody modes 175–270 Hz with a short click), or slow rake strokes (band-passed noise, 0.32–0.58 s) | 3–7 knocks 0.55–1.65 s apart, or 4–8 strokes 0.9–1.4 s apart | 9–28 s |
| Ženské domovy court | Estimated window 4 m west of the mapped main entrance (OSM node 3808331000), at (−80.58, −373.87) | 30 m | Washing-up through a window: plate rims (1.1–1.5 kHz modes), cutlery, or a mug set down. Low-passed at 1.5 kHz near the window, duller with distance | 4–10 clinks 0.14–0.94 s apart, or 1–2 mugs | 7–24 s |

Choices and conventions:
- **Bus.** Designed to mix into `DriveSynth`'s detail block, which is scaled by the **Ambience** fader (`ambience.Value`), the master fader, the gate and the limiter, like the city clock and GT doors.
- **Space.** 2-D distance and bearing like `GardenBirdAt`/`BusListener`: level `edge² / √(1 + d²/k)` with a hard edge at the reach, pan `±0.75` from the listener's right vector, `l·(1 − pan)`, `r·(1 + pan)`. Inside the GT or a room (`indoor = 1`) the level drops 14.5 dB, the pan narrows and the low-pass falls.
- **Rain** above 0.25 stops new garden phrases but keeps their clock. The kitchen carries on.
- **Pause or a zero gain** freezes both phrase clocks and cuts sounding voices. Resuming continues the same schedule.
- **Teleport.** A listener jump of more than 20 m between callbacks cuts the voices and re-arms both places. **Entering range** or a re-arm waits 2.5–6.5 s before anything plays, so arriving never starts with a clink.
- **Silence out of range** is exact: nothing is added and both schedules are disarmed.
- **No voices, samples or loops.** Every event is synthesised from four decaying modes or filtered noise, with its own random pitch, level and timing. Each place has its own xorshift stream from the constructor seed.
- **Cost.** Eight voices, preallocated. About 0.06 % of one core here for 60 s at 48 kHz. Zero allocations in the steady callback.

## 268 · Checks

`Check/` runs 23 checks without Unity (results in the PR):

1. bearing for both places, source on either side;
2. RMS falls by more than 1 dB at each step out to the reach;
3. exact zero just beyond the reach, at the route start and for a non-finite listener;
4. timing over 10 minutes: first event after the settle time, gaps and events per minute in the designed bounds;
5. rain stops the garden but not the kitchen;
6. bit-identical output for a seed with 128- and 2048-frame blocks, and different output for another seed;
7. onset times within 2 ms at 44.1, 48 and 96 kHz;
8. pause: silent, clock frozen, and the resumed output identical to never having paused; a pause cuts a ringing clink;
9. a 30 m teleport inside the reach cuts the voice and keeps quiet for the settle time; a 1 m step does not;
10. cabin attenuation;
11. peak at 2 m with gain 1 for four seeds, between −45 and −18 dBFS;
12. zero allocations over 2,812 callbacks, alternating places and pauses;
13. 5.1 buffers leave channels 3–6 untouched; mono advances one frame per sample.

`--wav` writes a 70 s walk at +12 dB for auditioning: 35 s south past the window at 1.4 m/s from 40 m north, then a teleport to the W3 gate and a walk towards the log store.

## Measured, estimated and unverified

- **Measured or installed:** lane, track, crowd and bird positions (game data), the W5 log store position (installed geometry), the main entrance node (OSM, via DomovyLife).
- **Estimated:** the window position and height (no window was matched on the baked facade), every sound, level, pitch and rhythm. Nothing comes from a recording or a real household.
- **Not run:** Unity editor or player. The 2-D levels ignore occlusion by houses and the bank. Nobody has listened on a Windows device. Rakes and knocks have no visible gardener; the log store is visible from the W3 steps, but whether the garden source should move behind the summerhouse (W2) is a judgement for the integrator.
