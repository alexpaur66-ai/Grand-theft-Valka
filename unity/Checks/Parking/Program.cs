using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text.Json;
using PragueDrive;
using static System.MathF;

// Task 33: keyboard parallel parking with the real GT. The production
// DriveModel, WalkModel, DistrictGround, FreeDriveMap, StreetTram and
// StreetTraffic sources are compiled unchanged. Inputs are what the keyboard
// can produce: W, S, A, D and Space as 0 or 1, Shift held for manoeuvre mode.
// Nothing in the district is moved; failures are reported, not fixed.
static class Parking
{
    static string Data(string file) => Path.Combine(AppContext.BaseDirectory, file);
    static readonly DistrictGround Ground = new(File.ReadAllBytes(Data("Ground.bytes")));
    static readonly FreeDriveMap Map = new(File.ReadAllText(Data("Route.csv")));
    static readonly string Lanes = File.ReadAllText(Data("Lanes.csv"));
    static readonly string Rail = File.ReadAllText(Data("Track.csv"));
    // Parked cars, as installed in Ground.bytes: [x, z, halfWidth, halfLength, yaw].
    static readonly float[][] Fleet = JsonSerializer.Deserialize<float[][]>(File.ReadAllText(Data("fleet-collisions.json")));

    const float Axle = DriveModel.Axle, HalfWidth = DriveModel.HalfWidth, HalfLength = DriveModel.HalfLength;
    const float BesideClearance = .75f;  // side gap to the parked car while pulling alongside
    const float FrontGap = 1.5f;         // target gap to the parked car ahead
    const float StopClearance = .45f;    // stop a leg at this bumper clearance
    const float LateralTolerance = .3f, YawTolerance = 3f, LongTolerance = .6f;
    const int MaxLegs = 6;
    const float TyreEdge = DriveModel.Track + .1f;   // outer tyre face from the centre line (approximate)
    const float KerbMargin = .25f;                   // target gap between that face and the kerb

    static readonly List<string> Failures = new();

    static int Main()
    {
        CultureInfo.DefaultThreadCurrentCulture = CultureInfo.InvariantCulture;
        CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
        CheckObstacleSearch();
        float radius = CalibrateRadius();
        Console.WriteLine($"Full-lock reverse radius of the rear axle at manoeuvre speed on flat asphalt: {radius:F2} m");
        Console.WriteLine();

        var spaces = new[] { FindSpace("Radlická near Anděl", 250, 700), FindSpace("Pod Děvínem hill", 2400, 2700) };
        foreach (var space in spaces)
        {
            if (space == null) continue;
            Console.WriteLine(space.Describe());
            foreach (int hz in new[] { 60, 30 })
                foreach (bool rain in new[] { false, true })
                    foreach (bool late in new[] { false, true })
                    {
                        var r = Park(space, radius, hz, rain, late);
                        Console.WriteLine(r.Line());
                        if (!r.Passed) Failures.Add($"{space.Name} {hz} Hz {(rain ? "rain" : "dry")} {r.Attempt}: {r.Why}");
                    }
            Console.WriteLine();
        }

        if (Failures.Count > 0)
        {
            Console.WriteLine($"{Failures.Count} parking run(s) failed:");
            foreach (var f in Failures) Console.WriteLine("  " + f);
            return 1;
        }
        Console.WriteLine("All parking runs passed.");
        return 0;
    }

    // ---------- Geometry ----------

    struct Frame
    {
        public float X, Z, Yaw;   // origin and compass yaw of the parking line
        public (float S, float C) Axes => (Sin(Yaw * PI / 180), Cos(Yaw * PI / 180));
        public (float Lon, float Lat) Local(float x, float z)
        {
            var (s, c) = Axes;
            float dx = x - X, dz = z - Z;
            return (dx * s + dz * c, dx * c - dz * s);   // forward, right
        }
        public (float X, float Z) World(float lon, float lat)
        {
            var (s, c) = Axes;
            return (X + lon * s + lat * c, Z + lon * c - lat * s);
        }
    }

