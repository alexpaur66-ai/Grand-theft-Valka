using System;
using System.Collections.Generic;
using System.Linq;
using PragueDrive;
using static System.MathF;

// A straight asphalt lane meeting one pavement lip at z = 10 m. The driver
// holds a target speed with the pedals and the wheel straight, as a player
// would mount a kerb. Heights in centimetres; the angle is between the path
// and the kerb line (90° = square on, one axle at a time).
static class Kerbs
{
    public readonly struct Outcome
    {
        public readonly float Vertical, Corner, Pitch, Roll, SpeedLoss, Float, Intrusion;
        public readonly bool Crossed;
        public Outcome(float v, float corner, float p, float r, float loss, float f, float intrusion, bool crossed)
        { Vertical = v; Corner = corner; Pitch = p; Roll = r; SpeedLoss = loss; Float = f; Intrusion = intrusion; Crossed = crossed; }
    }

    public static Func<float, float, DriveSurface> Lip(float height, float angle, bool up)
    {
        float a = angle * PI / 180, nx = -Cos(a), nz = Sin(a);
        return (x, z) =>
        {
            bool beyond = x * nx + (z - 10) * nz > 0;
            return beyond == up ? new DriveSurface(height, DriveSurfaceKind.Sidewalk) : new DriveSurface(0, DriveSurfaceKind.Asphalt);
        };
    }

    public static Outcome Cross(Func<ICar> make, float cm, float angle, float kph, bool up, int hz = 120, int measureHz = 60)
    {
        var car = make();
        var lane = Lip(cm / 100, angle, up);
        car.SetEnvironment(lane);
        car.Reset(0, -40, 0);
        float dt = 1f / hz, target = kph / 3.6f, before = 0, slowest = float.MaxValue, floating = 0, intrusion = float.NegativeInfinity;
        float a = angle * PI / 180;
        var trace = new FeelTrace();
        bool crossing = false;
        for (int n = 0; n < hz * 90 && car.Z < 22; ++n)
        {
            // Measure from 3 m before the first wheel meets the lip.
            if (!crossing && car.Z + DriveModel.Axle + 1.2f / Max(.3f, Sin(a)) > 7) { crossing = true; before = car.Speed; }
            float force = 3f * (target - car.Speed) + .32f + .054f * car.Speed + .0011f * car.Speed * car.Speed;
            float gas = Math.Clamp(force / 5.79f, 0, 1), brake = Math.Clamp(-force / 9.6f, 0, 1);
            if (crossing)
            {
                slowest = Min(slowest, car.Speed);
                intrusion = Max(intrusion, car.Intrusion());
                trace.Add(car.Pose(n * dt, car.Z));
                float s = Sin(car.Yaw * PI / 180), c = Cos(car.Yaw * PI / 180);
                for (int w = 0; w < 4; ++w)
                {
                    // Contact above the true surface, at least 2 m past the lip.
                    float side = (w & 1) == 0 ? -DriveModel.Track : DriveModel.Track, end = w < 2 ? DriveModel.Axle : -DriveModel.Axle;
                    float x = car.X + side * c + end * s, z = car.Z - side * s + end * c;
                    if (Abs(x * -Cos(a) + (z - 10) * Sin(a)) > 2f)
                        floating = Max(floating, car.WheelHeight(w) - DriveModel.TyreRadius - lane(x, z).Height);
                }
            }
            car.Step(dt, gas, brake, 0, false);
        }
        var samples = trace.Frames.Count > 8 ? trace.Resample(measureHz) : new List<FeelTrace.Sample>();
        float v = samples.Count > 0 ? samples.Max(p => Abs(p.Vertical)) : 0;
        float cr = samples.Count > 0 ? samples.Max(p => p.Corner) : 0;
        float pr = samples.Count > 0 ? samples.Max(p => Abs(p.PitchRate)) : 0;
        float rr = samples.Count > 0 ? samples.Max(p => Abs(p.RollRate)) : 0;
        return new Outcome(v, cr, pr, rr, (before - slowest) * 3.6f, floating, intrusion, car.Z >= 22);
    }

    public static readonly float[] Heights = { 4, 6, 8, 10, 12, 14, 15, 16, 18, 20, 21, 24 };
    public static readonly float[] Angles = { 90, 45, 20 };
    public static readonly float[] Speeds = { 5, 15, 30 };

    public static Dictionary<(float h, float a, float k, bool up), Outcome> Matrix(Func<ICar> make, int hz = 120)
    {
        var table = new Dictionary<(float, float, float, bool), Outcome>();
        foreach (bool up in new[] { true, false })
        foreach (float a in Angles)
        foreach (float k in Speeds)
        foreach (float h in Heights)
            table[(h, a, k, up)] = Cross(make, h, a, k, up, hz);
        return table;
    }

    public static void Print(string title, Dictionary<(float h, float a, float k, bool up), Outcome> t)
    {
        Console.WriteLine();
        Console.WriteLine(title + " — peak corner vertical m/s² / roll °/s / arch intrusion cm; '×' = stopped at the lip");
        foreach (bool up in new[] { true, false })
        foreach (float a in Angles)
        foreach (float k in Speeds)
        {
            var cells = Heights.Select(h =>
            {
                var o = t[(h, a, k, up)];
                return o.Crossed ? $"{o.Corner,4:F0}/{o.Roll,3:F0}/{Max(0, o.Intrusion) * 100,3:F1}" : "      ×      ";
            });
            Console.WriteLine($"  {(up ? "up  " : "down")} {a,2:F0}° {k,2:F0} km/h | " + string.Join(" ", cells));
        }
        Console.WriteLine("  lip cm:           " + string.Join(" ", Heights.Select(h => $"{h,-12:F0}")));
    }

