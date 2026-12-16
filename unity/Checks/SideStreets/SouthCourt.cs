using System;
using System.Numerics;
using System.Linq;
using PragueDrive;
using static System.MathF;
using static System.Numerics.Vector2;

// Rehearse two marked bays in SouthCourt/court.json with the adjacent bays
// occupied. Targets are rear axle positions in map metres. The service drive
// follows OSM way 30625498. DomovyEdge records the raised gate.
static class SouthCourt
{
    static readonly Vector2 Gate = new(-59.35f, -418.78f);
    static readonly Vector2 GateHousing = new(-63.078f, -419.272f);
    static readonly Vector2[] Occupied = {
        new(-55.587f, -406.553f), new(-55.95f, -404.08f), new(-65.328f, -399.637f),
        new(-77.138f, -401.764f), new(-84.706f, -410.234f), new(-83.862f, -416.174f),
    };

    static readonly Vector2[] StreetApproach = {
        new(-49, -427.35f), new(-53.5f, -428.3f), new(-55.5f, -428.0f),
        new(-57.2f, -426.8f), new(-58.45f, -423.5f), new(-59.28f, -418.9f),
        new(-60.67f, -411.0f),
    };

    static readonly Vector2[] StreetDeparture = {
        new(-60.22f, -414.0f), new(-59.43f, -419), new(-58.7f, -423.5f),
        new(-58.15f, -426.25f), new(-56.8f, -428.45f), new(-54.8f, -429.15f),
        new(-47.5f, -428.2f),
    };

    sealed record Bay(string Id, Vector2 Centre, float ExitYaw, float HalfWidth, float HalfLength,
                      Vector2[] Approach, Vector2[] Reverse, Vector2[] Departure);

    static readonly Bay[] Practice = {
        new("SC03", new(-66.281f, -409.438f), 81.64f, 1.25f, 2.5f,
            new Vector2[] {
                new(-61.58f, -408.2f), new(-62.25f, -406.65f), new(-62.259f, -404.754f),
            },
            new Vector2[] {
                new(-62.218f, -405.458f), new(-62.300f, -406.159f), new(-62.502f, -406.836f),
                new(-62.818f, -407.467f), new(-63.240f, -408.033f), new(-63.753f, -408.518f),
                new(-64.343f, -408.906f), new(-64.991f, -409.186f), new(-65.677f, -409.349f),
                new(-67.508f, -409.618f),
            },
            new Vector2[] {
                new(-66.271f, -409.437f), new(-65.566f, -409.395f), new(-64.865f, -409.477f),
                new(-64.189f, -409.679f), new(-63.558f, -409.995f), new(-62.991f, -410.417f),
                new(-62.507f, -410.930f), new(-62.118f, -411.520f), new(-61.838f, -412.168f),
                new(-61.675f, -412.855f),
            }),
        new("SC07", new(-71.927f, -409.259f), 79.79f, 1.15f, 3f,
            new Vector2[] {
                new(-61.05f, -407.7f), new(-61.05f, -404.3f), new(-61.370f, -400.794f),
            },
            new Vector2[] {
                new(-61.303f, -401.531f), new(-61.365f, -402.270f), new(-61.554f, -402.986f),
                new(-61.864f, -403.658f), new(-62.287f, -404.267f), new(-62.809f, -404.793f),
                new(-63.414f, -405.220f), new(-64.084f, -405.535f), new(-64.799f, -405.730f),
                new(-65.016f, -405.769f), new(-65.442f, -405.869f), new(-65.854f, -406.015f),
                new(-66.248f, -406.205f), new(-66.620f, -406.436f), new(-66.964f, -406.706f),
                new(-67.278f, -407.012f), new(-67.556f, -407.349f), new(-67.835f, -407.686f),
                new(-68.148f, -407.992f), new(-68.492f, -408.262f), new(-68.864f, -408.493f),
                new(-69.258f, -408.683f), new(-69.671f, -408.829f), new(-70.096f, -408.929f),
                new(-73.147f, -409.479f),
            },
            new Vector2[] {
                new(-66.130f, -408.215f), new(-65.410f, -408.149f), new(-64.689f, -408.210f),
                new(-63.990f, -408.394f), new(-63.333f, -408.698f), new(-62.739f, -409.110f),
                new(-62.225f, -409.620f), new(-61.808f, -410.211f), new(-61.500f, -410.866f),
                new(-61.310f, -411.564f),
            }),
    };

