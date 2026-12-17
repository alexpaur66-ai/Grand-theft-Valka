using System;
using System.Numerics;
using PragueDrive;
using Transfer = PragueDrive.TramVisit.Transfer;

static partial class Program
{
    // Play the actual departure, ride, return pavement and car door with
    // traffic and residents running. Only the initial spawn places the GT.
    static void TramRoundTrip(int hz, bool sprint)
    {
        var scene = new Street(hz);
        scene.Reset(Map.Starts[0]);
        scene.Exit();
        var car = scene.Car;
        var tram = scene.Vehicles.Tram;
        var walk = scene.Walk;
        var visit = new TramVisit();
        visit.Reset();
        var parking = (car.X, car.Z, car.Yaw);
        float dt = 1f / hz;
        bool boarded = false, arrived = false, changed = false;
        float distance = 0;
        int frames = 0;

        void Tick(float speed = 0, float? yaw = null)
        {
            ++frames;
            var cut = visit.Advance(dt, walk, tram, car);
            if (cut == Transfer.Board) { boarded = true; distance = walk.Distance; }
            if (cut == Transfer.Leave) arrived = true;
            if (cut == Transfer.View) changed = true;
            if (cut != Transfer.None) Check(visit.Cover == 1, "Exposed platform transfer");
            var previous = tram.Aboard ? default : walk.Body;
            scene.Vehicles.Step(car, dt, previous);
            foreach (var b in scene.Vehicles.Boxes)
                Check(!Overlap(in previous, in b), "Vehicle struck the approaching passenger");

            Vector2? eye = null;
            if (tram.Aboard)
            {
                Check(walk.Distance == distance && tram.RideFraction >= 0 && tram.RideFraction <= 1,
                      "Rider walked during travel or left the line");
                var seat = visit.Eye;
                var frame = tram.Frame;
                eye = new Vector2(frame.WorldX(seat.X, seat.Z), frame.WorldZ(seat.X, seat.Z));
            }
            else if (!visit.Busy) walk.Step(dt, speed, 0, sprint, (yaw ?? walk.Yaw) - walk.Yaw, 0);

            var player = eye ?? scene.At;
            Check(Ground.Contains(player.X, player.Y) && !FreeDriveMap.NeedsRecovery(player.X, player.Y, true),
                  "Recovery interrupted tram ride");
            var body = tram.Aboard ? default : walk.Body;
            var nearby = scene.Crowd.Residents[0];
            Vector2 before = nearby.Position;
            scene.Crowd.Step(car, dt, body, eye);
            Check(MathF.Abs(nearby.DistanceSquared - Vector2.DistanceSquared(player, before)) < .05f,
                "Crowd was culled around the parked GT instead of the rider");
            foreach (var b in scene.Crowd.Boxes) Check(!Overlap(in body, in b), "Walker entered a crowd contact");
            foreach (var b in scene.Vehicles.Boxes) Check(!Overlap(in body, in b), "Walker entered a vehicle");
            Check(parking == (car.X, car.Z, car.Yaw) && car.Speed == 0, "Ride moved the parked GT");
        }

        void Until(Func<bool> condition, int limit, string label)
        {
            for (int f = 0; f < hz * limit && !condition(); ++f) Tick();
            Check(condition(), $"{hz} Hz stuck at {label}, s={tram.Station} doors={tram.Doors}");
        }

        void Go(float x, float z, bool stop = false)
        {
            var target = new Vector2(x, z);
            for (int i = 0; i < hz * 50; ++i)
            {
                var delta = target - scene.At;
                if (delta.Length() < .14f)
                {
                    if (stop) for (int j = 0; j < hz * .24f; ++j) Tick();
                    return;
                }
                Tick(MathF.Min(1, delta.Length() * (sprint ? 1.05f : 2.4f)), Yaw(delta));
            }
            throw new Exception($"Tram return at {hz} Hz blocked from {scene.At} to {target}");
        }

        Go(-29.409f, -9.120f);
        Go(TramVisit.Pin.X, TramVisit.Pin.Y, true);
        Check(TramVisit.AtStop(walk), "Tram pin misses the boarding prompt");
        // Take a photo on the platform first on the slower run, so the
        // arriving player explicitly catches the next service under cover.
        if (!sprint) for (int i = 0; i < 6*hz; ++i) Tick();
        var result = visit.Call(walk, tram, car);
        Check(sprint ? result == TramWait.Holding : result == TramWait.Moved, "Wrong service at arrival");
        if (result == TramWait.Moved)
        {
            Until(() => !visit.Busy && tram.SafeBoarding, 4, "waiting");
            Check(visit.Call(walk, tram, car) == TramWait.Holding, "Second boarding key did not reserve door");
        }
        Until(() => boarded && !visit.Busy, 2, "boarding");
        Check(tram.Aboard && visit.View == "Right window", "First passenger position");
        Until(() => tram.RideFraction > .125f, 13, "leaving Anděl");
        visit.Begin(Transfer.View);
        Until(() => changed && !visit.Busy, 2, "changing seat");
        Check(visit.View == "Left window", "Wrong seat");
        Until(() => tram.StopType == TramStop.FarEnd && tram.SafeAlighting, 35, "terminus");
        Check(tram.RideFraction == 1, "Incomplete destination readout");
        visit.Begin(Transfer.Leave);
        Until(() => arrived && !visit.Busy, 2, "getting off");
        Check(!tram.Aboard && walk.CarDistance > 145, "Passenger did not transfer to Nádražní");

        // North along Nádražní, around the corner, then back to Plzeňská.
        Go(18.867f, -87.798f);
        Go(17.867f, -82.298f);
        Go(13.367f, -70.798f);
        Go(1.867f, -35.798f);
        Go(1.867f, -27.298f);
        Go(-.133f, -18.298f);
        Go(-2.133f, -16.298f);
        Go(-16.133f, -10.298f);
        Go(-18.133f, -8.298f);
        Go(-36.133f, -1.298f);
        Go(scene.Door.X, scene.Door.Y, true);
        Check(walk.TryEnter() && !walk.Active, "Original GT door no longer works");
        Console.WriteLine($"PASS  {hz} Hz GT → {result} → ride → return to GT in {frames*dt:F2} s, sprint={sprint}");
    }
}
