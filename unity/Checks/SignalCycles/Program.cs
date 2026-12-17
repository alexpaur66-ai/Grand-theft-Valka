using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using PragueDrive.Signals;

// Task 188-190: checks for the Anděl signal controller. Synthetic timing
// tests, then the real GT route, traffic lane, residents' walks and tram
// track read from the game's own resource files. Nothing here changes the
// traffic, tram or crowd code.
static partial class SignalCycles
{
    static string Data(string file) => Path.Combine(AppContext.BaseDirectory, file);
    static int passed, failed;
    static readonly float[] Rates = { 10, 30, 60, 144 };

    static void Check(bool ok, string name, string detail = "")
    {
        if (ok) ++passed; else ++failed;
        Console.WriteLine($"{(ok ? "PASS" : "FAIL")} {name}{(detail.Length > 0 ? " - " + detail : "")}");
    }

    static int Main()
    {
        CultureInfo.DefaultThreadCurrentCulture = CultureInfo.InvariantCulture;
        CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
        Evidence();
        PlanShape();
        Safety();
        Sequences();
        FrameRates();
        PauseHoldStartReset();
        Demand();
        GtRoute();
        TrafficLane();
        Residents();
        Tram();
        Heads();
        HeadView();
        Occupancy();
        LateObstacles();
        TramApproach();
        EverydayWaits();
        LiveVehicles();
        PlayerChecks();
        Console.WriteLine($"{passed} PASS, {failed} FAIL");
        return failed == 0 ? 0 : 1;
    }

    // ---- evidence -------------------------------------------------------

    static void Evidence()
    {
        var rows = File.ReadAllLines(Data("signals-and-crossings.csv")).Skip(1).Select(l => l.Split(','))
            .Where(r => r[0] == "andel-turn" && r[1] == "node")
            .ToDictionary(r => long.Parse(r[2]), r => (x: float.Parse(r[14]), z: float.Parse(r[15]), cls: r[5]));
        float worst = 0; int matched = 0;
        foreach (var h in AndelJunction.Heads)
        {
            var r = rows[h.OsmNode];
            Check(r.cls == "traffic_signals", $"head {h.Id} is mapped node {h.OsmNode} class traffic_signals");
            worst = MathF.Max(worst, MathF.Max(MathF.Abs(r.x - h.X), MathF.Abs(r.z - h.Z))); ++matched;
        }
        foreach (var c in AndelJunction.Crossings)
            for (int i = 0; i < c.Nodes.Length; ++i)
                if (rows.TryGetValue(c.Nodes[i], out var r))
                {
                    if (r.cls != "crossing_signalled") Check(false, $"{c.Id} node {c.Nodes[i]} is {r.cls}");
                    worst = MathF.Max(worst, MathF.Max(MathF.Abs(r.x - c.Points[2 * i]), MathF.Abs(r.z - c.Points[2 * i + 1]))); ++matched;
                }
        Check(matched == 4 + 6 && worst <= .01f, "heads and signalled crossing nodes match JunctionEvidence",
            $"{matched} nodes, worst {worst:F3} m");
    }

    static void PlanShape()
    {
        var plan = AndelJunction.Plan();
        var errors = plan.Validate();
        Check(errors.Count == 0, "plan has no conflicting go in any stage and serves every group", string.Join("; ", errors));
        int n = plan.Groups.Length, pairs = 0; bool symmetric = true;
        for (int a = 0; a < n; ++a) for (int b = 0; b < n; ++b)
            {
                if (plan.Conflict[a, b] != plan.Conflict[b, a]) symmetric = false;
                if (a < b && plan.Conflict[a, b]) ++pairs;
            }
        Check(symmetric, "conflict matrix symmetric", $"{pairs} conflicting pairs of {n * (n - 1) / 2}");
        int I(string s) => plan.Index(s);
        Check(plan.Conflict[I("PlzenskaWestbound"), I("RadlickaSouthbound")], "drive's turn merges with Radlická southbound (node 1249876215)");
        Check(plan.Conflict[I("PlzenskaWestbound"), I("WalkSouth")] && plan.Conflict[I("PlzenskaWestbound"), I("WalkEast")],
            "drive's turn crosses the east and south walks");
        Check(!plan.Conflict[I("PlzenskaWestbound"), I("WalkNorth")], "drive's turn leaves the north walk free");
        for (int a = 0; a < n; ++a) Console.WriteLine($"     {plan.Groups[a],-19} " +
            string.Concat(Enumerable.Range(0, n).Select(b => plan.Conflict[a, b] ? "X" : ".")));
        Console.WriteLine($"     cycle {plan.CycleSeconds(false):F1} s without the south walk, {plan.CycleSeconds(true):F1} s with it");
        for (int s = 0; s < plan.Stages.Length; ++s)
            Console.WriteLine($"     stage {s} {plan.Stages[s].Name}: green {plan.Stages[s].Green} s" +
                $"{(plan.Stages[s].OnDemand ? " (button)" : "")}: {string.Join(", ", plan.Stages[s].Go.Select(g => plan.Groups[g]))}");
    }