    static string S(float v, int digits = 2)
    {
        float r = MathF.Round(v, digits);
        return (r >= 0 ? "+" : "-") + Abs(r).ToString("F" + digits);
    }

    static float Wrap(float a) => (a % 360 + 540) % 360 - 180;

    static DriveObstacle Box(float x, float z, float yaw) => new(x, z, HalfWidth, HalfLength, yaw);

    // Separating-axis gap between two boxes. Positive is a lower bound on the
    // distance between them, negative means overlap.
    static float Gap(in DriveObstacle a, in DriveObstacle b)
    {
        float best = float.NegativeInfinity;
        foreach (var (s, c) in new[] { (a.S, a.C), (b.S, b.C) })
            foreach (var (ux, uz) in new[] { (c, -s), (s, c) })
            {
                float ca = Project(a, ux, uz), cb = Project(b, ux, uz);
                float d = Abs((a.X - b.X) * ux + (a.Z - b.Z) * uz);
                best = Max(best, d - ca - cb);
            }
        return best;
    }

    static float Project(in DriveObstacle o, float ux, float uz) =>
        o.HalfWidth * Abs(o.C * ux - o.S * uz) + o.HalfLength * Abs(o.S * ux + o.C * uz);

    static IEnumerable<DriveObstacle> Near(DriveObstacle[] list, DriveObstacle car, float range)
    {
        float reachX = range + Project(car, 1, 0), reachZ = range + Project(car, 0, 1);
        foreach (var o in list)
        {
            // A long wall can reach the car even when its centre is in another street.
            if (Abs(o.X - car.X) <= reachX + Project(o, 1, 0) &&
                Abs(o.Z - car.Z) <= reachZ + Project(o, 0, 1))
                yield return o;
        }
    }

    static void CheckObstacleSearch()
    {
        var car = Box(0, 0, 90);
        var wall = new DriveObstacle(-12, 12, .1f, 17, -45);
        var atBumper = new DriveObstacle(HalfLength + .3f, 0, .1f, .1f, 0);
        var distant = new DriveObstacle(0, 12, .1f, .1f, 0);
        var nearby = Near(new[] { wall, atBumper, distant }, car, .5f);
        if (!nearby.SequenceEqual(new[] { wall, atBumper }))
            Failures.Add("obstacle search missed a nearby footprint or included a distant one");
    }

    static float StaticGap(in DriveObstacle box)
    {
        float g = 9;
        foreach (var o in Near(Ground.Obstacles, box, 9)) g = Min(g, Gap(box, o));
        return g;
    }

    static bool WheelsOnAsphalt(float x, float z, float yaw)
    {
        float s = Sin(yaw * PI / 180), c = Cos(yaw * PI / 180);
        foreach (float side in new[] { -DriveModel.Track, DriveModel.Track })
            foreach (float end in new[] { -Axle, Axle })
            {
                var k = Ground.Sample(x + end * s + side * c, z + end * c - side * s).Kind;
                if (k != DriveSurfaceKind.Asphalt && k != DriveSurfaceKind.Cobble) return false;
            }
        return true;
    }

    // ---------- Finding a genuine space ----------

    sealed class Space
    {
        public string Name = "";
        public Frame Line;          // origin at the target centre, yaw = direction of travel
        public float Station, FreeLength, KerbSide;   // KerbSide +1 right of travel, -1 left
        public float[] Ahead = Array.Empty<float>();
        public float KerbOffset, Lane;   // kerb and pull-alongside line, from the target line
        public string Describe() =>
            $"{Name}: route station {Station:F0} m, behind the parked car at {Ahead[0]:F1}, {Ahead[1]:F1}; " +
            $"{FreeLength:F1} m of free kerb behind it, kerb on the {(KerbSide > 0 ? "right" : "left")}; " +
            $"kerb {KerbOffset:F2} m right of the target line; target centre {Line.X:F2}, {Line.Z:F2}, yaw {Line.Yaw:F1}°";
    }

