using System;
using System.IO;
using System.Numerics;
using PragueDrive;
using static System.MathF;

// The checks read the same CSV and collision data as the player. Geometry
// here is independent of the map's binary search and the camera's grid.
sealed partial class RouteCheck
{
    SightLine sight;
    int clearViews, blockedViews;

    static void Check(bool test, string message)
    {
        if (!test) throw new Exception(message);
    }

    static Vector2 Forward(float yaw) => new Vector2(Sin(yaw * PI / 180), Cos(yaw * PI / 180));
    static Vector2 Position(FreeDriveMap.Place p) => new Vector2(p.X, p.Z);

    void Navigation()
    {
        string table = File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "Route.csv"));
        var map = new FreeDriveMap(table);
        Check(Abs(map.Length - Length) < .001f, "Map length disagrees with CSV");
        BoundaryAndData(table, map);
        sight = new SightLine(district.Obstacles);
        CameraEdges();

        // Include both ends of each segment. Street names change at the
        // outgoing vertex, including when a chase camera is looking back.
        for (int i = 0; i < path.Count; i++)
        {
            var row = path[i];
            var p = map.At(row.S);
            Check(Vector2.Distance(Position(p), row.Position) < .001f && row.Street == p.Name,
                  $"Bad street or position at {row.S}");
            if (i + 1 < path.Count)
            {
                float s = (row.S + path[i + 1].S) * .5f;
                Check(Vector2.Distance(Position(map.At(s)), At(s)) < .001f &&
                      map.At(s, true).Name == row.Street, $"Broken interpolation at {s}");
            }
            var facing = Vector2.Normalize(At(Min(Length, row.S + 3.5f)) - At(Max(0f, row.S - 3.5f)));
            Check(Vector2.Dot(Forward(p.Yaw), facing) > .99999f &&
                  Vector2.Dot(Forward(map.At(row.S, true).Yaw), facing) < -.99999f, "Direction flipped");
            for (int j = 0; j < 4; ++j) CameraArm(p.X, p.Z, p.Yaw + j * 90f);
        }
        Check(clearViews > 0 && blockedViews > 0, "Mapped walls did not affect camera");
        Console.WriteLine($"PASS  {path.Count} route vertices and street names, {clearViews} clear and " +
                          $"{blockedViews} shortened camera arms");

        var car = new DriveModel { Wetness = wetness };
        car.SetEnvironment(district.Sample);
        car.SetObstacles(district.Obstacles);
        string[] streets = { "Plzeňská", "Radlická", "Křížová", "Na Konvářce", "Pod Děvínem", "Pod Děvínem" };
        float[] stations = { 40, 361, 1434, 2148, 2506, Length - 17 };
        Check(map.Starts.Count == streets.Length, "Missing a free-drive start");
        for (int i = 0; i < map.Starts.Count; ++i)
        {
            var p = map.Starts[i];
            Check(Abs(p.Station - stations[i]) < .001f && p.Name == streets[i], $"Wrong start {i}");
            var direction = Vector2.Normalize(At(p.Station + 3.5f) - At(p.Station - 3.5f));
            if (i == streets.Length - 1) direction = -direction;
            Check(Vector2.Dot(Forward(p.Yaw), direction) > .99999f, $"Start {i} faces wrong way");
            SafePose(car, p);
            StartClearance(car, p, direction, i);
            CameraArm(p.X, p.Z, p.Yaw + 180f);
            for (int frame = 0; frame < 90; ++frame)
            {
                car.Step(1f / 60f, 1f, 0, 0, false);
                Check(car.Impact == 0 && car.Bump < .1f && OnStreet(car), $"Start {i + 1} hit a curb or solid");
            }
            var moved = new Vector2(car.X, car.Z) - Position(p);
            Check(Vector2.Dot(moved, direction) > 1.5f, $"Blocked start {i}, moved {moved.Length():F2} m");
            Recovery(map, car, p.X, p.Z, p.Yaw);
            Recovery(map, car, p.X, p.Z, p.Yaw + 180f);
        }

        // Project both the actual road and off-road points at two-metre
        // intervals. Reset the GT there, including near the tight bends.
        int recoveries = 0;
        float[] offsets = { -8f, 0f, 8f };
        for (float s = 0; s <= Length; s += 2)
        {
            var p = map.At(s);
            var side = Forward(p.Yaw + 90);
            foreach (float offset in offsets)
            {
                var point = Position(p) + offset * side;
                Recovery(map, car, point.X, point.Y, p.Yaw + (offset < 0 ? 197 : -27));
                recoveries++;
            }
        }
        foreach (var row in path)
        {
            Recovery(map, car, row.Position.X, row.Position.Y, map.At(row.S, true).Yaw);
            recoveries++;
        }
        Console.WriteLine($"PASS  six launches, both recovery headings at each start and {recoveries} additional recovery probes");
    }

    static bool OnStreet(DriveModel car) =>
        car.SurfaceWeight(DriveSurfaceKind.Asphalt) + car.SurfaceWeight(DriveSurfaceKind.Cobble) == 1f;

    void StartClearance(DriveModel car, FreeDriveMap.Place p, Vector2 direction, int index)
    {
        var right = new Vector2(direction.Y, -direction.X);
        float lane = index == 1 || index == 2 ? 1.62f : 0f;
        Check(Vector2.Distance(Position(p), At(p.Station) + right * lane) < .002f,
              $"Start {index + 1} left its lane");

        float Margin(Vector2 point, Vector2 outwards)
        {
            for (int step = 0; step < 480; ++step)
            {
                var probe = point + outwards * (step * .025f);
                var kind = district.Sample(probe.X, probe.Y).Kind;
                if (kind != DriveSurfaceKind.Asphalt && kind != DriveSurfaceKind.Cobble) return step * .025f;
            }
            return 12f;
        }
        float nearest = float.MaxValue;
        for (int wheel = 0; wheel < 4; ++wheel)
        {
            var outwards = wheel % 2 == 0 ? -right : right;
            var point = Position(p) + direction * (wheel < 2 ? DriveModel.Axle : -DriveModel.Axle)
                        + outwards * DriveModel.Track;
            var patch = district.Sample(point.X, point.Y);
            Check(Abs(car.WheelHeight(wheel) - DriveModel.TyreRadius - patch.Height) < .002f,
                  $"Start {index + 1} wheel {wheel} on a different triangle");
            nearest = Min(nearest, Margin(point, outwards));
        }
        float curb = Margin(Position(p), right);
        Check(nearest > .20f && curb > 1.5f, $"Start {index + 1} too close to the curb");
        Console.WriteLine($"PASS  start {index + 1} {p.Name}, centre to right edge {curb:F2} m, " +
                          $"nearest tyre to outer edge {nearest:F2} m");
    }

    static void SafePose(DriveModel car, FreeDriveMap.Place p)
    {
        car.Reset(p.X, p.Z, p.Yaw);
        car.Step(1f / 30f, 0, 0, 0, true);
        Check(Abs(car.X - p.X) < .001f && Abs(car.Z - p.Z) < .001f &&
              OnStreet(car),
              $"Recovery at {p.Station} overlapped a solid or put a wheel off road");
    }

    void Recovery(FreeDriveMap map, DriveModel car, float x, float z, float yaw)
    {
        var closest = map.Closest(x, z);
        var expected = Locate(new Vector2(x, z));
        Check(Abs(expected.s - closest.Station) < .002f && Abs(expected.offset - closest.Gap) < .002f,
              $"Incorrect nearest station at ({x}, {z})");
        var p = map.Recover(x, z, yaw);
        float s = Clamp(expected.s, 4, Length - 4);
        bool reverse = closest.Station > Length - 6 ||
                       closest.Station >= 6 && Vector2.Dot(Forward(closest.Yaw), Forward(yaw)) < 0;
        var heading = Vector2.Normalize(At(s + 3.5f) - At(s - 3.5f));
        Check(Abs(p.Station - s) < .002f && Vector2.Distance(Position(p), At(s)) < .002f &&
              Vector2.Dot(Forward(p.Yaw), reverse ? -heading : heading) > .99999f,
              $"Wrong recovery position or direction at {s}");
        SafePose(car, p);
    }

    static void BoundaryAndData(string table, FreeDriveMap map)
    {
        float west = FreeDriveMap.West, east = FreeDriveMap.East, north = FreeDriveMap.North, south = FreeDriveMap.South;
        foreach (float gap in new[] { -12f, -.25f, 0f, .25f, 12f })
        {
            Check(FreeDriveMap.EdgeDistance(west + gap, 0) == gap && FreeDriveMap.EdgeDistance(east - gap, 0) == gap &&
                  FreeDriveMap.EdgeDistance(0, north - gap) == gap && FreeDriveMap.EdgeDistance(0, south + gap) == gap,
                  "Wrong side of map boundary");
        }
        Check(FreeDriveMap.EdgeDistance(east + 8, south - 3) == -8 &&
              FreeDriveMap.EdgeDistance(west + 4, north - 9) == 4, "Corner clearance incorrect");
        Check(map.At(-100).Station == 0 && map.At(map.Length + 100).Station == map.Length, "Unclamped station");
        Check(new FreeDriveMap("\ufeff" + table).Length == map.Length, "Rejected UTF-8 byte order mark");
        string header = "s,x,y,z,street\n";
        string first = "0,0,0,0,Anděl\n";
        string rest = table.Substring(table.IndexOf('\n') + 1);
        string tail = rest.Substring(rest.IndexOf('\n') + 1);
        string[] invalid = {
            "s,x,z,y,street\n" + rest, header + first, header + "0,0,0,0,\n" + tail,
            header + "0,0,NaN,0,A\n" + tail, header + "1,0,0,0,A\n" + tail,
            header + first + rest, header + first + "1,1,1,1,A\n" + tail,
            header + "0,-433,0,0,A\n" + tail
        };
        foreach (string text in invalid)
        {
            try { _ = new FreeDriveMap(text); }
            catch (InvalidDataException) { continue; }
            throw new Exception("Accepted damaged route");
        }
        Console.WriteLine($"PASS  map edges, endpoint clamping, BOM and {invalid.Length} invalid tables");
    }

    static void CameraEdges()
    {
        var near = new DriveObstacle(-16f, 16f, 3f, .08f, 0);
        var far = new DriveObstacle(-16f, 21f, 3f, .08f, 0);
        var sight = new SightLine(new[] { far, near });
        Check(Abs(sight.Fraction(-16, 11, -16, 26) - 4.7f / 15) < .00001f, "Saw through first wall");
        Check(Abs(sight.Fraction(-16, 26, -16, 11) - 4.7f / 15) < .00001f, "Saw through wall in reverse");
        Check(sight.Fraction(-16, 16, -16, 16) == 0 && sight.Fraction(-16, 14, -16, 14) == 1,
              "Zero-length view inside or outside a wall");
        Check(sight.Fraction(-20, 15.69f, -12, 15.69f) == 1 && sight.Fraction(-20, 15.71f, -12, 15.71f) < .11f,
              "Bad parallel view near padded edge");
        Check(sight.Fraction(-16, 11, -16, 15.69f) == 1, "Obstacle beyond eye shortened arm");
        Check(new SightLine(Array.Empty<DriveObstacle>()).Fraction(-32, 0, 32, 0) == 1, "Empty scene blocked view");
        var moving = new[] { near };
        var crossing = new SightLine(new[] { far }, moving);
        Check(Abs(crossing.Fraction(-16, 11, -16, 26) - 4.7f / 15) < .00001f,
            "A passing tram should shorten the camera arm");
        moving[0] = new DriveObstacle(10, 10, 1.2f, 7, 0);
        Check(crossing.Fraction(-16, 11, -16, 26) > .5f,
            "Camera should extend after a tram has cleared the view");
        moving[0] = default;
        Check(crossing.Fraction(-16, 11, -16, 19) == 1 && crossing.Fraction(-16, 11, -16, 26) > .5f,
            "A hidden vehicle blocked the camera");
        moving[0] = new DriveObstacle(-16, 16, 0, 3, 0);
        Check(crossing.Fraction(-16, 11, -16, 19) == 1, "A zero-width obstacle shortened the camera arm");
        Console.WriteLine("PASS  nearest camera hit, parallel edges, grid seams, reverse and clear views");
    }

    // Brute-force reference. Intersect the ray with each of the four padded
    // rectangle edges directly, with no spatial bins or near/far clipping.
    static double Edge(double along, double across, double u, double v, double face, double span)
    {
        if (u == 0) return 1;
        double t = (face - along) / u;
        return t >= 0 && t <= 1 && Math.Abs(across + v * t) <= span ? t : 1;
    }

    void CameraArm(float x, float z, float yaw)
    {
        var end = new Vector2(x, z) + Forward(yaw) * 7.5f;
        double dx = (double)end.X - x, dz = (double)end.Y - z, best = 1;
        foreach (var b in district.Obstacles)
        {
            double rx = (double)x - b.X, rz = (double)z - b.Z;
            double radius = b.HalfWidth + b.HalfLength + 8;
            if (Math.Abs(rx) > radius || Math.Abs(rz) > radius) continue;
            double w = b.HalfWidth + .22, h = b.HalfLength + .22;
            double a = rx * b.C - rz * b.S, k = rx * b.S + rz * b.C;
            if (Math.Abs(a) <= w && Math.Abs(k) <= h) { best = 0; break; }
            double u = dx * b.C - dz * b.S, v = dx * b.S + dz * b.C;
            best = Math.Min(best, Edge(a, k, u, v, w, h));
            best = Math.Min(best, Edge(a, k, u, v, -w, h));
            best = Math.Min(best, Edge(k, a, v, u, h, w));
            best = Math.Min(best, Edge(k, a, v, u, -h, w));
        }
        float visible = sight.Fraction(x, z, end.X, end.Y);
        Check(visible >= 0 && visible <= 1 && Math.Abs(visible - best) < .00005,
              $"Camera arm at ({x}, {z}) facing {yaw} returned {visible}, expected {best}");
        if (visible >= .99999f) clearViews++;
        else blockedViews++;
    }
}
