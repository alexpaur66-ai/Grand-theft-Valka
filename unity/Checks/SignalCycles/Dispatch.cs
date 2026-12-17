using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using PragueDrive.Signals;

// Task 227-229: drawable heads, junction occupancy, traffic and tram dispatch.
// Everything runs on the game's own resource files; no Unity.
static partial class SignalCycles
{
    // ---- heads -----------------------------------------------------------

    static float[][] Boxes(string file)
        => JsonSerializer.Deserialize<float[][]>(File.ReadAllText(Data(file)));

    /// <summary>Distance from a point to an oriented box [x, z, halfWidth, halfLength, yaw]
    /// (DriveObstacle convention: yaw clockwise from +Z, width along local X).</summary>
    static float BoxDist(float px, float pz, float[] b)
    {
        float r = b[4] * MathF.PI / 180, s = MathF.Sin(r), c = MathF.Cos(r);
        float dx = px - b[0], dz = pz - b[1];
        float across = MathF.Abs(dx * c - dz * s) - b[2], along = MathF.Abs(dx * s + dz * c) - b[3];
        float ox = MathF.Max(across, 0), oz = MathF.Max(along, 0);
        return MathF.Sqrt(ox * ox + oz * oz) + MathF.Min(MathF.Max(across, along), 0);
    }

