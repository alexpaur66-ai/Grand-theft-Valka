using System;
using System.Collections.Generic;
using System.IO;
using System.Numerics;
using PragueDrive;
using static System.MathF;
using static System.Numerics.Vector2;

// Street coordinates derived from Tools/Smichov/data/{roads,terminal}.json
// (© OpenStreetMap contributors, ODbL 1.0).
static class Check
{
    static string Data(string file) => Path.Combine(AppContext.BaseDirectory, file);
    static readonly FreeDriveMap map = new(File.ReadAllText(Data("Route.csv")));
    static readonly DistrictGround ground = new(File.ReadAllBytes(Data("Ground.bytes")));
    static readonly StreetNames streets = new(File.ReadAllText(Data("Streets.txt")));
    static readonly Wayfinding routes = new(map, ground);
    static readonly List<(float X, float Z)> line = new(384);

    static Vector2 Position(FreeDriveMap.Place p) => new(p.X, p.Z);
    static Vector2 At(float s) => Position(map.At(s));

    static void Require(bool ok, string message)
    {
        if (!ok) throw new Exception(message);
    }

    static List<Vector2> BothWays(Vector2 a, Vector2 b, float expected = -1)
    {
        Require(routes.TryRoute(a.X, a.Y, b.X, b.Y, line, out float length), $"Missing {a} to {b}");
        Require(expected < 0 || Abs(length - expected) < 2, $"Expected {expected} m, got {length}");
        var path = line.ConvertAll(p => new Vector2(p.X, p.Z));
        Require(Distance(path[0], a) < 2 && Distance(path[^1], b) < 2, "Wrong end");
        Require(routes.TryRoute(b.X, b.Y, a.X, a.Y, line, out float back) && Abs(back - length) < .01f
                && line.Count == path.Count, "Asymmetric path");
        float measured = 0;
        for (int i = 0; i < line.Count; i++)
        {
            var p = line[^(i + 1)];
            Require(path[i] == new Vector2(p.X, p.Z), "Reverse changed geometry");
            if (i == 0) continue;
            float segment = Distance(path[i - 1], path[i]);
            Require(segment > .0005f, "Duplicate points");
            measured += segment;
        }
        Require(Abs(measured - length) < .01f, "Wrong length");
        return path;
    }

    // Sweep the full oriented GT along each segment, including front and rear
    // overhang. Use separating axes against every static box (parked cars too).
    static void Clear(List<Vector2> path, float margin = .1f)
    {
        for (int i = 1; i < path.Count; i++)
        {
            Vector2 a = path[i - 1], b = path[i], f = Normalize(b - a), r = new(f.Y, -f.X);
            float length = Distance(a, b), reach = length / 2 + DriveModel.HalfLength;
            foreach (var box in ground.Obstacles)
            {
                var d = (a + b) / 2 - new Vector2(box.X, box.Z);
                if (Max(Abs(d.X), Abs(d.Y)) > reach + 2 + box.HalfWidth + box.HalfLength) continue;
                Vector2 x = new(box.C, -box.S), z = new(box.S, box.C);
                bool Separate(Vector2 axis) =>
                    Abs(Dot(axis, d)) > DriveModel.HalfWidth * Abs(Dot(axis, r)) + reach * Abs(Dot(axis, f))
                    + box.HalfWidth * Abs(Dot(axis, x)) + box.HalfLength * Abs(Dot(axis, z)) + margin;
                if (!Separate(x) && !Separate(z) && !Separate(f) && !Separate(r))
                    throw new Exception($"Blocked {a} to {b} by {box.X}, {box.Z}");
            }

            int n = (int)Ceiling(length / .2f);
            foreach (float side in new[] { -DriveModel.HalfWidth, 0, DriveModel.HalfWidth })
            {
                float height = 0;
                for (int k = 0; k <= n; k++)
                {
                    var p = Lerp(a, b, (float)k / n) + r * side;
                    var sample = ground.Sample(p.X, p.Y);
                    if (FreeDriveMap.EdgeDistance(p.X, p.Y) < 10 ||
                        sample.Kind != DriveSurfaceKind.Asphalt && sample.Kind != DriveSurfaceKind.Cobble ||
                        k > 0 && Abs(sample.Height - height) > .05f)
                        throw new Exception($"Surface discontinuity at {p}");
                    height = sample.Height;
                }
            }
        }
    }