    static float Worst(IEnumerable<Outcome> o, Func<Outcome, float> f) => o.Max(f);

    public static void Sweep()
    {
        var keys = new List<(float h, float a, float k, bool up)>();
        foreach (float a in Angles) foreach (float k in Speeds) foreach (float h in new[] { 10f, 12f, 15f }) keys.Add((h, a, k, true));
        var p0 = keys.Select(k => Cross(() => new Production(), k.h, k.a, k.k, k.up)).ToList();
        Console.WriteLine($"production: corner {p0.Max(x => x.Corner):F0} vertical {p0.Max(x => x.Vertical):F0} pitch {p0.Max(x => x.Pitch):F0} roll {p0.Max(x => x.Roll):F0}");
        foreach (var (rate, rise, damp, travel) in new[] { (800f, 20000f, 40f, .035f), (1500f, 40000f, 60f, .035f), (800f, 20000f, 40f, .05f),
                                                             (500f, 10000f, 30f, .05f), (1000f, 40000f, 20f, .05f), (1500f, 40000f, 60f, .05f) })
        {
            PragueDrive.Prototype.StreetFeelModel.BumpRate = rate; PragueDrive.Prototype.StreetFeelModel.BumpRise = rise;
            PragueDrive.Prototype.StreetFeelModel.BumpDamping = damp; PragueDrive.Prototype.StreetFeelModel.BumpTravel = travel;
            var o = keys.Select(k => Cross(() => new Rubber(), k.h, k.a, k.k, k.up)).ToList();
            Console.WriteLine($"rate {rate} rise {rise} damp {damp} travel {travel}: corner {o.Max(x => x.Corner):F0} vertical {o.Max(x => x.Vertical):F0} " +
                $"pitch {o.Max(x => x.Pitch):F0} roll {o.Max(x => x.Roll):F0} intrusion {o.Max(x => x.Intrusion) * 100:F1} cm");
        }
    }

    public static void Run(Action<bool, string> check, bool quick)
    {
        var prod = Matrix(() => new Production());
        var rubber = Matrix(() => new Rubber());
        Print("Production GT over a single lip", prod);
        Print("Prototype bump rubber over the same lips", rubber);

        foreach (var (name, table) in new[] { ("production", prod), ("prototype", rubber) })
            foreach (var kv in table)
            {
                var (h, a, k, up) = kv.Key;
                var o = kv.Value;
                string where = $"{name} {h} cm {(up ? "up" : "down")} at {a}° and {k} km/h";
                check(float.IsFinite(o.Vertical) && float.IsFinite(o.Roll), "non-finite ride, " + where);
                check(o.Float < .005f, $"wheel floats {o.Float * 100:F1} cm, " + where);
                if (h <= 15) check(o.Crossed, "cannot cross, " + where);
            }

        // Compare the baked kerb (15 cm) and everything up to it.
        Console.WriteLine();
        Console.WriteLine("Lips up to 15 cm, all angles and speeds, up and down:   production | prototype");
        var low = prod.Keys.Where(key => key.h <= 15).ToList();
        foreach (var (label, f) in new (string, Func<Outcome, float>)[] {
            ("peak vertical m/s²", o => o.Vertical), ("peak corner vertical m/s²", o => o.Corner), ("peak pitch °/s", o => o.Pitch), ("peak roll °/s", o => o.Roll),
            ("speed loss km/h", o => o.SpeedLoss), ("arch intrusion cm", o => Max(0, o.Intrusion) * 100), ("float cm", o => o.Float * 100) })
            Console.WriteLine($"  {label,-22} {Worst(low.Select(key => prod[key]), f),10:F1} | {Worst(low.Select(key => rubber[key]), f),9:F1}");
        var square = (15f, 90f, 15f, true);
        Console.WriteLine($"  baked 15 cm kerb, square, 15 km/h, up: corner vertical {prod[square].Corner:F0} → {rubber[square].Corner:F0} m/s², " +
            $"pitch {prod[square].Pitch:F0} → {rubber[square].Pitch:F0} °/s, intrusion {Max(0, prod[square].Intrusion) * 100:F1} → {Max(0, rubber[square].Intrusion) * 100:F1} cm");

        check(Worst(low.Select(key => rubber[key]), o => o.Corner) < .7f * Worst(low.Select(key => prod[key]), o => o.Corner),
              "prototype does not cut the worst corner jolt by 30%");
        check(Worst(low.Select(key => rubber[key]), o => o.Intrusion) <= .036f, "prototype wheel intrudes more than 3.6 cm");

        // Frame dependence: the same kerbs at 30, 60, 120 and 144 Hz input rates.
        if (quick) return;
        Console.WriteLine();
        Console.WriteLine("Frame dependence (15 cm, 90°/45°/20°, 15 and 30 km/h, up), peak corner vertical m/s² at 30 / 60 / 120 / 144 Hz");
        foreach (var (name, make) in new (string, Func<ICar>)[] { ("production", () => new Production()), ("prototype", () => new Rubber()) })
        {
            float spread = 0;
            foreach (float a in Angles)
            foreach (float k in new[] { 15f, 30f })
            {
                var v = new[] { 30, 60, 120, 144 }.Select(hz => Cross(make, 15, a, k, true, hz, 30).Corner).ToArray();
                spread = Max(spread, v.Max() - v.Min());
                Console.WriteLine($"  {name,-10} {a,2:F0}° {k,2:F0} km/h: {string.Join(" / ", v.Select(x => x.ToString("F0")))}");
            }
            Console.WriteLine($"  {name} largest spread {spread:F1} m/s²");
        }
    }
}