    // ---- synthetic timing -------------------------------------------------

    static SignalController Run(float rate, Action<SignalController> each, double seconds, bool demand = true)
    {
        var c = new SignalController(AndelJunction.Plan());
        c.Start();
        float dt = 1f / rate;
        int walkSouth = c.Plan.Index("WalkSouth");
        for (double t = 0; t < seconds; t += dt)
        {
            if (demand && c.Phase == CyclePhase.Green && !c.Requested(walkSouth)) c.Request(walkSouth);
            // Task 227: stages 2 and 3 are detector-called; call them every cycle here.
            if (demand && c.Phase == CyclePhase.Green) { c.Request(c.Plan.Index("RadlickaNorthbound")); c.Request(c.Plan.Index("PlzenskaEastbound")); }
            c.Step(dt);
            each(c);
        }
        return c;
    }

    static void Safety()
    {
        foreach (var rate in Rates.Concat(new[] { 1000f }))
        {
            int bad = 0; var plan = AndelJunction.Plan();
            int n = plan.Groups.Length;
            var lastLive = new double[n]; var firstLiveAfter = new double[n];
            var wasLive = new bool[n]; double minGap = double.MaxValue;
            for (int g = 0; g < n; ++g) lastLive[g] = double.NegativeInfinity;
            Run(rate, c =>
            {
                for (int a = 0; a < n; ++a)
                {
                    bool live = c.Live(a);
                    if (live && !wasLive[a])
                        for (int b = 0; b < n; ++b)
                            if (plan.Conflict[a, b] && !double.IsNegativeInfinity(lastLive[b]))
                                minGap = Math.Min(minGap, c.Clock - lastLive[b]);
                    if (live) lastLive[a] = c.Clock;
                    wasLive[a] = live;
                    for (int b = a + 1; b < n; ++b) if (live && plan.Conflict[a, b] && c.Live(b)) ++bad;
                }
            }, 1200);
            Check(bad == 0, $"never two conflicting groups live at once, {rate} Hz, 20 min");
            Check(minGap >= plan.Timings.AllRed - 1.01 / rate,
                $"conflicting groups separated by at least the 2 s all-red at {rate} Hz", $"min {minGap:F3} s");
        }
    }

    static void Sequences()
    {
        var plan = AndelJunction.Plan();
        int n = plan.Groups.Length;
        var allowedCar = new HashSet<(Aspect, Aspect)> {
            (Aspect.Red, Aspect.RedAmber), (Aspect.RedAmber, Aspect.Green), (Aspect.Green, Aspect.Amber), (Aspect.Amber, Aspect.Red) };
        var allowedWalk = new HashSet<(WalkAspect, WalkAspect)> {
            (WalkAspect.DontWalk, WalkAspect.Walk), (WalkAspect.Walk, WalkAspect.Clearing), (WalkAspect.Clearing, WalkAspect.DontWalk) };
        var car = new Aspect[n]; var walk = new WalkAspect[n];
        var since = new double[n]; double minAmber = 99, minGreen = 99, minWalk = 99;
        int badCar = 0, badWalk = 0;
        Run(60, c =>
        {
            for (int g = 0; g < n; ++g)
            {
                if (plan.IsWalk[g])
                {
                    var w = c.Walk(g);
                    if (w != walk[g])
                    {
                        if (!allowedWalk.Contains((walk[g], w))) ++badWalk;
                        if (walk[g] == WalkAspect.Walk) minWalk = Math.Min(minWalk, c.Clock - since[g]);
                        walk[g] = w; since[g] = c.Clock;
                    }
                }
                else
                {
                    var a = c.Vehicle(g);
                    if (a != car[g])
                    {
                        if (!allowedCar.Contains((car[g], a))) ++badCar;
                        if (car[g] == Aspect.Amber) minAmber = Math.Min(minAmber, c.Clock - since[g]);
                        if (car[g] == Aspect.Green) minGreen = Math.Min(minGreen, c.Clock - since[g]);
                        car[g] = a; since[g] = c.Clock;
                    }
                }
            }
        }, 1200);
        Check(badCar == 0, "vehicle heads only run red > red-amber > green > amber > red");
        Check(badWalk == 0, "walk lights only run don't walk > walk > clearing > don't walk");
        Check(minAmber >= 3 - 1.0 / 60, "every amber lasts the full 3 s", $"min {minAmber:F3} s");
        Check(minGreen >= 10 - 1.0 / 60 && minWalk >= 7 - 1.0 / 60, "no green or walk cut short (shortest stage 10 s, walk 7 s)",
            $"min green {minGreen:F2} s, min walk {minWalk:F2} s");
    }

