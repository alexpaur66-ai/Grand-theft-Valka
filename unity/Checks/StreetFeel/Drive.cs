using System;
using System.Numerics;
using PragueDrive;
using static System.MathF;

static class Drive
{
    public sealed class Result
    {
        public FeelTrace Trace = new();
        public FeelTrace SimTrace = new(); // same poses stamped with the model's whole 240 Hz ticks
        public float Seconds, Distance, PeakKph, WorstOffset, Rest;
        public int Impacts;
        public float Intrusion = float.NegativeInfinity;
        public bool Arrived;
        public string Failure = "";
    }

    // capKph 48.6 matches Checks/Route (13.5 m/s); 15 is manoeuvre pace.
    public static Result Run(RouteDriver route, Func<float, float, DriveSurface> ground, DriveObstacle[] obstacles,
                             int hz, float capKph, float wetness, Func<ICar> make)
    {
        var r = new Result();
        var car = route.Spawn(make, ground, obstacles, wetness);
        double ticks = 0, simTime = 0;
        float dt = 1f / hz, previous = 0, cap = capKph / 3.6f, impact = 0;
        for (int n = 0; n < 900 * hz; ++n)
        {
            var centre = new Vector2(car.X, car.Z);
            var (s, offset, _, street) = route.Locate(centre);
            r.WorstOffset = Max(r.WorstOffset, offset);
            if (car.Impact > impact + .01f) r.Impacts++;
            impact = car.Impact;
            var pose = car.Pose(n * dt, s);
            pose.Lateral = offset;
            pose.Street = street;
            r.Trace.Add(pose);
            pose.T = (float)simTime;
            r.SimTrace.Add(pose);
            if (offset > 3f || s < previous - .5f)
            {
                r.Failure = $"left the line at {s:F1} m (offset {offset:F2} m)";
                break;
            }
            previous = Max(previous, s);
            float remaining = route.Length - s;
            r.PeakKph = Max(r.PeakKph, car.Kph);
            r.Intrusion = Max(r.Intrusion, car.Intrusion());
            if (remaining < 2.5f && car.Kph < .1f) { r.Arrived = true; r.Seconds = n * dt; break; }
            float speed = car.Speed;
            float steer = route.Steer(centre, RouteDriver.Forward(car.Yaw), speed);
            float desired = route.Target(s, cap);
            float force = 2.5f * (desired - speed) + .32f + .054f * speed + .0011f * speed * speed;
            float traction = 5.79f * (1f - .66f * speed * speed / (24.5f * 24.5f));
            float gas = Math.Clamp(force / traction, 0, 1), brake = Math.Clamp(-force / 9.6f, 0, 1);
            car.Step(dt, gas, brake, steer, remaining < 1.8f);
            // Mirror DriveModel.Step: whole 240 Hz ticks per frame.
            ticks += dt * 240.0;
            int count = (int)(ticks + .001);
            ticks -= count;
            simTime += count / 240.0;
            r.Distance += Abs(car.Speed) * dt;
        }
        r.Rest = route.Length - previous;
        return r;
    }
}