    // The space directly behind a parked car whose row follows the route,
    // for the direction of travel that keeps that car on the kerb side.
    static Space FindSpace(string name, float from, float to)
    {
        foreach (var car in Fleet)
        {
            var p = Map.Closest(car[0], car[1]);
            if (p.Station < from || p.Station > to || p.Gap > 3.5f) continue;
            // Travel parallel to the parked car, with the car on the right.
            foreach (float yaw in new[] { car[4], car[4] + 180 })
            {
                var frame = new Frame { X = car[0], Z = car[1], Yaw = Wrap(yaw) };
                var (_, routeLat) = frame.Local(p.X, p.Z);
                if (routeLat >= 0) continue;      // the route must be to the left of the parked car
                float rear = -car[3];
                float target = rear - FrontGap - HalfLength;
                // Slide a GT box back along the row until it touches scenery or leaves the road.
                float free = 0;
                for (float lon = rear - .1f - HalfLength; lon > rear - 20; lon -= .1f)
                {
                    var (x, z) = frame.World(lon, 0);
                    if (StaticGap(Box(x, z, frame.Yaw)) < .05f || !WheelsOnAsphalt(x, z, frame.Yaw)) break;
                    free = rear - (lon - HalfLength);
                }
                if (free < 2 * HalfLength + FrontGap + .5f) continue;
                // Aim the kerb-side tyres a little off the kerb, measured at the target.
                float kerb = 0;
                while (kerb < 3)
                {
                    var (kx, kz) = frame.World(target, kerb);
                    var kind = Ground.Sample(kx, kz).Kind;
                    if (kind != DriveSurfaceKind.Asphalt && kind != DriveSurfaceKind.Cobble) break;
                    kerb += .02f;
                }
                float shift = kerb - TyreEdge - KerbMargin;
                var (tx, tz) = frame.World(target, shift);
                // The pull-alongside lane must be clear too.
                float lane = -(car[2] + HalfWidth + BesideClearance);
                var (sx, sz) = frame.World(rear + 2, lane);
                if (StaticGap(Box(sx, sz, frame.Yaw)) < .3f) continue;
                return new Space
                {
                    Name = name, Station = p.Station, FreeLength = free, KerbSide = 1,
                    Line = new Frame { X = tx, Z = tz, Yaw = frame.Yaw }, Ahead = car,
                    KerbOffset = kerb - shift, Lane = lane - shift,
                };
            }
        }
        Failures.Add($"{name}: no free kerb space of {2 * HalfLength + FrontGap + .5f:F1} m behind a parked car between stations {from} and {to}");
        Console.WriteLine($"{name}: no genuine space found");
        return null;
    }

    // ---------- The drive ----------

    sealed class World
    {
        public readonly DriveModel Car = new();
        public readonly StreetVehicles Vehicles;
        public readonly WalkModel Walk;
        public readonly DriveObstacle[] Moving = Array.Empty<DriveObstacle>();
        public readonly bool Flat;
        public World(bool flat)
        {
            Flat = flat;
            if (flat)
            {
                Car.SetEnvironment((x, z) => new DriveSurface(0));
                Vehicles = null;
                Walk = null;
                return;
            }
            Car.SetEnvironment(Ground.Sample);
            Car.SetObstacles(Ground.Obstacles);
            Vehicles = new StreetVehicles(new StreetTram(Rail), Ground, Lanes);
            Moving = Vehicles.Boxes;
            Car.SetMovingObstacles(Moving);
            Walk = new WalkModel(Ground, Moving);
        }
    }

