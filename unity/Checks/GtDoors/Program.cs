using System;
using System.IO;
using System.Linq;
using System.Text.Json;
using PragueDrive;

// The runtime swing must agree with the bake's hinge, angle and envelope
// (Tools/Car/doors.json). When the resource already holds the doors, sweep
// the real panels with the runtime rotation and compare.
static class Program
{
    static void Check(bool pass, string reason)
    {
        if (!pass) throw new InvalidDataException(reason);
    }

    static string Unity()
    {
        var root = new DirectoryInfo(AppContext.BaseDirectory);
        while (root != null && !Directory.Exists(Path.Combine(root.FullName, "Assets", "PragueDrive")))
            root = root.Parent;
        return root?.FullName ?? throw new DirectoryNotFoundException("Unity project");
    }

    static void CheckSetter()
    {
        Check(GtDoorSwing.Clamp(float.NaN) == 0 && GtDoorSwing.Clamp(-2) == 0 && GtDoorSwing.Clamp(7) == 1
              && GtDoorSwing.Clamp(.25f) == .25f, "Normalized opening");
        Check(GtDoorSwing.Yaw(false, 0) == 0 && GtDoorSwing.Yaw(true, 0) == 0, "Shut doors stay square");
        Check(GtDoorSwing.Yaw(false, 1) == GtDoorSwing.MaxAngle && GtDoorSwing.Yaw(true, 1) == -GtDoorSwing.MaxAngle,
            "Mirrored swing");
        // A point on the trailing edge, 1.4 m aft of the hinge and 5 cm inboard.
        for (float open = 0; open <= 1; open += .125f)
        {
            var l = GtDoorSwing.Swing(false, open, .05f, -1.4f);
            var r = GtDoorSwing.Swing(true, open, -.05f, -1.4f);
            Check(MathF.Abs(l.X + r.X) < 1e-5f && MathF.Abs(l.Z - r.Z) < 1e-5f, "Left and right mirror");
            if (open > 0)
            {
                var less = GtDoorSwing.Swing(true, open - .125f, -.05f, -1.4f);
                Check(r.X > less.X, "Right trailing edge moves outward");
            }
        }
        var shut = GtDoorSwing.Swing(true, 0, -.1f, -1.2f);
        Check(MathF.Abs(shut.X - (GtDoorSwing.HingeX - .1f)) < 1e-6f && MathF.Abs(shut.Z - (GtDoorSwing.HingeZ - 1.2f)) < 1e-6f,
            "Shut doors keep the baked position");
        Console.WriteLine("PASS  normalized setter, mirrored outward swing and closed fit");
    }

    static void Main()
    {
        CheckSetter();
        string unity = Unity();
        using var report = JsonDocument.Parse(File.ReadAllText(Path.Combine(unity, "Tools", "Car", "doors.json")));
        var root = report.RootElement;
        var hinge = root.GetProperty("hinge").EnumerateArray().Select(v => v.GetSingle()).ToArray();
        Check(MathF.Abs(hinge[0] - GtDoorSwing.HingeX) < 1e-4f && MathF.Abs(hinge[2] - GtDoorSwing.HingeZ) < 1e-4f,
            "Hinge differs from the bake");
        Check(root.GetProperty("maxOpen").GetSingle() == GtDoorSwing.MaxAngle, "Maximum angle differs from the bake");
        foreach (var hit in root.GetProperty("intrusion").EnumerateObject())
            Check(hit.Value.GetProperty("depth").GetSingle() <= .002f, hit.Name + " passes through the body");
        Console.WriteLine("PASS  hinge, angle and body clearance agree with Tools/Car/doors.json");

        var fields = new JsonSerializerOptions { IncludeFields = true };
        var bytes = File.ReadAllBytes(Path.Combine(unity, "Assets", "PragueDrive", "Resources", "Car", "Vltava.bytes"));
        float outer = float.MinValue, rear = float.MaxValue;
        int panels = 0;
        MeshPack.Read(bytes, json => JsonSerializer.Deserialize<MeshPack.Manifest>(json, fields), mesh =>
        {
            if (mesh.Info.part != "doorR") return;
            panels++;
            var p = mesh.Positions;
            for (int i = 0; i < p.Length; i += 3)
            {
                var at = GtDoorSwing.Swing(true, 1, p[i], p[i + 2]);
                outer = MathF.Max(outer, at.X);
                rear = MathF.Min(rear, at.Z);
            }
        });
        if (panels == 0)
        {
            Console.WriteLine("SKIP  Car/Vltava.bytes predates the door split. Rebake with Tools/Car/bake.py");
            return;
        }
        var wide = root.GetProperty("envelope").EnumerateArray().Last();
        Check(MathF.Abs(outer - wide.GetProperty("outer").GetSingle()) < .001f &&
              MathF.Abs(rear - wide.GetProperty("rear").GetSingle()) < .001f, "Runtime swing differs from the baked envelope");
        Console.WriteLine($"PASS  {panels} right door batches swing to {outer:0.000} m outboard, tail at z {rear:0.000} m");
    }
}
