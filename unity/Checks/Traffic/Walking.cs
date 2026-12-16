using System;
using System.Numerics;
using PragueDrive;
using static System.MathF;

static partial class Program
{
    static DriveObstacle Pedestrian(Vector2 p) => new DriveObstacle(p.X, p.Y, .28f, .28f, 0);
    static readonly DriveObstacle Far = Pedestrian(new Vector2(-550, -2100));

    static void WalkStep(StreetVehicles vehicles, DriveModel gt, float dt, DriveObstacle body)
    {
        vehicles.Step(gt, dt, body);
        var car = Body(gt.X, gt.Z, gt.Yaw);
        foreach (var b in vehicles.Boxes)
        {
            Check(!Hit(body, b), "Vehicle moved into pedestrian");
            Check(!Hit(car, b), "Vehicle moved into parked GT");
        }
    }

    // Stop first for the pedestrian, then for the parked GT further ahead.
    // The .25 s frame case also exercises the 30 internal contact checks.
    static void FootEncounters(int hz)
    {
        var gt = new DriveModel();
        for (int i = 0; i < PassingCars; ++i)
        {
            var vehicles = new StreetVehicles(new StreetTram(Rail), Ground, Lanes);
            var active = vehicles.Boxes;
            var cars = vehicles.Traffic;
            Vector2 point = Point(i, 44), park = Point(i, 64);
            Vector2 dir = Vector2.Normalize(Point(i, 46)-Point(i, 42));
            Vector2 side = new Vector2(dir.Y, -dir.X) * (i%2 == 0 ? 1 : -1);
            gt.Reset(park.X, park.Y, Atan2(dir.X, dir.Y)*180/PI);
            for (int j = 0; j < 15*hz; ++j) WalkStep(vehicles, gt, 1f/hz, Pedestrian(point));
            float held = cars.Travel(i);
            Check(cars.Speed(i) == 0 && cars.Braking(i) && held > 20 && held < 42,
                $"Lane {i} did not yield to pedestrian at {hz} Hz, distance {held:F2}");

            for (int j = 1; j <= 10*hz; ++j)
                WalkStep(vehicles, gt, 1f/hz, Pedestrian(point + side*Min(4, 4f*j/hz)));
            Check(cars.Travel(i) > held + 5 && cars.Travel(i) < 60 && cars.Speed(i) == 0,
                $"Lane {i} failed to release or lost parked GT at {hz} Hz");
            gt.Reset(cars.Boxes[i].X, cars.Boxes[i].Z);
            vehicles.MakeRoom(gt);
            Check(ReferenceEquals(active, vehicles.Boxes) && active[3+i].HalfWidth == 0,
                "Lost live obstacle buffer on foot recovery");
            vehicles.Step(gt, 1f/hz);
            Check(!Hit(Body(gt.X, gt.Z, gt.Yaw), active[3+i]), "Unsafe return to driving");
        }

        var tram = new StreetTram(Rail);
        var transit = new StreetVehicles(tram, Ground, Lanes);
        var opening = tram.Boxes[0];
        Vector2 start = new Vector2(opening.X + opening.S*9, opening.Z + opening.C*9);
        Vector2 right = new Vector2(opening.C, -opening.S);
        gt.Reset(-410, -2100);
        bool rang = false, doors = false;
        for (int j = 0; j < 5*hz; ++j)
        {
            WalkStep(transit, gt, 1f/hz, Pedestrian(start));
            rang |= tram.Bell > .1f;
        }
        Check(rang && tram.Braking && tram.Speed == 0 && tram.Doors == 0 && tram.Station < 1096,
            "Tram failed to wait before platform");
        for (int j = 1; j <= 15*hz; ++j)
        {
            WalkStep(transit, gt, 1f/hz, Pedestrian(start + right*Min(4, 4f*j/hz)));
            doors |= tram.Doors > .9f;
        }
        Check(doors && tram.Station > 1097, "Tram failed to serve platform and leave");
        Console.WriteLine($"PASS  {hz} Hz, walker then parked GT on {PassingCars} lanes, recovery, tram hold and release");
    }

    static void FootCutIns()
    {
        var gt = new DriveModel();
        gt.Reset(-410, -2100);
        var vehicles = new StreetVehicles(new StreetTram(Rail), Ground, Lanes);
        // Place someone a few centimetres beyond a full-speed front bumper.
        // The stopping distance is longer than the gap. Test every lane.
        for (int i = 0; i < vehicles.Traffic.Count; ++i)
        {
            var box = vehicles.Traffic.Boxes[i];
            float offset = box.HalfLength + .28f*(Abs(box.S)+Abs(box.C)) + .025f;
            var body = Pedestrian(new Vector2(box.X + box.S*offset, box.Z + box.C*offset));
            Check(!Hit(body, box), "Invalid late crossing fixture");
            WalkStep(vehicles, gt, .25f, body);
            Check(vehicles.Traffic.Speed(i) == 0, $"Lane {i} failed emergency hold");
        }

        // Two positions still clear of the lane indicate a sprint across it.
        vehicles = new StreetVehicles(new StreetTram(Rail), Ground, Lanes);
        Vector2 at = Point(2, 14), fwd = Vector2.Normalize(Point(2, 16)-Point(2, 12));
        Vector2 side = new Vector2(fwd.Y, -fwd.X);
        WalkStep(vehicles, gt, .10f, Pedestrian(at + side*3.7f));
        float approach = vehicles.Traffic.Speed(2);
        WalkStep(vehicles, gt, .04f, Pedestrian(at + side*3.3f));
        Check(vehicles.Traffic.Braking(2) && vehicles.Traffic.Speed(2) < approach,
            "Missed a crossing sprint before lane entry");
        Console.WriteLine("PASS  emergency holds and predicted pedestrian cut-in with uneven frame times");
    }

