using System;
using System.Diagnostics;
using System.IO;
using System.Numerics;
using PragueDrive;
using PragueDrive.Signals;
using static System.MathF;

static partial class Program
{
    const int DistrictHz = 30;
    const float DistrictDt = 1f / DistrictHz;

    static void DistrictWalks(bool replay, string filter)
    {
        var hill = new FlatPlan("Hill", File.ReadAllText(Data("HillPlan.csv")));
        var city = new FlatPlan("City", File.ReadAllText(Data("CityPlan.csv")));
        var garage = HillGarage.At(.36f, -3.5f);
        var inGarage = new FreeDriveMap.Place(0, garage.X, garage.Y, HillGarage.OutwardYaw, HillGarage.Name);
        var cases = new[] {
            ("Garden flat to Anděl", Map.Starts[0], hill.Door + hill.Outward * .6f, From.HillFlat),
            ("Anděl flat to Na Konvářce", Map.Starts[3], city.Door + city.Outward * .6f, From.CityFlat),
            ("Fotografie to Na Konvářce", Map.Starts[3], new Vector2(-1.966f, 34.374f), From.Fotografie),
            ("Nádražní arrival to Pod Děvínem", Map.Starts[4], default, From.Tram),
            ("Anděl return arrival to the garage bay", inGarage, default, From.ReturnTram),
            ("Garage workshop to Radlická", Map.Starts[1], HillGarage.At(0, -2.9f), From.Street),
            ("Franty Kocourka link to Pod Děvínem", Map.Starts[4], new Vector2(-32.339f, -1349.962f), From.Street)
        };
        bool matched = false;
        foreach (var (name, park, start, origin) in cases)
        {
            if (!name.Contains(filter, StringComparison.OrdinalIgnoreCase)) continue;
            matched = true;
            DistrictWalk(name, park, start, origin, false, replay);
            DistrictWalk(name, park, start, origin, true, replay);
        }
        Check(matched, "No district walk matched " + filter);
        DistrictLifecycle();
        DistrictSignal();
        DistrictLimits();
        Console.WriteLine(failures == 0 ? "PASS  District walk-back" : $"FAIL  {failures} district walk-back checks");
    }

    static void DistrictWalk(string label, FreeDriveMap.Place park, Vector2 start, From origin, bool crossover, bool replay)
    {
        string name = $"{label} ({(crossover ? "crossover" : "GT")})";
        var scene = new Scene(bothTrams: true);
        scene.Park(park.X, park.Z, park.Yaw, crossover);
        LeaveLocation(scene, origin, start, 0, DistrictHz);
        var walk = scene.Walk;
        var car = scene.Car;
        var parked = walk.ParkedCentre;
        start = scene.At;
        float straight = Vector2.Distance(start, parked);
        Check(straight > FootRoute.MaxRange, name + " did not start beyond local range");
        var plan = AndelJunction.Plan();
        var lights = new SignalController(plan);
        var occupancy = new JunctionOccupancy(plan, 32);
        var signals = new PlayerJunction(lights, occupancy);
        scene.Vehicles.Signals(lights, occupancy);
        lights.Start();
        var guide = new WalkBackGuide(signals.RedCrossingAhead);
        Check(guide.Request(walk, car), name + " could not request the production guide");
        var clock = Stopwatch.StartNew();
        var tramStation = scene.Vehicles.Tram.Station;
        var signalClock = lights.Clock;
        var crowdClock = scene.Crowd.Clock;
        int slices = 0;
        float progress = 0;
        while (guide.Planning && slices++ < 8000)
        {
            guide.Step(walk, car, street: true, pausedMap: true, DistrictDt);
            if (!guide.Planning) break;
            Check(guide.Count == 0 && guide.Progress >= progress && guide.Progress <= 1,
                name + " showed an unfinished route or invalid progress");
            progress = guide.Progress;
        }
        Check(scene.At == start && walk.ParkedCentre == parked &&
              scene.Vehicles.Tram.Station == tramStation && scene.Crowd.Clock == crowdClock && lights.Clock == signalClock,
              name + " advanced a simulation actor on the map");
        var far = guide.Far;
        if (far?.Result != DistrictRouteResult.Staged)
        {
            Check(false, $"{name} gave {far?.Result} after {slices} map updates");
            return;
        }
        Check(far.Count > 1 && far.Length >= straight - 3 && far.Length < straight * 1.6f,
            name + " long route is incomplete or needlessly long");
        Check((far.Side == -1 || far.Side == 1) && walk.DoorPassage(far.Side) &&
            far[far.Count - 1] == walk.DoorLanding(far.Side), name + " did not mark a usable door landing");
        // The shorter route to the tight garage bay explores more of the hillside.
        int workLimit = park.Name == HillGarage.Name ? 150000 : 75000;
        Check(far.LegTests < workLimit, name + " exceeded the planning work limit");
        Console.WriteLine($"PLAN  {name}: {straight:F0} m straight, {far.Length:F0} m on the line, {far.Count} points, " +
                          $"{far.Expanded:N0} nodes, {far.LegTests:N0} leg units, {slices} map updates, {clock.Elapsed.TotalSeconds:F2} s");
        float floor = walk.GroundY;
        for (int i = 1; i < far.Count; ++i)
            Check(Vector2.Distance(far[i - 1], far[i]) <= DistrictRoute.MaxLeg + .01f &&
                walk.Walkable(far[i - 1], far[i], ref floor), name + " published a long or non-walkable leg");
        if (!replay) return;
        ReplayDistrict(scene, guide, lights, signals, name);
    }