    internal static void Run(DistrictGround ground, bool shower)
    {
        var occupied = new DriveObstacle[Occupied.Length];
        for (int i = 0; i < Occupied.Length; i++)
        {
            var centre = Occupied[i];
            int index = Array.FindIndex(ground.Obstacles, o => o.HalfLength > 1.5f &&
                Distance(new(o.X, o.Z), centre) < .05f);
            if (index < 0) throw new Exception($"Missing parked car at {centre}");
            occupied[i] = ground.Obstacles[index];
        }
        foreach (var bay in Practice)
            foreach (int hz in new[] { 30, 60, 120 }) Run(ground, occupied, shower, hz, bay);
    }

    static void Run(DistrictGround ground, DriveObstacle[] occupied, bool shower, int hz, Bay bay)
    {
        float dt = 1f / hz;
        int housingIndex = Array.FindIndex(ground.Obstacles, o => Distance(new(o.X, o.Z), GateHousing) < .05f);
        if (housingIndex < 0)
            throw new Exception("Missing baked Ženské domovy gate housing");
        var housing = ground.Obstacles[housingIndex];
        var car = new DriveModel { Wetness = shower ? 1 : 0 };
        car.SetEnvironment(ground.Sample);
        car.SetObstacles(ground.Obstacles);
        car.Reset(-43, -426.15f, -100);
        Vector2 Position() => new(car.X, car.Z);
        Vector2 Forward() => new(Sin(car.Yaw * PI / 180), Cos(car.Yaw * PI / 180));
        Vector2 Rear() => Position() - DriveModel.Axle * Forward();
        float entryOffset = float.PositiveInfinity, exitOffset = float.PositiveInfinity;
        float cabinetGap = float.PositiveInfinity, reverseTravel = 0;
        float rise = 0, carsGap = float.PositiveInfinity;

        void Step(string leg, float gas, float brake, float turn, bool hold)
        {
            var before = Position();
            float oldHeight = car.BodyHeight;
            car.Step(dt, gas, brake, turn, hold);
            var position = Position();
            var centre = ground.Sample(position.X, position.Y).Kind;
            foreach (var parkedCar in occupied)
                carsGap = Min(carsGap, Gap(position, Forward(), parkedCar));
            rise = Max(rise, Abs(car.BodyHeight - oldHeight));
            if (car.Impact > 0 || FreeDriveMap.NeedsRecovery(position.X, position.Y, false) || rise >= Min(.065f, 2.7f / hz))
                throw new Exception($"South court {leg}: {position}, yaw {car.Yaw:F1}, speed {car.Speed:F2}, impact {car.Impact:F3}, rise {rise:F3}");
            float paving = car.SurfaceWeight(DriveSurfaceKind.Asphalt) + car.SurfaceWeight(DriveSurfaceKind.Cobble);
            if (paving + car.SurfaceWeight(DriveSurfaceKind.Sidewalk) != 1)
                throw new Exception($"{bay.Id} {leg}: GT left paved materials at {position}");
            if (position.Y > Gate.Y - 1 &&
                (paving != 1 || (centre != DriveSurfaceKind.Asphalt && centre != DriveSurfaceKind.Cobble)))
                throw new Exception($"{bay.Id} {leg}: GT left the paving at {position}, wheels {paving:P0}");
            if (car.Reversing && car.Speed < -.15f)
                reverseTravel += Distance(before, position);
            if (Abs(position.Y - Gate.Y) < 1)
            {
                if (centre != DriveSurfaceKind.Asphalt)
                    throw new Exception($"{bay.Id} {leg}: missing gate asphalt at {position}");
                cabinetGap = Min(cabinetGap, Gap(position, Forward(), housing));
                if (before.Y < Gate.Y && position.Y >= Gate.Y)
                    entryOffset = Min(entryOffset, Abs(position.X - Gate.X));
                if (before.Y > Gate.Y && position.Y <= Gate.Y)
                    exitOffset = Min(exitOffset, Abs(position.X - Gate.X));
            }
        }

        void Move(string leg, bool reverse, params Vector2[] targets)
        {
            Vector2 start = Rear();
            int i = 0;
            for (int tick = 0; tick < hz * 90; tick++)
            {
                var rear = Rear();
                while (i + 1 < targets.Length && Dot(targets[i] - rear, targets[i] - start) < 0)
                    start = targets[i++];
                var along = Normalize(targets[i] - start);
                float ahead = Dot(targets[i] - rear, along);
                if (i == targets.Length - 1 && ahead < .2f)
                {
                    for (int stop = 0; stop < hz * 3 / 4 && car.BodySpeed > .02f; stop++)
                        Step(leg, reverse ? 1 : 0, reverse ? 0 : 1, 0, true);
                    if (car.BodySpeed > .02f || Distance(Rear(), targets[^1]) > .65f)
                        throw new Exception($"South court {leg}: missed rear axle finish, {Rear()} vs {targets[^1]}, yaw {car.Yaw:F1}");
                    return;
                }
                float look = reverse ? 1.45f : 2.15f;
                var heading = ahead < look && i + 1 < targets.Length
                    ? Normalize(targets[i + 1] - targets[i]) : along;
                Vector2 target = targets[i] + (look - ahead) * heading;
                Vector2 forward = Forward();
                Vector2 offset = target - rear;
                float curvature = 2 * Dot(offset, new(forward.Y, -forward.X)) / offset.LengthSquared();
                float turn = 1.18f * Atan(2 * DriveModel.Axle * curvature) / .637f;
                float desired = reverse ? .85f : 1.5f;
                if (i == targets.Length - 1) desired = Min(desired, .3f + ahead * .8f);
                float effort = 2.3f * (desired - Abs(car.Speed)) + .61f;
                float drive = Math.Clamp(effort / (reverse ? 3.8f : 5.79f), 0, 1);
                float brake = Math.Clamp(-effort / 6f, 0, 1);
                if (car.Reversing != reverse) { drive = 1; brake = 0; }
                Step(leg, reverse ? brake : drive, reverse ? drive : brake, turn, false);
            }
            throw new Exception($"South court {leg}: timed out at {Position()}, yaw {car.Yaw:F1}, next {targets[i]}");
        }

        Move("approach through the gate", false, StreetApproach.Concat(bay.Approach).ToArray());
        if (entryOffset > .5f)
            throw new Exception($"Missed the raised gate on entry by {entryOffset:F2} m");
        Move($"reverse into {bay.Id}", true, bay.Reverse);
        if (reverseTravel < 7 || Abs(IEEERemainder(car.Yaw - bay.ExitYaw, 360)) > 3)
            throw new Exception($"{bay.Id} parking alignment at {Position()}, yaw {car.Yaw:F1} and {reverseTravel:F1} m in reverse");
        float angle = bay.ExitYaw * PI / 180;
        var nose = new Vector2(Sin(angle), Cos(angle));
        var right = new Vector2(nose.Y, -nose.X);
        var offset = Position() - bay.Centre;
        float front = bay.HalfLength - Abs(Dot(offset, nose))
            - DriveModel.HalfLength * Abs(Dot(Forward(), nose)) - DriveModel.HalfWidth * Abs(Dot(Forward(), right));
        float side = bay.HalfWidth - Abs(Dot(offset, right))
            - DriveModel.HalfWidth * Abs(Dot(Forward(), nose)) - DriveModel.HalfLength * Abs(Dot(Forward(), right));
        if (front < .12f || side < .12f)
            throw new Exception($"{bay.Id} body too close to the markings, side {side:F2} m and end {front:F2} m");
        float walked = WalkAndReturn(ground, car, hz);
        Move("exit through the raised gate", false, bay.Departure.Concat(StreetDeparture).ToArray());
        if (carsGap < .25f) throw new Exception($"{bay.Id} parked-car gap only {carsGap:F2} m");
        if (exitOffset > .5f || cabinetGap < .15f || car.Reversing || car.SurfaceWeight(DriveSurfaceKind.Asphalt) != 1)
            throw new Exception($"South court exit did not finish on Za Ženskými domovy at {Position()}");
        Console.WriteLine($"PASS  Ženské domovy {bay.Id} {(shower ? "wet" : "dry")} at {hz} Hz, gate offsets {entryOffset:F2}/{exitOffset:F2} m, " +
                          $"housing gap ≥{cabinetGap:F2} m, parked-car gap ≥{carsGap:F2} m, bay margins {side:F2}/{front:F2} m, " +
                          $"{reverseTravel:F1} m in reverse, walked {walked:F1} m and re-entered, max frame step {rise * 1000:F1} mm");
    }