    // Adapt the 3 m/s rear axle pursuit from SideStreets to the actual returned trace.
    static void Drive(List<Vector2> path, bool checkPin = false)
    {
        var car = new DriveModel();
        car.SetEnvironment(ground.Sample);
        car.SetObstacles(ground.Obstacles);
        var direction = path[1] - path[0];
        car.Reset(path[0].X, path[0].Y, Atan2(direction.X, direction.Y) * 180 / PI);
        var pin = checkPin ? new DrivePin(map, ground) : null;
        if (checkPin) Require(pin.Set(path[^1].X, path[^1].Y, "", false), "Rejected end of spur");
        int i = 1;
        for (int frame = 0; i < path.Count && frame < 1300 * 60; frame++)
        {
            const float look = 4.7f;
            float yaw = car.Yaw * PI / 180;
            Vector2 forward = new(Sin(yaw), Cos(yaw));
            var rear = new Vector2(car.X, car.Z) - DriveModel.Axle * forward;
            var along = Normalize(path[i] - path[i - 1]);
            float remaining = Dot(path[i] - rear, along);
            if (remaining < 0) { i++; continue; }
            if (remaining < look && i + 1 < path.Count) along = Normalize(path[i + 1] - path[i]);
            var target = path[i] + (look - remaining) * along - rear;
            float curvature = 2 * Dot(target, new(forward.Y, -forward.X)) / target.LengthSquared();
            float turn = 1.3f * Atan(2 * DriveModel.Axle * curvature) / .61f;
            float effort = 2.5f * (3 - car.Speed) + .48f;
            car.Step(1f / 60, effort / 5.7f, -effort / 9.6f, turn, false);
            if (checkPin)
            {
                pin.Update(car.X, car.Z, false);
                if (!pin.Routed && !pin.Arrived)
                    throw new Exception($"Lost guidance at {car.X}, {car.Z}");
                if (car.SurfaceWeight(DriveSurfaceKind.Asphalt) + car.SurfaceWeight(DriveSurfaceKind.Cobble) != 1)
                    throw new Exception($"Left paving at {car.X}, {car.Z}");
            }
            if (car.Impact > 0 || car.SurfaceWeight(DriveSurfaceKind.Grass) > 0)
                throw new Exception($"Impact or excursion at {car.X}, {car.Z}");
        }
        if (checkPin) Require(pin.Arrived, "Missed pin on spur");
        Require(i == path.Count && Distance(new(car.X, car.Z), path[^1]) < 2, "Did not finish");
    }

    static void Detour(float start, Vector2 via, float end, string first, string second)
    {
        var path = BothWays(At(start), via);
        if (end > 0)
        {
            var tail = BothWays(via, At(end));
            path.AddRange(tail.GetRange(1, tail.Count - 1));
        }
        bool entered = false, exited = false;
        foreach (var p in path)
        {
            string name = streets.Find(p.X, p.Y, float.NaN).Name;
            entered |= name == first;
            exited |= entered && name == second;
        }
        Require(exited, $"Missing {first} or {second}");
        Clear(path);
        Drive(path);
        path.Reverse();
        Drive(path);
        Console.WriteLine($"PASS  {first} and {second} in both directions");
    }

    static void WestOfTheHill()
    {
        const string name = "U Starého židovského hřbitova";
        var search = new StreetSearch(File.ReadAllText(Data("Streets.txt")));
        var hits = search.Search("u stareho");
        Require(hits.Count > 0 && hits[0].Name == name, "Missing street west of Pod Děvínem");
        var target = new Vector2(hits[0].X, hits[0].Z);
        var pin = new DrivePin(map, ground);
        Require(pin.Set(target.X, target.Y, name, false), "Rejected street pin");
        foreach (var start in map.Starts)
        {
            pin.Update(start.X, start.Z, false);
            Require(pin.Routed && Abs(pin.Metres - (map.Length - start.Station + 76)) < 2,
                    $"Missing hill connection from {start.Name}");
        }
        pin.Update(target.X, target.Y, false);
        Require(pin.Arrived, "Did not reach the street pin");

        // The detour and the spur share the end of the gold line.
        var path = BothWays(new(-132, -1611), target);
        Require(path.Contains(At(map.Length)), "Bypassed the K Závěrce junction");
        Clear(path);
        Drive(path);
        path.Reverse();
        Drive(path);
        Detour(3150, new(-299.28f, -1548.71f), 0, "Pod Děvínem", name);
    }

