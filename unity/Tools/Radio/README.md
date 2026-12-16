# Valka Radio

The four original Prague Drive instrumentals come from the lossless stereo album. The first pair uses the in-game instruments. The second pair uses the Silver and Radlice studio synthesizers. The bake reads only these four tracks and passes raw 48 kHz stereo PCM to libvorbis at quality 8. This retains the album fades and excludes the film suite, cover images and source tags.

## Rebuild

Use Python 3 and FFmpeg with ffprobe, libvorbis and the ebur128 filter. From the repository root, render the WAV masters with [master-soundtrack.py](../../../scripts/master-soundtrack.py), following its dependency notes. Point the bake at the resulting masters directory.

```sh
python3 scripts/master-soundtrack.py --output /tmp/valka
python3 unity/Tools/Radio/bake.py --masters /tmp/valka/masters
```

For the exact album input, use `python3 unity/Tools/Radio/bake.py --masters /path/to/Valka-Radio-FLAC.zip`. The reference archive SHA-256 is `70f1bfa3ee3cf5dfdfe9cb26c3555e1c3fe2688412035bdd6ab2d7512ab1291f`. The script checks the decoded PCM hashes for the four archive members. It reports differences for fresh WAV renders, which may vary with browser and DSP versions. The committed encodes used FFmpeg 7.1.5.

## Verify

```sh
python3 unity/Tools/Radio/bake.py
python3 unity/Tools/metadata.py
```

The audio check prints file hashes and checks decoded frame counts, tags, quiet endpoints, integrated loudness and true peak. Each frame contains a left and right sample.

| Track | Frames | Seconds | LUFS | dBTP |
| --- | ---: | ---: | ---: | ---: |
| Blue Hour on Kampa | 3,900,000 | 81.250000 | −17.9 | −2.0 |
| Last Tram Home | 3,473,333 | 72.361104 | −17.9 | −2.0 |
| Silver on the Vltava | 5,952,000 | 124.000000 | −17.8 | −4.7 |
| Radlice Redline | 4,704,000 | 98.000000 | −18.0 | −5.1 |

Unity imports stereo with Streaming, Preserve Sample Rate and Vorbis quality 85%. Budget for another lossy encode during import. The table measures the checked-in Ogg files. Verify sample counts, levels and handoffs between clips again in the Windows player.