    static List<(int change, double at, CyclePhase phase, int stage)> Log(Func<float> dt, double seconds)
    {
        var log = new List<(int, double, CyclePhase, int)>();
        var c = new SignalController(AndelJunction.Plan());
        c.Start();
        int last = c.Changes, ws = c.Plan.Index("WalkSouth");
        double t = 0;
        while (t < seconds)
        {
            if (c.Clock > 100 && c.Clock < 101) c.Request(ws);
            float d = dt(); c.Step(d); t += d;
            if (c.Changes != last)
            {
                last = c.Changes;
                log.Add((c.Changes, Math.Round(c.Clock - c.SecondsInPhase, 9), c.Phase, c.Stage));
            }
        }
        return log;
    }

    static void FrameRates()
    {
        var reference = Log(() => 1f / 60, 600);
        foreach (var rate in Rates)
        {
            var log = Log(() => 1f / rate, 600);
            int common = Math.Min(log.Count, reference.Count);
            bool same = Enumerable.Range(0, common - 1).All(i => log[i].change == reference[i].change
                && log[i].phase == reference[i].phase && log[i].stage == reference[i].stage
                && Math.Abs(log[i].at - reference[i].at) < 1e-3);
            Check(same && Math.Abs(log.Count - reference.Count) <= 1, $"same schedule at {rate} Hz as 60 Hz",
                $"{log.Count} changes in 10 min");
        }
        var rng = new Random(188);
        var jitter = Log(() => (float)(0.002 + rng.NextDouble() * 0.06), 600);
        int k = Math.Min(jitter.Count, reference.Count) - 1;
        Check(Enumerable.Range(0, k).All(i => jitter[i].phase == reference[i].phase && Math.Abs(jitter[i].at - reference[i].at) < 1e-3),
            "same schedule with random 2-62 ms frames");
        var hitch = new SignalController(AndelJunction.Plan()); hitch.Start();
        hitch.Step(5f); var afterHitch = hitch.Phase; var stage = hitch.Stage;
        var smooth = new SignalController(AndelJunction.Plan()); smooth.Start();
        for (int i = 0; i < 300; ++i) smooth.Step(1f / 60);
        Check(afterHitch == smooth.Phase && stage == smooth.Stage, "a 5 s frame lands in the same phase as 300 small ones",
            $"{afterHitch} stage {stage}");
    }

