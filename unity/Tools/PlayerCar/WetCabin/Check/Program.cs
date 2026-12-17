using System;
using System.Numerics;

namespace PragueDrive
{
    // Drives the generated crossover table with the GT's own WiperDrive crank.
    static class Program
    {
        static int failures;

        static void Check(bool ok, string what)
        {
            if (ok) return;
            failures++;
            Console.WriteLine("FAIL  " + what);
        }

        static void Main()
        {
            // The pane's outward normal, from layout.json "out".
            var outward = Vector3.Normalize(new Vector3(0, .796695f, .597029f));
            foreach (bool driver in new[] { true, false })
            {
                float last = -1;
                for (int i = 0; i <= 400; i++)
                {
                    float sweep = i / 400f;
                    CrossoverWipers.Pose(driver, sweep, out var pivot, out var spindle, out var hinge, out var blade);
                    var along = Vector3.Normalize(hinge - pivot);
                    Check(Vector3.Dot(Vector3.Transform(Vector3.UnitY, spindle), along) > .999f, "Spindle +Y follows the arm");
                    Check(Vector3.Dot(Vector3.Transform(Vector3.UnitZ, spindle), outward) > .97f, "Spindle +Z leaves the glass");
                    Check(Vector3.Dot(Vector3.Transform(Vector3.UnitZ, blade), outward) > .97f, "Blade +Z leaves the glass");
                    Check(MathF.Abs(Vector3.Distance(hinge, pivot) - CrossoverWipers.Hinge) < .006f, "Arm length");
                    // Angle up from the parked direction in the pane, monotonic.
                    float angle = MathF.Atan2(Vector3.Dot(along, Vector3.Cross(outward, Vector3.UnitX)), -along.X);
                    Check(angle >= last - 1e-4f, "Sweep runs one way");
                    last = angle;
                }
                float limit = (driver ? CrossoverWipers.DriverLimitDeg : CrossoverWipers.PassengerLimitDeg) * MathF.PI / 180;
                Check(MathF.Abs(last - limit) < .03f, "Sweep reaches its stop");
            }

            // Same crank as the GT: one shared Sweep drives both tables at 15–144 Hz.
            foreach (float fps in new[] { 15f, 30f, 60f, 144f })
            {
                var drive = new WiperDrive();
                Vector3 previous = default;
                bool first = true;
                for (int f = 0; f < fps * 6; f++)
                {
                    drive.Step(1, f / fps);
                    CrossoverWipers.Pose(true, drive.Sweep, out _, out _, out var hinge, out _);
                    if (!first)
                        Check(Vector3.Distance(previous, hinge) <= CrossoverWipers.Hinge * 2.67f * CrossoverWipers.DriverLimitDeg * MathF.PI / 180 / fps + 1e-3f,
                              "Hinge jumps at " + fps + " Hz");
                    previous = hinge;
                    first = false;
                }
                drive.Step(0, 6.5f);
                for (int f = 0; f < 200; f++) drive.Step(0, 6.5f + f / fps);
                Check(drive.Sweep == 0, "Blades park when dry");
            }
            var resumed = new WiperDrive();
            for (int i = 0; i < 80; i++) resumed.Step(1, i / 60f, 24);
            Check(resumed.Creep > 0 && resumed.StrokeStart >= 0, "Wet crank should have reached its old state");
            resumed.Step(.8f, 900, 0, restart: true);
            Check(resumed.Time == 900 && resumed.StrokeStart == 900 && resumed.PreviousStroke == -1000 &&
                  resumed.Sweep == 0 && resumed.Creep == 0 && resumed.SignedSpeed == 0,
                  "Switching cars starts from the parked blade, with a fresh clock and no stale motion");
            resumed.Step(.8f, 900.25f, 0);
            Check(resumed.Sweep > 0 && resumed.SignedSpeed > 0, "Wet start does not wait a prior dwell");
            resumed.Step(0, 1, 0, restart: true);
            Check(resumed.Sweep == 0 && resumed.PreviousStroke == -1000 && resumed.StrokeStart == -1000,
                  "Dry swap leaves the crank parked");
            Console.WriteLine(failures == 0 ? "PASS  crossover wiper table: arm frames, one-way sweep, stops, 15–144 Hz crank, dry park" : failures + " failures");
            Environment.Exit(failures == 0 ? 0 : 1);
        }
    }
}
