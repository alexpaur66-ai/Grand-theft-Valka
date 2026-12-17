using System;
using System.Numerics;
using PragueDrive;
using static System.MathF;

static partial class Program
{
    // Stroupežnického, just north of Za Ženskými domovy. The alignments
    // sample the active PG01 and use the same movement as WASD and Shift.
    static void RecyclingWalk()
    {
        const float front = -20.735f;
        var car = new DriveModel();
        car.SetEnvironment(Ground.Sample);
        car.SetObstacles(Ground.Obstacles);
        foreach (bool crossover in new[] { false, true })
        {
            if (crossover) Check(car.TrySwitchVehicle(), "Could not select crossover for recycling enclosure");
            foreach (int hz in new[] { 30, 60, 144 })
            {
                var walk = new WalkModel(Ground, walkSteps: Steps);
                car.Reset(-11.50f, -414.25f, -10.2f);
                Check(walk.TryExit(car), "No exit on Stroupežnického");
                Vector2 door = Position(walk);
                var local = Array.FindAll(Ground.Obstacles, b => Abs(b.X + 21.335f) < 6 && Abs(b.Z + 410.551f) < 8);
                void WalkTo(Vector2 target, DriveSurfaceKind? surface = null)
                {
                    for (int i = 0; i < 12 * hz; ++i)
                    {
                        Vector2 d = target - Position(walk);
                        if (d.Length() < .10f)
                        {
                            Check(!surface.HasValue || walk.Surface == surface, $"Expected {surface} at {target}");
                            Move(walk, hz / 4, 0, hz: hz);
                            return;
                        }
                        walk.Step(1f / hz, Min(1, 3 * d.Length()), 0, false,
                                  Atan2(d.X, d.Y) * 180 / PI - walk.Yaw, 0);
                        foreach (var box in local)
                            Check(!Hits(walk.Body, in box), $"Walker overlaps the recycling contacts at {Position(walk)}");
                    }
                    throw new Exception($"Blocked at {Position(walk)} heading to {target}");
                }

                WalkTo(new(-16.30f, -414.25f), DriveSurfaceKind.Sidewalk);
                WalkTo(new(-16.85f, -410.7f), DriveSurfaceKind.Sidewalk);
                WalkTo(new(-19.30f, -410.7f), DriveSurfaceKind.Cobble);
                walk.Step(1f / hz, 0, 0, false, -90 - walk.Yaw, 0);
                Move(walk, 2 * hz, 1, hz: hz);
                float gap = walk.X - front;
                Check(gap > .27f && gap < .32f && walk.Speed < .1f, "Walker missed the solid bin faces");
                WalkTo(new(-19.55f, -406.7f));
                WalkTo(new(-22.65f, -406.7f));
                WalkTo(new(-22.65f, -414.30f));
                WalkTo(new(-20.15f, -414.30f));
                WalkTo(new(-16.30f, -414.25f), DriveSurfaceKind.Sidewalk);
                WalkTo(door);
                Check(walk.TryEnter(), "Recycling loop did not return to a usable door");
            }

            car.Reset(-11f, -410.55f, -90);
            bool contacted = false, cobbles = false;
            for (int i = 0; i < 6 * 60; ++i)
            {
                car.Step(1f / 60, 1, 0, 0, false, true);
                contacted |= car.TouchedObstacle;
                cobbles |= car.SurfaceWeight(DriveSurfaceKind.Cobble) > 0;
            }
            float bumper = car.X - DriveModel.HalfLength;
            Check(contacted && cobbles && bumper > front - .03f && bumper < front + .15f,
                  $"Vehicle did not stop at the recycling row. Bumper {bumper:F3}, contact {contacted}, setts {cobbles}");
            Console.WriteLine($"PASS  {(crossover ? "Crossover" : "GT")} recycling loop at 30/60/144 Hz, setts underfoot and solid vehicle contact");
        }
    }
}