    static void TerminalAndSouth()
    {
        const float ostrovskeho = 565.637f, konvarce = 2427.234f;
        Vector2 west = new(-189.37f, -362.84f), terminal = new(-12.13f, -420.29f), south = new(46, -2136);
        void Spur(float junction, Vector2 end, float length)
        {
            foreach (float start in new[] { junction - 30, junction + 30 })
            {
                var path = BothWays(At(start), end, 30 + length);
                Require(path.Contains(At(junction)), $"Missed junction at {junction}");
                Clear(path, .5f);
                Drive(path, checkPin: true);
                path.Reverse();
                Drive(path, checkPin: true);
            }
        }
        Spur(ostrovskeho, west, 34);
        Spur(ostrovskeho, terminal, 583);
        Spur(ostrovskeho, new(-59.35f, -418.78f), 641); // raised gate of Ženské domovy
        Spur(konvarce, south, 188);
        // Keep the original uphill turn clear too. An extra short segment before
        // the junction delayed the pursuit driver's steering until the curb.
        Drive(BothWays(At(2360), At(2460)), checkPin: true);
        var across = BothWays(west, terminal, 617);
        Require(across.Contains(At(ostrovskeho)) && across.Contains(new(179.52f, -385.05f)),
                "Cut across Na Knížecí");
        // The south metro entrance stays an exact, off-road pin unless explicitly snapped.
        Require(routes.TrySnap(25.127f, -405.929f, 15, out float x, out float z)
                && Distance(new(x, z), new(22.985f, -413.698f)) < .01f
                && BothWays(At(ostrovskeho), new(x, z), 547).Contains(new(179.52f, -385.05f)),
                "Missing terminal approach on Za Ženskými domovy");

        var search = new StreetSearch(File.ReadAllText(Data("Streets.txt")));
        foreach (string name in new[] { "Ostrovského", "Za Ženskými domovy" })
        {
            Require(search.TryGet(name, out var hit), $"Missing {name}");
            foreach (var start in map.Starts)
                Require(BothWays(Position(start), new(hit.X, hit.Z)).Contains(At(ostrovskeho)),
                        $"Missed Ostrovského from {start.Name} to {name}");
        }
        Console.WriteLine("PASS  Both approaches to Ostrovského, Na Knížecí and southern Na Konvářce");
    }

    static void Kesnerka()
    {
        Vector2 entry = At(2971.726f), exit = At(1271.327f);
        Vector2 start = At(2938.075f), bend = new(-153.997f, -1332.475f);
        Vector2 east = new(-19.648f, -1258.127f);
        List<Vector2> Route(Vector2 from, Vector2 to)
        {
            Require(routes.TryRoute(from.X, from.Y, to.X, to.Y, line, out float length),
                    $"Lost the downhill line from {from} to {to}");
            Require(line.Count <= 384, $"Exceeded the drive pin buffer with {line.Count} points");
            var path = line.ConvertAll(p => new Vector2(p.X, p.Z));
            float sum = 0;
            for (int i = 1; i < path.Count; i++)
            {
                float leg = Distance(path[i - 1], path[i]);
                Require(leg >= .001f, "Repeated point on the downhill line");
                sum += leg;
            }
            Require(Abs(sum - length) < .02f, "Wrong downhill pin length");
            return path;
        }

        // Gold never takes the destination-only street as a shortcut.
        Require(!Route(entry, exit).Contains(bend), "Routed through a destination street");
        var descent = Route(start, east);
        var finish = Route(east, exit);
        Require(descent.Contains(entry) && descent.Contains(bend) && !descent.Contains(exit),
                "Wrong entry to Kesnerka");
        Require(!finish.Contains(entry) && !finish.Contains(bend) && finish.Count > 6,
                "Failed to follow Ke Koulce out");
        var combined = new List<Vector2>(descent);
        combined.AddRange(finish.GetRange(1, finish.Count - 1));
        Clear(combined);
        Drive(descent, true);
        Drive(finish, true);
        var behind = Route(east, bend);
        Require(behind.IndexOf(exit) > 0 && behind.IndexOf(exit) < behind.IndexOf(entry),
                "Map sent the player against the one-way direction");
        Require(Route(bend, bend).Count == 1, "Coincident points took a lap");
        Require(Route(bend, east).Count < behind.Count, "Unexpected detour downhill");
        var fork = PinTurns.Next(Route(start, east).ConvertAll(p => (p.X, p.Y)), map.At(2938.075f).Yaw);
        Require(fork.Action == "RIGHT" && Abs(fork.Metres - 33.65f) < 1,
                $"Missing split toward Pod Kesnerkou, got {fork.Label} at {fork.Metres}");
        foreach (var spawn in map.Starts)
        {
            var from = Position(spawn);
            Require(Route(from, east).Contains(entry), $"No approach from {spawn.Name}");
            Require(Route(east, from).Contains(exit), $"No return to {spawn.Name}");
        }
        Console.WriteLine("PASS  Kesnerka downhill, on-road pins, signed fork, one-way loop and six starts");
    }

