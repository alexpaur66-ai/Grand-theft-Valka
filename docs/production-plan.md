# Last Exposure | Production plan for a living Prague district

**Decision memo · 12 December 2026 · initial prototype**

> The measurements and proposals below describe the first walking prototype. The [Prague Drive milestone](prague-drive.md) covers the subsequent driving game, current evidence and next decisions. See the [README](../README.md) for the controls and build instructions.

The creator approves creative direction and release. The producer owns integration, delegation, testing and recommendations. All scope, targets and examples below are proposals unless identified as observations.

## What to build next

Keep the current Three.js build as the playable laboratory. Spend the next two experiments on **one convincing photo shop** and **one delivery whose outcome changes something in the street**. Show each in a continuous walk from the same starting position. Those two tests answer the expensive questions early. Can we sustain the desired realism at human eye level? Does a player care enough about the people in this city to come back?

Propose a complete first release with **one compact, freely explorable neighborhood**, a tram street, a courtyard shortcut, two accessible shops, three connected story beats and a persistent ending. Target 15–25 minutes for a curious first playthrough, then free exploration. Count only minutes earned by choices, discoveries and performances. If edited playtests produce a strong shorter game, ship it shorter. Keep the larger open city as the long-term direction. Expand only after a second location has been produced, tested and costed end to end.

The producer should bring the creator three decisions with evidence.

| Decision | Evidence to bring | Working assumption until reviewed |
|---|---|---|
| What does “real enough” look like? | One real reference, two matched gameplay clips, frame times and production hours | Natural proportions, believable materials and motion, one time of day |
| Who are the three leads and how do we see them? | Three short character briefs, approved references and one staged encounter | First-person movement, unidentifiable stand-ins, no invented biographical details |
| Which devices and audience come first? | Actual browser results on a named lower-end and preferred machine, and costs of an alternative if needed | Private desktop keyboard/mouse build, WebGL 2, no public listing or spending |

## Findings from this prototype

These are measurements from a working tree during development. Later integration can change the numbers. The audit ran in Node 24.22.3 with Three.js r180. It did not use a physical GPU or human testers.

### Space, timing and one gameplay failure

[Controls](../src/controls.js) initially allow 15.6 × 106 m of travel before obstacles, with 3.5 m/s walking and 6.6 m/s sprinting. The length takes roughly 30 or 16 seconds at steady speed. The [shop rows](../src/facades.js) place FOTOGRAFIE and KAVÁRNA on opposite sides, 52 m apart along the street. A 15-minute episode will need meaningful stops, route choices and conversations. Increasing street length alone buys seconds.

I ran a movement experiment against the actual controls, street furniture, parked vehicles and [tram logic](../src/transit.js). With controls and transit updated at 60 Hz, spawn the test walker at x = −6.1, z = 16. Advance the tram by 0, 5, …, 40 seconds. Hold W to z ≤ 11 or z ≤ −12, D to x ≥ 6.1, then W to z ≤ −36. Repeat at both speeds. The doors themselves, prompts, visual orientation and reaction time were excluded.

| Configuration | Reached the target line within 45 s | Observation |
|---|---:|---|
| Original transit source, SHA-256 prefix `601bbc51` | 34/36 | Walking at delays of 10 and 30 s could stall alongside the tram while holding D |
| In-memory experiment checking forward clearance from the front edge instead of the center | 36/36 | Walking took 18.47–20.95 s, sprinting 9.87–11.03 s |
| Updated shared source, SHA-256 prefix `d74ce22f` | 36/36 | Repeated the same Node movement experiment with the integrated front-edge test and obtained the same times |

At x = −1.58 the pedestrian could be beside the vehicle yet still trigger its forward braking rule. The experiment let the tram clear the side. Preserve both cases as regression tests, plus a pedestrian **ahead** of the nose, variable frame rates and a pause mid-crossing. Verify again against the integrated build. A scripted run establishes feasibility. Set the default deadline from observed first-time players, allow time to read, and offer an untimed option. Measure how often people choose the tram-side route voluntarily.

### What the scene costs before rendering

I instantiated each builder separately, substituting a no-op 2D context that preserved canvas dimensions. For each mesh, multiply index count (or vertex count for unindexed geometry) by active instance count and divide by three. For every distinct material texture object, sum width × height × 4 bytes, then divide by 1,048,576. The counts cover the seven builders once, excluding the sky dome and HUD.

