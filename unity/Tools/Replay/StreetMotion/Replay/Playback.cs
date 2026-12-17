using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using PragueDrive;
using PragueDrive.LookBack;
using static System.Math;

static partial class Program
{
    const float FrameSeconds = 1f / 60;

    static void PlaybackChecks()
    {
        CutAndIndications();
        CoupledDrive(crossover: false);
        CoupledDrive(crossover: true);
        ReturnService();
        SaloonAndHill();
        PassengerChecks();
    }

    static void CutAndIndications()
    {
        var tape = new StreetMotionTape(1, 1);
        var cars = new StreetCarPose[1];
        var trams = new StreetTramPose[1];
        void Frame(double time, float x, StreetTramFlags flags = 0, bool cut = false, bool hidden = false)
        {
            if (!tape.Begin(time, cut)) throw new InvalidOperationException("Rejected test frame.");
            tape.Car(0, !hidden, 5, x, 8, 30, x, 4, flags != 0, flags != 0 ? -1 : 0);
            tape.Tram(0, !hidden, x, 0, flags);
            tape.End();
        }
        Frame(0, 26);
        Frame(.008, 26.1f);
        Frame(.016, 26.2f);
        Frame(.020, 26.25f, StreetTramFlags.Braking);
        Frame(.024, 26.3f);
        Check(tape.TrySample(.020, cars, trams) && cars[0].Braking && cars[0].Signal == -1
              && cars[0].Model == 5 && (trams[0].Flags & StreetTramFlags.Braking) != 0,
              "Lamp and indicator keyframes survive high-rate thinning");
        Frame(.024, 26.7f, StreetTramFlags.Reverse | StreetTramFlags.OutOfService, cut: true);
        Frame(.024, 26.8f, StreetTramFlags.Reverse | StreetTramFlags.OutOfService, cut: true);
        tape.TrySample(.023999, cars, trams);
        var old = cars[0];
        tape.TrySample(.024, cars, trams);
        Check(Abs(old.X - 26.3f) < .001 && cars[0].X == 26.8f && cars[0].Epoch != old.Epoch
              && trams[0].Flags == (StreetTramFlags.Reverse | StreetTramFlags.OutOfService),
              "Same-clock recovery keeps the prior segment and draws the latest cut exactly");
        Frame(.027, 26.8f, hidden: true);
        Frame(.03, 1.5f);
        tape.TrySample(.028, cars, trams);
        bool gone = !cars[0].Visible && !trams[0].Present;
        tape.TrySample(.03, cars, trams);
        Check(gone && cars[0].Visible && trams[0].Present && cars[0].X == 1.5f && cars[0].Model == 5,
              "A rapid offstage/respawn sequence has no ghost movement");
    }

    static void Record(LookBackTape playerTape, StreetMotionTape actors, StreetVehicles fleet,
                       DriveModel car, in RidePose visual, float dt, bool night)
    {
        int segment = playerTape.Segment;
        if (!playerTape.Record(dt, new LookBackFrame
        {
            Pose = visual, Speed = car.Speed, WorldTime = (float)playerTape.Newest + dt,
            Weather = (byte)(night ? 3 : 0), Lamps = night ? LookBackLamps.Headlights : 0,
        })) throw new InvalidOperationException("Rejected player frame.");
        StreetMotionCapture.Record(actors, playerTape.Newest, fleet, playerTape.Segment != segment);
    }

