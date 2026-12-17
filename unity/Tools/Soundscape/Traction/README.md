# Tram traction sound (tasks 359–361)

Listen for the motor on departure, then as power gives way to coasting and regenerative braking. In each offline stereo comparison the first pass is the earlier mix. The new mix starts at 7.89 seconds in the [outbound cabin](../../../../docs/unity/tram-outbound-cabin-ab.mp3), 14.06 seconds in the [return cabin](../../../../docs/unity/tram-return-cabin-power-brake-ab.mp3) and 7.55 seconds [on the platform](../../../../docs/unity/tram-platform-empty-reverse-ab.mp3).

## Game integration

Both coaches now use [TramMotor](../../../Assets/PragueDrive/Sound/TramMotor.cs), an adaptation of the original [procedural study](TramTraction.cs). The existing 120 Hz `StreetTram` tick publishes signed effort along the direction of travel. The motor follows this effort over 110 ms. Accelerating brings out the inverter sidebands, steady speed draws a light current, and regeneration darkens the motor before the friction-shoe sound takes over below 1.2 m/s. The return coach uses a slightly lower carrier and gear pitch.

One oscillator per coach feeds both the localized street sound and its filtered saloon floor. Boarding brings up the floor and reduces the occupied coach's exterior motor to 22 percent of its street gain. The other coach stays audible at its street bearing. The floor follows Road, street sound follows Ambience, and both follow Master and the existing pause and mute fades. Wheel and door sounds, bell, stop request and route timing use their existing controls. An empty reverse draws traction along its actual direction of travel.

At 5 m/s the isolated motor measures −31.9 dBFS on full power, −46.0 dBFS at steady speed and −34.5 dBFS under regeneration. The matched 87.55 s journey through both cabins and the platforms preserved all 5,253 listener poses, coach positions, bell and door states. Its peak moved from −3.9 to −4.1 dBFS. Pause and volume mute reached digital silence. The 30 s outbound film replay rose 0.3 dB in RMS and kept its −8.0 dBFS peak. The sound check also covers both cabins' faders, callback sizes, 16–192 kHz and allocation-free playback with both coaches moving.

From the repository root, replay both coaches and export interleaved 48 kHz stereo PCM16 and a matching pose/event CSV. The journey uses real boarding and alighting on the baked tracks, with a listener cut between the Nádražní platforms.

```sh
dotnet run -c Release --project unity/Checks/Sound
dotnet run -c Release --project unity/Tools/Soundscape/Traction/Replay -- --journey /tmp/traction-current
ffmpeg -f s16le -ar 48000 -ac 2 -i /tmp/traction-current/journey.pcm /tmp/traction-current/journey.wav
```

To render the original hum with the same replay, pass `-p:Root=/path/to/641ec39/unity/Assets/PragueDrive` before the `--` and choose a second output folder. These are managed offline renders. The project was also checked with Unity's C# compiler. The tone choices are authored and the study's references do not give measured audio for this coach.

## Original study

The prototype [TramTraction.cs](TramTraction.cs) proposed a light inverter whine on departure, a magnetic motor tone that follows the drive effort, an unpowered coast and a darker electric-braking tone. It uses procedural synthesis without recordings. The following sections document the original prototype and its test results.

### Starting point

`TramVoice.MixBody` in `Sound/DriveSynth.cs` (main `9be6478`) plays one sine at `67 + 32 × speed` Hz at a fixed 0.041, scaled by `sqrt(speed / 12)`. It depends on speed only. Accelerating, holding speed and braking at the same speed sound identical. Measured on a replayed stop cycle, the old hum's coasting level is only 0.2 dB under cruising, which is the effect of the 12 → 10.8 m/s speed drop. The friction-shoe tone already fades in under braking at low speed and is kept.

`StreetTram` accelerates at 1.18 m/s², brakes at 1.5 m/s² and sets `Braking` whenever its target is below its speed. These are game constants, not measured values. It has no coasting state: speed either rises, holds at the limit, or falls with `Braking` set. The layer supports coasting so a later timetable or driver model can use it. Today the street coaches will play departure, cruise and electric braking.

## Sources: what is documented and what is designed