| Builder | SHA-256 prefix | Mesh objects | Triangles before culling | Estimated base texture MiB |
|---|---|---:|---:|---:|
| Façades | `638fee4f` | 50 | 113,308 | 98.11 |
| People | `865d947f` | 13 | 75,380 | <0.01 |
| Gardens | `37b611b7` | 8 | 64,112 | 0 |
| Transit | `601bbc51` | 26 | 58,720 | 1.78 |
| Street | `893ff16b` | 9 | 47,368 | 0.75 |
| Skyline | `cd3348ae` | 8 | 46,160 | 0 |
| Paving | `451039cc` | 9 | 22,508 | 11.38 |
| **Total** | | **123** | **427,556** | **112.03** |

Mesh counts differ from actual draw calls. Texture objects can share sources, while mipmaps, canvas backing stores, geometry, shadow maps and framebuffers add costs. No VRAM usage, download size or frame rate can be inferred directly. The [people builder](../src/people.js) uses 16 walkers and disables frustum culling on their batches. Check CPU animation, shadow passes and off-screen work before increasing the crowd.

**Most promising experiment.** Façades account for about 88% of the estimated texture bytes. I changed the two wall-canvas dimension multipliers in memory, leaving projecting signs and roofs unchanged. These are sizing calculations, with no evidence yet about visual quality.

| Wall texels per metre, two mission buildings / others | Base MiB for all façades | Estimated MiB with full mip chains |
|---|---:|---:|
| 72 / 72 as audited | 98.1 | 130.8 |
| 72 / 48 | 53.9 | 71.9 |
| 108 / 48 | 63.3 | 84.4 |
| 144 / 48 | 76.4 | 101.9 |

Compare 108 / 48 with the original first. Review every other shop from the sidewalk before accepting a reduction. If small lettering softens, separate the signs from the generic walls. Keep one shared set of tileable materials for plaster, dressed stone, painted wood and metal. Doubling a whole map's width and height quadruples its area.

## Proving photorealism at one storefront

The concept image establishes warm light, a weathered dark shopfront, displayed prints, rails and a church tower. Use it for composition. Use real, rights-cleared observation for scale, construction, glass and lighting. Make the creator's definition of photorealism testable at the closest distance the player can reach.

1. **Acquire a reference set.** Obtain a frontal view with one known dimension, oblique views from both directions, a close-up of worn joinery, ground contact and glass, plus a slow walk past. Record camera height, lens or field of view, approximate sun direction, conditions, date and rights. Avoid identifiable passersby. Keep the unaltered reference, comparison crops and license record separately from shipped art.
2. **Freeze the comparison.** Record the original render at the same camera heights, light and exposure. Use a standard 1920 × 1080 drawing buffer, a 64° vertical field of view, no HUD for art review, and a second pass with the objective visible. Save front views at 12, 6, 3 and 1.5 m, a 45° approach, a lateral walk and a turn back toward the tram. Use the actual sidewalk eye height. Match the reference camera for the side-by-side still if it differs.
3. **Fix scale and depth first.** Model the recessed entrance, sill thickness, bevels, handle, hanging sign, layered prints and a shallow shop interior. Walk sideways to test parallax and occlusion. Make hinges, step heights, contact shadows and the collision boundary agree. Reject a result that works only from the frontal camera.
4. **Give materials a physical response.** Use metre-scale Blender source files and export glTF/GLB with correct normals, tangents and UVs. Separate base color from directional lighting. Use sRGB for color and linear data for normal, roughness and metallic maps. Compare diffuse painted wood against exposed metal. Break up roughness where hands, rain and wear would act. Use a filtered environment for reflections, one consistent sun and controlled indirect light. Check glass sorting from both directions and avoid baked shadows doubled by the sun.
5. **Allocate detail where a person looks.** At the stated camera settings, projected pixels per metre near image center are approximately `1080 / (2 × tan(32°) × distance)`. At 12 m that is 72 px/m, at 3 m 288, and at 1.5 m 576. The current wall density can look fine across the street yet lose small print at the door. Give the door, photographs and sign separate detail, then test compressed textures and reduced distant geometry. This calculation guides sampling, with final judgment in motion.
6. **Review and decide.** Score geometry, glass, materials, lighting, motion stability and scale from 1 to 5 against the real reference. A 1 means visibly implausible, a 3 means plausible at street distance with distracting close-up defects, and a 5 holds up throughout the walk. Ask the creator and two independent reviewers to name the first giveaway before seeing the scores. Propose a median of 4 per category, no obvious flicker or collision mismatch, and the performance floor below. Fix the two most repeated defects and repeat once. If it still falls short, compare an offline reference render of the same model with the live version. A weak offline render directs effort to art. A large live-only gap justifies a renderer experiment.

