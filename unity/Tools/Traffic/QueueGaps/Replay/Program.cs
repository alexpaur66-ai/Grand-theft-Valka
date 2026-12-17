using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using PragueDrive;
using PragueDrive.Signals;
using static System.MathF;

// Replays queue-only StreetTrafficQueued and the pre-change source restored from
// hooks.diff, with both tram services and the same GT and pedestrian inputs.
static class Program
{
    static string Data(string name) => Path.Combine(AppContext.BaseDirectory, name);
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(Data("Ground.bytes")));
    static readonly string Lanes = File.ReadAllText(Data("Lanes.csv"));
    static readonly string Track = File.ReadAllText(Data("Track.csv"));
    static readonly string ReturnTrack = File.ReadAllText(Data("ReturnTrack.csv"));
    static readonly Dictionary<string, (float x, float z)[]> Paths = ReadPaths();
    static readonly string[] Names = Paths.Keys.ToArray();
    const float CarHalf = 2.15f, WalkHalf = .28f;
    static readonly CultureInfo C = CultureInfo.InvariantCulture;
    static int failures;
    static readonly List<string> Table = new List<string>();

    // Lanes near Anděl and Ženské domovy (the brief's two areas).
    static readonly string[] Local = { "@Radlická", "@Radlická north junction", "@Radlická to Anděl", "@Ostrovského", "@Kováků" };

    static Dictionary<string, (float, float)[]> ReadPaths()
    {
        var d = new Dictionary<string, (float, float)[]>();
        string name = null; var pts = new List<(float, float)>();
        foreach (var line in File.ReadLines(Data("Lanes.csv")).Skip(1))
        {
            if (line.Length == 0) continue;
            if (line[0] == '@') { if (name != null) d[name] = pts.ToArray(); name = line.Split(',')[0]; pts.Clear(); continue; }
            var r = line.Split(',');
            pts.Add((float.Parse(r[0], CultureInfo.InvariantCulture), float.Parse(r[1], CultureInfo.InvariantCulture)));
        }
        d[name] = pts.ToArray();
        return d;
    }

    static void Check(bool ok, string what)
    {
        Console.WriteLine((ok ? "pass  " : "FAIL  ") + what);
        if (!ok) ++failures;
    }

    // ---- One adapter so both fleets run through identical code. ----
    abstract class Fleet
    {
        public abstract DriveObstacle[] Boxes { get; }
        public abstract float Speed(int i);
        public abstract float Station(int i);
        public abstract float Travel(int i);
        public abstract void Step(DriveModel car, float dt, DriveObstacle walker);
        public abstract void Signals(SignalController c, JunctionOccupancy o, int slot);
        public abstract SightLine Occluders { get; }
        public abstract DriveObstacle PassengerCoach { set; }
    }
    sealed class Before : Fleet
    {
        readonly StreetTrafficBaseline t;
        public Before(DriveObstacle[] tram, string lanes = null)
        { t = new StreetTrafficBaseline(lanes ?? Lanes, Ground, tram); }
        public override DriveObstacle[] Boxes => t.Boxes;
        public override float Speed(int i) => t.Speed(i);
        public override float Station(int i) => t.Station(i);
        public override float Travel(int i) => t.Travel(i);
        public override void Step(DriveModel car, float dt, DriveObstacle w) => t.Step(car, dt, w);
        public override void Signals(SignalController c, JunctionOccupancy o, int slot) => t.Signals(c, o, slot);
        public override SightLine Occluders => t.Occluders;
        public override DriveObstacle PassengerCoach { set => t.PassengerCoach = value; }
    }
    sealed class After : Fleet
    {
        readonly StreetTrafficQueued t;
        public After(DriveObstacle[] tram, string lanes = null)
        { t = new StreetTrafficQueued(lanes ?? Lanes, Ground, tram); }
        public override DriveObstacle[] Boxes => t.Boxes;
        public override float Speed(int i) => t.Speed(i);
        public override float Station(int i) => t.Station(i);
        public override float Travel(int i) => t.Travel(i);
        public override void Step(DriveModel car, float dt, DriveObstacle w) => t.Step(car, dt, w);
        public override void Signals(SignalController c, JunctionOccupancy o, int slot) => t.Signals(c, o, slot);
        public override SightLine Occluders => t.Occluders;
        public override DriveObstacle PassengerCoach { set => t.PassengerCoach = value; }
    }

    sealed class World
    {
        public readonly DriveModel Car = new DriveModel();
        public readonly StreetTramQueue Tram = new StreetTramQueue(Track);
        public readonly StreetTramQueue ReturnTram = new StreetTramQueue(ReturnTrack, returnService: true);
        public readonly DriveObstacle[] TramBoxes;
        public readonly Fleet Fleet;
        public readonly SignalPlan Plan = AndelJunction.Plan();
        public readonly SignalController Ctl;
        public readonly JunctionOccupancy Box;
        public int Conflicts;
        public World(bool queued)
        {
            TramBoxes = new DriveObstacle[Tram.Boxes.Length + ReturnTram.Boxes.Length];
            RefreshTrams();
            Fleet = queued ? new After(TramBoxes) : (Fleet)new Before(TramBoxes);
            Tram.Other = ReturnTram;
            ReturnTram.Other = Tram;
            Tram.RoadTraffic = ReturnTram.RoadTraffic = Fleet.Boxes;
            Tram.Occluders = ReturnTram.Occluders = Fleet.Occluders;
            Box = new JunctionOccupancy(Plan, 4);
            Ctl = new SignalController(Plan) { Clearance = Box };
            Ctl.Start(0);
            Tram.Signals(Ctl, Box, 0);
            Fleet.Signals(Ctl, Box, 1);
            Away();
        }
        public void Away() => Car.Reset(-325, -2030);

        void RefreshTrams()
        {
            Tram.Boxes.CopyTo(TramBoxes, 0);
            ReturnTram.Boxes.CopyTo(TramBoxes, Tram.Boxes.Length);
        }

        public void Tick(float dt, DriveObstacle walker = default)
        {
            // Same order as PragueGame: controller, tram, then lane cars.
            Ctl.Step(dt);
            Tram.Step(Car, dt, walker);
            ReturnTram.Step(Car, dt, walker);
            RefreshTrams();
            Fleet.PassengerCoach = Tram.Aboard ? Tram.Boxes[0]
                : ReturnTram.Aboard ? ReturnTram.Boxes[0] : default;
            Fleet.Step(Car, dt, walker);
            for (int s = 0; s < 2; ++s)
            {
                int g = Box.GroupIn(s);
                if (g < 0) continue;
                for (int j = 0; j < Plan.Groups.Length; ++j)
                    if (Plan.Conflict[g, j] && Ctl.Live(j)) ++Conflicts;
            }
        }
    }

    // Exact clearance between two oriented boxes by bisection on the margin.
    static float Clearance(in DriveObstacle a, in DriveObstacle b)
    {
        if (a.HalfWidth <= 0 || b.HalfWidth <= 0) return float.PositiveInfinity;
        if (DriveObstacle.Overlap(in a, in b, 0)) return 0;
        float lo = 0, hi = 50;
        if (!DriveObstacle.Overlap(in a, in b, hi)) return hi;
        for (int k = 0; k < 30; ++k) { float m = .5f*(lo+hi); if (DriveObstacle.Overlap(in a, in b, m)) hi = m; else lo = m; }
        return lo;
    }

    static (float x, float z, float yaw) LanePose((float x, float z)[] p, float s)
    {
        int i = Math.Max(1, Math.Min(p.Length - 2, (int)s));
        float t = s - i;
        float x = p[i].x + t*(p[i+1].x - p[i].x), z = p[i].z + t*(p[i+1].z - p[i].z);
        float dx = p[i+1].x - p[i-1].x, dz = p[i+1].z - p[i-1].z;
        return (x, z, Atan2(dx, dz) * 180 / PI);
    }

    // Kinematics sampled at the internal 120 Hz tick.
    sealed class Probe
    {
        public float LastV, LastA = 0, PeakJerk, PullJerk, PeakAccel, PeakDecel;
        public int HardStops;
        public bool Primed;
        public void Sample(float v, float dt)
        {
            if (!Primed) { LastV = v; Primed = true; return; }
            float a = (v - LastV) / dt;
            if (a < -3.1f*1.02f) ++HardStops;  // faster than the 3.1 m/s² service brake
            PeakJerk = Max(PeakJerk, Abs(a - LastA) / dt);
            if (a >= 0 && LastA >= 0) PullJerk = Max(PullJerk, Abs(a - LastA) / dt);
            if (a > 0) PeakAccel = Max(PeakAccel, a); else PeakDecel = Max(PeakDecel, -a);
            LastA = a; LastV = v;
        }
    }

    // ---------------- Scenario 1: the GT stops in the lane ahead ----------------
    struct BlockResult { public float Gap, Delay, PullJerk, To5, Travel10; public int HardStops; public bool Ok; }

    static BlockResult GtBlock(bool queued, string lane, float rate, float stand = 6)
    {
        var w = new World(queued);
        int i = Array.IndexOf(Names, lane);
        var path = Paths[lane];
        float dt = 1f / rate;
        // Wait until the car is onstage and has room for a 40 m approach.
        for (int f = 0; f < rate * 120; ++f)
        {
            w.Tick(dt);
            var b = w.Fleet.Boxes[i];
            if (b.HalfWidth > 0 && w.Fleet.Station(i) > 3 && w.Fleet.Station(i) + 60 < path.Length && w.Fleet.Speed(i) > 2) break;
        }
        var r = new BlockResult();
        if (w.Fleet.Boxes[i].HalfWidth == 0) return r;
        float sb = w.Fleet.Station(i) + 40;
        var pose = LanePose(path, sb);
        w.Car.Reset(pose.x, pose.z, pose.yaw);
        var gt = new DriveObstacle(w.Car.X, w.Car.Z, DriveModel.HalfWidth, DriveModel.HalfLength, w.Car.Yaw);
        var probe = new Probe();
        probe.Sample(w.Fleet.Speed(i), dt);
        float still = 0, minGap = float.MaxValue;
        for (int f = 0; f < rate * 60 && still < stand; ++f)
        {
            w.Tick(dt);
            probe.Sample(w.Fleet.Speed(i), dt);
            minGap = Min(minGap, Clearance(w.Fleet.Boxes[i], gt));
            still = w.Fleet.Speed(i) <= .001f ? still + dt : 0;
        }
        r.Gap = Clearance(w.Fleet.Boxes[i], gt);
        r.Ok = still >= stand && minGap > 0 && Abs(r.Gap - minGap) < 1e-3f;
        // Release: the GT drives off (teleported far away, as on recovery).
        w.Away();
        float t = 0, start = w.Fleet.Travel(i);
        r.Delay = -1; r.To5 = -1;
        var pull = new Probe();
        pull.Sample(w.Fleet.Speed(i), dt);
        for (int f = 0; f < rate * 10; ++f)
        {
            w.Tick(dt);
            t += dt;
            float v = w.Fleet.Speed(i);
            if (r.Delay < 0 && v > .01f) r.Delay = t - dt;
            if (r.To5 < 0 && v >= 5) r.To5 = t;
            if (t < 4) pull.Sample(v, dt);
        }
        r.PullJerk = rate >= 120 ? pull.PullJerk : float.NaN;
        r.HardStops = probe.HardStops;
        r.Travel10 = w.Fleet.Travel(i) - start;
        return r;
    }

    // ---------------- Scenario 2: a walker crosses in front ----------------
    struct WalkResult { public float MinGap, Delay, PullJerk; public int HardStops, Contacts, WalkedInto; }

    static WalkResult WalkerCross(bool queued, string lane, int seed)
    {
        var w = new World(queued);
        int i = Array.IndexOf(Names, lane);
        var path = Paths[lane];
        const float dt = 1f / 120;
        for (int f = 0; f < 120 * 120; ++f)
        {
            w.Tick(dt);
            if (w.Fleet.Boxes[i].HalfWidth > 0 && w.Fleet.Station(i) > 3 && w.Fleet.Station(i) + 60 < path.Length && w.Fleet.Speed(i) > 2) break;
        }
        var r = new WalkResult { MinGap = float.MaxValue, Delay = -1 };
        // Step off the kerb 4 m right of the lane, 18 + seed m ahead, cross at
        // 1.4 m/s, pause 3 s mid-lane (phone, dropped glove), continue 4 m left.
        float sb = w.Fleet.Station(i) + 18 + seed;
        var p = LanePose(path, sb);
        float rad = p.yaw * PI / 180, rx = Cos(rad), rz = -Sin(rad);
        float off = 4, t = 0, left = -1;
        var pull = new Probe();
        float lastV = w.Fleet.Speed(i);
        for (int f = 0; f < 120 * 30; ++f)
        {
            t += dt;
            if (off > 0 || t > 3 + 4/1.4f) off -= 1.4f * dt;
            DriveObstacle walker = off > -4 ? new DriveObstacle(p.x + rx*off, p.z + rz*off, WalkHalf, WalkHalf, 0) : default;
            if (off <= -4 && left < 0) left = t;
            float s0 = w.Fleet.Station(i);
            w.Tick(dt, walker);
            bool advanced = w.Fleet.Station(i) > s0;
            float v = w.Fleet.Speed(i);
            if (v < lastV - 3.1f*1.02f*dt) ++r.HardStops;
            if (walker.HalfWidth > 0)
            {
                float g = Clearance(w.Fleet.Boxes[i], walker);
                if (advanced) r.MinGap = Min(r.MinGap, g);  // only while the car is moving
                if (g <= 0 && advanced) ++r.Contacts;  // the car moved into the walker
                if (g <= 0 && !advanced) ++r.WalkedInto;  // scripted walker ignores cars
            }
            if (lastV <= .01f && v > .01f && r.Delay < 0 && t > 3) r.Delay = t - dt;
            if (t > 3 && t < 3 + 4/1.4f + 4) pull.Sample(v, dt);
            lastV = v;
        }
        r.PullJerk = pull.PullJerk;
        return r;
    }

    // ---------------- Scenario 3: signal cycles on the Anděl approach ----------------
    struct SignalResult { public int Stops, Conflicts, HardStops; public float MeanDelay, MinDelay, MaxDelay, PeakJerk, Travel; }

    static SignalResult Signals(bool queued, float seconds)
    {
        var w = new World(queued);
        int i = Array.IndexOf(Names, "@Radlická north junction");
        int south = w.Plan.Index("RadlickaSouthbound");
        const float dt = 1f / 120;
        var r = new SignalResult { MinDelay = float.MaxValue };
        bool wasGreen = w.Ctl.Vehicle(south) == Aspect.Green, waiting = false;
        float greenAt = 0, t = 0, total = 0, lastV = w.Fleet.Speed(i), lastA = 0;
        int n = 0;
        for (int f = 0; f < seconds * 120; ++f)
        {
            w.Tick(dt);
            t += dt;
            bool green = w.Ctl.Vehicle(south) == Aspect.Green;
            float v = w.Fleet.Speed(i);
            bool onstage = w.Fleet.Boxes[i].HalfWidth > 0;
            if (green && !wasGreen) { greenAt = t; waiting = onstage && lastV <= .01f; if (waiting) ++r.Stops; }
            if (waiting && v > .01f)
            {
                float d = t - greenAt;  // 0 = moved on the tick the lamp changed
                total += d; ++n; r.MinDelay = Min(r.MinDelay, d); r.MaxDelay = Max(r.MaxDelay, d);
                waiting = false;
            }
            if (onstage)
            {
                float a = (v - lastV) / dt;
                if (a < -3.1f*1.02f) ++r.HardStops;
                if (lastV <= .01f || v <= 3) r.PeakJerk = Max(r.PeakJerk, Abs(a - lastA) / dt);
                lastA = a;
            }
            else lastA = 0;
            lastV = v;
            wasGreen = green;
        }
        r.MeanDelay = n > 0 ? total / n : float.NaN;
        if (n == 0) r.MinDelay = float.NaN;
        r.Conflicts = w.Conflicts;
        r.Travel = w.Fleet.Travel(i);
        return r;
    }

    // ---------------- Scenario 4: the whole fleet over ten minutes ----------------
    struct FleetResult
    {
        public float Travel, PeakJerk, MinTram, MinReturn, Snap, ReturnPeakSpeed;
        public int Restarts, HardStops, CarHits, TramHits, ReturnHits;
        public long Bytes;
    }

    static FleetResult Whole(bool queued, float seconds, float rate)
    {
        var w = new World(queued);
        int n = Names.Length;
        float dt = 1f / rate;
        var r = new FleetResult { MinTram = float.MaxValue, MinReturn = float.MaxValue };
        var lastV = new float[n]; var lastA = new float[n];
        float t = 0;
        for (int i = 0; i < n; ++i) lastV[i] = w.Fleet.Speed(i);
        long bytes0 = 0;
        for (int f = 0; f < seconds * rate; ++f)
        {
            if (f == (int)(60 * rate)) bytes0 = GC.GetAllocatedBytesForCurrentThread();
            if (f == (int)(60 * rate) + 600) r.Bytes = GC.GetAllocatedBytesForCurrentThread() - bytes0;
            w.Tick(dt);
            r.ReturnPeakSpeed = Max(r.ReturnPeakSpeed, w.ReturnTram.Speed);
            t += dt;
            var boxes = w.Fleet.Boxes;
            for (int i = 0; i < n; ++i)
            {
                float v = w.Fleet.Speed(i);
                if (boxes[i].HalfWidth == 0) { lastV[i] = 0; lastA[i] = 0; continue; }
                float a = (v - lastV[i]) / dt;
                if (a < -3.1f*1.02f)
                {
                    ++r.HardStops;
                    r.Snap = Max(r.Snap, lastV[i] - v);
                }
                if (rate >= 120) r.PeakJerk = Max(r.PeakJerk, Abs(a - lastA[i]) / dt);
                if (lastV[i] <= .01f && v > .01f) ++r.Restarts;
                lastV[i] = v; lastA[i] = a;
                for (int j = 0; j < w.TramBoxes.Length; ++j)
                {
                    float g = Clearance(boxes[i], w.TramBoxes[j]);
                    if (j < w.Tram.Boxes.Length)
                    {
                        r.MinTram = Min(r.MinTram, g);
                        if (g <= 0) ++r.TramHits;
                    }
                    else
                    {
                        r.MinReturn = Min(r.MinReturn, g);
                        if (g <= 0) ++r.ReturnHits;
                    }
                }
                for (int j = 0; j < i; ++j) if (DriveObstacle.Overlap(boxes[i], boxes[j], 0)) ++r.CarHits;
            }
        }
        for (int i = 0; i < n; ++i) r.Travel += w.Fleet.Travel(i);
        return r;
    }

    // ---------------- Scenario 5: shared release (two lanes, one blocker) ----------------
    // No two lanes near Anděl or Ženské domovy come within 12 m, so one
    // blocker cannot hold two cars there. Křížová is the only pair (4.5 m
    // apart): a GT stopped on the centre line holds both; release shows
    // whether they restart in step.
    static (float spread, float da, float db, bool ok) SharedRelease(bool queued)
    {
        var w = new World(queued);
        int a = Array.IndexOf(Names, "@Křížová downhill"), b = Array.IndexOf(Names, "@Křížová uphill");
        const float dt = 1f / 120;
        // Run until both cars are onstage and moving towards each other.
        for (int f = 0; f < 120 * 300; ++f)
        {
            w.Tick(dt);
            if (w.Fleet.Boxes[a].HalfWidth > 0 && w.Fleet.Boxes[b].HalfWidth > 0 && w.Fleet.Speed(a) > 2 && w.Fleet.Speed(b) > 2)
            {
                var ba = w.Fleet.Boxes[a]; var bb = w.Fleet.Boxes[b];
                float dx = ba.X - bb.X, dz = ba.Z - bb.Z;
                if (dx*dx + dz*dz < 60*60 && dx*dx + dz*dz > 30*30) break;
            }
        }
        if (w.Fleet.Boxes[a].HalfWidth == 0 || w.Fleet.Boxes[b].HalfWidth == 0) return (float.NaN, -1, -1, false);
        var A = w.Fleet.Boxes[a]; var B = w.Fleet.Boxes[b];
        // The GT stops on the centre line (the free-drive line) midway between
        // the two cars. Its padded box reaches both lanes, 4.5 m apart.
        float yaw = Atan2(A.X - B.X, A.Z - B.Z) * 180 / PI;
        w.Car.Reset(.5f*(A.X+B.X), .5f*(A.Z+B.Z), yaw);
        float still = 0;
        for (int f = 0; f < 120 * 30 && still < 3; ++f)
        {
            w.Tick(dt);
            still = w.Fleet.Speed(a) <= .001f && w.Fleet.Speed(b) <= .001f ? still + dt : 0;
        }
        if (still < 3) return (float.NaN, -1, -1, false);
        float t = 0, ra = -1, rb = -1;
        w.Away();
        for (int f = 0; f < 120 * 6; ++f)
        {
            w.Tick(dt);
            t += dt;
            if (ra < 0 && w.Fleet.Speed(a) > .01f) ra = t;
            if (rb < 0 && w.Fleet.Speed(b) > .01f) rb = t;
        }
        return (Abs(ra - rb), ra, rb, ra > 0 && rb > 0);
    }

    // ---------------- Scenario 6: GT reverses towards a waiting car ----------------
    static (float minGap, bool moved) Reverse(bool queued, string lane)
    {
        var w = new World(queued);
        int i = Array.IndexOf(Names, lane);
        var path = Paths[lane];
        const float dt = 1f / 120;
        for (int f = 0; f < 120 * 120; ++f)
        {
            w.Tick(dt);
            if (w.Fleet.Boxes[i].HalfWidth > 0 && w.Fleet.Station(i) > 3 && w.Fleet.Station(i) + 60 < path.Length && w.Fleet.Speed(i) > 2) break;
        }
        float sb = w.Fleet.Station(i) + 30;
        var p = LanePose(path, sb);
        w.Car.Reset(p.x, p.z, p.yaw);
        for (int f = 0; f < 120 * 15; ++f) w.Tick(dt);
        float s0 = w.Fleet.Station(i), min = float.MaxValue;
        // Back towards the car at 1 m/s until 0.3 m remains, hold, then pull away.
        float s = sb;
        for (int f = 0; f < 120 * 20; ++f)
        {
            var gtBox = new DriveObstacle(w.Car.X, w.Car.Z, DriveModel.HalfWidth, DriveModel.HalfLength, w.Car.Yaw);
            float g = Clearance(w.Fleet.Boxes[i], gtBox);
            min = Min(min, g);
            if (f < 120 * 12 && g > .3f) { s -= dt; var q = LanePose(path, s); w.Car.Reset(q.x, q.z, q.yaw); }
            w.Tick(dt);
        }
        return (min, w.Fleet.Station(i) > s0 + .01f);
    }

    // ---------------- Scenario 7: GT stalled inside the Anděl junction ----------------
    static (int conflicts, float minGap, bool resumed, int hard) BlockedJunction(bool queued)
    {
        var w = new World(queued);
        int i = Array.IndexOf(Names, "@Radlická north junction");
        var path = Paths["@Radlická north junction"];
        const float dt = 1f / 120;
        // Park the GT across the southbound exit, just beyond the stop line area.
        var line = SignalPath.Station(Flat(path), AndelJunction.Heads.Single(h => h.Id == "RadlickaSouthbound").X,
            AndelJunction.Heads.Single(h => h.Id == "RadlickaSouthbound").Z, out _);
        var p = LanePose(path, line + 10);
        w.Car.Reset(p.x, p.z, p.yaw + 90);
        var gtBox = new DriveObstacle(w.Car.X, w.Car.Z, DriveModel.HalfWidth, DriveModel.HalfLength, w.Car.Yaw);
        float min = float.MaxValue, lastV = w.Fleet.Speed(i);
        int hard = 0;
        for (int f = 0; f < 120 * 90; ++f)
        {
            w.Tick(dt);
            min = Min(min, Clearance(w.Fleet.Boxes[i], gtBox));
            float v = w.Fleet.Speed(i);
            if (w.Fleet.Boxes[i].HalfWidth > 0 && v < lastV - 3.1f*1.02f*dt) ++hard;
            lastV = v;
        }
        float before = w.Fleet.Travel(i);
        w.Away();
        for (int f = 0; f < 120 * 90; ++f) w.Tick(dt);
        return (w.Conflicts, min, w.Fleet.Travel(i) > before + 20, hard);
    }

    static float[] Flat((float x, float z)[] p)
    {
        var a = new float[p.Length * 2];
        for (int k = 0; k < p.Length; ++k) { a[2*k] = p[k].x; a[2*k+1] = p[k].z; }
        return a;
    }

    // ---------------- Scenario 8: pause ----------------
    static bool Pause(bool queued)
    {
        var w = new World(queued);
        for (int f = 0; f < 60 * 20; ++f) w.Tick(1f/60);
        var snap = (DriveObstacle[])w.Fleet.Boxes.Clone();
        var speeds = Enumerable.Range(0, Names.Length).Select(w.Fleet.Speed).ToArray();
        for (int f = 0; f < 300; ++f) { w.Fleet.Step(w.Car, 0, default); w.Fleet.Step(w.Car, float.NaN, default); }
        for (int k = 0; k < snap.Length; ++k)
            if (snap[k].X != w.Fleet.Boxes[k].X || snap[k].Z != w.Fleet.Boxes[k].Z || speeds[k] != w.Fleet.Speed(k)) return false;
        return true;
    }

    static (float creep, float restart, bool stopped) InterruptedRelease(bool queued)
    {
        var world = new World(queued);
        const float dt = 1f / 120;
        const string lane = "@Radlická";
        int index = Array.IndexOf(Names, lane);
        var blocker = LanePose(Paths[lane], world.Fleet.Station(index) + 40);
        void Block() => world.Car.Reset(blocker.x, blocker.z, blocker.yaw);
        Block();
        for (int i = 0; i < 120 * 14; ++i) world.Tick(dt);
        bool stopped = world.Fleet.Speed(index) == 0;
        float initial = world.Fleet.Travel(index);
        // The accumulated clear time exceeds every possible seeded delay,
        // but no opening is held for even the shortest complete reaction.
        for (int pulse = 0; pulse < 10; ++pulse)
        {
            world.Away();
            for (int i = 0; i < 24; ++i) world.Tick(dt);
            Block();
            for (int i = 0; i < 6; ++i) world.Tick(dt);
        }
        float creep = world.Fleet.Travel(index) - initial;
        world.Away();
        for (int i = 0; i < 240; ++i)
        {
            world.Tick(dt);
            if (world.Fleet.Speed(index) > .01f) return (creep, i * dt, stopped);
        }
        return (creep, -1, stopped);
    }

    static (float gap, bool stopped, bool cleared, int contacts) ReturnCoachCrossing(bool queued)
    {
        // The real road lanes stay far from this service. Exercise its three
        // body sections in the return slots using a perpendicular fixture
        // at its actual departure pose, without adding a district lane.
        var coach = new StreetTramQueue(ReturnTrack, returnService: true);
        var frame = coach.Frame;
        int sections = coach.Boxes.Length;
        var trams = new DriveObstacle[sections * 2];
        coach.Boxes.CopyTo(trams, sections);
        var samples = Enumerable.Range(-45, 100).Select(s => string.Format(
            C, "{0:R},{1:R},8.5,0,0", frame.WorldX(s, 0), frame.WorldZ(s, 0)));
        string lane = "x,z,limit,signal,crossing\n@return tram crossing fixture,0,0\n" + string.Join("\n", samples);
        Fleet fleet = queued ? new After(trams, lane) : (Fleet)new Before(trams, lane);
        coach.RoadTraffic = fleet.Boxes;
        coach.Occluders = fleet.Occluders;
        var gt = new DriveModel();
        gt.Reset(-325, -2030);
        const float dt = 1f / 120;
        float gap = float.MaxValue;
        int contacts = 0;
        void Tick(bool depart)
        {
            if (depart) coach.Step(gt, dt);
            coach.Boxes.CopyTo(trams, sections);
            fleet.Step(gt, dt, default);
            foreach (var part in coach.Boxes)
            {
                float clearance = Clearance(fleet.Boxes[0], part);
                gap = Min(gap, clearance);
                if (clearance <= 0) ++contacts;
            }
        }
        for (int tick = 0; tick < 120 * 10; ++tick) Tick(false);
        bool stopped = fleet.Speed(0) == 0 && fleet.Station(0) < 45;
        for (int tick = 0; tick < 120 * 30 && fleet.Station(0) < 65; ++tick) Tick(true);
        return (gap, stopped, fleet.Station(0) >= 65, contacts);
    }

    static string F(float v, string fmt = "0.00") => float.IsNaN(v) ? "n/a" : v.ToString(fmt, C);

    static int Main(string[] args)
    {
        bool quick = args.Contains("--quick");
        Console.WriteLine($"Lanes: {Names.Length}. Local lanes: {string.Join(", ", Local)}");

        // 1. GT stopped in the lane, then drives off. 120 Hz for jerk; 30/60/144 for rate checks.
        Console.WriteLine("\n# GT stops ahead, then leaves (120 Hz)");
        Console.WriteLine("lane | standstill gap m before/after | restart delay s before/after | pull-away jerk m/s³ before/after | 0→5 m/s s before/after | metres in 10 s before/after");
        var delays = new List<float>(); float minAfterGap = float.MaxValue, minBeforeGap = float.MaxValue;
        foreach (var lane in Local)
        {
            var b = GtBlock(false, lane, 120); var a = GtBlock(true, lane, 120);
            Console.WriteLine($"{lane} | {F(b.Gap)} / {F(a.Gap)} | {F(b.Delay)} / {F(a.Delay)} | {F(b.PullJerk,"0")} / {F(a.PullJerk,"0.0")} | {F(b.To5)} / {F(a.To5)} | {F(b.Travel10,"0.0")} / {F(a.Travel10,"0.0")}");
            Table.Add(string.Join(",", "gt_block", lane.TrimStart('@'), F(b.Gap,"0.000"), F(a.Gap,"0.000"), F(b.Delay,"0.000"), F(a.Delay,"0.000"), F(b.PullJerk,"0.0"), F(a.PullJerk,"0.0"), F(b.Travel10,"0.0"), F(a.Travel10,"0.0")));
            Check(b.Ok && a.Ok, $"{lane}: both fleets come to rest behind the GT");
            Check(a.Gap >= b.Gap - .001f, $"{lane}: standstill gap never smaller after ({F(b.Gap)} → {F(a.Gap)} m)");
            Check(a.HardStops <= b.HardStops, $"{lane}: no extra hard stops behind the GT ({b.HardStops} → {a.HardStops})");
            Check(a.PullJerk <= 4.5f * 1.01f, $"{lane}: pull-away jerk ≤ 4.5 m/s³ after ({F(a.PullJerk,"0.0")})");
            Check(a.Delay >= .44f && a.Delay <= 1.06f, $"{lane}: seeded reaction 0.45–1.05 s after ({F(a.Delay)})");
            delays.Add(a.Delay); minAfterGap = Min(minAfterGap, a.Gap); minBeforeGap = Min(minBeforeGap, b.Gap);
        }
        Check(delays.Distinct().Count() == delays.Count, "Five local lanes get five different reaction times");

        Console.WriteLine("\n# Frame rate (Radlická, GT block)");
        var ref120 = GtBlock(true, "@Radlická", 120);
        foreach (float hz in new[] { 12f, 30f, 60f, 144f })
        {
            var b = GtBlock(false, "@Radlická", hz); var a = GtBlock(true, "@Radlická", hz);
            Console.WriteLine($"{hz} Hz | gap {F(b.Gap,"0.000")} / {F(a.Gap,"0.000")} | delay {F(b.Delay,"0.000")} / {F(a.Delay,"0.000")}");
            Table.Add(string.Join(",", "rate_" + hz.ToString(C), "Radlická", F(b.Gap,"0.000"), F(a.Gap,"0.000"), F(b.Delay,"0.000"), F(a.Delay,"0.000"), "", "", F(b.Travel10,"0.0"), F(a.Travel10,"0.0")));
            Check(Abs(a.Gap - ref120.Gap) < .05f, $"{hz} Hz: after gap within 5 cm of 120 Hz ({F(a.Gap,"0.000")} vs {F(ref120.Gap,"0.000")})");
            Check(Abs(a.Delay - ref120.Delay) <= 1f/hz + 1f/120 + 1e-4f, $"{hz} Hz: after reaction within one frame of 120 Hz");
        }

        // 2. Walker crossing.
        Console.WriteLine("\n# Walker steps out, pauses 3 s in the lane, walks on");
        int seeds = quick ? 2 : 6;
        foreach (var lane in Local)
        {
            float bMin = float.MaxValue, aMin = float.MaxValue, bJ = 0, aJ = 0;
            int bHard = 0, aHard = 0, bHit = 0, aHit = 0, bStanding = 0, aStanding = 0;
            for (int s = 0; s < seeds; ++s)
            {
                var b = WalkerCross(false, lane, s * 3); var a = WalkerCross(true, lane, s * 3);
                bMin = Min(bMin, b.MinGap); aMin = Min(aMin, a.MinGap); bJ = Max(bJ, b.PullJerk); aJ = Max(aJ, a.PullJerk);
                bHard += b.HardStops; aHard += a.HardStops; bHit += b.Contacts; aHit += a.Contacts;
                bStanding += b.WalkedInto; aStanding += a.WalkedInto;
            }
            Console.WriteLine($"{lane} | min walker gap while moving {F(bMin)} / {F(aMin)} m | hard stops {bHard} / {aHard} | " +
                $"pull-away jerk {F(bJ,"0")} / {F(aJ,"0.0")} | scripted overlap ticks with a standing car {bStanding} / {aStanding}");
            Table.Add(string.Join(",", "walker", lane.TrimStart('@'), F(bMin,"0.000"), F(aMin,"0.000"), "", "", F(bJ,"0.0"), F(aJ,"0.0"), bHard.ToString(C), aHard.ToString(C)));
            Check(aHit == 0 && bHit == 0, $"{lane}: no moving car contacts a walker");
            Check(aMin >= bMin - .02f, $"{lane}: walker clearance not reduced (≥ before − 2 cm)");
            Check(aHard <= bHard, $"{lane}: no extra hard stops after");
        }

        // 3. Signals.
        Console.WriteLine("\n# Anděl southbound approach, signal cycling");
        float sec = quick ? 300 : 900;
        var sb = Signals(false, sec); var sa = Signals(true, sec);
        Console.WriteLine($"stops at red {sb.Stops} / {sa.Stops} | green→move s mean {F(sb.MeanDelay)} / {F(sa.MeanDelay)} (min {F(sb.MinDelay)} / {F(sa.MinDelay)}, max {F(sb.MaxDelay)} / {F(sa.MaxDelay)}) | low-speed jerk {F(sb.PeakJerk,"0")} / {F(sa.PeakJerk,"0.0")} | conflicts {sb.Conflicts} / {sa.Conflicts} | travel m {F(sb.Travel,"0")} / {F(sa.Travel,"0")}");
        Table.Add(string.Join(",", "signal", "Radlická north junction", sb.Stops.ToString(C), sa.Stops.ToString(C), F(sb.MeanDelay,"0.000"), F(sa.MeanDelay,"0.000"), F(sb.PeakJerk,"0.0"), F(sa.PeakJerk,"0.0"), F(sb.Travel,"0.0"), F(sa.Travel,"0.0")));
        Check(sb.Conflicts == 0 && sa.Conflicts == 0, "No conflicting group live while a vehicle is in the junction");
        Check(sa.HardStops <= sb.HardStops, "No extra hard stops at the signal");
        Check(sb.Stops > 0 && sa.Stops > 0, "Both fleets stop at red and are released by green");
        Check(sa.MinDelay >= .44f, "Green no longer moves the car on the same tick");

        // 4. Fleet.
        Console.WriteLine("\n# Whole fleet, 600 s");
        float fsec = quick ? 200 : 600;
        var fb = Whole(false, fsec, 120); var fa = Whole(true, fsec, 120);
        Console.WriteLine($"travel m {F(fb.Travel,"0")} / {F(fa.Travel,"0")} ({F(100*(fa.Travel/fb.Travel-1),"0.0")} %) | restarts {fb.Restarts} / {fa.Restarts} | peak jerk {F(fb.PeakJerk,"0")} / {F(fa.PeakJerk,"0")} | stops harder than 3.1 m/s² {fb.HardStops} / {fa.HardStops}, largest one-tick drop {F(fb.Snap)} / {F(fa.Snap)} m/s | outbound tram gap {F(fb.MinTram)} / {F(fa.MinTram)} m | return tram gap {F(fb.MinReturn)} / {F(fa.MinReturn)} m | steady bytes {fb.Bytes} / {fa.Bytes}");
        Table.Add(string.Join(",", "fleet", "all", F(fb.MinTram,"0.000"), F(fa.MinTram,"0.000"), fb.Restarts.ToString(C), fa.Restarts.ToString(C), F(fb.PeakJerk,"0.0"), F(fa.PeakJerk,"0.0"), F(fb.Travel,"0.0"), F(fa.Travel,"0.0")));
        Table.Add(string.Join(",", "return_tram", "all", F(fb.MinReturn,"0.000"), F(fa.MinReturn,"0.000"),
                              fb.ReturnHits.ToString(C), fa.ReturnHits.ToString(C), "", "", "", ""));
        Check(fa.CarHits == 0 && fa.TramHits == 0 && fa.ReturnHits == 0 &&
              fb.CarHits == 0 && fb.TramHits == 0 && fb.ReturnHits == 0, "No car-car or car-tram overlap");
        Check(fa.MinTram >= fb.MinTram - .02f, "Tram clearance not reduced");
        Check(fa.ReturnPeakSpeed > 1 && fa.MinReturn > .4f,
              "The return tram runs and clears the lane cars");
        Check(fa.HardStops <= fb.HardStops, "No extra hard stops in the fleet");
        Check(fa.Snap <= .2f && fa.Snap <= fb.Snap, $"Arrival snap at lane ends ≤ 0.2 m/s after ({F(fb.Snap)} → {F(fa.Snap)})");
        Check(fa.Bytes == 0, $"Zero steady allocations after ({fa.Bytes} B over 600 steps)");
        Check(fa.Travel >= .97f * fb.Travel, "Fleet throughput within 3 % of before");
        var railBefore = ReturnCoachCrossing(false);
        var railAfter = ReturnCoachCrossing(true);
        Console.WriteLine($"\n# Return tram crossing fixture: minimum gap {F(railBefore.gap,"0.000")} / {F(railAfter.gap,"0.000")} m");
        Table.Add(string.Join(",", "return_crossing", "fixture", F(railBefore.gap,"0.000"), F(railAfter.gap,"0.000"),
                              railBefore.contacts.ToString(C), railAfter.contacts.ToString(C), "", "", "", ""));
        Check(railBefore.stopped && railAfter.stopped && railBefore.cleared && railAfter.cleared &&
              railBefore.contacts == 0 && railAfter.contacts == 0 && railAfter.gap >= railBefore.gap - .02f,
              "Both fleets hold for the return coach and cross after its tail clears");

        // 5. Shared release on Křížová.
        Console.WriteLine("\n# The GT stops between both Křížová cars, then leaves");
        var xb = SharedRelease(false); var xa = SharedRelease(true);
        Console.WriteLine($"restart spread s {F(xb.spread,"0.000")} / {F(xa.spread,"0.000")} (down {F(xb.da,"0.000")}/{F(xa.da,"0.000")}, up {F(xb.db,"0.000")}/{F(xa.db,"0.000")})");
        Table.Add(string.Join(",", "shared_release", "Křížová pair", F(xb.da,"0.000"), F(xa.da,"0.000"), F(xb.db,"0.000"), F(xa.db,"0.000"), F(xb.spread,"0.000"), F(xa.spread,"0.000"), "", ""));
        Check(xb.ok && xa.ok, "Both Křížová cars stop for the GT and restart");
        Check(xa.spread >= .1f, $"After, the pair no longer restarts in step (spread {F(xa.spread,"0.000")} s)");

        // 6. Reversal.
        Console.WriteLine("\n# GT reverses towards a waiting car");
        foreach (var lane in new[] { "@Radlická", "@Ostrovského" })
        {
            var b = Reverse(false, lane); var a = Reverse(true, lane);
            Console.WriteLine($"{lane} | min gap {F(b.minGap)} / {F(a.minGap)} | car crept forward {b.moved} / {a.moved}");
            Check(!a.moved && a.minGap > 0, $"{lane}: waiting car holds while the GT backs up");
        }

        // 7. Blocked junction.
        Console.WriteLine("\n# GT stalled across the Anděl southbound exit for 90 s");
        var jb = BlockedJunction(false); var ja = BlockedJunction(true);
        Console.WriteLine($"conflicts {jb.conflicts} / {ja.conflicts} | min gap {F(jb.minGap)} / {F(ja.minGap)} | resumed {jb.resumed} / {ja.resumed} | hard stops {jb.hard} / {ja.hard}");
        Check(ja.conflicts == 0 && ja.minGap > 0 && ja.resumed, "Blocked junction: no conflict, no contact, resumes after the GT leaves");
        Check(ja.minGap >= jb.minGap - .001f, "Blocked junction: gap not reduced");

        var ib = InterruptedRelease(false); var ia = InterruptedRelease(true);
        Console.WriteLine($"\n# Reblocked gap: creep {F(ib.creep,"0.000")} / {F(ia.creep,"0.000")} m; final restart {F(ib.restart)} / {F(ia.restart)} s");
        Table.Add(string.Join(",", "reblocked_gap", "Radlická", F(ib.creep,"0.000"), F(ia.creep,"0.000"),
                              F(ib.restart,"0.000"), F(ia.restart,"0.000"), "", "", "", ""));
        Check(ib.stopped && ia.stopped && ib.creep > .01f && Abs(ia.creep) < 1e-4f,
              "Repeated short openings cannot inch a stopped car forward");
        Check(ia.restart >= .44f && ia.restart <= 1.07f, "A sustained opening gets a fresh, bounded reaction");

        Check(Pause(false) && Pause(true), "Zero and invalid time steps leave every car unchanged");

        File.WriteAllLines(Path.Combine(AppContext.BaseDirectory, "results.csv"),
            new[] { "scenario,lane,before_a,after_a,before_b,after_b,before_jerk,after_jerk,before_c,after_c" }.Concat(Table));
        Console.WriteLine(failures == 0 ? "\nAll checks passed." : $"\n{failures} check(s) failed.");
        return failures == 0 ? 0 : 1;
    }
}
