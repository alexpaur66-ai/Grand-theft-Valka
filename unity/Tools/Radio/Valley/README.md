# Night on the Valley

A fifth original Valka Radio instrumental for a late drive up the hill: a chamber piano with a plucked double bass in a small wooden room. [valley.py](valley.py) composes and synthesizes it from scratch with NumPy and SciPy. It uses no samples, soundfonts, recordings, plugins or borrowed melody, and it does not imitate any artist. The radio cut is track five of the in-car radio, committed as `Assets/PragueDrive/Resources/Radio/05-night-on-the-valley.ogg`. The loop cut is not committed.

## Render

From the repository root, with Python 3, NumPy, SciPy and FFmpeg (ebur128 and libvorbis):

```sh
python3 unity/Tools/Radio/Valley/valley.py --wav /tmp/valley.wav --loop-wav /tmp/valley-loop.wav
python3 unity/Tools/Radio/Valley/valley.py --ogg /tmp/valley.ogg   # encoded exactly like bake.py
```

## Form

E-flat major, 75 bpm, 4/4, 32 bars.

| Bars | Section | What happens |
| --- | --- | --- |
| 1–8 | A | The tune: a climb of a third, then a leap to the ninth. Rolled left-hand chords, bass on 1 and 3. |
| 9–16 | A2 | The tune varied and higher. Eighth-note left hand, a busier bass, a turn through D-flat 9. |
| 17–24 | B | Development in C minor: the opening leap becomes a rising sequence over a walking bass. The loudest part. |
| 25–32 | A′ | The opening two bars return exactly. An A-flat minor turn darkens it, and Bb13 leads straight back to bar 1. |

There are two cuts of the same seeded performance:

- **Radio** (112.000 s, 5,376,000 frames): the 32 bars, then two closing bars on E-flat and a ring-out. Both ends are quiet (within ±64 samples), as the bake's audit requires.
- **Loop** (102.400 s, 4,915,200 frames): exactly the 32 bars, rendered circularly. The string decay and room of bar 32 sound under bar 1, so it repeats without a fade or a seam.

## Measured on this branch

| Cut | LUFS | LRA | True peak | Note |
| --- | ---: | ---: | ---: | --- |
| Radio | −17.9 | 4.7 LU | −4.8 dBTP | Ogg q8 2,335,780 bytes, decodes to 5,376,000 frames |
| Loop | −17.9 | 4.2 LU | −4.1 dBTP | Measured over two passes |
| Existing album, for comparison | −17.8 to −18.0 | 1.8–6.2 LU | | Ogg files in `Assets/PragueDrive/Resources/Radio` |

Radio cut: left/right correlation 0.79, channel balance within 0.7 dB, mono fold-down 0.5 dB quieter. Rendering takes about 14 s CPU for the radio cut and 11 s for the loop, with a peak of about 1.1 GB of memory, on a four-core cloud container. Playback cost in the game is the same as for the other four tracks: one streamed stereo Vorbis clip.

PCM SHA-256 from this container (NumPy 2, SciPy, FFmpeg 7): radio `4dff5d354afa8b5debc54ae4669ca30474ac9d695ce18cbfab8a9be092fc539d`, loop `057cee5d2969776fce9d2a376683c8cbc1eff82bfeac9cc97b084090a757a89b`. As with the other masters, other library versions may change the last bits. The test checks that two renders in one environment are identical.

## Checks

```sh
python3 -m unittest discover -s unity/Tools/Radio/Valley -v
```

Eleven tests (about 50 s): score bars and chords, the A′ return and the new harmony in B, seeded arrangement, exact durations, two identical renders, the loop join (the wrap step is below the track's 99th-percentile sample step and the last 50 ms is not faded), quiet radio ends, −17.9 ± 0.5 LUFS and ≤ −1 dBTP for both cuts and against the album, stereo balance and mono fold-down, the bake's Vorbis recipe decoding to the exact frame count, and the render budget.

## Import recipe

The radio cut is wired in as track five (tasks 221–223). To regenerate it:

```sh
python3 unity/Tools/Radio/Valley/valley.py --wav /tmp/valley.wav
python3 unity/Tools/Radio/bake.py --valley /tmp/valley.wav
```

`bake.py` holds the track as `VALLEY` with its frame count (5,376,000) and PCM hash. `--valley` encodes and replaces only `05-night-on-the-valley.ogg`, with `-bitexact -map_metadata -1 -c:a libvorbis -q:a 8`, and audits length, tags, quiet ends, loudness and peak. The clip imports like the other four: stereo, Streaming, Preserve Sample Rate, Vorbis quality 85%. `CarRadio` lists it fifth, after Radlice Redline, so the album wraps from it back to Blue Hour on Kampa.

The loop cut is for a place that wants the music to repeat without the album fades, such as a parked or menu state. It would need its own clip and a looping AudioSource.

## Limits

- The integrator rendered and listened to it and approved it for the in-car station. The checks measure level, form and joins, not whether it sounds good.
- No Unity editor or player ran. Import, streaming and the join were not heard in the game.
- The piano and bass are simple additive models. They will sound synthetic next to a recorded instrument.