    static void HeadView()
    {
        var plan = AndelJunction.Plan();
        var poses = AndelJunction.HeadPoses();
        var m = new SignalHeadModel(plan, poses);
        Check(poses.Length == 4 + 6 && m.Lamps.Count == 4 * 3 + 6 * 2, "4 vehicle heads with 3 lamps, 6 walk heads with 2",
            $"{m.Lamps.Count} lamps");
        Console.WriteLine($"     draw: 2 meshes, 2 materials, {m.BodyVertices} body + {m.LampVertices} lamp vertices, {m.Triangles} triangles");
        Check(m.BodyVertices < 65000 && m.LampVertices < 65000, "both meshes fit 16-bit indices, so two draw calls cover every head");

        // Every triangle faces along its stored normal (Unity front face = Cross(b - a, c - a)).
        int wrong = 0, total = 0;
        void Wind(List<float> p, List<float> n, List<int> idx)
        {
            for (int t = 0; t < idx.Count; t += 3)
            {
                int a = idx[t], b = idx[t + 1], c = idx[t + 2];
                float ux = p[3 * b] - p[3 * a], uy = p[3 * b + 1] - p[3 * a + 1], uz = p[3 * b + 2] - p[3 * a + 2];
                float vx = p[3 * c] - p[3 * a], vy = p[3 * c + 1] - p[3 * a + 1], vz = p[3 * c + 2] - p[3 * a + 2];
                float cx = uy * vz - uz * vy, cy = uz * vx - ux * vz, cz = ux * vy - uy * vx;
                float d = cx * n[3 * a] + cy * n[3 * a + 1] + cz * n[3 * a + 2];
                ++total; if (!(d > 0)) ++wrong;
            }
        }
        Wind(m.BodyPositions, m.BodyNormals, m.BodyIndices);
        Wind(m.LampPositions, m.LampNormals, m.LampIndices);
        Check(wrong == 0, "every triangle is front-facing along its normal", $"{wrong} of {total} reversed");

        // Lens normals point at the traffic they control: opposite the travel direction.
        float worst = 0;
        foreach (var lamp in m.Lamps.Where(l => !plan.IsWalk[l.Group]))
        {
            var h = AndelJunction.Heads.First(x => x.Id == plan.Groups[lamp.Group]);
            float nx = m.LampNormals[3 * lamp.First], nz = m.LampNormals[3 * lamp.First + 2];
            float tr = h.TravelDeg * MathF.PI / 180;
            float dot = -(nx * MathF.Sin(tr) + nz * MathF.Cos(tr));
            worst = MathF.Max(worst, MathF.Acos(Math.Clamp(dot, -1, 1)) * 180 / MathF.PI);
        }
        Check(worst < 1f, "vehicle lenses face the oncoming traffic of their mapped way", $"worst {worst:F2}° off");
        float walkWorst = 0;
        foreach (var lamp in m.Lamps.Where(l => plan.IsWalk[l.Group]))
        {
            var pose = poses[lamp.Head];
            var c = AndelJunction.Crossings.First(x => x.Id == pose.Group);
            // The waiting walker at the other end looks across at this head.
            float ex = c.Points[0], ez = c.Points[1], fx = c.Points[^2], fz = c.Points[^1];
            bool atFirst = (pose.X - ex) * (pose.X - ex) + (pose.Z - ez) * (pose.Z - ez) < (pose.X - fx) * (pose.X - fx) + (pose.Z - fz) * (pose.Z - fz);
            float tx = (atFirst ? fx : ex) - pose.X, tz = (atFirst ? fz : ez) - pose.Z, l = MathF.Sqrt(tx * tx + tz * tz);
            float nx = m.LampNormals[3 * lamp.First], nz = m.LampNormals[3 * lamp.First + 2];
            walkWorst = MathF.Max(walkWorst, MathF.Acos(Math.Clamp((nx * tx + nz * tz) / l, -1, 1)) * 180 / MathF.PI);
        }
        Check(walkWorst < 1f, "walk lenses face the walkers waiting at the far end", $"worst {walkWorst:F2}° off");

        // The vehicle heads reuse the fixture poles. Confirm the pole is there, near its node.
        var fixtures = Boxes("fixture-collisions.json");
        foreach (var p in AndelJunction.FixturePoles)
        {
            var h = AndelJunction.Heads.First(x => x.Id == p.group);
            var poles = fixtures.Where(b => MathF.Abs(b[2] - .085f) < 1e-4 && MathF.Abs(b[3] - .085f) < 1e-4).ToList();
            var nearest = poles.OrderBy(b => (b[0] - h.X) * (b[0] - h.X) + (b[1] - h.Z) * (b[1] - h.Z)).First();
            float off = MathF.Sqrt((nearest[0] - p.x) * (nearest[0] - p.x) + (nearest[1] - p.z) * (nearest[1] - p.z));
            float fromNode = MathF.Sqrt((p.x - h.X) * (p.x - h.X) + (p.z - h.Z) * (p.z - h.Z));
            float yawDiff = MathF.Abs(((nearest[4] - h.FacesDeg) % 360 + 540) % 360 - 180);
            Check(off < .001f && fromNode < 6, $"{p.group}: live head on the existing fixture signal pole",
                $"{fromNode:F2} m from the OSM node; old fixture yaw offset {yawDiff:F0}°");
        }

        // New walk poles: clear of every drawn fixture, tree, garden edge, parked car and distance post,
        // and off the mapped vehicle paths.
        var all = new[] { "fixture-collisions.json", "foliage-collisions.json", "garden-collisions.json", "fleet-collisions.json", "distance-collisions.json" }
            .SelectMany(f => Boxes(f).Select(b => (f, b))).ToList();
        float minBox = float.MaxValue, minPath = float.MaxValue; string what = "", pathWhat = "";
        foreach (var pose in poses.Where(p => p.Walk))
        {
            int contacts = 0;
            foreach (var (f, b) in all)
            {
                float dx = pose.X - b[0], dz = pose.Z - b[1];
                if (f == "fixture-collisions.json" && dx*dx + dz*dz < 1e-6f &&
                    MathF.Abs(b[2] - .096f) < 1e-5f && MathF.Abs(b[3] - .096f) < 1e-5f)
                {
                    ++contacts;
                    continue;
                }
                float d = BoxDist(pose.X, pose.Z, b) - SignalHeadModel.PoleRadius;
                if (d < minBox) { minBox = d; what = $"{pose.Group} vs {f} box at ({b[0]:F2}, {b[1]:F2})"; }
            }
            Check(contacts == 1, $"walk pole {pose.Source} at {pose.Group} has one matching .096 m foot collider");
            foreach (var mv in AndelJunction.Moves)
            {
                float d = PathDist(pose.X, pose.Z, mv.Points);
                if (d < minPath) { minPath = d; pathWhat = $"{pose.Source} ({pose.Group}) vs {mv.Group} {mv.Kind}"; }
            }
        }
        Check(minBox > .25f, "new walk poles clear every drawn fixture, tree, garden, parked car and post by 25 cm",
            $"nearest {minBox:F2} m: {what}");
        Check(minPath > 2.5f, "new walk poles stand at least 2.5 m from every mapped vehicle centre line", $"nearest {minPath:F2} m: {pathWhat}");

        // Lamps follow the controller exactly: one vehicle lamp pattern per aspect.
        int bad = 0, steps = 0;
        var ctl = new SignalController(plan); ctl.Start();
        for (int i = 0; i < 60 * 600; ++i)
        {
            if (ctl.Phase == CyclePhase.Green) { ctl.Request(plan.Index("WalkSouth")); ctl.Request(plan.Index("RadlickaNorthbound")); ctl.Request(plan.Index("PlzenskaEastbound")); }
            ctl.Step(1f / 60); ++steps;
            for (int h = 0; h < poses.Length; ++h)
            {
                var lit = m.Lamps.Where(l => l.Head == h).Select(l => SignalHeadModel.Lit(ctl, l)).ToArray();
                int g = plan.Index(poses[h].Group);
                if (!poses[h].Walk)
                {
                    var a = ctl.Vehicle(g);
                    bool ok = a switch
                    {
                        Aspect.Red => lit[0] && !lit[1] && !lit[2],
                        Aspect.RedAmber => lit[0] && lit[1] && !lit[2],
                        Aspect.Green => !lit[0] && !lit[1] && lit[2],
                        _ => !lit[0] && lit[1] && !lit[2],
                    };
                    if (!ok) ++bad;
                }
                else if (lit[0] && lit[1]) ++bad;
                else if (ctl.Walk(g) == WalkAspect.DontWalk && !lit[0]) ++bad;
            }
        }
        Check(bad == 0, "lamps show red, red+amber, green, amber and walk / flashing walk / don't walk exactly", $"{steps} frames × 10 heads");

        int south = plan.Index("WalkSouth");
        var call = new SignalController(plan);
        call.Start();
        bool Buttons(bool on) => m.RequestLamps.All(l => SignalHeadModel.Lit(call, l) == on);
        bool atBothEnds = m.RequestLamps.Select(l => l.Head).Distinct().Count() == 2 &&
            m.RequestLamps.Count == 2 && m.RequestLamps.All(l =>
            {
                float r = poses[l.Head].FacesDeg * MathF.PI / 180;
                return l.Group == south && l.Kind == LampKind.Request &&
                    m.LampNormals[3*l.First]*MathF.Sin(r) + m.LampNormals[3*l.First+2]*MathF.Cos(r) < -.999f;
            });
        bool idle = Buttons(false);
        call.Request(south);
        bool waiting = Buttons(true);
        for (int i = 0; i < 120*60 && call.Walk(south) != WalkAspect.Walk; ++i) call.Step(1f/60);
        Check(atBothEnds && idle && waiting && call.Walk(south) == WalkAspect.Walk && Buttons(false),
            "the two pavement-facing south buttons light for a queued call and go dark on walk");

        // Readability: lit against dark lens, by relative luminance of the sRGB colours.
        static double Lum(byte r, byte g, byte b)
        {
            static double L(byte v) { double c = v / 255.0; return c <= .04045 ? c / 12.92 : Math.Pow((c + .055) / 1.055, 2.4); }
            return .2126 * L(r) + .7152 * L(g) + .0722 * L(b);
        }
        double minRatio = double.MaxValue;
        foreach (LampKind k in Enum.GetValues(typeof(LampKind)))
        {
            SignalHeadModel.LampColor(k, true, out var r1, out var g1, out var b1);
            SignalHeadModel.LampColor(k, false, out var r0, out var g0, out var b0);
            minRatio = Math.Min(minRatio, (Lum(r1, g1, b1) + .05) / (Lum(r0, g0, b0) + .05));
        }
        Check(m.Lamps.All(l =>
        {
            if (!plan.IsWalk[l.Group]) return l.FigureFirst == 0;
            if (l.FigureFirst <= l.First || l.FigureFirst >= l.First + l.Count) return false;
            SignalHeadModel.LampVertexColor(l, l.First, true, out byte br, out byte bg, out byte bb);
            SignalHeadModel.LampVertexColor(l, l.FigureFirst, true, out byte r, out byte g, out byte b);
            return (Lum(r, g, b) + .05) / (Lum(br, bg, bb) + .05) >= 4.5;
        }), "walk figures stand out against the lens and vehicle lights remain full discs");
        Check(minRatio >= 4.5, "every lit lens is at least 4.5:1 brighter than its dark state", $"min {minRatio:F1}:1");
        Check(SignalHeadModel.LampIntensity(1) > 2 * SignalHeadModel.LampIntensity(0) && SignalHeadModel.LampIntensity(0) >= 1,
            "lamps brighter by day than at night, never below the unlit finish",
            $"day x{SignalHeadModel.LampIntensity(1):F2}, night x{SignalHeadModel.LampIntensity(0):F2}");
    }

