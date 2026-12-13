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

## Record First drive

The second video follows the first 369 metres of Story drive from the usual chase camera. It keeps the interface, traffic, turn cues and the choice at the film box on screen. Use a new output folder for each camera build.

```sh
python3 scripts/reel/first_drive.py "$work/camera/camera.html" "$work/rehearsal" --proof
python3 scripts/reel/first_drive.py "$work/camera/camera.html" "$work/drive"
python3 scripts/reel/drive_export.py "$work/drive" "$work/First-drive.mp4"
```

The rehearsal captures a frame every three seconds. The full take records 24 frames per simulated second at 960 × 540. Both runs use keyboard input, brake at the film box, log the exact input frames in `directions.json` and write a per-frame sound trace in `drive.json`. An interrupted take resumes from the same command with the same camera build. The exporter checks the picture sequence, renders the trace through the game audio engine with the radio off, sets a single gain for the entire take and fades the edges. It then verifies both streams and decodes the movie in full.

## Review the two videos

```sh
python3 scripts/reel/review.py "$work/Prague-Drive.mp4" > "$work/film-report.json"
python3 scripts/reel/review.py "$work/First-drive.mp4" --drive > "$work/drive-report.json"
```

These checks target the two standard exports at their native dimensions and lengths. They check the colour tags, stream timing, picture levels, loudness, true peak, mono playback and fast-start MP4 indexing. Inspect the largest frame changes and long holds in context. The short film has deliberate cuts and fades. First drive is continuous.

## Record the gallery

```sh
python3 scripts/edition/soundwalk.py "$work/scenes"
python3 scripts/edition/tour.py "$work/scenes" "$work/photos/03-After-hours.jpg" "$work/Sounds-of-Prague-Drive.mp3"
```

The nine scenes use the game's Web Audio instruments in a separate listening session. `soundwalk.js` places the listener beside the GT, on the riverbank, on the tram street, in the shop district and workshop, at a race, inside the rainy cockpit and at the pavilion. It stages vehicle paths, tram doors and a pair of projector clicks. The pictures remain still. The engine synthesizes these sounds.

The script records 48 kHz stereo with intercepted browser requests. It stores 32-bit float samples in `raw` and writes short 192 kbit/s MP3s with a fade at each end. It checks decoded duration, true peak, integrated loudness and the relationship between the stereo channels. Use `--only 4` to record Line 22, `--replace` to recreate the raw take, or `--remix` to master existing samples again. Omit `--scenes` below to hide the sound tour.

The second command creates a separate 2:04 listening copy. It joins the original stereo samples before MP3 encoding, puts the nine titles in chapter tags, embeds the After hours photograph and checks each chapter in mono. Players without chapter support can play it continuously. The game bundle uses the individual takes so that listeners can skip among the photographs.

## Assemble the complete edition

```sh
python3 scripts/edition/boxset.py "$work/photos" "$work/albums/Valka-Radio-MP3.zip" "$work/Prague-Drive.mp4" \
  --drive "$work/First-drive.mp4" --directions "$work/drive/directions.json" --scenes "$work/scenes" --output "$work/edition"
python3 -m zipfile -e "$work/edition/Prague-Drive-Complete.zip" "$work/extracted"
python3 scripts/edition/check_release.py "$work/extracted/Prague-Drive-Complete" --screens "$work/screens"
```

The start page uses relative files. It plays the music without a streaming service and draws the waveform from the recording during packaging. The separate FLAC download preserves the masters. The complete bundle carries the MP3 edition to keep its size down. To test the player without writing a ZIP, use `--loose` with an empty output folder. Omitting `--drive` hides the optional second film.

The complete edition includes an optional Python 3 server for browsers that block local HTML. It listens on the loopback interface and serves only the files listed in `scripts/edition/player/serve.py`. Keep that list up to date when changing media filenames. Byte ranges let the browser seek to a video frame or resume a song partway through.

The check opens that server on an available port and a fresh Chromium context. It exercises display sizes, all tracks, track endings, volume handoff, image navigation, downloads, both videos, the synchronized keyboard prompts and a short drive on the natural browser clock. Use `--only player` to retest the extra media or `--only game` to retest the drive. For full keyboard coverage run the scripted cases in the [project README](../../README.md).