    // Put the pedestrian in the last centimetre of travel. Both controllers
    // normally round the final few millimetres up to the exact stop.
    static void FootFinalApproach()
    {
        var gt = new DriveModel();
        gt.Reset(-410, -2100);
        var vehicles = new StreetVehicles(new StreetTram(Rail), Ground, Lanes);
        void StepIn(DriveObstacle box)
        {
            float ahead = box.HalfLength + .28f*(Abs(box.S)+Abs(box.C)) + .001f;
            var body = Pedestrian(new Vector2(box.X + box.S*ahead, box.Z + box.C*ahead));
            Check(!Hit(body, box), "Invalid final approach fixture");
            WalkStep(vehicles, gt, .25f, body);
        }
        var tram = vehicles.Tram;
        for (int i = 0; i < 4*120 && tram.Station < 1095.99f; ++i) vehicles.Step(gt, 1f/120);
        Check(tram.Station >= 1095.99f && tram.Station < 1096, "Missed platform approach");
        StepIn(tram.Boxes[1]);
        Check(tram.Station < 1096 && tram.Speed == 0, "Tram nudged walker at platform");

        var cars = vehicles.Traffic;
        for (int i = 0; i < 60*120 && cars.Travel(1) < 216.99f; ++i) vehicles.Step(gt, 1f/120);
        Check(cars.Travel(1) >= 216.99f && cars.Travel(1) < 217, "Missed road approach");
        StepIn(cars.Boxes[1]);
        Check(cars.Travel(1) < 217 && cars.Speed(1) == 0, "Car nudged walker at terminal");
        Console.WriteLine("PASS  no final nudge through a pedestrian at platform or road terminal");
    }

    static void FootSight()
    {
        var eye = new WalkingObserver();
        eye.Observe(Pedestrian(Vector2.Zero), 1f/60);
        var wall = new SightLine(new[] { new DriveObstacle(0, 100, .1f, 3, 90) });
        Check(!eye.Hidden(wall, 0, 130, 3), "Near traffic must stay");
        Check(eye.Hidden(wall, 0, 180, 3), "Fully occluded car can leave");
        Check(!eye.Hidden(wall, 0, 180, 8), "Tram ends visible beyond narrow wall");
        Check(!eye.Hidden(wall, 0, -780, 3), "Open road still in view");
        Check(eye.Hidden(wall, 0, -810, 3), "Beyond far plane");
        eye.Observe(default, 1f/60);
        Check(eye.Hidden(wall, 0, 130, 3) && !eye.Moving, "Walking state leaked into driving");
        Console.WriteLine("PASS  centre, silhouette edges and far clip from eye position");
    }

    static void FootTerminals()
    {
        var gt = new DriveModel();
        gt.Reset(-410, -2100);
        var vehicles = new StreetVehicles(new StreetTram(Rail), Ground, Lanes);
        var traffic = vehicles.Traffic;
        void Observe(int frames, DriveObstacle body)
        {
            for (int i = 0; i < frames; ++i) WalkStep(vehicles, gt, .25f, body);
        }
        Observe(70*4, Pedestrian(Point(1, 249-32) + new Vector2(20, 22)));
        Check(traffic.Boxes[1].HalfWidth > 0 && traffic.Speed(1) == 0, "Car vanished near walker");
        Observe(5, Far);
        Check(traffic.Boxes[1].HalfWidth == 0, "Distant terminal failed to clear");
        Observe(16*4, Pedestrian(Point(1, -32) + new Vector2(24, 19)));
        Check(traffic.Boxes[1].HalfWidth == 0, "Car appeared near walker");
        Observe(6*4, Far);
        Check(traffic.Boxes[1].HalfWidth > 0 && traffic.Speed(1) > 0, "Distant lane failed to reopen");

        vehicles = new StreetVehicles(new StreetTram(Rail), Ground, Lanes);
        Observe(70*4, Pedestrian(new Vector2(83, -127)));
        Check(vehicles.Tram.Station >= 1255 && vehicles.Tram.Speed == 0, "Tram vanished near walker");
        Observe(10*4, Pedestrian(new Vector2(28, -893)));
        Check(vehicles.Tram.Station >= 1255, "Tram appeared near walker");
        Observe(8, Far);
        Check(vehicles.Tram.Station < 50 && vehicles.Tram.Speed > 0, "Distant service failed to resume");
        Console.WriteLine("PASS  pedestrian visibility at road and rail departures and arrivals");
    }

    static void Walking()
    {
        foreach (int hz in new[] { 4, 30, 144 }) FootEncounters(hz);
        FootCutIns();
        FootFinalApproach();
        FootSight();
        FootTerminals();
    }
}
