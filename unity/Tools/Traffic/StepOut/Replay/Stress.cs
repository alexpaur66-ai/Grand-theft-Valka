using System;
using PragueDrive;
using static System.MathF;

static partial class Program
{
    static bool Same(in DriveObstacle a, in DriveObstacle b) =>
        a.X == b.X && a.Z == b.Z && a.S == b.S && a.C == b.C
        && a.HalfWidth == b.HalfWidth && a.HalfLength == b.HalfLength;

    static bool Same(DriveObstacle[] a, DriveObstacle[] b)
    {
        for (int i = 0; i < a.Length; i++) if (!Same(in a[i], in b[i])) return false;
        return true;
    }

    static int VehicleOverlaps(LaneCar fleet)
    {
        int overlaps = 0;
        for (int i = 0; i < fleet.LaneBoxes.Length; i++)
        {
            for (int j = i + 1; j < fleet.LaneBoxes.Length; j++)
                if (DriveObstacle.Overlap(fleet.LaneBoxes[i], fleet.LaneBoxes[j], 0)) overlaps++;
            foreach (var box in fleet.OutboundBoxes)
                if (DriveObstacle.Overlap(fleet.LaneBoxes[i], box, 0)) overlaps++;
            foreach (var box in fleet.ReturnBoxes)
                if (DriveObstacle.Overlap(fleet.LaneBoxes[i], box, 0)) overlaps++;
        }
        foreach (var a in fleet.OutboundBoxes)
        foreach (var b in fleet.ReturnBoxes)
            if (DriveObstacle.Overlap(in a, in b, 0)) overlaps++;
        return overlaps;
    }

    static void FleetWithoutWalker()
    {
        var before = new LaneCar(false, "@Radlická");
        var after = new LaneCar(true, "@Radlická");
        const float dt = 1f / 120;
        bool identical = true;
        int overlaps = 0;
        for (int frame = 0; frame < 120 * 600; frame++)
        {
            before.Tick(dt, default);
            after.Tick(dt, default);
            identical &= Same(before.LaneBoxes, after.LaneBoxes) && Same(before.OutboundBoxes, after.OutboundBoxes)
                && Same(before.ReturnBoxes, after.ReturnBoxes) && before.OutboundSpeed == after.OutboundSpeed
                && before.ReturnSpeed == after.ReturnSpeed;
            for (int i = 0; i < after.LaneBoxes.Length; i++)
                identical &= before.LaneSpeed(i) == after.LaneSpeed(i) && before.LaneTravel(i) == after.LaneTravel(i)
                    && before.LaneBraking(i) == after.LaneBraking(i);
            overlaps += VehicleOverlaps(after);
        }
        Check(identical, "600 s without a walker: every tick matches queue-only speed, travel, braking and both tram poses");
        Check(overlaps == 0, $"600 s without a walker: no vehicle overlaps ({overlaps})");
    }

    static void FleetWithWalker()
    {
        var fleet = new LaneCar(true, "@Radlická");
        const float dt = 1f / 120;
        for (int frame = 0; frame < 120 * 120; frame++)
        {
            fleet.Tick(dt, default);
            if (fleet.Onstage && fleet.Speed >= 8) break;
        }
        Check(fleet.Onstage && fleet.Speed >= 8, "Active fleet approach reached a moving witness");
        var point = fleet.Ahead(24);
        int overlaps = 0, yielded = 0;
        float lastSpeed = fleet.Speed;
        for (int frame = 0; frame < 120 * 600; frame++)
        {
            float t = (frame % (120 * 21)) * dt;
            float side = Offset(Script.Literal, t, .9f, out bool active);
            var walker = active ? new DriveObstacle(point.x + point.c*side, point.z - point.s*side,
                                                    WalkHalf, WalkHalf, 0) : default;
            fleet.Tick(dt, walker);
            overlaps += VehicleOverlaps(fleet);
            if (active && fleet.Onstage && lastSpeed >= .05f && fleet.Speed < .05f) yielded++;
            lastSpeed = fleet.Speed;
        }
        Check(overlaps == 0 && yielded > 0,
              $"600 s with repeated crossings: {overlaps} vehicle overlaps, {yielded} observed target stops");
    }

