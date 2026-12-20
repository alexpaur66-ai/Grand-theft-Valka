using System;
using System.Collections.Generic;
using System.IO;
using PragueDrive;

// Boundary checks for the east bound. Compiles the player's own C# from the
// checkout given by -p:Repo. Points are game metres (+X east, +Z north) from
// the #324 route contract at 9d8869c (OSM-derived, ODbL 1.0).
static class Program
{
    static string Data(string f) => Path.Combine(AppContext.BaseDirectory, f);
    static int failed, passed;
    static readonly List<string> report = new();

    static void Check(bool ok, string what)
    {
        if (ok) { passed++; } else { failed++; Console.Error.WriteLine("FAIL  " + what); }
    }

    static void Note(string line) { report.Add(line); Console.WriteLine(line); }

    // Vrázova and Svornosti centreline points east of x 300 (contract legs 3 and 4).
    static readonly (string name, float x, float z)[] East =
    {
        ("Vrázova x 320", 320f, -82.14f), ("Vrázova x 326", 326f, -81.31f), ("Vrázova x 336", 336f, -79.92f),
        ("Vrázova end", 344.75f, -78.7f), ("Svornosti mid", 350.2f, -111.69f), ("Plachty corner", 355.65f, -144.67f),
        ("x 398", 398f, -111.69f), ("x 399", 399f, -111.69f), ("x 408", 408f, -111.69f),
    };