    // ---- occupancy gate --------------------------------------------------

    static void Occupancy()
    {
        var plan = AndelJunction.Plan();
        var occ = new JunctionOccupancy(plan, 4);
        var c = new SignalController(plan) { Clearance = occ }; c.Start();
        int rs = plan.Index("RadlickaSouthbound");
        // Run to the end of stage 0, park an RS vehicle in the box, and watch stage 1 wait.
        while (!(c.Phase == CyclePhase.Clear && c.Stage == 0)) c.Step(1f / 60);
        occ.Enter(0, rs);
        double blockedAt = c.Clock; int liveConflicts = 0;
        for (int i = 0; i < 60 * 30; ++i)
        {
            c.Step(1f / 60);
            for (int g = 0; g < plan.Groups.Length; ++g) if (plan.Conflict[rs, g] && c.Live(g)) ++liveConflicts;
        }
        Check(liveConflicts == 0 && c.Phase == CyclePhase.AllRed && c.ClearanceWaits > 0,
            "a vehicle left in the box keeps every conflicting light red", $"{c.ClearanceWaits} re-checks in 30 s");
        occ.Leave(0);
        double left = c.Clock;
        while (c.Phase != CyclePhase.Green) c.Step(1f / 60);
        double after = c.Clock - c.SecondsInPhase - left;
        Check(after <= plan.Timings.ClearanceRetry + plan.Timings.RedAmber + .02, "the next stage follows within one re-check of the box clearing",
            $"green {after:F2} s later");
        // Non-conflicting occupants do not delay a stage.
        var occ2 = new JunctionOccupancy(plan, 2);
        occ2.Enter(0, plan.Index("WalkNorth"));
        Check(occ2.ClearFor(1) && !occ2.ClearFor(0), "a walker on the north crossing does not block the drive's stage but blocks Radlická from the north");
    }

