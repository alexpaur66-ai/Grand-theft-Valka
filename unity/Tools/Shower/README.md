# Street shower

Press **F3** while driving or walking to start a light shower. Press again to let it fade. The shower starts off. Starting from sunlight switches to the overcast look. Press **Y** to keep rain through blue hour and once more to clear it. F3 also works from the pause map. The same low-speed controls work on curbs. Above walking pace the GT gives up grip progressively, with a slightly larger loss on cobbles.

[StreetShower](../../Assets/PragueDrive/Atmosphere/StreetShower.cs) submits one transparent mesh per rendering camera. The camera moves the culling bounds. [PragueShower](../../Assets/PragueDrive/Resources/Shaders/PragueShower.shader) places each streak in world space, projects its path relative to the moving GT and softens both ends. Opaque geometry occludes it. A second exclusion around the tilted GT keeps both ends outside the cabin and body. Rain can pass between an exterior camera and the car.

The game clock advances 11,264 seeds in two overlapping volumes. Streaks fade out before switching to a nearer copy. Velocities cross whole tiles per 128 seconds so the wrapped clock is continuous. Up to 1,024 separate splash sites use sampled heights on asphalt, cobbles and pavement. They are illustrative rebounds, independent of individual streaks. When the lens crosses a 4 m boundary, [ShowerField](../../Assets/PragueDrive/Atmosphere/ShowerField.cs) resamples only the entering cells. A distant camera cut replaces the grid. This effect does not simulate runoff, a roof mask or accumulation.

In chase view, the GT throws two low fans of spray above 9 km/h. Each rear tyre needs contact with wet asphalt, cobbles or paving. The same mesh carries 512 spray seeds. The shader estimates up to 0.2 seconds of travel from the current wheel positions, speed and body angle. Resetting the GT leaves no trail behind. The drive clock freezes the spray in photo mode.

The one-second fade controls the [synthesizer](../../Assets/PragueDrive/Sound/RainSound.cs) and the GT’s [tyre grip](../../Assets/PragueDrive/Simulation/DriveModel.cs). The engine, road and radio controls remain independent. On the simulated Radlická approach the GT stopped from 50 km/h in about 9.2 m dry and 10.2 m in full rain. These distances describe the model.

## Rain under cover

[Rain outside the parked GT](../../../docs/unity/Pod-Devinem-night-rain-pair.jpg) · [Crossing the eave](../../../docs/unity/GT-from-cover-to-storm.mp4) · [Rear mirror wall](../../../docs/unity/GT-rear-mirror-wall-comparison.jpg)

The rain shader projects each drop and splash against the surrounding entries in `Overhangs.csv`. The current bake has 12 roof regions, including the recess behind the Radlická hi-fi window. The largest camera sample sees 10, below the 24-region shader budget. Rain above a roof and rain beyond the doorway stay visible. The GT pane checks the centre of the windscreen. Each rear tyre checks spray separately. A sheltered floor keeps 35% of the wet grip reduction. These are tuning choices. The controls remain **F3** for a shower and **I** for the optional live rear mirror from the GT seat.

The [rain comparison](../../../docs/unity/Pod-Devinem-rain.mp3) repeats a nine-second walk. From 9.5 seconds the new shelter mix follows the camera. The covered section is about 8.5 dB quieter. In the [engine, door and steps comparison](../../../docs/unity/Pod-Devinem-garage-sound.mp3), the second take starts at 14.5 seconds. Listen for the door latch five seconds into each take, then the first steps.

The enclosed garage shares its sloped floor, walls and ceiling with the lighting calculation in [CoveredBay](../../Assets/PragueDrive/Geography/CoveredBay.cs). [GarageReflection](../../Assets/PragueDrive/Sound/GarageReflection.cs) uses short filtered stereo returns from 6.2 to 71.2 ms. The motor follows Engine, and steps and doors follow Surroundings. Open arcades only shelter the rain. The radio and UI keep their own sound. These are designed reflections. The previews use the original generator, with both takes raised 6 dB equally for listening.

```sh
dotnet run -c Release --project unity/Checks/Sound -- --shelter-wav /tmp/rain.wav
dotnet run -c Release --project unity/Checks/Sound -- --garage-wav /tmp/parking.wav
```

In offline Vulkan replays the sheltered pane matched bare wet glass, and the original parking pose was reproduced exactly after driving out and returning. The mirror comparison uses the real 384 × 102 camera size. The former 2.56 m near plane cut the side wall. Now the active GT is hidden only during the synchronous mirror request. The Cabin test injects a failed request and checks that every renderer and camera target is restored. Check frame time and the live mirror on Windows.

## Preview

[Ride past the tram in rain at blue hour](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Smichov-blue-hour.mp4) · 9.4 seconds. Watch the narrow headlamp reflections, rear spray and blades working together. [Shot details and limits](../../../docs/unity/Smichov-ascent.md#blue-hour-on-radlická).

[Compare the rear tyres at blue hour](../../../docs/unity/GT-tyres.png). Each left image has spray disabled. The right uses the same moment with spray enabled. The top pair shows a crossing at 74 km/h. The others show both sides of the car at 50 km/h on the hill. These are cropped offscreen Vulkan renders. The earlier film below predates the tyre spray and wiper sound.

The [street shower](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Smichov-shower.mp4) opens at Anděl. At 1.5 seconds the view switches to the GT at 48 km/h, then at 3.2 seconds to the [driver’s seat](../Cabin/README.md). The rain streaks move in the street, and a separate set of beads on the curved glass responds to each blade.

The 174 frames use a fixed clock and offscreen Vulkan at 30 frames per second. The exterior is 1280 × 720. The cabin shot is scaled up from 1024 × 576. The [full-size still](../../../docs/unity/GT-windscreen.jpg) shows a separate 1080p render. The preview omits the HUD, live mirror and Unity post-processing. It cannot establish player frame times.

The simulation supplied position, RPM, speed and tram distance at 120 Hz. The C# synth used 48 kHz stereo, surroundings at 100%, road at 85% and engine at 45%, 40% and 45% for the three shots. The edit includes 80 ms audio crossfades and gain adjustments. The radio is off.

[Listen to the same two sweeps in the cockpit](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/GT-wipers-AB.mp3). First listen to the rain and engine alone. At 2.9 seconds the mix includes the wipers. At 5.8 seconds you hear the blades alone, boosted by 14 dB for comparison. The sound follows the crank speed. It fades at each stop and softens on the return over freshly cleared glass. Adjust **F2 → Surroundings** to turn it down.

Geography © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). [Adapted terrain](../Smichov/data/ELEVATION.md) © ČÚZK, 2026, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Checks

From the repository root, run `dotnet run -c Release --project unity/Checks/Shower`. The check covers six frame rates and six starts, street heights, clock wrap, camera motion, cold and warm cell crossings, repeated travel, tyre contact and managed allocations in the field.

In a Windows build, compare frame times and first-use latency with F3 off and on. Check side views, a full-speed bend, the driver's seat, live mirror, looking back, walking and changing starts. Watch each rear tyre as it crosses onto grass, then stop and reverse. The spray should disappear. Pause with the map. In photo mode orbit the frozen rain and try a long lens. Verify that the instruments, roof and windscreen frames stay clear. Seek any visible seam in long drives and any streaks that continue moving while paused.
