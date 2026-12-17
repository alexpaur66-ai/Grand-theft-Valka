# Grand Theft Valka · Prague Drive

## Unity 6 · Smíchov free drive

Start at **Anděl** and drive the 1974 Vltava GT up to **Pod Děvínem**. The 3.2 km route climbs about 92 metres. Take a side street, try the hill in rain or park and get out to explore.

**[Watch a tour of Ženské domovy, Na Konvářce and Anděl](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Smichov-street-life.mp4)** · 56 seconds · 720p · stereo · [Find each shot in the game](docs/unity/Smichov-street-life.md)

**[Watch the 32-second drive](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Smichov-ascent.mp4)** · 720p, stereo, 9.6 MB · [9 seconds in the rain](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Smichov-blue-hour.mp4) · [Walk through Anděl](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Valka-on-foot.mp4)

[![An orange GT driving past the tram at Zlatý Anděl](docs/unity/Smichov-ascent.jpg)](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Smichov-ascent.mp4)

**Build status** · The repository contains the Unity 6000.3.30f1 project, URP 17.3.0 and baked district assets. The first Windows executable and native playtest still need an activated editor. The [films and stills](docs/unity/Smichov-ascent.md) show the game assets and scripted driving in an external Vulkan renderer.

[Get the source ZIP](https://github.com/alexpaur66-ai/Grand-theft-Valka/archive/refs/heads/main.zip) · [Windows setup](docs/WINDOWS.md) · [Unity controls](unity/README.md) · [Route map](docs/maps/Smichov-drive.pdf) · [Project plan](docs/PLAN.md) · [Team inbox](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7)

### Your first drive

- Press **Enter** and hold **W**. Use **A** and **D** to steer and **S** to brake. Hold **Shift** for low-speed manoeuvres.
- Press **M**, then **Tab**. Click **Dívčí hrady** and press **Enter** to [follow the mint line](unity/README.md#pick-a-destination). The gold line marks the main climb.
- Cycle through the cameras with **C**. In the driver’s seat, press **O** for gloves and **F3** for rain. Turn on the radio with **T** or open the sound mixer with **F2**.
- Stop and press **F** to get out. Walk to a door and press **F** to get back in.

### Three places to revisit

**[Compare nine views from the same cameras](docs/unity/Smichov-revisit.jpg)** · For a draggable comparison with directions, open `docs/unity/Smichov-revisit.html` in your local copy. Keep the matching JPEG next to it.

Since the 56-second tour we’ve added the [view across the Vltava](docs/unity/Na-Konvarce-skyline.jpg), [blue panels in the court](docs/unity/Domovy-court-panels.jpg), [red bus shelters at Na Knížecí](docs/unity/Na-Knizeci-canopies.jpg) and [balconies above the Plzeňská bistro](docs/unity/Plzenska-row.jpg).

Choose a numbered start with the top row of the keyboard. For a side trip, press **M**, then **Tab**. Click a place on the first page and press **Enter** to resume. To search instead, press **/**, type a name and hit **Enter** twice.

| Stop | Where to go | Compare the game art |
| --- | --- | --- |
| Anděl | From **1**, cross the tram tracks on foot when clear. Follow the tables in the windows around the corner of Plzeňská and Štefánikova. | [The corner](docs/unity/Andel-roofline.jpg) · [Dining rooms at dusk](docs/unity/Andel-dining.jpg) · [Zlatý Anděl](docs/unity/Smichov-frontages.jpg) |
| Ženské domovy | From **2**, pin **Ženské domovy**. Turn left off Radlická onto Ostrovského. Park on the right and follow the path to the stone entrance. | [The blue panels](docs/unity/Zenske-domovy.jpg) · [Entrance at dusk](docs/unity/Domovy-doorway.jpg) · [South parking court](docs/unity/Domovy-parking.md) |
| Na Konvářce | From **4**, pin **Na Konvářce south**. Stay on Na Konvářce where the gold route turns right. Stop about 50 m before the pin to explore the gardens. | [Iron gate](docs/unity/Na-Konvarce-gates.jpg) · [Two hillside entrances](docs/unity/Na-Konvarce-doors.jpg) · [South bend](docs/unity/Na-Konvarce-south.jpg) |

These are matched offline renders. The street layout and slopes use [map and elevation data](unity/README.md#what-is-mapped). Shop interiors, garden boundaries, traffic and curb heights include estimates. Compare the [houses](docs/unity/Hillside-windows.jpg), [garage doors](docs/unity/Pod-Devinem-doors.jpg) and [wet-road lighting](docs/unity/Smichov-lamps.png). Listen to the [GT engine](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/GT-intake-AB.mp3) and [indicator relay](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/GT-indicators.mp3).

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) · [Adapted terrain](unity/Tools/Smichov/data/ELEVATION.md) © ČÚZK, 2026 ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)) · Datový podklad © IPR Praha, Budovy 3D ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)) · [Sources and credits](unity/Notices/CREDITS.txt)

## Browser game · Malá Strana

**Desktop edition 1.0.1** &nbsp; · &nbsp; [Driver’s guide](docs/Drivers-Guide.pdf) &nbsp; · &nbsp; [Current plan](docs/PLAN.md) &nbsp; · &nbsp; [Contribute](CONTRIBUTING.md) &nbsp; · &nbsp; [Making the film and album](scripts/reel/README.md)

![A saffron Vltava GT outside the confectioner's on a wet Prague street](docs/illustrations/street.jpg)

Take a 1974 Vltava GT down to the river. Your wife left a roll of film there, a second one is waiting at Kampa and Valka wants to see the prints before the café closes.

Prague Drive is a small, self-contained 3D driving game. Its four blocks, nine intersections and 1,512 metres of roads form an original, fictional district inspired by Malá Strana. You can drive or walk the streets, explore the park, climb the pavilion and visit the shop windows. The bridges and the far bank are scenery. The art is stylized. You can supply personal photographs for the dashboard and messages. The 3D cast uses original generic models.

## Play

Extract either ZIP first. In the complete edition, **Start.html** has the game, two videos, soundtrack, stills and guide. In both editions, **Prague-Drive.html** starts the game directly. Use a current desktop browser with WebGL 2 and hardware acceleration, a keyboard and a mouse. A key press or click enables browser audio. No account or network connection is needed to play.

Choose **Watch film** for a 61-second tour with the original score. Switch to **First drive** for a continuous 29-second run to the film box, with the turn cues visible and the radio off. Both were captured in the engine on a fixed clock. The tour uses edited camera angles. Playing speed depends on your computer. Choose **English** in the video captions menu for sound and music cues. Both movies also include separate WebVTT files.

In **Stills**, select **Play sound tour**. Nine scenes pair photographs with stereo sound made by the game engine. Use the arrows to skip between scenes. Closing the gallery or stopping the tour resumes any music you had playing.

- **Story drive** starts *Last Exposure*. Choose it with the arrows and press Enter. Hold **W** and tap **D** once at each of the first two illuminated turn cues. Leave W held if assist yields to traffic. Release W and brake with **S** in the quay ring.
- **Q** takes one roll straight to Fotografie. **E** adds the stop at the south gate of Kampa. Collect that second roll with E and follow the route to Fotografie. Three prints earn Kampa green.
- Park, press **E** to get out, walk to the green door and press E to collect the prints. **The 30-second clock starts here.** Let the tram pass, cross and sprint north near the curb. Deliver with E at Kavárna. Choose **See the prints** to visit the window. A missed delivery offers **Retry pickup** at the shop.

![First turn and the tram line](docs/illustrations/turn.jpg)

### More ways to play

Press **P** and choose **Drive** for all six modes. The same menu opens the garage, graphics options, audio desk, controls and saves.

| Mode | What to do | What changes |
| --- | --- | --- |
| Story drive | Deliver the film directly or go via Kampa. | One or three prints appear at Kavárna. |
| Photo story | In *Silver on the Vltava*, stop at Stone bridge and Twin spires. Press E and then Enter to keep each view. Park at Kampa’s **east gate** and walk to the projector. | Your slides play on the pavilion screen with the original score. Earn Silver screen. |
| River Duel | Hold W at the start lights. Beat Irena Černá and the number 22 Radlice RS around ten gates. | Win Bohemian night. Recovering holds your car for five seconds. |
| Time trial | On the River Circuit, beat 1:08 for gold, 1:22 for silver or 1:45 for bronze. Matching a time also counts. Recovery during a run costs five seconds. | Any finish earns River racing. Chase your personal best and compare gate splits. |
| Free drive | Mark a road or choose a viewpoint on the map. At Kampa, park by the **north gate** and walk down the path. | Fill the shop windows, print postcards and unlock Kampa green with five photographs. |
| On foot | Start at Fotografie for the delivery sprint. | Practise crossing the tram street and beat your best time. |

You start with six paint colours. Pick any available finish in **Garage**, drag to rotate the GT and scroll to zoom. Press **V** to play the title theme or switch on Valka Radio in the car. In **Audio**, choose **Listen to the record** to play the full stereo mixes. You can balance the engine, city and music independently.

### Keyboard and mouse

| Key | In play |
| --- | --- |
| W / S | Accelerate / brake, then hold to reverse. Walk forward or back on foot. |
| A / D | Steer, tap once for a prompted turn or sidestep on foot. |
| Space / Shift | Handbrake while driving. Use Shift to sprint and Space to interact on foot. |
| E / Q | Interact, enter or exit the stopped GT. Q takes the direct route at the quay. |
| C / B | Cycle chase, high, bonnet and cockpit views. Hold B to look back. |
| Drag / scroll | Orbit and zoom the chase camera. Drag to look around on foot. |
| G / V / N | Horn, radio on or off, next track. |
| M / H | District map and photo mode. |
| T / F | Change weather and switch cinematic lighting. |
| I | Show frame intervals, buffer size and average draws and triangles per frame. |
| X / R | Recover the GT or restart the active mode. |
| P / Escape | Pause or back out of a screen. |

Some touch inputs are available. Keyboard and mouse are the primary controls.

**Photo mode.** Press H at a marked view. Drag to compose, use C to switch available car lenses, then press Enter when the landmark is in frame. Choose 1–4 for Color, Chrome, Silver or Print. F cycles depth of field. Click to focus, use + and − for exposure, 0 to reset, G for the grid and L to change output size. Some controls depend on HDR render target support. For a full-size image, use **Save PNG** before pressing Enter. Large prints reach 2,560 pixels on the long edge, capped at four megapixels. Open M for **View postcards** or **Save album**. A retake replaces the earlier photo.

**Race replay.** From the race results watch the most recent run. Press Space to pause, use the left and right arrows to seek five seconds, C to change the camera, L for half speed, H to save a clean frame, R to replay and Escape to return. Starting another run replaces this film.

**Storage.** Each story has a separate checkpoint. Browser storage also keeps settings, achievements, photographs, exhibition choices and best times. If the browser blocks storage, the current session can still export a file. Use **Saves** and **Export save** before moving the HTML, changing browser or clearing storage. **Load file** shows a summary before replacing progress. Treat each JSON file as personal because it can include the album and slides. Optional dashboard portraits stay in the local browser and are excluded from transfers. Remove them from **Family portraits**.

### Performance and startup

Use **Q** while loading or on the title screen to cycle graphics. Low reduces resolution, shadow work and mirror passes. Under **Options**, adaptive resolution can reduce the drawing buffer on slow frames and restore detail when there is headroom. The photo camera retains full resolution. The game pauses if the browser loses its WebGL context. A save export remains available while the picture recovers.

If local HTML is restricted, open a terminal in the extracted game folder. On Windows, replace `python3` with `py` if needed.

| Download | Command | Local address |
| --- | --- | --- |
| Complete edition | `python3 serve.py` | `http://127.0.0.1:8000/` |
| Game and guide | `python3 -m http.server 8000 --bind 127.0.0.1` | `http://127.0.0.1:8000/Prague-Drive.html` |

Keep the terminal open while playing. Stop the server with Ctrl+C. The complete edition includes an optional local server that supports seeking in songs and videos. If port 8000 is busy, `python3 serve.py --port 0` prints an available address. Returning to the same port each time keeps browser saves together.

## Development

Start with [the shared instructions](AGENTS.md) and [the route plan](docs/PLAN.md). Work on one task per branch and open a pull request. Run `npm run check` to test and package the browser game, then `npm run check:drive` with Playwright and Chromium for the Free drive tour to Kampa.

Use Node.js 24 and npm. No credentials are required.

```sh
npm ci
npm test
npm run dev
```

Open the root route at `http://localhost:3000/`. To make a release, run **npm run package**. It runs the Vite site build, standalone build and a Python 3 standard-library packager. The guide is checked in. No media authoring tools are required for the game ZIP.

| Command | Output |
| --- | --- |
| `npm run build` | Static site in `dist/`. This clears the previous contents of dist. |
| `npm run offline` | Self-contained production file in `dist/offline/Last-Exposure.html`. |
| `npm run package` | Both builds above, loose release files and `dist/edition/Prague-Drive.zip`. |

Run the two separate builds in the order shown. The package command preserves the original offline filename for the development workflow and distributes the same bytes as `Prague-Drive.html`.

### Browser and sound checks

Use a Python environment with Playwright and Chromium. Skip the browser download when a compatible installation already exists. Pass `--chromium` to select another executable.

```sh
python3 -m pip install playwright
python3 -m playwright install chromium
python3 scripts/playtest.py --screens /tmp/valka-checks
python3 scripts/audio-check.py
python3 scripts/graphics-check.py --output /tmp/prague-geometry.json
python3 scripts/edition/check_release.py dist/edition --screens /tmp/valka-launch
```

The keyboard suite serves only the selected HTML. It uses the game’s visible cues, a controlled clock and a reduced number of intermediate WebGL draws. Use `--case` with `kampa`, `direct`, `circuit`, `album`, `park`, `return`, `duel`, `silver`, `saves`, `studio`, `family`, `adaptive`, `collection` or `recovery` to isolate a scenario. The recovery test uses the browser’s WEBGL_lose_context extension.

The graphics check compares the in-game counter against independent WebGL draw and triangle counts. It covers three quality levels, three weather settings, the chase camera and the cockpit. It skips rasterization and advances a controlled clock. The optional JSON report records average and peak geometry counts at the starting position.

The release check starts a temporary loopback server and uses normal animation timing. Pass an extracted complete edition to check both videos, English captions, photographs, sound tour and audio player too. For hardware measurements use **I** while playing on the target device. Counts are per-frame averages over the displayed interval, including intermittent mirrors, shadows and reflections.

## Source map

- `src/main.js`, `world.js` and `startup.js` assemble the scene, simulation and screens.
- `city.js`, `journey.js`, `walk.js` and `mission.js` share coordinates in metres. North is negative Z and Y is up.
- `driving.js`, `assist.js`, `traffic.js`, `duel/` and `race-control.js` govern motion, intersections, rivals and timing. `recording.js`, `director.js` and `replay.js` reconstruct the race.
- `post.js`, `weather.js`, `scatter.js`, `optics.js` and `shutter.js` handle reflections, light, exposure, depth of field and motion.
- `album.js`, `gallery.js`, `screening/`, `checkpoints.js` and `save-file.js` connect photography and persistence.
- `motor.js`, `sound/`, `radio.js` and `stereo/` supply the Web Audio engine, score, ambience and turntable.

The buildings, streets and vehicles use procedural geometry. The Prague print illustrations and wood grain are generated art. The street layout is an interpretation of Prague. Physical reference work, target-device performance, custom character art and independent player testing remain open. See [third-party notices](public/THIRD_PARTY_NOTICES.txt) for the Three.js and font licenses.
