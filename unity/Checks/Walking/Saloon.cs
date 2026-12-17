using System;
using System.Numerics;
using PragueDrive;
using static System.MathF;

static partial class Program
{
    static void SaloonDoors()
    {
        var car = Car();
        car.SetEnvironment(Flat);
        Check(car.TrySwitchVehicle(VehicleBody.Saloon), "Select saloon for door check");
        var traffic = new DriveObstacle[1];
        var people = new DriveObstacle[1];
        var walk = new WalkModel(Flat, Array.Empty<DriveObstacle>(), traffic, people);
        float lo = 1, hi = 0;
        for (int yaw = 0; yaw < 360; ++yaw)
        {
            // Span cell boundaries at the far end of the district.
            car.Reset(11.98f, -2090, yaw);
            var box = car.ContactBox;
            Vector2 origin = new(box.X, box.Z), right = new(box.C, -box.S), forward = new(box.S, box.C);
            Vector2 At(float x, float z) => origin + right*x + forward*z;
            DriveObstacle Wall(float x)
            {
                var p = At(x, 0);
                return new DriveObstacle(p.X, p.Y, .05f, 3, yaw);
            }

            void Landing(int side)
            {
                Check(walk.HasExit(car) && !walk.Active && walk.TryExit(car) && walk.CanEnter, $"Exit at {yaw}");
                var p = Position(walk);
                float x = side < 0 ? -1.34f : 1.331f;
                float gap = Abs(Vector2.Dot(p-origin, right)) - box.HalfWidth - .28f*(Abs(box.C) + Abs(box.S));
                Check(walk.Body.C == 1 && walk.Body.HalfWidth == .28f && !Hits(walk.Body, in box) &&
                    Vector2.Distance(p, At(x, side < 0 ? .02f : 0)) < .0003f &&
                    gap > (side < 0 ? .028f : .019f), $"Projected square at {yaw}, side {side}");
            }

            Landing(-1);
            Check(walk.TryGetGtDoor(out bool passenger, out float room, out float along) &&
                !passenger && Abs(along - .02f) < .0003f && room > 0 && room < .4f, $"Unsafe opening at {yaw}: {room}");
            lo = Min(room, lo);
            hi = Max(room, hi);
            walk.Arrive(car, At(-1.60f, -.44f), yaw);
            Check(walk.TryGetGtDoor(out _, out float full, out _) && full == 1 && walk.GtClearance(true) == 0,
                $"Cannot open 68 degrees from waiting point at {yaw}: {full}");
            Check(walk.TryEnter(), "Cannot return from the waiting point");

            // Moving traffic on the driver's side leaves a discrete transfer
            // from the right. With both sides occupied even the preview fails.
            traffic[0] = Wall(-1.36f);
            people[0] = Wall(1.36f);
            Check(!walk.HasExit(car) && !walk.TryExit(car), "Exited through another person");
            people[0] = default;
            Landing(1);
            Check(!walk.TryGetGtDoor(out _, out _, out _) && walk.GtClearance(true) == 0 && walk.TryEnter(),
                "Passenger transfer exposed a second door or could not return");
            traffic[0] = default;
            if (yaw == 0 || yaw == 45)
            {
                // A 350 mm lateral gap fits the square at 0°, but needs 396 mm at 45°.
                var narrow = new WalkModel(Flat, new[] { Wall(-1.74f) });
                Check(narrow.TryExit(car) && Sign(Vector2.Dot(Position(narrow)-origin, right)) == (yaw == 0 ? -1 : 1),
                    "Tight wall ignored projected square width");
            }
        }
        Console.WriteLine($"PASS  Saloon both sides at 360 headings, {68*lo:F0}–{68*hi:F0}° at landing, 68° after stepping back");

        car.Reset(0, 0);
        Check(walk.TryExit(car), "Automatic door setup");
        GtDoorMotion motion = default;
        motion.StepOut(false, walk.GtClearance(false));
        void StepDoor(float seconds)
        {
            bool near = walk.TryGetGtDoor(out _, out float safe, out _);
            if (!near) safe = walk.GtClearance(false);
            motion.Step(seconds, near, safe);
            Check(motion.Open <= safe && !motion.Right, "Swing hit a live actor");
        }
        StepDoor(.25f);
        Check(motion.Open > 0, "Automatic swing missing");
        // Reach the waiting point on foot, hold, then let actors cross the arc.
        for (int i = 0; i < 180; i++)
        {
            walk.Step(1f/60, (-.44f-walk.Z)*2, (-1.60f-walk.X)*2, false, 0, 0);
            StepDoor(1f/60);
        }
        Check(!motion.Active && motion.Toggle(false, walk.GtClearance(false)), "Hold refused");
        StepDoor(1);
        Check(motion.Held && motion.Open == 1, "Waiting point did not clear the trailing edge");
        StepDoor(0);
        Check(motion.Open == 1, "Pause changed the opening");

        traffic[0] = new DriveObstacle(-2.46f, 1.86f, .90f, 1.7f, 0);
        StepDoor(1f/60);
        Check(motion.Open > .5f && motion.Open < 1, "Passing car ignored");
        traffic[0] = default;
        people[0] = new DriveObstacle(-1.35f, .55f, .23f, .23f, 0);
        StepDoor(1f/60);
        Check(motion.Open > 0 && motion.Open < .55f && motion.Held, $"Resident clearance {motion.Open}, held {motion.Held}");
        people[0] = default;
        StepDoor(1);
        Check(motion.Open == 1 && motion.Toggle(false, 1), "Held door did not recover");
        StepDoor(1);
        Check(!motion.Active && motion.Toggle(false, 1), "Could not close and reopen");
        StepDoor(1);
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 120; ++i)
        {
            walk.Step(1f/60, (.02f-walk.Z)*2, (-1.34f-walk.X)*2, false, 0, 0);
            StepDoor(1f/60);
        }
        Check(GC.GetAllocatedBytesForCurrentThread() == before, "Live saloon door checks allocated");
        Check(motion.Open < .4f && motion.Held && walk.TryEnter(), "Held door blocked return to the landing");
        car.Step(.25f, 1, 0, 0, false);
        Check(!walk.TryExit(car), "Exited a moving saloon");