    // ---- late obstacles with the game's own paths ---------------------------

    static float[] Polyline(IEnumerable<(float x, float z)> pts) => pts.SelectMany(p => new[] { p.x, p.z }).ToArray();

    static List<(float x, float z, float limit)> Lane(string name)
    {
        var list = new List<(float, float, float)>(); string lane = null;
        foreach (var line in File.ReadAllLines(Data("Lanes.csv")).Skip(1))
        {
            if (line.StartsWith("@")) { lane = line.Split(',')[0]; continue; }
            if (lane != "@" + name) continue;
            var r = line.Split(','); list.Add((float.Parse(r[0]), float.Parse(r[1]), float.Parse(r[2])));
        }
        return list;
    }

    static List<(float x, float z, float limit)> TrackRows()
        => File.ReadAllLines(Data("Track.csv")).Skip(1).Select(l => l.Split(','))
            .Select(r => (float.Parse(r[0]), float.Parse(r[1]), float.Parse(r[3]))).ToList();

    /// <summary>Paths of every group that conflicts with <paramref name="group"/>.</summary>
    static float[][] ConflictPaths(SignalPlan plan, int group)
        => AndelJunction.Moves.Where(mv => plan.Conflict[group, plan.Index(mv.Group)]).Select(mv => mv.Points)
            .Concat(AndelJunction.Crossings.Where(c => plan.Conflict[group, plan.Index(c.Id)]).Select(c => c.Points)).ToArray();

    static float[] Stations(float[] pts)
    {
        var s = new float[pts.Length / 2];
        for (int i = 1; i < s.Length; ++i)
            s[i] = s[i - 1] + MathF.Sqrt((pts[2 * i] - pts[2 * i - 2]) * (pts[2 * i] - pts[2 * i - 2]) + (pts[2 * i + 1] - pts[2 * i - 1]) * (pts[2 * i + 1] - pts[2 * i - 1]));
        return s;
    }

    static float LimitAt(float[] st, List<(float x, float z, float limit)> rows, float s)
    {
        int i = Array.BinarySearch(st, s); if (i < 0) i = Math.Max(0, ~i - 1);
        return rows[Math.Min(i, rows.Count - 1)].limit;
    }