    static void PauseHoldStartReset()
    {
        var c = new SignalController(AndelJunction.Plan());
        int gt = c.Plan.Index("PlzenskaWestbound");
        Check(c.Phase == CyclePhase.Off && Enumerable.Range(0, c.Plan.Groups.Length).All(g => !c.Live(g)), "off: every light red before Start");
        c.Step(1); Check(c.Clock == 0, "Step does nothing before Start");
        c.Start();
        c.Step(2.9f); Check(c.Phase == CyclePhase.Startup && !c.Live(0), "startup all red for 3 s");
        c.Step(.2f); Check(c.Phase == CyclePhase.Prepare && c.Vehicle(0) == Aspect.RedAmber, "then red-amber for the first stage");
        c.Step(1.5f); Check(c.Vehicle(0) == Aspect.Green, "then green");

        double clock = c.Clock; var phase = c.Phase;
        c.Paused = true;
        for (int i = 0; i < 1800; ++i) c.Step(1f / 60);
        Check(c.Clock == clock && c.Phase == phase, "30 s paused: clock and lights frozen");
        c.Paused = false;

        while (!(c.Phase == CyclePhase.Green && c.Stage == 1)) c.Step(1f / 60);
        c.Hold();
        double greenFrom = c.Clock - c.SecondsInPhase, scheduled = greenFrom + c.Plan.Stages[1].Green;
        for (int i = 0; i < 60 * 25; ++i) c.Step(1f / 60);
        Check(c.Vehicle(gt) == Aspect.Green && c.SecondsToChange > 0 && c.SecondsToChange < 20,
            "hold keeps the drive's green past its end, counting down to the cap", $"{c.SecondsToChange:F2} s left");
        c.Release(); c.Step(1f / 60);
        Check(c.Vehicle(gt) == Aspect.Amber, "release starts the amber at once after an overrun hold");
        // Task 227: no green is held for ever. The cap lands on a fixed clock value.
        foreach (var rate in new[] { 30f, 60f, 144f })
        {
            var h = new SignalController(AndelJunction.Plan()); h.Start();
            while (!(h.Phase == CyclePhase.Green && h.Stage == 1)) h.Step(1f / rate);
            double end = h.Clock - h.SecondsInPhase + h.Plan.Stages[1].Green;
            h.Hold();
            while (h.Phase == CyclePhase.Green) h.Step(1f / rate);
            double cut = h.Clock - h.SecondsInPhase;
            Check(Math.Abs(cut - (end + h.Plan.Timings.MaxHold)) < 1e-6 && h.HoldsExpired == 1 && !h.Holding,
                $"a hold that is never released ends {h.Plan.Timings.MaxHold} s after the scheduled green, {rate} Hz", $"amber at +{cut - end:F6} s");
        }

        c.Hold();
        while (c.Phase != CyclePhase.Green) c.Step(1f / 60);
        int held = c.Stage;
        for (int i = 0; i < 60 * 25; ++i) c.Step(1f / 60);
        Check(c.Stage == held && c.Phase == CyclePhase.Green, "hold set during a change holds the next green");
        c.Paused = true; c.Release();
        Check(c.Phase == CyclePhase.Green, "release while paused changes nothing until time runs");
        c.Paused = false; c.Step(1f / 60);
        Check(c.Phase == CyclePhase.Clear, "then clears on the next step");

        c.Reset();
        Check(c.Phase == CyclePhase.Off && c.Clock == 0 && !c.Holding && !c.Paused, "reset returns to off");
    }

    static void Demand()
    {
        var plan = AndelJunction.Plan();
        int ws = plan.Index("WalkSouth");
        int served = 0;
        Run(60, c => { if (c.Walk(ws) == WalkAspect.Walk) ++served; }, 600, demand: false);
        Check(served == 0, "south walk never shows without a button press");
        var c2 = new SignalController(plan); c2.Start();
        for (int i = 0; i < 60 * 20; ++i) c2.Step(1f / 60);
        c2.Request(ws);
        double pressed = c2.Clock, wait = -1;
        for (int i = 0; i < 60 * 300 && wait < 0; ++i) { c2.Step(1f / 60); if (c2.Walk(ws) == WalkAspect.Walk) wait = c2.Clock - pressed; }
        Check(wait > 0 && wait <= plan.CycleSeconds(true), "a press is served within one cycle", $"{wait:F1} s after a press at 20 s");
        Check(!c2.Requested(ws), "the press clears when the walk shows");
    }

    // ---- real paths -------------------------------------------------------

    struct P { public float s, x, z; }

    static List<P> Route()
    {
        var list = new List<P>();
        foreach (var line in File.ReadAllLines(Data("Route.csv")).Skip(1))
        {
            var r = line.Split(',');
            list.Add(new P { s = float.Parse(r[0]), x = float.Parse(r[1]), z = float.Parse(r[3]) });
        }
        return list;
    }

    static float SegDist(float px, float pz, float ax, float az, float bx, float bz)
    {
        float vx = bx - ax, vz = bz - az, l = vx * vx + vz * vz;
        float t = l > 0 ? Math.Clamp(((px - ax) * vx + (pz - az) * vz) / l, 0, 1) : 0;
        float dx = ax + t * vx - px, dz = az + t * vz - pz;
        return MathF.Sqrt(dx * dx + dz * dz);
    }

