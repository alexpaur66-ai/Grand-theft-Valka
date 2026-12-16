using System;
using System.Collections.Generic;
using System.IO;
using System.Numerics;
using System.Runtime.InteropServices;
using System.Text.Json;
using PragueDrive;

static class Program
{
    static void Check(bool pass, string explanation)
    {
        if (!pass) throw new InvalidDataException(explanation);
    }

    static void RunCar()
    {
        var car = new DriveModel();
        car.SetEnvironment((x, z) => new DriveSurface(0));
        var idle = new CabinReadings(car, false, false, false);
        Check(idle.Wheel == 0 && idle.Speed == 132 && idle.Gear == 1, "Stationary GT");
        Check(Math.Abs(idle.Tach - 98.057f) < .01f, "900 rpm idle");
        Check(!idle.Left && !idle.Right && !idle.Lights && !idle.Brake, "Off state");
        foreach (int side in new[] { -1, 1 })
        {
            car.Reset();
            for (int i = 0; i < 60; i++) car.Step(1/60f, 0, 0, side, false);
            var lockStop = new CabinReadings(car, true, side < 0, side > 0);
            Check(lockStop.Wheel * side < -430 && lockStop.Wheel * side > -440, "Steering ratio or sign");
            Check(lockStop.Lights && lockStop.Left == (side < 0) && lockStop.Right == (side > 0), "Tell-tales");
        }
        car.Reset();
        var gears = new HashSet<int>();
        for (int i = 0; i < 540; i++)
        {
            car.Step(1/60f, 1, 0, 0, false);
            var reading = new CabinReadings(car, false, false, false);
            gears.Add(reading.Gear);
            Check(Math.Abs((132 - reading.Speed) / 1.65f - car.Kph) < .01f, "Speed scale");
            Check(Math.Abs((132 - reading.Tach) * 7000 / 264 - car.Rpm) < .1f, "Tach scale");
            Check(reading.Oil <= idle.Oil && reading.Oil >= -99f, "Oil pressure or relief valve");
        }
        Check(gears.SetEquals(new[] { 1, 2, 3, 4 }), "Forward gears");
        car.Step(.08f, 0, 1, 0, false);
        var braking = new CabinReadings(car, false, true, true);
        Check(braking.Brake && braking.Left && braking.Right, "Brake and hazard lamps");
        for (int i = 0; i < 360; i++) car.Step(1/60f, 0, 1, 0, false);
        var reverse = new CabinReadings(car, false, false, false);
        Check(reverse.Gear == 0 && car.Speed < 0 && reverse.Speed < 132 && !reverse.Brake, "Reverse");
        Console.WriteLine("PASS  GT wheel, km/h, rpm, simulated oil pressure, five gears and four lamps");
    }

    static void CheckArt()
    {
        var root = new DirectoryInfo(AppContext.BaseDirectory);
        while (root != null && !Directory.Exists(Path.Combine(root.FullName, "Assets", "PragueDrive")))
            root = root.Parent;
        if (root == null) throw new DirectoryNotFoundException("Unity project");
        string resources = Path.Combine(root.FullName, "Assets", "PragueDrive", "Resources");
        var fields = new JsonSerializerOptions { IncludeFields = true };
        var parts = new HashSet<string>();
        var channels = new HashSet<string>();
        MeshPack.Read(File.ReadAllBytes(Path.Combine(resources, "Cabin", "Cockpit.bytes")),
            json => JsonSerializer.Deserialize<MeshPack.Manifest>(json, fields), mesh =>
        {
            var item = mesh.Info;
            parts.Add(item.part);
            Check(channels.Add(item.part + "/" + item.name), "Duplicate part and finish");
            if (item.texture.Length > 0)
                Check(File.Exists(Path.Combine(resources, item.texture + ".png")), item.texture);
            foreach (float uv in mesh.UVs) Check(uv >= 0 && uv <= 1, "Unclamped transfers");
            if (item.part == "rearGlass")
            {
                Check(item.name == "chrome" && item.hasUV && item.texture.Length == 0, "Static mirror fallback");
                var points = MemoryMarshal.Cast<float, Vector3>(mesh.Positions);
                var uv = MemoryMarshal.Cast<float, Vector2>(mesh.UVs);
                float unit = MathF.PI / 180;
                var pose = Quaternion.CreateFromAxisAngle(Vector3.UnitX, -8*unit)
                         * Quaternion.CreateFromAxisAngle(Vector3.UnitY, 19*unit);
                var centre = new Vector3(-.057f, 1.222f, .334f);
                for (int i = 0; i < points.Length; i++)
                {
                    var p = Vector3.Transform(points[i] - centre, Quaternion.Inverse(pose));
                    var expected = new Vector2(.5f - p.X/.207f, .5f + p.Y/.055f);
                    Check(Vector2.Distance(uv[i], expected) < .00001f, "Mirror orientation or crop");
                }
            }
            if (item.part == "speed" || item.part == "oil" || item.part == "tach")
            {
                float reach = 0;
                foreach (var v in MemoryMarshal.Cast<float, Vector3>(mesh.Positions))
                {
                    Check(Math.Abs(v.X) < .004 && Math.Abs(v.Z) < .002, "Off-centre spindle");
                    reach = Math.Max(reach, v.Y);
                }
                Check(Math.Abs(reach - (item.part == "oil" ? .0378f : .0648f)) < .001, "Needle length");
            }
            if (item.part == "wheel" && item.name == "wood")
                foreach (var v in MemoryMarshal.Cast<float, Vector3>(mesh.Positions))
                    Check(Math.Abs(new Vector2(v.X, v.Y).Length() - .176f) < .016, "Rim centre or thickness");
        });
        Check(parts.SetEquals(new[] { "fixed", "rearGlass", "wheel", "tach", "speed", "oil", "left", "right", "brake",
                                     "lights", "gear0", "gear1", "gear2", "gear3", "gear4" }), "Incomplete cockpit");
        Check(channels.Contains("fixed/paint") && channels.Contains("fixed/lens"), "Missing bonnet or glass");
        MeshPack.Read(File.ReadAllBytes(Path.Combine(resources, "Car", "Vltava.bytes")),
            json => JsonSerializer.Deserialize<MeshPack.Manifest>(json, fields), mesh =>
        {
            if (mesh.Info.part == "shadow" || mesh.Info.part.StartsWith("wheel") ||
                mesh.Info.part.StartsWith("caliper")) return;
            float tilt = MathF.PI * 3.5f / 180;
            var direction = new Vector3(0, -MathF.Sin(tilt), -MathF.Cos(tilt));
            var origin = new Vector3(-.057f, 1.222f, .334f);
            foreach (var vertex in MemoryMarshal.Cast<float, Vector3>(mesh.Positions))
                Check(Vector3.Dot(vertex - origin, direction) < 2.56f, "GT pierces rear camera near plane");
        });
        Console.WriteLine("PASS  cockpit pivots, static mirror fallback, UV orientation and rear body clearance");
    }

    static void Main()
    {
        RunCar();
        CheckArt();
    }
}