    sealed class Result
    {
        public bool Passed;
        public string Why = "";
        public int Hz;
        public bool Rain;
        public int Legs, Frames;
        public float MaxKph, MinStatic = 9, MinMoving = 9, PeakImpact, FinalLat, FinalLon, FinalYaw, KerbGap = float.NaN;
        public int WheelOffRoadFrames;
        public string Door = "none";
        public Tuning Tune;
        public string Attempt = "";
        public string Closest = "";
        public string Line() =>
            $"  {Hz,3} Hz {(Rain ? "rain" : "dry "),-4} {Attempt,-9} {(Passed ? "PASS" : "FAIL")}  legs {Legs}, {Frames / (float)Hz:F1} s, " +
            $"max {MaxKph:F1} km/h, min gap scenery {MinStatic:F2} m, traffic {MinMoving:F2} m, peak impact {PeakImpact:F2}, " +
            $"kerb mount frames {WheelOffRoadFrames}, final lateral {S(FinalLat)} m, along {S(FinalLon)} m, " +
            $"yaw {S(FinalYaw, 1)}°, kerb gap {KerbGap:F2} m, exit {Door}; tuning {Tune.Bias:F2} m, {Tune.Lead:F1}°" +
            $"\n        closest scenery: {Closest}" + (Passed ? "" : $"  [{Why}]");
    }

    sealed class Run
    {
        readonly World w;
        readonly Space space;
        readonly float dt;
        public readonly Result R;
        public Run(Space space, int hz, bool rain, bool flat = false)
        {
            w = new World(flat);
            this.space = space;
            dt = 1f / hz;
            R = new Result { Hz = hz, Rain = rain };
            w.Car.Wetness = rain ? 1 : 0;
        }

        public DriveModel Car => w.Car;
        public (float Lon, float Lat, float Yaw) Pose()
        {
            var (lon, lat) = space.Line.Local(Car.X, Car.Z);
            return (lon, lat, Wrap(Car.Yaw - space.Line.Yaw));
        }
        public (float Lon, float Lat) RearAxle()
        {
            float s = Sin(Car.Yaw * PI / 180), c = Cos(Car.Yaw * PI / 180);
            return space.Line.Local(Car.X - Axle * s, Car.Z - Axle * c);
        }

        public void Place(float lon, float lat)
        {
            var (x, z) = space.Line.World(lon, lat);
            // As PragueGame.ResetTo: walk.Reset, car.Reset, vehicles.MakeRoom.
            w.Walk?.Reset();
            Car.Reset(x, z, space.Line.Yaw);
            w.Vehicles?.MakeRoom(Car);
        }

        // One frame of keyboard input. Shift is held throughout.
        public void Frame(bool forward, bool back, bool left, bool right, bool space = false)
        {
            w.Vehicles?.Step(Car, dt, w.Walk.Body);
            float steer = (right ? 1 : 0) - (left ? 1 : 0);
            Car.Step(dt, forward ? 1 : 0, back ? 1 : 0, steer, space, true);
            Measure();
            if (++R.Frames > 120 * (int)(1 / dt)) throw new TimeoutException("over two minutes");
        }

        void Measure()
        {
            if (w.Flat) return;
            var box = Box(Car.X, Car.Z, Car.Yaw);
            R.MaxKph = Max(R.MaxKph, Car.Kph);
            foreach (var o in Near(Ground.Obstacles, box, 9))
            {
                float g = Gap(box, o);
                if (g < R.MinStatic)
                {
                    R.MinStatic = g;
                    var (oLon, oLat) = space.Line.Local(o.X, o.Z);
                    var (cLon, cLat, cYaw) = Pose();
                    bool parkedCar = Fleet.Any(f => Abs(f[0] - o.X) < .01f && Abs(f[1] - o.Z) < .01f);
                    R.Closest = $"{(parkedCar ? "parked car" : "scenery box")} {o.HalfWidth * 2:F2}×{o.HalfLength * 2:F2} m at {oLon:+0.0;-0.0} m along, {oLat:+0.0;-0.0} m across; GT at {cLon:+0.0;-0.0}, {cLat:+0.0;-0.0}, {cYaw:+0;-0}°, {(Car.Reversing ? "reversing" : "forward")}";
                }
            }
            foreach (var o in Near(w.Moving, box, 12)) R.MinMoving = Min(R.MinMoving, Gap(box, o));
            R.PeakImpact = Max(R.PeakImpact, Car.Impact);
            if (!WheelsOnAsphalt(Car.X, Car.Z, Car.Yaw)) ++R.WheelOffRoadFrames;
        }

