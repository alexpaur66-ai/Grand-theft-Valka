using System;
using System.IO;
using System.Numerics;
using PragueDrive;
using PragueDrive.Signals;

static partial class SignalCycles
{
    static void CheckWalkPriority()
    {
        // Calls near a phase boundary must respect the promised next green.
        var plan = AndelJunction.Plan();
        int south = plan.Index("WalkSouth");
        int[] seen = new int[plan.Stages.Length];
        bool safe = true;
        double longest = 0;
        for (int sample = 0; sample < 241; ++sample)
        {
            var c = new SignalController(plan);
            c.Start(sample % plan.Stages.Length);
            c.Step(.31f * sample);
            bool already = c.MayStart(south);
            double when = c.Clock;
            c.RequestWalk(south);
            if (already) safe &= !c.Requested(south);
            while (!c.MayStart(south) && c.Clock < when + 95) c.Step(.05f);
            longest = Math.Max(longest, c.Clock - when);
            safe &= c.MayStart(south) && !c.Requested(south);
        }
        Check(safe && longest < 60, "Button calls at 241 clock offsets",
              $"longest wait {longest:F2} s without obstructions");

        // Even when hammering a button, every lane still has a turn.
        var test = new SignalController(plan);
        test.Start();
        int previous = -1;
        for (int frame = 0; frame < 36000; ++frame)
        {
            test.RequestWalk(south);
            test.Request(plan.Index("PlzenskaEastbound"));
            test.Request(plan.Index("RadlickaNorthbound"));
            test.Step(.05f);
            if (test.Phase == CyclePhase.Green && test.Stage != previous)
            {
                previous = test.Stage;
                seen[previous]++;
            }
            for (int g = 0; g < plan.Groups.Length; ++g)
            for (int h = 0; h < g; ++h)
                if (plan.Conflict[g, h]) safe &= !test.Live(g) || !test.Live(h);
        }
        Check(safe && Array.TrueForAll(seen, count => count >= 4),
              "Repeated calls preserve every lane, all clearance and no conflicting greens",
              "green stages " + string.Join("/", seen));
    }

