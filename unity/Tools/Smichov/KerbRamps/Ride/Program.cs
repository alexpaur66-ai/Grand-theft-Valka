using System;
using System.Collections.Generic;
using System.Linq;
using PragueDrive;
using static System.MathF;

// The GT meets one kerb line at z = 10 m, as in StreetFeel's Kerbs.Cross, but
// the kerb now has an opening centred on the path: the lip drops to the mapped
// height over a 1 m taper, the 19 cm cap keeps that height, and the pavement
// behind the cap rises back to 14 cm at 1:12 (as kerb_ramps.pavement_height).
// "Before" is the production 14 cm kerb with no opening.
static class Program
{
    const float Curb = .14f, Width = 3.6f, Taper = 1f, Grade = 1f / 12, CapWidth = .19f;

    static Func<float, float, DriveSurface> Opening(float lip, float angle, bool up, bool lowered)
    {
        // Same kerb line as StreetFeel's Kerbs.Lip: through (0, 10), the GT drives along +Z.
        float a = angle * PI / 180, nx = -Cos(a), nz = Sin(a);
        float tx = nz, tz = -nx;
        float depth = CapWidth + (Curb - lip) / Grade;
        return (x, z) =>
        {
            float across = x * nx + (z - 10) * nz, along = Abs(x * tx + (z - 10) * tz);
            bool pavement = up ? across > 0 : across <= 0;
            float d = up ? across : -across;
            if (!pavement) return new DriveSurface(0, DriveSurfaceKind.Asphalt);
            if (!lowered) return new DriveSurface(Curb, DriveSurfaceKind.Sidewalk);
            float f = Math.Clamp((along - Width / 2) / Taper, 0, 1);
            float edge = lip + (Curb - lip) * f;
            float h = d >= depth ? Curb : d <= CapWidth ? edge : edge + (Curb - edge) * (d - CapWidth) / (depth - CapWidth);
            return new DriveSurface(h, DriveSurfaceKind.Sidewalk);
        };
    }

    struct Result { public float Corner, Vertical, Pitch, Roll, Loss, Intrusion; public bool Crossed; }

    static Result Cross(Func<ICar> make, Func<float, float, DriveSurface> lane, float angle, float kph, int hz)
    {
        var car = make();
        car.SetEnvironment(lane);
        float a = angle * PI / 180;
        // The GT drives straight along +Z and meets the opening centre at (0, 10).
        car.Reset(0, -40, 0);
        float dt = 1f / hz, target = kph / 3.6f, before = 0, slowest = float.MaxValue, intrusion = float.NegativeInfinity;
        var trace = new FeelTrace();
        bool crossing = false;
        for (int n = 0; n < hz * 90; ++n)
        {
            float s = car.Z;
            if (s >= 22) break;
            if (!crossing && s + DriveModel.Axle + 1.2f / Max(.3f, Sin(a)) > 7) { crossing = true; before = car.Speed; }
            float force = 3f * (target - car.Speed) + .32f + .054f * car.Speed + .0011f * car.Speed * car.Speed;
            float gas = Math.Clamp(force / 5.79f, 0, 1), brake = Math.Clamp(-force / 9.6f, 0, 1);
            if (crossing)
            {
                slowest = Min(slowest, car.Speed);
                intrusion = Max(intrusion, car.Intrusion());
                trace.Add(car.Pose(n * dt, s));
            }
            car.Step(dt, gas, brake, 0, false);
        }
        var p = trace.Frames.Count > 8 ? trace.Resample(60) : new List<FeelTrace.Sample>();
        float end = car.Z;
        return new Result
        {
            Corner = p.Count > 0 ? p.Max(q => q.Corner) : 0, Vertical = p.Count > 0 ? p.Max(q => Abs(q.Vertical)) : 0,
            Pitch = p.Count > 0 ? p.Max(q => Abs(q.PitchRate)) : 0, Roll = p.Count > 0 ? p.Max(q => Abs(q.RollRate)) : 0,
            Loss = (before - slowest) * 3.6f, Intrusion = intrusion, Crossed = end >= 22,
        };
    }

    static int Main()
    {
        int failures = 0;
        void Check(bool ok, string what) { if (!ok) { ++failures; Console.WriteLine("FAIL " + what); } }
        var cases = new List<(string name, float lip, bool lowered)> { ("production 14 cm kerb", 0, false), ("flush opening (0 cm)", 0, true), ("lowered opening (3 cm)", .03f, true) };
        Console.WriteLine("Peak corner vertical m/s² / pitch °/s / roll °/s / speed loss km/h / arch intrusion cm, 120 Hz input, 60 Hz measure");
        var worst = new Dictionary<string, Result>();
        foreach (var (name, lip, lowered) in cases)
        {
            Console.WriteLine(name);
            var all = new List<Result>();
            foreach (bool up in new[] { true, false })
            foreach (float angle in new[] { 90f, 45f, 20f })
            foreach (float kph in new[] { 5f, 15f, 30f })
            {
                var r = Cross(() => new Production(), Opening(lip, angle, up, lowered), angle, kph, 120);
                all.Add(r);
                Console.WriteLine($"  {(up ? "up  " : "down")} {angle,2:F0}° {kph,2:F0} km/h  {r.Corner,6:F1} / {r.Pitch,5:F1} / {r.Roll,5:F1} / {r.Loss,4:F1} / {Max(0, r.Intrusion) * 100,4:F1}{(r.Crossed ? "" : "  stopped")}");
                Check(r.Crossed, $"{name}: cannot cross {(up ? "up" : "down")} at {angle}° {kph} km/h");
                Check(float.IsFinite(r.Corner), $"{name}: non-finite");
            }
            worst[name] = new Result { Corner = all.Max(r => r.Corner), Pitch = all.Max(r => r.Pitch), Roll = all.Max(r => r.Roll), Intrusion = all.Max(r => r.Intrusion) };
        }
        var before = worst["production 14 cm kerb"];
        foreach (var name in new[] { "flush opening (0 cm)", "lowered opening (3 cm)" })
        {
            var w = worst[name];
            Console.WriteLine($"{name}: worst corner {before.Corner:F0} → {w.Corner:F1} m/s², pitch {before.Pitch:F1} → {w.Pitch:F1} °/s, intrusion {w.Intrusion * 1000:F2} mm (production {before.Intrusion * 1000:F2} mm)");
            Check(w.Corner < .25f * before.Corner, name + " does not cut the worst corner jolt by 75%");
            Check(w.Intrusion <= Max(.001f, before.Intrusion), name + " pushes a wheel further past the rigid stop than the plain kerb");
        }
        Console.WriteLine(failures == 0 ? "PASS" : $"{failures} failures");
        return failures == 0 ? 0 : 1;
    }
}