| Quality | Status | Source |
|---|---|---|
| Prague modernised 315 Tatra T3 cars to T3R.P with TV Progress IGBT traction equipment, replacing resistor control; 4 × 40 kW motors; 65 km/h top speed | Documented (encyclopaedia) | [Tatra T3R.P, Czech Wikipedia](https://cs.wikipedia.org/wiki/Tatra_T3R.P) |
| TV Progress drive described as IGBT pulse control with recuperation (regenerative braking) capability | Documented (enthusiast reference, lists the T3P variant) | [imhd.sk T3 page](https://imhd.sk/ba/vehicle-type-description/20/%C4%8CKD-Tatra-T3?dfpi=42) |
| Inverter-fed induction traction drives emit tonal magnetic noise whose level depends on the switching frequency and pulse pattern | Documented (research listings; full texts not read) | [TU Wien thesis on an inverter-fed tram induction drive](https://repositum.tuwien.at/handle/20.500.12708/78942?mode=full); [HAL hal-01711179 on PWM magnetic noise in induction machines](https://hal.archives-ouvertes.fr/hal-01711179) |
| Prague and Plzeň tram regeneration compared in a 2017 thesis | Listed, not read (host not reachable from this session) | [ZČU repository 11025/27560](https://otik.uk.zcu.cz/handle/11025/27560?locale=en) |
| 1150 Hz carrier, sidebands at carrier ± 2 × stator frequency, fade-out between 5.5 and 11 m/s | Designed | — |
| Gear ratio 7, 2 pole pairs, 17-tooth mesh, 1.4 Hz slip, harmonic mix 2nd and 6th | Designed | — |
| Regenerative braking fading out between 3.2 and 1.2 m/s, friction shoe finishing the stop | Designed (not verified for a Prague car) | — |
| Light cruise load (0.22 of full effort) | Designed | — |

The game's coach is described in [Tools/Tram](../../Tram/README.md) as a cream and red single car. This packet does not claim it is a T3R.P. The table only shows that an IGBT inverter drive with regenerative braking is a reasonable reference for a conventional Prague car. No frequency or level here was measured from a Prague tram.

## Tones (authored)

| Speed | Stator | Carrier sidebands | Gear mesh |
|---|---|---|---|
| 1 m/s | 6.5 Hz | 1137 / 1163 Hz | 55 Hz |
| 4 m/s | 26.0 Hz | 1098 / 1202 Hz | 221 Hz |
| 8 m/s | 52.1 Hz | 1046 / 1254 Hz | 443 Hz |
| 12 m/s | 78.1 Hz | 994 / 1306 Hz | 664 Hz |

The stator's 6th harmonic carries the motor tone at low speed. The wheel turn rate uses the mixer's existing `speed / 2.15` term.

## Drive state

The layer reads only the speed the mixer already eases (37 ms) and `TramExterior.Brake`. It estimates acceleration with a 150 ms smoother and eases the effort with 120 ms, so game frame steps do not reach the tone. Motoring above +0.08 m/s², light cruise between ±0.08 m/s², coasting below −0.08 m/s² without braking, electric braking with `Braking` set above 1.2 m/s².

## Prototype integration on its original base

Base `9be6478`. These are the historical steps for applying the prototype to that revision. The game integration above uses a separate runtime adaptation. From the repository root on the original base:

```sh
cp unity/Tools/Soundscape/Traction/TramTraction.cs unity/Assets/PragueDrive/Sound/
git apply --unidiff-zero unity/Tools/Soundscape/Traction/hooks.diff
python3 unity/Tools/metadata.py --write
```

[hooks.diff](hooks.diff) is a zero-context diff. It replaces the hum line in `TramVoice`, resets the layer in `Silence()` and adds `TramTraction.cs` to the four check and tool projects that compile `DriveSynth.cs`. The layer joins the voice outside the `sqrt(speed / 12)` rolling scale, so departure is audible from the first metre. It stays inside `bodyGain` (in-car attenuation of the occupied coach), the level and pan from `TramExterior` (positional cues), and the `cabin` and `ambience` gains. Bells, request chimes, door sounds and `TramCabinSound` are untouched. Verified in a scratch checkout: applies cleanly, `git diff --cached --check` passes, and the result is identical to the hand-edited tree. `metadata.py --write` adds one `.meta` and reports the references intact.

## Prototype checks

```sh
dotnet run -c Release --project unity/Tools/Soundscape/Traction/Replay
dotnet run -c Release --project unity/Tools/Soundscape/Traction/Replay -p:Root=<patched checkout>/unity/Assets/PragueDrive
dotnet run -c Release --project unity/Tools/Soundscape/Traction/Replay -- --wav --out /tmp/traction
```

The first run checks the layer alone (14 checks) and also runs eight mixer checks when the integration is present. The same suite can target the historical prototype with the second command. `--wav` writes the old and new layer for one stop cycle, +18 dB.

Results on .NET 8, 48 kHz, one stop cycle (stand, depart to 12 m/s, 5 s cruise, 4 s coast at −0.3 m/s², brake at 1.5 m/s²):

| Phase | Effort | New RMS | Old RMS |
|---|---|---|---|
| Depart | 0.97 | −31.5 dBFS | −33.7 dBFS |
| Cruise | 0.26 | −42.6 dBFS | −30.7 dBFS |
| Coast | 0.01 | −52.1 dBFS | −30.9 dBFS |
| Electric braking | −0.78 | −34.7 dBFS | −34.1 dBFS |
| Standing | 0 | silent | silent |

* Layer peak −21.8 dBFS (old hum −26.4). Two departing coaches through the mixer peak at −19.4 dBFS.
* Effort trajectory at 30 and 144 Hz game clocks within 0.045 and 0.027 of 60 Hz; at 44.1 and 96 kHz within 0.001 and 0.008 of 48 kHz. Departure energy in the mixer at 30 and 144 Hz within 0.05 dB of 60 Hz.
* Stereo: outward coach on the left −13.5 dB R/L, return coach on the right +12.4 dB. The two layers add with at most 2.5 × 10⁻⁷ error.
* Phase restart: a direct reset at 8 m/s starts at 0.00016 and steps at most 0.00018 in the first 10 ms. A scene epoch change mid-departure is cut by the existing `Silence()` (step 0.027, unchanged behaviour), then restarts with steps of at most 0.0055 against a steady 0.0113.
* Allocation: 0 B over 60 s of the layer and over 300 mixer callbacks with both coaches moving. Cost about 110–140 ns per sample per coach on this shared container, not a hardware budget.
* With the integration applied, `unity/Checks/Sound`, `unity/Checks/TramCabinSound`, `unity/Checks/MixTransitions`, the RailTyres replay (76/76) and the PassBy tool all pass.

## Prototype limits

* Cruise is now 12 dB quieter than the old hum and coasting is 21 dB quieter, so the street coach at speed is mostly rail noise. That is intentional, but please listen before integrating.
* No Unity editor or player run; checks are offline at fixed clocks.
* The passenger cabin (`TramCabinSound`) keeps its own body hum. Its traction is not yet effort-aware.
* `StreetTram` never coasts, so the coast branch is only exercised offline.
* All tone parameters are designed. A real measurement of a Prague car would be needed to claim a match.
