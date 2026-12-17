# SaloonEngine (tasks 395–397)

An original procedural voice for the city saloon: a small four-cylinder heard from the rear. Reading of the brief: the engine is mounted at the back and drives the rear wheels through a four-speed box, so from the driver's seat it is heard through the rear bulkhead and parcel shelf, and from outside it sits at the tail. Nothing here is a recording or a model of a real car; every frequency, gain and time constant is a design choice.

`SaloonVoice.cs` is a mono voice with the same calling pattern as `CrossoverVoice` in `DriveSynth.cs` (`Init`, `Tune` at control rate, `Next` per sample), plus the braking input. It owns no arrays and allocates nothing after `Init`. It reuses the game's `DriveNoise`; its filters are local copies of the DriveSynth state-variable filter and a one-pole.

What it adds over the crossover voice:

* **Imperfect idle.** One lean cylinder (0.84), a slow 0.62 Hz hunt of ±2.2 % plus a random wander, and an occasional weak firing (about one in 22 near idle). Measured off-order energy at 22.5/37.5 Hz: 0.138 of the 30 Hz firing tone; a perfect four would have none.
* **Lift-off.** The charge falls with a 110 ms lag behind the pedal. The gap gives a short intake suck (2.2 kHz band +12.9 dB over the settled overrun), then, with a gear in and above 1.5 m/s, a thin overrun (−10.5 dB under load) with lean burble pops (8 in 3.2 s from 4,500 to 2,600 rpm).
* **Gear changes.** A 0.2 s torque dip and a long-linkage double thud 70 ms apart (+5.2 dB in the 70 Hz band in the 150 ms after 1→2). Selecting reverse adds a short grind; straight-cut reverse whines at 13.5 × crank (+24.9 dB over first gear at 1,500 rpm).
* **Rear engine bay.** A belt-driven cooling-fan rush that grows with rpm² and a light valve-train tick.
* **Driver's seat.** Two one-pole low-passes (560 and 900 Hz) for the bulkhead and shelf, plus body boom from the mount: total −3.2 dB, energy above 2 kHz −19.8 dB, firing tone −2.9 dB against outside at 3,500 rpm.
* **Road bus.** A rear-axle tread band and a faint final-drive tone, slightly rougher under braking.

## Run

.NET 8 SDK, from this folder:

```sh
cd Check
dotnet run -c Release                                   # 34 standalone checks
dotnet run -c Release -- --write ../results.json --wav /tmp/saloon
```

Hooked checks through the game's `DriveSynth` (11 more): copy `unity/Assets/PragueDrive` without `Resources` to a scratch folder, install there, build against it.

```sh
mkdir -p /tmp/hook && (cd unity/Assets && tar cf - --exclude=Resources --exclude='*.meta' PragueDrive) | tar xf - -C /tmp/hook
python3 unity/Tools/Soundscape/SaloonEngine/install_hook.py --assets /tmp/hook/PragueDrive
cd unity/Tools/Soundscape/SaloonEngine/Check
dotnet run -c Release -p:Hooked=true -p:Assets=/tmp/hook/PragueDrive -- --write ../results.json
```

`scenarios.csv` is the input table (time, rpm, pedal, gear, speed, braking; gear steps, the rest interpolates). It is independent of the dynamics packet. The rpm/speed pairs follow design ratios chosen for the clips only (tyre 0.285 m from the #280 head, final drive 4.44, gears 3.80/2.12/1.41/0.96, reverse 3.27); they are not the dynamics profile.

## Clips (`clips/`, 1.1 MB, mono MP3 64 kb/s)

Every segment is loudness-matched to −23 LUFS (mono, BS.1770) with 0.5 s gaps, so absolute level differences are removed; `results.json` has the raw levels.

* `idle.mp3`, `sweep.mp3` (900 → 5,500 rpm in neutral and back), `pullaway.mp3` (1→2→3 with lifts), `liftoff.mp3` (lift at 4,500 rpm in third): outside, then driver's seat.
* `hillstart.mp3` (idle to a full-throttle first-gear hill start, then second) and `brakereverse.mp3` (40 km/h in third, lift, brake to rest, idle, select reverse, back away): saloon outside, crossover outside, saloon seat, crossover seat. The crossover is the game's `CrossoverVoice`, run by reflection with the same inputs. The crossover voice has no braking input.

## Measured (`results.json`, 48 kHz unless stated)

| | |
|---|---|
| Firing pitch | strongest 20–260 Hz peak is a firing order of rpm/30 at 900, 1,800, 3,000 and 4,500 rpm |
| Sample rates 22.05 / 44.1 / 96 kHz | RMS within 0.01 dB of 48 kHz for sweep, pull-away and brake-to-reverse; 100 Hz firing at 3,000 rpm at every rate |
| Level against the crossover voice | part load 3,000 rpm +1.5 dB, full 4,500 rpm −1.5 dB, idle −2.6 dB, coast 2,500 rpm −3.0 dB (`Level` constant 0.19) |
| Voice peak, all scenarios inside and out | −8.5 dBFS worst (hill start, outside), before the mixer and its limiter |
| Loudness, voice alone | −22.0 LUFS hill start outside to −37.0 LUFS idle in the seat (mono, ungated by the game mix) |
| Allocation | 0 bytes over 10 s of `Next`; 0 bytes over 470 hooked `DriveSynth.Render` callbacks of 1,024 frames with shifts and lifts |
| Pause (hooked) | paused output 0.0 peak through the existing mute ramp; largest sample step on resume 0.013 |
| Switching GT ↔ saloon at rest (hooked) | largest sample step 0.006; GT render unchanged when `Saloon` is unset |
| Master taper (hooked) | Master 25 gives 0.12500 of full, as the crossover check expects |
| Determinism | identical renders |

## Integration (`install_hook.py`, not applied)

An anchored installer against main `a845ffa`. Eight anchors in `Assets/PragueDrive/Sound/DriveSynth.cs`, each must match exactly once or nothing is written; it refuses to run twice. `--check` only counts. It adds `public bool Saloon { get; set; }` to `DriveFrame` (a property, so check projects that never set it raise no CS0649), a `saloonMix` ramp and a `saloon` voice that cross-fade in like the crossover (crossover wins if both are set), and copies `SaloonVoice.cs` next to `DriveSynth.cs`. Run `python3 unity/Tools/metadata.py` afterwards for the `.meta`.

Tried in a scratch copy of the full `unity/` tree: the existing `unity/Checks/Sound` suite (with `SaloonVoice.cs` added to its compile list) builds with warnings as errors and exits 0. The caller still has to set `frame.Saloon` from the active car; `DriveFrame.FromCar` is unchanged so this stays independent of the dynamics packet.

## Still needed / not verified

* Unity editor or player: not run. Nothing was listened to on a real output device by the author of this change; the clips are offline renders.
* `Checks/Sound/Sound.csproj` needs `SaloonVoice.cs` in its compile list after integration (a shared file, so left out here).
* Setting `Saloon` from the dynamics profile, and the starter level for this car (it reuses the shared starter one-shot).
* No stereo placement: the voice is mono like the crossover; DriveSynth's existing motor pan for walking applies.
