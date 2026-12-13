# Making the film, photographs and soundtrack

These are optional production tools for the **Prague Drive** complete edition. Normal play needs only the game HTML. Run the examples in a shell at the project root. The camera functions exist only in the separate production camera build.

## Prepare the studio

Use Node.js 24, npm, Python 3, NumPy, SciPy, Playwright, Chromium, FFmpeg and ffprobe. FFmpeg needs H.264 encoding with libx264, AAC, MP3 with libmp3lame and FLAC. Chromium can come from the system or the Playwright install. A software WebGL implementation can render the film, although it takes substantial time. Keep the work folder outside `dist` because the site build clears that folder.

```sh
npm ci
npm test
npm run package
python3 -m pip install playwright numpy scipy
python3 -m playwright install chromium
python3 scripts/audio-check.py
work=/tmp/prague-drive-studio
mkdir -p "$work"
node scripts/reel/build.mjs "$work/camera"
python3 scripts/edition/artwork.py "$work/art"
```

The game ZIP uses the illustrated guide checked into `docs`. To update it, run `python3 scripts/edition/guide.py` and then rebuild the package. It reads the in-game photographs in `docs/illustrations`, draws a vector map and checks that each page clears its footer. Check all eight PDF pages after changing fonts or copy.

## Photograph the district

```sh
python3 scripts/reel/stills.py "$work/camera/camera.html" "$work/proofs" --preview
python3 scripts/reel/stills.py "$work/camera/camera.html" "$work/photos"
```

The full run captures nine 2560 × 1440 JPEGs. Four subpixel camera positions sample the same simulation instant, then the still tool averages those samples in linear light. The parked GT also samples a local reflection cube. Use `--only 01-Saffron` to pick a single shot, `--single` for a single-sample comparison or `--replace` to overwrite an existing frame. Keep preview files and full-resolution stills in separate directories.

## Record the film

```sh
python3 scripts/reel/record.py "$work/camera/camera.html" "$work/edit" --preview
python3 scripts/reel/record.py "$work/camera/camera.html" "$work/frames"
```

The preview renders the start, middle and end of each shot. The full film has 1,464 frames at 24 fps. It follows a real assisted drive, advances and samples a River Duel recording, and makes the two slides shown on the Kampa screen. The film uses a fixed clock, edited cameras, weather changes and an edited mix. Real-time performance depends on the device.

`record.py` lists the shot boundaries in `SEQUENCES`. Three views keep the game interface. Other camera angles use the same scene with a clean frame. The tool saves a line of sound information per frame in `sound.jsonl`, plus the lap trace in `lap.json`. If interrupted, run the same full command again with the **same camera build**. It simulates the run from the start, rebuilds the trace and skips JPEGs already on disk. For changed code or camera paths, start in a fresh output folder to avoid combining old and new frames. Use `--shots`, `--first` and `--last` for inspection only. A complete trace is required for the mix.

## Record and mix

```sh
python3 scripts/master-soundtrack.py --output "$work/records"
python3 scripts/reel/effects.py "$work/frames/sound.jsonl" "$work/effects.wav"
python3 scripts/reel/mix.py "$work/records/masters" "$work/effects.wav" "$work/mix.wav" --music "$work/suite.wav"
python3 scripts/reel/encode.py "$work/frames" "$work/mix.wav" "$work/art/end.png" "$work/Prague-Drive.mp4"
python3 scripts/edition/album.py "$work/records" "$work/suite.wav" "$work/art/Valka-Radio.jpg" "$work/albums"
```

*Blue Hour on Kampa* and *Last Tram Home* use the in-game Web Audio instruments. *Silver on the Vltava* and *Radlice Redline* come from their procedural score sources. The master script records all four as stereo WAVs before making the MP3s. The film suite is the instrumental mix of the short film. The album tool attaches the original sleeve, checks decoded audio and packages five tracks plus liner notes in each format.

The effects pass sends vehicle, listener, tram, traffic and weather data through the game’s audio engine. The picture edit also needs timed cues for the film handoff, countdown and projector. The final mix uses stereo automation and peak limiting. The encoder adds the transparent title and fades, checks the picture count, audio format and duration, and decodes the finished movie for errors.

## Assemble the complete edition

```sh
python3 scripts/edition/boxset.py "$work/photos" "$work/albums/Valka-Radio-MP3.zip" "$work/Prague-Drive.mp4" --output "$work/edition"
python3 -m zipfile -e "$work/edition/Prague-Drive-Complete.zip" "$work/extracted"
python3 scripts/edition/check_release.py "$work/extracted/Prague-Drive-Complete" --screens "$work/screens"
```

The start page uses relative files. It plays the music without a streaming service and draws the waveform from the recording during packaging. The separate FLAC download preserves the masters. The complete bundle carries the MP3 edition to keep its size down.

The check opens a temporary loopback server and a fresh Chromium context. It exercises display sizes, all tracks, track endings, audio handoff, image navigation, downloads, the film and a short drive on the natural browser clock. Use `--only player` to retest the extra media or `--only game` to retest the drive. For full keyboard coverage run the scripted cases in the [project README](../../README.md).
