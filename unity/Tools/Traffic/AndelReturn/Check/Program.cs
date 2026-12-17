// Offline checks for the Na Bělidle return lane (tasks 476–478). Compiles the
// production traffic, tram and drive model sources from a scratch repo given
// as -p:Repo=... and reads its rebaked Ground.bytes and Lanes.csv.
//   dotnet run -c Release -p:Repo=SCRATCH -- SCRATCH ORIGINAL_LANES_CSV
using System;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using PragueDrive;
using static System.MathF;

static class Program
{
    static DistrictGround ground;
    static string lanes, original, rail;
    static int failures;
    const float Far = 1e9f;

    static void Check(bool ok, string message)
    {
        Console.WriteLine((ok ? "PASS  " : "FAIL  ") + message);
        if (!ok) ++failures;
    }

    static string F(float v) => v.ToString("0.###", CultureInfo.InvariantCulture);

    static bool Hit(in DriveObstacle a, in DriveObstacle b)
    {
        if (a.HalfWidth <= 0 || b.HalfWidth <= 0) return false;
        float x = a.X-b.X, z = a.Z-b.Z;
        float c = Abs(a.S*b.S + a.C*b.C), s = Abs(a.S*b.C - a.C*b.S);
        return Abs(x*a.C - z*a.S) < a.HalfWidth + b.HalfWidth*c + b.HalfLength*s
            && Abs(x*a.S + z*a.C) < a.HalfLength + b.HalfLength*c + b.HalfWidth*s
            && Abs(x*b.C - z*b.S) < b.HalfWidth + a.HalfWidth*c + a.HalfLength*s
            && Abs(x*b.S + z*b.C) < b.HalfLength + a.HalfLength*c + a.HalfWidth*s;
    }

    // Lane points of the last lane block, from Lanes.csv.
    static float[] lx, lz;
    static void LoadLane()
    {
        var rows = lanes.Split('\n');
        int at = Array.FindLastIndex(rows, r => r.StartsWith("@"));
        var xs = new System.Collections.Generic.List<float>();
        var zs = new System.Collections.Generic.List<float>();
        for (int i = at+1; i < rows.Length; ++i)
        {
            if (rows[i].Length == 0) continue;
            var c = rows[i].Split(',');
            xs.Add(float.Parse(c[0], CultureInfo.InvariantCulture));
            zs.Add(float.Parse(c[1], CultureInfo.InvariantCulture));
        }
        lx = xs.ToArray(); lz = zs.ToArray();
    }

    static float LaneYaw(int s) => Atan2(lx[s+1]-lx[s], lz[s+1]-lz[s]) * 180 / PI;

    sealed class Track
    {
        public float maxStep, maxYawRate, nearAppear = Far, nearLeave = Far;
        public int appear, leave, backwards;
        public float firstEnd = -1;
        DriveObstacle last; float lastStation = -1; bool primed;
        // Teleport/turnaround detector, also used by the negative control.
        public void See(in DriveObstacle b, float station, float end, float t, float dt, float gx, float gz)
        {
            // The first frame is the game-load placement, not a spawn.
            if (!primed) { primed = true; last = b; lastStation = b.HalfWidth > 0 ? station : -1; return; }
            bool on = b.HalfWidth > 0, was = last.HalfWidth > 0;
            if (on && !was) { ++appear; nearAppear = Min(nearAppear, Dist(b.X, b.Z, gx, gz)); }
            if (!on && was) { ++leave; nearLeave = Min(nearLeave, Dist(last.X, last.Z, gx, gz)); }
            if (on && was)
            {
                maxStep = Max(maxStep, Dist(b.X, b.Z, last.X, last.Z));
                float dy = Atan2(b.S*last.C - b.C*last.S, b.C*last.C + b.S*last.S) * 180 / PI;
                maxYawRate = Max(maxYawRate, Abs(dy) / dt);
                if (station < lastStation - 1e-4f) ++backwards;
            }
            if (on && firstEnd < 0 && station >= end - .01f) firstEnd = t;
            last = b; lastStation = on ? station : -1;
        }
    }

    static float Dist(float ax, float az, float bx, float bz) => Sqrt((ax-bx)*(ax-bx) + (az-bz)*(az-bz));

