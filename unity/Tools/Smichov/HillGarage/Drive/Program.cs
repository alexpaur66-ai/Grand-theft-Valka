// Replay the generated Pod Děvínem garage with the production drive, walk and sight models.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Text.Json;
using PragueDrive;
using static System.MathF;

static class Program
{
    static string Data(string name) => Path.Combine(AppContext.BaseDirectory, name);
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(Data("Ground.bytes")));
    static readonly JsonElement Site = JsonDocument.Parse(File.ReadAllText(Data("site.json"))).RootElement;

    static Vector2 V(JsonElement e) => new Vector2(e[0].GetSingle(), e[1].GetSingle());
    static float F(string a, string b) => Site.GetProperty(a).GetProperty(b).GetSingle();

    static readonly Vector2 Door = V(Site.GetProperty("door").GetProperty("centre"));
    static readonly Vector2 T = V(Site.GetProperty("face").GetProperty("tangent"));
    static readonly Vector2 N = V(Site.GetProperty("face").GetProperty("outward"));
    static readonly float Head = F("door", "head"), Ceiling = F("ceiling", "height");
    static readonly float ParkD = -F("house", "depth") + .09f + .45f + DriveModel.HalfLength;
    const float LeafClear = .042f;  // bay.py places the guides and handle 42 mm below the head.
    const float FullLock = .637f;
    static float Roof(DriveModel car) => car.IsCrossover ? 1.539f : 1.334f;  // Measured, rounded up.

    static Vector2 World(float u, float d) => Door + T * u + N * d;
    static (float u, float d) Local(Vector2 p) => (Vector2.Dot(p - Door, T), Vector2.Dot(p - Door, N));
    static float YawOf(Vector2 f) => Atan2(f.X, f.Y) * 180 / PI;
    static Vector2 Fwd(float yaw) => new Vector2(Sin(yaw * PI / 180), Cos(yaw * PI / 180));
    static Vector2 RightOf(float yaw) => new Vector2(Cos(yaw * PI / 180), -Sin(yaw * PI / 180));

    // Physics, walking and sight use the entire installed district unchanged.
    // Only the extra gap measurement below needs a local list of obstacles.
    static readonly DriveObstacle[] Nearby = Ground.Obstacles.Where(o =>
        Vector2.Distance(Door, new(o.X, o.Z)) < 38 + o.HalfWidth + o.HalfLength).ToArray();
    static readonly SightLine Sight = new SightLine(Ground.Obstacles, null,
        File.ReadAllText(Data("Overhangs.csv")), File.ReadAllText(Data("CameraTops.csv")));
    static readonly WalkModel Walk = new WalkModel(Ground, walkSteps: File.ReadAllText(Data("WalkSteps.csv")));

    static void Require(bool ok, string reason)
    {
        if (!ok) throw new InvalidDataException(reason);
    }

    // Lower bound on the clearance between two boxes, by bisection on the separating-axis test.
    static float Gap(in DriveObstacle a, in DriveObstacle b)
    {
        if (DriveObstacle.Overlap(a, b, 0)) return -1;
        float lo = 0, hi = 3;
        if (!DriveObstacle.Overlap(a, b, hi)) return hi;
        for (int i = 0; i < 18; ++i) { float m = (lo + hi) / 2; if (DriveObstacle.Overlap(a, b, m)) hi = m; else lo = m; }
        return lo;
    }

    sealed class Metrics
    {
        public float Gap = 9, Headroom = 9, Eye = 9, Lens = 9, Walk = 99;
        public float DoorAtExit = 60, DoorAfterStep = 60, Step, Speed, YawError;
        public int Passed;
    }

    // Rear-axle pure pursuit over a polyline sampled every 5 cm.
    sealed class Follow
    {
        readonly List<Vector2> path;
        int at;
        public Follow(List<Vector2> p) { path = p; }
        public float Remaining(Vector2 p)
        {
            float best = float.MaxValue; int bi = at;
            for (int i = at; i < Math.Min(path.Count, at + 200); ++i)
            {
                float d = Vector2.DistanceSquared(path[i], p);
                if (d < best) { best = d; bi = i; }
            }
            at = bi;
            return (path.Count - 1 - at) * .05f;
        }
        public float Steer(Vector2 rear, DriveModel car, float look, bool reverse)
        {
            float yaw = car.Yaw;
            int target = Math.Min(path.Count - 1, at + (int)(look / .05f));
            Vector2 v = path[target] - rear;
            if (v.LengthSquared() < 1e-6f) return 0;
            var f = reverse ? -Fwd(yaw) : Fwd(yaw);
            float alpha = Atan2(Vector2.Dot(v, RightOf(yaw)), Vector2.Dot(v, f));
            float angle = Atan(4 * car.HalfWheelbase * Sin(alpha) / Max(look, .5f));
            float input = Math.Clamp(angle / FullLock, -1, 1);
            return input;   // backing with the wheel turned right takes the rear to the right
        }
    }

    static void Line(List<Vector2> p, Vector2 a, Vector2 b)
    {
        int n = Math.Max(1, (int)(Vector2.Distance(a, b) / .05f));
        for (int i = p.Count > 0 ? 1 : 0; i <= n; ++i) p.Add(Vector2.Lerp(a, b, i / (float)n));
    }

    static void Arc(List<Vector2> p, Vector2 centre, Vector2 to)
    {
        var from = p[^1];
        float r = Vector2.Distance(centre, from);
        float a0 = Atan2(from.Y - centre.Y, from.X - centre.X), a1 = Atan2(to.Y - centre.Y, to.X - centre.X);
        float da = a1 - a0;
        while (da > PI) da -= 2 * PI;
        while (da < -PI) da += 2 * PI;
        int n = Math.Max(2, (int)(Abs(da) * r / .05f));
        for (int i = 1; i <= n; ++i) { float a = a0 + da * i / n; p.Add(centre + r * new Vector2(Cos(a), Sin(a))); }
    }

    sealed class Sim
    {
        public readonly DriveModel Car = new DriveModel();
        readonly Metrics m;
        readonly bool keys;
        readonly float dt;
        float pulse, held, key, gas, stop, time, gap;
        public Vector2 Pos => new(Car.X, Car.Z);
        public Vector2 Rear => Pos - Fwd(Car.Yaw) * Car.HalfWheelbase;

        public Sim(bool crossover, bool keyboard, int hz, bool wet, Metrics metrics)
        {
            dt = 1f / hz;
            keys = keyboard;
            m = metrics;
            if (crossover) Require(Car.TrySwitchVehicle(), "Could not select crossover");
            Car.SetEnvironment(Ground.Sample);
            Car.SetObstacles(Ground.Obstacles);
            Car.Wetness = wet ? 1 : 0;
        }

        public void Start(Vector2 rear, Vector2 heading, int hz)
        {
            var centre = rear + heading * Car.HalfWheelbase;
            Car.Reset(centre.X, centre.Y, YawOf(heading));
            for (int i = 0; i < hz; ++i) Frame(0, 0, 0, true);
        }

        void Frame(float throttle, float brake, float steer, bool hand)
        {
            // Keyboard inputs are literal W/S, A/D and Space. Hold each
            // decision for at least 100 ms, except an immediate handbrake.
            // Carry a small requested turn until it earns a full key press.
            if (keys)
            {
                if (hand) held = pulse = 0;
                if (held <= 0)
                {
                    gas = throttle;
                    stop = brake;
                    pulse += steer;
                    key = Abs(pulse) >= .5f ? Sign(pulse) : 0;
                    pulse -= key;
                    held = .10f - .0001f;
                }
                held -= dt;
                throttle = gas;
                brake = stop;
                steer = key;
            }
            Car.Step(dt, throttle, brake, steer, hand, true);
            time += dt;
            Require(!Car.TouchedObstacle && !Car.RestoredSafePose && Car.Impact == 0, "Body contact");
            Require(Vector2.Distance(Pos, Door) < 32, "Left the garage test area");
            m.Speed = Max(m.Speed, Car.Kph);
            var box = new DriveObstacle(Car.X, Car.Z, DriveModel.HalfWidth, DriveModel.HalfLength, Car.Yaw);
            // Mirrors are outside the common driving box. The Vltava
            // door vertices beyond |x|=.91 span z=.558..724 and y=.841..962.
            // Include lean about the .508 m pivot before checking both sides.
            float roll = Car.Roll * PI / 180, pitch = Car.Pitch * PI / 180;
            var centre = Pos - RightOf(Car.Yaw) * (.394f * Sin(roll)) + Fwd(Car.Yaw) *
                (.641f * Cos(pitch) + .394f * Cos(roll) * Sin(pitch));
            var mirrors = new DriveObstacle(centre.X, centre.Y,
                1.034f * Cos(roll) + .061f * Abs(Sin(roll)),
                .084f * Cos(pitch) + (.061f + 1.034f * Abs(Sin(roll))) * Abs(Sin(pitch)), Car.Yaw);
            gap = 3;
            foreach (var other in Nearby)
            {
                gap = Min(gap, Gap(box, other));
                if (!Car.IsCrossover && DriveObstacle.Overlap(mirrors, other, 0))
                    throw new InvalidDataException($"GT mirror at {Local(centre)} near {Local(new(other.X, other.Z))}");
            }
            m.Gap = Min(m.Gap, gap);
            Require(gap > .07f, "Less than 7 cm clearance");
            CheckRoof(Car, m);
        }

        void Stop()
        {
            for (int i = 0; i < 4 / dt && Car.Kph > .05f; ++i)
                Frame(Car.Reversing ? 1 : 0, Car.Reversing ? 0 : 1, 0, true);
            for (int i = 0; i < .5f / dt; ++i) Frame(0, 0, 0, true);
            Require(Car.BodySpeed <= WalkModel.MaxExitSpeed, "Car still rolling");
        }

        void Engage(bool reverse)
        {
            // Holding S engages reverse from rest. W returns to first.
            for (int i = 0; i < 3 / dt && Car.Reversing != reverse; ++i)
                Frame(reverse ? 0 : 1, reverse ? 1 : 0, 0, false);
            Require(Car.Reversing == reverse, "Could not engage gear");
        }

        void Roll(bool reverse, float target, float turn)
        {
            float slow = Car.Kph < target ? 1 : 0, fast = Car.Kph > target + 1.2f ? 1 : 0;
            Frame(reverse ? fast : slow, reverse ? slow : fast, turn, false);
        }

        public void Drive(List<Vector2> path, bool reverse, float kph, float look)
        {
            var f = new Follow(path);
            Engage(reverse);
            float start = time;
            while (time - start < 30)
            {
                float left = f.Remaining(Rear);
                if (left < .06f) { Stop(); return; }
                Roll(reverse, Min(kph, 1.5f + left * 3), f.Steer(Rear, Car, look, reverse));
            }
            throw new InvalidDataException("Did not reach end of path");
        }

        // Turn on full lock. Reverse on opposite lock before reaching a wall.
        public void Turn(bool reverse, float steer, float travel, Func<bool> aligned)
        {
            Engage(reverse);
            var from = Pos;
            float start = time, limit = Min(.3f, gap - .03f);
            while (time - start < 10)
            {
                float moved = Vector2.Distance(from, Pos);
                if (moved > travel || aligned() || (moved > .05f && gap < limit)) break;
                Roll(reverse, 3, steer);
            }
            Require(time - start < 10, "Turn stalled");
            Stop();
        }
    }

    static void CheckRoof(DriveModel car, Metrics m)
    {
        // Use the common enclosing box at any yaw, with the entire roof
        // raised to its highest tilted corner. Include the lowest hardware.
        if (Local(new(car.X, car.Z)).d > 2.5f) return;
        float roof = car.BodyHeight + Roof(car) + Abs(Sin(car.Pitch * PI / 180)) * DriveModel.HalfLength
            + Abs(Sin(car.Roll * PI / 180)) * DriveModel.HalfWidth;
        m.Headroom = Min(m.Headroom, Head - LeafClear - roof);
        Require(m.Headroom > .50f, "Roof near the raised door");
    }

    static float Error(float yaw, float goal) => Abs(((yaw - goal) % 360 + 540) % 360 - 180);

    // Local +u is downhill, +d is out of the bay. Position the rear axle
    // 36 cm off centre so the opposite side has room for a real landing.
    static void Visit(bool crossover, bool keys, int hz, bool wet, bool backIn,
                      float approach, float depart, bool passenger, Metrics metrics)
    {
        var sim = new Sim(crossover, keys, hz, wet, metrics);
        var car = sim.Car;
        float yawPark = YawOf(backIn ? N : -N);
        float uIn = Sign(Vector2.Dot(RightOf(yawPark), T)) * (passenger ? -.36f : .36f);
        float rearStop = ParkD + (backIn ? -car.HalfWheelbase : car.HalfWheelbase);
        var heading = T * approach;
        var entry = new List<Vector2>();
        if (!backIn)
        {
            // Stop just short of the door, point the nose in, then straighten
            // by backing towards the opposite frontage. One sweep won't fit.
            float uTurn = -approach * (approach > 0 ? 2.1f : 2);
            Line(entry, World(uTurn - approach * 24, 4.9f), World(uTurn, 4.9f));
            sim.Start(entry[0], heading, hz);
            sim.Drive(entry, false, 6, 2.2f);
            float turn = Sign(Vector2.Dot(RightOf(car.Yaw), -N));
            sim.Turn(false, turn, 7, () => Error(car.Yaw, yawPark) < 30);
            sim.Turn(true, -turn, 3.8f, () => Error(car.Yaw, yawPark) < 1);
            var straight = new List<Vector2>();
            // Clear the gate with the GT mirrors before easing over the
            // final nine centimetres to give the walker room.
            Line(straight, sim.Rear, World(uIn * .75f, -.35f));
            Line(straight, World(uIn * .75f, -.35f), World(uIn, -.9f));
            Line(straight, World(uIn, -.9f), World(uIn, rearStop));
            sim.Drive(straight, false, 4, 1.8f);
        }
        else
        {
            // Pass the door first. Reverse around a 4.05 m arc. Ease over
            // to the final offset only after the rear clears both piers.
            const float lane = 4.15f, radius = 4.05f;
            float gate = uIn * .4f, uTurn = gate + approach * radius;
            Line(entry, World(uTurn - approach * 24, lane), World(uTurn + approach, lane));
            sim.Start(entry[0], heading, hz);
            sim.Drive(entry, false, 6, 2.2f);
            var back = new List<Vector2> { sim.Rear };
            Line(back, sim.Rear, World(uTurn, lane));
            Arc(back, World(uTurn, lane - radius), World(gate, lane - radius));
            Line(back, World(gate, lane - radius), World(uIn, -2.65f));
            Line(back, World(uIn, -2.65f), World(uIn, rearStop));
            sim.Drive(back, true, 4, 1.5f);
        }

        var (u, d) = Local(sim.Pos);
        metrics.YawError = Max(metrics.YawError, Error(car.Yaw, yawPark));
        Require(Abs(d - ParkD) < .15f && Abs(u - uIn) < .10f && metrics.YawError < 3,
                $"Parked off target at {u:F3}, {d:F3}, heading {car.Yaw:F1}°");

        // Walk out and back with each parked car, then leave in the original.
        for (int visit = 0; visit < 2; visit++)
        {
            // Verify both models, but keep reported minima per driven car.
            var parked = visit == 0 ? metrics : new Metrics();
            CheckRoof(car, parked);
            Camera(car, backIn, parked);
            OnFoot(car, hz, passenger, parked);
            bool was = car.IsCrossover;
            float x = car.X, z = car.Z, yaw = car.Yaw;
            Require(car.TrySwitchVehicle() && car.IsCrossover != was && car.X == x && car.Z == z &&
                    car.Yaw == yaw && car.Wetness == (wet ? 1 : 0) && car.BodySpeed == 0 && car.Gear == 1 &&
                    car.SurfaceWeight(DriveSurfaceKind.Asphalt) == 1, "Parked switch changed pose or contact");
        }

        // Centre on the gate when leaving. Use a shunt if the opposite wall
        // prevents a full turn. Finish by travelling another 17 m along the road.
        var exit = new List<Vector2>();
        Line(exit, sim.Rear, World(0, backIn ? 1.5f : 3.7f));
        sim.Drive(exit, !backIn, 4, 1.6f);
        float goal = YawOf(T * depart);
        bool Aligned() => Error(car.Yaw, goal) < 6;
        float first = Sign(Vector2.Dot(RightOf(car.Yaw), T * depart)) * (backIn ? 1 : -1);
        for (int shuffle = 0; shuffle < 4 && !Aligned(); ++shuffle)
        {
            sim.Turn(!backIn, first, 8, Aligned);
            if (!Aligned()) sim.Turn(backIn, -first, backIn ? 2.5f : 5.5f, Aligned);
        }
        Require(Aligned(), "Did not turn onto lane");
        var away = new List<Vector2>();
        float ru = Local(sim.Rear).u;
        Line(away, sim.Rear, World(ru + depart * 5, 3.7f));
        Line(away, away[^1], World(ru + depart * 17, 3.7f));
        sim.Drive(away, false, 6, 2.2f);
        Require(Error(car.Yaw, goal) < 5 && Local(sim.Pos).u * depart > 13, "Did not leave garage");
        metrics.Passed++;
    }

    static void OnFoot(DriveModel car, int hz, bool passenger, Metrics m)
    {
        Require(Walk.TryExit(car), "No safe landing");
        Require(Walk.TryGetGtDoor(out bool right, out float opening, out _) && right == passenger,
                "Wrong door on exit");
        m.DoorAtExit = Min(m.DoorAtExit, 60 * opening);
        float dt = 1f / hz;
        Vector2 Feet() => new(Walk.X, Walk.Z);
        void Stride(float u, float d)
        {
            var end = World(u, d);
            float yaw = YawOf(end - Feet());
            for (int i = 0; i < 5 * hz; ++i)
            {
                bool moving = Vector2.Dot(end - Feet(), Fwd(yaw)) > .074f;
                if (!moving && Walk.Speed == 0) break;
                float previous = Walk.GroundY;
                Walk.Step(dt, moving ? 1 : 0, 0, false, yaw - Walk.Yaw, 0);
                m.Step = Max(m.Step, Abs(Walk.GroundY - previous));
                m.Eye = Min(m.Eye, Head - LeafClear - Walk.EyeY);
                Require(Walk.Surface == DriveSurfaceKind.Asphalt, "Foot left hard surface");
            }
            Require(Vector2.Distance(Feet(), end) < .055f, $"Could not walk to {u:F2}, {d:F2}");
        }

        // Step forward along the parked car to give the hinge room. Walk
        // around its end, through the gate onto the street, then return.
        var start = Local(Feet());
        float side = 1.24f * Sign(start.u);
        Stride(side, start.d + .96f * Sign(Vector2.Dot(Fwd(car.Yaw), N)));
        Require(Walk.TryGetGtDoor(out right, out opening, out _) && right == passenger, "Lost door");
        m.DoorAfterStep = Min(m.DoorAfterStep, 60 * opening);
        Stride(side, -.77f);
        Stride(0, -.77f);
        Stride(0, 1.45f);
        Stride(0, -.77f);
        Stride(side, -.77f);
        Stride(side, start.d);
        m.Walk = Min(m.Walk, Walk.Distance);
        Require(m.DoorAtExit > 0 && m.DoorAfterStep >= 24 && m.Step < .01f && m.Eye > .5f &&
                m.Walk > 10 && Walk.TryEnter(), "Door, ground or seat transition blocked");
    }

    // Settled chase view in DriveCamera.Follow, no drag or zoom. Use the
    // actual PG01 obstacles, camera tops, overhangs and terrain for clipping.
    static void Camera(DriveModel car, bool backedIn, Metrics m)
    {
        const float distance = 6.05f;
        float lift = 2.45f + (car.IsCrossover ? .22f : 0);
        Vector2 p = new(car.X, car.Z), arm = -Fwd(car.Yaw) * distance;
        Vector2 end = p + arm;
        float grade = Sin(car.Pitch * PI / 180);
        float target = car.BodyHeight + .9f;
        float extension = Sight.CameraFraction(p.X, target, p.Y, end.X, car.BodyHeight + lift + grade * distance, end.Y);
        Vector2 lens = p + extension * arm;
        float t = Math.Clamp((extension - .16f) / (.77f - .16f), 0, 1);
        float tight = 1 - t * t * (3 - 2 * t);
        float up = lift + grade * distance * extension;
        float y = Max(car.BodyHeight + up + tight * 1.8f, Ground.Sample(lens.X, lens.Y).Height + 1.15f);
        y = Max(y, car.BodyHeight + tight * 3.5f);
        y = Sight.CameraY(p.X, target, p.Y, lens.X, y, lens.Y);
        var (u, d) = Local(lens);
        float roof = car.BodyHeight + Roof(car);
        Require(y > roof && extension * distance > 1.9f, "Lens too close to roof");
        if (backedIn)
        {
            var row = Site.GetProperty("overhang");
            var centre = Local(V(row));
            Require(d < -2.55f && Abs(d - centre.d) < row[3].GetSingle() &&
                    Abs(u - centre.u) < row[2].GetSingle(), "Lens outside garage");
            m.Lens = Min(m.Lens, Ceiling - y);
        }
        else
        {
            // The ray from a lens on the street to roof centre must clear
            // both the visible jambs and the front lip of the raised leaf.
            float fraction = d / (d - Local(p).d);
            float jamb = u + (Local(p).u - u) * fraction;
            Require(d > 0 && Abs(jamb) < F("door", "half_width") - .09f, "Jamb occlusion");
            m.Lens = Min(m.Lens, Head - LeafClear - (y + (roof - y) * fraction));
        }
        Require(m.Lens > .08f, "Camera or sight line hits the roof");
    }

    // Reproduce the apparent crawl on the far kerb. Retain the PG01 surface
    // in both cases. Only the control run removes the opposite frontage.
    static void FarKerb()
    {
        foreach (bool walls in new[] { true, false })
        {
            var car = new DriveModel();
            car.SetEnvironment(Ground.Sample);
            if (walls) car.SetObstacles(Ground.Obstacles);
            var start = World(-.3f, 3);
            car.Reset(start.X, start.Y, YawOf(N));
            int contact = 0, crossing = 0;
            float peak = 0;
            for (int i = 1; i <= 30 * 240; i++)
            {
                car.Step(1 / 240f, 1, 0, 0, false, true);
                if (contact == 0 && car.TouchedObstacle) contact = i;
                if (i >= 25 * 240) peak = Max(peak, car.Kph);
                if (car.SurfaceWeight(DriveSurfaceKind.Asphalt) < 1) { crossing = i; break; }
            }
            if (walls)
            {
                Require(contact > 0 && crossing == 0, "Far-wall contact did not precede kerb");
                Console.WriteLine($"Far wall at {contact / 240f:F2} s. All tyres on asphalt for 30 s. Last 5 s peak {peak:F3} km/h.");
            }
            else
            {
                Require(crossing > 0 && crossing < 2 * 240, "Kerb-only control failed");
                Console.WriteLine($"Same ground, boxes disabled. First tyre over kerb at {crossing / 240f:F2} s.");
            }
        }
    }

    static int Main(string[] args)
    {
        bool quick = args.Contains("--quick");
        FarKerb();
        int count = 0;
        foreach (bool crossover in new[] { false, true })
        foreach (bool keyboard in new[] { true, false })
        foreach (bool backIn in new[] { false, true })
        {
            var m = new Metrics();
            string name = $"{(crossover ? "Crossover" : "GT")} {(keyboard ? "keys" : "pad")} {(backIn ? "reverse" : "nose")} in";
            foreach (float approach in new[] { 1, -1 })
            foreach (float depart in new[] { -1, 1 })
            foreach (bool passenger in new[] { false, true })
            foreach (int hz in quick ? new[] { 60 } : new[] { 30, 60, 144 })
            foreach (bool wet in quick ? new[] { false } : new[] { false, true })
            {
                try { Visit(crossover, keyboard, hz, wet, backIn, approach, depart, passenger, m); }
                catch (InvalidDataException error)
                {
                    Console.Error.WriteLine($"FAIL {name}, approach {approach}, exit {depart}, passenger {passenger}, {hz} Hz, wet {wet}. {error.Message}");
                    return 1;
                }
            }
            count += m.Passed;
            Console.WriteLine($"{name,-25} {m.Passed} pass. Min gap {m.Gap:F3} m, headroom {m.Headroom:F2} m, camera {m.Lens:F2} m, " +
                $"door {m.DoorAtExit:F0}° then {m.DoorAfterStep:F0}°, walk {m.Walk:F1} m. Peak {m.Speed:F1} km/h, yaw error {m.YawError:F1}°, step {m.Step:F3} m.");
        }
        Console.WriteLine($"PASS {count} visits with two vehicle changes and two walks each");
        return 0;
    }
}