    static int Main(string[] args)
    {
        const float vrazovaZ = -111.69f; // Svornosti mid-block (350.2, -111.69)
        var map = new FreeDriveMap(File.ReadAllText(Data("Route.csv")));
        var ground = new DistrictGround(File.ReadAllBytes(Data("Ground.bytes")));
        Note($"FreeDriveMap.East = {FreeDriveMap.East}, ground triangles {ground.TriangleCount}");

        // Recovery: driving needs 10 m inset, on foot 0 m; NaN always recovers.
        foreach (var (name, x, z) in East)
        {
            bool drive = FreeDriveMap.NeedsRecovery(x, z, false), foot = FreeDriveMap.NeedsRecovery(x, z, true);
            bool contains = ground.Contains(x, z);
            Note($"{name,-16} ({x}, {z}): drive recovers {drive}, on foot recovers {foot}, ground cell {contains}, edge {FreeDriveMap.EdgeDistance(x, z):F1} m");
            bool wantDrive = !(FreeDriveMap.East - x >= 10);
            Check(drive == wantDrive, name + " drive threshold");
        }
        Check(FreeDriveMap.NeedsRecovery(float.NaN, 0, false) && FreeDriveMap.NeedsRecovery(0, float.NaN, true) &&
              FreeDriveMap.NeedsRecovery(float.PositiveInfinity, 0, true), "NaN/infinity recover");
        Check(FreeDriveMap.NeedsRecovery(FreeDriveMap.East + .01f, vrazovaZ, true), "past east edge on foot recovers");
        Check(FreeDriveMap.NeedsRecovery(FreeDriveMap.West - .01f, -900, true) &&
              FreeDriveMap.NeedsRecovery(0, FreeDriveMap.South - .01f, true) &&
              FreeDriveMap.NeedsRecovery(0, FreeDriveMap.North + .01f, true), "other three edges unchanged");
        Check(map.Recover(float.NaN, 0, 0).Station == map.Starts[0].Station, "NaN recovers to Anděl start");

        // Map camera: the atlas is (East-West) x (North-South) metres at 1.5 px/m.
        float w = FreeDriveMap.East - FreeDriveMap.West, h = FreeDriveMap.North - FreeDriveMap.South;
        var cam = MapCamera.ForFreeDriveMap();
        Check(cam.SetViewport(w * 1.5f, h * 1.5f), "atlas viewport");
        Note($"Atlas viewport {w * 1.5f}x{h * 1.5f} px, fit {cam.PixelsPerMetre:F4} px/m");
        Check(Math.Abs(cam.PixelsPerMetre - 1.5f) < 1e-4f, "fit at 1.5 px/m");
        // Independent coordinates: atlas.py draws a point at ((x-West)*3, (North-z)*3) and halves the image.
        (string, float, float)[] probes = { ("Anděl start", 0, 0), ("Na Bělidle cut", 145.03f, -38.07f),
            ("Nádražní join", 72.68f, -131.81f), ("Svornosti", 350.2f, vrazovaZ), ("south-west corner", -432, -2160) };
        float worst = 0;
        foreach (var (name, x, z) in probes)
        {
            bool inside = x <= FreeDriveMap.East;
            cam.WorldToScreen(x, z, out float px, out float py);
            float ax = (x - FreeDriveMap.West) * 1.5f, ay = (FreeDriveMap.North - z) * 1.5f;
            float err = MathF.Max(MathF.Abs(px - ax), MathF.Abs(py - ay));
            worst = MathF.Max(worst, err);
            cam.ScreenToWorld(px, py, out float bx, out float bz);
            Note($"{name,-18} ({x}, {z}) -> camera px ({px:F2}, {py:F2}) atlas px ({ax:F2}, {ay:F2}) inside {inside}");
            Check(err < .01f && MathF.Abs(bx - x) < .01f && MathF.Abs(bz - z) < .01f, name + " projection");
        }
        Note($"Worst camera vs atlas.py pixel difference {worst:F4} px");

        // Aspects: phone portrait/landscape, 4:3, 16:9, 21:9 all fit the whole atlas and round-trip.
        foreach (var (vw, vh) in new[] { (1080f, 2400f), (2400f, 1080f), (1024f, 768f), (1920f, 1080f), (3440f, 1440f) })
        {
            var c = MapCamera.ForFreeDriveMap();
            Check(c.SetViewport(vw, vh), "viewport");
            float fit = MathF.Min(vw / w, vh / h);
            Check(MathF.Abs(c.PixelsPerMetre - fit) < 1e-5f, $"fit {vw}x{vh}");
            Check(c.VisibleEast >= FreeDriveMap.East - .01f && c.VisibleWest <= FreeDriveMap.West + .01f, $"whole width visible {vw}x{vh}");
            c.CenterOnPlayer(350.2f, vrazovaZ, 2);
            c.WorldToScreen(350.2f, vrazovaZ, out float sx, out float sy);
            Check(sx >= 0 && sx <= vw && sy >= 0 && sy <= vh, $"Svornosti on screen when centred {vw}x{vh}");
            Note($"Viewport {vw}x{vh}: fit {fit:F4} px/m, Svornosti centred at ({sx:F0}, {sy:F0})");
        }

        // Pins east of the old edge.
        var pin = new DrivePin(map, ground);
        bool pinEast = pin.Set(350.2f, vrazovaZ, "Svornosti", false);
        Note($"Pin at Svornosti accepted {pinEast}");
        Check(pinEast == (FreeDriveMap.EdgeDistance(350.2f, vrazovaZ) >= 0), "pin follows the bound");
        Check(!pin.Set(FreeDriveMap.East + 1, vrazovaZ, "", false), "pin past the bound rejected");
        Check(!pin.Set(float.NaN, 0, "", false), "NaN pin rejected");

        // Saved parking records: old ones stay valid; new east ones only valid with the new bound.
        string old = new ParkingRecord(ParkingVehicle.VltavaGt, 300f, vrazovaZ, 90, 900, 0).Encode();
        string east = new ParkingRecord(ParkingVehicle.Crossover, 380f, vrazovaZ, 90, 900, 0).Encode();
        var r1 = ParkingRecord.Decode(old, out _);
        var r2 = ParkingRecord.Decode(east, out _);
        Note($"Saved record x 300: {r1}; x 380: {r2}");
        Check(r1 == ParkingResult.Ok, "old record compatible");
        Check((r2 == ParkingResult.Ok) == (380 <= FreeDriveMap.East), "east record follows the bound");

        Note($"{passed} passed, {failed} failed");
        return failed == 0 ? 0 : 1;
    }
}
