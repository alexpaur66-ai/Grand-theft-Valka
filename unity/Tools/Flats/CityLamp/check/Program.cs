using System;
using System.IO;
using System.Numerics;
using PragueDrive;

// Offline checks for the bedside lamp runtime (no Unity): ownership of E,
// the partition, session state, shader vectors and allocation.
static class Program
{
    static int failures;

    static void Check(bool ok, string what)
    {
        Console.WriteLine((ok ? "PASS  " : "FAIL  ") + what);
        if (!ok) failures++;
    }

    static int Main()
    {
        string Read(string n) => File.ReadAllText(Path.Combine(AppContext.BaseDirectory, n));
        var city = new FlatPlan("City", Read("CityPlan.csv"));
        var hill = new FlatPlan("Hill", Read("HillPlan.csv"));
        var lamp = new CityLamp(city);
        var car = new DriveModel();

        bool At(float x, float z)
        {
            city.Walker.Arrive(car, city.At(x, z), city.Yaw);
            return lamp.Owns(city);
        }

        Check(At(-1.33f, 5.57f), "Owns E at the closest bedroom standing point (-1.33, 5.57)");
        Check(!At(-1.33f, 5.00f), "No switching through the partition from the living room (-1.33, 5.00)");
        Check(!At(.40f, 6.70f), "Picture frame keeps E beside it (0.40, 6.70)");
        Check(!At(-1.10f, 7.90f), "Radio keeps E at the bedside (-1.10, 7.90)");
        Check(!At(-2.80f, 6.40f), "Out of reach at the foot of the bed (-2.80, 6.40)");
        Check(!lamp.Owns(hill) && !lamp.Owns(null), "Only in the Anděl flat");

        // Area sweep on a 2 cm grid, local frame, against checks.py (which
        // also removes positions blocked by furniture, so this is larger).
        int owned = 0;
        for (float x = -3.95f; x < 3.95f; x += .02f)
            for (float z = .25f; z < 8.75f; z += .02f)
                if (At(x, z)) owned++;
        float area = owned * .0004f;
        Console.WriteLine($"      owned plan area before furniture: {area:F2} m²");
        Check(area > 2.2f && area < 3.3f, "Owned area is the reach disc beyond the partition minus nearer actions");

        // Session state survives leaving: the object lives with FlatView.
        Check(!lamp.On && lamp.Light(city) == Vector4.Zero, "Starts off");
        Check(lamp.Toggle() == "Bedside lamp on" && lamp.On, "Toggles on");
        city.Walker.Reset();
        Check(lamp.On && lamp.Light(city).W == 1 && lamp.Light(hill) == Vector4.Zero && lamp.Light(null) == Vector4.Zero,
              "Stays on after leaving; shader vector only inside the Anděl flat");
        Check(lamp.Prompt == "E    Switch off the bedside lamp", "Prompt follows state");
        lamp.Toggle();

        // Shader vectors: the bulb and the zone plane reproduce local depth.
        var b = lamp.Bulb;
        float depth = lamp.ZonePlane.Z - (b.X * lamp.ZonePlane.X + b.Z * lamp.ZonePlane.Y);
        Console.WriteLine($"      bulb district ({b.X:F4}, {b.Y:F4}, {b.Z:F4}), local depth {depth:F4}");
        Check(MathF.Abs(depth - CityLamp.BulbZ) < 1e-3f && MathF.Abs(lamp.Depth(b.X, b.Z) - CityLamp.BulbZ) < 1e-3f,
              "Zone plane gives the bulb's local depth");

        city.Walker.Arrive(car, city.At(-1.33f, 5.57f), city.Yaw);
        lamp.Owns(city);
        long before = GC.GetAllocatedBytesForCurrentThread();
        int hits = 0;
        for (int i = 0; i < 100000; ++i)
        {
            if (lamp.Owns(city)) hits++;
            if (lamp.Light(city).W > 2) hits--;
        }
        long bytes = GC.GetAllocatedBytesForCurrentThread() - before;
        Console.WriteLine($"      100,000 Owns + Light calls: {bytes} bytes allocated");
        Check(bytes == 0 && hits == 100000, "No allocation per frame");
        return failures == 0 ? 0 : 1;
    }
}