    static float WalkAndReturn(DistrictGround ground, DriveModel car, int hz)
    {
        var parked = new Vector2(car.X, car.Z);
        float parkedYaw = car.Yaw;
        var walk = new WalkModel(ground);
        if (!walk.TryExit(car))
            throw new Exception($"South court at {hz} Hz: both GT doors blocked at {parked}");

        void WalkTo(Vector2 target)
        {
            for (int frame = 0; frame < 5 * hz; frame++)
            {
                var delta = target - new Vector2(walk.X, walk.Z);
                if (delta.Length() < .12f) return;
                float yaw = Atan2(delta.X, delta.Y) * 180 / PI;
                walk.Step(1f / hz, 1, 0, false, yaw - walk.Yaw, 0);
                if (walk.Surface != DriveSurfaceKind.Asphalt && walk.Surface != DriveSurfaceKind.Sidewalk)
                    throw new Exception($"South court at {hz} Hz: walk left the pavement at ({walk.X:F2}, {walk.Z:F2})");
            }
            throw new Exception($"South court at {hz} Hz: walk blocked at ({walk.X:F2}, {walk.Z:F2}) heading to {target}");
        }

        // Walk alongside the GT from whichever door the live model can use.
        var door = new Vector2(walk.X, walk.Z);
        float yawRadians = parkedYaw * PI / 180;
        WalkTo(door + 1.8f * new Vector2(Sin(yawRadians), Cos(yawRadians)));
        if (walk.Distance < 1.6f || walk.TryEnter())
            throw new Exception($"South court at {hz} Hz: GT can still be entered from away from its door");
        WalkTo(door);
        float distance = walk.Distance;
        if (!walk.TryEnter() || walk.Active || new Vector2(car.X, car.Z) != parked || car.Yaw != parkedYaw)
            throw new Exception($"South court at {hz} Hz: failed to return to the same GT at {parked}");
        return distance;
    }

    // The largest separating-axis gap is a lower bound on the clearance
    // between the oriented collision boxes, including their corners.
    static float Gap(Vector2 centre, Vector2 forward, DriveObstacle obstacle)
    {
        var right = new Vector2(forward.Y, -forward.X);
        var obstacleForward = new Vector2(obstacle.S, obstacle.C);
        var obstacleRight = new Vector2(obstacle.C, -obstacle.S);
        Vector2 delta = new Vector2(obstacle.X, obstacle.Z) - centre;
        float Along(Vector2 axis) => Abs(Dot(delta, axis))
            - DriveModel.HalfWidth * Abs(Dot(right, axis)) - DriveModel.HalfLength * Abs(Dot(forward, axis))
            - obstacle.HalfWidth * Abs(Dot(obstacleRight, axis)) - obstacle.HalfLength * Abs(Dot(obstacleForward, axis));
        return Max(Max(Along(right), Along(forward)), Max(Along(obstacleRight), Along(obstacleForward)));
    }
}
