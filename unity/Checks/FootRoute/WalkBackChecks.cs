using System;
using System.IO;
using System.Numerics;
using System.Reflection;
using PragueDrive;

static partial class Program
{
    enum From { Street, CityFlat, HillFlat, Tram, Fotografie, ReturnTram }
    static readonly WalkBackGuide Guide = new WalkBackGuide();
    static readonly ConstructorInfo ShopVisit = typeof(FlatVisit).GetConstructor(
        BindingFlags.Instance | BindingFlags.NonPublic, null,
        new[] { typeof(string), typeof(string), typeof(string) }, null);

    static void LeaveLocation(Scene scene, From origin, Vector2 start, float facing, int hz)
    {
        var walker = scene.Walk;
        if (origin == From.Tram || origin == From.ReturnTram)
        {
            RideToTerminus(scene, hz, origin == From.ReturnTram);
            return;
        }
        if (origin == From.Fotografie)
        {
            Check(walker.TryLanding(start, .676f, facing), "Fotografie street landing is not walkable");
            if (ShopVisit != null && File.Exists(Data("PrintShopPlan.csv")))
            {
                var shopVisit = (FlatVisit)ShopVisit.Invoke(new object[] { File.ReadAllText(Data("HillPlan.csv")),
                    File.ReadAllText(Data("CityPlan.csv")), File.ReadAllText(Data("PrintShopPlan.csv")) });
                var shop = shopVisit.AtDoor(walker);
                if (shop?.Title != "Fotografie") throw new InvalidOperationException("Missed the Fotografie entrance");
                VisitInterior(scene, shopVisit, shop, start, hz);
            }
            return;
        }
        walker.Arrive(scene.Car, start, facing);
        if (origin == From.Street) return;

        // The production visit reserves the outdoor walker through entry
        // and release. The route starts from that same outdoor instance.
        var visit = new FlatVisit(File.ReadAllText(Data("HillPlan.csv")), File.ReadAllText(Data("CityPlan.csv")));
        var flat = origin == From.HillFlat ? visit.Hill : visit.City;
        VisitInterior(scene, visit, flat, start, hz);
    }

    static void VisitInterior(Scene scene, FlatVisit visit, FlatPlan flat, Vector2 start, int hz)
    {
        var walker = scene.Walk;
        Check(visit.Enter(walker, scene.Car) && visit.Inside == flat, "Could not enter the fixture flat");
        for (int i = 0; i < 4 * hz && !visit.CanLeave; ++i)
        {
            var inside = flat.Walker;
            var toward = flat.Places["exit"] - new Vector2(inside.X, inside.Z);
            inside.Step(1f / hz, Math.Min(1, toward.Length()), 0, false, Yaw(toward) - inside.Yaw, 0);
        }
        Check(visit.CanLeave, $"Fixture missed the production {flat.Title} exit");
        visit.Reset();
        Check(new Vector2(walker.X, walker.Z) == start && walker.AtParkedVehicle(scene.Car),
            "Flat exit did not preserve the outdoor landing or the parked car");
    }

    static void RideToTerminus(Scene scene, int hz, bool returning = false)
    {
        var car = scene.Car;
        var tram = returning ? scene.Vehicles.ReturnTram : scene.Vehicles.Tram;
        string start = returning ? "Nádražní" : "Anděl";
        string end = returning ? "Anděl" : "Nádražní";
        var walker = scene.Walk;
        var visit = new TramVisit();
        float dt = 1f / hz;
        walker.Arrive(car, returning ? TramVisit.ReturnPin : TramVisit.Pin, 0);
        var answer = visit.Call(walker, tram, car);
        Check(answer <= TramWait.Holding, $"Boarding request from {start} gave {answer}");
        for (int frame = 0; frame < 14 * hz && !tram.Aboard; ++frame)
        {
            visit.Advance(dt, walker, tram, car);
            if (!visit.Busy && tram.SafeBoarding && !tram.Aboard) visit.Call(walker, tram, car);
            scene.Vehicles.Step(car, dt, tram.Aboard ? default : walker.Body);
        }
        if (!tram.Aboard) throw new InvalidOperationException("Return-route fixture could not board at " + start);
        for (int frame = 0; frame < 48 * hz && !(tram.SafeAlighting && tram.StopType == TramStop.FarEnd); ++frame)
        {
            scene.Vehicles.Step(car, dt);
            scene.Crowd.Step(car, dt, default, new Vector2(tram.X, tram.Z));
        }
        if (!TramVisit.TryLeave(walker, tram, car)) throw new InvalidOperationException("Return-route fixture could not alight at " + end);
        Check(walker.CarDistance > 140 && walker.AtParkedVehicle(car), "Tram transfer moved the car or missed " + end);
    }

