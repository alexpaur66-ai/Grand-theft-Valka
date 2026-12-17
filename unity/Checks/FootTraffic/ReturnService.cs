using System;
using System.Globalization;
using System.IO;
using System.Numerics;
using System.Text;
using PragueDrive;
using Transfer = PragueDrive.TramVisit.Transfer;

static partial class Program
{
    static void ReturnService(int hz)
    {
        var scene = new Street(hz, returnService: true);
        scene.Reset(Map.Starts[0]);
        scene.Exit();
        var tram = scene.Vehicles.ReturnTram;
        var walk = scene.Walk;
        var car = scene.Car;
        var visit = new TramVisit();
        float dt = 1f / hz;
        var stops = TramVisit.Landings(false, returning: true);
        var alighting = TramVisit.Landings(true, returning: true);
        Check(stops.Length == 3 && alighting.Length == 3, "The return coach needs three doors at each stop");

        DriveObstacle BodyAt(Vector3 p) => new DriveObstacle(p.X, p.Z, .28f, .28f, 0);
        Vector2 Feet(Vector3 p) => new Vector2(p.X, p.Z);
        bool Place(Vector3 p) => walk.TryLanding(Feet(p), p.Y, 0);
        void Step(DriveObstacle person = default)
        {
            var last = (tram.Station, tram.X, tram.Z);
            scene.StepVehicles(dt, person);
            Check(MathF.Abs(tram.Station-last.Station) <= 15*dt + .025f &&
                Vector2.Distance(new Vector2(tram.X, tram.Z), new Vector2(last.X, last.Z)) <= 15*dt + .025f,
                "Return jumped or reset in sight");
            Check(tram.Doors == 0 || tram.Speed == 0, "Return opened a moving door");
            Check(!tram.Repositioning || tram.OutOfService && !tram.Aboard && tram.Doors == 0,
                "Empty movement exposed the doors, boarded, or showed passenger service");
        }
        void Until(Func<bool> ready, int limit, DriveObstacle person = default)
        {
            for (int i = 0; i < hz*limit && !ready(); i++) Step(person);
            Check(ready(), $"{hz} Hz return stalled at {tram.Station:F2}, aperture {tram.Doors:F2}");
        }

        var near = BodyAt(stops[0]);
        Check(tram.CanWait(car, near) == TramWait.Arriving, "Initial return wait did not approach the platform");
        Check(tram.RequestWait(car, near) == TramWait.Arriving && tram.Station == 10,
            "Asking for the return warped it to the platform");
        Until(() => tram.SafeBoarding, 10, near);
        var residents = scene.Crowd.Boxes;
        for (int i = 0; i < 3; i++)
        {
            var door = stops[i];
            tram.Door(i-1, out float x, out float z, out _, out _);
            Check(Vector2.Distance(new Vector2(x, z), Feet(door)) <= .1f && Place(door) &&
                TramVisit.AtStop(walk, returning: true) && !TramVisit.AtStop(walk), "Surveyed return boarding door fails");
            residents[0] = BodyAt(door);
            Check(!TramVisit.AtStop(walk, returning: true), "Return stop offered boarding through an obstruction");
            residents[0] = default;
        }
        Check(Place(stops[0]), "Could not approach the rear return door");
        Check(visit.Call(walk, tram, car) == TramWait.Holding, "Return did not reserve the doors");
        for (int i = 0; i < hz && !tram.Aboard; i++) visit.Advance(dt, walk, tram, car);
        Check(tram.Aboard && !TramVisit.TryLeave(walk, tram, car), "Player could step off at the pickup stop");
        Until(() => tram.StopType == TramStop.FarEnd && tram.SafeAlighting, 50);
        for (int i = 0; i < 3; i++) residents[i] = BodyAt(alighting[i]);
        var before = scene.At;
        Check(!TramVisit.TryLeave(walk, tram, car) && scene.At == before, "Blocked Anděl doors moved the rider");
        for (int i = 0; i < hz*15; i++) Step();
        Check(tram.Aboard && tram.SafeAlighting, "The return coach left with blocked exits");
        residents[2] = default;
        Check(TramVisit.TryLeave(walk, tram, car) && scene.At == Feet(alighting[2]) && !tram.Aboard,
            "An available alternate Anděl door did not release the rider");
        for (int i = 0; i < 3; i++) residents[i] = default;
        Until(() => tram.OutOfService, 5, walk.Body);
        float terminal = tram.Station;
        for (int i = 0; i < 2*hz; i++)
        {
            Step(walk.Body);
            Check(tram.Station == terminal && !tram.Repositioning, "The return skipped its turnaround dwell");
        }
        Until(() => tram.Repositioning && tram.Speed > 0, 4, walk.Body);

        // A real point on the return rails east of the stop. The empty tram
        // must yield when this walker is behind the coach's normal front.
        var rows = File.ReadAllLines(Data("ReturnTrack.csv"));
        var columns = rows[190].Split(',');
        float Number(int i) => float.Parse(columns[i], System.Globalization.CultureInfo.InvariantCulture);
        var crossing = new DriveObstacle(Number(0), Number(1), .28f, .28f, 0);
        Until(() => tram.Station < terminal - 14 && tram.Speed < .001f, 15, crossing);
        Check(tram.Station > 190 && tram.Repositioning, "Empty tram did not yield to a walker in its reverse path");
        foreach (var b in tram.Boxes) Check(!Overlap(in b, in crossing), "Empty tram touched the walker");

        // A second request from Nádražní during the empty run changes the
        // hold, never the coach's location or travelling direction.
        float parkedAt = tram.Station;
        Check(tram.RequestWait(car, near) == TramWait.Arriving && tram.Station == parkedAt && tram.Waiting,
            "Repeat wait teleported the empty coach");
        Until(() => tram.SafeBoarding, 65, near);
        Check(tram.Station == 20 && !tram.Repositioning && !tram.OutOfService && tram.Waiting,
            "Return did not resume passenger service at Nádražní");
        Check(tram.Board(car, near), "Second return door did not board");
        scene.Reset(Map.Starts[0]);
        Check(scene.Vehicles.PassengerTram == null && !tram.Waiting, "Recovery carried a return rider across starts");

        var conflict = tram.StopFrame(TramStop.FarEnd);
        var blocker = new DriveModel();
        blocker.SetEnvironment(Ground.Sample);
        blocker.Reset(conflict.X, conflict.Z, conflict.Yaw);
        Check(tram.RequestWait(blocker, near) == TramWait.CarBlocks, "Return accepted a parked GT on the line");
        blocker.Reset(tram.X, tram.Z, tram.Frame.Yaw);
        var occupied = new DriveObstacle(blocker.X, blocker.Z, DriveModel.HalfWidth, DriveModel.HalfLength, blocker.Yaw);
        scene.Vehicles.MakeRoom(blocker);
        foreach (var b in scene.Vehicles.Boxes)
            Check(!Overlap(in b, in occupied), "Travel spawned a vehicle into the GT footprint");
        Console.WriteLine($"PASS  {hz} Hz return live doors, blocked and alternate exits, turnaround, reverse yield, repeat boarding and recovery");
    }

