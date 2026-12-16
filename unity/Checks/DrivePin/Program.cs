using System;
using System.Diagnostics;
using System.IO;
using PragueDrive;
using static System.MathF;

// Coordinates from the in-game Smíchov map (© OpenStreetMap contributors, ODbL 1.0).
static class Check
{
    static string Data(string file) => Path.Combine(AppContext.BaseDirectory, file);
    static readonly FreeDriveMap map = new(File.ReadAllText(Data("Route.csv")));
    static readonly DistrictGround ground = new(File.ReadAllBytes(Data("Ground.bytes")));
    static readonly DrivePin pin = new(map, ground);

    static void Require(bool condition, string message)
    {
        if (!condition) throw new Exception(message);
    }

    static float Gap(float dx, float dz) => Sqrt(dx * dx + dz * dz);

    static void Direct(float x, float z, bool walking = false)
    {
        pin.Update(x, z, walking);
        Require(pin.Active && !pin.Routed && pin.Line.Count == 0 &&
                Abs(pin.Metres - Gap(pin.X - x, pin.Z - z)) < .001f, "Expected direct distance only");
    }

    static void Route(float x, float z)
    {
        pin.Update(x, z, false);
        Require(pin.Active && pin.Routed && !pin.Arrived && pin.Line.Count >= 2, "Missing route");
        var line = pin.Line;
        Require(Gap(x - line[0].X, z - line[0].Z) <= 2.5f &&
                Gap(pin.X - line[^1].X, pin.Z - line[^1].Z) < .01f, "Wrong endpoints");
        float metres = 0;
        for (int i = 1; i < line.Count; i++)
            metres += Gap(line[i].X - line[i - 1].X, line[i].Z - line[i - 1].Z);
        Require(Abs(pin.Metres - metres) < .01f, "Displayed distance disagrees with route");
    }

    static void Selection()
    {
        Require(!pin.Active && pin.Line.Count == 0, "Unexpected initial pin");
        Require(pin.Set(15, 0, "Anděl", true) && pin.Snapped && pin.X == 0 && pin.Z == 0,
                "Did not use actual lane position");
        Route(-52, -203);
        float distance = pin.Metres;
        foreach (float bad in new[] { float.NaN, float.PositiveInfinity, float.NegativeInfinity, -3000, 500 })
            Require(!pin.Set(bad, 0, "", true) && !pin.Set(0, bad, "", false) &&
                    pin.Routed && pin.Metres == distance && pin.Name == "Anděl", "Invalid click replaced pin");
        Require(pin.Set(15.01f, 0, null, true) && !pin.Snapped && pin.X == 15.01f &&
                !pin.Routed && pin.Metres == 0, "Snap cap or stale line");
        Direct(-52, -203);
        Require(pin.Set(-197.93f, -55.97f, "Side road", false) && !pin.Snapped &&
                pin.X == -197.93f && pin.Z == -55.97f, "Moved an exact pin");
        Direct(0, 0);
        Require(pin.Set(pin.X, pin.Z, "Radlická", true) && pin.Snapped, "Failed explicit snap");
        Route(0, 0);
        Require(pin.Set(FreeDriveMap.East, FreeDriveMap.South, "", true), "Atlas corner rejected");
        Direct(0, 0);
        Console.WriteLine("PASS  Pin placement, rejected clicks, 15 m snap cap and exact selection");
    }

    static void Transitions()
    {
        pin.Set(-132, -1611, "K Závěrce", true);
        Route(-146, -222.6f);
        Require(pin.Metres > 2000, "Cut across blocks between detours");
        Direct(-146, -222.6f, true);
        Route(-146, -222.6f);
        Direct(-120.44f, -451.23f); // parallel street
        Direct(-236.21f, -1863.63f); // parked car
        Direct(-83.18f, -7.9f); // pavement
        var centre = map.At(40);
        float angle = centre.Yaw * PI / 180;
        float dx = Cos(angle), dz = -Sin(angle);
        Route(centre.X + 2.49f * dx, centre.Z + 2.49f * dz);
        Direct(centre.X + 2.51f * dx, centre.Z + 2.51f * dz);
        Route(centre.X + 2.49f * dx, centre.Z + 2.49f * dz);
        Route(-359, -1784);
        foreach (var start in map.Starts) Route(start.X, start.Z);
        pin.Update(float.NaN, 0, false);
        Require(!pin.Routed && !pin.Arrived && pin.Metres == 0, "Invalid player left stale route");
        Route(0, 0);
        pin.Set(25, -1791.25f, "Pod Závěrkou", false);
        Route(0, 0);
        Route(-142.36f, -1869.56f);
        Require(pin.Metres < 250, "Missed spur");
        Console.WriteLine("PASS  Both detours, walking, unsupported streets, six starts and spur");
    }

    static void Arrival()
    {
        pin.Set(15, 0, "Anděl", true);
        Direct(8.1f, 0);
        Require(!pin.Arrived, "Early arrival at original click");
        Direct(8, 0);
        Require(pin.Arrived, "Missed arrival");
        Direct(12, 0, true);
        Require(pin.Arrived, "Lost arrival while getting out");
        Direct(12.1f, 0, true);
        Require(!pin.Arrived, "Stuck at destination");
        Route(-52, -203);
        Direct(pin.X, pin.Z);
        Require(pin.Arrived && pin.Metres == 0, "Coincident points");
        pin.Clear();
        pin.Update(0, 0, false);
        Require(!pin.Active && !pin.Arrived && !pin.Routed && !pin.Snapped && pin.Name == "" &&
                pin.Metres == 0, "Clear left stale guidance");
        Console.WriteLine("PASS  Arrival at the marker, departure and clear");
    }

    static void Traverse(bool reverse)
    {
        var end = map.At(reverse ? 0 : map.Length);
        pin.Set(end.X, end.Z, end.Name, true);
        for (float s = 0; s < map.Length - 15; s += .25f)
        {
            var p = map.At(reverse ? map.Length - s : s);
            pin.Update(p.X, p.Z, false);
            Require(pin.Routed && Abs(pin.Metres - (map.Length - s)) < 3, "Lost progress on gold");
        }
        Direct(end.X, end.Z);
        Require(pin.Arrived, "Missed destination");
    }

    static void Main()
    {
        Selection();
        Transitions();
        Arrival();
        Traverse(false);
        Traverse(true);
        long before = GC.GetAllocatedBytesForCurrentThread();
        long start = Stopwatch.GetTimestamp();
        Traverse(false);
        Traverse(true);
        long ticks = Stopwatch.GetTimestamp() - start;
        Require(GC.GetAllocatedBytesForCurrentThread() == before, "Pin updates allocate");
        double us = 1e6 * ticks / Stopwatch.Frequency / (2 * Ceiling((map.Length - 15) * 4));
        Console.WriteLine($"PASS  Uphill and back at 0.25 m intervals, no allocations, {us:F2} µs/sample including map lookup");
    }
}
