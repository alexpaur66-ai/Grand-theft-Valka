using System;
using System.Diagnostics;
using PragueDrive;

// More cars on the surveyed lanes: followers enter out of sight, keep a
// gap, never overlap any other car, and leave when the setting drops.
static partial class Program
{
    static void Followers()
    {
        string costs = "";
        int baseline = 0;
        for (int density = 0; density <= 2; density++)
        {
            var tram = new StreetTram(Rail);
            var traffic = new StreetTraffic(Lanes, Ground, tram.Boxes, followerTiers: 2) { Density = density };
            var gt = new DriveModel();
            gt.Reset(-310, 160);
            int peak = 0, frames = 0;
            var watch = new Stopwatch();
            for (int i = 0; i < 30*240; i++, frames++)
            {
                tram.Step(gt, 1f/30);
                watch.Start();
                traffic.Step(gt, 1f/30);
                watch.Stop();
                peak = Math.Max(peak, traffic.Onstage);
                for (int a = 0; a < traffic.Count; a++)
                for (int b = a+1; b < traffic.Count; b++)
                    Check(!Hit(traffic.Boxes[a], traffic.Boxes[b]), $"Cars {a} and {b} overlap at {i/30f:F1} s");
                if (density == 0)
                    for (int c = traffic.BaseCount; c < traffic.Count; c++)
                        Check(traffic.Boxes[c].HalfWidth == 0, "A follower entered at the surveyed setting");
            }
            if (density == 0) baseline = peak;
            else Check(peak > baseline, $"Density {density} added no cars");
            costs += $"{(density > 0 ? ", " : "")}{peak} cars {watch.Elapsed.TotalMilliseconds*1000/frames:0} µs";

            // Lower the setting: followers leave only out of sight.
            traffic.Density = 0;
            for (int i = 0; i < 30*60; i++) { tram.Step(gt, 1f/30); traffic.Step(gt, 1f/30); }
            for (int c = traffic.BaseCount; c < traffic.Count; c++)
                Check(traffic.Boxes[c].HalfWidth == 0, "A follower stayed after the setting dropped");
        }
        var check = new StreetTraffic(Lanes, Ground, null, followerTiers: 2);
        Check(check.Count > check.BaseCount && check.BaseCount == PassingCars, "Followers changed the surveyed lanes");
        Console.WriteLine($"PASS  followers over 4 min: peak {costs}; no overlaps; leave when lowered");
    }
}