    static void BenignWalker(string name, Func<IVehicle> make, float side, float alongSpeed, float awaySpeed)
    {
        var v = make();
        var twin = make();
        const float dt = 1f / 120;
        for (int frame = 0; frame < 120 * 400; frame++)
        {
            v.Tick(dt, default);
            twin.Tick(dt, default);
            if (v.Onstage && v.Speed >= 5) break;
        }
        Check(v.Onstage && v.Speed >= 5, $"{name}: reached moving approach");
        var point = v.Ahead(18);
        float clearance = float.PositiveInfinity, maxLoss = 0;
        float minSpeed = float.PositiveInfinity;
        int differences = 0, contacts = 0;
        for (int frame = 0; frame < 120 * 5; frame++)
        {
            float t = frame * dt;
            float lateral = side + awaySpeed * Min(t, .5f);
            var walker = new DriveObstacle(point.x + point.c*lateral + point.s*t*alongSpeed,
                point.z - point.s*lateral + point.c*t*alongSpeed, WalkHalf, WalkHalf, 0);
            float station = v.Station;
            v.Tick(dt, walker);
            twin.Tick(dt, default);
            float gap = v.Clear(in walker);
            if (v.Station != station && gap == 0) contacts++;
            if (gap < clearance) { clearance = gap; minSpeed = v.Speed; }
            maxLoss = Max(maxLoss, twin.Speed - v.Speed);
            if (v.Speed != twin.Speed || v.Station != twin.Station || v.Pose != twin.Pose) differences++;
        }
        Console.WriteLine($"{name}: pass at {F(minSpeed)} m/s, gap {F(clearance, "0.000")} m, max speed loss {F(maxLoss, "0.000")} m/s, differing ticks {differences}");
        Check(clearance > .5f && clearance < 3.5f && minSpeed > 2 && contacts == 0,
              $"{name}: an active walker was actually passed safely");
        Check(differences == 0, $"{name}: parallel, retreating or standing clear leaves the vehicle unchanged");
        Table.Add(string.Join(",", "benign", name, "", "", "", "", "", F(clearance, "0.000"), "", "", "", "", "", "", "", "", "", contacts));
    }

    static void MeasuredCrossing(string name, Func<IVehicle> before, Func<IVehicle> after, float half,
                                 float distance, Script script, float rate, float minSpeed, bool emergency = false)
    {
        var b = Run(before, half, distance, script, rate, minSpeed, mapped: true);
        var a = Run(after, half, distance, script, rate, minSpeed, mapped: true);
        Console.WriteLine($"{name} at {rate} Hz, v0 {F(a.V0)} m/s, moving gap {F(b.MinMoving, "0.000")} / {F(a.MinMoving, "0.000")} m, instant stops {b.Freezes} / {a.Freezes}, standing overlap ticks {b.StandingOverlap} / {a.StandingOverlap}, restart {F(a.RestartDelay)} s");
        Check(a.Ok && b.Ok && a.Contacts == 0 && a.Warps == 0, $"{name}: reached actual path, no contact during motion or move out of view");
        if (!emergency)
        {
            Check(a.MinMoving >= .45f && a.MinMoving >= b.MinMoving - .1f, $"{name}: moving clearance retained or increased");
            Check(a.Freezes == 0 && a.RestartDelay >= 0 && a.RestartDelay < 1.35f,
                  $"{name}: no freeze and moves again after the walker clears");
        }
        else
        {
            Check(a.Freezes <= b.Freezes, $"{name}: final contact guard remains available for a late appearance");
        }
        Table.Add(string.Join(",", "mapped", name, script, F(distance), F(a.V0), emergency ? "late" : "predictable",
            F(b.MinMoving, "0.000"), F(a.MinMoving, "0.000"), b.Freezes, a.Freezes, F(b.PeakDecel), F(a.PeakDecel),
            F(b.RestartDelay), F(a.RestartDelay), F(b.Lost), F(a.Lost), b.Contacts, a.Contacts));
    }

