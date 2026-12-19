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
static partial class Program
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
        public readonly StreetVehicles Vehicles;
        public readonly StreetLife Crowd;
        public readonly WalkModel Walk;
        public Scene(bool bothTrams = false)
        {
            string track = File.ReadAllText(Data("Track.csv"));
            string returning = bothTrams ? File.ReadAllText(Data("ReturnTrack.csv")) : null;
            Vehicles = new StreetVehicles(new StreetTram(track), Ground, File.ReadAllText(Data("Lanes.csv")),
                returning == null ? null : new StreetTram(returning, returnService: true));
            Crowd = new StreetLife(File.ReadAllText(Data("Promenades.csv")), Ground, track, returning);
            Car.SetEnvironment(Ground.Sample);
            Car.SetObstacles(Ground.Obstacles);
            Car.SetMovingObstacles(Vehicles.Boxes);
            Walk = new WalkModel(Ground, Vehicles.Boxes, Crowd.Boxes, walkSteps: Steps);
        }

        public void Park(float x, float z, float yaw, VehicleBody vehicle = VehicleBody.Gt)
        {
            Walk.Reset();
            Car.Reset(x, z, yaw);
            if (Car.Body != vehicle && !Car.TrySwitchVehicle(vehicle))
                throw new Exception($"Could not select {vehicle} at {x}, {z}");
            Vehicles.MakeRoom(Car);
            Crowd.Reset(Car);
            if (!Walk.TryExit(Car)) throw new Exception($"Cannot leave GT at {x}, {z}");
        }

        public Vector2 At => new Vector2(Walk.X, Walk.Z);
    }

    static readonly VehicleBody[] Bodies = { VehicleBody.Gt, VehicleBody.Crossover, VehicleBody.Saloon };

    static void Main(string[] args)
    {
        if (Array.IndexOf(args, "--district") >= 0 || Array.IndexOf(args, "--district-plans") >= 0)
        {
            int filter = Array.IndexOf(args, "--district-case");
            if (filter >= 0 && filter + 1 == args.Length)
            {
                Console.Error.WriteLine("Pass part of a walk name after --district-case.");
                Environment.Exit(2);
            }
            DistrictWalks(Array.IndexOf(args, "--district-plans") < 0, filter < 0 ? "" : args[filter + 1]);
            Environment.Exit(failures == 0 ? 0 : 1);
            return;
        }
        var scene = new Scene();
        if (args.Length == 1 && args[0] == "--snags-only")
        {
            GuideSnags();
            Environment.Exit(failures == 0 ? 0 : 1);
            return;
        }
        if (args.Length == 1 && args[0] == "--garage-only")
        {
            GarageReturns(scene);
            Environment.Exit(failures == 0 ? 0 : 1);
            return;
        }
        var andel = Map.Starts[0];
        Console.WriteLine($"Car start 1 at ({andel.X:F3}, {andel.Z:F3}) yaw {andel.Yaw:F1}");
        var hill = new FlatPlan("Hill", File.ReadAllText(Data("HillPlan.csv")));
        var city = new FlatPlan("City", File.ReadAllText(Data("CityPlan.csv")));

        var tramLanding = TramVisit.Landings(destination: true)[0];
        var tramEnd = new Vector2(tramLanding.X, tramLanding.Z);
        // Fotografie street landing from Astra's placement (X, Z of (−1.966, 0.676, 34.374)).
        var fotografie = new Vector2(-1.966f, 34.374f);
        var konvarce = Map.Starts[3];
        var radlicka = Map.Starts[1];
        // Known-good walk back from Checks/FootTraffic/TramRoundTrip.cs.
        var reference = new[] { new Vector2(1.867f, -35.798f), new Vector2(1.867f, -27.298f),
            new Vector2(-.133f, -18.298f), new Vector2(-2.133f, -16.298f), new Vector2(-16.133f, -10.298f),
            new Vector2(-18.133f, -8.298f), new Vector2(-36.133f, -1.298f) };
        SaloonBodyChanged();
        // The saloon's landing moves the end of the A* search by 30 cm.
        // Its shorter diagonal crosses z=-35.8 at x=5.5, then rejoins the
        // existing approach. Keep the GT and crossover reference unchanged.
        var saloonReference = (Vector2[])reference.Clone();
        saloonReference[0] = new Vector2(5.5f, -35.798f);
        foreach (var vehicle in Bodies)
        {
            string car = vehicle == VehicleBody.Gt ? "GT" : vehicle.ToString().ToLowerInvariant();
            bool saloon = vehicle == VehicleBody.Saloon;
            var tramRoute = Case(scene, $"Tram end → {car} at Anděl", andel, tramEnd, 0, saloon ? 165 : 330, vehicle, From.Tram);
            float worst = 0;
            foreach (var r in saloon ? saloonReference : reference) worst = Max(worst, ToPolyline(r, tramRoute));
            Console.WriteLine($"  Tram return reference points within {worst:F2} m of the route");
            Check(worst < 3, "Tram route strays from the known-good walk back");
            Case(scene, $"Anděl flat door → {car} at Anděl", andel, city.Door + city.Outward*.6f, 0, 120, vehicle, From.CityFlat);
            Case(scene, $"Garden flat door → {car} on Na Konvářce", konvarce, hill.Door + hill.Outward*.6f, 0, 300, vehicle, From.HillFlat);
            Case(scene, $"North court → {car} on Radlická", radlicka, new Vector2(-77, -372), 0, 300, vehicle);
            Case(scene, $"Fotografie landing → {car} at Anděl", andel, fotografie, 180, 120, vehicle, From.Fotografie);
        }

        Failures(scene, andel, tramEnd);
        Incremental(scene, andel, tramEnd, konvarce, hill.Door + hill.Outward*.6f);
        BlockedDoor(andel);
        OverPoints(scene, andel, tramEnd);
        LiveBlock(andel, fotografie);
        GuideLifecycle(scene, andel, tramEnd, fotografie);
        GuideSnags();
        GarageReturns(scene);
        Console.WriteLine(failures == 0 ? "PASS  FootRoute" : $"FAIL  {failures} FootRoute checks");
        Environment.Exit(failures == 0 ? 0 : 1);
    }

    static Vector2[] Case(Scene scene, string name, FreeDriveMap.Place gt, Vector2 start, float facing, float limit,
                          VehicleBody vehicle, From origin = From.Street)
    {
        scene.Park(gt.X, gt.Z, gt.Yaw, vehicle);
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
        Check(scene.Walk.DoorPassage(Route.Side), name + " ends at a landing with a blocked door passage");
        Console.WriteLine("  points " + string.Join(" ", Array.ConvertAll(first, p => $"({p.X:F1},{p.Y:F1})")));
        // The same route in small steps, as the map plans it.
        scene.Walk.Arrive(scene.Car, start, facing);
        var steps = Sliced(scene.Walk, 48, out double worstMs, out long sliceBytes);
        bool equal = Route.Result == FootRouteResult.Found && Route.Count == first.Length;
        for (int i = 0; equal && i < first.Length; ++i) equal = Route[i] == first[i];
        Check(equal, name + " incremental plan differs from the full plan");
        Check(sliceBytes == 0, name + " incremental plan allocated");
        Console.WriteLine($"  incremental, 48 leg tests a step: {steps} steps, slowest {worstMs:F2} ms, {SlowSteps} over 2 ms, {sliceBytes} B allocated");
        foreach (int hz in new[] { 24, 30, 60, 144 }) Replay(scene, name, gt, start, facing, hz, vehicle, origin);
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
    static void Replay(Scene scene, string name, FreeDriveMap.Place gt, Vector2 start, float facing, int hz,
                       VehicleBody vehicle, From origin)
    {
        scene.Park(gt.X, gt.Z, gt.Yaw, vehicle);
        LeaveLocation(scene, origin, start, facing, hz);
        var rng = new Random(hz);
        var parked = (scene.Car.X, scene.Car.Z, scene.Car.Yaw);
        int frames = 0;
        float time = 0;
        var walk = scene.Walk;
        Guide.Cancel();
        Check(Guide.Request(walk, scene.Car), name + " could not request the live guide");
        int planningFrames = 0;
        while (Guide.Planning && planningFrames++ < 10000)
            Guide.Step(walk, scene.Car, street: true, pausedMap: true, 1f / hz);
        var route = Guide.Route;
        Check(route.Result == FootRouteResult.Found, $"{name} {hz} Hz live map produced {route.Result}");
        int version = route.Version;
        while (time < 400)
        {
            float dt = (1f / hz) * (.7f + .6f * (float)rng.NextDouble());
            Guide.Step(walk, scene.Car, street: true, pausedMap: false, dt);
            if (!Guide.Planning && route.Count == 0) break;
            int next = route.Next;
            Vector2 aim = route.Count > 0 ? route[next] - scene.At : default;
            bool last = next == route.Count - 1;
            if (last && aim.Length() < .15f && walk.CanEnter) break;
            var body = walk.Body;
            scene.Vehicles.Step(scene.Car, dt, body);
            float axis = Min(1, aim.Length() * (last ? 2.4f : 4));
            walk.Step(dt, axis, 0, false, Yaw(aim) - walk.Yaw, 0);
            scene.Crowd.Step(scene.Car, dt, walk.Body);
            time += dt;
            ++frames;
        }
        float walked = walk.Distance;
        int detours = route.Detours;
        Check(parked == (scene.Car.X, scene.Car.Z, scene.Car.Yaw), name + " moved the GT");
        bool inCar = walk.TryEnter();
        Guide.Step(walk, scene.Car, street: false, pausedMap: false, 0);
        Check(!Guide.Requested && route.Count == 0, "Seat entry left the return guide on-screen");
        Check(inCar, $"{name} at {hz} Hz could not enter from {scene.At} after {time:F1} s");
        Console.WriteLine($"  {hz} Hz guide: {planningFrames} map frames, {time:F1} s, {walked:F1} m walked, {frames} frames, {route.Version - version} replans, {detours} detours, entered={inCar}");
    }

    static void SaloonBodyChanged()
    {
        var car = new DriveModel();
        car.Reset(0, 0, 45);
        var guide = new WalkBackGuide();
        var walk = new WalkModel((x,z) => new DriveSurface(0), Array.Empty<DriveObstacle>());
        foreach (var type in Bodies)
        {
            if (car.Body != type) Check(car.TrySwitchVehicle(type), "Select body for resident tests");
            var body = new StreetLife.Vehicle(car);
            var nose = body.Forward * 2.135f;
            bool longer = type == VehicleBody.Saloon;
            Check(body.Overlap(nose, 0) == longer && (body.Clearance(-nose) < 0) == longer &&
                body.Approaching(nose + body.Forward * 1.4f) == longer, "Resident used wrong bumper for " + type);
        }
        Check(walk.TryExit(car) && walk.Position == walk.DoorLanding(-1) &&
            walk.DoorPassage(-1) && walk.DoorPassage(1) && guide.Request(walk, car), "Saloon guidance setup");
        Check(car.TrySwitchVehicle(VehicleBody.Gt), "Simulate replacement of parked saloon");
        guide.Step(walk, car, true, false, 1f/60);
        Check(!guide.Requested && !walk.CanEnter, "Replaced saloon retained a stale landing");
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
        memory += FootRoute.MaxCells * (4L + 4 + 4 + 4 + 1) + (FootRoute.MaxExpansions*8L + 16) * 8 + 4096L*12 + FootRoute.DefaultMaxPoints*8L;
        Console.WriteLine($"Fixed buffers: {memory / 1048576.0:F1} MiB");
    }

    // Plan with Begin and Step like the map does, timing every step.
    static int SlowSteps;

    static int Sliced(WalkModel walk, int budget, out double worstMs, out long bytes)
    {
        int steps = 0;
        worstMs = 0;
        int slow = 0;
        float progress = 0;
        var clock = new Stopwatch();
        bytes = GC.GetAllocatedBytesForCurrentThread();
        var result = Route.Begin(walk);
        while (result == FootRouteResult.Running)
        {
            clock.Restart();
            result = Route.Step(budget);
            double ms = clock.Elapsed.TotalMilliseconds;
            worstMs = Math.Max(worstMs, ms);
            if (ms > 2) ++slow;
            ++steps;
            if (Route.Progress < progress) { Check(false, "Progress went backwards"); break; }
            progress = Route.Progress;
            if (result == FootRouteResult.Running && Route.Count != 0) { Check(false, "Points shown before the plan finished"); break; }
        }
        bytes = GC.GetAllocatedBytesForCurrentThread() - bytes;
        SlowSteps = slow;
        return steps;
    }

    static void Incremental(Scene scene, FreeDriveMap.Place gt, Vector2 tramEnd, FreeDriveMap.Place hillCar, Vector2 hillDoor)
    {
        // Worst case for one step: the hill search, at three budgets.
        scene.Park(hillCar.X, hillCar.Z, hillCar.Yaw);
        foreach (int budget in new[] { 16, 48, 128 })
        {
            scene.Walk.Arrive(scene.Car, hillDoor, 0);
            int steps = Sliced(scene.Walk, budget, out double worst, out long bytes);
            Console.WriteLine($"Garden flat in steps of {budget} leg tests: {steps} steps, slowest {worst:F2} ms, {SlowSteps} over 2 ms, {bytes} B, {Route.Result}");
            Check(Route.Result == FootRouteResult.Found && bytes == 0, $"Sliced hill plan at {budget}");
        }

        // Cancel: no result, nothing shown, nothing running.
        scene.Park(gt.X, gt.Z, gt.Yaw);
        scene.Walk.Arrive(scene.Car, tramEnd, 0);
        Route.Begin(scene.Walk);
        Route.Step(200);
        Route.Cancel();
        Check(Route.Result == FootRouteResult.Cancelled && Route.Count == 0 && !Route.Planning && Route.Track(tramEnd) == -1,
            "Cancel left a plan behind");
        Check(Route.Step(1000) == FootRouteResult.Cancelled, "Step resumed a cancelled plan");

        // Restart on motion: a plan in progress starts again from where the walker now stands.
        scene.Walk.Arrive(scene.Car, tramEnd, 0);
        Route.Update(scene.Walk, 200);
        int version = Route.Version;
        var moved = tramEnd + new Vector2(0, 3);
        scene.Walk.Arrive(scene.Car, moved, 0);
        Route.Update(scene.Walk, 200);
        Check(Route.Version == version + 1, "Moving the walker did not restart the plan");
        int frames = 0;
        long bytes0 = GC.GetAllocatedBytesForCurrentThread();
        while (Route.Planning && frames < 100000) { Route.Update(scene.Walk, 48); ++frames; }
        long garbage = GC.GetAllocatedBytesForCurrentThread() - bytes0;
        Check(Route.Result == FootRouteResult.Found && Route[0] == moved, "Restarted plan does not start at the walker");
        Check(garbage == 0, $"Update allocated {garbage} B");
        Console.WriteLine($"Restart on motion: version {version} → {Route.Version}, {frames} frames of 48 leg tests, starts at the walker, {garbage} B");
        // A finished route is kept while the walker follows it, and dropped when they stray.
        version = Route.Version;
        Route.Update(scene.Walk, 48);
        Check(Route.Version == version && Route.Count > 0, "A current route was replanned");
        scene.Walk.Arrive(scene.Car, moved + new Vector2(FootRoute.StrayDistance + 4, 0), 0);
        Route.Update(scene.Walk, 1);
        Check(Route.Version == version + 1 && Route.Count == 0, "A route the walker left was still shown");

        // Stale result: the car pose changes under a finished route.
        scene.Walk.Arrive(scene.Car, tramEnd, 0);
        Route.Plan(scene.Walk);
        var oldEnd = Route[Route.Count - 1];
        version = Route.Version;
        // Move the car along the kerb to the first place it can be left again.
        bool left = false;
        float ahead = Sin(gt.Yaw * PI / 180), north = Cos(gt.Yaw * PI / 180);
        foreach (float shift in new[] { 8f, -8f, 12f, -12f, 5f, -5f })
        {
            scene.Walk.Reset();
            scene.Car.Reset(gt.X + ahead*shift, gt.Z + north*shift, gt.Yaw);
            if (left = scene.Walk.TryExit(scene.Car)) break;
        }
        if (!left) throw new Exception("Cannot move the car along the kerb at start 1");
        scene.Walk.Arrive(scene.Car, tramEnd, 0);
        Route.Update(scene.Walk, 1);
        Check(Route.Version == version + 1 && Route.Count == 0, "Old points survived a car move");
        while (Route.Planning) Route.Update(scene.Walk, 128);
        var end = Route.Count > 0 ? Route[Route.Count - 1] : default;
        Console.WriteLine($"Car moved under a finished route: old points dropped, new plan {Route.Result}, ends at ({end.X:F1}, {end.Y:F1}) not ({oldEnd.X:F1}, {oldEnd.Y:F1})");
        Check(Route.Result != FootRouteResult.Found || Vector2.Distance(end, oldEnd) > 1, "New route ends at the old landing");

        // Too far: answered in the first call, and not searched again every frame.
        var far = Map.Starts[5];
        scene.Park(far.X, far.Z, far.Yaw);
        scene.Walk.Arrive(scene.Car, tramEnd, 0);
        Route.Clear();
        Route.Update(scene.Walk, 48);
        version = Route.Version;
        int tests = Route.LegTests;
        Route.Update(scene.Walk, 48);
        Check(Route.Result == FootRouteResult.TooFar && Route.Count == 0 && Route.Version == version && tests <= 2,
            $"Too far: {Route.Result}, {tests} leg tests, version {version} → {Route.Version}");
        Console.WriteLine($"Too far from the car: {Route.Result} on the first frame, {tests} leg tests, not retried while standing still");
    }

    // A thin rail between the left door and its landing. The landing itself
    // stays reachable round the rail ends, so a planner that checked only the
    // approach would lead the player to a door they cannot open from there.
    static void BlockedDoor(FreeDriveMap.Place gt)
    {
        var car = new DriveModel();
        car.SetEnvironment(Ground.Sample);
        car.SetObstacles(Ground.Obstacles);
        car.Reset(gt.X, gt.Z, gt.Yaw);
        var probe = new WalkModel(Ground);
        if (!probe.TryExit(car)) throw new Exception("Cannot leave GT at start 1");
        Vector2 centre = probe.ParkedCentre, outward = Vector2.Normalize(probe.DoorLanding(-1) - centre);
        Vector2 railAt = centre + outward*(DriveModel.HalfWidth + .36f);
        var rail = new DriveObstacle(railAt.X, railAt.Y, .03f, .9f, gt.Yaw);
        var obstacles = new DriveObstacle[Ground.Obstacles.Length + 1];
        Array.Copy(Ground.Obstacles, obstacles, Ground.Obstacles.Length);
        obstacles[^1] = rail;
        var walk = new WalkModel(Ground.Sample, obstacles);
        car.Reset(gt.X, gt.Z, gt.Yaw);
        if (!walk.TryExit(car)) throw new Exception("Cannot leave GT beside the rail");
        bool leftOpen = walk.DoorPassage(-1), rightOpen = walk.DoorPassage(1);
        var route = new FootRoute();
        foreach (float d in new[] { 6f, 4f, 8f, 3f, 10f })
        {
            Vector2 start = walk.DoorLanding(-1) + outward*d;
            walk.Arrive(car, start, 0);
            if (route.Plan(walk) != FootRouteResult.StartBlocked) break;
        }
        float h = walk.GroundY;
        bool landingReachable = walk.Walkable(walk.DoorLanding(-1) + outward*1.2f + Vector2.Normalize(new Vector2(-outward.Y, outward.X))*1.6f,
                                              walk.DoorLanding(-1), ref h);
        Console.WriteLine($"Rail at the left door: passages left={leftOpen} right={rightOpen}, left landing walkable from the side={landingReachable}, " +
                          $"plan {route.Result} to side {route.Side}, {route.Length:F1} m");
        Check(!leftOpen && rightOpen && landingReachable, "Rail scenario did not block only the left door passage");
        Check(route.Result == FootRouteResult.Found && route.Side == 1, "Route led to the door blocked by the rail");
        bool entered = false;
        if (route.Result == FootRouteResult.Found)
        {
            walk.Arrive(car, route[route.Count - 1], 0);
            entered = walk.TryEnter();
        }
        Check(entered, "Could not get in at the end of the rail route");
    }

    // More corners than the point budget: a clean failure, never a partial route.
    static void OverPoints(Scene scene, FreeDriveMap.Place gt, Vector2 tramEnd)
    {
        var small = new FootRoute(4);
        scene.Park(gt.X, gt.Z, gt.Yaw);
        scene.Walk.Arrive(scene.Car, tramEnd, 0);
        var result = small.Plan(scene.Walk);
        Check(result == FootRouteResult.OverBudget && small.Count == 0 && small.Side == 0 && small.Length == 0 &&
              small.Track(tramEnd) == -1, $"Corner reduction over budget gave {result} with {small.Count} points");
        scene.Walk.Arrive(scene.Car, tramEnd, 0);
        small.Begin(scene.Walk);
        while (small.Step(32) == FootRouteResult.Running)
            if (small.Count != 0) { Check(false, "Partial points while reducing"); break; }
        Check(small.Result == FootRouteResult.OverBudget && small.Count == 0, "Sliced corner budget failure");
        Console.WriteLine($"Tram route with a 4-point budget: {result}, no points (full and sliced)");
    }

    // A live actor standing on the next leg is reported before unpausing.
    static void LiveBlock(FreeDriveMap.Place gt, Vector2 start)
    {
        var live = new DriveObstacle[1];
        live[0] = new DriveObstacle(9999, 9999, .3f, .3f, 0);
        var car = new DriveModel();
        car.SetEnvironment(Ground.Sample);
        car.SetObstacles(Ground.Obstacles);
        car.Reset(gt.X, gt.Z, gt.Yaw);
        var walk = new WalkModel(Ground, live, null, Steps);
        if (!walk.TryExit(car)) throw new Exception("Cannot leave GT at start 1");
        walk.Arrive(car, start, 180);
        var route = new FootRoute();
        route.Plan(walk);
        int clear = route.LiveObstruction(walk);
        Vector2 a = route[0], b = route[1], mid = a + (b - a) * Math.Min(.5f, 4 / Vector2.Distance(a, b));
        live[0] = new DriveObstacle(mid.X, mid.Y, .3f, .3f, 0);
        long bytes = GC.GetAllocatedBytesForCurrentThread();
        int blocked = route.LiveObstruction(walk);
        bytes = GC.GetAllocatedBytesForCurrentThread() - bytes;
        live[0] = new DriveObstacle(9999, 9999, .3f, .3f, 0);
        int after = route.LiveObstruction(walk);
        Console.WriteLine($"Live obstruction from Fotografie: clear={clear}, resident on the first leg={blocked}, moved away={after}, {bytes} B");
        Check(route.Result == FootRouteResult.Found && clear == -1 && blocked == 1 && after == -1 && bytes == 0,
            "Live obstruction not reported on the first leg");
    }
}
