using System;
using System.IO;
using System.Numerics;
using System.Runtime.InteropServices;
using System.Text.Json;
using PragueDrive;
using PragueDrive.Signals;

static class Program
{
    static string Data(string file) => Path.Combine(AppContext.BaseDirectory, file);
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(Data("Ground.bytes")));
    static readonly FreeDriveMap Map = new FreeDriveMap(File.ReadAllText(Data("Route.csv")));
    static readonly string Track = File.ReadAllText(Data("Track.csv"));
    static readonly string ReturnTrack = File.ReadAllText(Data("ReturnTrack.csv"));
    static readonly string Lanes = File.ReadAllText(Data("Lanes.csv"));
    static readonly string Steps = File.ReadAllText(Data("WalkSteps.csv"));
    static readonly JsonSerializerOptions Json = new JsonSerializerOptions { IncludeFields = true };
    static bool snapshots;

    static void Require(bool value, string message)
    {
        if (!value) throw new InvalidOperationException(message);
    }

    sealed class Scene
    {
        internal readonly DriveModel Car = new DriveModel();
        internal readonly StreetVehicles Vehicles = new StreetVehicles(new StreetTram(Track), Ground, Lanes,
            new StreetTram(ReturnTrack, returnService: true));
        internal readonly WalkModel Walker;
        internal readonly PlatformBoard Outbound, Inbound;
        internal readonly TramVisit Visit = new TramVisit();
        internal readonly SignalController Lights;
        internal readonly PlayerJunction Player;
        internal readonly float Dt;

        internal Scene(int hz)
        {
            Dt = 1f / hz;
            Car.SetEnvironment(Ground.Sample);
            Car.SetObstacles(Ground.Obstacles);
            Car.SetMovingObstacles(Vehicles.Boxes);
            Park();
            Vehicles.MakeRoom(Car);
            var plan = AndelJunction.Plan();
            Lights = new SignalController(plan);
            var occupancy = new JunctionOccupancy(plan, 32);
            Vehicles.Signals(Lights, occupancy);
            Player = new PlayerJunction(Lights, occupancy);
            Lights.Start();
            Walker = new WalkModel(Ground, Vehicles.Boxes, walkSteps: Steps);
            Outbound = new PlatformBoard(Vehicles.Tram);
            Inbound = new PlatformBoard(Vehicles.ReturnTram);
        }

        internal void Park()
        {
            var p = Map.Starts[0];
            Car.Reset(p.X, p.Z, p.Yaw);
        }

        internal void Arrive(bool returning)
        {
            if (!Walker.Active) Require(Walker.TryExit(Car), "Could not leave the fixture car");
            var door = TramVisit.Landings(destination: false, returning)[2];
            Walker.Arrive(Car, new Vector2(door.X, door.Z), 0);
            Require(TramVisit.AtStop(Walker, returning), "Measured platform arrival is blocked");
        }

        internal void Step()
        {
            var service = Vehicles.PassengerTram ?? Visit.Selected;
            if (service != null) Visit.Advance(Dt, Walker, service, Car);
            if (!Walker.Active) Player.DriveAt(Car.X, Car.Z, Car.Yaw);
            else if (Vehicles.PassengerTram == null) Player.WalkAt(Walker.X, Walker.Z);
            else Player.Reset();
            Lights.Step(Dt);
            Vehicles.Step(Car, Dt, Vehicles.PassengerTram == null ? Walker.Body : default);
            Outbound.Step(Dt);
            Inbound.Step(Dt);
            Require((Outbound.Screen == PlatformScreen.Boarding) == Vehicles.Tram.SafeBoarding &&
                (Inbound.Screen == PlatformScreen.Boarding) == Vehicles.ReturnTram.SafeBoarding,
                "An active screen disagrees with that service's doors");
        }

        internal float Until(Func<bool> ready, float timeout, string failure)
        {
            int steps = 0, max = (int)(timeout / Dt);
            while (!ready() && steps++ < max) Step();
            Require(ready(), failure);
            return steps * Dt;
        }
    }

    static void Main(string[] args)
    {
        snapshots = Array.IndexOf(args, "--snapshots") >= 0;
        Fit();
        Trips(30);
        Trips(60);
        Trips(144);
        OutboundCycle();
        Hold(carBlocks: true);
        Hold(carBlocks: false);
        Console.WriteLine("PASS PlatformBoards");
    }

    static void Trips(int hz)
    {
        var scene = new Scene(hz);
        var outbound = scene.Vehicles.Tram;
        var inbound = scene.Vehicles.ReturnTram;
        scene.Until(() => outbound.SafeBoarding && inbound.SafeBoarding, 20, "Both platforms missed their opening");
        Snapshot("andel-board", scene, outbound, hz);
        scene.Arrive(returning: false);
        FinishTrip(scene, outbound);

        scene.Arrive(returning: true);
        Snapshot("nadrazni-board", scene, inbound, hz);
        float beforeTurn = FinishTrip(scene, inbound);
        Require(scene.Inbound.Screen != PlatformScreen.Delayed && scene.Inbound.Estimate > 0,
            "The normal turnaround was flagged as a hold");
        float estimate = scene.Inbound.Estimate;
        scene.Until(() => inbound.Repositioning && inbound.Speed > 1, 18, "The return coach did not reverse");
        Require(scene.Inbound.Screen != PlatformScreen.Delayed && !inbound.SafeBoarding,
            "The board advertised a hold or boarding during a normal reversal");
        scene.Until(() => inbound.Station < 35, 120, "The empty coach never approached Nádražní");
        Snapshot("nadrazni-pulling-in", scene, inbound, hz);
        float last = scene.Inbound.Estimate;
        Require(scene.Inbound.Screen == PlatformScreen.PullingIn && last > 0,
            "The short empty approach did not tell the player to wait for the coach");
        float waited = scene.Until(() => inbound.SafeBoarding, 12, "The returning doors did not open");
        Require(Math.Abs(waited - last) < 4, "The last empty approach estimate drifted from real arrival");
        Require(scene.Inbound.Screen == PlatformScreen.Boarding, "Second return arrival did not restore the board");
        Console.WriteLine($"PASS {hz} Hz live trips, {beforeTurn:F1} s to Anděl, {estimate:F1} s estimate after release, " +
                          $"{waited:F1} s to open on the last approach (estimated {last:F1} s)");
    }

    static float FinishTrip(Scene scene, StreetTram tram)
    {
        Require(scene.Visit.Call(scene.Walker, tram, scene.Car) <= TramWait.Holding,
            "The fixture could not request its service");
        scene.Until(() => tram.SafeBoarding || tram.Aboard, 12, "A called coach never opened");
        if (!tram.Aboard && !scene.Visit.Busy)
            Require(scene.Visit.Call(scene.Walker, tram, scene.Car) == TramWait.Holding, "Could not board an open coach");
        scene.Until(() => tram.Aboard, 5, "The production boarding cut failed");
        float ride = scene.Until(() => tram.SafeAlighting && tram.StopType == TramStop.FarEnd, 120,
            "The coach missed its destination");
        var board = tram.IsReturn ? scene.Inbound : scene.Outbound;
        Require(board.Screen == PlatformScreen.OnTrip && float.IsNaN(board.Estimate),
            "A service with a rider at the destination advertised its own return time");
        Require(scene.Visit.Begin(TramVisit.Transfer.Leave), "Could not start alighting");
        scene.Until(() => !tram.Aboard && !scene.Visit.Busy, 6, "The production alighting cut failed");
        return ride;
    }

    static void OutboundCycle()
    {
        const int hz = 60;
        var scene = new Scene(hz);
        var coach = scene.Vehicles.Tram;
        var board = scene.Outbound;
        scene.Until(() => coach.SafeBoarding, 20, "The first outbound opening was missing");
        scene.Until(() => board.Screen == PlatformScreen.OnRequest, 15, "A missed outbound departure showed a timetable");
        scene.Arrive(returning: false);
        Require(scene.Visit.Call(scene.Walker, coach, scene.Car) == TramWait.Moved,
            "LZE PŘIVOLAT did not match the existing covered call");
        scene.Until(() => !scene.Visit.Busy && coach.SafeBoarding, 8, "The covered request did not restore boarding");

        // Send the driver away from both ends so the normal offscreen loop
        // can restart in the south and approach Anděl through live signals.
        scene.Walker.Reset();
        var away = Map.Starts[4];
        scene.Car.Reset(away.X, away.Z, away.Yaw);
        scene.Until(() => board.Screen >= PlatformScreen.TwoMinutes, 130, "No countdown on the long inbound run to Anděl");
        Snapshot("andel-countdown", scene, coach, hz);
        scene.Until(() => board.Screen == PlatformScreen.Arriving, 190, "The long run did not get an arrival cue");
        float estimate = board.Estimate;
        float actual = 0, delayed = 0;
        while (board.Screen != PlatformScreen.AtStop && actual < 160)
        {
            scene.Step();
            actual += scene.Dt;
            if (board.Screen == PlatformScreen.Delayed) delayed += scene.Dt;
        }
        Require(board.Screen == PlatformScreen.AtStop && estimate > 0,
            $"The long run missed its stop after {actual:F1} s at station {coach.Station:F1}, screen {board.Screen}");
        Require(actual < estimate + delayed + 18, "The final approach drifted without showing a hold");
        Console.WriteLine($"PASS outbound covered call and full live restart, {estimate:F1} s estimated on approach, " +
                          $"{actual:F1} s to stop with {delayed:F1} s shown as held");
    }

    static void Hold(bool carBlocks)
    {
        var scene = new Scene(60);
        var coach = scene.Vehicles.ReturnTram;
        var board = scene.Inbound;
        var frame = coach.StopFrame(TramStop.Andel);
        float x = frame.WorldX(0, -1.8f), z = frame.WorldZ(0, -1.8f);
        if (carBlocks) scene.Car.Reset(x, z, frame.Yaw);
        else
        {
            scene.Arrive(returning: true);
            scene.Walker.Arrive(scene.Car, new Vector2(x, z), 0);
        }
        scene.Until(() => board.Screen == PlatformScreen.Delayed, 7, "A held coach displayed an arrival estimate");
        Require(float.IsNaN(board.Estimate), "A held coach reported a countdown");
        var onHold = board.Screen;
        float station = coach.Station;
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int n = 0; n < 18000; ++n)
        {
            board.Step(0);
            board.Step(float.NaN);
            board.Step(float.PositiveInfinity);
            scene.Outbound.Step(scene.Dt);
        }
        Require(GC.GetAllocatedBytesForCurrentThread() == before, "Steady platform boards allocated");
        Require(board.Screen == onHold && float.IsNaN(board.Estimate) && coach.Station == station,
            "Pause or an invalid delta advanced the readout");
        if (carBlocks) scene.Park();
        else scene.Arrive(returning: true);
        scene.Until(() => coach.SafeBoarding, 20, "The hold did not clear");
        board.Reset();
        Require(board.Screen == PlatformScreen.Boarding, "Reset did not sample the current service");
        Console.WriteLine($"PASS {(carBlocks ? "car" : "walker")} hold, frozen pause and zero steady allocations");
    }

    static void Snapshot(string name, Scene scene, StreetTram coach, int hz)
    {
        if (!snapshots || hz != 60) return;
        Console.WriteLine("SNAPSHOT " + JsonSerializer.Serialize(new {
            name, outbound = (int)scene.Outbound.Screen, inbound = (int)scene.Inbound.Screen,
            station = coach.Station, doors = coach.Doors, returning = coach.IsReturn, empty = coach.OutOfService,
            andel = Site(PlatformSites.Andel, PlatformSites.AndelYaw),
            nadrazni = Site(PlatformSites.Nadrazni, PlatformSites.NadrazniYaw)
        }));
    }

    static object Site(Vector2 p, float yaw) => new { x = p.X, y = Ground.Sample(p.X, p.Y).Height, z = p.Y, yaw };

    static void ReadMesh(string file, MeshPack.Consumer consumer) =>
        MeshPack.Read(File.ReadAllBytes(Data(file)), text => JsonSerializer.Deserialize<MeshPack.Manifest>(text, Json), consumer);

    static void Fit()
    {
        Vector3 low = new Vector3(float.PositiveInfinity), high = new Vector3(float.NegativeInfinity);
        int draws = 0, screenFaces = 0;
        float standRadius = 0, standFoot = float.PositiveInfinity, standTop = 0;
        ReadMesh("PlatformBoard.bytes", geo =>
        {
            ++draws;
            var points = MemoryMarshal.Cast<float, Vector3>(geo.Positions);
            if (geo.Info.part == "Stand")
            {
                foreach (var v in points)
                {
                    standRadius = Math.Max(standRadius, new Vector2(v.X, v.Z).Length());
                    standFoot = Math.Min(standFoot, v.Y);
                    standTop = Math.Max(standTop, v.Y);
                }
                return;
            }
            foreach (var v in points)
            { low = Vector3.Min(low, v); high = Vector3.Max(high, v); }
            if (geo.Info.part != "Screen") return;
            Require(geo.Info.texture == "Transit/PlatformDisplay" && geo.Info.mode == "unlit", "Wrong screen finish");
            screenFaces = geo.Info.ni / 3;
        });
        Require(draws == 3 && screenFaces == 4 && low.Y > 1.95f && high.Y < 2.23f,
            "The screen has lost one face, its small batch count or its mounting height");
        Require(standRadius > 0 && standRadius <= .06f && standFoot < 0 && standTop >= low.Y,
            "The return post lost its slim footprint, ground seat or case support");
        float flag = float.PositiveInfinity, timetable = float.NegativeInfinity;
        var mount = PlatformSites.Andel;
        ReadMesh("Fixtures.bytes", geo =>
        {
            if (geo.Info.texture != "Smichov/FixtureSigns") return;
            foreach (var v in MemoryMarshal.Cast<float, Vector3>(geo.Positions))
            {
                if (Vector2.DistanceSquared(new Vector2(v.X, v.Z), mount) > .38f * .38f) continue;
                if (v.Y > 2.5f) flag = Math.Min(flag, v.Y);
                else timetable = Math.Max(timetable, v.Y);
            }
        });
        float footing = Ground.Sample(mount.X, mount.Y).Height;
        Require(float.IsFinite(flag) && float.IsFinite(timetable) &&
            footing + high.Y < flag - .04f && footing + low.Y > timetable + .12f,
            "The display obscures the Anděl flag or timetable");
        FitStop(false, high, standRadius);
        FitStop(true, high, standRadius);
        foreach (PlatformScreen screen in Enum.GetValues(typeof(PlatformScreen)))
        {
            foreach (PlatformScreen other in Enum.GetValues(typeof(PlatformScreen)))
            {
                var pair = PlatformSites.Capture(screen, other);
                Require(PlatformSites.Read(pair, false) == screen && PlatformSites.Read(pair, true) == other,
                    "Recorded platform screens overlap in the F9 history");
            }
            var a = PlatformSites.ScreenUv(screen, false);
            var b = PlatformSites.ScreenUv(screen, true);
            Require(a.Z > 0 && a.Z + a.X < .5f && b.Z > .5f && b.Z + b.X < 1 && a.W > 0 && a.W + a.Y < 1,
                "A screen row samples outside its service's atlas cell");
        }
        Console.WriteLine($"PASS between the Anděl timetable and flag ({timetable:F3} m to {flag:F3} m)");
    }

    static void FitStop(bool returning, Vector3 high, float standRadius)
    {
        var tram = new StreetTram(returning ? ReturnTrack : Track, returning);
        var stop = tram.StopFrame(TramStop.Andel);
        var mount = returning ? PlatformSites.Nadrazni : PlatformSites.Andel;
        float yaw = (returning ? PlatformSites.NadrazniYaw : PlatformSites.AndelYaw) * MathF.PI / 180;
        var face = new Vector2(MathF.Sin(yaw), MathF.Cos(yaw));
        var across = new Vector2(face.Y, -face.X);
        var right = new Vector2(stop.WorldX(1, 0) - stop.X, stop.WorldZ(1, 0) - stop.Z);
        float gap = Vector2.Dot(mount - new Vector2(stop.X, stop.Z), right) - 1.27f -
            Math.Abs(Vector2.Dot(right, across)) * high.X - Math.Abs(Vector2.Dot(right, face)) * high.Z;
        Require(gap > .85f && Ground.Sample(mount.X, mount.Y).Kind == DriveSurfaceKind.Sidewalk,
            "The board or stand reached the coach or carriageway");
        float closest = float.MaxValue, headOn = 1;
        foreach (var door in TramVisit.Landings(destination: false, returning))
        {
            var view = new Vector2(door.X, door.Z) - mount;
            closest = Math.Min(closest, view.Length());
            headOn = Math.Min(headOn, Math.Abs(Vector2.Dot(Vector2.Normalize(view), face)));
        }
        Require(closest > 1.65f && headOn > .77f, "A landing reaches the stand or only sees the screen edge");
        if (returning)
        {
            // Preserve space on the direct northward transfer from the other
            // platform. The published FootTraffic fixture uses these points.
            var crossing = new Vector2(56.8f, -103.7f);
            var leg = TramVisit.ReturnPin - crossing;
            float t = Math.Clamp(Vector2.Dot(mount - crossing, leg) / leg.LengthSquared(), 0, 1);
            float distance = Vector2.Distance(mount, crossing + leg * t) - standRadius;
            Require(distance > 1.65f, "The inferred stand moved onto the tram transfer path");
            Console.WriteLine($"PASS Nádražní post {distance:F2} m from the live foot transfer");
        }
        Console.WriteLine($"PASS {(returning ? "Nádražní" : "Anděl")} fit: {gap:F2} m to the coach, " +
                          $"{closest:F2} m to the nearest landing, {MathF.Acos(headOn) * 180 / MathF.PI:F1}° maximum view angle");
    }
}
