using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Numerics;
using System.Reflection;
using PragueDrive;
using static System.MathF;

// LongWalk on the production district: what the walk-back guide does past
// 320 m today, and a staged route that hands over to the unchanged FootRoute.
// Replays steer like a player following the line; the game never walks the player.
static class Program
{
    static string Data(string name) => Path.Combine(AppContext.BaseDirectory, name);
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(Data("Ground.bytes")));
    static readonly FreeDriveMap Map = new FreeDriveMap(File.ReadAllText(Data("Route.csv")));
    static readonly string Steps = File.ReadAllText(Data("WalkSteps.csv"));
    static readonly Vector2[] Crossings = ReadCrossings(File.ReadAllText(Data("crossings.csv")));
    static readonly FootRoute Route = new FootRoute();
    static readonly LongWalk Long = new LongWalk(Crossings);
    static int failures;

    static void Check(bool ok, string message)
    {
        if (ok) return;
        Console.WriteLine("FAIL  " + message);
        ++failures;
    }

    static Vector2[] ReadCrossings(string csv)
    {
        var list = new List<Vector2>();
        var lines = csv.Split('\n');
        for (int i = 1; i < lines.Length; ++i)
        {
            var c = lines[i].Trim().Split(',');
            if (c.Length < 4) continue;
            list.Add(new Vector2(float.Parse(c[2], CultureInfo.InvariantCulture), float.Parse(c[3], CultureInfo.InvariantCulture)));
        }
        return list.ToArray();
    }

    static float Yaw(Vector2 f) => Atan2(f.X, f.Y) * (180 / PI);

    sealed class Scene
    {
        public readonly DriveModel Car = new DriveModel();
        public readonly StreetVehicles Vehicles = new StreetVehicles(
            new StreetTram(File.ReadAllText(Data("Track.csv"))), Ground, File.ReadAllText(Data("Lanes.csv")));
        public readonly StreetLife Crowd = new StreetLife(File.ReadAllText(Data("Promenades.csv")), Ground,
            File.ReadAllText(Data("Track.csv")));
        public readonly WalkModel Walk;
        public Scene()
        {
            Car.SetEnvironment(Ground.Sample);
            Car.SetObstacles(Ground.Obstacles);
            Car.SetMovingObstacles(Vehicles.Boxes);
            Walk = new WalkModel(Ground, Vehicles.Boxes, Crowd.Boxes, walkSteps: Steps);
        }

        public void Park(FreeDriveMap.Place p, bool crossover)
        {
            Walk.Reset();
            Car.Reset(p.X, p.Z, p.Yaw);
            UseCrossover(Car, crossover);
            Vehicles.MakeRoom(Car);
            Crowd.Reset(Car);
            if (!Walk.TryExit(Car)) throw new Exception($"Cannot leave the car at {p.X}, {p.Z}");
        }

        public Vector2 At => new Vector2(Walk.X, Walk.Z);
    }

    static readonly PropertyInfo IsCrossover = typeof(DriveModel).GetProperty("IsCrossover");
    static readonly MethodInfo SwitchVehicle = typeof(DriveModel).GetMethod("TrySwitchVehicle",
        BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public, null, Type.EmptyTypes, null);

    static void UseCrossover(DriveModel car, bool crossover)
    {
        if (IsCrossover == null || SwitchVehicle == null) { if (crossover) throw new Exception("No crossover on this base"); return; }
        if ((bool)IsCrossover.GetValue(car) == crossover) return;
        if (!(bool)SwitchVehicle.Invoke(car, null)) throw new Exception("Vehicle switch refused");
    }

    sealed class Case
    {
        public string Name;
        public FreeDriveMap.Place Car;
        public Vector2 Start;
        public Case(string name, FreeDriveMap.Place car, Vector2 start) { Name = name; Car = car; Start = start; }
    }

    static void Main(string[] args)
    {
        bool quick = Array.IndexOf(args, "--quick") >= 0;
        bool survey = Array.IndexOf(args, "--survey") >= 0;
        var scene = new Scene();
        var hill = new FlatPlan("Hill", File.ReadAllText(Data("HillPlan.csv")));
        var city = new FlatPlan("City", File.ReadAllText(Data("CityPlan.csv")));
        var tramLanding = TramVisit.Landings(destination: true)[0];
        var tramEnd = new Vector2(tramLanding.X, tramLanding.Z);
        var fotografie = new Vector2(-1.966f, 34.374f); // Fotografie street landing (Astra's #213 anchor)
        var gardenDoor = hill.Door + hill.Outward*.6f;
        var cityDoor = city.Door + city.Outward*.6f;
        var stairs = HillStairs(gardenDoor);
        var andel = Map.Starts[0];
        Console.WriteLine($"Crossings read: {Crossings.Length}. Anděl parking place ({andel.X:F2}, {andel.Z:F2}); " +
                          $"hill stairs probe ({stairs.X:F2}, {stairs.Y:F2})");

        var cases = new[]
        {
            new Case("Garden flat door → Anděl parking place", andel, gardenDoor),
            new Case("Hill stairs → Anděl parking place", andel, stairs),
            new Case("Anděl flat door → Na Konvářce", Map.Starts[3], cityDoor),
            new Case("Print shop (Fotografie) → Na Konvářce", Map.Starts[3], fotografie),
            new Case("Tram end → Pod Děvínem", Map.Starts[4], tramEnd),
            new Case("Garden flat door → Radlická", Map.Starts[1], gardenDoor),
        };

        if (Array.IndexOf(args, "--garden") >= 0)
        {
            Walk(scene, cases[0], true, 60);
            Lifecycle(scene, cases[0]);
            Environment.Exit(failures == 0 ? 0 : 1);
        }
        if (Array.IndexOf(args, "--survey-only") >= 0)
        {
            Survey(scene, andel);
            Environment.Exit(0);
        }
        Console.WriteLine("\n== Today: FootRoute alone ==");
        foreach (var c in cases)
            foreach (bool crossover in new[] { false, true })
                Today(scene, c, crossover);

        Console.WriteLine("\n== LongWalk, 48 leg tests a step ==");
        var results = new List<(Case c, bool crossover, Vector2[] points, int handover)>();
        foreach (var c in cases)
            foreach (bool crossover in new[] { false, true })
            {
                var r = Staged(scene, c, crossover);
                if (r != null) results.Add((c, crossover, r, Long.Handover));
            }

        Console.WriteLine("\n== Walk it: LongWalk line, then the production guide to the door ==");
        foreach (var (c, crossover, _, _) in results)
        {
            // Every case in both cars at 60 Hz; the first also at 30 and 144 Hz.
            int[] rates = quick || crossover || c != cases[0] ? new[] { 60 } : new[] { 30, 60, 144 };
            foreach (int hz in rates) Walk(scene, c, crossover, hz);
        }

        Console.WriteLine("\n== Classification ==");
        Direct(scene, andel, tramEnd);
        Synthetic();
        Budget(scene, cases[0]);
        Lifecycle(scene, cases[0]);
        if (survey) Survey(scene, andel);
        Console.WriteLine(failures == 0 ? "PASS  LongWalk" : $"FAIL  {failures} LongWalk checks");
        Environment.Exit(failures == 0 ? 0 : 1);
    }

    // A tread in WalkSteps.csv near the garden flat: the hill stairs.
    static Vector2 HillStairs(Vector2 near)
    {
        var lines = Steps.Split('\n');
        Vector2 best = default;
        float bestD = float.MaxValue;
        for (int i = 1; i < lines.Length; ++i)
        {
            var c = lines[i].Trim().Split(',');
            if (c.Length < 2) continue;
            var p = new Vector2(float.Parse(c[0], CultureInfo.InvariantCulture), float.Parse(c[1], CultureInfo.InvariantCulture));
            float d = Vector2.Distance(p, near);
            if (d > 15 && d < bestD) { bestD = d; best = p; }
        }
        return best;
    }

    static long Window(Vector2 at, WalkModel w)
    {
        Vector2 l = w.DoorLanding(-1), r = w.DoorLanding(1);
        Vector2 low = Vector2.Min(at, Vector2.Min(l, r)) - new Vector2(FootRoute.Margin);
        Vector2 high = Vector2.Max(at, Vector2.Max(l, r)) + new Vector2(FootRoute.Margin);
        return ((long)Ceiling((high.X - low.X) / FootRoute.Spacing) + 1) * ((long)Ceiling((high.Y - low.Y) / FootRoute.Spacing) + 1);
    }

    static void Today(Scene scene, Case c, bool crossover)
    {
        scene.Park(c.Car, crossover);
        scene.Walk.Arrive(scene.Car, c.Start, 0);
        var result = Route.Plan(scene.Walk);
        float d = Vector2.Distance(c.Start, scene.Walk.ParkedCentre);
        Console.WriteLine($"{c.Name} ({(crossover ? "crossover" : "GT")}): {d:F0} m straight, window {Window(c.Start, scene.Walk):N0} cells " +
                          $"(limit {FootRoute.MaxCells:N0}) → FootRoute {result}; map says \"{(result == FootRouteResult.TooFar ? "Too far to route. Follow P." : "No walking route. Follow P.")}\"");
        Check(result == FootRouteResult.TooFar, c.Name + " was expected beyond FootRoute today");
    }

    static Vector2[] Staged(Scene scene, Case c, bool crossover)
    {
        string name = $"{c.Name} ({(crossover ? "crossover" : "GT")})";
        scene.Park(c.Car, crossover);
        scene.Walk.Arrive(scene.Car, c.Start, 0);
        Long.Plan(scene.Walk); // warm the JIT
        var clock = Stopwatch.StartNew();
        long bytes = GC.GetAllocatedBytesForCurrentThread();
        var result = Long.Plan(scene.Walk);
        bytes = GC.GetAllocatedBytesForCurrentThread() - bytes;
        double ms = clock.Elapsed.TotalMilliseconds;
        float straight = Vector2.Distance(c.Start, scene.Walk.ParkedCentre);
        Console.WriteLine($"{name}: {result} at {Long.Spacing:F1} m, {Long.Count} points, {Long.Length:F0} m (straight {straight:F0} m, ×{Long.Length/Max(1, straight):F2}), " +
                          $"handover at point {Long.Handover} of {Long.Count}, {Long.CoarseExpanded}+{Long.Expanded} nodes, {Long.LegTests} leg tests, {ms:F0} ms, {bytes} B");
        Check(result == LongWalkResult.Staged, name + " gave " + result);
        if (result != LongWalkResult.Staged) return null;
        Check(bytes == 0, name + " allocated");
        Check(Long.Handover > 0, name + " has no handover point");
        var first = new Vector2[Long.Count];
        Long.CopyTo(first);
        // Every published leg is walkable again on its own, from the walker's level.
        float h = scene.Walk.GroundY;
        bool walkable = true;
        for (int i = 1; i < first.Length && walkable; ++i) walkable = scene.Walk.Walkable(first[i-1], first[i], ref h);
        Check(walkable, name + " published a leg that does not pass Walkable");
        // Road share along the route and the legs that cross a road away from a mapped crossing.
        float road = 0, offCrossing = 0;
        for (int i = 1; i < first.Length; ++i)
        {
            float l = Vector2.Distance(first[i-1], first[i]);
            int n = Math.Max(1, (int)(l / .5f));
            for (int k = 0; k < n; ++k)
            {
                var p = Vector2.Lerp(first[i-1], first[i], (k + .5f) / n);
                if (scene.Walk.KindAt(p) != DriveSurfaceKind.Asphalt) continue;
                road += l / n;
                bool near = false;
                foreach (var x in Crossings) near |= Vector2.Distance(p, x) <= LongWalk.CrossingRadius;
                if (!near) offCrossing += l / n;
            }
        }
        Console.WriteLine($"  on asphalt {road:F0} m, of which {offCrossing:F0} m away from a mapped crossing");
        // Incremental in 48-leg-test steps gives the same points.
        scene.Walk.Arrive(scene.Car, c.Start, 0);
        int steps = 0, slow = 0;
        double worst = 0;
        float progress = 0;
        bytes = GC.GetAllocatedBytesForCurrentThread();
        var r = Long.Begin(scene.Walk);
        while (r == LongWalkResult.Running)
        {
            clock.Restart();
            r = Long.Step(48);
            double t = clock.Elapsed.TotalMilliseconds;
            worst = Math.Max(worst, t);
            if (t > 2) ++slow;
            ++steps;
            if (Long.Progress + 1e-6f < progress) { Check(false, name + " progress went backwards"); break; }
            progress = Long.Progress;
            if (r == LongWalkResult.Running && Long.Count != 0) { Check(false, name + " showed points before finishing"); break; }
        }
        bytes = GC.GetAllocatedBytesForCurrentThread() - bytes;
        bool same = r == result && Long.Count == first.Length;
        for (int i = 0; same && i < first.Length; ++i) same = Long[i] == first[i];
        Check(same, name + " incremental plan differs");
        Check(bytes == 0, name + " incremental plan allocated");
        Console.WriteLine($"  incremental: {steps} steps of 48 leg tests ({steps/60.0:F1} s at one step a frame, 60 Hz), slowest {worst:F2} ms, {slow} over 2 ms, {bytes} B");
        return first;
    }

    // Follow the staged line with live traffic and residents. Once FootRoute
    // can plan, request the production guide and follow it to the door.
    static void Walk(Scene scene, Case c, bool crossover, int hz)
    {
        string name = $"{c.Name} ({(crossover ? "crossover" : "GT")}) {hz} Hz";
        scene.Park(c.Car, crossover);
        scene.Walk.Arrive(scene.Car, c.Start, Yaw(scene.Walk.ParkedCentre - c.Start));
        var walk = scene.Walk;
        var guide = new WalkBackGuide();
        var rng = new Random(hz);
        Long.Clear();
        float time = 0, longTime = 0, handoverAt = -1;
        int replans = 0, version = -1, frames = 0, planFrames = 0, sidesteps = 0, towardP = 0;
        float aside = 0, side = 1;
        bool handed = false, entered = false;
        float stuckFor = 0, walked = 0;
        Vector2 last = scene.At;
        while (time < 3000)
        {
            float dt = (1f / hz) * (.7f + .6f * (float)rng.NextDouble());
            Vector2 aim = default;
            bool final = false;
            if (!handed)
            {
                // The walk-back guide's walking slices: up to 12 × 16 leg tests a frame. The guide
                // also stops at 1 ms; that clock is left out here so the replay is repeatable.
                Long.Update(walk, 16);
                for (int k = 1; k < 12 && Long.Planning; ++k) Long.Step(16);
                if (Long.Planning) ++planFrames;
                if (Long.Version != version) { if (version >= 0) ++replans; version = Long.Version; }
                if (Long.Result == LongWalkResult.Direct || LongWalk.DirectFits(walk))
                {
                    handed = true;
                    handoverAt = Vector2.Distance(scene.At, walk.ParkedCentre);
                    longTime = time;
                    Long.Cancel();
                    Check(guide.Request(walk, scene.Car), name + " could not request the production guide");
                    continue;
                }
                if (Long.Count > 0) aim = Long[Long.Track(scene.At, .6f)] - scene.At;
                // No line (a failed plan): walk toward P like a player, which also lets a retry start from a new place.
                else if (!Long.Planning && Long.Result != LongWalkResult.Running) { aim = walk.ParkedCentre - scene.At; ++towardP; }
            }
            else
            {
                guide.Step(walk, scene.Car, street: true, pausedMap: false, dt);
                var route = guide.Route;
                if (!guide.Planning && route.Count == 0 && route.Result != FootRouteResult.Found)
                {
                    Check(false, $"{name}: production guide gave {route.Result} {Vector2.Distance(scene.At, walk.ParkedCentre):F0} m from the car");
                    break;
                }
                if (route.Count > 0)
                {
                    int next = route.Next;
                    aim = route[next] - scene.At;
                    final = next == route.Count - 1;
                    if (final && aim.Length() < .15f && walk.CanEnter) { walked = walk.Distance; entered = walk.TryEnter(); break; }
                }
            }
            // Pinned for 6 s (a resident or car on the line, or against the walker): step aside like a player would.
            if (stuckFor > 6 && aim != default)
            {
                if (aside <= 0) { aside = 1.2f; ++sidesteps; side = -side; }
            }
            if (aside > 0)
            {
                aside -= dt;
                aim = new Vector2(-aim.Y, aim.X) * side;
                if (aside <= 0) stuckFor = 0;
            }
            scene.Vehicles.Step(scene.Car, dt, walk.Body);
            float axis = aim == default ? 0 : Min(1, aim.Length() * (final ? 2.4f : 4));
            walk.Step(dt, axis, 0, false, aim == default ? 0 : Yaw(aim) - walk.Yaw, 0);
            scene.Crowd.Step(scene.Car, dt, walk.Body);
            time += dt;
            ++frames;
            stuckFor = Vector2.Distance(scene.At, last) > .5f || (!handed && Long.Planning) || (handed && guide.Planning) ? 0 : stuckFor + dt;
            if (stuckFor == 0) last = scene.At;
            if (stuckFor > 60)
            {
                float hh = walk.GroundY;
                var nx = handed ? (guide.Route.Count > 0 ? guide.Route[guide.Route.Next] : scene.At) : (Long.Count > 0 ? Long[Long.Next] : scene.At);
                bool stat = walk.Walkable(scene.At, nx, ref hh), live = walk.LiveClear(scene.At, nx);
                Check(false, $"{name}: no progress for 60 s at ({scene.At.X:F1}, {scene.At.Y:F1}), next ({nx.X:F1}, {nx.Y:F1}) static {stat} live {live}, handed {handed}");
                break;
            }
        }
        if (!entered)
        {
            // What holds the walker: nearest resident and vehicle box, and which 1 m steps are open.
            float res = float.MaxValue, veh = float.MaxValue;
            foreach (var b in scene.Crowd.Boxes) res = Min(res, Vector2.Distance(new Vector2(b.X, b.Z), scene.At));
            foreach (var b in scene.Vehicles.Boxes) veh = Min(veh, Vector2.Distance(new Vector2(b.X, b.Z), scene.At));
            int open = 0, live = 0;
            for (int k = 0; k < 8; ++k)
            {
                var d = new Vector2(Cos(k*PI/4), Sin(k*PI/4));
                float hh = walk.GroundY;
                if (walk.Walkable(scene.At, scene.At + d, ref hh)) ++open;
                if (walk.LiveClear(scene.At, scene.At + d)) ++live;
            }
            Console.WriteLine($"  held at ({scene.At.X:F2}, {scene.At.Y:F2}) result {Long.Result}: nearest resident centre {res:F2} m, vehicle {veh:F2} m; " +
                              $"1 m steps open {open}/8 static, {live}/8 live");
        }
        Check(entered, $"{name}: did not get in (handed over {handed}, {time:F0} s)");
        Console.WriteLine($"{name}: {planFrames} frames planning, long line {longTime:F0} s, {replans} replans, {sidesteps} side steps, {towardP} frames toward P, handover {handoverAt:F0} m from the car, " +
                          $"total {time:F0} s, {walked:F0} m walked, {frames} frames, entered={entered}");
    }

    static void Direct(Scene scene, FreeDriveMap.Place andel, Vector2 tramEnd)
    {
        scene.Park(andel, false);
        scene.Walk.Arrive(scene.Car, tramEnd, 0);
        var r = Long.Plan(scene.Walk);
        Check(r == LongWalkResult.Direct && Long.Count == 0 && Long.LegTests == 0, "Short return was not left to FootRoute: " + r);
        Check(Route.Plan(scene.Walk) == FootRouteResult.Found, "FootRoute short return failed");
        Console.WriteLine($"Tram end → Anděl parking place: LongWalk {r} (0 leg tests), FootRoute {Route.Result} {Route.Length:F0} m, unchanged");
        scene.Walk.Reset();
        Check(Long.Plan(scene.Walk) == LongWalkResult.NotWalking, "Planned while driving");
        // A start inside a large building.
        scene.Park(Map.Starts[3], false);
        Vector2 inside = default;
        float size = 0;
        foreach (var b in Ground.Obstacles)
        {
            float d = Vector2.Distance(new Vector2(b.X, b.Z), scene.Walk.ParkedCentre);
            if (d > 400 && d < 900 && b.HalfWidth*b.HalfLength > size) { inside = new Vector2(b.X, b.Z); size = b.HalfWidth*b.HalfLength; }
        }
        scene.Walk.Arrive(scene.Car, inside, 0);
        r = Long.Plan(scene.Walk);
        Check(r == LongWalkResult.StartBlocked && Long.Count == 0, "Start inside a building gave " + r);
        Console.WriteLine($"Start inside a building ({inside.X:F0}, {inside.Y:F0}): {r}, no points");
    }

    // Flat test ground with one walled yard 500 m from the car. Sealed, it is a
    // true disconnect. With a gap, the coarse lattice may miss it and the fine
    // lattice must find it.
    static void Synthetic()
    {
        DriveSurface Flat(float x, float z) => new DriveSurface(0, DriveSurfaceKind.Sidewalk);
        foreach (float gap in new[] { 0f, 1.2f, 1.8f, 2.4f })
        {
            int coarse = 0, fine = 0, missed = 0, offsets = gap == 0 ? 1 : 12;
            for (int g = 0; g < offsets; ++g)
            {
                var walls = Yard(0, -1500, 10, gap, g*.3f);
                var car = new DriveModel();
                car.SetEnvironment(Flat);
                car.SetObstacles(walls);
                car.Reset(0, -1000, 0);
                var walk = new WalkModel(Flat, walls);
                walk.Arrive(car, new Vector2(.4f, -1500.3f), 0);
                var r = Long.Plan(walk);
                if (gap == 0)
                {
                    Check(r == LongWalkResult.Exhausted && Long.FineTried, "Sealed yard gave " + r);
                    Console.WriteLine($"Sealed yard 500 m from the car: {r}, coarse {Long.CoarseExpanded} + fine {Long.Expanded} nodes, fine tried {Long.FineTried}");
                    continue;
                }
                if (r != LongWalkResult.Staged) { ++missed; continue; }
                if (Long.Spacing == LongWalk.Coarse) ++coarse; else ++fine;
                float h = walk.GroundY;
                bool ok = true;
                for (int i = 1; i < Long.Count && ok; ++i) ok = walk.Walkable(Long[i-1], Long[i], ref h);
                Check(ok, $"Gate {gap} m route has an unwalkable leg");
            }
            if (gap == 0) continue;
            Console.WriteLine($"Yard with a {gap:F1} m gate at 12 offsets 0.3 m apart: coarse lattice {coarse}, fine lattice {fine}, missed {missed}");
            if (gap >= 2.4f) Check(missed == 0, $"A {gap} m gate was missed");
        }
    }

    static DriveObstacle[] Yard(float cx, float cz, float half, float gap, float offset)
    {
        const float t = .2f;
        var list = new List<DriveObstacle>
        {
            new DriveObstacle(cx - half - t, cz - half - t, cx - half + t, cz + half + t),
            new DriveObstacle(cx + half - t, cz - half - t, cx + half + t, cz + half + t),
            new DriveObstacle(cx - half - t, cz - half - t, cx + half + t, cz - half + t),
        };
        float z = cz + half;
        if (gap <= 0) list.Add(new DriveObstacle(cx - half - t, z - t, cx + half + t, z + t));
        else
        {
            float g0 = cx + offset - gap/2, g1 = cx + offset + gap/2;
            list.Add(new DriveObstacle(cx - half - t, z - t, g0, z + t));
            list.Add(new DriveObstacle(g1, z - t, cx + half + t, z + t));
        }
        return list.ToArray();
    }

    static void Budget(Scene scene, Case c)
    {
        var tight = new LongWalk(Crossings, maxExpansions: 4000);
        scene.Park(c.Car, false);
        scene.Walk.Arrive(scene.Car, c.Start, 0);
        var r = tight.Plan(scene.Walk);
        float from = Vector2.Distance(c.Start, scene.Walk.DoorLanding(-1));
        Console.Write($"{c.Name} with a 4,000-node budget: {r}");
        Check(r == LongWalkResult.Partial || r == LongWalkResult.OverBudget, "Tight budget gave " + r);
        if (r == LongWalkResult.Partial)
        {
            var end = tight[tight.Count - 1];
            float to = Min(Vector2.Distance(end, scene.Walk.DoorLanding(-1)), Vector2.Distance(end, scene.Walk.DoorLanding(1)));
            float h = scene.Walk.GroundY;
            bool ok = true;
            for (int i = 1; i < tight.Count && ok; ++i) ok = scene.Walk.Walkable(tight[i-1], tight[i], ref h);
            Check(ok, "Partial path has an unwalkable leg");
            Check(from - to >= LongWalk.PartialGain, "Partial path does not get closer");
            Check(tight.Side == 0, "Partial path claims a door");
            Console.Write($", {tight.Count} points, {tight.Length:F0} m, ends {to:F0} m from a door (start {from:F0} m)");
        }
        Console.WriteLine();
        var none = new LongWalk(Crossings, maxExpansions: 3);
        r = none.Plan(scene.Walk);
        Check(r == LongWalkResult.OverBudget && none.Count == 0, "3-node budget gave " + r);
        Console.WriteLine($"Same start with a 3-node budget: {r}, no points");
    }

    static void Lifecycle(Scene scene, Case c)
    {
        Lifecycle(scene, c, out _);
        Lifecycle(scene, c, out long bytes);
        Check(bytes == 0, "Lifecycle allocated");
        long heap = Math.Min(LongWalk.DefaultExpansions*8L, LongWalk.MaxCells*4L) + 16;
        long memory = LongWalk.MaxCells * 17L + heap * 8 + 4096L*12 + LongWalk.MaxPoints*8L;
        Console.WriteLine($"No restart for a 3 m nudge, restart after 13 m, cancel: ok, {bytes} B on the second pass. Fixed buffers {memory / 1048576.0:F1} MiB (FootRoute keeps its own).");
    }

    static void Lifecycle(Scene scene, Case c, out long bytes)
    {
        scene.Park(c.Car, false);
        scene.Walk.Arrive(scene.Car, c.Start, 0);
        Long.Clear();
        bytes = GC.GetAllocatedBytesForCurrentThread();
        Long.Update(scene.Walk, 48);
        int v = Long.Version;
        for (int i = 0; i < 20; ++i) Long.Update(scene.Walk, 48);
        bytes = GC.GetAllocatedBytesForCurrentThread() - bytes;
        Check(Long.Version == v && Long.Planning, "Plan restarted without a move");
        scene.Walk.Arrive(scene.Car, c.Start + new Vector2(3, 0), 0);
        long more = GC.GetAllocatedBytesForCurrentThread();
        Long.Update(scene.Walk, 48);
        Check(Long.Version == v, "Plan restarted after a 3 m nudge");
        scene.Walk.Arrive(scene.Car, c.Start + new Vector2(13, 0), 0);
        Long.Update(scene.Walk, 48);
        Check(Long.Version == v + 1, "Plan did not restart after a 13 m move");
        int frames = 0;
        while (Long.Planning && frames++ < 200000) Long.Update(scene.Walk, 48);
        var restarted = Long.Result;
        Long.Cancel();
        bytes += GC.GetAllocatedBytesForCurrentThread() - more;
        Check(restarted == LongWalkResult.Staged, "Restarted plan gave " + restarted);
        Check(Long.Count == 0 && Long.Result != LongWalkResult.Staged, "Cancel left points");
    }

    // Every 120 m over the district: what the guide can do with the car at the Anděl parking place.
    static void Survey(Scene scene, FreeDriveMap.Place car)
    {
        var counts = new Dictionary<string, int>();
        var rows = new List<string> { "x,z,straight_m,result,spacing_m,length_m,ms" };
        scene.Park(car, false);
        for (float z = FreeDriveMap.South + 60; z < FreeDriveMap.North; z += 120)
        for (float x = FreeDriveMap.West + 60; x < FreeDriveMap.East; x += 120)
        {
            var at = new Vector2(x, z);
            scene.Walk.Arrive(scene.Car, at, 0);
            var clock = Stopwatch.StartNew();
            var r = Long.Plan(scene.Walk);
            string key = r == LongWalkResult.Direct ? (Route.Plan(scene.Walk) == FootRouteResult.Found ? "Direct/Found" : "Direct/" + Route.Result) : r.ToString();
            counts[key] = counts.TryGetValue(key, out int n) ? n + 1 : 1;
            rows.Add(FormattableString.Invariant(
                $"{x:F0},{z:F0},{Vector2.Distance(at, scene.Walk.ParkedCentre):F0},{key},{Long.Spacing:F1},{Long.Length:F0},{clock.Elapsed.TotalMilliseconds:F0}"));
        }
        foreach (var kv in counts) Console.WriteLine($"Survey {kv.Key}: {kv.Value}");
        File.WriteAllLines(Path.Combine(AppContext.BaseDirectory, "survey.csv"), rows);
        Console.WriteLine("Survey rows written to survey.csv in the build folder");
    }
}
