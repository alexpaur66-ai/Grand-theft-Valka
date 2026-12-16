# Smíchov ascent

**[Play the 32-second film](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Smichov-ascent.mp4)** · 1280 × 720 · 30 fps · 9.6 MB · stereo

[![The Vltava GT climbing Na Konvářce in late afternoon](Na-Konvarce.jpg)](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Smichov-ascent.mp4)

| Time | Look and listen for |
| --- | --- |
| 0–6 s | The tram passing Zlatý Anděl as the GT leaves the shops on Plzeňská |
| 6–11 s | The driver feeding the wheel through the left turn onto Radlická. The front and rear tyres cross the rails in pairs. |
| 11–18 s | The wet road, passing saloon and reflections along the avenue |
| 18–26 s | The climb on Na Konvářce and a tighter left bend |
| 26–32 s | Headlamps at blue hour on Pod Děvínem and the Kroupova sign as the radio fades |

## How the film was made

The nine shots follow selected parts of the [route](../maps/Smichov-drive.pdf). The starting point for the render was the [regraded district](https://github.com/alexpaur66-ai/Grand-theft-Valka/commit/28904c1), with the [glove and vehicle lamp changes](https://github.com/alexpaur66-ai/Grand-theft-Valka/pull/57). The road is wet in the middle shots. For falling rain and moving wipers, [watch the separate shower test](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Smichov-shower.mp4).

The C# simulation ran at 120 steps per second with steering, pedals and camera moves scripted for each shot. A separate Vulkan renderer drew every fourth step with the project’s geometry, textures and shaders. It supplied lighting and shadows and used the static reflections. The live mirror, game interface and Unity post-processing were off. The film shows how the assets work together. It cannot establish Windows performance or controller feel.

The game synthesizer follows the GT, tram and passing cars. Listen for the gear changes and tyre noise underneath *Radlice Redline*, an original [Valka Radio](../../unity/Tools/Radio/README.md) track. The edited mix uses seconds 66–98, fades at the cuts and a gain adjustment for playback. The final export has 960 frames with 48 kHz stereo audio.

## Blue hour on Radlická

**[Watch the 9.4-second drive in the rain](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Smichov-blue-hour.mp4)** · 1280 × 720 · 30 fps · stereo

The GT holds about 48 km/h for one continuous pass. Watch the [headlights on wet paving](Smichov-lamps.png). At 1.8 seconds the chase camera picks up [spray from the rear tyres](GT-tyres.png) and the approaching tram. At 5.4 seconds the view moves inside. The rain quietens and each wiper stroke follows the movement of the blades. There is no music in this clip.

The render uses the meshes, materials and synthesizer from [the integrated district](https://github.com/alexpaur66-ai/Grand-theft-Valka/commit/f1c0b33b959e54b7861eb2901b094ac30568cd89). The C# simulation advances four times per video frame. The tram starts farther along its route to make the passing shot possible. The scripted driving line follows the lane divider for part of this test. The first camera tracks the car from outside.

A separate Vulkan renderer drew 282 frames. The mirrors use static street reflections. Live mirror updates, vegetation movement and Unity post-processing still need a player capture. The stereo mix uses the game sounds at 48 kHz with the engine at 43%, road at 84% and surroundings at 100%. The edit adds a gain adjustment and fades at the beginning and end.

## Earlier tests

- [Walk through Anděl and drive at dusk](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Valka-on-foot.mp4) · 27 seconds · [Contact sheet](Valka-on-foot.jpg). This [earlier revision](https://github.com/alexpaur66-ai/Grand-theft-Valka/commit/2eee1c4) uses *Silver on the Vltava* with an approximate radio filter. It predates the shop displays and intake sound revisions.
- [First driving test](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Smichov-drive.mp4) · 24 seconds · Before the [side-street correction](Pod-Zaverkou.png).

## Sources

Street and building data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). [Terrain](../../unity/Tools/Smichov/data/ELEVATION.md) adapted from ČÚZK, 2026, [ZABAGED® DMR 5G](https://atom.cuzk.gov.cz/DMR5G-SJTSK/DMR5G-SJTSK.xml), tiles PRAH72 and PRAH73, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The game interpolates and smooths the profile and blends it with surrounding terrain, including NASA/NGA SRTM via USGS. See the [project credits](../../unity/Notices/CREDITS.txt).