    static void CoupledDrive(bool crossover)
    {
        string name = crossover ? "Crossover" : "Vltava GT";
        var fleet = Fleet();
        var car = new DriveModel();
        var start = Map.Starts[0];
        car.SetEnvironment(Ground.Sample);
        car.Reset(start.X, start.Z, start.Yaw);
        if (crossover && !car.TrySwitchVehicle()) throw new InvalidOperationException("Crossover selection failed.");
        car.SetObstacles(Ground.Obstacles);
        car.SetMovingObstacles(fleet.Boxes);
        var draw = new RidePresentation(car);
        var tape = new LookBackTape();
        var actors = StreetMotionCapture.Tape(fleet, tape.WindowSeconds, 60);
        for (int i = 0; i < 60 * 15; ++i)
        {
            fleet.Step(car, FrameSeconds);
            car.Step(FrameSeconds, .4f, 0, i < 60 ? -.04f : .05f, false);
            draw.Advance(car, FrameSeconds);
            Record(tape, actors, fleet, car, draw.Pose, FrameSeconds, night: i >= 60 * 7);
        }
        var player = new LookBackPlayer(tape);
        var cars = new StreetCarPose[actors.CarCount];
        var trams = new StreetTramPose[actors.TramCount];
        var live = RidePose.Of(car);
        long liveFleet = Hash(fleet);
        int version = tape.Version;
        Check(player.TryEnter(true, draw.Pose) == LookBackRefusal.None && player.Length == 10 &&
              actors.TrySample(player.TapeTime, cars, trams), $"{name} F9 has a full ten-second clip and both actor channels");
        player.Paused = true;
        player.Seek(1.5);
        bool morning = player.Frame.Weather == 0 && (player.Frame.Lamps & LookBackLamps.Headlights) == 0;
        double pausedAt = player.TapeTime;
        player.Step(.25f);
        bool held = player.TapeTime == pausedAt && player.LiveSeconds(.25f) == 0;
        player.Seek(7.5);
        bool night = player.Frame.Weather == 3 && (player.Frame.Lamps & LookBackLamps.Headlights) != 0;
        player.Seek(-2);
        bool startClamped = player.Position == 0 && actors.TrySample(player.TapeTime, cars, trams);
        player.Seek(100);
        bool endClamped = player.Position == player.Length && actors.TrySample(player.TapeTime, cars, trams);
        Check(morning && night && held && startClamped && endClamped && player.Frame.Pose.Crossover == crossover,
              $"{name} paused scrubbing follows both weather states, lamps and clip boundaries");
        player.Exit();
        var restored = RidePose.Of(car);
        Check(!player.Playing && player.LiveSeconds(.25f) == 0 && player.LiveSeconds(FrameSeconds) == FrameSeconds
              && live.Equals(restored) && Hash(fleet) == liveFleet && tape.Version == version,
              $"{name} exit restores the same live state and skips the first live step");

        var recovered = Map.Starts[2];
        car.Reset(recovered.X, recovered.Z, recovered.Yaw);
        fleet.MakeRoom(car);
        draw.Snap(car);
        double recoveryTime = tape.Newest;
        tape.MarkCut();
        Record(tape, actors, fleet, car, draw.Pose, 0, night: true);
        bool cuts = actors.TrySample(recoveryTime - .005, cars, trams) && actors.TrySample(recoveryTime, cars, trams)
            && tape.TrySample(recoveryTime, out var after, out _) && after.Pose.X == recovered.X && after.Pose.Z == recovered.Z;
        Check(cuts, $"{name} recovery records both sides of a same-time scene cut");

        var walkingStart = Map.Starts[5];
        car.Reset(walkingStart.X, walkingStart.Z, walkingStart.Yaw);
        fleet.MakeRoom(car);
        var walk = new WalkModel(Ground, fleet.Boxes);
        Check(walk.TryExit(car) && walk.Body.HalfWidth > 0, $"{name} exits at the upper hill start");
        tape.Clear();
        actors.Clear();
        float footing = walk.GroundY;
        var parked = new DriveObstacle(car.X, car.Z, DriveModel.HalfWidth, DriveModel.HalfLength, car.Yaw);
        for (int i = 0; i < 12; ++i)
        {
            fleet.Step(car, FrameSeconds, walk.Body);
            walk.Step(FrameSeconds, 1, 0, false, 0, 0);
        }
        Check(walk.Active && walk.Distance > 0 && footing > 75 && parked.X == car.X && parked.Z == car.Z
              && player.TryEnter(!walk.Active, RidePose.Of(car)) == LookBackRefusal.NotDriving && actors.Count == 0,
              $"{name} live walker advances at {footing:F1} m and F9 leaves both tapes empty");
        Check(walk.TryEnter() && walk.Body.HalfWidth == 0, $"{name} re-enters from the real walker pose");
        draw.Snap(car);
        Record(tape, actors, fleet, car, draw.Pose, FrameSeconds, night: false);
        Check(actors.Newest == tape.Newest && !actors.TrySample(recoveryTime, cars, trams),
              $"{name} driving starts a fresh paired timeline after walking");
    }

