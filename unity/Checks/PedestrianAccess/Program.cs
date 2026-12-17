using System;
using System.Collections.Generic;
using System.IO;
using System.Numerics;
using System.Text.Json;
using PragueDrive;
using static System.MathF;

// Reachability evidence on foot. Every walk uses the baked district surface,
// the static collision rectangles in Ground.bytes and the runtime WalkModel.
// A planner looks for a safe route first. WalkModel then follows it at 60 Hz
// with ordinary forward input and mouse yaw only. Nothing moves the walker
// between frames. Moving traffic, the tram and residents are not included.
//
// Building outlines: Tools/Smichov/data/buildings.json,
// © OpenStreetMap contributors via Protomaps, ODbL 1.0.
static class PedestrianAccess
{
    const int Hz = 60;
    const float Dt = 1f / Hz;
    const float Walker = .28f;           // WalkModel half size of the square footprint.
    const float Margin = .22f;           // Extra planning clearance from walls and boxes.
    const float Grid = .4f;              // Planning resolution in metres.
    const float WalkSpeed = 1.68f;       // WalkModel walking speed without sprint.
    const float MinWalk = 20;            // Required metres along the path before turning back.
    const float BoxCell = 4;

    static string Data(string name) => Path.Combine(AppContext.BaseDirectory, name);
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(Data("Ground.bytes")));
    static readonly FreeDriveMap Map = new FreeDriveMap(File.ReadAllText(Data("Route.csv")));
    static readonly Dictionary<(int, int), List<int>> Boxes = new Dictionary<(int, int), List<int>>();
    static readonly List<(string Id, Vector2[] Ring)> Houses = new List<(string, Vector2[])>();
    static readonly List<string> Failures = new List<string>();
    static readonly List<string> Observations = new List<string>();

    static void Main()
    {
        Load();
        Starts();
        Diagnostics();
        Stroupeznickeho();
        PodDevinem();
        Edges();
        foreach (var o in Observations) Console.WriteLine("NOTE  " + o);
        if (Failures.Count == 0)
        {
            Console.WriteLine("PASS  Pedestrian access: six starts, Stroupežnického, Pod Děvínem and four map edges");
            return;
        }
        foreach (var f in Failures) Console.WriteLine("FAIL  " + f);
        Environment.Exit(1);
    }

    // ---------------------------------------------------------------- data

    static void Load()
    {
        for (int i = 0; i < Ground.Obstacles.Length; ++i)
        {
            var b = Ground.Obstacles[i];
            float r = b.HalfWidth + b.HalfLength + Walker + Margin + .1f;
            for (int x = BoxKey(b.X - r); x <= BoxKey(b.X + r); ++x)
            for (int z = BoxKey(b.Z - r); z <= BoxKey(b.Z + r); ++z)
            {
                if (!Boxes.TryGetValue((x, z), out var list)) Boxes.Add((x, z), list = new List<int>());
                list.Add(i);
            }
        }
        using var doc = JsonDocument.Parse(File.ReadAllText(Data("buildings.json")));
        foreach (var e in doc.RootElement.EnumerateArray())
        {
            if (e.GetProperty("kind").GetString() != "building") continue;
            var flat = new List<float>();
            foreach (var v in e.GetProperty("outline").EnumerateArray()) flat.Add(v.GetSingle());
            var ring = new Vector2[flat.Count / 2];
            for (int i = 0; i < ring.Length; ++i) ring[i] = new Vector2(flat[2 * i], flat[2 * i + 1]);
            Houses.Add((e.GetProperty("id").GetString(), ring));
        }
        Check(Ground.Obstacles.Length > 1000 && Houses.Count > 600 && Map.Starts.Count == 6,
            $"Unexpected data: {Ground.Obstacles.Length} boxes, {Houses.Count} outlines, {Map.Starts.Count} starts");
        Console.WriteLine($"DATA  {Ground.TriangleCount} surface triangles, {Ground.Obstacles.Length} static boxes, " +
                          $"{Houses.Count} OSM building outlines, {Map.Starts.Count} starts");
    }

    static int BoxKey(float v) => (int)Floor(v / BoxCell);

    static bool Check(bool ok, string message)
    {
        if (!ok) Failures.Add(message);
        return ok;
    }

    // Static overlap check, independent of WalkModel's swept trace.
    static bool Hits(Vector2 p, float half, in DriveObstacle b)
    {
        if (b.HalfWidth <= 0 || b.HalfLength <= 0) return false;
        float dx = p.X - b.X, dz = p.Y - b.Z;
        float c = Abs(b.C), s = Abs(b.S);
        return Abs(dx) < half + c * b.HalfWidth + s * b.HalfLength &&
               Abs(dz) < half + s * b.HalfWidth + c * b.HalfLength &&
               Abs(dx * b.C - dz * b.S) < b.HalfWidth + (c + s) * half &&
               Abs(dx * b.S + dz * b.C) < b.HalfLength + (c + s) * half;
    }

    // Gap between the walker square and a box, from the centre distance.
    static float Clearance(Vector2 p, in DriveObstacle b)
    {
        float dx = p.X - b.X, dz = p.Y - b.Z;
        float u = dx * b.C - dz * b.S, v = dx * b.S + dz * b.C;
        float ou = Max(0, Abs(u) - b.HalfWidth), ov = Max(0, Abs(v) - b.HalfLength);
        return Sqrt(ou * ou + ov * ov) - Walker;
    }

    static (float Gap, int Index) NearestBox(Vector2 p)
    {
        float best = float.MaxValue;
        int index = -1;
        if (Boxes.TryGetValue((BoxKey(p.X), BoxKey(p.Y)), out var list))
            foreach (int i in list)
            {
                float g = Clearance(p, Ground.Obstacles[i]);
                if (g < best) { best = g; index = i; }
            }
        return (best, index);
    }

    static bool Blocked(Vector2 p, float half, in DriveObstacle car)
    {
        if (Hits(p, half, car)) return true;
        if (Boxes.TryGetValue((BoxKey(p.X), BoxKey(p.Y)), out var list))
            foreach (int i in list)
                if (Hits(p, half, Ground.Obstacles[i])) return true;
        return false;
    }

    static float Height(Vector2 p) => Ground.Sample(p.X, p.Y).Height;

    static bool Safe(DriveSurfaceKind k) =>
        k == DriveSurfaceKind.Sidewalk || k == DriveSurfaceKind.Grass || k == DriveSurfaceKind.Gravel;

    static bool Safe(Vector2 p) => Safe(Ground.Sample(p.X, p.Y).Kind);

    // ------------------------------------------------------------- planner

    // Stricter than WalkModel footing: a wider ring of samples, a lower
    // relief limit and extra clearance around every box.
    static bool Standable(Vector2 p, in DriveObstacle car)
    {
        if (FreeDriveMap.EdgeDistance(p.X, p.Y) < 2.3f) return false;
        if (Blocked(p, Walker + Margin, car)) return false;
        float h = Height(p), lo = h, hi = h;
        for (int i = 0; i < 8; ++i)
        {
            float a = i * PI / 4;
            float y = Height(p + new Vector2(Cos(a), Sin(a)) * .32f);
            lo = Min(lo, y);
            hi = Max(hi, y);
        }
        return hi - lo <= .26f;
    }

    static bool Link(Vector2 a, Vector2 b, in DriveObstacle car)
    {
        int n = Math.Max(1, (int)Ceiling(Vector2.Distance(a, b) / .08f));
        float level = Height(a);
        for (int i = 1; i <= n; ++i)
        {
            Vector2 p = Vector2.Lerp(a, b, i / (float)n);
            float h = Height(p);
            if (Abs(h - level) > .18f) return false;
            level = h;
            if ((i % 3 == 0 || i == n) && !Standable(p, car)) return false;
        }
        return true;
    }

    sealed class Plan
    {
        public List<Vector2> Points = new List<Vector2>();
        public float Length, RoadMetres;
        public int Expanded;
    }

    // Dijkstra on a lazily evaluated grid. Carriageway metres cost four
    // times as much as pavement, verge or gravel, so crossings stay short.
    static Plan Search(Vector2 start, DriveObstacle car, float radius,
                       Func<Vector2, float, bool> goal, int budget = 400000)
    {
        var plan = new Plan();
        var origin = new Vector2(Round(start.X / Grid) * Grid, Round(start.Y / Grid) * Grid);
        var cost = new Dictionary<(int, int), float>();
        var length = new Dictionary<(int, int), float>();
        var from = new Dictionary<(int, int), (int, int)>();
        var standable = new Dictionary<(int, int), bool>();
        var queue = new PriorityQueue<(int, int), float>();
        Vector2 At((int X, int Z) k) => origin + new Vector2(k.X, k.Z) * Grid;
        bool Ok((int, int) k)
        {
            if (!standable.TryGetValue(k, out bool ok))
                standable[k] = ok = Vector2.Distance(At(k), start) <= radius && Standable(At(k), car);
            return ok;
        }

        // Seed with the grid nodes directly reachable from the landing.
        for (int x = -2; x <= 2; ++x)
        for (int z = -2; z <= 2; ++z)
        {
            var k = (x, z);
            if (!Ok(k) || !Link(start, At(k), car)) continue;
            float d = Vector2.Distance(start, At(k));
            cost[k] = d; length[k] = d; from[k] = (int.MinValue, 0);
            queue.Enqueue(k, d);
        }
        (int, int)? found = null;
        while (queue.TryDequeue(out var k, out float c))
        {
            if (c > cost[k]) continue;
            if (++plan.Expanded > budget) break;
            if (goal(At(k), length[k])) { found = k; break; }
            for (int dx = -1; dx <= 1; ++dx)
            for (int dz = -1; dz <= 1; ++dz)
            {
                if (dx == 0 && dz == 0) continue;
                var n = (k.Item1 + dx, k.Item2 + dz);
                if (!Ok(n)) continue;
                float step = Grid * ((dx != 0 && dz != 0) ? Sqrt(2) : 1);
                float nc = c + step * (Safe((At(k) + At(n)) * .5f) ? 1 : 4);
                if (cost.TryGetValue(n, out float old) && old <= nc) continue;
                if (!Link(At(k), At(n), car)) continue;
                cost[n] = nc; length[n] = length[k] + step; from[n] = k;
                queue.Enqueue(n, nc);
            }
        }
        if (found == null) return plan;
        var path = new List<Vector2>();
        for (var k = found.Value; k.Item1 != int.MinValue; k = from[k]) path.Add(At(k));
        path.Add(start);
        path.Reverse();
        plan.Points = Smooth(path, car);
        for (int i = 1; i < plan.Points.Count; ++i)
        {
            float d = Vector2.Distance(plan.Points[i - 1], plan.Points[i]);
            plan.Length += d;
            if (!Safe((plan.Points[i - 1] + plan.Points[i]) * .5f)) plan.RoadMetres += d;
        }
        return plan;
    }

    // Shortcut grid corners only where the straight leg also passes the
    // clearance test and does not add carriageway.
    static List<Vector2> Smooth(List<Vector2> path, in DriveObstacle car)
    {
        var result = new List<Vector2> { path[0] };
        int i = 0;
        while (i < path.Count - 1)
        {
            int j = Math.Min(path.Count - 1, i + 12);
            while (j > i + 1 && !(Link(path[i], path[j], car) && NoNewRoad(path, i, j))) --j;
            result.Add(path[j]);
            i = j;
        }
        return result;
    }

    static bool NoNewRoad(List<Vector2> path, int i, int j)
    {
        for (int k = i; k <= j; ++k) if (!Safe(path[k])) return true;
        int n = Math.Max(1, (int)Ceiling(Vector2.Distance(path[i], path[j]) / .2f));
        for (int k = 0; k <= n; ++k)
            if (!Safe(Vector2.Lerp(path[i], path[j], k / (float)n))) return false;
        return true;
    }

    // ------------------------------------------------------------- walking

    sealed class Trace
    {
        public float Metres, MaxStep, MinClearance = float.MaxValue, RoadMetres, MaxRise;
        public string Error;
    }

    static Vector2 Position(WalkModel w) => new Vector2(w.X, w.Z);

    static string Describe(Vector2 p)
    {
        var near = NearestBox(p);
        string box = near.Index < 0 ? "no box within 4 m" :
            $"{near.Gap:F2} m to box #{near.Index} at ({Ground.Obstacles[near.Index].X:F1}, {Ground.Obstacles[near.Index].Z:F1})";
        var s = Ground.Sample(p.X, p.Y);
        return $"ground {s.Height:F2} m {s.Kind}, {box}, edge {FreeDriveMap.EdgeDistance(p.X, p.Y):F1} m";
    }

    // Follow the planned polyline with forward input and mouse yaw. Each
    // frame is inspected for jumps, overlap, ground contact and the edge.
    static Trace Follow(WalkModel walk, DriveModel gt, DriveObstacle car, IList<Vector2> path,
                        string label, Action<Vector2> visit = null)
    {
        var t = new Trace();
        int target = 1, lastProgress = 0;
        float bestGap = float.MaxValue;
        float parkedX = gt.X, parkedZ = gt.Z, parkedYaw = gt.Yaw;
        Vector2 previous = Position(walk);
        float previousGround = walk.GroundY;
        for (int frame = 0; frame < 300 * Hz; ++frame)
        {
            var here = Position(walk);
            while (target < path.Count - 1 && Vector2.Distance(here, path[target]) < .45f)
            {
                ++target; bestGap = float.MaxValue; lastProgress = frame;
            }
            float gap = Vector2.Distance(here, path[target]);
            if (target == path.Count - 1 && gap < .12f) return t;
            if (gap < bestGap - .01f) { bestGap = gap; lastProgress = frame; }
            if (frame - lastProgress > 3 * Hz)
            {
                t.Error = $"{label}: stuck at ({here.X:F2}, {here.Y:F2}) after {walk.Distance:F1} m; " +
                          $"waypoint {target}/{path.Count - 1} at ({path[target].X:F2}, {path[target].Y:F2}) " +
                          $"is {gap:F2} m away; walker {Describe(here)}; waypoint {Describe(path[target])}";
                return t;
            }
            Vector2 aim = path[target] - here;
            float turn = (float)Math.IEEERemainder(Atan2(aim.X, aim.Y) * 180 / PI - walk.Yaw, 360);
            // Ease the last half metre so the walker stops on the point.
            float push = target == path.Count - 1 ? Min(1, gap / .5f + .15f) : 1;
            float before = walk.Distance;
            walk.Step(Dt, push, 0, false, turn, 0);
            var now = Position(walk);
            float moved = Vector2.Distance(previous, now);
            t.MaxStep = Max(t.MaxStep, moved);
            t.MaxRise = Max(t.MaxRise, Abs(walk.GroundY - previousGround));
            t.Metres += moved;
            var surface = Ground.Sample(now.X, now.Y);
            if (!Safe(surface.Kind)) t.RoadMetres += moved;
            t.MinClearance = Min(t.MinClearance, NearestBox(now).Gap);
            visit?.Invoke(now);
            float edge = FreeDriveMap.EdgeDistance(now.X, now.Y);
            string problem = null;
            if (moved > WalkSpeed * Dt * 1.02f + 1e-4f) problem = $"jumped {moved:F3} m in one frame";
            // Two 120 Hz ticks per frame: the odometer may exceed the chord
            // when a slide bends the path, but never by more than a frame.
            else if (walk.Distance - before < moved - 1e-4f || walk.Distance - before > WalkSpeed * Dt * 1.02f + 1e-4f)
                problem = $"odometer advanced {walk.Distance - before:F4} m for a {moved:F4} m position change";
            else if (Abs(walk.GroundY - previousGround) > .2251f) problem = $"ground changed by {walk.GroundY - previousGround:F3} m";
            else if (surface.Height != walk.GroundY) problem = $"ground {walk.GroundY:F3} m but surface {surface.Height:F3} m";
            else if (Blocked(now, Walker, car)) problem = "overlapped static geometry or the parked GT";
            else if (edge < 2) problem = $"{edge:F2} m from the district edge";
            else if (FreeDriveMap.NeedsRecovery(now.X, now.Y, onFoot: true) || !Ground.Contains(now.X, now.Y))
                problem = "triggered automatic recovery on foot";
            else if (!walk.Active || gt.X != parkedX || gt.Z != parkedZ || gt.Yaw != parkedYaw)
                problem = "the parked GT moved or walking ended";
            if (problem != null)
            {
                t.Error = $"{label}: {problem} at ({now.X:F2}, {now.Y:F2}) after {walk.Distance:F1} m; {Describe(now)}";
                return t;
            }
            previous = now;
            previousGround = walk.GroundY;
        }
        t.Error = $"{label}: timed out at ({previous.X:F2}, {previous.Y:F2}) after {walk.Distance:F1} m";
        return t;
    }

    static DriveObstacle Footprint(DriveModel gt) =>
        new DriveObstacle(gt.X, gt.Z, DriveModel.HalfWidth, DriveModel.HalfLength, gt.Yaw);

    // Follow a path out, turn round, walk the same line back to the
    // landing and get in. Returns false after recording a failure.
    static bool OutAndBack(string label, DriveModel gt, WalkModel walk, Plan plan, out Trace outbound,
                           Action<Vector2> visit = null)
    {
        var car = Footprint(gt);
        outbound = Follow(walk, gt, car, plan.Points, label + " outbound", visit);
        if (!Check(outbound.Error == null, outbound.Error)) return false;
        float far = Vector2.Distance(Position(walk), plan.Points[0]);
        float yaw = walk.Yaw;
        walk.Step(Dt, 0, 0, false, 180, 0);
        Check(Abs((float)Math.IEEERemainder(walk.Yaw - yaw - 180, 360)) < .01f, $"{label}: did not turn round");
        var back = new List<Vector2>(plan.Points);
        back.Reverse();
        var inbound = Follow(walk, gt, car, back, label + " return", visit);
        if (!Check(inbound.Error == null, inbound.Error)) return false;
        float total = walk.Distance;
        if (!Check(walk.CanEnter && walk.TryEnter() && !walk.Active,
                $"{label}: could not re-enter at ({walk.X:F2}, {walk.Z:F2}), " +
                $"{walk.CarDistance:F2} m from the GT centre after {total:F1} m on foot"))
            return false;
        if (!Check(outbound.Metres >= MinWalk, $"{label}: outbound walk only {outbound.Metres:F1} m, below {MinWalk} m"))
            return false;
        Console.WriteLine($"PASS  {label,-24} out {outbound.Metres,5:F1} m to {far,4:F1} m from the door, " +
                          $"back {inbound.Metres,5:F1} m, carriageway {outbound.RoadMetres,4:F1} m, " +
                          $"closest box {outbound.MinClearance:F2} m, largest frame {outbound.MaxStep * 100:F1} cm, " +
                          $"rise {outbound.MaxRise * 100:F1} cm");
        return true;
    }

    static DriveModel Park(float x, float z, float yaw)
    {
        var gt = new DriveModel();
        gt.SetEnvironment(Ground.Sample);
        gt.SetObstacles(Ground.Obstacles);
        gt.Reset(x, z, yaw);
        return gt;
    }

    // ------------------------------------------------------------- scenarios

    static void Stroupeznickeho()
    {
        // Positions on wall 1 from Domovy/side_door.py. Follow the pavement
        // from both sides and stop 70 cm outside the existing wall plane.
        var turn = new Vector2(-31.104f, -400.597f);
        var threshold = new Vector2(-32.684f, -400.851f);
        var park = Map.Starts[1];
        foreach (var start in new[] { new Vector2(-33.172f, -387.762f), new Vector2(-30.388f, -405.040f) })
        {
            var gt = Park(park.X, park.Z, park.Yaw);
            var walk = new WalkModel(Ground);
            walk.Arrive(gt, start, 0);
            bool paved = Ground.Sample(start.X, start.Y).Kind == DriveSurfaceKind.Sidewalk;
            var trace = Follow(walk, gt, Footprint(gt), new[] { start, turn, threshold }, "Stroupežnického",
                p => paved &= Ground.Sample(p.X, p.Y).Kind == DriveSurfaceKind.Sidewalk);
            if (!Check(trace.Error == null, trace.Error)) continue;
            Check(paved && trace.MaxRise < .02f && trace.MinClearance > .25f,
                $"Stroupežnického approach left paving or lost clearance from {start}");
            Console.WriteLine($"PASS  Stroupežnického approach from {start}, {trace.Metres:F2} m on pavement, " +
                $"max rise {trace.MaxRise * 1000:F1} mm, clearance {trace.MinClearance:F2} m");
        }
    }

    static void Starts()
    {
        int index = 0;
        foreach (var p in Map.Starts)
        {
            string label = $"Start {++index} {p.Name}";
            var gt = Park(p.X, p.Z, p.Yaw);
            var walk = new WalkModel(Ground);
            if (!Check(walk.TryExit(gt), $"{label}: neither door opens onto a clear landing at ({p.X:F1}, {p.Z:F1})"))
                continue;
            var start = Position(walk);
            // End off the carriageway more than 20 m in a straight line from
            // the landing, so neither a loop nor path smoothing can pass short.
            var plan = Search(start, Footprint(gt), 40, (q, len) =>
                Vector2.Distance(q, start) >= MinWalk + 1 && Safe(q));
            if (!Check(plan.Points.Count > 1,
                    $"{label}: no safe path to a point {MinWalk + 1} m from the landing at ({start.X:F2}, {start.Y:F2}); " +
                    $"searched {plan.Expanded} cells within 40 m; landing {Describe(start)}"))
                continue;
            OutAndBack(label, gt, walk, plan, out _);
        }
    }

    // The suite must explain a blocked walk. Aim straight through a mapped
    // house beside Pod Děvínem and expect a stuck report with distances.
    static void Diagnostics()
    {
        const string label = "Diagnostics";
        var p = Map.Starts[4];
        var gt = Park(p.X, p.Z, p.Yaw);
        var walk = new WalkModel(Ground);
        var house = Houses.Find(h => h.Id == "35184422304258").Ring;
        if (!Check(house != null && walk.TryExit(gt), $"{label}: setup failed")) return;
        var centre = Vector2.Zero;
        foreach (var v in house) centre += v / house.Length;
        var start = Position(walk);
        var trace = Follow(walk, gt, Footprint(gt), new[] { start, centre }, label);
        bool ok = trace.Error != null && trace.Error.Contains("stuck") && trace.Error.Contains(" m away") &&
                  !Contains(house, Position(walk));
        if (Check(ok, $"{label}: walking into a house was not reported as blocked: {trace.Error ?? "reached the target"}"))
            Console.WriteLine($"PASS  {label,-24} a walk into mapped house 35184422304258 stops outside it: {trace.Error}");
    }

    static void PodDevinem()
    {
        // Park at the fifth start (2,506 m) and walk uphill along the street
        // past the houses mapped beside 2,504–2,535 m to 2,550 m or beyond.
        const string label = "Pod Děvínem houses";
        var p = Map.Starts[4];
        if (!Check(p.Name == "Pod Děvínem", $"Fifth start is {p.Name}, expected Pod Děvínem")) return;
        var gt = Park(p.X, p.Z, p.Yaw);
        var walk = new WalkModel(Ground);
        if (!Check(walk.TryExit(gt), $"{label}: door blocked")) return;
        var start = Position(walk);
        var plan = Search(start, Footprint(gt), 90, (q, len) =>
        {
            if (len < 40 || !Safe(q)) return false;
            var c = Map.Closest(q.X, q.Y);
            return c.Station >= 2550 && c.Gap < 12 && c.Name == "Pod Děvínem";
        }, 900000);
        if (!Check(plan.Points.Count > 1,
                $"{label}: no safe path from ({start.X:F1}, {start.Y:F1}) to Pod Děvínem at 2,550 m; " +
                $"searched {plan.Expanded} cells")) return;

        // Mapped outlines that come within 12 m of the walker, with the
        // closest approach to each. The walker must never stand inside one.
        var passed = new Dictionary<string, (float Gap, Vector2 Wall)>();
        var inside = new List<string>();
        void Visit(Vector2 at)
        {
            foreach (var (id, ring) in Houses)
            {
                var wall = ClosestOnRing(at, ring);
                float d = Vector2.Distance(at, wall);
                if (d > 12) continue;
                if (Contains(ring, at)) inside.Add($"{id} at ({at.X:F1}, {at.Y:F1})");
                if (!passed.TryGetValue(id, out var old) || d < old.Gap) passed[id] = (d, wall);
            }
        }
        if (!OutAndBack(label, gt, walk, plan, out _, Visit)) return;
        Check(inside.Count == 0, $"{label}: walker entered a mapped building outline: {string.Join("; ", inside)}");
        var list = new List<KeyValuePair<string, (float Gap, Vector2 Wall)>>(passed);
        list.Sort((a, b) => a.Value.Gap.CompareTo(b.Value.Gap));
        int alongside = list.FindAll(kv => kv.Value.Gap <= 5).Count;
        Check(alongside >= 2, $"{label}: walked within 5 m of only {alongside} mapped houses " +
                              $"({list.Count} within 12 m)");
        var last = plan.Points[plan.Points.Count - 1];
        Console.WriteLine($"      {p.Station:F0} m to {Map.Closest(last.X, last.Y).Station:F0} m along the route; " +
                          $"{alongside} OSM outlines within 5 m and {list.Count} within 12 m of the walker");
        foreach (var kv in list)
        {
            // Does a static collision box stand on the mapped wall line at
            // the point of closest approach? Report, do not fail: the street
            // bake decides which walls have colliders.
            var w = kv.Value.Wall;
            float box = NearestBox(w).Gap + Walker;
            string backed = box <= .5f ? $"collision box {box:F2} m from that wall point"
                                       : $"no collision box within {Min(box, 4):F1} m of that wall point";
            Console.WriteLine($"      way {kv.Key}: closest {kv.Value.Gap:F1} m at wall ({w.X:F1}, {w.Y:F1}), {backed}");
            if (kv.Value.Gap <= 5 && box > .5f)
                Observations.Add($"{label}: mapped outline {kv.Key} passes {kv.Value.Gap:F1} m from the walker " +
                                 $"but its nearest wall point ({w.X:F1}, {w.Y:F1}) has no static box within 0.5 m.");
        }
    }

    static Vector2 ClosestOnRing(Vector2 p, Vector2[] ring)
    {
        Vector2 best = ring[0];
        float bestD = float.MaxValue;
        for (int i = 0, j = ring.Length - 1; i < ring.Length; j = i++)
        {
            Vector2 a = ring[j], ab = ring[i] - a;
            float t = Math.Clamp(Vector2.Dot(p - a, ab) / Max(1e-6f, ab.LengthSquared()), 0, 1);
            var q = a + ab * t;
            float d = Vector2.DistanceSquared(p, q);
            if (d < bestD) { bestD = d; best = q; }
        }
        return best;
    }

    static bool Contains(Vector2[] ring, Vector2 p)
    {
        bool inside = false;
        for (int i = 0, j = ring.Length - 1; i < ring.Length; j = i++)
            if ((ring[i].Y > p.Y) != (ring[j].Y > p.Y) &&
                p.X < (ring[j].X - ring[i].X) * (p.Y - ring[i].Y) / (ring[j].Y - ring[i].Y) + ring[i].X)
                inside = !inside;
        return inside;
    }

    // On each side of the atlas, park 14 m inside the boundary, walk to the
    // outer limit, press against it for two seconds, then return and get in.
    static void Edges()
    {
        foreach (var side in new[] { "west", "east", "north", "south" })
        {
            string label = $"Edge {side}";
            bool done = false;
            int tried = 0;
            string last = "no candidate site had a clear door";
            for (int k = 0; k < 400 && !done; ++k)
            {
                // Scan along the edge from its middle outward in 6 m steps.
                float along = (k % 2 == 0 ? 1 : -1) * (k / 2) * 6f;
                const float inset = 14;
                Vector2 at, outward;
                switch (side)
                {
                    case "west": at = new Vector2(FreeDriveMap.West + inset, -984 + along); outward = -Vector2.UnitX; break;
                    case "east": at = new Vector2(FreeDriveMap.East - inset, -984 + along); outward = Vector2.UnitX; break;
                    case "north": at = new Vector2(-48 + along, FreeDriveMap.North - inset); outward = Vector2.UnitY; break;
                    default: at = new Vector2(-48 + along, FreeDriveMap.South + inset); outward = -Vector2.UnitY; break;
                }
                if (FreeDriveMap.EdgeDistance(at.X, at.Y) < inset - .01f) continue;
                // Park parallel to the edge, clear of any box.
                float yaw = Atan2(outward.Y, -outward.X) * 180 / PI;
                if (Blocked(at, 3f, default)) continue;
                var gt = Park(at.X, at.Y, yaw);
                float parkedYaw = gt.Yaw;
                var walk = new WalkModel(Ground);
                if (!walk.TryExit(gt)) continue;
                ++tried;
                var start = Position(walk);
                var car = Footprint(gt);
                var plan = Search(start, car, 20, (q, len) => FreeDriveMap.EdgeDistance(q.X, q.Y) < 2.8f, 60000);
                if (plan.Points.Count < 2)
                {
                    last = $"no standable approach to the edge from ({start.X:F1}, {start.Y:F1})";
                    continue;
                }
                var trace = Follow(walk, gt, car, plan.Points, label + " approach");
                if (trace.Error != null) { last = trace.Error; continue; }
                done = true;
                walk.Step(Dt, 0, 0, false,
                    (float)Math.IEEERemainder(Atan2(outward.X, outward.Y) * 180 / PI - walk.Yaw, 360), 0);
                float minEdge = float.MaxValue;
                Vector2 prev = Position(walk);
                string problem = null;
                for (int f = 0; f < 2 * Hz; ++f)
                {
                    walk.Step(Dt, 1, 0, false, 0, 0);
                    var now = Position(walk);
                    minEdge = Min(minEdge, FreeDriveMap.EdgeDistance(now.X, now.Y));
                    if (Vector2.Distance(now, prev) > WalkSpeed * Dt * 1.02f + 1e-4f) problem ??= "jumped at the edge";
                    if (Blocked(now, Walker, car)) problem ??= "overlapped geometry at the edge";
                    if (FreeDriveMap.NeedsRecovery(now.X, now.Y, onFoot: true) || !Ground.Contains(now.X, now.Y))
                        problem ??= "triggered automatic recovery on foot";
                    if (!walk.Active || gt.X != at.X || gt.Z != at.Y || gt.Yaw != parkedYaw || gt.BodySpeed > 0)
                        problem ??= "the parked GT moved or walking ended";
                    prev = now;
                }
                if (!Check(problem == null && minEdge >= 2 && minEdge < 2.05f,
                        $"{label}: {problem ?? $"reached {minEdge:F2} m from the boundary"} at ({prev.X:F1}, {prev.Y:F1})"))
                    break;
                var back = new List<Vector2>(plan.Points);
                back.Add(prev);
                back.Reverse();
                var ret = Follow(walk, gt, car, back, label + " return");
                bool entered = ret.Error == null && walk.TryEnter();
                if (!Check(entered, ret.Error ?? $"{label}: could not re-enter, {walk.CarDistance:F2} m from the GT"))
                    break;
                Console.WriteLine($"PASS  {label,-24} parked at ({at.X:F0}, {at.Y:F0}), " +
                                  $"held {minEdge:F2} m from the boundary after {trace.Metres:F1} m, " +
                                  $"returned and re-entered" +
                                  (tried > 1 ? $"; {tried - 1} earlier site(s) unsuitable" : ""));
            }
            Check(done, $"{label}: no usable site found after {tried} exits; last: {last}");
        }
    }
}
