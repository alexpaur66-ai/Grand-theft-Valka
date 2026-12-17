# Fotografie integration check

`dotnet run -c Release --project unity/Checks/PrintShop` loads the production sidewalk, plans, map directory and print desk. The check covers the Anděl parking and shop landing, entering and leaving at 30, 60 and 144 Hz, all four actions, sample and photo ordering, cancellation, capacity, light-table state and release ownership. Use `-- --sample-rgba /tmp/fotografie.rgba` to export the original sample pixels for an offline render. The existing [walk_check wrapper](../../Tools/Flats/PrintShop/walk_check/run.sh) runs the same tests with its build files in a temporary directory.

For a desktop playcheck, find **Fotografie** in the map, take **E** at its street door, switch off the ceiling with **L** and use **E** at the light table. Order the sample first. Take a photo with **U**, **Space**, **U**, then order and inspect that photo. Cycle through the choices with **T**, cancel by walking away, and leave with **E** at the door. Enter a home afterward to check that its frame and stereo still behave normally.

The test executable checks production model and map code. Unity input, screenshots, the camera cutaway and audio playback still need a native player check.