    static void GuideLifecycle(Scene scene, FreeDriveMap.Place gt, Vector2 tramEnd, Vector2 photo)
    {
        scene.Park(gt.X, gt.Z, gt.Yaw);
        scene.Walk.Arrive(scene.Car, tramEnd, 0);
        Check(Guide.Request(scene.Walk, scene.Car), "Could not start a guide request");
        Guide.Step(scene.Walk, scene.Car, street: true, pausedMap: true, 0);
        Check(Guide.Planning && Guide.Route.Count == 0, "Planning exposed unfinished points");
        int started = Guide.Route.Version;
        Guide.Step(scene.Walk, scene.Car, street: false, pausedMap: false, 0);
        Guide.Step(scene.Walk, scene.Car, street: true, pausedMap: true, 0);
        Check(!Guide.Requested && Guide.Route.Count == 0 && Guide.Route.Version == started,
            "An invalidated guide restarted without an explicit request");
        Guide.Request(scene.Walk, scene.Car);
        Guide.Step(scene.Walk, scene.Car, street: true, pausedMap: true, 0);
        scene.Car.Reset(gt.X + 5, gt.Z, gt.Yaw);
        Guide.Step(scene.Walk, scene.Car, street: true, pausedMap: true, 0);
        Check(!Guide.Requested && !Guide.Request(scene.Walk, scene.Car), "Car movement kept a stale door goal");

        scene.Park(gt.X, gt.Z, gt.Yaw);
        scene.Walk.Arrive(scene.Car, photo, 180);
        Guide.Request(scene.Walk, scene.Car);
        Guide.Step(scene.Walk, scene.Car, street: true, pausedMap: true, 0);
        Check(scene.Car.TrySwitchVehicle(), "Fixture could not switch the parked vehicle");
        Guide.Step(scene.Walk, scene.Car, street: true, pausedMap: true, 0);
        Check(!Guide.Requested, "Switching vehicles kept a previous route request");

        var moving = new DriveObstacle[1];
        var walker = new WalkModel(Ground, moving, null, Steps);
        scene.Walk.Reset();
        scene.Car.Reset(gt.X, gt.Z, gt.Yaw);
        Check(walker.TryExit(scene.Car) && walker.TryLanding(photo, .676f, 180), "Blocker fixture could not reach Fotografie");
        Check(Guide.Request(walker, scene.Car), "Could not request the blocker test route");
        int slices = 0;
        while (Guide.Planning && slices++ < 10000)
            Guide.Step(walker, scene.Car, street: true, pausedMap: true, 1f/60);
        var route = Guide.Route;
        if (route.Count < 2) throw new InvalidOperationException("Could not build the Fotografie blocker fixture");
        int ready = route.Version;
        Vector2 leg = route[1] - route[0];
        Vector2 obstacle = route[0] + leg * Math.Min(.5f, 4 / leg.Length());
        moving[0] = new DriveObstacle(obstacle.X, obstacle.Y, .34f, .34f, 0);
        Guide.Inspect(walker);
        Check(Guide.Blocked, "A live vehicle on the first leg did not warn");
        moving[0] = default;
        Guide.Step(walker, scene.Car, street: true, pausedMap: false, .25f);
        Check(!Guide.Blocked && route.Version == ready && route.Count > 0, "A moving blocker cleared the static route");
        long baseline = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 600; ++i) Guide.Step(walker, scene.Car, street: true, pausedMap: false, 1f/60);
        Check(GC.GetAllocatedBytesForCurrentThread() == baseline, "The active walking guide allocated while following a route");
        Guide.Cancel();
        Check(!Guide.Requested && !Guide.Planning && route.Count == 0, "Clearing a map destination kept the guide");
        Console.WriteLine("PASS  Live guide cancellation, vehicle pose/model, moving blocker and zero steady-state allocations");
    }

    static void GarageReturns(Scene scene)
    {
        var parked = HillGarage.At(.36f, -3.5f);
        var apron = HillGarage.At(0, 1.45f);
        foreach (bool crossover in new[] { false, true })
        foreach (bool noseIn in new[] { false, true })
        {
            float yaw = HillGarage.OutwardYaw + (noseIn ? 180 : 0);
            var car = new FreeDriveMap.Place(0, parked.X, parked.Y, yaw, HillGarage.Name);
            Replay(scene, $"Garage apron → {(crossover ? "crossover" : "GT")} ({(noseIn ? "nose in" : "backed in")})",
                   car, apron, yaw, 60, crossover, From.Street);
        }
    }
}
