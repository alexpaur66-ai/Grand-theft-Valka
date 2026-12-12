# Grand Theft Valka · Last Exposure

A first-person browser prototype on a fictional stretch of street inspired by Malá Strana, Prague. Explore at your own pace, then pick up your wife's prints at Fotografie and meet Valka at the café before it closes. Picking up the envelope starts a 30-second challenge. The quickest successful time stays in the browser when local storage is available.

## Play

Use a current desktop browser with WebGL 2 and hardware acceleration. Follow the gold marker. Interact at the doors from outside. Watch the moving tram and cross when clear. The title and family roles are provisional. The three leads do not yet have custom models. Shops have display windows and no walkable interiors.

| Input | Action |
| --- | --- |
| WASD | Walk and strafe |
| Shift | Hold to sprint |
| Mouse drag | Look around |
| Arrow keys | Move forward and back, turn left and right |
| E or Space | Pick up or deliver when in range |
| P or Escape | Pause and show the mission brief |
| R | Restart the mission |
| F or sun button | Toggle cinematic lighting and grade |
| Speaker button | Toggle synthesized sound |

On a touchscreen drag on the left to move, push fully to run, drag on the right to look and tap the interaction prompt. Desktop is the primary target.

## Develop

Use Node.js 22.12+ or 24 and npm. The development server listens on port 3000. No external API or credentials are required.

```sh
npm ci
npm test
npm run dev
```

Run `npm run build` for the static site in `dist`. Run `npm run offline` to generate a single self-contained `dist/offline/Last-Exposure.html` including the fonts, game and third-party notices. Open the downloaded file in a browser that permits local WebGL content, or serve the HTML over HTTP. Run the offline command last because a standard build clears the output directory.

## Project map

- `src/main.js` orchestrates controls, mission state, UI, audio and rendering.
- `src/mission.js` defines the delivery, radius and countdown. `src/controls.js` resolves movement and obstacle collisions.
- `src/world.js` assembles procedural street modules. Distances are in metres, Y is up and the player starts facing negative Z.
- `test/` checks movement, interaction, timeout, tram behavior and a route to the café. Browser playtests should also check pause and restart, lighting comparison, frame pacing, orientation and legibility.
- [Production study](docs/production-plan.md) covers art direction, playtest goals, evidence, technical choices and proposed milestones.
- [Notices](public/THIRD_PARTY_NOTICES.txt) cover Three.js and Barlow fonts.

## Photo shop material study

At Fotografie, the cinematic option enables a moving reflection of the actual street through a single off-axis camera shared by the glass panes. The camera runs at most 30 times per second while the storefront is in view within 14 metres. The simpler option uses a static façade as the reflection source. The display details use a small synthetic environment map for metal highlights, generated wood grain, and six generated Prague-themed prints. The pictures and mahogany texture in `src/assets` were generated for this prototype. They are illustrative art, not archival photographs or measured material scans.

To repeat the visual review, start in the default view, walk north to the first objective and turn toward the shop across the pavement. Watch the glass as the tram passes, then compare both modes with F. At the door press E to begin the run. The GPU cost of the new reflections needs measurement on the target hardware.
