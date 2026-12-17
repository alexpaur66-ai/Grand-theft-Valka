using System;
using System.Numerics;
using PragueDrive;
using static System.MathF;

// Drive the GT along the free-drive line past the three lanes added for
// tasks 101–103, outbound and on the return, after a range of traffic
// clock offsets. Each run uses the real GT model, tram and every lane.
// The free-drive line runs south from Anděl, so the outbound GT meets the
// northbound cars head-on and the returning GT meets the uphill car.
static partial class Program
{
    readonly struct Stretch
    {
        public readonly string Name;
        public readonly int Lane;
        public readonly bool Northbound;
        public readonly float From, To;
        public readonly float FarX, FarZ;

        public Stretch(string name, int lane, bool northbound, float from, float to, float farX, float farZ)
        {
            Name = name;
            Lane = lane;
            Northbound = northbound;
            From = from;
            To = to;
            FarX = farX;
            FarZ = farZ;
        }
    }

    // Route stations bracket each lane with room to spare before the
    // Radlická corner at 215 m and the Na Konvářce turn at 2068 m.
    // The parking spot for the warm-up is more than 800 m from the lane.
    static readonly Stretch[] Stretches =
    {
        new Stretch("Radlická to Anděl", 8, true, 240, 700, -325, -2030),
        new Stretch("Křížová downhill", 9, true, 1330, 2050, -410, 150),
        new Stretch("Křížová uphill", 10, false, 1330, 2050, -410, 150),
    };

    static Vector2 Ahead(float yaw) => new Vector2(Sin(yaw * PI / 180), Cos(yaw * PI / 180));

    // Pure pursuit on the free-drive line, as in the route check.
    static float Pursue(DriveModel gt, bool reverse)
    {
        Vector2 forward = Ahead(gt.Yaw), right = new Vector2(forward.Y, -forward.X);
        Vector2 rear = new Vector2(gt.X, gt.Z) - DriveModel.Axle * forward;
        float s = Map.Closest(rear.X, rear.Y).Station;
        float look = 3.5f + .47f * Abs(gt.Speed);
        var aim = Map.At(s + (reverse ? -look : look));
        Vector2 target = new Vector2(aim.X, aim.Z) - rear;
        float curvature = 2f * Vector2.Dot(target, right) / Max(.01f, target.LengthSquared());
        float lockAngle = .637f / (1 + .0049f * gt.Speed * gt.Speed);
        return Math.Clamp(1.3f * Atan(2f * DriveModel.Axle * curvature) / lockAngle, -1, 1);
    }

    // Lower bound on clearance between two boxes from the separating axes.
    static float Gap(in DriveObstacle a, in DriveObstacle b)
    {
        float x = a.X-b.X, z = a.Z-b.Z;
        float c = Abs(a.C*b.C + a.S*b.S), s = Abs(a.S*b.C - a.C*b.S);
        return Max(
            Max(Abs(x*a.C - z*a.S) - a.HalfWidth - b.HalfWidth*c - b.HalfLength*s,
                Abs(x*a.S + z*a.C) - a.HalfLength - b.HalfLength*c - b.HalfWidth*s),
            Max(Abs(x*b.C - z*b.S) - b.HalfWidth - a.HalfWidth*c - a.HalfLength*s,
                Abs(x*b.S + z*b.C) - b.HalfLength - a.HalfLength*c - a.HalfWidth*s));
    }

    static void PassingLanes()
    {
        const int hz = 60;
        const float dt = 1f / hz, cruise = 13f;
        foreach (var stretch in Stretches)
        foreach (bool reverse in new[] { false, true })
        {
            int met = 0, runs = 0;
            float closest = float.MaxValue, atClosest = 0;
            for (int phase = 0; phase < 64; phase += 4)
            {
                var tram = new StreetTram(Rail);
                var traffic = new StreetTraffic(Lanes, Ground, tram.Boxes);
                var boxes = traffic.Boxes;
                var gt = new DriveModel();
                gt.SetEnvironment(Ground.Sample);
                gt.SetObstacles(Ground.Obstacles);
                gt.SetMovingObstacles(boxes);
                gt.Reset(stretch.FarX, stretch.FarZ);
                for (int i = 0; i < phase * 4; ++i)
                {
                    tram.Step(gt, .25f);
                    traffic.Step(gt, .25f);
                }
                var start = Map.At(reverse ? stretch.To : stretch.From, reverse);
                gt.Reset(start.X, start.Z, start.Yaw);
                var old = (DriveObstacle[])boxes.Clone();
                bool seen = false;
                string run = $"{stretch.Name} {(reverse ? "return" : "outbound")} after {phase} s";
                for (int frame = 0; frame < 150 * hz; ++frame)
                {
                    tram.Step(gt, dt);
                    traffic.Step(gt, dt);
                    float steer = Pursue(gt, reverse);
                    gt.Step(dt, gt.Speed < cruise - .1f ? 1 : 0, gt.Speed > cruise + .55f ? 1 : 0, steer, false);
                    var body = Body(gt.X, gt.Z, gt.Yaw);
                    var line = Map.Closest(gt.X, gt.Z);
                    Check(line.Gap < 2.5f && gt.Impact == 0, $"{run}: GT left the line or struck something at {line.Station:F0} m");
                    for (int i = 0; i < traffic.Count; ++i)
                    {
                        var b = boxes[i];
                        bool was = old[i].HalfWidth > 0, now = b.HalfWidth > 0;
                        if (was != now)
                            Check(Distance(now ? b : old[i], gt) > 124, $"{run}: lane {i} {(now ? "appeared" : "vanished")} in view");
                        else if (now)
                        {
                            float dx = b.X-old[i].X, dz = b.Z-old[i].Z;
                            Check(dx*dx + dz*dz < .22f, $"{run}: lane {i} jumped");
                        }
                        old[i] = b;
                        if (!now) continue;
                        Check(!Hit(b, body), $"{run}: lane {i} touched the GT");
                        foreach (var t in tram.Boxes) Check(!Hit(b, t), $"{run}: lane {i} overlaps the tram");
                        for (int j = 0; j < i; ++j) Check(!Hit(b, boxes[j]), $"{run}: lanes {j} and {i} collided");
                    }
                    var car = boxes[stretch.Lane];
                    if (car.HalfWidth > 0 && Distance(car, gt) < 30 && traffic.Speed(stretch.Lane) > 1)
                    {
                        seen = true;
                        float gap = Gap(in car, in body);
                        if (gap < closest)
                        {
                            closest = gap;
                            atClosest = traffic.Speed(stretch.Lane);
                        }
                    }
                    if (reverse ? line.Station < stretch.From : line.Station > stretch.To) break;
                    Check(frame < 150 * hz - 1, $"{run}: GT did not finish the stretch");
                }
                ++runs;
                if (seen) ++met;
            }
            // Head-on, at least a quarter of the timings must bring the moving
            // car within 30 m, so it is part of an ordinary drive. Following
            // in the same direction is checked for safety only: a car never
            // departs in view, so the GT meets it only when it catches up.
            bool headOn = stretch.Northbound != reverse;
            Check(!headOn || met * 4 >= runs, $"{stretch.Name}: only {met} of {runs} {(reverse ? "return" : "outbound")} runs met the car");
            Console.WriteLine($"PASS  {stretch.Name} {(reverse ? "return" : "outbound")} ({(headOn ? "head-on" : "following")}): moving car within 30 m on {met} of {runs} timings, " +
                              (met > 0 ? $"closest projected gap {closest:F2} m with the car at {atClosest:F1} m/s, " : "") +
                              "no contact, reset in view or crossing conflict");
        }
    }
}