    // Repeat the six #261 spawn stations, bearings and 120 Hz walker
    // positions. This distinguishes the original near-miss from the flat
    // starting-heading scripts in the StepOut study.
    static (float gap, int guards, int contacts, int standing) QueueWitness(string lane, bool after)
    {
        const float dt = 1f / 120;
        var path = Paths[lane];
        float gap = float.PositiveInfinity;
        int guards = 0, contacts = 0, standing = 0;
        for (int seed = 0; seed < 18; seed += 3)
        {
            var car = new LaneCar(after, lane);
            for (int f = 0; f < 120 * 120; f++)
            {
                car.Tick(dt, default);
                if (car.Onstage && car.Station > 3 && car.Station + 60 < path.Length && car.Speed > 2) break;
            }
            float station = car.Station + 18 + seed;
            int i = Math.Clamp((int)station, 1, path.Length - 2);
            float u = station - i;
            float x = path[i].x + u*(path[i+1].x - path[i].x);
            float z = path[i].z + u*(path[i+1].z - path[i].z);
            float yaw = Atan2(path[i+1].x - path[i-1].x, path[i+1].z - path[i-1].z) * 180 / PI;
            float rad = yaw * PI / 180, rx = Cos(rad), rz = -Sin(rad);
            float offset = 4, elapsed = 0;
            for (int f = 0; f < 120 * 30; f++)
            {
                elapsed += dt;
                if (offset > 0 || elapsed > 3 + 4/1.4f) offset -= 1.4f*dt;
                var walker = offset > -4 ? new DriveObstacle(x + rx*offset, z + rz*offset, WalkHalf, WalkHalf, 0) : default;
                float last = car.Station, speed = car.Speed;
                car.Tick(dt, walker);
                if (walker.HalfWidth == 0) continue;
                if (speed > 1 && car.Speed < speed - 6.3f*dt) guards++;
                bool moved = car.Station > last;
                float clear = car.Clear(in walker);
                if (moved)
                {
                    gap = Min(gap, clear);
                    if (clear == 0) contacts++;
                }
                else if (clear == 0) standing++;
            }
        }
        return (gap, guards, contacts, standing);
    }

    static void Stress()
    {
        Console.WriteLine("\n# Both-service fleet, observed roadside passes and mapped crossings");
        FleetWithoutWalker();
        FleetWithWalker();
        BenignWalker("Radlická stationary", () => new LaneCar(true, "@Radlická"), 2.4f, 0, 0);
        BenignWalker("Radlická parallel", () => new LaneCar(true, "@Radlická"), 2.6f, Walk, 0);
        BenignWalker("Radlická moving away", () => new LaneCar(true, "@Radlická"), 2.1f, 0, Walk);
        BenignWalker("Return coach repositioning parallel", () => new Tram(true, true, reverse: true), 2.8f, Walk, 0);
        foreach (string lane in new[] { "@Radlická", "@Radlická north junction" })
        {
            var b = QueueWitness(lane, false);
            var a = QueueWitness(lane, true);
            Console.WriteLine($"{lane} #261 witness: moving gap {F(b.gap, "0.000")} / {F(a.gap, "0.000")} m, guard stops {b.guards} / {a.guards}, scripted standing-overlap ticks {b.standing} / {a.standing}");
            Check(b.gap < .05f && b.guards > 0, $"{lane}: reproduced the original near-miss");
            Check(a.gap >= .5f && a.guards == 0 && a.contacts == 0 && a.standing == 0,
                  $"{lane}: exact #261 script now clears without a guard stop or overlap");
            Table.Add(string.Join(",", "queue_witness", lane.TrimStart('@'), "Literal", "", "", "", F(b.gap, "0.000"),
                F(a.gap, "0.000"), b.guards, a.guards, "", "", "", "", "", "", b.contacts, a.contacts));
        }
        foreach (float rate in new[] { 30f, 60f, 120f, 144f })
        {
            MeasuredCrossing("Radlická mapped crossing", () => new LaneCar(false, "@Radlická"),
                             () => new LaneCar(true, "@Radlická"), .9f, 24, Script.Literal, rate, 2);
            MeasuredCrossing("Return coach empty repositioning", () => new Tram(false, true, reverse: true),
                             () => new Tram(true, true, reverse: true), 1.27f, 24, Script.Literal, rate, 5);
        }
        MeasuredCrossing("Outbound coach mapped crossing", () => new Tram(false, false),
                         () => new Tram(true, false), 1.27f, 30, Script.Literal, 120, 7);
        MeasuredCrossing("Radlická late pedestrian in the lane", () => new LaneCar(false, "@Radlická"),
                         () => new LaneCar(true, "@Radlická"), .9f, 7, Script.Abrupt, 120, 8, emergency: true);
    }
}
