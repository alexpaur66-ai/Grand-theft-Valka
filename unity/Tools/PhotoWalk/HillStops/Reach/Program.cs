using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Text;
using PragueDrive;
using static System.MathF;

// Hill photo stops: walk from a legal game parking place (tasks 236–238).
// For every view in Tools/PhotoWalk/HillStops/views.csv: park the GT in a
// ParkingPlaces.All rectangle (centre and yaw, as a completed park), get out
// with the game's WalkModel, plan on the walker's own footing rules, walk to
// the listed eye and compare the settled eye with the table.
// The footing, planner and follower below are copied unchanged from
// Checks/PhotoWalk/Program.cs (only MaxWalk differs); test_hillstops.py
// fails if that copy drifts.
//   dotnet run -c Release --project unity/Tools/PhotoWalk/HillStops/Reach            # check
//   dotnet run -c Release --project unity/Tools/PhotoWalk/HillStops/Reach -- --write  # rewrite reach.csv
static class Program
{
    const float Grid = .25f, Clear = .35f, EyeHeight = 1.65f;
    const float MaxWalk = 450;
    static readonly CultureInfo Inv = CultureInfo.InvariantCulture;

    static string Data(string name) => Path.Combine(AppContext.BaseDirectory, name);
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(Data("Ground.bytes")));
    static readonly (DriveObstacle area, float height)[] Steps =
        DistrictGround.ReadRegions(File.ReadAllText(Data("WalkSteps.csv")), "height");
    static int failures;

    static void Check(bool ok, string message)
    {
        if (ok) return;
        failures++;
        Console.WriteLine("FAIL  " + message);
    }

    // ---- CSV ---------------------------------------------------------------

    static List<Dictionary<string, string>> ReadCsv(string path)
    {
        var lines = new List<List<string>>();
        var text = File.ReadAllText(path);
        var row = new List<string>();
        var cell = new StringBuilder();
        bool quoted = false;
        for (int i = 0; i < text.Length; ++i)
        {
            char c = text[i];
            if (quoted)
            {
                if (c == '"' && i + 1 < text.Length && text[i + 1] == '"') { cell.Append('"'); ++i; }
                else if (c == '"') quoted = false;
                else cell.Append(c);
            }
            else if (c == '"') quoted = true;
            else if (c == ',') { row.Add(cell.ToString()); cell.Clear(); }
            else if (c == '\n') { row.Add(cell.ToString()); cell.Clear(); lines.Add(row); row = new List<string>(); }
            else if (c != '\r') cell.Append(c);
        }
        if (cell.Length > 0 || row.Count > 0) { row.Add(cell.ToString()); lines.Add(row); }
        var head = lines[0];
        return lines.Skip(1).Where(l => l.Count == head.Count)
            .Select(l => head.Zip(l).ToDictionary(p => p.First, p => p.Second)).ToList();
    }

    static float F(Dictionary<string, string> r, string key) => float.Parse(r[key], Inv);

    // ---- Footing, as WalkModel.Footing with the WalkSteps support ------------

    static float Support(float x, float z, DriveSurface ground)
    {
        float h = ground.Height;
        foreach (var (b, height) in Steps)
        {
            if (height <= h) continue;
            float dx = x - b.X, dz = z - b.Z;
            if (Abs(dx*b.C - dz*b.S) <= b.HalfWidth + .001f && Abs(dx*b.S + dz*b.C) <= b.HalfLength + .001f)
                h = height;
        }
        return h;
    }

    static bool Footing(float x, float z, float previous, out float height)
    {
        var terrain = Ground.Sample(x, z);
        height = Support(x, z, terrain);
        if (FreeDriveMap.EdgeDistance(x, z) < 2 || !(Abs(height - previous) <= .225f)) return false;
        float a = Ground.Sample(x-.25f, z).Height, b = Ground.Sample(x+.25f, z).Height;
        float c = Ground.Sample(x, z-.25f).Height, d = Ground.Sample(x, z+.25f).Height;
        float hi = Max(terrain.Height, Max(Max(a, b), Max(c, d)));
        float lo = Min(terrain.Height, Min(Min(a, b), Min(c, d)));
        return hi - lo <= .30f;
    }

    static DriveObstacle[] Nearby(Vector2 centre, float radius) => Ground.Obstacles
        .Where(o => Abs(o.X - centre.X) < radius + o.HalfWidth + o.HalfLength &&
                    Abs(o.Z - centre.Y) < radius + o.HalfWidth + o.HalfLength).ToArray();

    static bool Free(DriveObstacle[] near, in DriveObstacle car, float x, float z)
    {
        var body = new DriveObstacle(x, z, Clear, Clear, 0);
        if (DriveObstacle.Overlap(body, car, 0)) return false;
        foreach (var o in near)
            if (DriveObstacle.Overlap(body, o, 0)) return false;
        return true;
    }

    // ---- A* on a grid anchored at the eye ------------------------------------

    static List<Vector2> Plan(Vector2 start, float startY, Vector2 goal, DriveObstacle[] near, in DriveObstacle car)
    {
        int Span = (int)Ceiling((Vector2.Distance(start, goal) + 25) / Grid);
        int Size = 2*Span + 1;
        Vector2 At(int i, int j) => goal + new Vector2((i - Span)*Grid, (j - Span)*Grid);
        var height = new float[Size, Size];
        var state = new sbyte[Size, Size]; // 0 unknown, 1 ok, -1 blocked
        var carCopy = car;
        bool Node(int i, int j)
        {
            if (i < 0 || j < 0 || i >= Size || j >= Size) return false;
            if (state[i, j] == 0)
            {
                var p = At(i, j);
                bool ok = Free(near, carCopy, p.X, p.Y) && Footing(p.X, p.Y, Support(p.X, p.Y, Ground.Sample(p.X, p.Y)), out float h);
                height[i, j] = Support(p.X, p.Y, Ground.Sample(p.X, p.Y));
                state[i, j] = (sbyte)(ok ? 1 : -1);
            }
            return state[i, j] == 1;
        }
        bool Edge(Vector2 a, float ya, Vector2 b)
        {
            int n = Math.Max(1, (int)Ceiling(Vector2.Distance(a, b) / .05f));
            float level = ya;
            for (int k = 1; k <= n; ++k)
            {
                var p = Vector2.Lerp(a, b, k/(float)n);
                if (!Free(near, carCopy, p.X, p.Y) || !Footing(p.X, p.Y, level, out level)) return false;
            }
            return true;
        }
        // Enter the grid from the walker's landing at the nearest reachable node.
        var open = new PriorityQueue<(int, int), float>();
        var cost = new Dictionary<(int, int), float>();
        var from = new Dictionary<(int, int), (int, int)>();
        int si = (int)Round((start.X - goal.X)/Grid) + Span, sj = (int)Round((start.Y - goal.Y)/Grid) + Span;
        for (int di = -2; di <= 2; ++di)
        for (int dj = -2; dj <= 2; ++dj)
        {
            int i = si + di, j = sj + dj;
            if (!Node(i, j) || !Edge(start, startY, At(i, j))) continue;
            float g = Vector2.Distance(start, At(i, j));
            cost[(i, j)] = g;
            from[(i, j)] = (-1, -1);
            open.Enqueue((i, j), g + Vector2.Distance(At(i, j), goal));
        }
        var done = new HashSet<(int, int)>();
        while (open.Count > 0)
        {
            var cur = open.Dequeue();
            if (!done.Add(cur)) continue;
            if (cur == (Span, Span))
            {
                var path = new List<Vector2>();
                for (var k = cur; k.Item1 >= 0; k = from[k]) path.Add(At(k.Item1, k.Item2));
                path.Reverse();
                return path;
            }
            if (cost[cur] > MaxWalk) continue;
            for (int di = -1; di <= 1; ++di)
            for (int dj = -1; dj <= 1; ++dj)
            {
                if (di == 0 && dj == 0) continue;
                var nb = (cur.Item1 + di, cur.Item2 + dj);
                if (done.Contains(nb) || !Node(nb.Item1, nb.Item2)) continue;
                if (!Edge(At(cur.Item1, cur.Item2), height[cur.Item1, cur.Item2], At(nb.Item1, nb.Item2))) continue;
                float g = cost[cur] + Grid*(di != 0 && dj != 0 ? 1.41421356f : 1);
                if (cost.TryGetValue(nb, out float old) && old <= g) continue;
                cost[nb] = g;
                from[nb] = cur;
                open.Enqueue(nb, g + Vector2.Distance(At(nb.Item1, nb.Item2), goal));
            }
        }
        return null;
    }

    // ---- Walk the real model along the plan ---------------------------------

    static float Wrap(float d) => d - 360*Floor((d + 180)/360);

    static bool Follow(WalkModel walk, List<Vector2> path, Vector2 goal, out float walked)
    {
        int next = 0;
        for (int frame = 0; frame < 60*240; ++frame)
        {
            var p = new Vector2(walk.X, walk.Z);
            while (next < path.Count - 1 && Vector2.Distance(p, path[next]) < .3f) next++;
            if (Vector2.Distance(p, goal) < .12f) break;
            var d = path[next] - p;
            float want = Atan2(d.X, d.Y) * 180/PI;
            float slow = next == path.Count - 1 ? Math.Clamp(d.Length()/.6f, .15f, 1) : 1;
            walk.Step(1f/60, slow, 0, false, Wrap(want - walk.Yaw), 0);
        }
        for (int frame = 0; frame < 120; ++frame) walk.Step(1f/60, 0, 0, false, 0, 0);
        walked = walk.Distance;
        return Vector2.Distance(new Vector2(walk.X, walk.Z), goal) < .3f;
    }

    // ---- Views from legal parking ------------------------------------------

    static string Reach(Dictionary<string, string> v)
    {
        string id = v["id"];
        var goal = new Vector2(F(v, "eye_x"), F(v, "eye_z"));
        var g = Ground.Sample(goal.X, goal.Y);
        float support = Support(goal.X, goal.Y, g);
        Check(Abs(support + EyeHeight - F(v, "eye_y")) < .002f, $"{id}: eye_y {F(v, "eye_y")} != ground {support} + 1.65");
        Check(Abs(support - F(v, "ground_y")) < .002f, $"{id}: ground_y differs");
        Check(g.Kind.ToString().ToLowerInvariant() == v["surface"], $"{id}: surface {g.Kind} != {v["surface"]}");
        Check(g.Kind != DriveSurfaceKind.Asphalt && g.Kind != DriveSurfaceKind.Cobble, $"{id}: eye on a carriageway");
        var q = Quaternion.CreateFromYawPitchRoll(F(v, "yaw_deg")*PI/180, F(v, "pitch_deg")*PI/180, 0);
        var fwd = Vector3.Transform(Vector3.UnitZ, q);
        var eye = new Vector3(goal.X, F(v, "eye_y"), goal.Y);
        var to = Vector3.Normalize(new Vector3(F(v, "target_x"), F(v, "target_y"), F(v, "target_z")) - eye);
        float error = Atan2(Vector3.Cross(fwd, to).Length(), Vector3.Dot(fwd, to)) * 180/PI;
        Check(error < .015f, $"{id}: yaw/pitch miss the target by {error:0.000}°");
        Check(Abs(F(v, "pitch_deg")) <= 82, $"{id}: pitch beyond the walker's ±82°");
        float vfov = F(v, "vfov_deg"), focal = F(v, "focal_mm");
        Check(Abs(2*Atan(12/focal)*180/PI - vfov) < .1f && focal >= 17.95f && focal <= 135.05f,
              $"{id}: lens {focal} mm does not give {vfov}° on PhotoCamera's 24 mm sensor");

        // Nearest legal place by straight distance first; the first that
        // gives a walk within MaxWalk wins.
        foreach (var place in ParkingPlaces.All.OrderBy(p => Vector2.Distance(new Vector2(p.X, p.Z), goal)))
        {
            var spot = new Vector2(place.X, place.Z);
            if (Vector2.Distance(spot, goal) > MaxWalk) continue;
            var car = new DriveObstacle(place.X, place.Z, DriveModel.HalfWidth, DriveModel.HalfLength, place.Yaw);
            var near = Nearby((spot + goal) / 2, Vector2.Distance(spot, goal) / 2 + 30);
            Check(!near.Any(o => DriveObstacle.Overlap(car, o, .05f)), $"{id}: {place.Id} overlaps a baked obstacle");
            var gt = new DriveModel();
            gt.SetEnvironment(Ground.Sample);
            gt.Reset(place.X, place.Z, place.Yaw);
            var walk = new WalkModel(Ground, walkSteps: File.ReadAllText(Data("WalkSteps.csv")));
            if (!walk.TryExit(gt)) continue;
            var path = Plan(new Vector2(walk.X, walk.Z), walk.GroundY, goal, near, car);
            if (path == null) continue;
            if (!Follow(walk, path, goal, out float walked))
            {
                Check(false, $"{id}: WalkModel stopped {Vector2.Distance(new Vector2(walk.X, walk.Z), goal):0.00} m short of the eye from {place.Id}");
                return null;
            }
            float settled = walk.EyeY - (Support(walk.X, walk.Z, Ground.Sample(walk.X, walk.Z)) + EyeHeight);
            Check(Abs(settled) < .01f, $"{id}: walker eye settles {settled:0.000} m off ground + 1.65");
            Check(Abs(walk.EyeY - F(v, "eye_y")) < .05f, $"{id}: walker eye {walk.EyeY:0.000} vs table {F(v, "eye_y")}");
            return string.Join(",", id, place.Id, place.X.ToString("0.00", Inv), place.Z.ToString("0.00", Inv),
                place.Yaw.ToString("0.0", Inv), walked.ToString("0.0", Inv), walk.X.ToString("0.00", Inv),
                walk.Z.ToString("0.00", Inv), walk.EyeY.ToString("0.000", Inv));
        }
        Check(false, $"{id}: no legal parking place gives a walk of at most {MaxWalk} m to the eye");
        return null;
    }

    static int Main(string[] args)
    {
        bool write = args.Contains("--write");
        var views = ReadCsv(Data("views.csv"));
        Check(views.Count >= 3 && views.Count <= 4, $"Expected 3-4 hill views, found {views.Count}");
        var lines = new List<string> { "id,place,gt_x,gt_z,gt_yaw,walk_m,end_x,end_z,end_eye_y" };
        var clock = System.Diagnostics.Stopwatch.StartNew();
        foreach (var v in views)
        {
            string row = Reach(v);
            if (row == null) continue;
            lines.Add(row);
            Console.WriteLine($"PASS  {v["id"],-22} reached on foot: {row}");
        }
        string text = string.Join("\n", lines) + "\n";
        string table = Path.Combine(AppContext.BaseDirectory, "../../../../reach.csv");
        if (write)
        {
            File.WriteAllText(Path.GetFullPath(table), text);
            Console.WriteLine("Wrote " + Path.GetFullPath(table));
        }
        else if (failures == 0)
        {
            string committed = File.Exists(Data("reach.csv")) ? File.ReadAllText(Data("reach.csv")) : "";
            Check(committed == text, "reach.csv is stale: run with --write and review the diff");
        }
        Console.WriteLine(failures == 0 ? $"PASS  {views.Count} hill views reached on foot from legal parking" : $"{failures} failure(s)");
        return failures == 0 ? 0 : 1;
    }
}