    static float PathDist(float px, float pz, float[] pts)
    {
        float d = float.MaxValue;
        for (int i = 0; i + 3 < pts.Length; i += 2) d = MathF.Min(d, SegDist(px, pz, pts[i], pts[i + 1], pts[i + 2], pts[i + 3]));
        return d;
    }

    /// <summary>Route station where the route polyline crosses a crossing line, or NaN.</summary>
    static float StationAcross(List<P> route, float[] line)
    {
        for (int i = 0; i + 1 < route.Count; ++i)
            for (int j = 0; j + 3 < line.Length; j += 2)
                if (Conflicts.Cross(route[i].x, route[i].z, route[i + 1].x, route[i + 1].z, line[j], line[j + 1], line[j + 2], line[j + 3]))
                    return route[i].s;
        return float.NaN;
    }

    static float Station(List<P> route, float x, float z)
    {
        float best = float.MaxValue, s = 0;
        foreach (var p in route) { float d = (p.x - x) * (p.x - x) + (p.z - z) * (p.z - z); if (d < best) { best = d; s = p.s; } }
        return s;
    }

    static void GtRoute()
    {
        var route = Route();
        var plan = AndelJunction.Plan();
        var head = AndelJunction.Heads.First(h => h.Id == "PlzenskaWestbound");
        var move = AndelJunction.Moves.First(m => m.Group == head.Id && m.Kind == "left");
        float sHead = Station(route, head.X, head.Z);
        float sEnd = Station(route, move.Points[^2], move.Points[^1]);
        float worst = route.Where(p => p.s >= sHead && p.s <= sEnd).Max(p => PathDist(p.x, p.z, move.Points));
        Check(worst < 2.5f, "GT route follows Plzeňská westbound > left through the junction",
            $"stations {sHead:F1}-{sEnd:F1} m, worst {worst:F2} m from the mapped path");
        var walks = AndelJunction.Crossings.Select(c => (c.Id, s: StationAcross(route, c.Points))).ToList();
        foreach (var w in walks) Console.WriteLine($"     route meets {w.Id} at {(float.IsNaN(w.s) ? "-" : w.s.ToString("F1") + " m")}");
        Check(walks.Count(w => !float.IsNaN(w.s)) == 2 && float.IsNaN(walks.First(w => w.Id == "WalkNorth").s),
            "GT route crosses the east and south walks, not the north one");
        int otherHeads = AndelJunction.Heads.Count(h => h.Id != head.Id && route.Any(p => (p.x - h.X) * (p.x - h.X) + (p.z - h.Z) * (p.z - h.Z) < 4));
        Check(otherHeads == 0, "no other head lies on the GT's line");

        // Kinematic driver on the route at assumed speeds: 13.9 m/s cruise
        // (50 km/h), 8 m/s through the turn, 3 m/s² comfortable braking, 2 m/s²
        // pulling away. At the start of amber the driver decides once: stop if
        // it can at 3 m/s², otherwise go on without slowing for the turn.
        int ws = plan.Index("WalkSouth"), we = plan.Index("WalkEast"), gt = plan.Index("PlzenskaWestbound");
        float sStop = sHead - 1f;  // stop just before the mapped signal node
        float sSouth = walks.First(w => w.Id == "WalkSouth").s, sEast = walks.First(w => w.Id == "WalkEast").s;
        foreach (var rate in new[] { 10f, 60f, 144f })
        {
            double maxWait = 0, total = 0, latest = 0; int runs = 0, unsafeEntries = 0, onWalk = 0, amberGo = 0, hard = 0;
            for (float offset = 0; offset < 150; offset += 3.7f)
            {
                var c = new SignalController(plan); c.Start();
                float dt = 1f / rate, s = 60, v = 13.9f; double stopped = 0, amberAt = -1;
                bool committed = false; var last = Aspect.Red;
                for (int i = 0; i < offset * rate; ++i) c.Step(dt);
                c.Request(ws);
                while (s < sEnd + 5 && stopped < 400)
                {
                    c.Step(dt);
                    var aspect = c.Vehicle(gt);
                    float toStop = sStop - s;
                    if (aspect == Aspect.Amber && last != Aspect.Amber)
                    {
                        amberAt = c.Clock;
                        committed = toStop >= 0 && v * v / (2 * 3f) > toStop;
                        if (committed) ++amberGo;
                    }
                    if (aspect == Aspect.Green) committed = false;
                    last = aspect;
                    bool mustStop = !committed && toStop >= 0 && aspect != Aspect.Green;
                    float limit = !committed && s > sStop - 15 && s < sEnd ? 8f : 13.9f;
                    float target = mustStop ? MathF.Min(limit, MathF.Sqrt(MathF.Max(0, 2 * 3f * (toStop - .2f)))) : limit;
                    float a = v < target ? 2f : -MathF.Min((v - target) / dt, 6f);
                    if (mustStop && toStop > .01f && v * v / (2 * toStop) > 3.5f) ++hard;
                    v = MathF.Max(0, MathF.Min(v < target ? target : v, v + a * dt));
                    float next = s + v * dt;
                    if (mustStop && next > sStop) { next = sStop; v = 0; }
                    if (s <= sStop && next > sStop && aspect != Aspect.Green)
                    {
                        // Entering after green: only acceptable inside amber plus all-red,
                        // before any conflicting group can show red-amber.
                        double late = c.Clock - amberAt;
                        latest = Math.Max(latest, late);
                        if (amberAt < 0 || late > plan.Timings.Amber + plan.Timings.AllRed) ++unsafeEntries;
                    }
                    if (v < .05f) stopped += dt;
                    s = next;
                    if ((MathF.Abs(s - sSouth) < 2 && c.Live(ws)) || (MathF.Abs(s - sEast) < 2 && c.Live(we))) ++onWalk;
                }
                maxWait = Math.Max(maxWait, stopped); total += stopped; ++runs;
            }
            Check(unsafeEntries == 0 && onWalk == 0, $"GT obeying the head never enters after the all-red or meets a live walk, {rate} Hz",
                $"{runs} start times, wait mean {total / runs:F1} s, max {maxWait:F1} s, {amberGo} amber go-ons entering by {latest:F2} s after amber");
            Check(hard == 0, $"stopping never needs more than 3.5 m/s² at {rate} Hz", $"{hard} steps over");
        }
    }

