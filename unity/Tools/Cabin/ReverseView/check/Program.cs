using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Text;
using PragueDrive;

// Checks ReverseMirrorShape and writes its geometry and lens for the Python audit.
// dotnet run -c Release --project unity/Tools/Cabin/ReverseView/check -- [--dump file.json]
static class Program
{
    static int failures;
    static void Check(bool ok, string what)
    {
        if (ok) return;
        failures++;
        Console.WriteLine("FAIL " + what);
    }

    static string F(float v) => v.ToString("R", CultureInfo.InvariantCulture);
    static string V(Vector3 v) => $"[{F(v.X)},{F(v.Y)},{F(v.Z)}]";

    static string Part(ReverseMirrorShape.Part p)
    {
        var s = new StringBuilder("{\"positions\":[");
        s.Append(string.Join(",", p.Positions.Select(V)));
        s.Append("],\"normals\":[").Append(string.Join(",", p.Normals.Select(V)));
        s.Append("],\"uvs\":[").Append(string.Join(",", p.Uvs.Select(q => $"[{F(q.X)},{F(q.Y)}]")));
        s.Append("],\"indices\":[").Append(string.Join(",", p.Indices)).Append("]}");
        return s.ToString();
    }

    static void Winding(ReverseMirrorShape.Part p, string name)
    {
        int bad = 0;
        for (int t = 0; t < p.Indices.Count; t += 3)
        {
            var a = p.Positions[p.Indices[t]];
            var b = p.Positions[p.Indices[t + 1]];
            var c = p.Positions[p.Indices[t + 2]];
            var g = Vector3.Cross(b - a, c - a);
            if (g.LengthSquared() < 1e-14f) bad++;
            else if (Vector3.Dot(g, p.Normals[p.Indices[t]]) <= 0) bad++;
        }
        Check(bad == 0, $"{name}: {bad} triangles wound against their normal");
    }

    static int Main(string[] args)
    {
        var glass = ReverseMirrorShape.Glass();
        var housing = ReverseMirrorShape.Housing();
        Winding(glass, "glass");
        Winding(housing, "housing");
        Check(glass.Uvs.All(q => q.X > 0 && q.X < 1 && q.Y > 0 && q.Y < 1), "glass image inside the texture");
        float minU = glass.Uvs.Min(q => q.X), maxU = glass.Uvs.Max(q => q.X);
        float minV = glass.Uvs.Min(q => q.Y), maxV = glass.Uvs.Max(q => q.Y);
        Check(maxU - minU > .9f && maxV - minV > .75f, "glass uses most of the texture");
        // Both calibrations use the same reflected view basis.
        ReverseMirrorShape.Axes(out var n, out var u, out _);
        var right = ReverseMirrorShape.Uv(ReverseMirrorShape.Centre + u * .08f);
        var left = ReverseMirrorShape.Uv(ReverseMirrorShape.Centre - u * .08f);
        Check(right.X > left.X, "UV direction follows the reflected camera");
        Console.WriteLine($"u axis {V(u)}; uv at +u {right.X:F3}, at -u {left.X:F3}");
        // Reflection law at the centre.
        var e = Vector3.Normalize(ReverseMirrorShape.Eye - ReverseMirrorShape.Centre);
        var f = ReverseMirrorShape.LensForward;
        float worst = 0;
        foreach (var p in glass.Positions)
        {
            // The ray from the virtual eye through any glass point, reflected,
            // must run back to the driver's eye.
            var ray = Vector3.Normalize(p - ReverseMirrorShape.VirtualEye);
            var back = ray - 2 * Vector3.Dot(ray, n) * n;
            worst = Math.Max(worst, Vector3.Distance(-back, Vector3.Normalize(ReverseMirrorShape.Eye - p)));
        }
        Check(worst < 1e-5f, "virtual eye reproduces the driver's reflected sightlines");
        Check(Vector3.Dot(n, e) > 0, "glass faces the driver");
        ReverseMirrorShape.LensBasis(out var forward, out var across, out var above);
        float Clip(Vector3 p)
        {
            var q = p - ReverseMirrorShape.VirtualEye;
            return Vector4.Dot(ReverseMirrorShape.CameraClipPlane,
                new Vector4(Vector3.Dot(q, across), Vector3.Dot(q, above), -Vector3.Dot(q, forward), 1));
        }
        Check(glass.Positions.All(p => Math.Abs(Clip(p) - .003f) < 1e-6f),
              "clip plane coincides with the mirror across every vertex");
        Check(Clip(ReverseMirrorShape.VirtualEye) < 0 &&
              Clip(ReverseMirrorShape.Centre - Vector3.UnitZ) > 0 &&
              Clip(ReverseMirrorShape.Centre + Vector3.UnitZ) < 0,
              "oblique plane keeps the saloon and excludes the bonnet");
        int tris = (glass.Indices.Count + housing.Indices.Count) / 3;
        Console.WriteLine($"triangles {tris} (glass {glass.Indices.Count / 3})");
        Console.WriteLine($"virtual eye {V(ReverseMirrorShape.VirtualEye)} forward {V(f)}");
        Console.WriteLine($"fov h {ReverseMirrorShape.HorizontalFov:F3} v {ReverseMirrorShape.VerticalFov:F3} near {ReverseMirrorShape.Near:F4}");
        Console.WriteLine($"uv range u {minU:F3}-{maxU:F3} v {minV:F3}-{maxV:F3}");
        int dump = Array.IndexOf(args, "--dump");
        if (dump >= 0)
        {
            ReverseMirrorShape.LensBasis(out var lf, out var lr, out var lu);
            var json = "{\"eye\":" + V(ReverseMirrorShape.Eye) + ",\"centre\":" + V(ReverseMirrorShape.Centre) +
                       ",\"normal\":" + V(n) + ",\"virtualEye\":" + V(ReverseMirrorShape.VirtualEye) +
                       ",\"forward\":" + V(lf) + ",\"right\":" + V(lr) + ",\"up\":" + V(lu) +
                       ",\"hfov\":" + F(ReverseMirrorShape.HorizontalFov) + ",\"vfov\":" + F(ReverseMirrorShape.VerticalFov) +
                       ",\"near\":" + F(ReverseMirrorShape.Near) + ",\"width\":" + ReverseMirrorShape.Width +
                       ",\"height\":" + ReverseMirrorShape.Height + ",\"mount\":" + V(ReverseMirrorShape.Mount) +
                       ",\"clip\":[" + F(ReverseMirrorShape.CameraClipPlane.X) + "," +
                       F(ReverseMirrorShape.CameraClipPlane.Y) + "," + F(ReverseMirrorShape.CameraClipPlane.Z) + "," +
                       F(ReverseMirrorShape.CameraClipPlane.W) + "]" +
                       ",\"glass\":" + Part(glass) + ",\"housing\":" + Part(housing) + "}";
            File.WriteAllText(args[dump + 1], json);
        }
        Console.WriteLine(failures == 0 ? "ReverseView shape: all checks passed" : $"{failures} failures");
        return failures == 0 ? 0 : 1;
    }
}