    static void ReplayDistrict(Scene scene, WalkBackGuide guide, SignalController lights,
                               PlayerJunction signals, string name)
    {
        var walk = scene.Walk;
        var car = scene.Car;
        Vector2 previous = scene.At;
        float stuck = 0, sidestep = 0, longest = 0;
        int side = 1, evasions = 0, plans = 0, lastVersion = guide.Far.Version;
        bool handed = false;
        for (int frame = 0; frame < 2600 * DistrictHz; ++frame)
        {
            guide.Step(walk, car, street: true, pausedMap: false, DistrictDt);
            handed |= !guide.Distant && guide.Count > 0;
            if (guide.Far.Version != lastVersion) { lastVersion = guide.Far.Version; ++plans; }
            if (walk.CanEnter && guide.Count > 0 && Vector2.DistanceSquared(scene.At, guide[guide.Count - 1]) < .18f)
            {
                float metres = walk.Distance;
                Check(walk.TryEnter() && !walk.Active && metres > FootRoute.MaxRange, name + " missed the car door");
                Check(handed, name + " missed the handover to the precise door route");
                Console.WriteLine($"WALK  {name}: {metres:F0} m at {DistrictHz} Hz, {frame * DistrictDt:F0} s, " +
                                  $"handover={handed}, {plans} replans, {evasions} side steps");
                return;
            }

            signals.WalkAt(walk.X, walk.Z);
            if (guide.WaitForSignal) signals.Press(walk.X, walk.Z);
            lights.Step(DistrictDt);
            scene.Vehicles.Step(car, DistrictDt, walk.Body);
            Vector2 aim = guide.Count == 0 ? default : guide[Math.Max(1, guide.Next)] - scene.At;
            bool waiting = false;
            if (aim.LengthSquared() > 1e-4f)
            {
                var near = Vector2.Normalize(aim) * Min(1.1f, aim.Length());
                waiting = !walk.LiveClear(scene.At, scene.At + near) || signals.RedCrossingAhead(scene.At, scene.At + near);
                if (stuck > 6 && sidestep <= 0)
                {
                    side = -side;
                    sidestep = 1.15f;
                    ++evasions;
                }
                if (sidestep > 0)
                {
                    aim = side * new Vector2(-aim.Y, aim.X);
                    sidestep -= DistrictDt;
                    waiting = signals.RedCrossingAhead(scene.At, scene.At + Vector2.Normalize(aim));
                }
            }
            float throttle = waiting ? 0 : Min(1, aim.Length() * 3);
            walk.Step(DistrictDt, throttle, 0, false, throttle == 0 ? 0 : Yaw(aim) - walk.Yaw, 0);
            scene.Crowd.Step(car, DistrictDt, walk.Body);
            if (Vector2.DistanceSquared(scene.At, previous) > .35f * .35f)
            {
                previous = scene.At;
                stuck = 0;
            }
            else if (guide.Count > 0) stuck += DistrictDt;
            if (guide.Count == 0 && !guide.Planning) break;
            longest = Max(longest, stuck);
            if (stuck > 70f) break;
        }
        var next = guide.Count == 0 ? scene.At : guide[Math.Max(1, guide.Next)];
        Check(false, $"{name} missed the door at {scene.At}, next {next}, static line {guide.Far.Result}/{guide.Route.Result}, " +
                     $"walked {walk.Distance:F0} m, longest pause {longest:F1} s, red {guide.WaitForSignal}, blocker {guide.Blocked}");
    }