        // Test the closed-door transfer on the side opposite a parallel
        // wall. A 700 mm gap still leaves less than one half-square outside
        // the driver point. A 900 mm gap clears both feet and the whole arc.
        car.Reset(0, 0);
        foreach (float gap in new[] { .30f, .50f, .70f, .90f })
        {
            var wall = new DriveObstacle(-DriveModel.HalfWidth-gap-.05f, 0, .05f, 3, 0);
            var lane = new WalkModel(Flat, new[] { wall });
            Check(lane.TryExit(car) && !Hits(lane.Body, wall) && lane.CanEnter &&
                lane.TryGetGtDoor(out _, out _, out _) == (gap > .7f), $"Transfer at gap {gap}");
            Check(lane.TryEnter(), $"Return at gap {gap}");
        }

        // A very small post intersects the arc between shut and fully open.
        var post = new DriveObstacle(-1.32f, .18f, .009f, .009f, 37);
        var tight = new WalkModel(Flat, new[] { post });
        Check(tight.TryExit(car), "Post setup");
        tight.Arrive(car, new Vector2(-1.60f, -.44f), 0);
        float limit = tight.GtClearance(false);
        Check(limit > .3f && limit < .7f, $"Missed post in middle of sweep: {limit}");
        Console.WriteLine("PASS  Saloon hold, close, pause, passing car, resident, oblique post and moving lockout");
    }

    static void SaloonContacts()
    {
        var car = Car();
        car.SetEnvironment(Flat);
        var tram = new StreetTram(Track);
        var vehicles = new StreetVehicles(tram, Ground, Lanes);
        var box = tram.Boxes[0];
        float station = tram.Station;
        // Place the opposite boundary halfway through the extra 30 mm of nose.
        const float edge = 2.135f;
        foreach (var type in new[] { VehicleBody.Gt, VehicleBody.Crossover, VehicleBody.Saloon })
        {
            car.Reset(0, 0);
            Check(type == car.Body || car.TrySwitchVehicle(type), "Change body for contact tests");
            bool longer = type == VehicleBody.Saloon;
            vehicles.Traffic.Boxes[0] = new DriveObstacle(0, edge + .4f + .1f, .1f, .1f, 0);
            vehicles.Traffic.MakeRoom(car);
            Check((vehicles.Traffic.Boxes[0].HalfWidth == 0) == longer, "Traffic used wrong length");
            float side = 1.27f + .15f + edge;
            car.Reset(box.X + side*box.C, box.Z - side*box.S, Atan2(box.S, box.C)*180/PI + 90);
            tram.MakeRoom(car);
            Check((tram.Station != station) == longer, "Tram used wrong length");
        }

        car.Reset(0, 0);
        Check(car.TrySwitchVehicle(VehicleBody.Gt), "Swap setup");
        car.SetMovingObstacles(vehicles.Boxes);
        vehicles.Traffic.Boxes[0] = new DriveObstacle(0, edge + .10f, .5f, .10f, 0);
        vehicles.Step(car, 0);
        Check(!car.TrySwitchVehicle(VehicleBody.Saloon) && car.Body == VehicleBody.Gt && car.Z == 0,
            "Swapped through a moving obstacle at the bumper");
        vehicles.Traffic.Boxes[0] = default;
        vehicles.Step(car, 0);
        Check(car.TrySwitchVehicle(VehicleBody.Saloon), "Cleared slot still blocked the longer car");

        car.SetEnvironment(Ground.Sample);
        car.SetObstacles(Ground.Obstacles);
        var walk = new WalkModel(Ground, vehicles.Boxes, walkSteps: Steps);
        foreach (var start in Map.Starts)
        {
            car.Reset(start.X, start.Z, start.Yaw);
            vehicles.MakeRoom(car);
            Check(walk.TryExit(car) && walk.TryGetGtDoor(out bool right, out float fraction, out _) &&
                  !right && fraction > 0 && walk.TryEnter(), $"Saloon door at {start.Name}");
        }
        Console.WriteLine("PASS  Saloon, GT and crossover tram and traffic buffer, six mapped saloon starts");
    }
}
