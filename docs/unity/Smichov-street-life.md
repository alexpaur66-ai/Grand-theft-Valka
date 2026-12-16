# Three places in Smíchov

**[Play the 56-second film](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Smichov-street-life.mp4)** · 1280 × 720 · 30 fps · stereo · 9.4 MB

The route starts below the blue windows of Ženské domovy, climbs past the gardens on Na Konvářce and returns to the lights at Anděl. The radio is off. Headphones make it easier to follow the sounds across the street.

| Time | What to look for | Find it in the game |
| --- | --- | --- |
| 0:00 | The long west wing, a parcel pickup and the raised letters over the entrance | From **2**, pin **Ženské domovy**. Turn left off Radlická onto Ostrovského. Park on the right and walk across the court. |
| 0:10 | The GT reverses between the bay lines | Pin **Ženské domovy parking**. Drive through the raised gate and try [bay SC03](Domovy-parking.md). |
| 0:15 | The idling bus and a passenger checking the time | Pin **Na Knížecí**. Head for the north shelter. Walk around the **PŘESTÁVKA** bus to hear the idle change. |
| 0:22 | The GT passes the villas. Listen for a bird as the iron gate comes into view. | From **4**, pin **Na Konvářce south**. Stay on Na Konvářce beyond the Pod Děvínem turn. Stop about 50 m before the pin. |
| 0:31 | The two uphill walks, one between low walls and the other through a white arch | Check traffic, cross to the mailbox and climb the stone steps. Turn left at the top. Walk past the washing line toward the [second entrance](Na-Konvarce-doors.jpg). |
| 0:37 | A tram at Zlatý Anděl, the bistro and the corner balconies | Choose **1**. From late afternoon, tap **Y** twice. Walk along Plzeňská and around the corner onto Štefánikova to see the [dining rooms](Andel-dining.jpg). |

Press **M**, then **Tab** to open the [first map page](Smichov-choices.png). Click the destination and press **Enter** to resume. The pin marks a road position. Hold **Space** until the car stops and press **F** to get out. Walk up to a clear door of the GT and press **F** to get back in.

## How we made this film

We combined 15 shots from the same development pass. [Ženské domovy, the station and the gate](https://github.com/alexpaur66-ai/Grand-theft-Valka/commit/f50b173a2e38ad2a0597319f3ba755ac182ff489), [the parking test](https://github.com/alexpaur66-ai/Grand-theft-Valka/commit/2817f6c01f514d94110e9b0c5770a8df32c82ea2), [the hillside drive](https://github.com/alexpaur66-ai/Grand-theft-Valka/commit/c05132712b2c6d0cacacf4bb4e5f7609140ecf26), [the stairs](https://github.com/alexpaur66-ai/Grand-theft-Valka/commit/2ec68a64f4b96fcf745431b20b72c05fd4121438) and [the evening shops](https://github.com/alexpaur66-ai/Grand-theft-Valka/commit/100ed316dba3dca23d88080fc2b423c68ac54365) use the assets from the linked revisions. The uphill and evening shots jump between locations.

An external Vulkan renderer drew the game meshes and shaders from scripted cameras. The simulation used a fixed clock. We recorded the game's synthesizer in stereo at 48 kHz, adjusted the levels between shots and faded the cuts. We checked the source files and decoded all 1,690 frames. The film shows the street art and sound. Frame rate, controls, mirrors and Unity post-processing still need testing in a native player.

Street data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), via Protomaps. [Terrain adaptations](../../unity/Tools/Smichov/data/ELEVATION.md) © ČÚZK, 2026, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [Source credits](../../unity/Notices/CREDITS.txt) · [Building references](../../unity/Tools/Smichov/Plzenska/README.md) · [Public transport references](../../unity/Tools/Smichov/Terminal/README.md).