    sealed class Mover
    {
        public SignalDispatcher D; public float S, V, MaxDecel; public double StallUntil = -1; public bool WasStopping; public bool Active;
        public float[] St; public List<(float x, float z, float limit)> Rows; public float Accel, Brake, End;
    }

    /// <summary>One kinematic step following a dispatcher's command and a leader gap.</summary>
    static void Drive(Mover m, float dt, double clock, float leaderGap, bool exitClear)
    {
        var cmd = m.D.Update(m.S, m.V, exitClear);
        float limit = LimitAt(m.St, m.Rows, m.S);
        float target = limit;
        if (!cmd.Proceed)
        {
            target = MathF.Min(target, MathF.Sqrt(2 * m.D.Approach.Brake * MathF.Max(0, cmd.StopIn)));
            // Braking the signal asks for when it says stop: v² / 2d over the distance left.
            if (!m.WasStopping && cmd.StopIn > .05f) m.MaxDecel = MathF.Max(m.MaxDecel, m.V * m.V / (2 * cmd.StopIn));
        }
        m.WasStopping = !cmd.Proceed;
        target = MathF.Min(target, MathF.Sqrt(2 * m.D.Approach.Brake * MathF.Max(0, leaderGap - 2)));
        if (clock < m.StallUntil) target = 0;
        float v = m.V < target ? MathF.Min(target, m.V + m.Accel * dt) : MathF.Max(target, m.V - 8 * dt);
        float next = m.S + .5f * (m.V + v) * dt;
        if (!cmd.Proceed && next > m.D.Approach.StopLine) { next = m.D.Approach.StopLine; v = 0; }
        m.V = v; m.S = next;
    }