        // Bumper clearance to scenery and traffic ahead of (+1) or behind (-1) the GT.
        public float EndClearance(int direction)
        {
            if (w.Flat) return 9;
            var box = Box(Car.X, Car.Z, Car.Yaw);
            float s = Sin(Car.Yaw * PI / 180), c = Cos(Car.Yaw * PI / 180);
            float best = 9;
            foreach (var o in Near(Ground.Obstacles, box, 9).Concat(Near(w.Moving, box, 9)))
            {
                float along = (o.X - Car.X) * s + (o.Z - Car.Z) * c;
                float across = Abs((o.X - Car.X) * c - (o.Z - Car.Z) * s);
                if (along * direction <= 0 || across > HalfWidth + Max(o.HalfWidth, o.HalfLength)) continue;
                best = Min(best, Gap(box, o));
            }
            return best;
        }

        // Hold the pedal for the opposite direction until the GT has stopped.
        public void Stop()
        {
            bool reversing = Car.Reversing;
            for (int i = 0; i < 4 / dt && Car.BodySpeed > .02f; ++i) Frame(reversing, !reversing, false, false);
        }

        // Hold S from rest until reverse engages (or W for first gear).
        public void Engage(bool reverse)
        {
            for (int i = 0; i < 2 / dt && Car.Reversing != reverse; ++i) Frame(!reverse, reverse, false, false);
        }

        public void Trace(string what)
        {
            if (Environment.GetEnvironmentVariable("PARK_TRACE") == null) return;
            var (lon, lat, yaw) = Pose();
            Console.WriteLine($"      {what}: lon {lon:F2} lat {lat:F2} yaw {yaw:F1} offroad {R.WheelOffRoadFrames} min {R.MinStatic:F2}");
        }

        public bool Parked()
        {
            var (lon, lat, yaw) = Pose();
            return Abs(lat) <= LateralTolerance && Abs(yaw) <= YawTolerance && Abs(lon) <= LongTolerance;
        }

        public void Finish()
        {
            for (int i = 0; i < .5f / dt; ++i) Frame(false, false, false, false, true);
            var (lon, lat, yaw) = Pose();
            R.FinalLon = lon; R.FinalLat = lat; R.FinalYaw = yaw;
            R.KerbGap = KerbGap();
            if (w.Walk != null && w.Walk.TryExit(Car))
            {
                float s = Sin(Car.Yaw * PI / 180), c = Cos(Car.Yaw * PI / 180);
                float side = (w.Walk.X - Car.X) * c - (w.Walk.Z - Car.Z) * s;
                R.Door = side < 0 ? "driver's door (road side)" : "passenger door (kerb side)";
            }
        }

        // Distance from the GT's kerb-side flank to the first non-road sample.
        float KerbGap()
        {
            float s = Sin(Car.Yaw * PI / 180), c = Cos(Car.Yaw * PI / 180);
            float best = float.NaN;
            foreach (float end in new[] { -HalfLength + .3f, 0, HalfLength - .3f })
                for (float d = 0; d < 2.5f; d += .02f)
                {
                    float lat = (HalfWidth + d) * space.KerbSide;
                    var k = Ground.Sample(Car.X + end * s + lat * c, Car.Z + end * c - lat * s).Kind;
                    if (k == DriveSurfaceKind.Asphalt || k == DriveSurfaceKind.Cobble) continue;
                    best = float.IsNaN(best) ? d : Min(best, d);
                    break;
                }
            return best;
        }
    }

    // Tuning a driver learns once on an empty, flat car park: how early to
    // start the counter-lock (metres of lateral lead) and how early to centre
    // the wheel (degrees of yaw lead). Found by grid search, then reused.
    struct Tuning { public float Bias, Lead; }