Cost the second storefront separately. Track sourcing, modeling, materials, import, optimization, testing and revisions. If the second repeats the full cost of the first, improve the reusable kit before commissioning a street. One excellent doorway cannot establish that faces, hair, cloth, walking and conversation will look equally real. Test one approved character in the same light at conversational distance next.

## What makes the district feel alive

The [mission](../src/mission.js) starts a 30-second clock at pickup. The simulated slowest successful walk leaves about nine seconds of margin. In a game about noticing a city, constant time pressure would discourage the behavior we want. Keep that urgency as one beat. Let the player inspect the prints and explore without the clock before or after it.

**A proposed episode, pending character approval**

| Beat | What the player does | What changes on a return visit |
|---|---|---|
| At the shop | Follow the spouse's lead, collect the prints, notice one detail in a window | A print leaves the display and the shopkeeper recognizes the visitor |
| Across the tracks | Choose the familiar tram crossing or a courtyard with a clue, then meet Valka | A waiting passenger boards, the café staff begin closing and the route changes the conversation |
| After the handoff | Compare the clue to the street, then choose where to display the final print | The selected window holds the print, a character reacts, and the player can walk back to see it |

Build **one linked routine** before increasing the population. A recognizable passenger checks the stop, waits, boards when the tram opens and disappears only out of sight. The barista moves a chair at closing, changing a path while keeping the entrance reachable. Let players interrupt, leave and return. Drive doors, movement, bell, shadows, prompts and subtitles from the same world clock. A distant character only needs a destination and arrival time. Animate joints and local avoidance near the player. Preserve named characters and consequences when a block unloads.

Treat the creator, spouse and Valka as three individual roles. Confirm preferred names, relationships, appearance, voice, boundaries and portrayal from supplied material. Obtain permission for the intended private or public use of each likeness and voice. Keep original photos and recordings out of the public repository and build. Separate permission to use a face from permission to publish a recording or train a model. Until references arrive, stage interactions with neutral stand-ins. Show the player's own character through a photograph or a short staged shot if approved. If continuous third-person presence is essential, test camera collision and a complete movement animation set before making more missions.

## When to stay on the web or change engines

Three.js r180 is already installed. Its renderer requires WebGL 2, and the package includes glTF, skeletal animation, instancing and KTX2 support. The team owns mission tooling, navigation, streaming, save migrations, performance controls and most editing workflows. The alternatives below are candidates for an experiment. Current platform support, license terms and hardware requirements still need verification.

| Option | Test it when | Cost to include in the comparison |
|---|---|---|
| Three.js + Vite | The first invitation is a desktop browser link and a street still fits memory | Browser startup, texture decoding, WebGL limitations, custom editor and profiling work |
| Godot | Repeated manual scene assembly, navigation or character animation is slowing production | Reimplement controls and game state, check imported materials, compare actual native and web exports separately |
| Unreal Engine | The creator prioritizes high-end native PC realism and the web storefront misses the visual target despite good source art | Build size, hardware floor, editor and build capacity, specialist time, packaging, licenses and royalties |

Run a comparison only after isolating a concrete shortfall. Give a candidate one fixed experiment using the same GLB, materials, camera path, sun, one animated person, interaction and target machine. Compare packaged builds at equal output resolution. Score visual quality 35%, frame stability 25%, time to change and republish the shop 20%, reach and delivery 10%, ongoing maintenance and licensing 10%. Rate each from 1–5, document evidence and reject an option missing a mandatory platform or performance floor regardless of score. A migration proposal must include rework hours, lost features and a playable replacement. Keep the existing build intact. Use a common asset scale and separate mission state from rendering in either case.

## How to run production

The creator receives a short playable build, a recording, the most consequential open choice and the producer's recommendation at each creative milestone. The producer owns one prioritized backlog and one known-good integration branch. Delegate narrowly and keep the build playable.

| Owner | Owns | Evidence required at handoff |
|---|---|---|
| Producer / integrator | Entry point, shared contracts, dependency versions, merge order, release decision record | Build identifier, before/after result, remaining risks, next decision |
| Environment artist | Shop model, location data, light reference and collision footprints | Matched stills and walk, source files, rights record, texture and geometry changes |
| Gameplay / narrative | Player movement, mission states, transitions, save version and recovery | State diagram and tests for every outcome including interrupted handoffs |
| Simulation / audio | People, transit and events heard and seen in the street | Timed replay with crossing, boarding, interruption and muted audio |
| Independent QA | Reproduction, frame capture, accessibility and playtest notes | Device matrix, failures with exact steps, fresh retest of integrated build |

