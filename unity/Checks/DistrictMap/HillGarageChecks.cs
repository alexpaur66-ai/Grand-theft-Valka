using System;
using System.IO;
using System.Numerics;
using PragueDrive;

static class HillGarageChecks
{
    static void Check(bool ok, string message)
    {
        if (!ok) throw new Exception(message);
    }

    internal static void Run(FreeDriveMap map, DistrictDirectory directory, string groundFile)
    {
        foreach (string query in new[] { "garage", "garáž", "garaz", "pod devinem garage" })
        foreach (bool onFoot in new[] { false, true })
        {
            directory.Find(query, onFoot);
            Check(directory.Results.Count == 1, "One local garage for " + query);
            var result = directory.Results[0];
            Check(result.Name == HillGarage.Name && result.Kind == "Garage" &&
                  new Vector2(result.X, result.Z) == HillGarage.Mouth, "Garage pin must stay at the opening");
        }

        var ground = new DistrictGround(File.ReadAllBytes(groundFile));
        var middle = HillGarage.At(0, -3.5f);
        var approach = HillGarage.Approach;
        var obstacles = new SightLine(ground.Obstacles);
        Check(ground.Sample(middle.X, middle.Y).Kind == DriveSurfaceKind.Asphalt &&
              obstacles.Fraction(approach.X, approach.Y, middle.X, middle.Y) == 1,
              "The garage needs the baked asphalt bay and unobstructed opening");

        var pin = new DrivePin(map, ground);
        Check(pin.Set(HillGarage.Mouth.X, HillGarage.Mouth.Y, HillGarage.Name, false,
                      HillGarage.ApproachFor(HillGarage.Name)), "Garage pin must be selectable");
        foreach (var start in new[] { map.Starts[0], map.At(2670), map.At(2860, true) })
        {
            pin.Update(start.X, start.Z, false);
            Check(pin.Routed && !pin.Arrived, "Route to the garage from " + start.Station);
            var last = pin.Line[^1];
            var end = new Vector2(last.X, last.Z);
            Check(Vector2.Distance(end, approach) < 2.5f &&
                  Vector2.Dot(end - HillGarage.Mouth, approach - HillGarage.Mouth) > 0 &&
                  !HillGarage.AtEntrance(end.X, end.Y), "Driving route must end outside the opening");
        }

        pin.Update(approach.X, approach.Y, false);
        Check(pin.Arrived && !pin.Routed, "Stop the road trace before entering the garage");
        pin.Update(approach.X, approach.Y, true, HillGarage.AtEntrance(approach.X, approach.Y));
        Check(!pin.Arrived && !pin.Routed, "Across the street is still outside the garage on foot");
        foreach (bool crossover in new[] { false, true })
        foreach (bool noseIn in new[] { false, true })
        foreach (float side in new[] { -1f, 1f })
            Visit(ground, pin, crossover, noseIn, side);

        pin.Clear();
        Check(!pin.Active && pin.Name.Length == 0 && !pin.Routed, "Garage pin clears like any destination");
        Console.WriteLine("PASS  garage search, road approaches, and both doors and orientations in both vehicles");
    }

    static void Visit(DistrictGround ground, DrivePin pin, bool crossover, bool noseIn, float side)
    {
        var car = new DriveModel();
        car.SetEnvironment(ground.Sample);
        car.SetObstacles(ground.Obstacles);
        if (crossover) Check(car.TrySwitchVehicle(), "Switch to the crossover before the visit");
        var walker = new WalkModel(ground);
        float yaw = HillGarage.OutwardYaw + (noseIn ? 180 : 0);
        var centre = HillGarage.At(0, -3.5f);
        car.Reset(centre.X, centre.Y, yaw);
        Check(!walker.TryExit(car) && HillGarage.DriveHint(car, walker.HasExit(car)) == HillGarage.DoorRoom,
              "A centred car needs the door clearance cue");

        // The 35 cm target is guidance, not a scoring window. Ask the normal
        // door code which of these poses can be left from each side.
        foreach (var offset in new[] { .17f, .31f, .35f, .43f, .50f })
        {
            var other = HillGarage.At(side * offset, -3.35f);
            car.Reset(other.X, other.Y, yaw);
            bool clear = walker.HasExit(car);
            Check(!walker.Active && !walker.CanEnter && car.X == other.X && car.Z == other.Y &&
                  car.Yaw == yaw && car.BodySpeed == 0, "Garage hints must not park or move the player");
            string hint = HillGarage.DriveHint(car, clear);
            Check(clear == hint.StartsWith("F    ") && clear == walker.TryExit(car),
                  "Exit guidance matches real landing clearance");
            walker.Reset();
        }
        var parked = HillGarage.At(.36f * side, -3.5f);
        car.Reset(parked.X, parked.Y, yaw);
        float parkedYaw = car.Yaw;
        Check(HillGarage.DriveHint(car, walker.HasExit(car)) == "F    Get out through the clear door" &&
              walker.TryExit(car) && walker.TryGetGtDoor(out bool right, out float opening, out _) &&
              right == (noseIn ? side > 0 : side < 0) && opening > 0,
              "Leave by the clear door with either heading and vehicle");

        float aisle = -1.24f * side;
        WalkTo(walker, HillGarage.At(aisle, -.77f));
        WalkTo(walker, HillGarage.At(0, -.77f));
        WalkTo(walker, HillGarage.At(0, 1.45f));
        UpdateWalkingPin(pin, walker);
        Check(!pin.Arrived, "Walking onto the apron stays outside the garage");
        WalkTo(walker, HillGarage.At(0, -.77f));
        WalkTo(walker, HillGarage.At(aisle, -.77f));
        WalkTo(walker, HillGarage.At(aisle, -3.5f));
        UpdateWalkingPin(pin, walker);
        Check(pin.Arrived && walker.TryEnter(), "Walk back inside and re-enter the parked car");
        Check(car.X == parked.X && car.Z == parked.Y && car.Yaw == parkedYaw && car.IsCrossover == crossover,
              "The garage visit leaves the car parked where the driver placed it");
    }

    static void UpdateWalkingPin(DrivePin pin, WalkModel walker)
    {
        pin.Update(walker.X, walker.Z, true, HillGarage.AtEntrance(walker.X, walker.Z));
        Check(pin.Active && pin.X == HillGarage.Mouth.X && pin.Z == HillGarage.Mouth.Y,
              "The pin stays at the garage entrance on foot");
    }

    static void WalkTo(WalkModel walker, Vector2 target)
    {
        var leg = target - new Vector2(walker.X, walker.Z);
        var forward = Vector2.Normalize(leg);
        float yaw = MathF.Atan2(forward.X, forward.Y) * 180 / MathF.PI;
        const int rate = 60;
        for (int i = 0; i < 5 * rate; ++i)
        {
            var at = new Vector2(walker.X, walker.Z);
            bool move = Vector2.Dot(target - at, forward) > .074f;
            if (!move && walker.Speed == 0) break;
            walker.Step(1f / rate, move ? 1 : 0, 0, false, yaw - walker.Yaw, 0);
        }
        Check(Vector2.Distance(target, new Vector2(walker.X, walker.Z)) < .07f,
              "The garage walking path must remain clear at " + target);
    }
}