    static void ReverseIn(Run run, float radius, Tuning tune, float k)
    {
        run.Engage(true);
        bool counter = false, straight = false;
        float turning = 0;
        while (true)
        {
            var (_, latR) = run.RearAxle();
            var (lon, _, yaw) = run.Pose();
            float psi = Abs(yaw) * PI / 180;
            float remaining = -latR * k;
            if (!counter && remaining <= radius * (1 - Cos(psi)) + tune.Bias)
            {
                counter = true;
                turning = Sign(yaw);
            }
            // Centre the wheel once the heading is within the lead of the kerb line.
            straight |= counter && yaw * turning <= tune.Lead;
            if (straight && lon <= 0 || run.EndClearance(-1) <= StopClearance) break;
            bool steerRight = !straight && (!counter ? k > 0 : k < 0);
            bool steerLeft = !straight && !steerRight;
            run.Frame(false, true, steerLeft, steerRight);
        }
        run.Stop();
    }

    static Tuning Calibrate(float radius, int hz, float lane)
    {
        var flat = new Space { Name = "flat", Line = new Frame { X = 0, Z = 0, Yaw = 0 }, KerbSide = 1, Lane = lane, Ahead = new float[5] };
        float d = Abs(lane);
        float theta = Acos(Max(-1, 1 - d / (2 * radius)));
        float startRear = -Axle + 2 * radius * Sin(theta);
        var best = new Tuning();
        float bestCost = float.MaxValue;
        for (float bias = 0; bias <= 1.2f; bias += .05f)
            for (float lead = 0; lead <= 12; lead += .5f)
            {
                var run = new Run(flat, hz, false, true);
                run.Place(startRear + Axle, lane);
                var tune = new Tuning { Bias = bias, Lead = lead };
                try { ReverseIn(run, radius, tune, 1); }
                catch (TimeoutException) { continue; }
                var (_, lat, yaw) = run.Pose();
                float cost = Abs(lat) + .05f * Abs(yaw);
                if (cost < bestCost - 1e-6f) { bestCost = cost; best = tune; }
            }
        return best;
    }

    // A late counter-lock is the usual mistake. It leaves the GT angled with
    // its rear wheel near the kerb, so the correction legs must recover.
    const float LateCounter = .5f;

    static readonly Dictionary<(int, float), Tuning> Tunings = new();