    static void DistrictLifecycle()
    {
        var scene = new Scene();
        var park = Map.Starts[0];
        scene.Park(park.X, park.Z, park.Yaw);
        var walk = scene.Walk;
        var start = new Vector2(-30.439f, -1350.586f); // #248 link at chainage 22 m
        walk.Arrive(scene.Car, start, 0);
        var guide = new WalkBackGuide();
        var pad = new WalkPad();
        pad.Step(WalkPadContext.Map, true, default, 0, default);
        var press = pad.Step(WalkPadContext.Map, true, new WalkPadSample(PadButtons.Y, 0, 0, 0, 0), 0, default);
        Check(press.Has(WalkCommand.WalkBack) && guide.Request(walk, scene.Car), "Map Y could not request the district route");
        Check(!pad.Step(WalkPadContext.Map, true, new WalkPadSample(PadButtons.Y, 0, 0, 0, 0), 0, default)
            .Has(WalkCommand.WalkBack), "Held map Y toggles repeatedly");
        guide.Step(walk, scene.Car, true, true, 0);
        Check(guide.Planning && guide.Count == 0, "District plan showed incomplete points");
        guide.Cancel();
        guide.Step(walk, scene.Car, true, true, 0);
        Check(!guide.Requested && !guide.Planning && guide.Count == 0, "Cancelled district plan restarted by itself");
        guide.Request(walk, scene.Car);
        guide.Step(walk, scene.Car, true, true, 0);
        int version = guide.Far.Version;
        walk.Arrive(scene.Car, new Vector2(-60.249f, -1342.190f), 0);
        guide.Step(walk, scene.Car, true, true, 0);
        Check(guide.Far.Version == version, "A paused-map check restarted the planner before play resumed");
        guide.Step(walk, scene.Car, true, false, DistrictDt);
        Check(guide.Far.Version > version, "The changed walking position did not replan");
        int slices = 0;
        while (guide.Planning && slices++ < 8000) guide.Step(walk, scene.Car, true, true, 0);
        Check(guide.Count > 1, "The #248 link did not plan to Anděl");
        int obstacleSlot = scene.Vehicles.Boxes.Length - 1;
        var saved = scene.Vehicles.Boxes[obstacleSlot];
        if (guide.Count > 1)
        {
            var leg = guide[1] - scene.At;
            var occupied = scene.At + Vector2.Normalize(leg) * Min(leg.Length() * .5f, 2);
            scene.Vehicles.Boxes[obstacleSlot] = new DriveObstacle(occupied.X, occupied.Y, .35f, .35f, 0);
        }
        guide.Inspect(walk);
        Check(guide.Blocked, "A passing vehicle on the district line did not warn");
        scene.Vehicles.Boxes[obstacleSlot] = saved;
        guide.Inspect(walk);
        Check(!guide.Blocked && guide.Count > 1, "Clearing live traffic discarded the district line");
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 600; ++i) guide.Step(walk, scene.Car, true, false, DistrictDt);
        Check(GC.GetAllocatedBytesForCurrentThread() == before, "Steady district guidance allocated memory");
        Check(scene.Car.TrySwitchVehicle(), "District fixture could not switch car");
        guide.Step(walk, scene.Car, true, false, DistrictDt);
        Check(!guide.Requested && guide.Count == 0, "A switched car retained its district line");
        Console.WriteLine("PASS  Controller map edge, map pause, district replan, cancellation and zero steady allocations");
    }

    static void DistrictSignal()
    {
        var plan = AndelJunction.Plan();
        var controller = new SignalController(plan);
        var signals = new PlayerJunction(controller, new JunctionOccupancy(plan, 32));
        var path = Array.Find(AndelJunction.Crossings, c => c.Id == "WalkSouth").Points;
        var end = new Vector2(path[0], path[1]);
        var axis = Vector2.Normalize(new Vector2(path[2], path[3]) - end);
        var from = end - axis * 2.3f;
        var to = end + axis;
        controller.Start();
        Check(signals.RedCrossingAhead(from, to), "No district wait cue when entering red stripes");
        Check(!signals.RedCrossingAhead(end, to), "A walker already on the stripes was told to stop");
        int group = plan.Index("WalkSouth");
        controller.RequestWalk(group);
        for (int i = 0; i < 10000 && controller.Walk(group) != WalkAspect.Walk; ++i)
            controller.Step(DistrictDt);
        Check(controller.Walk(group) == WalkAspect.Walk && !signals.RedCrossingAhead(from, to),
            "The cue did not clear when a requested walk signal turned green");
        Console.WriteLine("PASS  Real Anděl walk signal, wait before entering and clear an occupied crossing");
    }

    static void DistrictLimits()
    {
        static DriveSurface Height(float x, float z) => new DriveSurface(0, DriveSurfaceKind.Sidewalk);
        var walls = new[] {
            new DriveObstacle(-10.2f, -1510.2f, -9.8f, -1489.8f),
            new DriveObstacle(9.8f, -1510.2f, 10.2f, -1489.8f),
            new DriveObstacle(-10.2f, -1510.2f, 10.2f, -1509.8f),
            new DriveObstacle(-10.2f, -1490.2f, 10.2f, -1489.8f)
        };
        var car = new DriveModel();
        car.SetEnvironment(Height);
        car.Reset(0, -1000, 0);
        var route = new DistrictRoute();
        var walker = new WalkModel(Height, walls);
        Check(walker.TryExit(car), "Could not initialize the sealed-yard test");
        walker.Arrive(car, new Vector2(.4f, -1500.3f), 0);
        Check(route.Plan(walker) == DistrictRouteResult.Exhausted && route.FineTried && route.Count == 0,
            "A sealed courtyard published a route");
        walker.Arrive(car, new Vector2(-10, -1500.3f), 0);
        Check(route.Plan(walker) == DistrictRouteResult.StartBlocked && route.Count == 0,
            "A walker inside the wall received a route");

        walker = new WalkModel(Height, Array.Empty<DriveObstacle>());
        Check(walker.TryExit(car), "Could not initialize the budget test");
        walker.Arrive(car, new Vector2(.4f, -1500.3f), 0);
        var limited = new DistrictRoute(maxExpansions: 28);
        Check(limited.Plan(walker) == DistrictRouteResult.Partial && limited.Side == 0 && limited.Count > 1,
            "A useful partial route did not publish a safe stage without choosing a door");
        var tiny = new DistrictRoute(maxExpansions: 3);
        Check(tiny.Plan(walker) == DistrictRouteResult.OverBudget && tiny.Count == 0,
            "An unhelpful partial route escaped the planning budget");
        Console.WriteLine("PASS  Sealed yard, blocked start and useful work-limited stages");
    }
}
