using System;
using System.Globalization;
using System.IO;
using PragueDrive;
using static System.MathF;

static class Program
{
    static string FileName(string name) => Path.Combine(AppContext.BaseDirectory, name);
    static readonly string Track = File.ReadAllText(FileName("Track.csv"));
    static readonly FreeDriveMap Map = new FreeDriveMap(File.ReadAllText(FileName("Route.csv")));
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(FileName("Ground.bytes")));

    static void Check(bool ok, string message)
    {
        if (!ok) throw new Exception(message);
    }

    static bool Overlap(in DriveObstacle a, in DriveObstacle b)
    {
        float x = a.X - b.X, z = a.Z - b.Z;
        float c = Abs(a.S*b.S + a.C*b.C), s = Abs(a.S*b.C - a.C*b.S);
        return Abs(x*a.C - z*a.S) < a.HalfWidth + b.HalfWidth*c + b.HalfLength*s
            && Abs(x*a.S + z*a.C) < a.HalfLength + b.HalfLength*c + b.HalfWidth*s
            && Abs(x*b.C - z*b.S) < b.HalfWidth + a.HalfWidth*c + a.HalfLength*s
            && Abs(x*b.S + z*b.C) < b.HalfLength + a.HalfLength*c + a.HalfWidth*s;
    }

    static bool Hit(StreetTram tram, in DriveObstacle obstacle)
    {
        foreach (var box in tram.Boxes)
            if (Overlap(in box, in obstacle)) return true;
        return false;
    }

    static DriveObstacle Car(float x, float z, float yaw) =>
        new DriveObstacle(x, z, DriveModel.HalfWidth, DriveModel.HalfLength, yaw);

    static DriveModel Spawn(StreetTram tram)
    {
        var gt = new DriveModel();
        gt.SetEnvironment(Ground.Sample);
        gt.SetMovingObstacles(tram.Boxes);
        var start = Map.Starts[0];
        gt.Reset(start.X, start.Z, start.Yaw);
        return gt;
    }

    static void Route()
    {
        var tram = new StreetTram(Track);
        var gt = Spawn(tram);
        var boxes = tram.Boxes;
        Check(tram.X > -28 && tram.X < -24 && tram.Z < -6 && tram.Z > -8, "Opening composition");
        float minGap = float.MaxValue;
        int poses = 0, cycles = 0;
        for (int frame = 0; frame < 240*40 && cycles < 2; ++frame)
        {
            float previous = tram.Station;
            tram.Step(gt, .025f);
            if (tram.Station < previous) ++cycles;
            else Check(tram.Station - previous < .3f, "Unexpected position jump");
            Check(ReferenceEquals(boxes, tram.Boxes), "Car lost its reference to moving obstacles");
            if (cycles != 1) continue;
            if (previous == tram.Station && frame%40 > 0) continue;
            ++poses;
            var road = Map.Closest(tram.X, tram.Z);
            minGap = Min(minGap, road.Gap);
            Check(!Hit(tram, Car(road.X, road.Z, road.Yaw)), "Coach blocks the street centreline");
            foreach (var p in Map.Starts)
                Check(!Hit(tram, Car(p.X, p.Z, p.Yaw)), "Coach blocks a GT start");
            foreach (var b in Ground.Obstacles)
            {
                float range = 8 + b.HalfWidth + b.HalfLength;
                if (Abs(b.X - tram.X) > range || Abs(b.Z - tram.Z) > range) continue;
                if (Hit(tram, in b)) throw new Exception($"Scenery contact near {tram.Station} at {b.X},{b.Z}");
            }
        }
        Check(cycles == 2 && poses > 4000, "Did not complete a service cycle");
        Console.WriteLine($"PASS  {poses} moving poses clear of {Ground.Obstacles.Length} obstacles, road centre and all six starts. Minimum centre separation {minGap:F2} m");
    }

    static float Timetable(int hz)
    {
        var tram = new StreetTram(Track);
        var gt = Spawn(tram);
        bool open = false, bell = false;
        float departure = 0;
        tram.Step(gt, float.NaN);
        tram.Step(gt, float.PositiveInfinity);
        tram.Step(gt, 0);
        Check(tram.Station == 1092, "Pause advanced the tram");
        for (int i = 0; i < hz*15; ++i)
        {
            tram.Step(gt, 1f/hz);
            if (tram.Doors > 0) Check(tram.Speed == 0 && tram.Braking, "Moved with open doors");
            open |= tram.Doors == 1;
            bell |= open && tram.Bell > .6f;
            if (open && tram.Speed > 0 && departure == 0) departure = (i+1f)/hz;
            Check(tram.Speed >= 0 && tram.Speed <= 11.61f, "Speed out of bounds");
        }
        Check(open && bell && departure > 9 && departure < 11 && tram.Station > 1102, "Failed stop or departure");
        Console.WriteLine($"PASS  {hz} Hz, Anděl door cycle and bell, departed at {departure:F2} s");
        return tram.Station;
    }

    static void Terminus()
    {
        var tram = new StreetTram(Track);
        var gt = Spawn(tram);
        gt.Reset(103, -120);
        void Wait()
        {
            for (int i = 0; i < 240; ++i) tram.Step(gt, .25f);
        }
        Wait();
        Check(tram.Station == 1255 && tram.Speed == 0, "Tram vanished at a nearby terminus");
        gt.Reset(21, -850);
        Wait();
        Check(tram.Station == 1255, "Tram appeared at a nearby departure point");
        gt.Reset(0, 31);
        tram.Step(gt, .125f);
        Check(tram.Station < 12, "Service did not resume with both ends clear");
        Console.WriteLine("PASS  tram waits while either terminal is near the GT");
    }

    static void Encounters()
    {
        var tram = new StreetTram(Track);
        var gt = Spawn(tram);
        // Park diagonally across the departure path. Let the service resume,
        // then check the player cannot drive through the stationary carriage.
        gt.Reset(-6, -5.2f, 137);
        for (int i = 0; i < 25*60; ++i)
        {
            tram.Step(gt, 1f/60);
            Check(!Hit(tram, Car(gt.X, gt.Z, gt.Yaw)), "Tram ran into GT");
        }
        Check(tram.Speed == 0 && tram.Station > 1096 && tram.Station < 1108, "Tram did not yield");
        float waiting = tram.Station;
        gt.Reset(-45, 0, 0);
        for (int i = 0; i < 5*60; ++i) tram.Step(gt, 1f/60);
        Check(tram.Station > waiting + 7, "Tram stayed blocked after GT left");
        gt.Reset(tram.X, tram.Z);
        tram.MakeRoom(gt);
        Check(!Hit(tram, Car(gt.X, gt.Z, gt.Yaw)), "Recovery overlaps tram");
        Console.WriteLine("PASS  yielded to a diagonal GT, resumed and cleared a player teleport");

        tram = new StreetTram(Track);
        gt = Spawn(tram);
        for (int i = 0; i < 3*60; ++i) tram.Step(gt, 1f/60);
        var side = tram.Boxes[0];
        gt.Reset(tram.X - side.C*8, tram.Z + side.S*8, Atan2(side.C, -side.S)*180/PI);
        float impact = 0;
        for (int i = 0; i < 3*60; ++i)
        {
            tram.Step(gt, 1f/60);
            gt.Step(1f/60, 1, 0, 0, false);
            impact = Max(impact, gt.Impact);
            Check(!Hit(tram, Car(gt.X, gt.Z, gt.Yaw)), "Player entered stationary tram");
        }
        Check(impact > .35f && gt.Kph < 1, "Missing physical tram contact");
        Console.WriteLine("PASS  a direct GT approach stops on the stationary coach");
    }


    // Unrequested play: hash every observable output of the tram over
    // drives and walks that never call the rider API. The expected values
    // were recorded from main d19000e before the rider API existed.
    static ulong Fold(ulong h, float v)
    {
        h ^= BitConverter.SingleToUInt32Bits(v);
        return h * 1099511628211UL;
    }

    static ulong Trace(int hz, int scenario)
    {
        var tram = new StreetTram(Track);
        var gt = Spawn(tram);
        ulong h = 14695981039346656037UL;
        for (int i = 0; i < hz*90; ++i)
        {
            float t = (float)i/hz;
            DriveObstacle walker = default;
            if (scenario == 1)
            {
                // A walker near the Anděl landing who steps into the lane.
                float x = -21.9f + Min(1.5f, Max(0, t - 12)), z = -8.9f + Min(2.2f, Max(0, t - 12));
                walker = new DriveObstacle(x, z, .28f, .28f, 0);
            }
            else if (scenario == 2)
            {
                // The GT parked by the far end, then driven away.
                if (i == 0) gt.Reset(103, -120);
                if (i == hz*60) gt.Reset(0, 31);
            }
            tram.Step(gt, 1f/hz, walker);
            h = Fold(h, tram.Station); h = Fold(h, tram.X); h = Fold(h, tram.Z);
            h = Fold(h, tram.Speed); h = Fold(h, tram.Doors); h = Fold(h, tram.Bell);
            h = Fold(h, tram.Braking ? 1 : 0); h = Fold(h, tram.Boxes[1].X);
        }
        return h;
    }

    static readonly ulong[] Baseline =
    {
        0x2DE406E24BBD2360, 0x8B6B20F90A842E51, 0x2F6250CE5C5CAEC1,
        0x650E99E216E2B6E0, 0x2A42A92C9EB5CD22, 0xD4C127E18DF9A227,
        0x2571B6F74FD14B17, 0x0F3C2A73379B433D, 0x9D7D848D0076D626,
    };

    static void Unrequested()
    {
        int k = 0;
        foreach (int hz in new[] { 10, 60, 144 })
            for (int s = 0; s < 3; ++s)
                Check(Trace(hz, s) == Baseline[k++], $"Unrequested play changed at {hz} Hz, scenario {s}");
        Console.WriteLine("PASS  unrequested play identical to main d19000e: 3 scenarios x 10/60/144 Hz, 90 s each");
    }


    // 158–160. The Anděl landing beside the middle door, from Tools/TramRide.
    static readonly DriveObstacle AndelLanding = Walker(-21.917f, -8.899f);
    static DriveObstacle Walker(float x, float z) => new DriveObstacle(x, z, .28f, .28f, 0);
    static DriveObstacle Inside(StreetTram tram, int door)
    {
        tram.Door(door, out _, out _, out float x, out float z);
        return Walker(x, z);
    }

    struct Journey
    {
        public float Missed, Boarding, Departed, Arrived, Alighted, Closed;
    }

    // One full ride: miss the opening stop, ask to wait, board, ride, have
    // the GT block the landing, then alight once it has gone.
    static Journey Ride(StreetTram tram, DriveModel gt, int hz, bool first)
    {
        var j = new Journey();
        float dt = 1f/hz, t = 0;
        float lastDoors = tram.Doors;
        int rings = 0;
        bool ringing = false;
        void Tick(DriveObstacle walker)
        {
            tram.Step(gt, dt, walker);
            t += dt;
            Check(Abs(tram.Doors - lastDoors) <= 1.5f*dt + .002f, $"Door leaves jumped at {hz} Hz");
            lastDoors = tram.Doors;
            if (tram.Doors > 0) Check(tram.Speed == 0, "Moved with open doors");
            bool ring = tram.Bell > .9f;
            if (ring && !ringing) ++rings;
            ringing = ring;
        }
        // Stand on the landing until the coach has gone (first run: the
        // very short opening stop; later runs: the coach is at the far end).
        if (first)
        {
            while (tram.Station <= 1096) Tick(AndelLanding);
            Check(t < 11, "Opening stop not missed in time");
        }
        j.Missed = t;
        Check(tram.CanWait(gt, AndelLanding) == TramWait.Moved, "Request should need a fade");
        float station = tram.Station;
        Check(tram.CanWait(gt, AndelLanding) == TramWait.Moved && tram.Station == station, "CanWait changed the tram");
        Check(tram.RequestWait(gt, AndelLanding) == TramWait.Moved, "Wait refused");
        Check(tram.StopType == TramStop.Andel && tram.Waiting && tram.Speed == 0 && tram.Doors == 0, "Coach not placed at Anděl");
        var placed = tram.Frame;
        var andel = tram.StopFrame(TramStop.Andel);
        Check(placed.X == andel.X && placed.Z == andel.Z, "Placed frame differs from the stop frame");
        Check(!Hit(tram, Car(gt.X, gt.Z, gt.Yaw)) && !Hit(tram, AndelLanding), "Placed coach overlaps GT or walker");
        Check(tram.RequestWait(gt, AndelLanding) == TramWait.Holding, "Second request should only hold");
        int start = rings;
        while (!tram.SafeBoarding) Tick(AndelLanding);
        j.Boarding = t - j.Missed;
        // Hold the doors for a slow player: a minute on the landing.
        for (int i = 0; i < 60*hz; ++i)
        {
            Tick(AndelLanding);
            Check(tram.SafeBoarding && tram.Doors == 1 && tram.Speed == 0, $"Wait hold dropped at {hz} Hz");
        }
        Check(rings == start, "Bell rang during the hold");
        Check(tram.Board(gt, AndelLanding) && tram.Aboard && !tram.Waiting && !tram.SafeBoarding, "Board failed");
        Check(!tram.Board(gt, AndelLanding), "Boarded twice");
        // The rider's body is inside the coach; it must not stop the tram.
        float boarded = t;
        while (tram.Station == 1096) Tick(Inside(tram, 0));
        j.Departed = t - boarded;
        Check(rings == start + 1, $"Expected one departure bell, heard {rings - start}");
        Check(!tram.Release(gt, 0), "Released while moving");
        while (tram.StopType != TramStop.FarEnd) Tick(Inside(tram, 0));
        j.Arrived = t - boarded;
        while (!tram.SafeAlighting) Tick(Inside(tram, 0));
        var far = tram.StopFrame(TramStop.FarEnd);
        Check(tram.Frame.X == far.X && tram.Frame.Z == far.Z, "Far-end frame mismatch");
        // Park the GT across the middle landing. Alighting there is refused
        // and the coach waits, doors open, without despawning.
        var parked = (gt.X, gt.Z, gt.Yaw);
        tram.Door(0, out float lx, out float lz, out _, out _);
        gt.Reset(lx, lz, far.Yaw + 90);
        for (int i = 0; i < 120*hz; ++i)
        {
            Tick(Inside(tram, 0));
            Check(tram.SafeAlighting && tram.StopType == TramStop.FarEnd, "Far-end hold dropped");
        }
        Check(!tram.Release(gt, 0) && tram.Aboard, "Released onto the GT");
        gt.Reset(parked.X, parked.Z, parked.Yaw);
        Check(tram.Release(gt, 0) && !tram.Aboard, "Release refused with a clear landing");
        float released = t;
        tram.Door(0, out lx, out lz, out _, out _);
        while (tram.Doors > 0) Tick(Walker(lx, lz));
        j.Alighted = released;
        j.Closed = t - released;
        Check(rings == start + 2, "Expected one closing bell at the far end");
        return j;
    }

    static void Rider()
    {
        Journey reference = default;
        foreach (int hz in new[] { 10, 60, 144 })
        {
            var tram = new StreetTram(Track);
            var gt = Spawn(tram);
            Journey first = default;
            for (int trip = 0; trip < 3; ++trip)
            {
                var j = Ride(tram, gt, hz, trip == 0);
                if (trip == 0) first = j;
                else Check(Abs(j.Boarding - first.Boarding) <= 1.01f/hz && Abs(j.Arrived - first.Arrived) <= 1.01f/hz,
                    "Repeated journey differs");
            }
            if (hz == 10) reference = first;
            foreach (var (a, b, name) in new[] {
                (first.Boarding, reference.Boarding, "door opening"),
                (first.Departed, reference.Departed, "departure after boarding"),
                (first.Arrived, reference.Arrived, "arrival at the far end"),
                (first.Closed, reference.Closed, "door closing") })
                Check(Abs(a - b) <= .1f + 1.01f/hz, $"{name} depends on frame rate: {a} vs {b} at {hz} Hz");
            Console.WriteLine($"PASS  {hz} Hz, 3 journeys: doors open {first.Boarding:F2} s after the request, depart {first.Departed:F2} s after boarding, far end {first.Arrived:F2} s, close {first.Closed:F2} s after alighting; GT on the landing refused for 120 s");
        }
    }

    static void Refusals()
    {
        var tram = new StreetTram(Track);
        var gt = Spawn(tram);
        for (int i = 0; i < 30*60; ++i) tram.Step(gt, 1f/60, AndelLanding);
        float station = tram.Station;
        Check(station > 1150, "Coach should be past Anděl");
        Check(tram.RequestWait(gt, default) == TramWait.NotOnFoot, "Accepted a driver");
        Check(tram.RequestWait(gt, Walker(-22, -90)) == TramWait.TooFar, "Accepted a distant walker");
        var stop = tram.StopFrame(TramStop.Andel);
        // The GT on the stop itself, then on the ride path near the far end.
        gt.Reset(stop.X, stop.Z, stop.Yaw);
        Check(tram.RequestWait(gt, AndelLanding) == TramWait.CarBlocks, "GT on the stop not refused");
        var far = tram.StopFrame(TramStop.FarEnd);
        gt.Reset(far.WorldX(0, -20), far.WorldZ(0, -20), far.Yaw);
        Check(tram.RequestWait(gt, AndelLanding) == TramWait.CarBlocks, "GT on the ride path not refused");
        Check(tram.Station == station && !tram.Waiting, "A refusal moved the tram");
        gt = Spawn(tram);
        Check(tram.RequestWait(gt, Walker(stop.X, stop.Z)) == TramWait.WalkerBlocks, "Walker on the rails not refused");
        Check(tram.Station == station && !tram.Waiting, "A refusal moved the tram");
        // Both stop frames match the ride study (Tools/TramRide/ride.json).
        foreach (var (where, x, z, yaw) in new[] { (TramStop.Andel, -22.186f, -6.575f, 83.387f), (TramStop.FarEnd, 58.115f, -126.948f, 158.914f) })
        {
            var f = tram.StopFrame(where);
            Check(Abs(f.X - x) < .002f && Abs(f.Z - z) < .002f && Abs(f.Yaw - yaw) < .002f, $"{where} frame differs from ride.json");
        }
        // A granted request never touches the GT.
        var before = (gt.X, gt.Z, gt.Yaw);
        Check(tram.RequestWait(gt, AndelLanding) == TramWait.Moved && (gt.X, gt.Z, gt.Yaw) == before, "Request moved the GT");
        Console.WriteLine("PASS  refused on foot in the GT, 60 m away, GT on stop or path, walker on the rails; nothing moved");

        tram = new StreetTram(Track);
        gt.Reset(far.WorldX(0, -20), far.WorldZ(0, -20), far.Yaw);
        Check(tram.RequestWait(gt, AndelLanding) == TramWait.CarBlocks, "Arriving with blocked rails");
        for (int i = 0; i < 5*60; ++i) tram.Step(gt, 1f/60, AndelLanding);
        Check(tram.SafeBoarding && !tram.Board(gt, AndelLanding) &&
            tram.RequestWait(gt, AndelLanding) == TramWait.CarBlocks && !tram.Waiting,
            "Boarded despite obstruction further along the line");

        foreach (int hz in new[] { 10, 60, 144 })
        foreach (float when in new[] { 7.2f, 8.8f, 9.8f })
        {
            tram = new StreetTram(Track);
            gt = Spawn(tram);
            for (int i = 0; i < (int)(when*hz); ++i) tram.Step(gt, 1f/hz, AndelLanding);
            float aperture = tram.Doors;
            Check(tram.RequestWait(gt, AndelLanding) == TramWait.Holding && tram.Doors == aperture,
                "Late wait snapped or moved the coach");
            for (int i = 0; i < hz*7; ++i)
            {
                tram.Step(gt, 1f/hz, AndelLanding);
                Check(tram.Doors >= aperture - .0001f && tram.Doors <= aperture + 1.5f*(1f/hz + 1f/120),
                    "Closing leaves failed to reopen continuously");
                aperture = tram.Doors;
            }
            Check(tram.Waiting && tram.SafeBoarding && tram.Board(gt, AndelLanding), "Late wait expired");
        }
        Console.WriteLine("PASS  late dwell, closing and shut requests reopen continuously at 10/60/144 Hz");

        // Arriving: the coach is already braking for Anděl, nothing moves.
        tram = new StreetTram(Track);
        gt = Spawn(tram);
        Check(tram.RequestWait(gt, AndelLanding) == TramWait.Arriving && tram.Station == 1092, "Opening approach should be Arriving");
        for (int i = 0; i < 40*60; ++i) tram.Step(gt, 1f/60, AndelLanding);
        Check(tram.StopType == TramStop.Andel && tram.Doors == 1 && tram.Waiting, "Arriving wait not held");
        // Walk 60 m away: the hold ends and service carries on.
        for (int i = 0; i < 15*60; ++i) tram.Step(gt, 1f/60, Walker(-22, -90));
        Check(!tram.Waiting && tram.Station > 1100, "Hold survived the player leaving");
        // Cancel and pause.
        tram = new StreetTram(Track);
        gt = Spawn(tram);
        tram.RequestWait(gt, AndelLanding);
        for (int i = 0; i < 5*60; ++i) tram.Step(gt, 1f/60, AndelLanding);
        float doors = tram.Doors, at = tram.Station;
        tram.Step(gt, 0, AndelLanding);
        tram.Step(gt, float.NaN, AndelLanding);
        tram.Step(gt, float.PositiveInfinity, AndelLanding);
        Check(tram.Doors == doors && tram.Station == at && tram.Waiting, "Pause changed the hold");
        tram.CancelWait();
        for (int i = 0; i < 8*60; ++i) tram.Step(gt, 1f/60, AndelLanding);
        Check(tram.Station > 1097, "CancelWait did not release the coach");
        Console.WriteLine("PASS  arriving request holds, ends 60 m away, survives pause, CancelWait releases");

        // Reset: a player teleport while riding clears the rider and the
        // coach goes back to regular service.
        tram = new StreetTram(Track);
        gt = Spawn(tram);
        tram.RequestWait(gt, AndelLanding);
        while (!tram.SafeBoarding) tram.Step(gt, 1f/60, AndelLanding);
        Check(tram.Board(gt, AndelLanding), "Board failed");
        for (int i = 0; i < 10*60; ++i) tram.Step(gt, 1f/60, Inside(tram, 0));
        Check(tram.Aboard && tram.Speed > 0, "Not riding");
        Check(tram.RequestWait(gt, AndelLanding) == TramWait.Aboard, "Wait accepted while aboard");
        tram.MakeRoom(gt);
        Check(!tram.Aboard && !tram.Waiting, "Teleport kept the rider");
        Check(!tram.Board(gt, AndelLanding), "Boarded a moving coach");
        for (int i = 0; i < 60*60; ++i) tram.Step(gt, 1f/60);
        Check(tram.StopType == TramStop.None || tram.StopType == TramStop.FarEnd, "Coach stuck after reset");
        Console.WriteLine("PASS  teleport while riding clears the rider; boarding a moving coach refused");
    }

    static void Main()
    {
        CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
        Unrequested();
        Rider();
        Refusals();
        float reference = Timetable(60);
        foreach (int hz in new[] { 8, 24, 144 })
            Check(Timetable(hz) == reference, "Render rate changed tram progress");
        Terminus();
        Encounters();
        Route();
    }
}
