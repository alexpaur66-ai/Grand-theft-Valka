using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Numerics;
using PragueDrive;
using static System.MathF;

static partial class Program
{
    static string PathTo(string name) => Path.Combine(AppContext.BaseDirectory, name);
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(PathTo("Ground.bytes")));
    static readonly FreeDriveMap Map = new FreeDriveMap(File.ReadAllText(PathTo("Route.csv")));
    static readonly string Lanes = File.ReadAllText(PathTo("Lanes.csv"));
    static readonly string Rail = File.ReadAllText(PathTo("Track.csv"));

    static void Check(bool ok, string message)
    {
        if (!ok) throw new Exception(message);
    }

    // Independent projection onto both pairs of box axes.
    static bool Hit(in DriveObstacle a, in DriveObstacle b)
    {
        if (a.HalfWidth <= 0 || b.HalfWidth <= 0) return false;
        float x = a.X-b.X, z = a.Z-b.Z;
        if (Abs(x) > 4+b.HalfWidth+b.HalfLength || Abs(z) > 4+b.HalfWidth+b.HalfLength)
            return false;
        float c = Abs(a.S*b.S + a.C*b.C), s = Abs(a.S*b.C - a.C*b.S);
        return Abs(x*a.C - z*a.S) < a.HalfWidth + b.HalfWidth*c + b.HalfLength*s
            && Abs(x*a.S + z*a.C) < a.HalfLength + b.HalfLength*c + b.HalfWidth*s
            && Abs(x*b.C - z*b.S) < b.HalfWidth + a.HalfWidth*c + a.HalfLength*s
            && Abs(x*b.S + z*b.C) < b.HalfLength + a.HalfLength*c + a.HalfWidth*s;
    }

    static DriveObstacle Body(float x, float z, float yaw) =>
        new DriveObstacle(x, z, DriveModel.HalfWidth, DriveModel.HalfLength, yaw);

    static float Distance(DriveObstacle a, DriveModel gt)
    {
        float x = a.X-gt.X, z = a.Z-gt.Z;
        return Sqrt(x*x + z*z);
    }

    const int PassingCars = 11;
    const int OstrovskehoLane = 6;
    static bool PresentDay(int model) => model >= 0 && model < StreetTraffic.CitySaloon;

    static void Sweep()
    {
        var gt = new DriveModel();
        gt.Reset(-325, -2030);
        var tram = new StreetTram(Rail);
        var traffic = new StreetTraffic(Lanes, Ground, tram.Boxes);
        var boxes = traffic.Boxes;
        Check(traffic.Count == PassingCars, $"Expected {PassingCars} passing cars");
        int poses = 0, arrivals = 0, departures = 0;
        bool saloonTurn = false;
        var old = (DriveObstacle[])boxes.Clone();
        var resumed = new bool[traffic.Count];
        var finished = new bool[traffic.Count];
        float nearest = float.MaxValue, cross = 0, grade = 0, twist = 0;
        for (int frame = 0; frame < 260*36; ++frame)
        {
            if (frame == 145*36) gt.Reset(-310, 140);
            tram.Step(gt, 1f/36);
            traffic.Step(gt, 1f/36);
            Check(ReferenceEquals(boxes, traffic.Boxes), "Obstacle array replaced");
            for (int i = 0; i < traffic.Count; ++i)
            {
                var b = boxes[i];
                if (b.HalfWidth == 0)
                {
                    if (old[i].HalfWidth != 0)
                    {
                        Check(Distance(old[i], gt) > 124, "Disappeared close to player");
                        finished[i] |= resumed[i];
                        ++arrivals;
                    }
                    Check(b.HalfLength == 0 && traffic.Speed(i) == 0, "Disabled vehicle remains solid");
                    old[i] = b;
                    continue;
                }
                if (old[i].HalfWidth == 0)
                {
                    Check(Distance(b, gt) > 124, "Reappeared close to player");
                    resumed[i] = true;
                    ++departures;
                }
                else
                {
                    float dx = b.X-old[i].X, dz = b.Z-old[i].Z;
                    Check(dx*dx+dz*dz < .22f, "Car jumped");
                    if (dx*dx+dz*dz < .0000001f) continue;
                }
                old[i] = b;
                int model = traffic.Model(i);
                Check(model >= 0 && model <= StreetTraffic.CitySaloon, "Invalid body");
                Check(PresentDay(model) || model == StreetTraffic.CitySaloon, "Invalid body");
                if (i == OstrovskehoLane) Check(PresentDay(model), "Ostrovského lane is not on a present-day body");
                else Check(model != StreetTraffic.CitySaloon, "Unexpected period-style city saloon slot");
                Check(Abs(traffic.Steer(i)) <= 24 && Abs(traffic.Signal(i)) <= 1, "Invalid wheel or indicator");
                Check(traffic.Speed(i) >= 0 && traffic.Speed(i) < 14, "Speed outside range");
                foreach (var other in tram.Boxes) Check(!Hit(b, other), "Car overlaps tram");
                for (int j = 0; j < i; ++j) Check(!Hit(b, boxes[j]), "Two cars collided");
                if (finished[i] || !resumed[i]) continue;
                ++poses;
                var road = Map.Closest(b.X, b.Z);
                nearest = Min(nearest, road.Gap);
                Check(!Hit(b, Body(road.X, road.Z, road.Yaw)), "Traffic blocks the route");
                foreach (var p in Map.Starts)
                    Check(!Hit(b, Body(p.X, p.Z, p.Yaw)), "Blocked a GT start");
                foreach (var obstacle in Ground.Obstacles)
                    if (Hit(in b, in obstacle))
                        throw new Exception($"Lane {i} hit static obstacle at {b.X},{b.Z}");
                float xSlope = 0, zSlope = 0, warp = 0;
                float axle = 1.25f;
                saloonTurn |= i == OstrovskehoLane && traffic.Signal(i) > 0 && traffic.Steer(i) > 1;
                for (int j = 0; j < 4; ++j)
                {
                    float u = j < 2 ? -.68f : .68f, v = (j&1) == 0 ? -axle : axle;
                    var wheel = Ground.Sample(b.X+b.C*u+b.S*v, b.Z-b.S*u+b.C*v);
                    Check(wheel.Kind == DriveSurfaceKind.Asphalt, "Traffic tyre left asphalt");
                    xSlope += wheel.Height / (4*u);
                    zSlope += wheel.Height / (4*v);
                    warp += Sign(u*v)*wheel.Height*.25f;
                }
                cross = Max(cross, Abs(xSlope));
                grade = Max(grade, Abs(zSlope));
                twist = Max(twist, Abs(warp));
            }
        }
        for (int i = 0; i < traffic.Count; ++i)
            Check(finished[i], $"Lane {i} never completed a full drive");
        Check(saloonTurn, "Ostrovského car did not indicate and steer into an Ostrovského turn");
        if (cross > .12f || grade > .18f || twist > .018f)
            throw new Exception($"Unsuitable ground, cross {cross:P1}, grade {grade:P1}, twist {twist:F4} m");
        Console.WriteLine($"PASS  worst crossfall {cross:P1}, grade {grade:P1}, twist {twist*1000:F1} mm");
        Console.WriteLine($"PASS  {poses} moving poses, {Ground.Obstacles.Length} static boxes, six spawns, nearest GT line {nearest:F2} m");
        Console.WriteLine($"PASS  {arrivals} arrivals and {departures} departures stayed out of the near field");
    }

    // Read target poses independently of the traffic clock and interpolation.
    static Vector2 Point(int index, int forward)
    {
        int n = -1, s = 0;
        foreach (string line in Lanes.Split('\n', StringSplitOptions.RemoveEmptyEntries))
        {
            string[] row = line.Split(',');
            if (line[0] == '@')
            {
                ++n;
                s = int.Parse(row[2]) + forward;
            }
            else if (n == index && s-- == 0) return new Vector2(float.Parse(row[0]), float.Parse(row[1]));
        }
        throw new Exception("No target");
    }

    static void Encounters(int hz, bool crossover = false)
    {
        var gt = new DriveModel();
        gt.SetEnvironment(Ground.Sample);
        if (crossover) Check(gt.TrySwitchVehicle(), "Crossover setup failed");
        int first = crossover ? OstrovskehoLane : 0;
        int end = crossover ? first+1 : PassingCars;
        for (int i = first; i < end; ++i)
        {
            var tram = new StreetTram(Rail);
            var traffic = new StreetTraffic(Lanes, Ground, tram.Boxes);
            gt.SetMovingObstacles(traffic.Boxes);
            Vector2 target = Point(i, 44);
            Vector2 direction = Vector2.Normalize(Point(i, 46)-Point(i, 42));
            float yaw = Atan2(direction.X, direction.Y)*180/PI;
            gt.Reset(target.X, target.Y, yaw + (i%2 == 0 ? 180 : 0));
            for (int frame = 0; frame < 15*hz; ++frame)
            {
                tram.Step(gt, 1f/hz);
                traffic.Step(gt, 1f/hz);
                Check(!Hit(traffic.Boxes[i], Body(gt.X, gt.Z, gt.Yaw)), "AI ran into GT");
            }
            Check(traffic.Speed(i) == 0 && traffic.Braking(i), $"Lane {i} did not wait");
            Check(Distance(traffic.Boxes[i], gt) > 4.4f, "No gap to player");
            gt.Reset(-410, 150);
            for (int frame = 0; frame < 3*hz; ++frame) traffic.Step(gt, 1f/hz);
            Check(traffic.Speed(i) > 1, "Failed to resume");
            var stopped = traffic.Boxes[i];
            gt.Reset(stopped.X, stopped.Z);
            traffic.MakeRoom(gt);
            Check(traffic.Boxes[i].HalfLength == 0 && traffic.Boxes[i].HalfWidth == 0, "Recovery overlapped traffic");
            for (int frame = 0; frame < 6*hz; ++frame) traffic.Step(gt, 1f/hz);
            Check(!Hit(traffic.Boxes[i], Body(gt.X, gt.Z, gt.Yaw)), "Unsafe recovery restart");
        }
        Console.WriteLine(crossover ? $"PASS  {hz} Hz, the Ostrovského car waits for the crossover, releases and recovers"
            : $"PASS  {hz} Hz, {PassingCars} approaches, release and recovery");
    }

    static void MovingGT(int hz)
    {
        foreach (bool opposite in new[] { true, false })
        {
            var traffic = new StreetTraffic(Lanes, Ground, null);
            var gt = new DriveModel();
            gt.SetEnvironment(Ground.Sample);
            gt.SetObstacles(Ground.Obstacles);
            gt.SetMovingObstacles(traffic.Boxes);
            Vector2 start = Point(2, opposite ? 55 : -18);
            gt.Reset(start.X, start.Y, traffic.Yaw(2) + (opposite ? 180 : 0));
            float closest = float.MaxValue;
            for (int frame = 0; frame < 8*hz; ++frame)
            {
                float time = frame/(float)hz;
                bool brake = opposite && time >= 1.5f;
                bool hold = brake && gt.Speed < .4f;
                traffic.Step(gt, 1f/hz);
                gt.Step(1f/hz, !brake && gt.Speed < 10 ? 1 : 0, brake ? 1 : 0, 0, hold);
                Check(!Hit(traffic.Boxes[2], Body(gt.X, gt.Z, gt.Yaw)) && gt.Impact == 0, "GT approach collision");
                closest = Min(closest, Distance(traffic.Boxes[2], gt));
            }
            if (opposite)
                Check(traffic.Speed(2) == 0 && closest > 5 && closest < 12, "Oncoming clearance");
            else
                Check(traffic.Speed(2) > 12 && closest > 16, "Braked for following GT");
        }
        Console.WriteLine($"PASS  {hz} Hz, moving GT head-on and following");
    }

    static void Crossing()
    {
        var traffic = new StreetTraffic(Lanes, Ground, null);
        var gt = new DriveModel();
        // Radlická, first marked crossing. The GT at station 252 leaves too
        // little space after the crossing for the full length of an NPC car.
        Vector2 target = Point(0, 252-88);
        gt.Reset(target.X, target.Y, traffic.Yaw(0));
        for (int i = 0; i < 30*60; ++i) traffic.Step(gt, 1f/60);
        float front = 88 + traffic.Travel(0) + traffic.Boxes[0].HalfLength;
        if (traffic.Speed(0) > 0 || front > 240.9f || front < 232)
            throw new Exception($"Did not keep the zebra clear, front at {front:F2}");
        gt.Reset(-310, 160);
        for (int i = 0; i < 10*60; ++i) traffic.Step(gt, 1f/60);
        Check(88 + traffic.Travel(0) > 259, "Failed to clear the zebra");
        Console.WriteLine("PASS  Radlická car waits before blocked zebra then crosses");
    }

    static void PlayerImpact()
    {
        var vehicles = new StreetVehicles(new StreetTram(Rail), Ground, Lanes);
        var traffic = vehicles.Traffic;
        var gt = new DriveModel();
        gt.SetEnvironment(Ground.Sample);
        var moving = vehicles.Boxes;
        gt.SetMovingObstacles(moving);
        Vector2 target = Point(2, 70);
        gt.Reset(target.X, target.Y, traffic.Yaw(2)+180);
        for (int i = 0; i < 60*10; ++i) vehicles.Step(gt, 1f/60);
        Check(traffic.Speed(2) == 0, "Oncoming car did not wait");
        float peak = 0;
        for (int i = 0; i < 60*4; ++i)
        {
            vehicles.Step(gt, 1f/60);
            gt.Step(1f/60, 1, 0, 0, false);
            peak = Max(peak, gt.Impact);
            Check(!Hit(traffic.Boxes[2], Body(gt.X, gt.Z, gt.Yaw)), "GT entered waiting traffic");
        }
        Check(peak > .15f && gt.Kph < 2, "Missing physical GT contact");
        var other = traffic.Boxes[2];
        int slot = vehicles.Tram.Boxes.Length + 2;
        Check(moving[slot].X == other.X && moving[slot].Z == other.Z,
            "Player and camera are using stale positions");
        gt.Reset(other.X, other.Z);
        vehicles.MakeRoom(gt);
        Check(ReferenceEquals(vehicles.Boxes, moving) && moving[slot].HalfWidth == 0,
            "Recovery left an invisible vehicle in the combined collision buffer");
        Check(moving[0].X == vehicles.Tram.Boxes[0].X && moving[0].Z == vehicles.Tram.Boxes[0].Z,
            "Tram and vehicle positions in the combined buffer disagree");
        Console.WriteLine("PASS  physical GT contact, stable tram and car positions, recovery");
    }

    static void VisibilityThreshold()
    {
        // With the .22 m padding these walls extend .5 m along the ray.
        DriveObstacle Wall(float x) => new DriveObstacle(x, 0, .28f, 2, 0);
        var limit = new SightLine(new[] { Wall(2.5f) });
        Check(limit.Fraction(100, 0, 0, 0) == .97f && !limit.ClearBeyond(100, 0, 0, 0, .97f),
            "A hit at the visibility threshold must hide traffic");
        var far = new SightLine(new[] { Wall(2) });
        Check(far.ClearBeyond(100, 0, 0, 0, .97f), "A hit past the threshold hid traffic");

        // Going west, the grid visits the more distant wall first.
        var both = new SightLine(new[] { Wall(2), Wall(51.5f) });
        Check(!both.ClearBeyond(100, 0, 0, 0, .97f), "Missed a closer wall in a later cell");
        var route = new StreetTraffic(Lanes, Ground, null).Occluders;
        foreach (var p in Map.Starts)
        for (int i = 0; i < PassingCars; ++i)
        {
            Vector2 end = Point(i, 0);
            Check(route.ClearBeyond(p.X, p.Z, end.X, end.Y, .97f) ==
                (route.Fraction(p.X, p.Z, end.X, end.Y) > .97f), "Traffic visibility differs from full ray");
        }
        Console.WriteLine("PASS  traffic visibility threshold and district sight lines");
    }

    static void Terminal()
    {
        var traffic = new StreetTraffic(Lanes, Ground, null);
        var gt = new DriveModel();
        Vector2 end = Point(1, 249-32), start = Point(1, -32);
        gt.Reset(end.X+20, end.Y+22);
        for (int i = 0; i < 70*4; ++i) traffic.Step(gt, .25f);
        Check(traffic.Boxes[1].HalfWidth > 0 && traffic.Speed(1) == 0, "Visible car vanished");
        gt.Reset(-410, -2100);
        for (int i = 0; i < 5; ++i) traffic.Step(gt, .25f);
        Check(traffic.Boxes[1].HalfWidth == 0, "Distant terminal not cleared");
        gt.Reset(start.X+24, start.Y+19);
        for (int i = 0; i < 24*4; ++i) traffic.Step(gt, .25f);
        Check(traffic.Boxes[1].HalfWidth == 0, "Visible car appeared");
        Console.WriteLine("PASS  terminal stays occupied or empty while an endpoint is visible");
    }

    static void KroupovaTurn()
    {
        // Keep the van visible from K Závěrce so it has to stay at its stop.
        var traffic = new StreetTraffic(Lanes, Ground, null);
        var gt = new DriveModel();
        gt.Reset(-280, -1752);
        for (int i = 0; i < 40*4; ++i) traffic.Step(gt, .25f);
        var van = traffic.Boxes[4];
        Check(van.HalfWidth > 0 && traffic.Speed(4) == 0, "Missing Kroupova stop");

        // The map detour pivots here. Leave room for the GT at any heading.
        float radius = Sqrt(DriveModel.HalfLength * DriveModel.HalfLength +
                            DriveModel.HalfWidth * DriveModel.HalfWidth);
        var turn = new DriveObstacle(-359, -1784, radius, radius, 0);
        Check(!Hit(van, turn), "Stopped van blocks the turn from Kroupova into K Závěrce");
        Console.WriteLine("PASS  Kroupova van stops clear of the K Závěrce turn");
    }

    static void StationAndHill()
    {
        const int station = OstrovskehoLane, hill = 7;
        var traffic = new StreetTraffic(Lanes, Ground, null);
        Check(PresentDay(traffic.Model(station)) && traffic.SoundModel(station) == traffic.Model(station),
            "Ostrovského present-day body or sound missing");
        var gt = new DriveModel();

        // The crossing by the platform covers metres 289–295. A car just
        // beyond it leaves too little room to stop clear of the paint.
        Vector2 queue = Point(station, 300-39);
        gt.Reset(queue.X, queue.Y, -102);
        for (int i = 0; i < 60*60; ++i) traffic.Step(gt, 1f/60);
        float front = 39 + traffic.Travel(station) + traffic.Boxes[station].HalfLength;
        Check(traffic.Speed(station) == 0 && front > 282 && front < 289,
            $"Za Ženskými domovy zebra blocked, front at {front:F2}");

        // Wait nearby so the saloon must stay visible. A GT in the other
        // lane should still be able to pass it before the western junction.
        gt.Reset(55, -415, -102);
        for (int i = 0; i < 25*60; ++i) traffic.Step(gt, 1f/60);
        var saloon = traffic.Boxes[station];
        Check(saloon.HalfWidth > 0 && traffic.Speed(station) == 0 &&
              saloon.X > 53 && saloon.X < 58 && !Hit(saloon, Body(gt.X, gt.Z, gt.Yaw)),
              "Station traffic failed to clear the crossing and pull up beside the GT");

        // On the hill, park far enough beyond recovery to leave the last
        // playable metre clear, keeping the whole car on the ground mesh.
        traffic = new StreetTraffic(Lanes, Ground, null);
        gt.Reset(49, -2149, 180);
        for (int i = 0; i < 40*60; ++i) traffic.Step(gt, 1f/60);
        var car = traffic.Boxes[hill];
        float extent = car.HalfLength*Abs(car.C) + car.HalfWidth*Abs(car.S);
        Check(car.HalfWidth > 0 && traffic.Speed(hill) == 0 &&
              car.Z - extent > FreeDriveMap.South &&
              car.Z + extent < FreeDriveMap.South + FreeDriveMap.DrivingRecoveryInset - DriveModel.HalfLength,
              "Stopped car obstructs Na Konvářce or overhangs the map edge");
        Console.WriteLine("PASS  station zebra, room to pass and Na Konvářce recovery clearance");
    }

    static void Main()
    {
        CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
        foreach (int hz in new[] { 12, 30, 60, 144 })
        {
            Encounters(hz);
            MovingGT(hz);
        }
        Encounters(60, crossover: true);
        Walking();
        Crossing();
        PlayerImpact();
        VisibilityThreshold();
        Terminal();
        KroupovaTurn();
        StationAndHill();
        PassingLanes();
        Sweep();
        Reactions();
        Followers();
    }
}