    static void LateObstacles()
    {
        var plan = AndelJunction.Plan();
        int rs = plan.Index("RadlickaSouthbound"), pw = plan.Index("PlzenskaWestbound"), rn = plan.Index("RadlickaNorthbound"), ws = plan.Index("WalkSouth");

        var laneRows = Lane("Radlická north junction");
        var lanePts = Polyline(laneRows.Select(r => (r.x, r.z)));
        var laneSt = Stations(lanePts);
        var rsHead = AndelJunction.Heads.First(h => h.Id == "RadlickaSouthbound");
        float laneStop = SignalPath.Station(lanePts, rsHead.X, rsHead.Z, out var laneOff) - 1;
        float laneExit = SignalPath.LastConflict(lanePts, 1.5f, ConflictPaths(plan, rs)) + 1;

        var route = Route();
        var routePts = Polyline(route.Select(p => (p.x, p.z)));
        var routeSt = Stations(routePts);
        var routeRows = route.Select(p => (p.x, p.z, 13.9f)).ToList();
        var pwHead = AndelJunction.Heads.First(h => h.Id == "PlzenskaWestbound");
        float gtStop = SignalPath.Station(routePts, pwHead.X, pwHead.Z, out _) - 1;
        float gtExit = SignalPath.LastConflict(routePts, 1.5f, ConflictPaths(plan, pw)) + 1;

        Check(gtExit > 244 && gtExit < 245, "GT exit lies one metre beyond WalkSouth on the long route segment",
            $"station {gtExit:F2} m");

        var track = TrackRows();
        var trackPts = Polyline(track.Select(r => (r.x, r.z)));
        var trackSt = Stations(trackPts);
        var rnHead = AndelJunction.Heads.First(h => h.Id == "RadlickaNorthbound");
        float tramStop = SignalPath.Station(trackPts, rnHead.X, rnHead.Z, out _) - 1;
        float tramExit = SignalPath.LastConflict(trackPts, 1.5f, ConflictPaths(plan, rn)) + 1;
        Console.WriteLine($"     stop lines / exits (m along own path): lane {laneStop:F1}/{laneExit:F1} ({laneOff:F2} m from node), GT {gtStop:F1}/{gtExit:F1}, tram {tramStop:F1}/{tramExit:F1}");

        foreach (var rate in new[] { 30f, 60f, 144f })
        {
            var rng = new Random(227);
            var occ = new JunctionOccupancy(plan, 12);
            var c = new SignalController(plan) { Clearance = occ }; c.Start();
            float dt = 1f / rate;
            // Slots 0-7 lane cars, 8 GT, 9 tram, 10 a slow walker on the south crossing.
            var cars = new List<Mover>();
            for (int i = 0; i < 8; ++i)
                cars.Add(new Mover { D = new SignalDispatcher(c, occ, new SignalApproach(rs, laneStop, laneExit, 4.6f, 3.1f, .3f, 40), i), St = laneSt, Rows = laneRows, Accel = 1.85f, Brake = 3.1f, End = laneSt[^1] });
            var gt = new Mover { D = new SignalDispatcher(c, occ, new SignalApproach(pw, gtStop, gtExit, 4.6f, 3f, 1f, 60), 8), St = routeSt, Rows = routeRows, Accel = 2f, Brake = 3f, End = routeSt[^1] };
            // Tram: StreetTram's service rates (1.18 accel, 1.5 brake) and envelope length 2 × 7.23 m.
            var tram = new Mover { D = new SignalDispatcher(c, occ, new SignalApproach(rn, tramStop, tramExit, 14.46f, 1.5f, 1f, 80), 9), St = trackSt, Rows = track, Accel = 1.18f, Brake = 1.5f, End = trackSt[^1] };
            double nextCar = 5, nextGt = 20, nextTram = 40, walkerUntil = -1;
            int violations = 0, stalls = 0, committedEntries = 0, tramRuns = 0, gtRuns = 0, carRuns = 0, walkerHolds = 0;
            float tramDecel = 0, gtDecel = 0; double longestGreen = 0, greenStart = 0; int lastStage = -1; var lastPhase = CyclePhase.Off;
            bool exitClear = true; double exitToggle = 30;
            for (double t = 0; t < 3600; t += dt)
            {
                if (t >= nextCar)
                {
                    var free = cars.FirstOrDefault(m => !m.Active);
                    var last = cars.Where(m => m.Active).OrderBy(m => m.S).FirstOrDefault();
                    if (free != null && (last == null || last.S > laneStop - 120 + 15))
                    {
                        free.Active = true; free.S = MathF.Max(0, laneStop - 120); free.V = LimitAt(laneSt, laneRows, free.S); free.StallUntil = -1; free.D.Reset(); free.MaxDecel = 0; ++carRuns;
                    }
                    nextCar = t + 12 + rng.NextDouble() * 30;
                }
                if (t >= exitToggle) { exitClear = rng.NextDouble() > .25; exitToggle = t + 5 + rng.NextDouble() * 20; }
                if (!gt.Active && t >= nextGt) { gt.Active = true; gt.S = gtStop - 150; gt.V = 13.9f; gt.D.Reset(); gt.StallUntil = -1; ++gtRuns; }
                if (!tram.Active && t >= nextTram) { tram.Active = true; tram.S = tramStop - 140; tram.V = LimitAt(trackSt, track, tram.S); tram.D.Reset(); ++tramRuns; }
                if (walkerUntil < 0 && c.Walk(ws) == WalkAspect.Walk && rng.NextDouble() < .002) { walkerUntil = t + 22 + rng.NextDouble() * 10; occ.Enter(10, ws); ++walkerHolds; }
                if (walkerUntil >= 0 && t >= walkerUntil) { walkerUntil = -1; occ.Leave(10); }
                if (c.Phase == CyclePhase.Green && rng.NextDouble() < .01) c.Request(ws);
                if (c.Phase == CyclePhase.Green && rng.NextDouble() < .002) c.Request(plan.Index("PlzenskaEastbound"));

                var order = cars.Where(m => m.Active).OrderByDescending(m => m.S).ToList();
                for (int k = 0; k < order.Count; ++k)
                {
                    var m = order[k];
                    float gap = k == 0 ? float.MaxValue : order[k - 1].S - 4.6f - m.S;
                    bool wasCommitted = m.D.Committed;
                    float before = m.S;
                    // Late obstacle: one car in five stalls inside the box for up to 20 s.
                    if (m.StallUntil < 0 && m.S > laneStop + 2 && m.S < laneExit - 2 && rng.NextDouble() < .2 * dt * 2)
                    { m.StallUntil = t + rng.NextDouble() * 20; ++stalls; }
                    Drive(m, dt, t, gap, exitClear);
                    if (before <= laneStop && m.S > laneStop && c.Vehicle(rs) != Aspect.Green) ++committedEntries;
                    if (m.S - 4.6f > m.End - 1) { m.Active = false; m.D.Reset(); }
                }
                if (gt.Active)
                {
                    Drive(gt, dt, t, float.MaxValue, true);
                    gtDecel = MathF.Max(gtDecel, gt.MaxDecel);
                    if (gt.S - 4.6f > gtExit + 30) { gt.Active = false; gt.D.Reset(); nextGt = t + 30 + rng.NextDouble() * 120; }
                }
                if (tram.Active)
                {
                    Drive(tram, dt, t, float.MaxValue, true);
                    tramDecel = MathF.Max(tramDecel, tram.MaxDecel);
                    if (tram.S - 14.46f > tramExit + 20) { tram.Active = false; tram.D.Reset(); nextTram = t + 150 + rng.NextDouble() * 150; }
                }
                c.Step(dt);
                // Safety: nothing inside or committed while a conflicting group shows go.
                for (int slot = 0; slot < occ.Slots; ++slot)
                {
                    int g = occ.GroupIn(slot); if (g < 0) continue;
                    for (int h = 0; h < plan.Groups.Length; ++h)
                        if (h != g && plan.Conflict[g, h] && c.MayStart(h))
                        {
                            if (violations++ < 3 && rate == 30f)
                                Console.WriteLine($"     violation t={t:F2} slot {slot} {plan.Groups[g]} vs {plan.Groups[h]} phase {c.Phase} stage {c.Stage}->{c.Next} " +
                                    (slot < 8 ? $"car s={cars[slot].S:F1} v={cars[slot].V:F1} committed={cars[slot].D.Committed} inside={cars[slot].D.Inside}" : slot == 8 ? $"gt s={gt.S:F1}" : slot == 9 ? $"tram s={tram.S:F1}" : "walker"));
                            break;
                        }
                }
                if (c.Phase != lastPhase || c.Stage != lastStage)
                {
                    if (lastPhase == CyclePhase.Green) longestGreen = Math.Max(longestGreen, c.Clock - c.SecondsInPhase - greenStart);
                    if (c.Phase == CyclePhase.Green) greenStart = c.Clock - c.SecondsInPhase;
                    lastPhase = c.Phase; lastStage = c.Stage;
                }
            }
            Check(violations == 0, $"no go shown to a group that conflicts with anything in the box, 1 h at {rate} Hz",
                $"{carRuns} lane cars ({stalls} stalls inside, {committedEntries} amber commits), {gtRuns} GT and {tramRuns} tram runs, {walkerHolds} slow walkers, {c.ClearanceWaits} re-checks");
            Check(tramDecel <= 1.5f + 1e-3f, $"the tram never brakes harder than its 1.5 m/s² service rate for a signal, {rate} Hz",
                $"max {tramDecel:F2} m/s²");
            Check(gtDecel <= 3f + 1e-3f, $"the GT never needs more than 3 m/s² for a signal, {rate} Hz", $"max {gtDecel:F2} m/s²");
            float maxGreen = plan.Stages.Max(s => s.Green);
            Check(longestGreen <= maxGreen + plan.Timings.MaxHold + 1e-6, $"no green longer than the longest stage plus the hold cap, {rate} Hz",
                $"longest {longestGreen:F1} s");
        }
    }

