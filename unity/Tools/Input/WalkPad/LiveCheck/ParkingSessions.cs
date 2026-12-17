using System;
using System.IO;
using PragueDrive;
using static PragueDrive.PadButtons;
using static PragueDrive.PragueGame;
using Key = UnityEngine.KeyCode;

static class ParkingSessions
{
    sealed class Store : IParkingStore
    {
        internal string Value = "";
        internal int Writes, Removes;
        public bool TryRead(out string value) { value = Value; return true; }
        public bool TryWrite(string value) { ++Writes; Value = value; return true; }
        public bool TryForget() { ++Removes; Value = ""; return true; }
    }

    internal static void Check(string assets)
    {
        foreach (VehicleBody body in Enum.GetValues<VehicleBody>())
        {
            bool useCross = body == VehicleBody.Crossover;
            var store = RememberAtRadlicka(assets, body);
            var restart = new PragueGame(assets, store, title: true);
            var opening = Pose(restart);
            restart.Require(restart.CanContinueParking && restart.Car.Body == VehicleBody.Gt && opening.X > -100,
                "The title moved or switched the car before consent");
            restart.Require(restart.ParkingStreet.Contains("Radlická") && restart.ParkingVehicleName ==
                (useCross ? "Crossover" : body == VehicleBody.Saloon ? "City Saloon" : "Vltava GT"), "The title did not identify the saved street and car");
            restart.Tick(A);
            restart.Tick(A);
            restart.Require(restart.State == Mode.Ready, "Held A continued before controller neutral");
            restart.Tick();
            if (useCross) restart.ContinueParkingWithReset(A);
            else restart.ContinueParkingWithReset(keys: new[] { Key.Return, Key.W });
            var resumed = Pose(restart);
            restart.Require(restart.Car.Body == body && restart.State == Mode.Driving &&
                Math.Abs(resumed.X + 200.07f) < .011f && Math.Abs(resumed.Z + 101.12f) < .011f &&
                Math.Abs(resumed.Yaw - 171.3f) < .011f && store.Writes == 1 && store.Removes == 0,
                "A restarted instance did not restore the saved pose and vehicle");
            if (!useCross)
            {
                for (int i = 0; i < 35; ++i) restart.Tick(keys: new[] { Key.W });
                restart.Require(Pose(restart) == resumed, "A pedal held across Continue moved the restored car");
            }
            restart.Tick();
            restart.Require(Pose(restart) == resumed, "Continuing applied a stale input or displaced the car");
            Console.WriteLine($"PASS {restart.CarName} with {(useCross ? "A" : "Enter")} restored after restart");

            if (body == VehicleBody.Gt) Refusals(assets, store.Value);
        }
    }

    static Store RememberAtRadlicka(string assets, VehicleBody body)
    {
        var store = new Store();
        var first = new PragueGame(assets, store, title: true);
        var opening = Pose(first);
        first.Tick();
        first.Tick(keys: new[] { Key.Return });
        first.Require(!first.CanContinueParking && first.State == Mode.Driving && Pose(first) == opening,
            "An empty store changed the ordinary Anděl start");
        first.PlaceForParking(-200.07f, -101.12f, 171.3f, body);

        // A perfectly still fresh teleport has yet to settle in play.
        first.Tick(keys: new[] { Key.F });
        first.Require(first.OnFoot, "Fixture could not step out at Radlická");
        first.Tick(keys: new[] { Key.M });
        first.Tick(keys: new[] { Key.T });
        first.Require(first.ParkingActionAvailable && store.Writes == 0 && first.ParkingNotice.Contains("one second"),
            "A fresh reset could be remembered or had no explanation");
        first.Tick(keys: new[] { Key.M });
        first.Tick(keys: new[] { Key.F });
        first.Require(!first.OnFoot, "Fixture could not get back into the car");
        for (int i = 0; i < 150; ++i) first.Tick(keys: new[] { Key.Space });

        first.Tick(keys: new[] { Key.F9 });
        first.Require(first.State == Mode.Replay, "F9 did not open replay in the parked car");
        first.Tick(RightShoulder, keys: new[] { Key.T });
        first.Require(first.State == Mode.Replay && store.Writes == 0, "Replay wrote parking");
        first.Tick(keys: new[] { Key.F9 });
        first.Tick();
        first.Require(first.State == Mode.Driving && store.Writes == 0, "F9 resume wrote parking");

        first.Tick(keys: new[] { Key.F });
        first.Require(first.OnFoot && store.Writes == 0, "An ordinary exit remembered parking without consent");
        first.Tick();
        first.Tick(Menu | RightShoulder);
        first.Tick(RightShoulder);
        first.Require(first.State == Mode.Map && first.ParkingActionAvailable && store.Writes == 0,
            "Held RB saved while opening the map");
        first.Tick();
        first.Tick(keys: new[] { Key.Tab });
        first.Tick(keys: new[] { Key.Slash });
        first.Tick(RightShoulder, keys: new[] { Key.T });
        first.Require(first.SearchActive && store.Writes == 0, "Parking command escaped the map search");
        first.Tick(keys: new[] { Key.Escape });
        first.Tick();
        first.Tick(keys: new[] { Key.Escape });
        first.Tick();
        if (body == VehicleBody.Crossover) first.Tick(RightShoulder);
        else first.Tick(keys: new[] { Key.T });
        first.Require(store.Writes == 1 && first.HasRememberedParking &&
            ParkingRecord.Decode(store.Value, out var record) == ParkingResult.Ok &&
            ParkingVehicles.Body(record.Vehicle) == body,
            "Explicit save did not record the car: " + first.ParkingNotice);
        return store;
    }

