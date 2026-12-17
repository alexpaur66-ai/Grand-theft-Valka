using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using PragueDrive;
using static System.MathF;

// Drives the production GT and the bump-rubber prototype over single kerb lips
// (4, 8 and 15 cm) and records, on every 240 Hz simulation tick, the pose that
// GtView.Place would draw: wheel hub height, steer angle, body height, pitch
// and roll. Writes the most compressed, most drooped and most steered
// compressed ticks for each wheel to poses.csv for clearance.py.
static class Program
{
    const int Hz = 240;
    const float Dt = 1f / Hz;

    struct Pose { public string Model, Run; public int Wheel; public float T, Steer, Hub, Body, Pitch, Roll, Squeeze; }

    // DriveModel.WheelSteerAngle for the GT, from the reported steer angle.
    static float WheelSteer(int i, float steerDeg)
    {
        if (i >= 2) return 0f;
        float side = (i & 1) == 0 ? -DriveModel.Track : DriveModel.Track;
        float tan = Tan(steerDeg * PI / 180);
        return Atan2(tan, 1f - side * tan / (2f * DriveModel.Axle)) * 180 / PI;
    }

    static float Corner(ICar car, int i) => car.Corner(i);

    // The single asphalt-to-pavement lip of Checks/StreetFeel/Kerbs.cs, at z = 10 m.
    static Func<float, float, DriveSurface> Lip(float height, float angle, bool up)
    {
        float a = angle * PI / 180, nx = -Cos(a), nz = Sin(a);
        return (x, z) =>
        {
            bool beyond = x * nx + (z - 10) * nz > 0;
            return beyond == up ? new DriveSurface(height, DriveSurfaceKind.Sidewalk) : new DriveSurface(0, DriveSurfaceKind.Asphalt);
        };
    }

    static IEnumerable<Pose> Run(string model, Func<ICar> make, float cm, float angle, float kph, bool up, float turn)
    {
        var car = make();
        var lane = Lip(cm / 100, angle, up);
        car.SetEnvironment(lane);
        car.Reset(0, -40, 0);
        float target = kph / 3.6f;
        string run = $"{cm:F0}cm {(up ? "up" : "down")} {angle:F0}deg {kph:F0}kph steer{turn:+0;-0;0}";
        var all = new List<Pose>();
        for (int n = 0; n < Hz * 90 && car.Z < 22 && car.Z > -60 && Abs(car.X) < 30; ++n)
        {
            float force = 3f * (target - car.Speed) + .32f + .054f * car.Speed + .0011f * car.Speed * car.Speed;
            float gas = Math.Clamp(force / 5.79f, 0, 1), brake = Math.Clamp(-force / 9.6f, 0, 1);
            // A steered run holds the lock only within 6 m of the lip.
            float dist = Abs(car.X * -Cos(angle * PI / 180) + (car.Z - 10) * Sin(angle * PI / 180));
            car.Step(Dt, gas, brake, dist < 6 ? turn : 0, false);
            for (int w = 0; w < 4; ++w)
            {
                float contact = car.WheelHeight(w) - DriveModel.TyreRadius;
                all.Add(new Pose { Model = model, Run = run, Wheel = w, T = n * Dt, Steer = WheelSteer(w, car.SteerAngle),
                    Hub = car.WheelHeight(w), Body = car.BodyHeight, Pitch = car.Pitch, Roll = car.Roll,
                    Squeeze = contact - Corner(car, w) });
            }
        }
        for (int w = 0; w < 4; ++w)
        {
            var mine = all.Where(p => p.Wheel == w).ToList();
            foreach (var p in mine.OrderByDescending(p => p.Squeeze).Take(3)) yield return p;
            yield return mine.OrderBy(p => p.Squeeze).First();
            if (w < 2)
                foreach (var p in mine.Where(p => p.Squeeze > .02f).OrderByDescending(p => Abs(p.Steer)).Take(2)) yield return p;
        }
    }

    static int Main(string[] args)
    {
        string output = args.Length > 0 ? args[0] : "poses.csv";
        var rows = new List<Pose>();
        foreach (var (model, make) in new (string, Func<ICar>)[] { ("production", () => new Production()), ("prototype", () => new Rubber()) })
        foreach (float cm in new[] { 4f, 8f, 15f })
        foreach (bool up in new[] { true, false })
        {
            foreach (float angle in new[] { 90f, 45f, 20f })
            foreach (float kph in new[] { 5f, 15f, 30f })
                rows.AddRange(Run(model, make, cm, angle, kph, up, 0));
            // Turning onto or off the kerb at full lock, at parking pace.
            foreach (float angle in new[] { 45f, 20f })
            foreach (float turn in new[] { -1f, 1f })
                rows.AddRange(Run(model, make, cm, angle, 5, up, turn));
        }
        var inv = CultureInfo.InvariantCulture;
        using (var f = new StreamWriter(output))
        {
            f.WriteLine("model,run,wheel,t,steer_deg,hub_y,body_y,pitch_deg,roll_deg,squeeze_m");
            foreach (var p in rows)
                f.WriteLine(string.Join(",", p.Model, p.Run, p.Wheel.ToString(inv), p.T.ToString("F4", inv), p.Steer.ToString("F3", inv),
                    p.Hub.ToString("F5", inv), p.Body.ToString("F5", inv), p.Pitch.ToString("F4", inv), p.Roll.ToString("F4", inv), p.Squeeze.ToString("F5", inv)));
        }
        foreach (var g in rows.GroupBy(p => p.Model))
            Console.WriteLine($"{g.Key}: deepest squeeze {g.Max(p => p.Squeeze) * 100:F1} cm, deepest droop {-g.Min(p => p.Squeeze) * 100:F1} cm, " +
                $"largest steer with squeeze > 2 cm {g.Where(p => p.Squeeze > .02f).Select(p => Abs(p.Steer)).DefaultIfEmpty(0).Max():F1}°");
        Console.WriteLine($"{rows.Count} poses -> {output}");
        return 0;
    }
}
