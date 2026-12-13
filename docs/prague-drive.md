# Prague Drive · From prototype to a finished district

**Driving milestone · 13 December 2026**

The first playable chapter now starts behind the wheel. The browser build connects driving, a choice with a visible outcome, the original walking challenge and free exploration. It is a useful test of whether players enjoy this district enough to return. The [initial production study](production-plan.md) describes the earlier street prototype and the longer-term proposal.

## What to try first

1. Play **Last Exposure** once without directions from the developer. Note the first place that steering, route guidance or interaction feels unclear. Time the crossing only after the player understands the goal.
2. On the next run, make the other choice at the quay. Compare the trip length and the exhibition at the café. Ask which photograph changed the player's decision.
3. Drive **River Circuit** twice. Compare the split times and the ghost. Try a lap with turn assist off. Watch the entry to the narrow tram street.
4. Choose **Free drive** and select Kampa pavilion on the map. Stop at the north entrance, get out, walk through the gates, take a photo and find the GT again. The story collection box is at the south entrance.
5. Park by Fotografie. Compare the panes with F, then repeat under the three skies with T. Check the lettering, the timber relief, the reflected tram, the tyre contact and the characters at a walking pace.

## Current evidence

| Question | What the prototype establishes | What remains to establish |
| --- | --- | --- |
| Can a player complete the story? | Scripted keyboard runs reach both endings. The Kampa route adds 272 m and leads to three prints in the café window. | Record independent first attempts, wrong turns, abandoned missions and comments on the family story. |
| Does the car have a repeatable route? | The GPS uses the same road graph as the map. Queued turns, cross traffic, braking, recovery and the lap ghost are exercised in tests. | Compare assisted and manual driving with players who enjoy driving games. Check collision feel and visibility from the cockpit. |
| Does the district change after play? | Prints, photos, unlocked finishes and the best run persist locally when browser storage is available. | Test return visits after several days and learn which rewards people remember. |
| Is the look viable? | The playable scenes include three skies, glass and road reflections, animated crowds and a moving tram. | Profile on physical GPUs. Obtain measured references for one real block. Reassess the engine only once comparable evidence exists. |

The browser tests advance simulation time in steps and skip some drawing work. Rendered footage uses a fixed clock, edited camera cuts and a mix made from the game's audio. Neither is evidence of real-time performance on a player's device.

## Development order

1. **Validate the drive.** Recruit five independent players for a private first run. Note when they identify the first turn and the first pickup. Let each try the assisted and manual controls in alternating order. Fix problems reproduced by more than one person before increasing the size of the map.
2. **Measure performance.** Record the device, GPU, OS, browser, resolution, quality and weather. Drive the same lap after one warm-up. Press I and record sustained frame rate and the 95th-percentile frame interval at the tram, the turn onto the quay and the park. A provisional baseline is 30 fps on the lowest supported desktop and 60 on the preferred machine. Investigate long frames even when the average passes.
3. **Prove one street at eye level.** Choose an actual Prague block. Gather licensed, colour-calibrated reference photographs at known heights and focal lengths. Measure the curb, doors, façade bays, lettering and sun direction. Rebuild the most visible shop from modular geometry, calibrated base colour, roughness and normal maps. Give the door, glass edge, printed photos and worn paving enough depth for a close pass. Bake stable indirect lighting into the interiors. Compare matched stills and a continuous walk in all three skies.
4. **Give the family roles a visual identity.** Obtain the approved family art and permission for the intended use before modelling likenesses. Prototype the handoff with original placeholders and recorded timing. Start with one believable gesture, gaze and reaction. Review that scene before commissioning a full character set.
5. **Add a second story beat in the same footprint.** Let the café exhibition lead to a conversation and a return journey through a courtyard. Test whether a player can tell how the first choice mattered. Establish a save point and an ending before adding another neighbourhood.
6. **Decide on the engine.** Profile material detail, pedestrians, reflections, load time and tool effort on the same hardware. If Three.js misses the visual or performance target after optimization, import the same storefront and car into an Unreal test scene. Compare matching camera paths, frame times, iteration effort, asset reuse and distribution requirements.
7. **Prepare a private release candidate.** Test new and existing saves, keyboard layouts, scaled UI, reduced graphics, muted audio and failure recovery. Review ownership, third-party notices, names and distribution terms. Resolve crashes and blocked progress first. Public distribution is a separate decision.

## Integration habits

Keep the road network, objectives, collision limits and HUD tied to stable shared coordinates. Assign one owner to a shared file during parallel work. Every new route needs one successful traversal, a recovery test and a reference capture. For visual changes, record both the cost and the improvement from the same camera. Retain the previous playable build until a clean installation of its replacement passes.
