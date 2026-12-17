using System;
using System.IO;
using System.Numerics;
using System.Text.Json;
using PragueDrive;
using static System.MathF;

// Exercise the actual installed PG01 and the same movement and sight tests as free drive.
static class Program
{
    static string Data(string name) => Path.Combine(AppContext.BaseDirectory, name);
    static readonly DistrictGround Ground = new(File.ReadAllBytes(Data("Ground.bytes")));
    static readonly WalkModel Walk = new(Ground, walkSteps: File.ReadAllText(Data("WalkSteps.csv")));
    static readonly DriveModel Car = new();
    const int Start = 12965;
    static readonly DriveObstacle[] Walls = Ground.Obstacles[Start..(Start + 9)];
    static Vector2 Centre(DriveObstacle b) => new(b.X, b.Z);
    static readonly Vector2 Gate = .5f * (Centre(Walls[5]) + Centre(Walls[6]));
    static readonly Vector2 Uphill = new(Walls[0].S, Walls[0].C);
    static readonly Vector2 Street = new(Walls[0].C, -Walls[0].S);

    static void Require(bool ok, string why)
    {
        if (!ok) throw new InvalidDataException(why);
    }

    static void CheckCamera()
    {
        using var source = JsonDocument.Parse(File.ReadAllText(Data("cluster.json")));
        var tops = source.RootElement.GetProperty("camera_tops_m");
        string ceilings = File.ReadAllText(Data("Overhangs.csv"));
        var live = new SightLine(Ground.Obstacles, null, ceilings, File.ReadAllText(Data("CameraTops.csv")));
        var plain = new SightLine(Ground.Obstacles, null, ceilings);
        for (int i = 0; i < Walls.Length; ++i)
        {
            var wall = Walls[i];
            var arm = .66f * new Vector2(wall.C, -wall.S);
            var a = Centre(wall) + arm;
            var b = Centre(wall) - arm;
            float top = tops[i].GetSingle();
            float Ray(SightLine sight, float y) => sight.CameraFraction(a.X, y, a.Y, b.X, y+.04f, b.Y);
            Require(Ray(live, top-.1f) < .5f && Ray(plain, top+.24f) < .5f &&
                    Ray(live, top+.24f) == 1, $"Mismatched low camera cap {i}");
        }
    }

    static Vector2 Feet => new(Walk.X, Walk.Z);

    static void Stride(int hz, Vector2 end, bool paved = false, int stopAt = -1)
    {
        Vector2 direction = Vector2.Normalize(end - Feet);
        float yaw = Atan2(direction.X, direction.Y) * 180 / PI;
        int frames = (int)(hz * (1 + Vector2.Distance(Feet, end) / 1.5f));
        for (int n = 0; n < frames; ++n)
        {
            bool forward = Vector2.Dot(end - Feet, direction) > .074f;
            if (!forward && Walk.Speed == 0) break;
            float y = Walk.GroundY;
            Walk.Step(1f / hz, forward ? 1 : 0, 0, false, yaw - Walk.Yaw, 0);
            Require(Abs(Walk.GroundY - y) < .03f, $"Step at {Feet}");
            Require(!paved || Walk.Surface == DriveSurfaceKind.Sidewalk, $"Off path at {Feet}");
            foreach (var box in Walls)
                Require(!DriveObstacle.Overlap(Walk.Body, box, -.0002f), $"Wall crossed at {Feet}");
        }
        if (stopAt >= 0)
            Require(DriveObstacle.Overlap(Walk.Body, Walls[stopAt], .003f), $"Missed wall {stopAt}");
        else
            Require(Vector2.Distance(Feet, end) < .055f, $"Walk stuck at {Feet} heading to {end}");
    }

    static void WalkBothWays(int hz)
    {
        var path = Gate + 1.45f * Street;
        var start = path - 7.7f * Uphill;
        Walk.Arrive(Car, start, 0);
        Stride(hz, path, true);
        // Enter, touch the open leaf, come back out and continue to the public path.
        var inside = Gate + .12f * Uphill - 1.78f * Street;
        Stride(hz, inside);
        Stride(hz, Gate - .89f * Street);
        Stride(hz, Gate - .89f * Street - Uphill, stopAt: 8);
        Stride(hz, inside);
        Stride(hz, path);
        var corner = path + 9.37f * Uphill;
        var footway = new Vector2(-39.6386f, -1924.306f);
        Stride(hz, corner, true);
        Stride(hz, footway, true);
        Stride(hz, corner, true);
        Stride(hz, path, true);
        var mid = Centre(Walls[1]);
        Stride(hz, mid + Street, true);
        Stride(hz, mid - Street, stopAt: 1);
        Stride(hz, mid + 1.45f * Street);
        Stride(hz, start, true);
        Console.WriteLine($"{hz} Hz: {Walk.Distance:F2} m on foot, gate, wall and path clear");
    }

    static void Main()
    {
        CheckCamera();
        foreach (int hz in new[] { 30, 60, 144 }) WalkBothWays(hz);
        Console.WriteLine("PASS nine capped obstacles, including the hinged leaf");
    }
}