**A work order should fit in one paragraph.** For example, “Make it possible to wait beside the moving tram without freezing it. Own transit code and its tests only. Preserve stopping for someone in front. Demonstrate both crossing routes at 30 and 60 Hz. Report changed files, failures and remaining uncertainties.” Assign a single writer per shared file. Specify coordinates, units, event order and reset behavior first. Integrate simulation before presentation, review the diff, run the tests and build, then repeat the critical route in the packaged game. Revert an isolated failing change or hide it behind a development switch while it is repaired.

For the second street, move door coordinates, footprints, points of interest, route nodes and sign text into a shared location definition consumed by scenery, HUD, navigation and collision. A validator should reject an unreachable entrance or missing destination. Build spatial chunks only when a second area tests the need. Track resource ownership, cancel stale loads and dispose unshared geometry, materials and textures on unload. Exercise repeated boundary crossings.

### Milestones and stop conditions

| Stage | Deliverable and exit test | If the test fails |
|---|---|---|
| 0 · Prototype | Fresh launch, pick up, reach café, lose, retry, pause, regain focus and win twice. No trapped player or skipped state | Repair navigation, timing and restart before adding content |
| 1 · Vertical slice | One finished shop, one responsive routine, one cast interaction and one persistent consequence in a linked 3–5 minute sequence. Meet the art and playtest criteria | Iterate on the most repeated failure. Isolate an engine limitation before considering a port |
| 2 · Production proof | Build the café from the same kit, add the courtyard route and reload both outcomes. Record full hours and device costs | Simplify the kit or reduce the number of unique spaces |
| 3 · Content complete | All three beats reach an ending and free exploration. Save/load, captions, controls, sounds and credits complete. Freeze features | Cut optional variations first, protect the ending and cast |
| 4 · Release candidate | Fresh testers finish the packaged build. No crash, lost progress, hard block or unlicensed asset. Test rollback and obtain release approval | Hold release, fix and repeat affected scenarios |
| 5 · Release and support | Archive build, source revision, dependency lock, credits and release notes. Verify the approved download or page. Triage reports and preserve saves | Restore the previous working build if a critical regression appears |

**Estimate after stage 2.** Record actual human review, implementation, art, test and integration hours separately from unattended machine time and direct costs. Forecast each remaining asset type using a measured repeat cost and quantity. Include one-off tasks and explicit contingency. For illustration, 3 repeated spaces at 12 hours, 24 hours of story work and 20 hours of QA total 80 hours. A 25% contingency makes 100 hours. At 10 available hours per week that is 10 weeks. Replace these examples with observed costs. Check the slowest dependent sequence and creator review availability before setting a date. If capacity is exceeded, cut extra interiors, dynamic weather, drivable vehicles and crowd variants before cutting the finish or playtesting.

## Evidence needed for approval

**Performance.** Choose two actual computers and record their CPU, GPU, OS, browser version, refresh rate, output resolution, quality settings and build revision. Use the packaged game. Run three cold loads, then three 90-second walks after warm-up. Sweep the skyline, approach the photo shop, cross by the tram, approach the café, turn and retrace. Log median and 95th-percentile frame intervals and the worst five hitches per run. Count dropped frames separately during first load. Test again with shadows, crowd, lighting effects and pixel ratio changed one at a time.

Proposed floors are a 95th-percentile interval ≤34 ms at 1280 × 720 on the lower machine and ≤18 ms at 1920 × 1080 on the preferred machine. Report actual internal resolution. Target no repeated stalls over 100 ms and first controllable movement within 8 seconds on a defined 25 Mbit/s cold connection. Track transferred bytes separately from generation and shader compilation. Check `renderer.info.render` and `renderer.info.memory` after rendering and compare resource counts across ten retries. Investigate sustained growth. Confirm with browser traces before assigning blame. Report software rendering explicitly if used. Verify a useful unsupported-browser message on machines without WebGL 2.

**Players.** Recruit five unfamiliar players per iteration, including one less comfortable with first-person controls. With permission, observe silently from first launch. Ask “What are you trying to do?” only after they have acted. Note initial movement, first objective understood, stalls, pickup, path, outcome, retries, motion discomfort and whether someone returns to a changed location unprompted. Afterward ask “Who were you helping?”, “What changed?” and “What looked artificial first?” Run a separate local review with a Czech speaker familiar with Prague.