    static void Refusals(string assets, string record)
    {
        var store = new Store { Value = record };
        var occupied = new PragueGame(assets, store, title: true);
        occupied.Require(occupied.CanContinueParking, "Fixture failed the first safety check");
        var opening = Pose(occupied);
        occupied.vehicles.Boxes[^1] = new DriveObstacle(-200.07f, -101.12f, .9f, 2.1f, 171.3f);
        occupied.Tick(keys: new[] { Key.Return });
        occupied.Require(Pose(occupied) == opening && occupied.State == Mode.Driving && store.Removes == 0 && !occupied.CanContinueParking,
            "Continue displaced a new obstruction or deleted a record during a transient hold");

        var skip = new PragueGame(assets, store, title: true);
        skip.Tick();
        skip.Tick(X | A);
        skip.Require(skip.State == Mode.Driving && Pose(skip) == opening && store.Value == record,
            "X did not start at Anděl while keeping the bookmark");

        var forget = new PragueGame(assets, store, title: true);
        forget.Tick(LeftShoulder);
        forget.Require(store.Removes == 0, "Held LB forgot parking before controller neutral");
        forget.Tick();
        forget.Tick(LeftShoulder);
        forget.Require(forget.State == Mode.Ready && store.Value.Length == 0 && store.Removes == 1 &&
            !forget.CanContinueParking, "Title LB did not forget only the bookmark");

        var broken = new Store { Value = "P1;NaN;01\0" };
        var normal = new PragueGame(assets, broken, title: true);
        normal.Require(!normal.CanContinueParking && normal.HasRememberedParking, "A corrupt record became a Continue offer");
        normal.Tick(keys: new[] { Key.Return });
        normal.Require(Pose(normal) == opening && normal.State == Mode.Driving && broken.Removes == 0 && broken.Writes == 0,
            "A corrupt record changed the default start or mutated storage");
        Console.WriteLine("PASS occupied and corrupt fallback, Anděl start, Forget and F9/input guards");
    }

    internal static PragueGame RestoreAtAndel(string assets)
    {
        var defaults = new PragueGame(assets);
        var route = File.ReadAllText(Path.Combine(assets, "Resources/Smichov/Route.csv"));
        var store = new Store { Value = defaults.RecordAtOpening(route) };
        var resumed = new PragueGame(assets, store, title: true);
        resumed.Require(resumed.CanContinueParking, "The Anděl platform test start is no longer a safe parking spot");
        resumed.ContinueParkingWithReset(keys: new[] { Key.Return });
        resumed.Tick();
        return resumed;
    }

    static (float X, float Z, float Yaw) Pose(PragueGame game) => (game.Car.X, game.Car.Z, game.Car.Yaw);
}
