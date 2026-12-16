# Three places in Smíchov

**[Play the 56-second film](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Smichov-street-life.mp4)** · 1280 × 720 · 30 fps · stereo · 9.4 MB

The route starts below the blue windows of Ženské domovy, climbs past the gardens on Na Konvářce and returns to the lights at Anděl. The radio is off. Headphones make it easier to follow the sounds across the street.

| Time | What to look for | Find it in the game |
| --- | --- | --- |
| 0:00 | The long west wing, a parcel pickup and the raised letters over the entrance | From **2**, pin **Ženské domovy**. Turn left off Radlická onto Ostrovského. Park on the right and walk across the court. |
| 0:10 | The GT reverses between the bay lines | Pin **Ženské domovy parking**. Drive through the raised gate and try [bay SC03](Domovy-parking.md). |
| 0:15 | The idling bus and a passenger checking the time | Pin **Na Knížecí**. Walk around the **PŘESTÁVKA** bus on the south side to hear the idle change. Go to the north island to see the seated passenger. |
| 0:22 | The GT passes the villas. Listen for a bird as the iron gate comes into view. | From **4**, pin **Na Konvářce south**. Stay on Na Konvářce beyond the Pod Děvínem turn. Stop about 50 m before the pin. |
| 0:31 | The two uphill walks, one between low walls and the other through a white arch | Go 13 m south of the iron gate, check traffic and cross to the letterbox. Climb the steps. From the first door, come back to the landing and walk about 25 m south past the washing line. Approach the [white arch](Na-Konvarce-doors.jpg) from downhill at an angle. |
| 0:37 | A tram at Zlatý Anděl, the bistro and the corner balconies | Choose **1**. From late afternoon, tap **Y** twice. Cross the tracks when clear, then follow the north pavement of Plzeňská east and around onto Štefánikova. Look through the glass at the [dining rooms](Andel-dining.jpg). |

Press **M**, then **Tab** to open the [first map page](Smichov-choices.png). Click the destination and press **Enter** to resume. The pin marks a road position. Hold **Space** until the car stops and press **F** to get out. Walk up to a clear door of the GT and press **F** to get back in.

## Compare the streets

[Nine earlier and updated views](Smichov-revisit.jpg) show the same cameras with the same weather and time of day. For an interactive comparison, open `Smichov-revisit.html` in your copy of this folder with the JPEG alongside it. Click a street, then drag the divider or use the arrow keys while the image has focus. **Before** and **After** show the whole frame.

The earlier street uses [aba6d40](https://github.com/alexpaur66-ai/Grand-theft-Valka/commit/aba6d40b0ba64eeed9d629eee232b0b7752adf14). The updated views use [6eca4df](https://github.com/alexpaur66-ai/Grand-theft-Valka/commit/6eca4df9177895aa2be47e180b6d59358bbee88b) and include the valley skyline, bus shelters and Plzeňská balcony added after the film. Each side uses that revision’s own street geometry, shaders, lights and resident routines in the offline Vulkan renderer. These stills omit moving traffic, the player car and the interface. Some viewpoints were hard to reach in the earlier district. The comparison shows the artwork. Native Unity appearance and frame rate still need a Windows playtest.

## How we made this film

We combined 15 shots from the same development pass. [Ženské domovy, the station and the gate](https://github.com/alexpaur66-ai/Grand-theft-Valka/commit/f50b173a2e38ad2a0597319f3ba755ac182ff489), [the parking test](https://github.com/alexpaur66-ai/Grand-theft-Valka/commit/2817f6c01f514d94110e9b0c5770a8df32c82ea2), [the hillside drive](https://github.com/alexpaur66-ai/Grand-theft-Valka/commit/c05132712b2c6d0cacacf4bb4e5f7609140ecf26), [the stairs](https://github.com/alexpaur66-ai/Grand-theft-Valka/commit/2ec68a64f4b96fcf745431b20b72c05fd4121438) and [the evening shops](https://github.com/alexpaur66-ai/Grand-theft-Valka/commit/100ed316dba3dca23d88080fc2b423c68ac54365) use the assets from the linked revisions. The uphill and evening shots jump between locations.

An external Vulkan renderer drew the game meshes and shaders from scripted cameras. The simulation used a fixed clock. We recorded the game's synthesizer in stereo at 48 kHz, adjusted the levels between shots and faded the cuts. We checked the source files and decoded all 1,690 frames. The film shows the street art and sound. Frame rate, controls, mirrors and Unity post-processing still need testing in a native player.

Street data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), via Protomaps. [Terrain adaptations](../../unity/Tools/Smichov/data/ELEVATION.md) © ČÚZK, 2026, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [Source credits](../../unity/Notices/CREDITS.txt) · [Building references](../../unity/Tools/Smichov/Plzenska/README.md) · [Public transport references](../../unity/Tools/Smichov/Terminal/README.md).