    // ---- tram: second visibility check, with passengers aboard ---------------

    static void TramApproach()
    {
        // With riders aboard the tram brakes for a signal at its service rate only
        // (StreetTram.Deceleration = 1.5 m/s², the rate it uses for station stops).
        // The driver must see the head from at least the stopping distance at the
        // track limit, plus one second of reaction.
        var track = TrackRows();
        var pts = Polyline(track.Select(r => (r.x, r.z)));
        var st = Stations(pts);
        var head = AndelJunction.Heads.First(h => h.Id == "RadlickaNorthbound");
        float stop = SignalPath.Station(pts, head.X, head.Z, out var off) - 1;
        float worstNeed = 0, worstAngle = 0, atNeed = 0;
        for (float s = stop - 150; s < stop; s += 1)
        {
            float v = LimitAt(st, track, s);
            float need = v * 1f + v * v / (2 * 1.5f);
            if (stop - s <= need) worstNeed = MathF.Max(worstNeed, need);
        }
        // Bearing from the cab to the lens at the sight distance; the lens must be within 20° of ahead.
        float s0 = MathF.Max(0, stop - worstNeed);
        int i = Array.BinarySearch(st, s0); if (i < 0) i = Math.Max(0, ~i - 1);
        float tx = pts[2 * i + 2] - pts[2 * i], tz = pts[2 * i + 3] - pts[2 * i + 1], tl = MathF.Sqrt(tx * tx + tz * tz);
        // Use the centre vertex of the mounted lamp, including the offset
        // of its arms from the pole.
        var plan = AndelJunction.Plan();
        var model = new SignalHeadModel(plan, AndelJunction.HeadPoses());
        int centre = 3 * model.Lamps.First(l => l.Group == plan.Index(head.Id)).First;
        float hx = model.LampPositions[centre] - pts[2 * i], hz = model.LampPositions[centre+2] - pts[2 * i + 1];
        float hl = MathF.Sqrt(hx * hx + hz * hz);
        worstAngle = MathF.Acos((tx * hx + tz * hz) / (tl * hl)) * 180 / MathF.PI; atNeed = hl;
        Check(worstNeed < 80 && worstAngle < 20, "tram with passengers: the Radlická northbound head is ahead of the cab at the service stopping distance",
            $"needs {worstNeed:F1} m at the track limit; head {worstAngle:F1}° off the track tangent, {atNeed:F1} m away; detector at 80 m; buildings not ray-cast");
        // The lens faces the cab: angle between the lens normal and the line back to the cab.
        float fr = head.FacesDeg * MathF.PI / 180;
        float face = MathF.Acos(-(MathF.Sin(fr) * hx + MathF.Cos(fr) * hz) / hl) * 180 / MathF.PI;
        Check(face < 30, "and the lens faces the tram cab within 30°", $"{face:F1}°");
    }

