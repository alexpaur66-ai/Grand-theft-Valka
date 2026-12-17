// Hill garage drive check (tasks 182–184).
//
// Drives the production Vltava GT (DriveModel, DistrictGround, WalkModel and
// SightLine, compiled unchanged) into and out of the proposed open bay at
// OSM way 50215454 on Pod Děvínem. It uses the baked Ground.bytes with one
// change: the front wall row of that garage is replaced by the two pier rows
// in ../site.json. The same visit is replayed against the unchanged
// obstacles, where it must stop at the closed front wall.
//
// Inputs: analogue steering (as from a pad), on/off pedals, manoeuvre mode
// (Shift), no traffic. Output is deterministic. Exit status 1 on failure.

using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Text.Json;
using PragueDrive;
using static System.MathF;

static class Program
{
    static string Data(string name) => Path.Combine(AppContext.BaseDirectory, name);
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(Data("Ground.bytes")));
    static readonly JsonElement Site = JsonDocument.Parse(File.ReadAllText(Data("site.json"))).RootElement;

    static Vector2 V(JsonElement e) => new Vector2(e[0].GetSingle(), e[1].GetSingle());
    static float F(string a, string b) => Site.GetProperty(a).GetProperty(b).GetSingle();

    static readonly Vector2 Door = V(Site.GetProperty("door").GetProperty("centre"));
    static readonly Vector2 T = V(Site.GetProperty("face").GetProperty("tangent"));
    static readonly Vector2 N = V(Site.GetProperty("face").GetProperty("outward"));
    static readonly float Sill = F("door", "sill"), Head = F("door", "head"), HalfDoor = F("door", "half_width");
    static readonly float Depth = F("house", "depth"), Eaves = F("house", "eaves"), Ceiling = F("ceiling", "height");
    static readonly float FaceLength = F("face", "length");
    const float Roof = 1.334f;          // GT roof above the body origin (PlayerCar measurements: 1.3337 m)
    const float LeafClear = .058f;      // raised slats and handle hang this far below the opening head (bay.py)
    const float Axle = DriveModel.Axle, Wheelbase = 2 * DriveModel.Axle, FullLock = .637f;
    const float Wall = .09f;            // street.obstacles() wall half thickness

    static Vector2 World(float u, float d) => Door + T * u + N * d;
    static (float u, float d) Local(Vector2 p) => (Vector2.Dot(p - Door, T), Vector2.Dot(p - Door, N));
    static float YawOf(Vector2 f) => Atan2(f.X, f.Y) * 180 / PI;
    static Vector2 Fwd(float yaw) => new Vector2(Sin(yaw * PI / 180), Cos(yaw * PI / 180));
    static Vector2 RightOf(float yaw) => new Vector2(Cos(yaw * PI / 180), -Sin(yaw * PI / 180));
    static float H(Vector2 p) => Ground.Sample(p.X, p.Y).Height;

    static DriveObstacle Row(JsonElement r) =>
        new DriveObstacle(r[0].GetSingle(), r[1].GetSingle(), r[2].GetSingle(), r[3].GetSingle(), r[4].GetSingle());

    static DriveObstacle[] Proposed()
    {
        var remove = Site.GetProperty("collision").GetProperty("remove").EnumerateArray().Select(Row).ToArray();
        var add = Site.GetProperty("collision").GetProperty("add").EnumerateArray().Select(Row);
        var kept = new List<DriveObstacle>();
        int removed = 0;
        foreach (var o in Ground.Obstacles)
        {
            bool match = remove.Any(r => Abs(r.X - o.X) < 1e-3f && Abs(r.Z - o.Z) < 1e-3f && Abs(r.HalfWidth - o.HalfWidth) < 1e-4f &&
                                         Abs(r.HalfLength - o.HalfLength) < 1e-3f && Abs(r.S - o.S) < 1e-4f && Abs(r.C - o.C) < 1e-4f);
            if (match) removed++; else kept.Add(o);
        }
        if (removed != remove.Length) throw new InvalidDataException($"Front wall row found {removed} times, expected {remove.Length}");
        kept.AddRange(add);
        return kept.ToArray();
    }

    // Lower bound on the clearance between two boxes, by bisection on the separating-axis test.
    static float Gap(in DriveObstacle a, in DriveObstacle b)
    {
        if (DriveObstacle.Overlap(a, b, 0)) return -1;
        float lo = 0, hi = 3;
        if (!DriveObstacle.Overlap(a, b, hi)) return hi;
        for (int i = 0; i < 18; ++i) { float m = (lo + hi) / 2; if (DriveObstacle.Overlap(a, b, m)) hi = m; else lo = m; }
        return lo;
    }

    sealed class Run
    {
        public bool Pass;
        public string Why = "";
        public float MinGap = 9, PeakImpact, MaxKph, MinHeadClear = 9, MinLeafClear = 9, PeakPitch, PeakRoll;
        public float EntryGap = 9, EntryImpact, StepLeft, StepRight, FinalU, FinalD, YawErr, DriverRoom, PassengerRoom, Seconds;
        public int Legs, Contacts;
        public bool Exit;
        public string ExitSide = "";
        public float CamLeafGap, CamY, CamD;
        public bool CamOutside, CamInside, CamSees;
        public string Closest = "";
    }

    // Rear-axle pure pursuit over a polyline sampled every 5 cm.
    sealed class Follow
    {
        readonly List<Vector2> path;
        int at;
        public Follow(List<Vector2> p) { path = p; }
        public float Remaining(Vector2 p)
        {
            float best = float.MaxValue; int bi = at;
            for (int i = at; i < Math.Min(path.Count, at + 200); ++i)
            {
                float d = Vector2.DistanceSquared(path[i], p);
                if (d < best) { best = d; bi = i; }
            }
            at = bi;
            return (path.Count - 1 - at) * .05f;
        }
        public float Steer(Vector2 rear, float yaw, float look, bool reverse)
        {
            Remaining(rear);
            int target = Math.Min(path.Count - 1, at + (int)(look / .05f));
            Vector2 v = path[target] - rear;
            if (v.LengthSquared() < 1e-6f) return 0;
            var f = reverse ? -Fwd(yaw) : Fwd(yaw);
            float alpha = Atan2(Vector2.Dot(v, RightOf(yaw)), Vector2.Dot(v, f));
            float angle = Atan(2 * Wheelbase * Sin(alpha) / Max(look, .5f));
            float input = Math.Clamp(angle / FullLock, -1, 1);
            return input;   // backing with the wheel turned right takes the rear to the right
        }
    }

    static void Line(List<Vector2> p, Vector2 a, Vector2 b)
    {
        int n = Math.Max(1, (int)(Vector2.Distance(a, b) / .05f));
        for (int i = p.Count > 0 ? 1 : 0; i <= n; ++i) p.Add(Vector2.Lerp(a, b, i / (float)n));
    }

    static void Arc(List<Vector2> p, Vector2 centre, Vector2 to)
    {
        var from = p[^1];
        float r = Vector2.Distance(centre, from);
        float a0 = Atan2(from.Y - centre.Y, from.X - centre.X), a1 = Atan2(to.Y - centre.Y, to.X - centre.X);
        float da = a1 - a0;
        while (da > PI) da -= 2 * PI;
        while (da < -PI) da += 2 * PI;
        int n = Math.Max(2, (int)(Abs(da) * r / .05f));
        for (int i = 1; i <= n; ++i) { float a = a0 + da * i / n; p.Add(centre + r * new Vector2(Cos(a), Sin(a))); }
    }

    sealed class Sim
    {
        public readonly DriveModel Car = new DriveModel();
        readonly DriveObstacle[] obstacles;
        readonly float dt;
        readonly Run r;
        public float Time, FrameGap = 9;
        public static readonly bool Trace = Environment.GetEnvironmentVariable("GARAGE_TRACE") == "2";
        public Sim(DriveObstacle[] obstacles, int hz, bool wet, Run run)
        {
            this.obstacles = obstacles; dt = 1f / hz; r = run;
            Car.SetEnvironment(Ground.Sample);
            Car.SetObstacles(obstacles);
            Car.Wetness = wet ? 1 : 0;
        }
        public Vector2 Pos => new Vector2(Car.X, Car.Z);
        public Vector2 Rear => Pos - Fwd(Car.Yaw) * Axle;

        public void Frame(float throttle, float brake, float steer, bool hand)
        {
            Car.Step(dt, throttle, brake, steer, hand, true);
            Time += dt;
            r.PeakImpact = Max(r.PeakImpact, Car.Impact);
            r.MaxKph = Max(r.MaxKph, Car.Kph);
            r.PeakPitch = Max(r.PeakPitch, Abs(Car.Pitch));
            r.PeakRoll = Max(r.PeakRoll, Abs(Car.Roll));
            var box = new DriveObstacle(Car.X, Car.Z, DriveModel.HalfWidth, DriveModel.HalfLength, Car.Yaw);
            FrameGap = 9;
            foreach (var o in obstacles)
            {
                if (Abs(o.X - Car.X) > 14 || Abs(o.Z - Car.Z) > 14) continue;
                float g = Gap(box, o);
                if (g < 0) { r.Contacts++; g = 0; }
                FrameGap = Min(FrameGap, g);
                if (g < r.MinGap)
                {
                    r.MinGap = g;
                    var (ou, od) = Local(new Vector2(o.X, o.Z));
                    r.Closest = $"box {2 * o.HalfWidth:F2}×{2 * o.HalfLength:F2} m at u {ou:+0.0;-0.0}, d {od:+0.0;-0.0}";
                }
            }
            // Roof clearance while any part of the body is in the opening or under the raised leaf.
            float roof = Car.BodyHeight + Roof + Abs(Sin(Car.Pitch * PI / 180)) * DriveModel.HalfLength;
            var (_, d) = Local(Pos);
            float reach = DriveModel.HalfLength + .2f;
            if (d - reach < 0 && d + reach > -2 * Wall) r.MinHeadClear = Min(r.MinHeadClear, Head - roof);
            if (d - reach < -2 * Wall) r.MinLeafClear = Min(r.MinLeafClear, Head - LeafClear - roof);
        }

        public void Stop()
        {
            for (int i = 0; i < 4 / dt && Car.Kph > .05f; ++i) Frame(Car.Reversing ? 1 : 0, Car.Reversing ? 0 : 1, 0, true);
            for (int i = 0; i < .5f / dt; ++i) Frame(0, 0, 0, true);
        }

        public Run R => r;
        public void EngageGear(bool reverse) => Engage(reverse);

        // Hold S from rest until reverse engages, or W for first gear.
        void Engage(bool reverse)
        {
            for (int i = 0; i < 3 / dt && Car.Reversing != reverse; ++i) Frame(reverse ? 0 : 1, reverse ? 1 : 0, 0, false);
        }

        // Follow a rear-axle path at a walking pace to its end, forward or in reverse.
        public bool Drive(Follow f, bool reverse, float kph, float look, float limit = 90)
        {
            r.Legs++;
            Engage(reverse);
            float start = Time;
            while (Time - start < limit)
            {
                float left = f.Remaining(Rear);
                if (left < .06f) { Stop(); return true; }
                float target = Min(kph, 1.5f + left * 3);
                float steer = f.Steer(Rear, Car.Yaw, look, reverse);
                bool slow = Car.Kph < target, fast = Car.Kph > target + 1.2f;
                if (Trace && (int)(Time * 2) != (int)((Time - dt) * 2))
                {
                    var (tu, td) = Local(Pos);
                    Console.WriteLine($"      t {Time:F1} u {tu:F2} d {td:F2} yaw {Car.Yaw:F1} kph {Car.Kph:F2} steer {steer:F2} left {left:F2} gear {Car.Gear} impact {Car.Impact:F3} body {Car.BodyHeight:F3}");
                }
                if (reverse) Frame(fast ? 1 : 0, slow ? 1 : 0, steer, false);
                else Frame(slow ? 1 : 0, fast ? 1 : 0, steer, false);
                if (r.Contacts > 0) return false;
            }
            return false;
        }
    }

    // Open-loop leg at a fixed wheel position, ended 0.3 m before anything (or 3 cm closer than at the start), on alignment, or after a distance.
    static float Guarded(Sim sim, bool reverse, float steer, float maxTravel, Func<bool> done)
    {
        sim.R.Legs++;
        sim.EngageGear(reverse);
        var from = sim.Pos;
        float start = sim.Time, travelled = 0, limit = Min(.3f, sim.FrameGap - .03f);
        while (sim.Time - start < 30)
        {
            travelled = Vector2.Distance(from, sim.Pos);
            if (travelled > maxTravel || done() || (travelled > .05f && sim.FrameGap < limit)) break;
            bool slow = sim.Car.Kph < 3, fast = sim.Car.Kph > 4.2f;
            if (reverse) sim.Frame(fast ? 1 : 0, slow ? 1 : 0, steer, false);
            else sim.Frame(slow ? 1 : 0, fast ? 1 : 0, steer, false);
            if (sim.R.Contacts > 0) break;
        }
        sim.Stop();
        return travelled;
    }

    readonly struct Plan
    {
        public readonly float S, Lane, Radius, Look, Offset, Back, Q;
        public readonly bool Reverse;
        public Plan(bool reverse, float s, float lane, float radius, float look, float offset, float back, float q)
        { Reverse = reverse; S = s; Lane = lane; Radius = radius; Look = look; Offset = offset; Back = back; Q = q; }
        public string Approach => (Reverse ? "back in, " : "nose in, ") + (S > 0 ? "from −u" : "from +u");
        public override string ToString() =>
            $"{(Reverse ? "reverse" : "forward")} entry, rear axle on a {Lane:F1} m lane line and a {Radius:F1} m arc, look-ahead {Look:F1} m, " +
            $"offset {Offset:F2} m to the passenger side; leave by turning at {Back:F1} m towards {(Q > 0 ? "+u" : "−u")}";
    }

    static float InnerHalf => FaceLength * .5f - Wall;
    static readonly float YawIn = YawOf(-N);
    static readonly float RightSign = Vector2.Dot(RightOf(YawIn), T) > 0 ? 1 : -1;
    static readonly float CentreStop = -Depth + Wall + .45f + DriveModel.HalfLength;

    // One visit: approach along the road, pull in (nose first, or back in after passing the door),
    // stop, get out, then leave the other way round and drive away along the lane.
    static Run Visit(DriveObstacle[] obstacles, int hz, bool wet, Plan p)
    {
        var r = new Run();
        var sim = new Sim(obstacles, hz, wet, r);
        float yawPark = p.Reverse ? YawOf(N) : YawIn;
        float rightSign = Vector2.Dot(RightOf(yawPark), T) > 0 ? 1 : -1;
        float uIn = rightSign * p.Offset;
        float centreStop = -Depth + Wall + .45f + DriveModel.HalfLength;
        // Rear axle when parked: behind the centre when facing in, deeper than the centre when facing out.
        float rearStop = p.Reverse ? centreStop - Axle : centreStop + Axle;
        var heading = T * p.S;
        bool ok;
        if (!p.Reverse)
        {
            float uTurn = uIn - p.S * p.Radius;
            var entry = new List<Vector2>();
            Line(entry, World(uTurn - p.S * 24, p.Lane), World(uTurn, p.Lane));
            Arc(entry, World(uTurn, p.Lane - p.Radius), World(uIn, p.Lane - p.Radius));
            Line(entry, World(uIn, p.Lane - p.Radius), World(uIn, rearStop));
            var centre = entry[0] + heading * Axle;
            sim.Car.Reset(centre.X, centre.Y, YawOf(heading));
            Settle(sim, hz, r);
            ok = sim.Drive(new Follow(entry), false, 5, p.Look);
        }
        else
        {
            // Pass the door, stop with the rear axle one arc past it, then reverse round the arc.
            float uTurn = uIn + p.S * p.Radius;
            var pass = new List<Vector2>();
            Line(pass, World(uTurn - p.S * 24, p.Lane), World(uTurn + p.S * 1.0f, p.Lane));
            var centre = pass[0] + heading * Axle;
            sim.Car.Reset(centre.X, centre.Y, YawOf(heading));
            Settle(sim, hz, r);
            ok = sim.Drive(new Follow(pass), false, 6, 2.2f);
            if (ok)
            {
                var back = new List<Vector2> { sim.Rear };
                Line(back, sim.Rear, World(uTurn, p.Lane));
                Arc(back, World(uTurn, p.Lane - p.Radius), World(uIn, p.Lane - p.Radius));
                Line(back, World(uIn, p.Lane - p.Radius), World(uIn, rearStop));
                ok = sim.Drive(new Follow(back), true, 4, p.Look);
            }
        }
        var (fu, fd) = Local(sim.Pos);
        r.FinalU = fu; r.FinalD = fd;
        r.YawErr = Abs(((sim.Car.Yaw - yawPark) % 360 + 540) % 360 - 180);
        // Height step each wheel track climbs at the door line (40 cm either side of it).
        float Step(float u) => H(World(u, -.4f)) - H(World(u, .4f));
        r.StepLeft = Step(uIn - DriveModel.Track * rightSign);
        r.StepRight = Step(uIn + DriveModel.Track * rightSign);
        r.DriverRoom = InnerHalf + rightSign * fu - DriveModel.HalfWidth;
        r.PassengerRoom = InnerHalf - rightSign * fu - DriveModel.HalfWidth;
        if (!ok) { r.Why = $"entry {(r.Contacts > 0 ? "contact with " + r.Closest : "stalled")}, GT centre at u {fu:F2} d {fd:F2}, yaw error {r.YawErr:F0}°"; return r; }
        if (Abs(fd - centreStop) > .35f || Abs(fu - uIn) > .25f || r.YawErr > 4)
        { r.Why = $"parked off target: u {fu:F2} d {fd:F2}, yaw error {r.YawErr:F1}°"; return r; }

        r.EntryGap = r.MinGap; r.EntryImpact = r.PeakImpact;
        Camera(sim.Car, obstacles, r);

        // Get out with the game's own exit rule, against the same obstacles.
        var walk = new WalkModel(Ground.Sample, obstacles);
        r.Exit = walk.TryExit(sim.Car);
        if (r.Exit)
            r.ExitSide = Vector2.Dot(new Vector2(walk.X, walk.Z) - sim.Pos, RightOf(sim.Car.Yaw)) < 0 ? "driver's door" : "passenger's door";

        // Leave: straight out to the turning point, then turn onto the lane and drive away.
        const float R2 = 3.7f;
        var away = new List<Vector2> { sim.Rear };
        Line(away, sim.Rear, World(uIn, p.Back));
        if (!p.Reverse)
        {
            if (!sim.Drive(new Follow(away), true, 4, 1.6f)) { r.Why = $"reverse out {(r.Contacts > 0 ? "contact with " + r.Closest : "stalled")}"; return r; }
            away = new List<Vector2> { sim.Rear };
            Arc(away, World(uIn + p.Q * R2, p.Back), World(uIn + p.Q * R2, p.Back - R2));
        }
        else
        {
            // Forward out to the turning point, then full lock towards the lane, shuffling back
            // on opposite lock whenever the nose comes within 0.3 m of the far side.
            if (!sim.Drive(new Follow(away), false, 4, 1.6f)) { r.Why = $"pull out {(r.Contacts > 0 ? "contact with " + r.Closest : "stalled")}"; return r; }
            float goal = YawOf(T * p.Q);
            float Err() => Abs(((sim.Car.Yaw - goal) % 360 + 540) % 360 - 180);
            float lockSign = Vector2.Dot(RightOf(sim.Car.Yaw), T * p.Q) > 0 ? 1 : -1;
            for (int shuffle = 0; shuffle < 4 && Err() > 6; ++shuffle)
            {
                Guarded(sim, false, lockSign, 8, () => Err() < 6);
                if (r.Contacts > 0 || Err() < 6) break;
                Guarded(sim, true, -lockSign, 2.5f, () => Err() < 6);
                if (r.Contacts > 0) break;
            }
            if (r.Contacts > 0 || Err() > 20) { r.Why = $"turn out {(r.Contacts > 0 ? "contact with " + r.Closest : $"left at {Err():F0}° to the lane")}"; return r; }
            away = new List<Vector2> { sim.Rear };
            var (ru, _) = Local(sim.Rear);
            Line(away, sim.Rear, World(ru + p.Q * 2, p.Lane));
        }
        Line(away, away[^1], World(Local(away[^1]).u + p.Q * 7, p.Lane));
        Line(away, away[^1], World(Local(away[^1]).u + p.Q * 15, p.Lane));
        if (!sim.Drive(new Follow(away), false, 6, 2.2f)) { r.Why = $"drive away {(r.Contacts > 0 ? "contact with " + r.Closest : "stalled")}"; return r; }
        r.Seconds = sim.Time;
        r.Pass = r.Contacts == 0 && r.PeakImpact <= .01f && r.MinGap > .02f && r.Exit &&
                 r.MinHeadClear > .3f && r.MinLeafClear > .3f && r.CamSees;
        if (!r.Pass) r.Why = $"entry gap {r.EntryGap:F3} impact {r.EntryImpact:F3}; exit {r.Exit}, camera {r.CamSees}, min gap {r.MinGap:F3} to {r.Closest}, impact {r.PeakImpact:F3}, head {r.MinHeadClear:F2}";
        return r;
    }

    static void Settle(Sim sim, int hz, Run r)
    {
        for (int i = 0; i < hz; ++i) sim.Frame(0, 0, 0, true);
        r.Contacts = 0; r.MinGap = 9; r.PeakImpact = 0; r.Legs = 0;
    }

    static string Overhangs(bool withGarage)
    {
        var text = File.ReadAllText(Data("Overhangs.csv")).TrimEnd('\n', '\r') + "\n";
        if (!withGarage) return text;
        var o = Site.GetProperty("overhang");
        return text + string.Join(",", Enumerable.Range(0, 6).Select(i => o[i].GetSingle().ToString("R", CultureInfo.InvariantCulture))) + "\n";
    }

    // DriveCamera.Follow in the chase view, settled: no drag, no zoom, speed 0, heading and height caught up.
    static void Camera(DriveModel car, DriveObstacle[] obstacles, Run r, bool overhang = true)
    {
        var sight = new SightLine(obstacles, null, Overhangs(overhang));
        var p = new Vector3(car.X, car.BodyHeight, car.Z);
        var forward = new Vector3(Fwd(car.Yaw).X, 0, Fwd(car.Yaw).Y);
        const float distance = 6.05f, baseLift = 2.45f;
        var arm = -forward * distance;
        var end = p + arm;
        float grade = Sin(car.Pitch * PI / 180);
        float extension = Min(1, sight.CameraFraction(p.X, p.Y + .9f, p.Z, end.X, car.BodyHeight + baseLift + grade * distance, end.Z));
        var position = p + extension * arm;
        float up = baseLift + grade * distance * extension;
        float tight = 1 - SmoothStep(InverseLerp(.16f, .77f, extension));
        position.Y = Max(car.BodyHeight + up + tight * 1.8f, Ground.Sample(position.X, position.Z).Height + 1.15f);
        position.Y = Max(position.Y, p.Y + tight * 3.5f);
        position.Y = sight.CameraY(p.X, p.Y + .9f, p.Z, position.X, position.Y, position.Z);
        var (camU, camD) = Local(new Vector2(position.X, position.Z));
        r.CamD = camD; r.CamY = position.Y;
        bool inside = camD < -2 * Wall - .1f && camD > -Depth + 2 * Wall + .1f && Abs(camU) < InnerHalf - .1f && position.Y < Ceiling - .02f;
        r.CamOutside = camD > .3f;
        // Line from the lens to the middle of the GT roof: through the opening below the raised leaf if it crosses it.
        var roof = p + Vector3.UnitY * Roof;
        var (_, roofD) = Local(new Vector2(roof.X, roof.Z));
        bool crosses = (camD > 0) != (roofD > 0);
        float k = crosses ? camD / (camD - roofD) : 0;
        float yAtDoor = position.Y + (roof.Y - position.Y) * k;
        r.CamLeafGap = crosses ? Head - LeafClear - yAtDoor : Ceiling - Max(position.Y, roof.Y);
        r.CamInside = inside;
        r.CamSees = (r.CamOutside || inside) && r.CamLeafGap > .02f && (!crosses || yAtDoor > Sill) && Vector3.Distance(position, roof) > 1;
    }

    static float SmoothStep(float t) { t = Math.Clamp(t, 0, 1); return t * t * (3 - 2 * t); }
    static float InverseLerp(float a, float b, float v) => Math.Clamp((v - a) / (b - a), 0, 1);

    static int Main()
    {
        var proposed = Proposed();
        Console.WriteLine($"Hill garage, OSM way 50215454: door centre ({Door.X:F2}, {Door.Y:F2}), opening {2 * HalfDoor:F2} × {Head - Sill:F2} m, " +
                          $"sill {Sill:F3}, head {Head:F3}, ceiling {Ceiling:F3}, eaves {Eaves:F3}");
        Console.WriteLine($"Inside: {2 * InnerHalf:F2} m between the wall rows, {Depth - 2 * Wall:F2} m deep. GT contact {2 * DriveModel.HalfWidth:F2} × {2 * DriveModel.HalfLength:F2} m, roof {Roof:F3} m");
        Console.WriteLine($"Ground at the door line (u 0): road {H(World(0, .4f)):F3}, inside {H(World(0, -.4f)):F3}; inside floor fall across the bay " +
                          $"{H(World(-1.2f, -3)) - H(World(1.2f, -3)):+0.000;-0.000} m over 2.4 m, along {H(World(0, -.6f)) - H(World(0, -5.6f)):+0.000;-0.000} m over 5 m");
        Console.WriteLine($"Obstacles: {Ground.Obstacles.Length} baked, front wall row replaced by {proposed.Length - Ground.Obstacles.Length + 1} pier rows");

        // Learn one visit per approach direction at 60 Hz dry by grid search, then replay it everywhere.
        var plans = new List<Plan>();
        foreach (bool reverse in new[] { false, true })
        foreach (float s in new[] { 1f, -1f })
        {
            Plan? best = null; Run bestRun = null; int tried = 0, passed = 0;
            // A nose-first entry needs the rear axle straight 2.5 m before the door (front axle
            // ahead of it), so a small grid shows the limit; backing in gets the full grid.
            foreach (float lane in reverse ? new[] { 4.3f, 4.6f, 4.9f } : new[] { 4.6f, 5.2f })
            foreach (float radius in reverse ? new[] { 3.6f, 3.9f, 4.2f } : new[] { 3.6f, 4.2f })
            foreach (float look in reverse ? new[] { 1.2f, 1.8f } : new[] { 1.8f })
            foreach (float offset in reverse ? new[] { .15f, .3f } : new[] { .3f })
            foreach (float back in reverse ? new[] { .6f, .9f } : new[] { 4.6f })
            foreach (float q in reverse ? new[] { s, -s } : new[] { -s })
            {
                var plan = new Plan(reverse, s, lane, radius, look, offset, back, q);
                var r = Visit(proposed, 60, false, plan);
                tried++;
                if (Environment.GetEnvironmentVariable("GARAGE_TRACE") != null) Console.WriteLine($"    {plan}: {(r.Pass ? "pass" : r.Why)}");
                if (!r.Pass) continue;
                passed++;
                if (bestRun == null || r.MinGap > bestRun.MinGap + 1e-4f) { bestRun = r; best = plan; }
            }
            string dir = (reverse ? "back in" : "nose in") + (s > 0 ? ", approach from −u" : ", approach from +u");
            Console.WriteLine($"{dir}: {passed} of {tried} grid manoeuvres pass at 60 Hz dry" + (best.HasValue ? $"; widest gap: {best.Value}" : ""));
            if (best.HasValue) plans.Add(best.Value);
        }

        bool failed = plans.Count == 0;
        foreach (var plan in plans)
        foreach (int hz in new[] { 30, 60, 144 })
        foreach (bool wet in new[] { false, true })
        {
            var r = Visit(proposed, hz, wet, plan);
            failed |= !r.Pass;
            Console.WriteLine($"  {plan.Approach,-16} {hz,3} Hz {(wet ? "rain" : "dry"),-4} {(r.Pass ? "PASS" : "FAIL")}  legs {r.Legs}, {r.Seconds:F1} s, max {r.MaxKph:F1} km/h, " +
                $"min gap {r.MinGap:F2} m ({r.Closest}), peak impact {r.PeakImpact:F3}, pitch {r.PeakPitch:F1}°, roll {r.PeakRoll:F1}°");
            Console.WriteLine($"        parked u {r.FinalU:+0.00;-0.00} d {r.FinalD:F2} yaw error {r.YawErr:F1}°, room driver {r.DriverRoom:F2} passenger {r.PassengerRoom:F2} m, " +
                $"roof under head {r.MinHeadClear:F2} m, under leaf {r.MinLeafClear:F2} m, door-line step left {r.StepLeft:+0.000;-0.000} right {r.StepRight:+0.000;-0.000} m, " +
                $"exit {(r.Exit ? r.ExitSide : "refused")}, chase lens {(r.CamOutside ? "outside" : r.CamInside ? "inside under the ceiling" : "in a wall or roof")} {r.CamD:+0.00;-0.00} m from the door at y {r.CamY:F2}, sight line {r.CamLeafGap:F2} m below {(r.CamOutside ? "the leaf" : "the ceiling")}" +
                (r.Pass ? "" : $"  [{r.Why}]"));
        }

        if (plans.Count > 0)
        {
            var c = Visit(Ground.Obstacles, 60, false, plans[0]);
            bool blocked = !c.Pass && c.Why.StartsWith("entry");
            failed |= !blocked;
            Console.WriteLine($"Control, unchanged obstacles: {(blocked ? "PASS" : "FAIL")}, the same visit cannot get in ({c.Why})");
            foreach (bool ceiling in new[] { false, true })
            {
                var cam = new Run();
                var car = new DriveModel();
                car.SetEnvironment(Ground.Sample);
                float yawOut = YawOf(N);
                float side = Vector2.Dot(RightOf(yawOut), T) > 0 ? 1 : -1;
                var parked = World(side * .3f, CentreStop);
                car.Reset(parked.X, parked.Y, yawOut);
                for (int i = 0; i < 120; ++i) car.Step(1 / 60f, 0, 0, 0, true, true);
                Camera(car, proposed, cam, ceiling);
                Console.WriteLine($"Chase camera, GT backed in, {(ceiling ? "with" : "without")} the garage ceiling row in Overhangs.csv: lens {cam.CamD:+0.00;-0.00} m from the door at y {cam.CamY:F2} " +
                                  $"(ceiling {Ceiling:F2}, eaves {Eaves:F2}), {(cam.CamSees ? "under the ceiling, GT in view" : "not under the ceiling")}");
                failed |= cam.CamSees != ceiling;
            }
        }
        Console.WriteLine(failed ? "FAIL" : "PASS");
        return failed ? 1 : 0;
    }
}