    static Result Park(Space space, float radius, int hz, bool rain, bool late)
    {
        if (!Tunings.TryGetValue((hz, space.Lane), out var tune))
            Tunings[(hz, space.Lane)] = tune = Calibrate(radius, hz, space.Lane);
        var used = tune;
        if (late) used.Bias -= LateCounter;
        var run = new Run(space, hz, rain);
        var r = run.R;
        r.Tune = used;
        r.Attempt = late ? "late lock" : "learned";
        try
        {
            float k = space.KerbSide;
            float dt = 1f / hz;
            float lane = space.Lane;
            // Two equal full-lock arcs of the rear axle from the lane to the kerb line.
            float d = Abs(lane);
            float theta = Acos(Max(-1, 1 - d / (2 * radius)));
            float startRear = -Axle + 2 * radius * Sin(theta);

            // 1. Pull alongside the parked car in manoeuvre mode from 12 m back.
            run.Place(startRear + Axle - 12, lane);
            while (true)
            {
                var (rearLon, _) = run.RearAxle();
                float v = Abs(run.Car.Speed);
                if (rearLon + v * v / (2 * 8.5f) + v * dt >= startRear) break;
                var (_, lat, yaw) = run.Pose();
                // Keep the lane by tapping A or D, as a driver would.
                float aim = (lane - lat) * .25f - yaw * PI / 180;
                run.Frame(true, false, aim < -.02f, aim > .02f);
            }
            run.Stop();
            r.Legs = 1;
            run.Trace("alongside");

            // 2. Reverse: full lock toward the kerb, then full counter-lock.
            ReverseIn(run, radius, used, k);
            r.Legs = 2;
            run.Trace("reversed in");

            // 3. Correct with short pure-pursuit legs along the kerb line.
            bool forward = true;
            while (!run.Parked() && r.Legs < MaxLegs)
            {
                run.Engage(!forward);
                ++r.Legs;
                while (true)
                {
                    var (lon, _, _) = run.Pose();
                    if (forward ? lon >= LongTolerance * .5f && run.Parked() || lon >= 1.5f : lon <= -LongTolerance * .5f && run.Parked() || lon <= -1.5f) break;
                    if (run.EndClearance(forward ? 1 : -1) <= StopClearance) break;
                    float s = Sin(run.Car.Yaw * PI / 180), c = Cos(run.Car.Yaw * PI / 180);
                    float guide = forward ? Axle : -Axle;
                    var (gLon, gLat) = space.Line.Local(run.Car.X + guide * s, run.Car.Z + guide * c);
                    var (px, pz) = space.Line.World(gLon + (forward ? 2.5f : -2.5f), 0);
                    float vx = px - (run.Car.X + guide * s), vz = pz - (run.Car.Z + guide * c);
                    float side = vx * c - vz * s;   // target to the right of the car (+)
                    run.Frame(forward, !forward, side < -.04f, side > .04f);
                }
                run.Stop();
                run.Trace(forward ? "forward leg" : "reverse leg");
                forward = !forward;
            }

            run.Finish();
            var why = new List<string>();
            if (!run.Parked()) why.Add("not inside the space tolerance");
            if (r.MinStatic < .02f || r.PeakImpact > .01f) why.Add("touched scenery");
            if (r.MinMoving < .02f) why.Add("touched traffic");
            // The learned attempt must stay off the kerb. The late attempt mounts
            // it by design and passes if it recovers with all wheels back on the road.
            if (!late && r.WheelOffRoadFrames > 0) why.Add("wheel left the road surface (kerb)");
            if (!WheelsOnAsphalt(run.Car.X, run.Car.Z, run.Car.Yaw)) why.Add("finished with a wheel off the road");
            if (r.MaxKph > DriveModel.ManoeuvreKph + 1) why.Add("above manoeuvre speed");
            if (r.Door == "none") why.Add("no door exit");
            r.Passed = why.Count == 0;
            r.Why = string.Join("; ", why);
        }
        catch (TimeoutException e)
        {
            r.Why = e.Message;
        }
        return r;
    }

    // Reverse at full lock on flat, empty ground and measure the rear-axle circle.
    static float CalibrateRadius()
    {
        var car = new DriveModel();
        car.SetEnvironment((x, z) => new DriveSurface(0));
        car.Reset(0, 0, 0);
        const float dt = 1f / 240;
        for (int i = 0; i < 240 && !car.Reversing; ++i) car.Step(dt, 0, 1, 0, false, true);
        var pts = new List<(float X, float Z)>();
        for (int i = 0; i < 240 * 6; ++i)
        {
            car.Step(dt, 0, 1, 1, false, true);
            if (i >= 240 * 2 && i % 120 == 0)
            {
                float s = Sin(car.Yaw * PI / 180), c = Cos(car.Yaw * PI / 180);
                pts.Add((car.X - Axle * s, car.Z - Axle * c));
            }
        }
        // Circumradius of the first, middle and last samples.
        var (a, b, c2) = (pts[0], pts[pts.Count / 2], pts[^1]);
        float ab = Hypot(a, b), bc = Hypot(b, c2), ca = Hypot(c2, a);
        float area = Abs((b.X - a.X) * (c2.Z - a.Z) - (b.Z - a.Z) * (c2.X - a.X)) / 2;
        return ab * bc * ca / (4 * area);
    }

    static float Hypot((float X, float Z) a, (float X, float Z) b) => Sqrt((a.X - b.X) * (a.X - b.X) + (a.Z - b.Z) * (a.Z - b.Z));
}
