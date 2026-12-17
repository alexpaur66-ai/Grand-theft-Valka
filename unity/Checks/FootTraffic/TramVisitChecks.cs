using System;
using System.Globalization;
using System.IO;
using System.Numerics;
using PragueDrive;
using Transfer = PragueDrive.TramVisit.Transfer;

static partial class Program
{
    static void TramPlatforms()
    {
        string[] rows = File.ReadAllLines(Data("TramDoors.csv"));
        Check(rows.Length == 7, "Expected three landing pads for both platforms");
        var scene = new Street(60);
        scene.Reset(Map.Starts[0]);
        var walker = scene.Walk;
        var tram = new StreetTram(Track);
        Check(!TramVisit.AtStop(walker) && !TramVisit.TryLeave(walker, tram, scene.Car), "Driver could use a tram door");
        scene.Exit();
        Check(!TramVisit.AtStop(walker), "Boarded directly from the GT");

        var residents = scene.Crowd.Boxes;
        var origin = scene.At;
        var saved = (DriveObstacle[])residents.Clone();
        var end = TramVisit.Landings(true);
        for (int i = 0; i < 6; ++i)
        {
            string[] row = rows[i + 1].Split(',');
            float Read(int col) => float.Parse(row[col], CultureInfo.InvariantCulture);
            var pad = new Vector3(Read(4), Read(5), Read(6));
            Check(Read(1) == (i < 3 ? 1096 : 1255) && Read(2) == (i % 3 - 1) * 5.4f &&
                row[3] == "1" && pad == TramVisit.Landings(i >= 3)[i % 3], "Landing drift from doors.csv");
            if (i >= 3) continue;

            Vector2 p = new Vector2(pad.X, pad.Z);
            Check(walker.TryLanding(p, pad.Y, 0) && TramVisit.AtStop(walker), $"Door {i} unreachable");
            residents[0] = new DriveObstacle(p.X, p.Y, .27f, .27f, 0);
            Check(!TramVisit.AtStop(walker), "Board through occupied threshold");
            residents[0] = saved[0];
        }
        // The same lateral distance on the rail side must not bring up the prompt.
        var first = TramVisit.Landings(false)[0];
        var rail = new Vector2(first.X, first.Z + .52f);
        walker.Arrive(scene.Car, rail, 0);
        Check(!TramVisit.AtStop(walker), "Offered wait while standing on the tracks");

        // Point the scene walker back at the parked door. Transfer should
        // preserve the GT reference through every fallback and rejection.
        scene.Reset(Map.Starts[0]);
        scene.Exit();
        void Ride()
        {
            tram = new StreetTram(Track);
            var body = new DriveObstacle(first.X, first.Z, .28f, .28f, 0);
            for (int i = 0; i < 5 * 60; ++i) tram.Step(scene.Car, 1f/60, body);
            Check(tram.Board(scene.Car, body), "Could not board the test tram");
            Check(!TramVisit.TryLeave(walker, tram, scene.Car) && tram.Aboard, "Exited at departure");
            for (int i = 0; i < 40 * 60; ++i) tram.Step(scene.Car, 1f/60);
        }

        for (int i = 0; i < 3; ++i)
        {
            Ride();
            Check(TramVisit.TryLeave(walker, tram, scene.Car) && !tram.Aboard && walker.X == end[i].X && walker.Z == end[i].Z,
                $"Wrong exit with {i} blocked doors");
            Check(walker.CarDistance > 140 && !walker.CanEnter, "Distant parked car available");
            residents[i] = new DriveObstacle(walker.X, walker.Z, .27f, .27f, 0);
        }
        Ride();
        var before = scene.At;
        Check(!TramVisit.TryLeave(walker, tram, scene.Car) && tram.Aboard && scene.At == before, "Unsafe exit changed the walker");
        saved.CopyTo(residents, 0);
        Check(walker.TryLanding(origin, Ground.Sample(origin.X, origin.Y).Height, 0) && walker.CanEnter,
            "Parked GT lost after transfer");

        foreach (int hz in new[] { 10, 60, 144 })
        {
            var visit = new TramVisit();
            visit.Reset();
            var right = visit.Eye;
            for (int i = 0; i < 3; ++i)
            {
                Check(visit.Begin(Transfer.View) && !visit.Begin(Transfer.Leave), "Reentrant cut");
                int actions = 0;
                for (int frame = 0; frame < hz; ++frame)
                {
                    float alpha = visit.Cover;
                    Check(visit.Step(0) == Transfer.None && visit.Cover == alpha, "Map advanced a transfer");
                    var action = visit.Step(1f / hz);
                    if (action == Transfer.None) continue;
                    Check(visit.Cover == 1 && action == Transfer.View, "Transfer visible mid-cut");
                    visit.ChooseView(true);
                    actions++;
                }
                Check(actions == 1 && !visit.Busy && visit.Cover == 0, "Transition failed to finish exactly once");
                Check((visit.Eye == right) == (i == 2), "Seat cycle");
            }
            visit.Look(360, 180);
            Check(visit.Yaw == 78 && visit.Pitch == 82, "Passenger look limits");
            visit.Begin(Transfer.Wait);
            visit.Step(.1f);
            visit.Reset();
            Check(!visit.Busy && visit.Step(10) == Transfer.None && visit.Pitch == 7, "Reset mid-trip");
        }
        Console.WriteLine("PASS  surveyed platforms, 3 alternate exits, transfer cover at 10, 60, 144 Hz and paused");
    }
}