    static void Main()
    {
        foreach (var a in map.Starts)
        foreach (var b in map.Starts)
            BothWays(Position(a), Position(b), Abs(a.Station - b.Station));
        var gold = BothWays(At(0), At(map.Length), map.Length);
        foreach (var p in gold) Require(map.Closest(p.X, p.Y).Gap < .01f, "Left gold");
        Clear(gold);
        Drive(gold);
        gold.Reverse();
        Drive(gold);
        Console.WriteLine($"PASS  Six starts and {gold.Count} points along the highlighted drive");

        Detour(40, new(-52, -203), 470, "Stroupežnického", "Karla Engliše");
        // The old straight left only 23 cm beside two parked cars, less than
        // 10 cm with keyboard steering. Reserve the Route check's half metre
        // on the planner line itself, before any driver correction.
        Clear(BothWays(At(2644.123f), new(-261, -1849)), .5f);
        Detour(2600, new(-359, -1784), 3150, "Kroupova", "K Závěrce");
        Detour(2436, new(25, -1791.25f), 0, "Pod Děvínem", "Pod Závěrkou");
        WestOfTheHill();
        TerminalAndSouth();
        Kesnerka();
        var across = BothWays(new(-146, -222.6f), new(-132, -1611));
        Require(across.Contains(At(455)) && across.Contains(At(2644.123f)), "Wrong junctions");

        foreach (Vector2 p in new Vector2[] {
            new(-120.44f, -451.23f), new(-197.93f, -55.97f), // parallel roads
            new(-236.21f, -1863.63f), new(-138.1f, -1934.22f), // parked cars
            new(-83.18f, -7.9f), // corner of the sidewalk on Plzeňská
            new(-61.64f, -403.19f), // inside the parking court, beyond the gate
            new(24.5f, -421.8f), new(15.31f, -393.22f), // private fork and terminal service lane
            new(25.127f, -405.929f), new(47.8f, -2152.68f), // metro entrance and recovery zone
            new(-102, -496.51f), new(300, 150), new(-800, -100),
            new(float.NaN, 10), new(0, float.PositiveInfinity) })
        {
            Require(!routes.TryRoute(0, 0, p.X, p.Y, line, out float length) && line.Count == 0 && length == 0,
                    $"Routed to {p}");
            Require(!routes.TryRoute(p.X, p.Y, 0, 0, line, out _), $"Routed from {p}");
        }
        Require(!routes.TrySnap(0, 80, 100, out _, out _) && !routes.TrySnap(0, 0, -1, out _, out _)
            && !routes.TrySnap(0, 0, float.NaN, out _, out _), "Invalid snap");
        Require(routes.TrySnap(-197.93f, -55.97f, 8, out float x, out float z)
            && routes.TryRoute(0, 0, x, z, line, out _) && line[^1] == (x, z), "Explicit selection");
        Console.WriteLine("PASS  Junctions, manual selection, parked vehicles and unsupported pins");

        long bytes = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 500; i++)
            Require(routes.TryRoute(-146, -222.6f, -132, -1611, line, out _), "Lost route");
        Require(bytes == GC.GetAllocatedBytesForCurrentThread(), "Routing allocates");
        Console.WriteLine("PASS  No allocations on repeat requests with a pre-sized output");
    }
}
