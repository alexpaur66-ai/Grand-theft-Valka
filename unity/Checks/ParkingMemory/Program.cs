using System;
using System.IO;
using System.IO.Compression;
using System.Numerics;
using PragueDrive;

static class Program
{
    static string Data(string file) => Path.Combine(AppContext.BaseDirectory, file);
    static string Read(string file) => File.ReadAllText(Data(file));
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(Data("Ground.bytes")));
    static readonly string Route = Read("Route.csv");
    static readonly FreeDriveMap Map = new FreeDriveMap(Route);
    static readonly string Outbound = Read("Track.csv"), Inbound = Read("ReturnTrack.csv"), Opposite = Read("RadlickaOpposite.csv");

    sealed class Store : IParkingStore
    {
        internal string Value = "";
        internal int Writes, Deletes;
        internal bool Available = true;
        public bool TryRead(out string value) { value = Value; return Available; }
        public bool TryWrite(string value)
        {
            if (!Available) return false;
            Value = value;
            ++Writes;
            return true;
        }
        public bool TryForget()
        {
            if (!Available) return false;
            Value = "";
            ++Deletes;
            return true;
        }
    }

    static int Main()
    {
        try
        {
            Records();
            RailAndFooting();
            Restore(ParkingVehicle.VltavaGt);
            Restore(ParkingVehicle.Crossover);
            Restore(ParkingVehicle.CitySaloon);
            Console.WriteLine("PASS ParkingMemory");
            return 0;
        }
        catch (Exception error)
        {
            Console.Error.WriteLine("FAIL " + error);
            return 1;
        }
    }

    static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }

    static void Records()
    {
        var original = new ParkingRecord(ParkingVehicle.Crossover, -200.071f, -101.123f, 171.32f, 301.56f, 0x01234567);
        string text = original.Encode();
        Require(text.Length < 96 && ParkingRecord.Decode(text, out var record) == ParkingResult.Ok &&
            record.Vehicle == original.Vehicle && record.RouteKey == original.RouteKey &&
            record.X == -200.07f && record.Z == -101.12f && record.Yaw == 171.3f && record.Station == 301.6f,
            "A valid record lost its stable identifier or precision");
        for (int i = 0; i < text.Length; ++i)
        for (char c = ' '; c <= '~'; ++c)
        {
            if (c == text[i]) continue;
            string damaged = text.Substring(0, i) + c + text.Substring(i + 1);
            Require(ParkingRecord.Decode(damaged, out _) != ParkingResult.Ok, "A damaged checksum was accepted");
        }
        foreach (var bad in new[] { "P2;0", "N/A", text + "\0", new string('a', 96), new string('a', 4096), "P1;NaN" })
            Require(ParkingRecord.Decode(bad, out _) == ParkingResult.InvalidRecord, "Unreadable parking text was accepted");
        foreach (byte id in new byte[] { 3, 5, 255 })
        {
            var other = new ParkingRecord((ParkingVehicle)id, original.X, original.Z, original.Yaw, original.Station, original.RouteKey);
            Require(ParkingRecord.Decode(other.Encode(), out _) == ParkingResult.VehicleUnavailable, "A future car code changed meaning");
        }
        var outside = new ParkingRecord(ParkingVehicle.VltavaGt, FreeDriveMap.East + 1, -900, 0, 900, 0);
        Require(ParkingRecord.Decode(outside.Encode(), out _) == ParkingResult.InvalidRecord, "A valid checksum bypassed district bounds");
        Require(ParkingRecord.RouteVersion("a\nb\n") == ParkingRecord.RouteVersion("a\r\nb\r\n"),
            "Route hashes depend on line endings");
        Console.WriteLine("PASS record precision, future identifiers, bounds and all single-character ASCII edits");
    }

    static void RailAndFooting()
    {
        var box = new DriveObstacle(0, 0, DriveModel.HalfWidth, DriveModel.HalfLength, 0);
        Require(ParkingSafety.TouchesRails(in box, new[] { new Vector2(-40, 0), new Vector2(40, 0) }),
            "A segment crossing the footprint escaped the rail check");
        Require(ParkingSafety.TouchesRails(in box, new[] { new Vector2(2.30f, -40), new Vector2(2.30f, 40) }) &&
           !ParkingSafety.TouchesRails(in box, new[] { new Vector2(2.33f, -40), new Vector2(2.33f, 40) }),
            "The rail centreline clearance changed");

        var car = new DriveModel();
        DriveSurface Flat(float x, float z) => new DriveSurface(0, DriveSurfaceKind.Sidewalk);
        car.SetEnvironment(Flat);
        car.Reset(0, 0, 45);
        var right = new Vector2(MathF.Sqrt(.5f), -MathF.Sqrt(.5f));
        var land = (DriveModel.HalfWidth + .72f) * right;
        var corner = new Vector2(.26f, .26f);
        DriveObstacle Post(Vector2 p) => new DriveObstacle(p.X, p.Y, .027f, .027f, 0);
        var clear = new WalkModel(Flat, Array.Empty<DriveObstacle>());
        var blocked = new WalkModel(Flat, new[] { Post(land + corner), Post(-land + corner) });
        Require(clear.HasParkingExit(car) && !blocked.HasParkingExit(car) && !blocked.TryExit(car),
            "A hypothetical exit did not use the real .28 m world-aligned walking square");
        Require(!clear.Active && car.X == 0 && car.Z == 0, "Exit preview moved a model");

        using var memory = new MemoryStream();
        using (var zip = new GZipStream(memory, CompressionLevel.Optimal, leaveOpen: true))
        using (var write = new BinaryWriter(zip))
        {
            write.Write(0x31304750u); // PG01, one road triangle, no obstacles.
            write.Write(1);
            write.Write(0);
            write.Write((byte)DriveSurfaceKind.Asphalt);
            write.Write(1);
            foreach (float item in new float[] { 0,0,0, 1,0,0, 0,0,1 }) write.Write(item);
        }
        var triangle = new DistrictGround(memory.ToArray());
        Require(triangle.TrySample(.2f, .2f, out _) && !triangle.TrySample(9, 9, out _) &&
                triangle.Sample(9, 9).Kind == DriveSurfaceKind.Asphalt,
            "A nearest-height fallback was used as authoritative parking coverage");
        Console.WriteLine("PASS exact rail segments, .28 m world-square door sweep and actual triangle coverage");
    }

    static void Restore(ParkingVehicle id)
    {
        var moving = new DriveObstacle[2];
        var people = new DriveObstacle[2];
        var walk = new WalkModel(Ground, moving, people, Read("WalkSteps.csv"));
        var site = new ParkingSafety(Ground, Map, walk, moving, people, Route, Outbound, Inbound, Opposite);
        var car = new DriveModel();
        car.SetEnvironment(Ground.Sample);
        if (id != ParkingVehicle.VltavaGt) Require(car.TrySwitchVehicle(ParkingVehicles.Body(id)), "Could not select a parked body");
        car.Reset(-200.07f, -101.12f, 171.3f);
        var spot = site.Here(car);
        Require(site.Check(spot, ParkingFleet.All, default, out _) == ParkingResult.Ok, "The measured Radlická stop is unavailable");

        var otherStreet = new ParkingRecord(id, spot.X, spot.Z, spot.Yaw, spot.Station + 4, spot.RouteKey + 1);
        Require(site.Check(otherStreet, ParkingFleet.All, default, out _) == ParkingResult.ChangedRoad,
            "A shifted route station restored the old spot");
        var sameStreet = new ParkingRecord(id, spot.X, spot.Z, spot.Yaw, spot.Station, spot.RouteKey + 1);
        Require(site.Check(sameStreet, ParkingFleet.All, default, out _) == ParkingResult.Ok, "Changing a route label invalidated a genuinely safe spot");
        var rail = new ParkingRecord(id, -21.63f, -6.47f, 83.14f, 0, spot.RouteKey);
        Require(site.Check(rail, ParkingFleet.All, default, out _) == ParkingResult.OnRails, "A pose across the active Anděl track was accepted");
        var missingTrack = new ParkingSafety(Ground, Map, walk, moving, people, Route, Outbound, "", Opposite);
        Require(missingTrack.Check(spot, ParkingFleet.All, default, out _) == ParkingResult.ChangedRoad, "Missing rail data did not fail closed");

        var store = new Store();
        var session = new ParkingMemory(store, site, ParkingFleet.All);
        Require(!session.CanContinue && store.Writes == 0 && store.Deletes == 0, "Empty startup mutated storage");
        var body = new DriveObstacle(spot.X, spot.Z, .28f, .28f, 0);
        Require(session.Remember(car, ParkingFleet.All, in body) == ParkingResult.Occupied && store.Writes == 0,
            "Parking accepted a player inside the saved body");
        Require(session.Remember(car, ParkingFleet.All, default) == ParkingResult.Ok && store.Writes == 1, "Explicit save did not write one record");
        Require(session.Remember(car, ParkingFleet.All, default) == ParkingResult.Ok && store.Writes == 1,
            "Remembering the identical stored pose wrote a second record");
        var restart = new ParkingMemory(store, site, ParkingFleet.All);
        Require(restart.CanContinue && restart.CheckResume(ParkingFleet.All, out var actual, out var place) == ParkingResult.Ok &&
            actual == id && place.X == spot.X && place.Z == spot.Z, "A restarted store session lost the car or pose");
        var other = id == ParkingVehicle.Crossover ? ParkingFleet.Saloon : ParkingFleet.Crossover;
        var unavailable = new ParkingMemory(store, site, other);
        Require(unavailable.CanContinue == (id == ParkingVehicle.VltavaGt) && store.Deletes == 0,
            "An unavailable body was offered or accidentally forgotten");

        moving[0] = new DriveObstacle(spot.X, spot.Z, .9f, 2.12f, spot.Yaw);
        Require(restart.CheckResume(ParkingFleet.All, out _, out _) == ParkingResult.Occupied && !restart.CanContinue &&
            store.Writes == 1 && store.Deletes == 0, "New traffic did not block the restore or it erased storage");
        moving[0] = default;
        var forward = car.Yaw * MathF.PI / 180;
        var right = new Vector2(MathF.Cos(forward), -MathF.Sin(forward));
        for (int i = 0; i < moving.Length; ++i)
        {
            var feet = new Vector2(car.X, car.Z) + right * ((i == 0 ? -1 : 1) * (DriveModel.HalfWidth + .72f));
            moving[i] = new DriveObstacle(feet.X, feet.Y, .07f, .07f, 0);
        }
        Require(site.Check(spot, ParkingFleet.All, default, out _) == ParkingResult.DoorBlocked,
            "The car fitted between two live obstacles but neither door had room for the player");
        Array.Clear(moving, 0, moving.Length);
        var again = new ParkingMemory(store, site, ParkingFleet.All);
        Require(again.CanContinue, "A temporary obstruction permanently invalidated the record");

        store.Available = false;
        Require(!again.Forget() && again.HasRecord, "A failed delete was presented as successful");
        store.Available = true;
        Require(again.Forget() && store.Deletes == 1 && !again.CanContinue && store.Value == "", "Forget did not erase only the bookmark");
        Console.WriteLine($"PASS {ParkingVehicles.Name(id)} real parking, changed roads, blocked restore and opt-out");
    }
}