    // ---- everyday waits ---------------------------------------------------

    static void EverydayWaits()
    {
        var plan = AndelJunction.Plan();
        int pw = plan.Index("PlzenskaWestbound"), rs = plan.Index("RadlickaSouthbound"), rn = plan.Index("RadlickaNorthbound"), pe = plan.Index("PlzenskaEastbound"), ws = plan.Index("WalkSouth");
        (double pwRed, double rsRed, double rnWait) Measure(bool tramEvery150, bool all)
        {
            var c = new SignalController(plan); c.Start();
            double pwRed = 0, rsRed = 0, rnWait = 0, pwSince = 0, rsSince = 0, rnCalled = -1; double nextTram = 60;
            for (int i = 0; i < 60 * 7200; ++i)
            {
                if (c.Phase == CyclePhase.Green && !c.Requested(ws)) c.Request(ws);   // worst case: a walk press every cycle
                if (all && c.Phase == CyclePhase.Green) { c.Request(rn); c.Request(pe); }
                if (tramEvery150 && c.Clock >= nextTram) { c.Request(rn); if (rnCalled < 0) rnCalled = c.Clock; nextTram += 150; }
                c.Step(1f / 60);
                if (c.Vehicle(pw) == Aspect.Green) pwSince = c.Clock; else pwRed = Math.Max(pwRed, c.Clock - pwSince);
                if (c.Vehicle(rs) == Aspect.Green) rsSince = c.Clock; else rsRed = Math.Max(rsRed, c.Clock - rsSince);
                if (rnCalled >= 0 && c.Vehicle(rn) == Aspect.Green) { rnWait = Math.Max(rnWait, c.Clock - rnCalled); rnCalled = -1; }
            }
            return (pwRed, rsRed, rnWait);
        }
        var everyday = Measure(true, false);
        Check(everyday.pwRed < 120 && everyday.rsRed < 120 && everyday.rnWait < 120,
            "everyday cycle (a walk press every cycle, a tram every 150 s, assumed): no two-minute wait for the drive, the Radlická lane or the tram",
            $"longest red: drive {everyday.pwRed:F1} s, Radlická lane {everyday.rsRed:F1} s; tram waits up to {everyday.rnWait:F1} s");
        var busy = Measure(false, true);
        Check(busy.pwRed < 120 && busy.rsRed < 120, "even with every stage called every cycle no red reaches two minutes",
            $"longest red: drive {busy.pwRed:F1} s, Radlická lane {busy.rsRed:F1} s");
    }
}