    static void ReturnService()
    {
        var fleet = Fleet();
        var car = new DriveModel();
        car.Reset(-325, -2030);
        var coach = fleet.ReturnTram;
        var tape = StreetMotionCapture.Tape(fleet);
        var cars = new StreetCarPose[tape.CarCount];
        var trams = new StreetTramPose[tape.TramCount];
        bool boarded = false, left = false, sawDoors = false, sawReverse = false;
        double time = 0, reverseAt = 0;
        for (int i = 0; i < 180 * 60; ++i)
        {
            StreetTram tram = fleet.ReturnTram;
            fleet.Step(car, FrameSeconds);
            time += FrameSeconds;
            if (!boarded && tram.SafeBoarding)
            {
                tram.Door(0, out float x, out float z, out _, out _);
                boarded = tram.Board(car, new DriveObstacle(x, z, .28f, .28f, 0));
                tape.Clear();
            }
            if (boarded && !left && tram.StopType == TramStop.FarEnd && tram.SafeAlighting)
                left = tram.Release(car, 0);
            if (!left) continue;
            StreetMotionCapture.Record(tape, time, fleet);
            sawDoors |= tram.Doors > .99f;
            if (tram.Repositioning && !sawReverse) { sawReverse = true; reverseAt = time; }
            if (sawReverse && time - reverseAt > 5) break;
        }
        Check(boarded && left && sawDoors && sawReverse, "Return service boarded, ridden, alighted and recorded running empty in reverse");
        // The return tram is stationary while its rear marker becomes its head.
        bool distinct = tape.TrySample(reverseAt - .1, cars, trams);
        var before = trams[1];
        distinct &= tape.TrySample(reverseAt + 3, cars, trams);
        var after = trams[1];
        Check(distinct && before.Present && after.Present && (before.Flags & StreetTramFlags.Reverse) == 0
              && (after.Flags & (StreetTramFlags.Reverse | StreetTramFlags.OutOfService)) ==
                    (StreetTramFlags.Reverse | StreetTramFlags.OutOfService)
              && before.Station - after.Station > 3 && after.Doors == 0,
              "Return rewind restores the forward lamp end, sign, track station and door state");
    }

    static void SaloonAndHill()
    {
        var fleet = Fleet();
        var car = new DriveModel();
        car.Reset(-325, -2030);
        var tape = StreetMotionCapture.Tape(fleet);
        var cars = new StreetCarPose[tape.CarCount];
        var trams = new StreetTramPose[tape.TramCount];
        int saloon = Enumerable.Range(0, tape.CarCount).Single(i => fleet.Traffic.Model(i) == StreetTraffic.CitySaloon);
        double time = 0;
        float lo = float.MaxValue, hi = float.MinValue, xlo = lo, xhi = hi, zlo = lo, zhi = hi, steer = 0, distance = 0;
        var from = new float[tape.CarCount];
        var moved = new float[tape.CarCount];
        var wasVisible = new bool[tape.CarCount];
        var rows = new List<string> { "time,slot,model,x,y,z,yaw,steer,travel,outbound_station,return_station" };
        bool copied = true;
        for (int f = 0; f < 60 * 120; ++f)
        {
            fleet.Step(car, FrameSeconds);
            time += FrameSeconds;
            StreetMotionCapture.Record(tape, time, fleet);
            copied &= tape.TrySample(time, cars, trams);
            for (int i = 0; i < cars.Length; ++i)
            {
                var p = cars[i];
                if (!p.Visible) { wasVisible[i] = false; continue; }
                float y = Ground.Sample(p.X, p.Z).Height;
                if (!wasVisible[i]) from[i] = y;
                moved[i] = MathF.Max(moved[i], Abs(y - from[i]));
                wasVisible[i] = true;
                if (i != saloon) continue;
                copied &= p.Model == StreetTraffic.CitySaloon;
                lo = MathF.Min(lo, y); hi = MathF.Max(hi, y);
                xlo = MathF.Min(xlo, p.X); xhi = MathF.Max(xhi, p.X);
                zlo = MathF.Min(zlo, p.Z); zhi = MathF.Max(zhi, p.Z);
                steer = MathF.Max(steer, Abs(p.Steer));
                distance = MathF.Max(distance, p.Travel);
                if (f % 30 == 0)
                    rows.Add($"{time:F3},{i},{p.Model},{p.X:F3},{y:F3},{p.Z:F3},{p.Yaw:F3},{p.Steer:F3},{p.Travel:F3},{trams[0].Station:F3},{trams[1].Station:F3}");
            }
        }
        Check(copied && xhi - xlo > 10 && zhi - zlo > 10 && steer > .1f && distance > 40,
              $"Saloon m5 stays in slot {saloon} and records yaw, steer and {distance:F1} m of wheel travel");
        Check(fleet.Traffic.SoundModel(saloon) == 1 && moved.Max() > 8,
              $"Saloon keeps sound model 1; recorded lanes traverse {moved.Max():F2} m of elevation in one visible run");
        Console.WriteLine($"info saloon contact heights {lo:F2}–{hi:F2} m; peak steering {steer:F3} degrees");
        File.WriteAllLines(Data("saloon-motion.csv"), rows);
    }

}
