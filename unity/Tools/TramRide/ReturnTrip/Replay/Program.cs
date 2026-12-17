// Return tram replay. Drives both production services on Track.csv and
// ReturnTrack.csv from return_trip.py, at several
// frame rates, and checks the boarding and return ride against the landings
// that return_trip.py measured on the baked district.
using System;
using System.Collections.Generic;
using System.IO;
using System.Text.Json;
using PragueDrive;
using static System.MathF;

static class Program
{
    static string FileName(string name) => Path.Combine(AppContext.BaseDirectory, name);
    static readonly string MainTrack = File.ReadAllText(FileName("Track.csv"));
    static readonly string ReturnTrack = File.ReadAllText(FileName("ReturnTrack.csv"));
    static readonly FreeDriveMap Map = new FreeDriveMap(File.ReadAllText(FileName("Route.csv")));
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(FileName("Ground.bytes")));
    static readonly JsonElement Report = JsonDocument.Parse(File.ReadAllText(FileName("return.json"))).RootElement;
    static int passed;

    static void Check(bool ok, string message)
    {
        if (!ok) throw new Exception("FAIL  " + message);
    }

    static void Pass(string message)
    {
        ++passed;
        Console.WriteLine("PASS  " + message);
    }

    static DriveObstacle Walker(float x, float z) => new DriveObstacle(x, z, .28f, .28f, 0);
    static DriveObstacle Car(DriveModel car) =>
        new DriveObstacle(car.X, car.Z, DriveModel.HalfWidth, DriveModel.HalfLength, car.Yaw);

    static DriveObstacle Inside(StreetTram tram, int door)
    {
        tram.Door(door, out _, out _, out float x, out float z);
        return Walker(x, z);
    }

    static DriveObstacle Landing(StreetTram tram, int door)
    {
        tram.Door(door, out float x, out float z, out _, out _);
        return Walker(x, z);
    }

    static bool Hit(StreetTram tram, in DriveObstacle o)
    {
        foreach (var box in tram.Boxes)
            if (DriveObstacle.Overlap(in box, in o, 0)) return true;
        return false;
    }

    static DriveModel Park(float x, float z, float yaw, StreetTram tram)
    {
        var gt = new DriveModel();
        gt.SetEnvironment(Ground.Sample);
        gt.SetMovingObstacles(tram.Boxes);
        gt.Reset(x, z, yaw);
        return gt;
    }

    // The first free-drive start that leaves the return run clear; the GT is
    // where a player who walked to the terminus would have left it.
    static DriveModel ParkClear(StreetTram tram, DriveObstacle walker, List<string> blocking)
    {
        DriveModel found = null;
        foreach (var p in Map.Starts)
        {
            var gt = Park(p.X, p.Z, p.Yaw, tram);
            if (tram.CanWait(gt, walker) == TramWait.CarBlocks) blocking.Add(p.Name);
            else found ??= gt;
        }
        Check(found != null, "Every free-drive start blocks the return run");
        return found;
    }

    // 1 · The existing service cannot bring a rider back.
    static void CurrentServiceHasNoReturn(int hz)
    {
        var tram = new StreetTram(MainTrack);
        var gt = Park(Map.Starts[0].X, Map.Starts[0].Z, Map.Starts[0].Yaw, tram);
        var stop = tram.StopFrame(TramStop.Andel);
        var landing = Walker(stop.WorldX(StreetTram.LandingX, 0), stop.WorldZ(StreetTram.LandingX, 0));
        tram.RequestWait(gt, landing);
        float dt = 1f / hz;
        for (int i = 0; i < hz * 20 && !tram.SafeBoarding; ++i) tram.Step(gt, dt, landing);
        Check(tram.Board(gt, landing), $"{hz} Hz: could not board at Anděl on the current service");
        float least = tram.Station;
        for (int i = 0; i < hz * 400; ++i)
        {
            float before = tram.Station;
            tram.Step(gt, dt, Inside(tram, 0));
            Check(tram.Station >= before, $"{hz} Hz: current service moved backwards");
            least = Min(least, tram.Station);
        }
        var far = tram.StopFrame(TramStop.FarEnd);
        Check(tram.StopType == TramStop.FarEnd && tram.Aboard && tram.SafeAlighting
              && tram.Frame.X == far.X && tram.Frame.Z == far.Z,
            $"{hz} Hz: rider not held at the terminus");
        Pass($"{hz} Hz  current service: rider boards at Anděl, reaches the terminus and is held there with doors open for the rest of 400 s; station never decreases ({least:F0} → {tram.Station:F0})");
    }

    struct Leg
    {
        public float Boarded, Departed, Arrived, Open, Closed;
    }

    // 2 · A ride on the measured return pair, at one frame rate.
    static Leg ReturnRide(int hz, out List<string> blocking)
    {
        var tram = new StreetTram(ReturnTrack, returnService: true);
        var board = tram.StopFrame(TramStop.Andel);   // The flagged stop is the boarding stop here.
        var waiting = Walker(board.WorldX(StreetTram.LandingX, 0), board.WorldZ(StreetTram.LandingX, 0));
        blocking = new List<string>();
        var gt = ParkClear(tram, waiting, blocking);
        float dt = 1f / hz, t = 0;
        var leg = new Leg();
        void Tick(DriveObstacle w)
        {
            float before = tram.Station;
            tram.Step(gt, dt, w);
            t += dt;
            Check(tram.Station >= before, $"{hz} Hz: coach reversed");
            if (tram.Doors > 0) Check(tram.Speed == 0, $"{hz} Hz: moved with a door open");
            Check(!Hit(tram, Car(gt)), $"{hz} Hz: coach touched the GT");
        }

        var answer = tram.RequestWait(gt, waiting);
        Check(answer == TramWait.Arriving, $"{hz} Hz: expected Arriving at the opening approach, got {answer}");
        while (!tram.SafeBoarding) { Tick(waiting); Check(t < 20, $"{hz} Hz: doors never opened for boarding"); }
        Check(!Hit(tram, in waiting), $"{hz} Hz: boarding landing inside the coach");
        Check(tram.Board(gt, waiting), $"{hz} Hz: Board refused");
        leg.Boarded = t;
        while (tram.Speed == 0) Tick(Inside(tram, 0));
        leg.Departed = t;
        Check(!tram.Release(gt, 0), $"{hz} Hz: released while moving");
        while (tram.StopType != TramStop.FarEnd) { Tick(Inside(tram, 0)); Check(t < 200, $"{hz} Hz: never reached Anděl"); }
        leg.Arrived = t;
        while (!tram.SafeAlighting) Tick(Inside(tram, 0));
        leg.Open = t;

        // Every door lands where return_trip.py measured it, on pavement.
        var doors = Report.GetProperty("alighting").GetProperty("doors");
        for (int d = -1; d <= 1; ++d)
        {
            tram.Door(d, out float x, out float z, out _, out _);
            var expected = doors[d + 1].GetProperty("runtime_landing");
            float ex = expected.GetProperty("x").GetSingle(), ez = expected.GetProperty("z").GetSingle();
            Check(Abs(x - ex) < .01f && Abs(z - ez) < .01f, $"{hz} Hz: door {d} landing ({x:F3},{z:F3}) differs from the survey ({ex},{ez})");
            Check(Ground.Sample(x, z).Kind == DriveSurfaceKind.Sidewalk, $"{hz} Hz: door {d} lands off the pavement");
            Check(!Hit(tram, Walker(x, z)), $"{hz} Hz: door {d} landing inside the coach");
            foreach (var o in Ground.Obstacles)
                Check(!DriveObstacle.Overlap(in o, Walker(x, z), .05f), $"{hz} Hz: door {d} landing in scenery");
            Check(tram.CanRelease(gt, d), $"{hz} Hz: door {d} refused with a clear landing");
        }

        // A GT across the middle landing: refused, and the coach holds with
        // its doors open rather than leave or carry the rider back.
        var parked = (gt.X, gt.Z, gt.Yaw);
        tram.Door(0, out float mx, out float mz, out _, out _);
        gt.Reset(mx, mz, tram.Frame.Yaw + 90);
        for (int i = 0; i < hz * 120; ++i)
        {
            float before = tram.Station;
            tram.Step(gt, dt, Inside(tram, 0));
            t += dt;
            Check(tram.Station == before && tram.SafeAlighting, $"{hz} Hz: blocked landing hold dropped");
        }
        Check(!tram.Release(gt, 0) && tram.Aboard, $"{hz} Hz: released onto the GT");
        Check(tram.CanRelease(gt, -1) || tram.CanRelease(gt, 1), $"{hz} Hz: a GT on one landing blocked every door");
        gt.Reset(parked.X, parked.Z, parked.Yaw);
        Check(tram.Release(gt, 0) && !tram.Aboard, $"{hz} Hz: Release refused");
        float released = t;
        var off = Landing(tram, 0);
        while (tram.Doors > 0) Tick(off);
        leg.Closed = t - released;
        Check(!Hit(tram, in off), $"{hz} Hz: coach closed onto the rider");
        return leg;
    }

    // 3 · Obstructions on the return run: refusals never move anything.
    static void Obstructions()
    {
        var tram = new StreetTram(ReturnTrack, returnService: true);
        var board = tram.StopFrame(TramStop.Andel);
        var waiting = Walker(board.WorldX(StreetTram.LandingX, 0), board.WorldZ(StreetTram.LandingX, 0));
        var gt = ParkClear(tram, waiting, new List<string>());
        var end = tram.StopFrame(TramStop.FarEnd);
        float sx = tram.X, sz = tram.Z;

        // GT on the rails at the Anděl end of the run.
        var before = (gt.X, gt.Z, gt.Yaw);
        gt.Reset(end.X, end.Z, end.Yaw);
        Check(tram.CanWait(gt, waiting) == TramWait.CarBlocks, "GT on the Anděl stop not refused");
        Check(tram.RequestWait(gt, waiting) == TramWait.CarBlocks && !tram.Waiting && tram.X == sx && tram.Z == sz,
            "Refusal changed the coach");
        gt.Reset(before.X, before.Z, before.Yaw);

        // A walker standing on the rails ahead of the unattended coach: it
        // brakes and stops short instead of entering them.
        var aheadFrame = board;
        var blocker = Walker(aheadFrame.WorldX(0, 2), aheadFrame.WorldZ(0, 2));
        float closest = float.MaxValue;
        for (int i = 0; i < 60 * 30; ++i)
        {
            tram.Step(gt, 1f / 60, blocker);
            Check(!Hit(tram, in blocker), "Coach ran into a walker on the rails");
            float dx = tram.X - blocker.X, dz = tram.Z - blocker.Z;
            closest = Min(closest, Sqrt(dx*dx + dz*dz));
        }
        Check(tram.Speed == 0 && !tram.SafeBoarding, "Coach did not stop for the walker");
        Pass($"obstructions: GT on the Anděl stop refused without moving anything; a walker beyond the pickup stops the coach {closest - 7.23f:F2} m short of its nose (centre {closest:F2} m)");

        // Pause and bad clocks never advance the coach.
        float s = tram.Station;
        tram.Step(gt, 0, waiting);
        tram.Step(gt, float.NaN, waiting);
        tram.Step(gt, float.PositiveInfinity, waiting);
        Check(tram.Station == s, "Pause advanced the coach");
        Pass("pause: zero, NaN and infinite steps leave the coach where it is");
    }

    static int Main()
    {
        try
        {
            var current = Report.GetProperty("current_service");
            Console.WriteLine($"Current service: Start → Anděl (station {current.GetProperty("andel")}) → terminus ({current.GetProperty("terminus")}); mapped return corridor {Report.GetProperty("return_track").GetProperty("length_m")} m");
            foreach (int hz in new[] { 10, 60, 144 }) CurrentServiceHasNoReturn(hz);
            Leg reference = default;
            foreach (int hz in new[] { 10, 30, 60, 144, 240 })
            {
                var leg = ReturnRide(hz, out var blocking);
                if (hz == 60) reference = leg;
                Pass($"{hz,3} Hz  return ride: boarded {leg.Boarded:F2} s, departed {leg.Departed - leg.Boarded:F2} s later, at Anděl {leg.Arrived - leg.Boarded:F1} s after boarding, doors open {leg.Open - leg.Arrived:F2} s after the stop, closed {leg.Closed:F2} s after release; 3/3 landings on pavement; GT on a landing held 120 s");
                if (hz == 10) Console.WriteLine("      free-drive starts that block the return run: " + (blocking.Count == 0 ? "none" : string.Join(", ", blocking)));
                if (hz != 60 && reference.Arrived > 0)
                    Check(Abs((leg.Arrived - leg.Boarded) - (reference.Arrived - reference.Boarded)) < .1f, $"{hz} Hz ride time differs from 60 Hz");
            }
            Obstructions();
            Console.WriteLine($"{passed} checks passed");
            return 0;
        }
        catch (Exception e)
        {
            Console.WriteLine(e.Message);
            return 1;
        }
    }
}
