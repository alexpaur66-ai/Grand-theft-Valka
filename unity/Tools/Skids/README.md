# Vltava GT tyre marks

The GT leaves two rear tyre ribbons on asphalt and cobblestones. Hold Space through a moving turn for a strong trace. Hard braking at road speed and pronounced tyre scrub can leave lighter marks. The visual effect uses the GT model's existing physics and the weather preset changes the look of the rubber on the road.

The physics wheel positions and suspension determine where the GT can mark. The mesh samples the same baked ground triangles as the wheels at each tread edge, with shorter rows on longer strips to follow grade changes. Its height is raised by 8 mm to clear the road. The shader feathers the tread edges and darkens the lit surface. Road detail, shadows and wet reflections show through the marks. Existing opaque surfaces occlude them.

The view preallocates a vertex buffer for 512 strips, with at most 6,144 vertices and 5,120 triangles in one draw. The index range wraps in the static index buffer. Each driving frame uploads only the vertices for newly accepted strips. The shader fades them over 12 seconds of drive time. Pausing freezes the fade and ends the two ribbons. Travel, restart and recovery clear them. A frame interruption over 250 ms also ends the ribbons.

## Run the checks

From the repository root with .NET 8 and Python 3 installed, run

```sh
dotnet run -c Release --project unity/Checks/Skids
dotnet run -c Release --project unity/Checks/GtSkids
python3 unity/Tools/metadata.py
```

The adapter checks drive the GT with keyboard-equivalent pedals through acceleration, braking, a handbrake turn, reverse and a kerb drop. They load the baked ground at Anděl and Na Konvářce, measure tread height and winding, and check the ring, expiry, pause, reset and steady-state allocations.

In a licensed Unity editor or Windows build, enter the drive and accelerate, then brake and try Space while steering. Turn the chase camera back toward the marks and compare the wider chase and bonnet views. Drive up and down Na Konvářce and try dropping one rear wheel off a kerb. Check that the ribbons appear at the two rear tyres, follow the slope and stay behind the GT and other opaque geometry. Change the weather with Y, pause and resume, then use X and a numbered start to check recovery. Watch for flicker at low viewing angles, and watch the CPU and GPU Profiler while making a sustained series of marks.

Only the GT emits marks. Pavement is sampled at intervals, so a very narrow gap between sampled rows may escape the surface filter. The visual appearance and Unity render performance require the licensed player check.
