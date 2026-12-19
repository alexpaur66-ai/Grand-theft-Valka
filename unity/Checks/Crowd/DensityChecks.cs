using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Numerics;
using PragueDrive;

// Companion walkers for a busier street: where they walk, how the live
// density setting wakes and hides them, and the simulation cost per tier.
internal static class DensityChecks
{
    static void Check(bool valid, string message)
    {
        if (!valid) throw new InvalidDataException(message);
    }

    internal static void Run(string routes, DistrictGround ground, string track, FreeDriveMap map)
    {
        var plain = new StreetLife(routes, ground, track);
        var street = new StreetLife(routes, ground, track, companionTiers: 2);
        int walkers = plain.Residents.Count(r => r.Role == 0);
        int[] perTier = new int[3];
        foreach (var r in street.Residents) perTier[r.Tier]++;
        Check(perTier[0] == plain.Residents.Length, "Companions changed the surveyed rows");
        Check(perTier[1] > walkers/3 && perTier[2] > walkers/3, $"Too few companions: {perTier[1]} and {perTier[2]} of {walkers}");
        Check(street.Residents.Take(plain.Residents.Length).Select(r => r.Start)
              .SequenceEqual(plain.Residents.Select(r => r.Start)), "Surveyed rows moved");

        var car = new DriveModel();
        string costs = "";
        int[] awake = new int[3];
        for (int density = 0; density <= 2; density++)
        {
            street.Density = density;
            var start = map.Starts[0];
            car.Reset(start.X, start.Z, start.Yaw);
            street.Reset(car);
            awake[density] = street.AwakeCount;
            foreach (var r in street.Residents)
                if (r.Tier > density) Check(r.Dormant && !r.Visible, "A sleeping companion is drawn");
            var watch = Stopwatch.StartNew();
            float nearest = float.MaxValue;
            int frames = 0;
            foreach (var place in map.Starts)
            {
                car.Reset(place.X, place.Z, place.Yaw);
                for (int i = 0; i < 20*30; i++, frames++)
                {
                    street.Step(car, 1f/30);
                    if (i % 15 != 0) continue;
                    foreach (var r in street.Residents)
                    {
                        if (!r.Visible || r.Tier == 0) continue;
                        Check(ground.Sample(r.Position.X, r.Position.Y).Kind == DriveSurfaceKind.Sidewalk,
                              $"Companion off the pavement at {r.Position}");
                        foreach (var rail in street.Track) nearest = MathF.Min(nearest, Vector2.DistanceSquared(rail, r.Position));
                    }
                }
            }
            watch.Stop();
            Check(density == 0 || nearest > 2.45f*2.45f, "Companion inside the tram envelope");
            costs += $"{(density > 0 ? ", " : "")}×{density+1} {awake[density]} awake {watch.Elapsed.TotalMilliseconds*1000/frames:0} µs";
        }
        Check(awake[0] == plain.RouteCount && awake[1] > awake[0] && awake[2] > awake[1], "Density did not change the awake count");
        Console.WriteLine($"PASS  companions {perTier[1]} + {perTier[2]} on {walkers} pavement routes; simulation per frame {costs}");
    }
}
