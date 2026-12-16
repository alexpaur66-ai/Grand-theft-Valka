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

    static void Main()
    {
        CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
        float reference = Timetable(60);
        foreach (int hz in new[] { 8, 24, 144 })
            Check(Timetable(hz) == reference, "Render rate changed tram progress");
        Terminus();
        Encounters();
        Route();
    }
}