    static (StreetTram, StreetTraffic) World(string csv)
    {
        var tram = new StreetTram(rail);
        return (tram, new StreetTraffic(csv, ground, tram.Boxes));
    }

    static void Main(string[] args)
    {
        string repo = args[0];
        string res = Path.Combine(repo, "unity/Assets/PragueDrive/Resources");
        ground = new DistrictGround(File.ReadAllBytes(Path.Combine(res, "Smichov/Ground.bytes")));
        lanes = File.ReadAllText(Path.Combine(res, "Traffic/Lanes.csv"));
        original = File.ReadAllText(args[1]);
        rail = File.ReadAllText(Path.Combine(res, "Transit/Track.csv"));
        LoadLane();
        int L = World(lanes).Item2.Count - 1, end = lx.Length - 1;
        Check(L == 11 && World(original).Item2.Count == 11, $"lane appended as index {L} after the 11 shipped lanes, {end} m");

        // 1. Shipped lanes unchanged, frame by frame, with the new lane running.
        {
            var gt = new DriveModel(); gt.Reset(-325, -2030);
            var (ta, a) = World(original); var (tb, b) = World(lanes);
            int diff = 0;
            for (int f = 0; f < 240*60; ++f)
            {
                ta.Step(gt, 1f/60); a.Step(gt, 1f/60);
                tb.Step(gt, 1f/60); b.Step(gt, 1f/60);
                for (int i = 0; i < 11; ++i)
                {
                    var p = a.Boxes[i]; var q = b.Boxes[i];
                    if (p.X != q.X || p.Z != q.Z || p.S != q.S || p.C != q.C || p.HalfWidth != q.HalfWidth
                        || a.Speed(i) != b.Speed(i) || a.Signal(i) != b.Signal(i)) ++diff;
                }
            }
            Check(diff == 0, $"11 shipped lanes identical with and without the new lane over 240 s at 60 Hz (14,400 frames), {diff} differing samples");
        }

        // 2. Free traversal at three rates, player far away (Pod Děvínem).
        float[] arrive = new float[3]; int k = 0;
        foreach (int hz in new[] { 30, 60, 144 })
        {
            var gt = new DriveModel(); gt.Reset(-325, -2030);
            var (tram, t) = World(lanes);
            var tr = new Track(); float dt = 1f/hz, vmax = 0; int laps = 0; float lastStation = 0;
            for (int f = 0; f < 400*hz; ++f)
            {
                tram.Step(gt, dt); t.Step(gt, dt);
                vmax = Max(vmax, t.Speed(L));
                if (t.Boxes[L].HalfWidth > 0 && t.Station(L) < lastStation - 100) ++laps;
                if (t.Boxes[L].HalfWidth > 0) lastStation = t.Station(L);
                tr.See(t.Boxes[L], t.Station(L), end, f*dt, dt, gt.X, gt.Z);
            }
            arrive[k++] = tr.firstEnd;
            Check(tr.firstEnd > 0 && tr.backwards == 0 && tr.maxStep <= vmax*dt + .02f && tr.maxYawRate < 90,
                $"{hz} Hz: {end} m in {F(tr.firstEnd)} s, top {F(vmax)} m/s, never backwards, largest frame step {F(tr.maxStep)} m, yaw rate ≤ {F(tr.maxYawRate)}°/s, {tr.appear} re-entries, {laps} further laps");
        }
        Check(Abs(arrive[0]-arrive[1]) < .05f && Abs(arrive[2]-arrive[1]) < .05f,
            $"arrival time at 30/60/144 Hz: {F(arrive[0])} / {F(arrive[1])} / {F(arrive[2])} s");

        // 3. Queue behind a parked player, then release.
        foreach (int s in new[] { 160, 300, 520, 700 })
        {
            var gt = new DriveModel(); gt.Reset(lx[s], lz[s], LaneYaw(s));
            var (tram, t) = World(lanes);
            var tr = new Track(); float dt = 1f/60, held = 0, minGap = Far; bool contact = false;
            for (int f = 0; f < 180*60; ++f)
            {
                tram.Step(gt, dt); t.Step(gt, dt);
                var body = new DriveObstacle(gt.X, gt.Z, DriveModel.HalfWidth, DriveModel.HalfLength, gt.Yaw);
                contact |= Hit(t.Boxes[L], body);
                if (t.Boxes[L].HalfWidth > 0) minGap = Min(minGap, s - t.Station(L));
                if (t.Boxes[L].HalfWidth > 0 && t.Speed(L) == 0 && t.Station(L) > 10) held += dt;
                tr.See(t.Boxes[L], t.Station(L), end, f*dt, dt, gt.X, gt.Z);
            }
            float stop = t.Station(L);
            gt.Reset(-325, -2030); t.MakeRoom(gt);
            float t0 = -1;
            for (int f = 0; f < 200*60 && t0 < 0; ++f)
            {
                tram.Step(gt, dt); t.Step(gt, dt);
                if (t.Boxes[L].HalfWidth > 0 && t.Station(L) >= end - .01f) t0 = f*dt;
            }
            Check(!contact && held > 60 && minGap > 4.3f && t0 > 0 && tr.nearAppear > 124,
                $"parked player at station {s}: car waits at {F(stop)} ({F(s-stop)} m centre gap, held {F(held)} s, no contact), resumes and finishes {F(t0)} s after the player leaves");
        }

        // 4. No appearance or disappearance near the player, wherever it stands.
        {
            float nearest = Far; int events = 0;
            for (int s = 0; s < end; s += 25)
            for (int side = -1; side <= 1; side += 2)
            {
                var gt = new DriveModel();
                float yaw = LaneYaw(Math.Min(s, end-1)) * PI / 180;
                gt.Reset(lx[s] + side*7*Cos(yaw), lz[s] - side*7*Sin(yaw));
                var (tram, t) = World(lanes);
                var tr = new Track();
                for (int f = 0; f < 200*30; ++f)
                {
                    tram.Step(gt, 1f/30); t.Step(gt, 1f/30);
                    tr.See(t.Boxes[L], t.Station(L), end, f/30f, 1f/30, gt.X, gt.Z);
                }
                events += tr.appear + tr.leave;
                nearest = Min(nearest, Min(tr.nearAppear, tr.nearLeave));
            }
            Check(nearest > 124, $"player 7 m beside the lane every 25 m (60 placements × 200 s): {events} appearances/departures, nearest {F(nearest)} m");
        }

        // 5. On foot: a walker standing in the lane, then stepping to the footway.
        foreach (int s in new[] { 120, 400, 610 })
        {
            var gt = new DriveModel(); gt.Reset(-325, -2030);
            var (tram, t) = World(lanes);
            float yaw = LaneYaw(s) * PI / 180;
            var walker = new DriveObstacle(lx[s], lz[s], .28f, .28f, 0);
            bool contact = false; float dt = 1f/60;
            for (int f = 0; f < 120*60; ++f) { tram.Step(gt, dt); t.Step(gt, dt, walker); contact |= Hit(t.Boxes[L], walker); }
            float held = t.Station(L); bool stopped = t.Speed(L) == 0;
            var aside = new DriveObstacle(lx[s] + 4.2f*Cos(yaw), lz[s] - 4.2f*Sin(yaw), .28f, .28f, 0);
            float t0 = -1;
            for (int f = 0; f < 120*60 && t0 < 0; ++f)
            {
                tram.Step(gt, dt); t.Step(gt, dt, aside); contact |= Hit(t.Boxes[L], aside);
                if (t.Station(L) > s + 5) t0 = f*dt;
            }
            Check(!contact && stopped && s - held > 2.5f && t0 > 0,
                $"walker at station {s}: car stops {F(s-held)} m short (centre), no contact, passes {F(t0)} s after the walker steps 4.2 m right");
        }

        // 6. Player backs towards the car once it has queued behind. The GT is
        // moved kinematically back along the lane at 1.5 m/s (Reset each frame),
        // so this tests the traffic side only, not the drive model's reverse gear.
        {
            int s = 470;
            float yaw = LaneYaw(s), r = yaw * PI / 180;
            var gt = new DriveModel(); gt.Reset(lx[s], lz[s], yaw);
            var (tram, t) = World(lanes);
            float dt = 1f/60, minGap = Far, back = 0; bool carInto = false, gtInto = false;
            for (int f = 0; f < 120*60 && !(t.Speed(L) == 0 && t.Station(L) > s - 30); ++f) { tram.Step(gt, dt); t.Step(gt, dt); }
            float before = t.Station(L);
            for (int f = 0; f < 8*60; ++f)
            {
                var old = t.Boxes[L];
                back += 1.5f * dt;
                gt.Reset(lx[s] - back*Sin(r), lz[s] - back*Cos(r), yaw);
                tram.Step(gt, dt); t.Step(gt, dt);
                var body = new DriveObstacle(gt.X, gt.Z, DriveModel.HalfWidth, DriveModel.HalfLength, gt.Yaw);
                bool carMoved = old.X != t.Boxes[L].X || old.Z != t.Boxes[L].Z || t.Speed(L) > 0;
                if (Hit(t.Boxes[L], body)) { if (carMoved) carInto = true; else gtInto = true; }
                minGap = Min(minGap, Dist(t.Boxes[L].X, t.Boxes[L].Z, gt.X, gt.Z));
            }
            Check(!carInto,
                $"player backs up to {F(back)} m towards the car queued at station {F(before)}: the car never moves into it (it stays put), nearest centres {F(minGap)} m, player-caused overlap {(gtInto ? "yes" : "no")}");
        }

        // 7. Negative controls for the detectors.
        {
            var tr = new Track();
            var a = new DriveObstacle(0, 0, .9f, 2.15f, 0);
            tr.See(a, 0, 100, 0, 1f/60, 500, 0);
            tr.See(a, 0, 100, 0, 1f/60, 500, 0);
            tr.See(new DriveObstacle(0, .1f, .9f, 2.15f, 0), .1f, 100, 1f/60, 1f/60, 500, 0);
            tr.See(new DriveObstacle(0, 5.1f, .9f, 2.15f, 180), 5.1f, 100, 2f/60, 1f/60, 500, 0);
            tr.See(new DriveObstacle(0, 4f, .9f, 2.15f, 180), 4f, 100, 3f/60, 1f/60, 500, 0);
            var near = new Track();
            near.See(default, 0, 100, 0, 1f/60, 0, 0);
            near.See(default, 0, 100, 0, 1f/60, 0, 0);
            near.See(new DriveObstacle(10, 0, .9f, 2.15f, 0), 0, 100, 1f/60, 1f/60, 0, 0);
            Check(tr.maxStep > 4.9f && tr.maxYawRate > 5000 && tr.backwards == 1 && near.nearAppear < 124,
                "detectors flag a 5 m jump, an instant 180° turn, a backwards step and a spawn 10 m from the player");
        }

        // 8. Budget.
        {
            var gt = new DriveModel(); gt.Reset(-325, -2030);
            var (ta, a) = World(original); var (tb, b) = World(lanes);
            for (int f = 0; f < 600; ++f) { a.Step(gt, 1f/60); b.Step(gt, 1f/60); }
            double Time(StreetTraffic t)
            {
                var w = Stopwatch.StartNew();
                for (int f = 0; f < 20000; ++f) t.Step(gt, 1f/60);
                return w.Elapsed.TotalMilliseconds * 1000 / 20000;
            }
            Time(a); Time(b);
            double ua = Time(a), ub = Time(b);
            long m0 = GC.GetAllocatedBytesForCurrentThread();
            for (int f = 0; f < 10000; ++f) b.Step(gt, 1f/60);
            long alloc = GC.GetAllocatedBytesForCurrentThread() - m0;
            Check(alloc == 0, $"Step at 60 Hz: {ua:0.0} µs with 11 lanes, {ub:0.0} µs with 12 (this container, noisy); 0 B over 10,000 steps: {alloc} B; Lanes.csv +{lanes.Length - original.Length} chars, +{end+1} samples");
        }

        Console.WriteLine(failures == 0 ? "ALL PASS" : $"{failures} FAILED");
        Environment.Exit(failures == 0 ? 0 : 1);
    }
}
