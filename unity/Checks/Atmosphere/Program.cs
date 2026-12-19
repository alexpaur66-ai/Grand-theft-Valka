using System;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Runtime.CompilerServices;
using System.Text.Json;
using PragueDrive;

static class Program
{
    static string Data(string file) => Path.Combine(AppContext.BaseDirectory, file);
    static void Check(bool ok, string message) { if (!ok) throw new Exception(message); }

    // Exercise the same call site before sampling. In a cold process the runtime
    // can promote the loop while Main is running. Keep the measured pass separate
    // from deserialization and the LINQ reference calculation.
    [MethodImpl(MethodImplOptions.NoInlining | MethodImplOptions.AggressiveOptimization)]
    static long SelectionBytes(LampField field, Vector3[] eyes)
    {
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 20000; i++) field.Select(eyes[i % eyes.Length]);
        return GC.GetAllocatedBytesForCurrentThread() - before;
    }

    static void CheckPortal(LampField field)
    {
        // One continuous diffuser under the Ženské domovy lintel. An extra
        // glowing cap must not count as another lamp at the entrance.
        var centre = new Vector3(-76.59872f, 8.90499f, -373.74798f);
        var nearby = field.Lights.Where(p => Vector3.Distance(p, centre) < 1).ToArray();
        Check(nearby.Length == 1 && Vector3.Distance(nearby[0], centre) < .0001f,
            "Expected one recessed portal lens at the transom");
        var eye = new Vector3(-77.18f, 7.73f, -369.92f);
        var nearest = field.Select(eye)[0];
        Check(nearest == new Vector4(nearby[0], 1), "Portal lamp missing or fading at the door");
    }

    static void CheckSideEntry(LampField field)
    {
        var centre = new Vector3(-33.256f, 7.766f, -400.944f);
        var nearby = field.Lights.Where(p => Vector3.Distance(p, centre) < .01f).ToArray();
        Check(nearby.Length == 1, "Expected one Stroupežnického lens under the lintel");
        var nearest = field.Select(new Vector3(-31.18f, 7.08f, -399.49f))[0];
        Check(new Vector3(nearest.X, nearest.Y, nearest.Z) == nearby[0] && nearest.W > .8f,
            "Side-entry lamp missing or fading on the pavement");
    }

    static void CheckTerminal(LampField field, int fixtureCount)
    {
        // Lens centres, rounded to the nearest decimetre. Seven platform
        // lights, the north court, then street lamps by the station and hill.
        var expected = new Vector3[]
        {
            new Vector3(51f, 5.5f, -388.5f), new Vector3(65.2f, 5.5f, -377.2f),
            new Vector3(40.4f, 5.8f, -375.2f), new Vector3(54.7f, 5.8f, -363.9f),
            new Vector3(31.4f, 6.2f, -363.7f), new Vector3(45.7f, 6.2f, -352.3f),
            new Vector3(60f, 6.2f, -341f), new Vector3(-55.9f, 13.9f, -342.3f),
            new Vector3(6.6f, 10.8f, -332.1f), new Vector3(32.6f, 9.5f, -326.9f),
            new Vector3(59.9f, 9.5f, -321.4f), new Vector3(86.1f, 9.9f, -316.2f),
            new Vector3(148.1f, 9.9f, -310.3f), new Vector3(161.6f, 9.6f, -338.8f),
            new Vector3(172, 9.6f, -360.6f), new Vector3(172.8f, 9.6f, -390.2f),
            new Vector3(119.3f, 10.2f, -301.7f), new Vector3(141.2f, 8.7f, -398.1f),
            new Vector3(110.9f, 8.3f, -404.3f),
            new Vector3(-26.2f, 61.2f, -1987.2f), new Vector3(-14.7f, 59.4f, -2018.5f),
            new Vector3(.3f, 60f, -2045.3f), new Vector3(18.9f, 59.6f, -2076.1f),
            new Vector3(32.2f, 58.8f, -2104.5f), new Vector3(42.1f, 60f, -2139.7f)
        };
        var lamps = field.Lights.Skip(fixtureCount).ToArray();
        Check(lamps.Length == expected.Length, $"Expected {expected.Length} new lamps, found {lamps.Length}");
        foreach (var centre in expected)
        {
            var nearby = lamps.Where(lamp => Vector3.Distance(lamp, centre) < .2f).ToArray();
            Check(nearby.Length == 1, $"Expected one terminal lamp near {centre}");
            bool selected = false;
            foreach (var slot in field.Select(centre - new Vector3(0, 6, 0)))
                selected |= slot.W > 0 && new Vector3(slot.X, slot.Y, slot.Z) == nearby[0];
            Check(selected, $"Terminal lamp does not light the street near {centre}");
        }
    }

    static void CheckReturnLamps(LampField field, int first)
    {
        // Nine estimated hill lights, in order along the fitted one-way link.
        var expected = new Vector3[]
        {
            new Vector3(-27.635f, 51.820f, -1354.835f),
            new Vector3(-54.615f, 49.684f, -1340.492f),
            new Vector3(-89.973f, 47.201f, -1331.514f),
            new Vector3(-118.723f, 45.372f, -1332.956f),
            new Vector3(-150.784f, 42.966f, -1343.345f),
            new Vector3(-134.628f, 40.545f, -1324.784f),
            new Vector3(-102.230f, 38.066f, -1306.789f),
            new Vector3(-76.976f, 36.232f, -1292.533f),
            new Vector3(-21.894f, 32.327f, -1262.582f)
        };
        // Twelve photo-based Pod Závěrkou lamps and 17 mapped hill lamps follow the return lamps
        // in the same pack (HillFurniture/placements.json, evidence.json).
        Check(field.Lights.Count == first + expected.Length + HillLamps, "Check fixture lamp count and lens colours");
        for (int i = 0; i < expected.Length; ++i)
        {
            var light = field.Lights[first + i];
            Check(Vector3.Distance(light, expected[i]) < .005f, $"Shifted return lamp {i}");
            Check(field.Select(light - new Vector3(0, 5, 0))[0] == new Vector4(light, 1),
                $"Return lamp {i} does not light the verge");
        }
        // The mapped stop is unlit. Even on level ground, no street lamp
        // can contribute within the shader's squared-distance cutoff.
        var stop = new Vector2(-55.48f, -1280.239f);
        foreach (var light in field.Lights)
            Check(Vector2.DistanceSquared(stop, new Vector2(light.X, light.Z)) > 380, "Lamp spills onto the stop");
    }

    const int HillLamps = 12 + 17;

    static void CheckHillLamps(LampField field, int first)
    {
        using var doc = JsonDocument.Parse(File.ReadAllText(Data("evidence.json")));
        var mapped = doc.RootElement.GetProperty("nodes").EnumerateArray()
            .Where(n => n.GetProperty("kind").GetString() == "street_lamp")
            .Select(n => new Vector2(n.GetProperty("x").GetSingle(), n.GetProperty("z").GetSingle())).ToArray();
        Check(mapped.Length == 17, $"Expected 17 mapped hill lamps, found {mapped.Length}");
        var hill = field.Lights.Skip(first).Take(HillLamps).ToArray();
        Check(hill.Length == HillLamps, "Hill lamps missing");
        // Each mapped lamp keeps a lens within the pole shift (5.4 m) plus the 1.2 m arm.
        foreach (var node in mapped)
            Check(hill.Any(l => Vector2.Distance(node, new Vector2(l.X, l.Z)) < 7), $"No lens near mapped lamp {node}");
        foreach (var lamp in hill)
        {
            var near = field.Select(lamp - new Vector3(0, 5, 0))[0];
            Check(near == new Vector4(lamp, 1), $"Hill lamp {lamp} does not light the verge");
        }
    }

    static void CheckHouseLights(LampField field, Vector3[] eyes)
    {
        var centres = new[]
        {
            new Vector3(-10.497f, 55.893f, -1936.054f),
            new Vector3(-47.016f, 59.950f, -1968.484f)
        };
        foreach (var centre in centres)
        {
            var lens = field.Lights.Single(p => Vector3.Distance(centre, p) < .01f);
            Check(field.Select(centre-Vector3.UnitY)[0] == new Vector4(lens, 1),
                  $"Fading porch light at {centre}");
        }
        // Densify the climbing driving line through the Pod Děvínem turn.
        // Keep every street light inside LampLight's squared range active.
        int tested = 0;
        for (int i = 1; i < eyes.Length; i++)
        {
            int steps = (int)Math.Ceiling(Vector3.Distance(eyes[i-1], eyes[i]));
            for (int j = 0; j < steps; ++j)
            {
                var eye = Vector3.Lerp(eyes[i-1], eyes[i], (float)j/steps);
                if (eye.Z > -1880 || eye.Z < -2010) continue;
                var selected = field.Select(eye);
                foreach (var lamp in field.Lights)
                {
                    if (Vector3.DistanceSquared(eye, lamp) >= 380) continue;
                    bool active = false;
                    foreach (var slot in selected)
                        active |= slot.W > 0 && new Vector3(slot.X, slot.Y, slot.Z) == lamp;
                    Check(active, $"New porch light displaced a nearby lamp at {eye}");
                    tested++;
                }
            }
        }
        Check(tested > 0, "Missing hill route for porch light checks");
        Console.WriteLine($"PASS  Porch lights and {tested} nearby lamp samples on the hill");
    }

    static void Main()
    {
        CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
        var field = new LampField();
        foreach (var lamp in field.Select(Vector3.Zero)) Check(lamp.W == 0, "Light before fixtures loaded");
        var settings = new JsonSerializerOptions { IncludeFields = true };
        void ReadFixtures(string key, MeshPack.Consumer collectExcluded = null)
        {
            MeshPack.Read(File.ReadAllBytes(Data(Path.GetFileName(key) + ".bytes")),
                s => JsonSerializer.Deserialize<MeshPack.Manifest>(s, settings), geometry =>
                {
                    if (MeshPack.IsFixtureBatch(key, geometry.Info)) field.Collect(geometry);
                    else collectExcluded?.Invoke(geometry);
                });
        }
        ReadFixtures("Smichov/Domovy");
        Check(field.Lights.Count == 1, "Domovy must contribute just the side-entry lens");
        int firstFixture = field.Lights.Count;
        ReadFixtures("Smichov/Fixtures");
        int fixtureCount = field.Lights.Count;
        CheckReturnLamps(field, firstFixture + 116);
        CheckHillLamps(field, firstFixture + 116 + 9);
        ReadFixtures("Smichov/Konvarce");
        Check(field.Lights.Count == fixtureCount+2, "Expected exactly two house entry lights");
        var excluded = new LampField();
        ReadFixtures("Smichov/Terminal", excluded.Collect);
        CheckTerminal(field, fixtureCount+2);
        CheckPortal(field);
        CheckSideEntry(field);
        Check(excluded.Lights.Count > 0, "Expected excluded terminal canopy geometry with lamp colours");
        Check(File.ReadAllText(Data("PragueSurface.shader")).Contains($"_PragueLamps[{LampField.Slots}]"),
            "Light slot count differs from the shader");
        var eyes = File.ReadLines(Data("Route.csv")).Skip(1).Select(line =>
        {
            var f = line.Split(',');
            return new Vector3(float.Parse(f[1]), float.Parse(f[2]) + 2, float.Parse(f[3]));
        }).ToArray();
        Check(eyes.Length >= 180, "Expected full hill route");
        CheckHouseLights(field, eyes);
        int lit = 0;
        foreach (Vector3 camera in eyes)
        {
            var found = field.Select(camera);
            var sorted = field.Lights.OrderBy(x => Vector3.DistanceSquared(camera, x)).ToArray();
            float radius2 = Math.Min(52 * 52, Vector3.DistanceSquared(camera, sorted[LampField.Slots]));
            for (int i = 0; i < found.Length; i++)
            {
                float t = Math.Clamp((radius2 - Vector3.DistanceSquared(camera, sorted[i])) / 650, 0, 1);
                var l = found[i];
                Check(Math.Abs(l.W - t*t*(3-2*t)) < .00001f, "Incorrect street-light falloff");
                if (t <= 0) continue;
                Check(new Vector3(l.X, l.Y, l.Z) == sorted[i], "Nearest light mismatch");
                lit++;
            }
        }
        Check(lit > eyes.Length, "No useful lamp coverage");
        foreach (var lamp in field.Select(new Vector3(4000, 90, 3000))) Check(lamp.W == 0, "Stale active light");
        SelectionBytes(field, eyes);
        long bytes = SelectionBytes(field, eyes);
        Check(bytes == 0, $"Allocated {bytes} bytes during 20,000 lamp selections");
        Console.WriteLine($"PASS  {field.Lights.Count} lamp centres, {eyes.Length} viewpoints, {lit} local lights, no allocations");
    }
}