    static void TrafficLane()
    {
        string lane = null; var pts = new List<(float x, float z, bool crossing)>();
        foreach (var line in File.ReadAllLines(Data("Lanes.csv")).Skip(1))
        {
            if (line.StartsWith("@")) { lane = line.Split(',')[0]; continue; }
            if (lane != "@Radlická north junction") continue;
            var r = line.Split(',');
            pts.Add((float.Parse(r[0]), float.Parse(r[1]), r[4] == "1"));
        }
        var move = AndelJunction.Moves.First(m => m.Group == "RadlickaSouthbound" && m.Kind == "right");
        var inside = pts.Where(p => p.z < 5 && p.z > -15 && p.x > -235).ToList();
        float worst = inside.Max(p => PathDist(p.x, p.z, move.Points));
        Check(inside.Count > 5 && worst < 6f, "traffic lane 'Radlická north junction' is the Radlická southbound > right movement",
            $"{inside.Count} points, worst {worst:F2} m");
        var north = AndelJunction.Crossings.First(c => c.Id == "WalkNorth");
        var stops = pts.Where(p => p.crossing).ToList();
        float nearNorth = stops.Count == 0 ? float.MaxValue : stops.Min(p => PathDist(p.x, p.z, north.Points));
        Console.WriteLine($"     lane crossing points: {stops.Count}, nearest to the north walk {nearNorth:F2} m");
        var otherLanes = new HashSet<string>(); lane = null;
        foreach (var line in File.ReadAllLines(Data("Lanes.csv")).Skip(1))
        {
            if (line.StartsWith("@")) { lane = line.Split(',')[0]; continue; }
            var r = line.Split(','); float x = float.Parse(r[0]), z = float.Parse(r[1]);
            if ((x + 208) * (x + 208) + (z + 22) * (z + 22) < 30 * 30) otherLanes.Add(lane);
        }
        Check(otherLanes.Count == 1, "only one traffic lane uses the junction today", string.Join(", ", otherLanes));
    }

