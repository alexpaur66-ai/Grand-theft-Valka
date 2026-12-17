# Valka Radio

The radio plays five original Prague Drive instrumentals. The four tracks from the downloadable album play first. The first pair uses the in-game instruments. The second pair uses the Silver and Radlice studio synthesizers. Night on the Valley is the fifth radio track, composed and synthesized from the [Valley score and instrument source](Valley/valley.py). The bake passes raw 48 kHz stereo PCM to libvorbis at quality 8 and retains the music fades.

## Rebuild

Use Python 3 and FFmpeg with ffprobe, libvorbis and the ebur128 filter. From the repository root, render the WAV masters with [master-soundtrack.py](../../../scripts/master-soundtrack.py), following its dependency notes. Point the bake at the resulting masters directory.

```sh
python3 scripts/master-soundtrack.py --output /tmp/valka
python3 unity/Tools/Radio/bake.py --masters /tmp/valka/masters
```

`--masters` writes only tracks 1–4. Track five has its own input, so rebuilding it never touches the album clips:

```sh
python3 unity/Tools/Radio/Valley/valley.py --wav /tmp/valley.wav
python3 unity/Tools/Radio/bake.py --valley /tmp/valley.wav
```

The radio cut's PCM SHA-256 is `4dff5d354afa8b5debc54ae4669ca30474ac9d695ce18cbfab8a9be092fc539d` with NumPy 2.5.3 and SciPy 1.18.1. A different render is reported, not rejected. The committed `05-night-on-the-valley.ogg` (SHA-256 `09a7b7749372824c416cf26cb023ad790da8ffd294ba08387968a7675a26c739`, 2,335,780 bytes) was encoded with FFmpeg 6.1.1 and libvorbis 1.3.7, and two bakes gave identical bytes. `python3 -m unittest discover -s unity/Tools/Radio/Valley` checks that the render bakes to exactly the committed file.

For the exact album input, use `python3 unity/Tools/Radio/bake.py --masters /path/to/Valka-Radio-FLAC.zip`. The reference archive SHA-256 is `70f1bfa3ee3cf5dfdfe9cb26c3555e1c3fe2688412035bdd6ab2d7512ab1291f`. The script checks the decoded PCM hashes for the four archive members. It reports differences for fresh WAV renders, which may vary with browser and DSP versions. The committed encodes used FFmpeg 7.1.5.

## Verify

```sh
python3 unity/Tools/Radio/bake.py
python3 unity/Tools/metadata.py
```

The audio check prints file hashes and checks decoded frame counts, tags, quiet endpoints, integrated loudness and true peak. Each frame contains a left and right sample.

| Order | Track | Frames | Seconds | LUFS | dBTP |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | Blue Hour on Kampa | 3,900,000 | 81.250000 | −17.9 | −2.0 |
| 2 | Last Tram Home | 3,473,333 | 72.361104 | −17.9 | −2.0 |
| 3 | Silver on the Vltava | 5,952,000 | 124.000000 | −17.8 | −4.7 |
| 4 | Radlice Redline | 4,704,000 | 98.000000 | −18.0 | −5.1 |
| 5 | Night on the Valley | 5,376,000 | 112.000000 | −17.9 | −4.8 |

One lap is 487.611104 seconds of music before buffering. Night on the Valley ends the lap, then the playlist returns to Blue Hour on Kampa. [Playback and controls](Playback.md)

Unity imports stereo with Streaming, Preserve Sample Rate and Vorbis quality 85%. Budget for another lossy encode during import. The table measures the checked-in Ogg files. Verify sample counts, levels and handoffs between clips again in the Windows player.
