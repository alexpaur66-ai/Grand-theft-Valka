# Grand Theft Valka · Prague Drive

Drive a 1974 Vltava GT through an original district inspired by Malá Strana, Prague. Your wife has left a roll of film by the river. Take it to Fotografie, choose whether to rescue the second roll at Kampa, and meet Valka before the café closes.

This is a desktop-first Three.js game prototype. The compact street network, shops and skyline are fictional. The district has four blocks, nine intersections and 1,512 metres of road. The river, bridges and distant buildings provide scenery. You can walk through the park and up onto the pavilion. Shop interactions take place at street level. The family leads have story roles and the driver uses a generic model. Personal character art is still pending.

## Play your first drive

Open the standalone HTML in a current desktop browser with WebGL 2 and hardware acceleration. Click inside the game or press a key to enable audio. Keep the game tab active.

1. Hold **W**. On the tram street, wait for **D** to light up in the turn cue. Tap it once and keep holding W. Queue the second right the same way. You can switch turn assist off in the pause menu.
2. Follow the gold route. If traffic has priority the GT slows and waits. Keep holding W to move off when the lane clears. Brake with **S** in the gold ring by the quay.
3. Press **E** to collect the film and drive to Kampa's south gate. Collect the second roll there with E. Alternatively press **Q** at the quay to go straight to Fotografie. The detour adds 272 metres and saves two more photographs.
4. Stop at Fotografie, press E to get out and walk across to the shop door. Press E to collect the prints. **The 30-second clock starts here.** Wait for the tram if necessary. Cross to the right pavement and sprint north near the curb, past the outdoor tables. Press E at Kavárna.
5. Choose **See the prints** to visit the café window. The selected photos stay on display. If the café closes, use **Retry pickup** to replay only the last run.

## Controls

| Input | While driving | On foot or in a menu |
| --- | --- | --- |
| W / S | Accelerate / brake, then hold to reverse | Walk forward / back |
| A / D | Steer, or tap at a highlighted turn | Strafe |
| Arrow keys | Alternate driving controls | Move or turn |
| Space / Shift | Space applies the handbrake | Shift sprints, Space also interacts |
| E | Interact or get out at rest | Collect, deliver or get back in near the GT |
| Q | Choose the shorter route at the quay | |
| Mouse drag / wheel | Orbit or zoom in chase views | Look around on foot |
| C / B | Cycle chase, high, bonnet and cockpit views / hold to look back | C changes the car photo lens |
| M / H | District map / photo mode | These also work on foot |
| T / F | Cycle sunset, after rain and night rain / toggle cinematic lighting | T also changes weather in photo mode |
| V | Toggle Valka Radio | The radio is off by default |
| I | Show or hide frame statistics | Available during play |
| X / R | Recover the GT / restart the current mode | X can return you to the car outside the final run |
| P / Escape | Pause and choose another mode | Also closes the map or photo mode |

The pause menu also has paint, sound and graphics settings. Start with **Medium** or **Low** if performance is uneven. Low reduces resolution and shadow work and skips live mirror passes. The frame display uses browser animation timestamps and reports a 95th-percentile frame interval, plus render submissions for the latest frame. It cannot isolate GPU time.

Basic touch inputs are available. The tested path uses the keyboard and mouse.

## Other ways to play

- **River Circuit** is a one-kilometre time trial. Cross ten gates in order. Street traffic clears and the tram stays active. The clock starts on your first move. Recovering a moving run costs five seconds. Gold is 1:08, silver is 1:22 and bronze is 1:45. A new personal best stores a replay car and split times for the next run.
- **Free drive** lets you drive, walk and set custom destinations. Open M and click a street or choose a photo spot. Get close, press H, drag to frame the subject and press Enter to add it to the city album. For the pavilion, stop at the north gate and get out. The photo screen also saves a full PNG. The map can export a contact sheet.
- **On foot** starts the original delivery on the tram street.

Six paint colours are available at the start. Deliver all three prints or complete the five-view album to unlock **Kampa green**. Finish the circuit to unlock **River racing**. Choose a finish from the pause menu. Preferences, records, photo thumbnails and rewards stay in your browser when local storage is available. If storage is blocked, play can continue in the current tab. The game has no account, analytics or external asset service.

## Develop and verify

Use Node.js 24 and npm. No API credentials are required.

```sh
npm ci
npm test
npm run dev
```

Open the root route at `http://localhost:3000/`. To build the static site followed by the self-contained file, run the following in order.

```sh
npm run build
npm run offline
```

The normal Vite build clears `dist`. The portable build is `dist/offline/Last-Exposure.html`, distributed as `Valka-Drive.html`. If local HTML execution is restricted, run `python -m http.server 8000 --bind 127.0.0.1 --directory dist/offline` and open `http://127.0.0.1:8000/Last-Exposure.html`.

### Optional browser playthroughs

The Python runner requires Playwright and Chromium. Install them in a separate Python environment if needed. Skip the browser download if Chromium is already installed. An explicit browser path can be supplied with `--chromium`.

```sh
python -m pip install playwright
python -m playwright install chromium
python scripts/playtest.py --screens /tmp/valka-checks
```

The script serves only the single HTML file inside the browser test. It uses keyboard inputs and visible UI cues for the two story routes, the circuit, the album and the Kampa walk. The return visit checks that preferences and photos survive a reload and that a missed delivery can be retried from Fotografie. Use `--case kampa`, `direct`, `circuit`, `album`, `park` or `return` to repeat one path. The test clock advances deterministically and skips intermediate WebGL draw calls. Judge frame pacing and steering feel in real time on the intended hardware.

## Where to build next

- `src/main.js` ties the simulation, controls, menus, storytelling and camera together.
- `src/city.js`, `src/journey.js`, `src/walk.js` and `src/mission.js` own routing and objectives. Coordinates are metres, north is negative Z, and Y is up.
- `src/driving.js`, `src/assist.js` and `src/traffic.js` handle vehicle motion, assistance, collisions and traffic. `src/coupe.js` and `src/cockpit.js` render the GT.
- `src/world.js` assembles the scenery, weather, crowds and vehicles. `src/park-walk.js` shares park geometry with the pedestrian controller.
- `src/hud.js`, `src/map.js`, `src/album.js` and `src/storage.js` manage the interface and local records.
- `src/audio.js`, `src/motor.js` and `src/radio.js` synthesize vehicle sounds, ambience and the original instrumental *Blue Hour on Kampa* using Web Audio.
- [Driving milestone and next development steps](docs/prague-drive.md) · [Earlier production study](docs/production-plan.md) · [Third-party notices](public/THIRD_PARTY_NOTICES.txt)

### Visual sources and limits

The street, buildings and cars are procedural meshes. The six Prague-themed prints and wood grain in `src/assets` are generated illustrations. They are unsuitable as evidence of real Prague geometry or material measurements. The photo shop uses a shared reflection camera for glass in close views. Wet streets can render a separate reflected street view. Car paint and some distant surfaces use synthetic environment maps. People are stylized. The prototype still needs target-device measurements, independent player feedback, approved likenesses and a rights review before public distribution.