    static void PlayerChecks()
    {
        var ground = new DistrictGround(File.ReadAllBytes(Data("Ground.bytes")));
        CheckWalkPriority();
        var main = new Street();
        var input = new PlayerJunction(main.C, main.Box);
        int south = main.Plan.Index("WalkSouth");
        Check(ground.Sample(input.Pin.X, input.Pin.Y).Kind == DriveSurfaceKind.Sidewalk &&
              input.AtButton(input.Pin.X, input.Pin.Y) && !input.Press(-204, -39) && !input.Press(0, 0),
              "Map pin on the pavement, no requests from the road or the car park");

        foreach (var rate in new[] { 20, 60, 144 })
        foreach (var stripe in AndelJunction.Crossings)
        foreach (bool reverse in new[] { false, true })
        {
            var street = new Street();
            var player = new PlayerJunction(street.C, street.Box);
            int group = street.Plan.Index(stripe.Id);
            float[] line = stripe.Points;
            var start = new Vector2(line[0], line[1]);
            var end = new Vector2(line[^2], line[^1]);
            if (reverse) (start, end) = (end, start);
            var heading = Vector2.Normalize(end - start);
            float yaw = MathF.Atan2(heading.X, heading.Y) * 180 / MathF.PI;

            var person = new WalkModel(ground, street.Vehicles.Boxes);
            var waiting = start - .67f * heading;
            if (group == south) waiting = reverse ? start - heading + new Vector2(0, .78f) : player.Pin;
            person.Arrive(street.Car, waiting, yaw);
            player.WalkAt(person.X, person.Z);
            bool ok = street.Box.GroupIn(2) == -1;
            if (group == south)
            {
                ok &= player.FootHint(person.X, person.Z) == PlayerJunction.Call;
                ok &= player.Press(person.X, person.Z) && player.Press(person.X, person.Z) &&
                      street.C.Requested(group) && player.FootHint(person.X, person.Z) == PlayerJunction.Waiting;
                street.C.Paused = true;
                street.C.Step(8);
                ok &= street.C.Clock == 0 && street.C.Requested(group);
                street.C.Paused = false;
            }
            else ok &= !player.Press(person.X, person.Z);

            float dt = 1f / rate;
            while (!street.C.MayStart(group) && street.C.Clock < 145)
                street.Tick(dt, person.Body);
            double began = street.C.Clock;
            ok &= street.C.MayStart(group);
            if (group == south) ok &= began < 32;
            if (group == south)
            {
                ok &= player.Press(person.X, person.Z) && !street.C.Requested(group) &&
                      player.FootHint(person.X, person.Z) == PlayerJunction.Walk;
            }

            int occupied = 0;
            bool pausedOnRoad = false;
            float beyond = 0;
            for (int step = 0; step < rate * 30; ++step)
            {
                player.WalkAt(person.X, person.Z);
                if (street.Box.GroupIn(2) == group)
                {
                    ++occupied;
                    // A very slow pedestrian is still on the stripes after
                    // the green and clearance timers have both expired.
                    if (!pausedOnRoad && group == south && person.Distance > 5 && reverse)
                    {
                        for (int i = 0; i < 28 * rate; ++i)
                        {
                            street.Tick(dt, person.Body);
                            for (int other = 0; other < street.Plan.Groups.Length; ++other)
                                if (street.Plan.Conflict[group, other]) ok &= !street.C.Live(other);
                        }
                        pausedOnRoad = true;

                        ok &= street.C.ClearanceWaits > 0;
                    }
                }
                street.Tick(dt, person.Body);
                person.Step(dt, 1, 0, false, 0, 0);
                beyond = Vector2.Dot(new Vector2(person.X, person.Z) - end, heading);
                if (beyond >= (group == south ? 1.21f : .55f)) break;
            }
            player.WalkAt(person.X, person.Z);
            ok &= occupied > 0 && beyond >= .55f && street.Box.GroupIn(2) == -1;
            if (group == south) ok &= person.Surface == DriveSurfaceKind.Sidewalk;
            street.Run(8, person.Body);

            ok &= street.Violations == 0 && street.C.Phase != CyclePhase.AllRed;
            Check(ok, $"{rate} Hz {stripe.Id} from {(reverse ? "far" : "near")} pavement",
                  $"green at {began:F2} s, crossed {person.Distance:F2} m, finish {beyond:F2} m, " +
                  $"surface {person.Surface} slot {street.Box.GroupIn(2)}, {street.C.ClearanceWaits} holds, {street.Violations} violations");
        }

        // A driver can approach, pull back, enter, and turn to leave through
        // another arm without the detector ever applying a control input.
        for (int i = 0; i < AndelJunction.Heads.Length; ++i)
        {
            var head = AndelJunction.Heads[i];
            float a = head.TravelDeg * MathF.PI / 180;
            void Drive(float from, float yaw) => input.DriveAt(head.X - MathF.Sin(a) * from,
                                                               head.Z - MathF.Cos(a) * from, yaw);
            Drive(20, head.TravelDeg + 180);
            bool ok = !main.Box.Detected(i) && input.DriverHint == null;
            Drive(17, head.TravelDeg);
            ok &= main.Box.Detected(i) && input.DriverHint != null && main.Box.GroupIn(2) == -1;
            Drive(50, head.TravelDeg);
            ok &= !main.Box.Detected(i) && input.DriverHint == null;
            Drive(5, head.TravelDeg);
            Drive(1.4f, head.TravelDeg);
            ok &= main.Box.GroupIn(2) == i && input.DriverHint == null;
            input.DriveAt(-206, -22, head.TravelDeg + 60);
            ok &= main.Box.GroupIn(2) == i;
            input.DriveAt(-206, -47, 180);
            ok &= main.Box.GroupIn(2) == -1;
            input.Reset();
            Check(ok, head.Id + " detector, withdrawal, turn and exit");
        }

        input.Press(input.Pin.X, input.Pin.Y);
        main.C.Reset();
        main.Box.Clear();
        input.Reset();
        Check(!main.C.Requested(south) && main.Box.Count == 0 && input.DriverHint == null,
              "Travel and recovery clear the player request and detector");

        void Sample()
        {
            input.DriveAt(-157.5f, -13.68f, 270);
            input.DriveAt(-184.3f, -13.48f, 270);
            input.WalkAt(-204.2f, -39.22f);
            input.FootHint(-204.2f, -39.22f);
            input.FootHint(input.Pin.X, input.Pin.Y);
        }
        for (int i = 0; i < 100; ++i) Sample();
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 10_000; ++i) Sample();
        Check(GC.GetAllocatedBytesForCurrentThread() == before, "No allocations in 10,000 player updates");
    }
}