    static void TrafficAtReturn()
    {
        var tram = new StreetTram(File.ReadAllText(Data("ReturnTrack.csv")), returnService: true);
        var stop = tram.StopFrame(TramStop.Andel);
        // No production traffic lane crosses this track. Use a test lane
        // through the measured station to exercise both actors' yielding.
        var lane = new StringBuilder("x,z,limit,signal,crossing\n@Return crossing,0,0\n");
        for (int x = -16; x <= 16; x++)
            lane.AppendFormat(CultureInfo.InvariantCulture, "{0:F4},{1:F4},1.5,0,0\n",
                stop.WorldX(x, 0), stop.WorldZ(x, 0));
        var vehicles = new StreetVehicles(new StreetTram(Track), Ground, lane.ToString(), tram);
        var parked = Map.Starts[0];
        var car = new DriveModel();
        car.SetEnvironment(Ground.Sample);
        car.Reset(parked.X, parked.Z, parked.Yaw);
        var landing = TramVisit.Landings(false, returning: true)[0];
        var walker = new DriveObstacle(landing.X, landing.Z, .28f, .28f, 0);
        const int hz = 60;
        void Step()
        {
            vehicles.Step(car, 1f / hz, tram.Aboard ? default : walker);
            foreach (var b in tram.Boxes) Check(!Overlap(in b, vehicles.Traffic.Boxes[0]), "Traffic hit the return tram");
        }
        for (int i = 0; i < hz*20; i++) Step();
        Check(tram.SafeBoarding && vehicles.Traffic.Speed(0) < .005f &&
            vehicles.Traffic.Station(0) > 6 && vehicles.Traffic.Station(0) < 14,
            "The street car did not stop short of the second coach");
        Check(tram.Board(car, walker), "Waiting traffic blocked a clear passenger door");
        bool crossed = false;
        for (int i = 0; i < hz*30; i++)
        {
            Step();
            crossed |= vehicles.Traffic.Station(0) > 20;
        }
        Check(crossed,
            $"Street traffic did not cross after the return coach left, traffic {vehicles.Traffic.Station(0):F2}, return {tram.Station:F2}, outbound {vehicles.Tram.Station:F2}");
        Console.WriteLine("PASS  traffic yields to the return coach and crosses after it departs");
    }
}
