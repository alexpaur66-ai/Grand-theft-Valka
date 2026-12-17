using System;
using System.Collections.Generic;
using System.IO;
using System.Numerics;
using PragueDrive;
using static System.MathF;

// The gold line from Route.csv and the same pure-pursuit driver as
// Checks/Route: it only presses pedals and steers the real GT. Parked-car
// bays are passed with the same small aim bias. No position corrections.
sealed class RouteDriver
{
    public readonly struct Point
    {
        public readonly Vector2 Position;
        public readonly float S, Height;
        public readonly string Street;
        public Point(float s, Vector2 p, float h, string street) { S = s; Position = p; Height = h; Street = street; }
    }

    public readonly List<Point> Path = new();
    readonly List<(float s, float speed)> corners = new();
    readonly List<(float s, Vector2 bias)> bays = new();
    public readonly bool Reverse;
    public float Length => Path[^1].S;

    public RouteDriver(string table, DistrictGround district, bool reverse)
    {
        Reverse = reverse;
        var lines = table.Split('\n', StringSplitOptions.RemoveEmptyEntries);
        if (lines[0].Trim() != "s,x,y,z,street") throw new Exception("Unexpected route header");
        float length = float.Parse(lines[^1].Split(',')[0]);
        for (int i = 1; i < lines.Length; ++i)
        {
            var v = lines[reverse ? lines.Length - i : i].Trim().Split(',');
            float s = float.Parse(v[0]);
            Path.Add(new Point(reverse ? length - s : s, new Vector2(float.Parse(v[1]), float.Parse(v[3])), float.Parse(v[2]), v[4]));
        }
        for (int i = 1; i < Path.Count - 1; ++i)
        {
            var a = Vector2.Normalize(Path[i].Position - Path[i - 1].Position);
            var b = Vector2.Normalize(Path[i + 1].Position - Path[i].Position);
            float angle = Acos(Math.Clamp(Vector2.Dot(a, b), -1f, 1f));
            if (angle > .07f) corners.Add((Path[i].S, Max(2.6f, Sqrt(13f / angle))));
        }
        foreach (var box in district.Obstacles)
        {
            var centre = new Vector2(box.X, box.Z);
            var (s, distance, _, _) = Locate(centre);
            if (distance > box.HalfWidth + box.HalfLength + DriveModel.HalfWidth + .5f) continue;
            var along = Vector2.Normalize(At(s + 1) - At(s - 1));
            var right = new Vector2(along.Y, -along.X);
            var axis = new Vector2(box.S, box.C);
            float width = box.HalfWidth * Abs(Vector2.Dot(axis, along)) + box.HalfLength * Abs(Vector2.Dot(axis, right));
            float room = distance - width - DriveModel.HalfWidth;
            if (room >= .5f) continue;
            float side = Sign(Vector2.Dot(centre - At(s), right));
            bays.Add((s, -side * right * Min(.5f, .82f - room)));
        }
    }

    public Vector2 At(float s)
    {
        for (int i = 1; i < Path.Count; ++i)
            if (s <= Path[i].S || i == Path.Count - 1)
                return Vector2.Lerp(Path[i - 1].Position, Path[i].Position, (s - Path[i - 1].S) / (Path[i].S - Path[i - 1].S));
        throw new Exception("Empty route");
    }

    public (float s, float offset, float y, string street) Locate(Vector2 p)
    {
        float s = 0, min = float.MaxValue, y = 0;
        string street = "";
        for (int i = 1; i < Path.Count; ++i)
        {
            var a = Path[i - 1]; var b = Path[i];
            var line = b.Position - a.Position;
            float t = Math.Clamp(Vector2.Dot(p - a.Position, line) / line.LengthSquared(), 0f, 1f);
            float sq = Vector2.DistanceSquared(p, a.Position + t * line);
            if (sq >= min) continue;
            min = sq; s = a.S + t * (b.S - a.S); y = a.Height + t * (b.Height - a.Height);
            street = Reverse ? a.Street : b.Street;
        }
        return (s, Sqrt(min), y, street);
    }

    Vector2 Aim(float s)
    {
        var aim = At(s);
        foreach (var bay in bays)
        {
            float t = Math.Clamp((22 - Abs(s - bay.s)) / 15, 0, 1);
            aim += bay.bias * (t * t * (3 - 2 * t));
        }
        return aim;
    }

    public float Target(float s, float cap)
    {
        float speed = Min(cap, Sqrt(5f * Max(0f, Length - s - 1.5f)));
        foreach (var corner in corners)
        {
            if (corner.s < s - 4f) continue;
            if (corner.s > s + 55f) break;
            float room = Max(0, corner.s - s - 6f);
            speed = Min(speed, Sqrt(corner.speed * corner.speed + 5.2f * room));
        }
        return speed;
    }

    public float Steer(Vector2 centre, Vector2 forward, float speed)
    {
        var right = new Vector2(forward.Y, -forward.X);
        var rear = centre - DriveModel.Axle * forward;
        float rearS = Locate(rear).s;
        var target = Aim(rearS + 3.5f + .47f * speed) - rear;
        float curvature = 2f * Vector2.Dot(target, right) / Max(.01f, target.LengthSquared());
        float lockAngle = .637f / (1 + .0049f * speed * speed);
        return Math.Clamp(1.3f * Atan(2f * DriveModel.Axle * curvature) / lockAngle, -1, 1);
    }

    public ICar Spawn(Func<ICar> make, Func<float, float, DriveSurface> ground, DriveObstacle[] obstacles, float wetness, float s = 1f)
    {
        var car = make();
        car.Wetness = wetness;
        car.SetEnvironment(ground);
        car.SetObstacles(obstacles);
        var forward = Vector2.Normalize(At(s + 2f) - At(Max(0f, s - 2f)));
        var start = At(s);
        car.Reset(start.X, start.Y, Atan2(forward.X, forward.Y) * 180f / PI);
        return car;
    }

    public static Vector2 Forward(float yaw) => new(Sin(yaw * PI / 180), Cos(yaw * PI / 180));
}
