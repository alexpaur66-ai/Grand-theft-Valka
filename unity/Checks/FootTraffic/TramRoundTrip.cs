using System;
using System.Numerics;
using PragueDrive;
using Transfer = PragueDrive.TramVisit.Transfer;

static partial class Program
{
    // Play the actual departure, ride, return pavement and car door with
    // traffic and residents running. Only the initial spawn places the GT.
    static void TramRoundTrip(int hz, bool sprint, bool withReturn = false)
    {
        var scene = new Street(hz, withReturn);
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
        var returning = scene.Vehicles.ReturnTram;

        void Tick(float speed = 0, float? yaw = null)
        {
            ++frames;
            var cut = visit.Advance(dt, walk, tram, car);
            if (cut == Transfer.Board) { boarded = true; distance = walk.Distance; }
            if (cut == Transfer.Leave) arrived = true;
            if (cut == Transfer.View) changed = true;
            if (cut != Transfer.None) Check(visit.Cover == 1, "Exposed platform transfer");
            var previous = tram.Aboard ? default : walk.Body;
            float lastReturnStation = returning?.Station ?? 0;
            scene.StepVehicles(dt, previous);
            if (returning != null)
            {
                Check(MathF.Abs(returning.Station - lastReturnStation) <= 15*dt + .025f, "Return tram jumped on the track");
                Check(!(returning.Aboard && scene.Vehicles.Tram.Aboard), "Player was aboard two trams");
                foreach (var a in returning.Boxes)
                {
                    foreach (var b in scene.Vehicles.Tram.Boxes) Check(!Overlap(in a, in b), "Coaches overlapped");
                    foreach (var b in scene.Vehicles.Traffic.Boxes) Check(!Overlap(in a, in b), "Traffic entered the return coach");
                }
                Check(returning.Doors == 0 || returning.Speed == 0, "Return doors opened in motion");
                for (int i = 0; i < returning.Boxes.Length; i++)
                    Check(scene.Vehicles.Boxes[scene.Vehicles.Tram.Boxes.Length + i].X == returning.Boxes[i].X &&
                        scene.Vehicles.Boxes[scene.Vehicles.Tram.Boxes.Length + i].Z == returning.Boxes[i].Z,
                        "The live obstacle index missed the return tram");
            }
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
            if (returning != null)
                foreach (var coach in returning.Boxes)
                foreach (var resident in scene.Crowd.Boxes)
                    Check(!Overlap(in coach, in resident), "A resident entered the return coach");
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

        if (withReturn)
        {
            // Walk north of both standing trams before crossing. The
            // transfer is entirely in the walking model with live contacts.
            float walked = walk.Distance;
            int crossingStart = frames;
            Go(51.9f, -118.7f);
            Go(49.7f, -106.2f);
            Go(56.8f, -103.7f);
            Go(TramVisit.ReturnPin.X, TramVisit.ReturnPin.Y, true);
            walked = walk.Distance - walked;
            float crossingTime = (frames - crossingStart)*dt;
            Check(!TramVisit.AtStop(walk) && TramVisit.AtStop(walk, returning: true), "Return pin selects the wrong platform");
            tram = returning;
            boarded = arrived = changed = false;
            var wait = visit.Call(walk, tram, car);
            Check(wait == TramWait.Holding || wait == TramWait.Arriving, "Return wait failed: " + wait);
            if (wait == TramWait.Arriving)
            {
                Until(() => tram.SafeBoarding, 10, "return approach");
                Check(visit.Call(walk, tram, car) == TramWait.Holding, "Return doors did not start boarding");
            }
            Check(visit.Call(walk, scene.Vehicles.Tram, car) == TramWait.TooFar, "A second press selected the other coach");
            Until(() => boarded && !visit.Busy, 3, "boarding the return coach");
            Check(scene.Vehicles.PassengerTram == returning && visit.View == "Right window", "Return passenger camera source");
            Until(() => tram.RideFraction > .15f, 15, "leaving Nádražní");
            Check(visit.Begin(Transfer.View), "Return seat change refused");
            Until(() => changed && !visit.Busy, 2, "return seat change");
            Check(visit.View == "Left window", "Return seat did not change");
            var frozen = (tram.Station, tram.Doors, visit.Eye, visit.Yaw, visit.Cover, returning.Repositioning);
            for (int i = 0; i < hz; i++)
            {
                scene.StepVehicles(0, default);
                Check(visit.Advance(0, walk, tram, car) == Transfer.None, "Pause ran a transfer");
            }
            Check(frozen == (tram.Station, tram.Doors, visit.Eye, visit.Yaw, visit.Cover, returning.Repositioning),
                "Map or photo pause advanced the passenger model");
            Until(() => tram.StopType == TramStop.FarEnd && tram.SafeAlighting, 50, "return arrival at Anděl");
            Check(tram.RideFraction == 1, "Return arrived without a full progress bar");
            Check(visit.Begin(Transfer.Leave), "Return exit refused");
            Until(() => arrived && !visit.Busy, 2, "step off at Anděl");
            var exit = TramVisit.Landings(true, returning: true)[0];
            Check(Vector2.DistanceSquared(scene.At, new Vector2(exit.X, exit.Z)) < .01f &&
                scene.Vehicles.PassengerTram == null, "Return alighted at the wrong street");
            var home = new FootRoute();
            Check(home.Plan(walk) == FootRouteResult.Found, "Walk-back found no route from the Anděl return stop");
            for (int i = 1; i < home.Count; i++) Go(home[i].X, home[i].Y, i == home.Count - 1);
            Check(walk.TryEnter() && !walk.Active, "Original car door did not work after the return ride");
            Console.WriteLine($"PASS  {hz} Hz both trams, platform crossing {walked:F1} m in {crossingTime:F2} s, pause, both views and original GT in {frames*dt:F2} s, walk back {home.Length:F1} m");
            return;
        }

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