    static void Residents()
    {
        var lines = File.ReadAllLines(Data("Promenades.csv"));
        var head = lines[0].Split(',');
        int I(string n) => Array.IndexOf(head, n);
        int walkers = 0, crossCarriageway = 0, onCrossing = 0;
        foreach (var line in lines.Skip(1))
        {
            var r = line.Split(',');
            if (float.Parse(r[I("speed")]) <= 0) continue;
            float x0 = float.Parse(r[I("x0")]), z0 = float.Parse(r[I("z0")]), x1 = float.Parse(r[I("x1")]), z1 = float.Parse(r[I("z1")]);
            bool near = false;
            for (int k = 0; k <= 20; ++k)
            {
                float x = x0 + (x1 - x0) * k / 20f, z = z0 + (z1 - z0) * k / 20f;
                if ((x + 208) * (x + 208) + (z + 22) * (z + 22) < 45 * 45) near = true;
            }
            if (!near) continue;
            ++walkers;
            bool crosses = AndelJunction.Moves.Any(m =>
            {
                for (int j = 0; j + 3 < m.Points.Length; j += 2)
                    if (Conflicts.Cross(x0, z0, x1, z1, m.Points[j], m.Points[j + 1], m.Points[j + 2], m.Points[j + 3])) return true;
                return false;
            });
            if (crosses)
            {
                ++crossCarriageway;
                if (AndelJunction.Crossings.Any(c => PathDist((x0 + x1) / 2, (z0 + z1) / 2, c.Points) < 3)) ++onCrossing;
                Console.WriteLine($"     walker ({x0:F1}, {z0:F1}) > ({x1:F1}, {z1:F1}) crosses a mapped vehicle path");
            }
        }
        Check(walkers > 0, "residents' walks near the junction found", $"{walkers} moving residents within 45 m");
        Check(crossCarriageway == 0, "no resident walk crosses a signalled vehicle path, so none needs a walk light today",
            $"{crossCarriageway} cross, {onCrossing} on a mapped crossing");
    }

    static void Tram()
    {
        var track = new List<(float x, float z)>();
        foreach (var line in File.ReadAllLines(Data("Track.csv")).Skip(1))
        {
            var r = line.Split(','); track.Add((float.Parse(r[0]), float.Parse(r[1])));
        }
        var move = AndelJunction.Moves.First(m => m.Group == "RadlickaNorthbound" && m.Kind == "right");
        float x0 = move.Points[0], z0 = move.Points[1], x1 = move.Points[^2], z1 = move.Points[^1];
        // Track points between the head and the far side of the east walk.
        var inside = track.Where(p => p.z > z0 - 1 && p.x < x1 + 1 && PathDist(p.x, p.z, move.Points) < 10).ToList();
        float worst = inside.Count == 0 ? float.NaN : inside.Max(p => PathDist(p.x, p.z, move.Points));
        Check(inside.Count >= 10 && worst < 6f, "game tram track takes the Radlická northbound > right turn into Plzeňská",
            $"{inside.Count} track points, worst {worst:F2} m from the mapped road line (the rails curve inside it)");
        float head = track.Min(p => MathF.Sqrt((p.x - x0) * (p.x - x0) + (p.z - z0) * (p.z - z0)));
        Check(head < 2f, "the tram passes the Radlická northbound head", $"{head:F2} m from node 5395820612");
        foreach (var c in AndelJunction.Crossings)
        {
            bool crosses = false;
            for (int i = 0; i + 1 < track.Count && !crosses; ++i)
                for (int j = 0; j + 3 < c.Points.Length; j += 2)
                    if (Conflicts.Cross(track[i].x, track[i].z, track[i + 1].x, track[i + 1].z, c.Points[j], c.Points[j + 1], c.Points[j + 2], c.Points[j + 3]))
                    { crosses = true; break; }
            Console.WriteLine($"     tram track {(crosses ? "crosses" : "does not cross")} {c.Id}");
        }
    }

    static void Heads()
    {
        Console.WriteLine("     head                 osm node     x        z        travel  faces  lanes");
        foreach (var h in AndelJunction.Heads)
            Console.WriteLine($"     {h.Id,-20} {h.OsmNode,-11} {h.X,8:F2} {h.Z,8:F2} {h.TravelDeg,6:F1} {h.FacesDeg,6:F1}  {h.Lanes}");
    }
}
