# Street shower

Press **F3** while driving or walking to start a light shower. Press again to let it fade. The shower starts off. Starting from sunlight switches to the overcast look. Press **Y** to keep rain through blue hour and once more to clear it. F3 also works from the pause map. The same low-speed controls work on curbs. Above walking pace the GT gives up grip progressively, with a slightly larger loss on cobbles.

[StreetShower](../../Assets/PragueDrive/Atmosphere/StreetShower.cs) submits one transparent mesh per rendering camera. The camera moves the culling bounds. [PragueShower](../../Assets/PragueDrive/Resources/Shaders/PragueShower.shader) places each streak in world space, projects its path relative to the moving GT and softens both ends. Opaque geometry occludes it. A second exclusion around the tilted GT keeps both ends outside the cabin and body. Rain can pass between an exterior camera and the car.

The game clock advances 11,264 seeds in two overlapping volumes. Streaks fade out before switching to a nearer copy. Velocities cross whole tiles per 128 seconds so the wrapped clock is continuous. Up to 1,024 separate splash sites use sampled heights on asphalt, cobbles and pavement. They are illustrative rebounds, independent of individual streaks. When the lens crosses a 4 m boundary, [ShowerField](../../Assets/PragueDrive/Atmosphere/ShowerField.cs) resamples only the entering cells. A distant camera cut replaces the grid. This effect does not simulate runoff, a roof mask or accumulation.

The one-second fade controls the [synthesizer](../../Assets/PragueDrive/Sound/RainSound.cs) and the GT’s [tyre grip](../../Assets/PragueDrive/Simulation/DriveModel.cs). The engine, road and radio controls remain independent. On the simulated Radlická approach the GT stopped from 50 km/h in about 9.2 m dry and 10.2 m in full rain. These distances describe the model.

## Checks

From the repository root, run `dotnet run -c Release --project unity/Checks/Shower`. The check covers six frame rates and six starts, street heights, clock wrap, camera motion, cold and warm cell crossings, repeated travel and managed allocations in the field.

In a Windows build, compare frame times and first-use latency with F3 off and on. Check side views, a full-speed bend, the driver's seat, live mirror, looking back, walking and changing starts. Pause with the map. In photo mode orbit the frozen rain and try a long lens. Verify that the instruments, roof and windscreen frames stay clear. Seek any visible seam in long drives and any streaks that continue moving while paused.