Propose 4/5 identifying pickup within a minute, 4/5 finishing within two attempts and 3/5 recalling the relationship and a visible consequence. Treat these small counts as diagnostic. Fix repeated confusion before adding more guidance or extending the clock. Retest with fresh players. Include keyboard-only navigation, text scale, contrast, captions, mute, adjustable sensitivity, reduced camera motion, pause, untimed play, tab switching and storage unavailable. Record only consented observations and keep raw notes private.

## Prague, asset rights and publishing

Start with a fictional street plan. Keep a reference board for paving patterns, paired number plaques, roof rhythm, tram infrastructure, signage and local sounds. Verify diacritics and period consistency. Avoid depicting a particular business as endorsing the story. If importing real data, check each layer's rights, date, coordinate system, attribution, modification and redistribution terms first. Convert to local metre coordinates offline, verify distances and slopes against known points and simplify for play. Keep source records separate from derived game assets. A site's viewing access alone gives no basis to reuse its imagery, map tiles or 3D meshes.

Maintain a register per asset with creator, source URL, acquisition date, license version and evidence, permitted uses, alterations, attribution text, owner and build path. Include music, photos appearing in windows, recordings, fonts, model textures, generated assets and any external decoders. Remove or replace anything unresolved before publication. Include the Three.js MIT notice and the applicable Barlow and Barlow Condensed SIL Open Font License texts with distributed copies. Have the public title, logos, likenesses, commercial rights and any database obligations reviewed before marketing. Keep the existing project name provisional.

Run `npm ci`, `npm test` and `npm run build` on a clean revision, serve `dist` over HTTP(S), and test hosted paths, caching, controls inside an embed, interrupted loads, audio activation and recovery on fresh profiles. Keep a private review build first. If approved for a browser release, verify the host's packaging and asset-path rules with an unpublished upload. For a native storefront, separately budget onboarding, platform-specific packaging, required disclosures, accessibility information, ratings, screenshots from gameplay and review lead time. Confirm current terms before promising a date. Archive the exact tested files and the previous save-compatible release.

## Source notes

**Inspected locally.** [Pinned dependencies](../package.json), [lockfile](../package-lock.json), [world](../src/world.js), [controls](../src/controls.js), [mission](../src/mission.js), the seven scene builders above and the installed Three.js r180 source. After dependency installation the relevant package paths are `three/src/renderers/WebGLRenderer.js`, `three/src/renderers/webgl/WebGLInfo.js`, `three/src/objects/InstancedMesh.js`, `three/src/materials/MeshStandardMaterial.js` and `three/examples/jsm/loaders/{GLTFLoader,KTX2Loader}.js` under `node_modules`. I checked the LICENSE files for Three.js and both Fontsource packages. The four control and mission tests passed at the time of this audit. The movement and sizing experiments above were separate from those tests.

**External verification still required.** Direct documentation requests returned HTTP 403 from the network tunnel. The following primary-source links are a verification list. No live terms, store fees, engine comparisons or data permissions were confirmed here.

| Before deciding | Consult |
|---|---|
| Material pipeline, compression and rendering metrics | [Khronos glTF 2.0](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html), [Three.js renderer](https://threejs.org/docs/pages/WebGLRenderer.html), [KTX2 loader](https://threejs.org/docs/pages/KTX2Loader.html) |
| Engine trial or switch | [Godot web export](https://docs.godotengine.org/en/stable/tutorials/export/exporting_for_web.html), [Godot license](https://godotengine.org/license/), [Unreal licensing](https://www.unrealengine.com/en-US/license) |
| Prague datasets, attribution and materials | [Prague Open Data](https://opendata.praha.eu/), [Prague Geoportal](https://geoportalpraha.cz/), [OpenStreetMap copyright](https://www.openstreetmap.org/copyright), [OSMF attribution guidelines](https://osmfoundation.org/wiki/Licence/Attribution_Guidelines), [Poly Haven license](https://polyhaven.com/license) |
| Publishing and access | [itch.io HTML5 packaging](https://itch.io/docs/creators/html5), [Steamworks onboarding](https://partner.steamgames.com/doc/gettingstarted/onboarding), [Steam release process](https://partner.steamgames.com/doc/store/releasing), [Xbox Accessibility Guidelines](https://learn.microsoft.com/en-us/gaming/accessibility/guidelines) |
