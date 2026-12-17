using System;
using System.Diagnostics;
using System.IO;
using System.Numerics;
using PragueDrive;
using static System.MathF;

// Walking directions back to the parked GT on the real district contacts.
// Plans are replayed by the unchanged WalkModel with live traffic and the
// crowd. The check steers like a player following the hint; the game itself
// never walks the player.
static class Program
{
    static string Data(string name) => Path.Combine(AppContext.BaseDirectory, name);
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(Data("Ground.bytes")));
    static readonly FreeDriveMap Map = new FreeDriveMap(File.ReadAllText(Data("Route.csv")));
    static readonly string Steps = File.ReadAllText(Data("WalkSteps.csv"));
    static readonly FootRoute Route = new FootRoute();
    static int failures;

    static void Check(bool ok, string message)
    {
        if (ok) return;
        Console.WriteLine("FAIL  " + message);
        ++failures;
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

        public void Park(float x, float z, float yaw)
        {
            Walk.Reset();
            Car.Reset(x, z, yaw);
            Vehicles.MakeRoom(Car);
            Crowd.Reset(Car);
            if (!Walk.TryExit(Car)) throw new Exception($"Cannot leave GT at {x}, {z}");
        }

        public Vector2 At => new Vector2(Walk.X, Walk.Z);
    }

    static void Main()
    {
        var scene = new Scene();
        var andel = Map.Starts[0];
        Console.WriteLine($"GT start 1 at ({andel.X:F3}, {andel.Z:F3}) yaw {andel.Yaw:F1}");
        var hill = new FlatPlan("Hill", File.ReadAllText(Data("HillPlan.csv")));
        var city = new FlatPlan("City", File.ReadAllText(Data("CityPlan.csv")));

        // Cases: name, GT place, walker start.
        var tramEnd = new Vector2(53.867f, -122.798f);
        var tramRoute = Case(scene, "Tram end → GT at Anděl", andel, tramEnd, 0, 330);
        // Known-good walk back from Checks/FootTraffic/TramRoundTrip.cs.
        var reference = new[] { new Vector2(1.867f, -35.798f), new Vector2(1.867f, -27.298f),
            new Vector2(-.133f, -18.298f), new Vector2(-2.133f, -16.298f), new Vector2(-16.133f, -10.298f),
            new Vector2(-18.133f, -8.298f), new Vector2(-36.133f, -1.298f) };
        float worst = 0;
        foreach (var r in reference) worst = Max(worst, ToPolyline(r, tramRoute));
        Console.WriteLine($"  TramRoundTrip reference points within {worst:F2} m of the route");
        Check(worst < 3, "Tram route strays from the known-good walk back");
        Case(scene, "Anděl flat door → GT at Anděl", andel, city.Door + city.Outward*.6f, 0, 120);
        var konvarce = Map.Starts[3];
        Case(scene, "Garden flat door → GT on Na Konvářce", konvarce, hill.Door + hill.Outward*.6f, 0, 300);
        var radlicka = Map.Starts[1];
        Case(scene, "North court → GT on Radlická", radlicka, new Vector2(-77, -372), 0, 300);

        Failures(scene, andel, tramEnd);
        Console.WriteLine(failures == 0 ? "PASS  FootRoute" : $"FAIL  {failures} FootRoute checks");
        Environment.Exit(failures == 0 ? 0 : 1);
    }

    static Vector2[] Case(Scene scene, string name, FreeDriveMap.Place gt, Vector2 start, float facing, float limit)
    {
        scene.Park(gt.X, gt.Z, gt.Yaw);
        scene.Walk.Arrive(scene.Car, start, facing);
        Route.Plan(scene.Walk); // warm the JIT
        var clock = Stopwatch.StartNew();
        long bytes = GC.GetAllocatedBytesForCurrentThread();
        var result = Route.Plan(scene.Walk);
        bytes = GC.GetAllocatedBytesForCurrentThread() - bytes;
        double ms = clock.Elapsed.TotalMilliseconds;
        Console.WriteLine($"{name}: {result}, {Route.Count} points, {Route.Length:F1} m (straight {Vector2.Distance(start, new Vector2(gt.X, gt.Z)):F1} m), " +
                          $"{Route.Expanded} nodes, {Route.LegTests} leg tests, {ms:F1} ms, {bytes} B allocated");
        Check(result == FootRouteResult.Found, name + " found no route");
        if (result != FootRouteResult.Found) return Array.Empty<Vector2>();
        Check(bytes == 0, name + " allocated during planning");
        Check(Route.Length <= limit, name + " route longer than expected");
        // Same input, same route.
        var first = new Vector2[Route.Count];
        Route.CopyTo(first);
        scene.Walk.Arrive(scene.Car, start, facing);
        Route.Plan(scene.Walk);
        bool same = Route.Count == first.Length;
        for (int i = 0; same && i < first.Length; ++i) same = Route[i] == first[i];
        Check(same, name + " not deterministic");
        Console.WriteLine("  points " + string.Join(" ", Array.ConvertAll(first, p => $"({p.X:F1},{p.Y:F1})")));
        foreach (int hz in new[] { 30, 60, 144 }) Replay(scene, name, gt, start, facing, first, hz);
        return first;
    }

    static float ToPolyline(Vector2 p, Vector2[] line)
    {
        float best = float.MaxValue;
        for (int i = 1; i < line.Length; ++i)
        {
            Vector2 a = line[i-1], ab = line[i] - a;
            float t = Math.Clamp(Vector2.Dot(p - a, ab) / Max(1e-6f, ab.LengthSquared()), 0, 1);
            best = Min(best, Vector2.Distance(p, a + ab*t));
        }
        return best;
    }

    // Follow the points with the real WalkModel at a jittered frame rate,
    // traffic and residents running, then get in through the planned door.
    static void Replay(Scene scene, string name, FreeDriveMap.Place gt, Vector2 start, float facing, Vector2[] points, int hz)
    {
        scene.Park(gt.X, gt.Z, gt.Yaw);
        scene.Walk.Arrive(scene.Car, start, facing);
        var rng = new Random(hz);
        var parked = (scene.Car.X, scene.Car.Z, scene.Car.Yaw);
        int next = 1, frames = 0, replans = 0;
        float time = 0, still = 0;
        var walk = scene.Walk;
        Route.Plan(walk);
        while (time < 400)
        {
            float dt = (1f / hz) * (.7f + .6f * (float)rng.NextDouble());
            next = Route.Track(scene.At);
            if (next < 0) break;
            Vector2 aim = Route[next] - scene.At;
            bool last = next == Route.Count - 1;
            if (last && aim.Length() < .15f) break;
            var body = walk.Body;
            scene.Vehicles.Step(scene.Car, dt, body);
            float axis = Min(1, aim.Length() * (last ? 2.4f : 4));
            walk.Step(dt, axis, 0, false, Yaw(aim) - walk.Yaw, 0);
            scene.Crowd.Step(scene.Car, dt, walk.Body);
            time += dt;
            ++frames;
            still = walk.Speed < .05f ? still + dt : 0;
            // A pedestrian or tram in the way: wait, then plan again from here.
            if (still > 3)
            {
                Route.Plan(walk);
                ++replans;
                still = 0;
                if (Route.Result != FootRouteResult.Found) break;
            }
        }
        float walked = walk.Distance;
        Check(parked == (scene.Car.X, scene.Car.Z, scene.Car.Yaw), name + " moved the GT");
        bool inCar = walk.TryEnter();
        Check(inCar, $"{name} at {hz} Hz could not enter from {scene.At} after {time:F1} s");
        Console.WriteLine($"  {hz} Hz replay: {time:F1} s, {walked:F1} m walked, {frames} frames, {replans} replans, entered={inCar}");
    }

    static void Failures(Scene scene, FreeDriveMap.Place gt, Vector2 tramEnd)
    {
        scene.Walk.Reset();
        Check(Route.Plan(scene.Walk) == FootRouteResult.NotWalking && Route.Count == 0, "Planned while driving");
        var far = Map.Starts[5];
        scene.Park(far.X, far.Z, far.Yaw);
        scene.Walk.Arrive(scene.Car, tramEnd, 0);
        var result = Route.Plan(scene.Walk);
        Check(result == FootRouteResult.TooFar && Route.Count == 0 && Route.Track(tramEnd) == -1,
            $"Distant GT gave {result}");
        Console.WriteLine($"Distant GT: {result}, no points");
        // A start inside a building cannot reach a footway.
        scene.Park(gt.X, gt.Z, gt.Yaw);
        Vector2 inside = default;
        float size = 0;
        foreach (var b in Ground.Obstacles)
            if (b.HalfWidth*b.HalfLength > size && Vector2.Distance(new Vector2(b.X, b.Z), new Vector2(gt.X, gt.Z)) < 200)
            { inside = new Vector2(b.X, b.Z); size = b.HalfWidth*b.HalfLength; }
        scene.Walk.Arrive(scene.Car, inside, 0);
        result = Route.Plan(scene.Walk);
        Check(result == FootRouteResult.StartBlocked && Route.Count == 0, $"Start in a building gave {result}");
        Console.WriteLine($"Start inside a building at ({inside.X:F1}, {inside.Y:F1}): {result}");
        long memory = 0;
        memory += FootRoute.MaxCells * (4L + 4 + 4 + 4 + 1) + (FootRoute.MaxExpansions*8L + 16) * 8 + 4096L*12 + FootRoute.MaxPoints*8L;
        Console.WriteLine($"Fixed buffers: {memory / 1048576.0:F1} MiB");
    }
}
