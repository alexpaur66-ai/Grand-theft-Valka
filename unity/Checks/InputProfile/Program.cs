using System;
using PragueDrive;

static class Program
{
    static int Main()
    {
        Action[] tests = {
            InvalidValues, InvalidProfiles, CentreJitter, Monotonic, Symmetry,
            Reversals, Saturation, Pedals, ReversedPedal, Defaults, DefaultStructs, FiniteExtremes, SensitivityLimit
        };
        int failed = 0;
        foreach (var test in tests)
        {
            try { test(); Console.WriteLine("PASS  " + test.Method.Name); }
            catch (Exception e) { ++failed; Console.Error.WriteLine("FAIL  " + test.Method.Name + "  " + e); }
        }
        Console.WriteLine($"{tests.Length - failed}/{tests.Length} input profile checks passed");
        return failed == 0 ? 0 : 1;
    }

    static void Check(bool ok, string message)
    {
        if (!ok) throw new Exception(message);
    }

    static void Near(float actual, float wanted, float tolerance = 1e-5f) =>
        Check(Math.Abs(actual - wanted) <= tolerance, $"Expected {wanted}, received {actual}");

    static readonly float[] Bad = { float.NaN, float.PositiveInfinity, float.NegativeInfinity };

    static void InvalidValues()
    {
        foreach (float v in Bad)
        {
            Near(InputProfile.Steering(v), 0f);
            Near(InputProfile.Pedal(v), 0f);
        }
        Near(InputProfile.Steering(7f), 1f);
        Near(InputProfile.Steering(-7f), -1f);
        Near(InputProfile.Pedal(7f), 1f);
        Near(InputProfile.Pedal(-7f), 0f);
    }

    static void InvalidProfiles()
    {
        foreach (float v in Bad)
        {
            var s = new SteeringProfile(v, v, v, v);
            var d = SteeringProfile.Default;
            Check(s.DeadZone == d.DeadZone && s.Saturation == d.Saturation && s.Curve == d.Curve && s.Sensitivity == d.Sensitivity,
                "Non-finite steering profile must use defaults");
            var p = new PedalProfile(v, v, v, v);
            Near(p.Rest, 0f); Near(p.Full, 1f);
            Near(InputProfile.Pedal(.5f, p), InputProfile.Pedal(.5f));
        }
        var extreme = new SteeringProfile(5f, -3f, 0f, 100f);
        Check(extreme.DeadZone <= .9f && extreme.Saturation > extreme.DeadZone && extreme.Curve >= .25f && extreme.Sensitivity <= 4f,
            "Out-of-range values must be clamped");
        for (float x = -1f; x <= 1f; x += .01f)
        {
            float y = InputProfile.Steering(x, extreme);
            Check(Math.Abs(y) <= 1f && InputProfile.Finite(y), "Extreme profile left range");
        }
        var flat = new PedalProfile(.5f, .5f, 0f, 1f);
        Near(InputProfile.Pedal(1f, flat), 1f);   // degenerate calibration uses 0..1
    }

    static void CentreJitter()
    {
        var p = new SteeringProfile(.1f, 1f, 1f, 1f);
        var rng = new Random(7);
        for (int i = 0; i < 10000; ++i)
        {
            float noise = (float)(rng.NextDouble() * 2 - 1) * .1f;
            Check(InputProfile.Steering(noise, p) == 0f, "Jitter inside the dead zone must give exactly zero");
        }
        Check(InputProfile.Steering(.1001f, p) > 0f, "Just outside the dead zone must respond");
        Check(InputProfile.Steering(.1001f, p) < .01f, "Response must start from zero, not jump");
        Near(InputProfile.Steering(-0f), 0f);
        float pedal = InputProfile.Pedal(.02f);
        Near(pedal, 0f);
    }

    static void Monotonic()
    {
        foreach (float dz in new[] { 0f, .05f, .3f, .9f })
        foreach (float sat in new[] { .5f, .8f, 1f })
        foreach (float curve in new[] { .25f, .5f, 1f, 2f, 4f })
        foreach (float gain in new[] { .25f, 1f, 3f })
        {
            var p = new SteeringProfile(dz, sat, curve, gain);
            float last = -2f;
            for (int i = -2000; i <= 2000; ++i)
            {
                float y = InputProfile.Steering(i / 2000f, p);
                Check(y >= last, $"Steering not monotonic at {i / 2000f}");
                last = y;
            }
            var pp = new PedalProfile(0f, 1f, dz, curve);
            last = -1f;
            for (int i = 0; i <= 2000; ++i)
            {
                float y = InputProfile.Pedal(i / 2000f, pp);
                Check(y >= last && y >= 0f && y <= 1f, $"Pedal not monotonic at {i / 2000f}");
                last = y;
            }
        }
    }

    static void Symmetry()
    {
        var p = new SteeringProfile(.12f, .9f, 2f, 1.3f);
        for (int i = 0; i <= 1000; ++i)
        {
            float x = i / 1000f;
            Check(InputProfile.Steering(-x, p) == -InputProfile.Steering(x, p), "Steering must be odd at " + x);
        }
    }

    static void Reversals()
    {
        // Sweeping hard left to hard right and back passes through exactly zero and retraces the same values.
        var p = SteeringProfile.Default;
        float[] there = new float[401], back = new float[401];
        for (int i = 0; i <= 400; ++i) there[i] = InputProfile.Steering(-1f + i / 200f, p);
        for (int i = 400; i >= 0; --i) back[400 - i] = InputProfile.Steering(-1f + i / 200f, p);
        for (int i = 0; i <= 400; ++i) Check(there[i] == back[400 - i], "No hysteresis expected");
        Near(there[200], 0f);
        Check(there[0] == -1f && there[400] == 1f, "Full lock at both ends");
        // Instant flip of a sustained input flips only the sign.
        Check(InputProfile.Steering(.6f, p) == -InputProfile.Steering(-.6f, p), "Reversal flips sign only");
        // Rapid alternation never exceeds the limit.
        for (int i = 0; i < 1000; ++i)
            Check(Math.Abs(InputProfile.Steering(i % 2 == 0 ? 3f : -3f, p)) == 1f, "Alternating extremes");
    }

    static void Saturation()
    {
        var p = new SteeringProfile(.1f, .8f, 1f, 1f);
        Near(InputProfile.Steering(.8f, p), 1f);
        Near(InputProfile.Steering(.95f, p), 1f);
        Near(InputProfile.Steering(1f, p), 1f);
        Near(InputProfile.Steering(-.8f, p), -1f);
        var hot = new SteeringProfile(0f, 1f, 1f, 4f);
        Near(InputProfile.Steering(.25f, hot), 1f);   // gain saturates early, never exceeds 1
        Near(InputProfile.Steering(.1f, hot), .4f);
        Near(InputProfile.Pedal(1f), 1f);
        Near(InputProfile.Pedal(1.5f), 1f);
    }

    static void Pedals()
    {
        // Accelerator and brake are normalized independently.
        var gas = new PedalProfile(0f, 1f, 0f, 1f);
        var brake = new PedalProfile(0f, .5f, .1f, 2f);
        Near(InputProfile.Pedal(.5f, gas), .5f);
        Near(InputProfile.Pedal(.5f, brake), 1f);
        Near(InputProfile.Pedal(.05f, brake), 0f);
        Near(InputProfile.Pedal(.275f, brake), .25f);    // t = .55, (.55-.1)/.9 = .5, squared
        Near(InputProfile.Pedal(.5f, gas), .5f);          // unaffected by the brake profile
    }

    static void ReversedPedal()
    {
        var rest1 = new PedalProfile(1f, -1f, 0f, 1f);   // axis that rests at +1 and reads -1 when pressed
        Near(InputProfile.Pedal(1f, rest1), 0f);
        Near(InputProfile.Pedal(0f, rest1), .5f);
        Near(InputProfile.Pedal(-1f, rest1), 1f);
        Near(InputProfile.Pedal(-3f, rest1), 1f);
        Near(InputProfile.Pedal(3f, rest1), 0f);
    }

    static void Defaults()
    {
        var d = SteeringProfile.Default;
        Check(d.DeadZone > 0f && d.DeadZone < .2f, "Default dead zone");
        Near(InputProfile.Steering(0f), 0f);
        Near(InputProfile.Steering(1f), 1f);
        Check(InputProfile.Steering(.5f) < .5f, "Default curve softens the centre");
    }

    static void DefaultStructs()
    {
        var s = default(SteeringProfile);
        var sd = SteeringProfile.Default;
        Check(s.DeadZone == sd.DeadZone && s.Saturation == sd.Saturation && s.Curve == sd.Curve && s.Sensitivity == sd.Sensitivity,
            "default(SteeringProfile) must equal Default");
        var p = default(PedalProfile);
        var pd = PedalProfile.Default;
        Check(p.Rest == pd.Rest && p.Full == pd.Full && p.DeadZone == pd.DeadZone && p.Curve == pd.Curve,
            "default(PedalProfile) must equal Default");
        for (int i = -40; i <= 40; ++i)
        {
            float x = i / 20f;
            Check(InputProfile.Steering(x, s) == InputProfile.Steering(x), "Default steering at " + x);
            Check(InputProfile.Pedal(x, p) == InputProfile.Pedal(x), "Default pedal at " + x);
        }
        Near(InputProfile.Pedal(0f, p), 0f);   // a resting input must not request the pedal
        Near(InputProfile.Pedal(0.0001f, p), 0f);
        Near(InputProfile.Pedal(1f, p), 1f);
    }

    static void FiniteExtremes()
    {
        const float Max = float.MaxValue;
        // Opposite finite extremes: span is 2 * MaxValue, which overflows float but not double.
        var wide = new PedalProfile(-Max, Max, 0f, 1f);
        Near(wide.Rest, -Max); Near(wide.Full, Max);
        float[] samples = { -Max, -Max / 2, -1f, 0f, 1f, Max / 2, Max };
        float last = -1f;
        foreach (float x in samples)
        {
            float y = InputProfile.Pedal(x, wide);
            Check(InputProfile.Finite(y) && y >= 0f && y <= 1f, "Wide pedal left 0..1 at " + x);
            Check(y >= last, "Wide pedal not monotonic at " + x);
            last = y;
        }
        Near(InputProfile.Pedal(-Max, wide), 0f);       // both endpoints
        Near(InputProfile.Pedal(0f, wide), .5f);        // zero
        Near(InputProfile.Pedal(Max, wide), 1f);
        // Reversed extremes and raw readings beyond a half-range calibration.
        var rev = new PedalProfile(Max, -Max, 0f, 1f);
        Near(InputProfile.Pedal(Max, rev), 0f);
        Near(InputProfile.Pedal(0f, rev), .5f);
        Near(InputProfile.Pedal(-Max, rev), 1f);
        var half = new PedalProfile(0f, Max, .1f, 2f);
        float prev = -1f;
        foreach (float x in new[] { -Max, 0f, Max / 4, Max / 2, Max })
        {
            float y = InputProfile.Pedal(x, half);
            Check(InputProfile.Finite(y) && y >= prev && y <= 1f, "Half-range pedal at " + x);
            prev = y;
        }
        Near(InputProfile.Pedal(Max, half), 1f);
        // Steering accepts any finite raw value, including the extremes.
        Near(InputProfile.Steering(Max), 1f);
        Near(InputProfile.Steering(-Max), -1f);
    }

    static void SensitivityLimit()
    {
        // Sensitivity below 1 lowers the output limit; above 1 reaches the limit before full travel.
        var soft = new SteeringProfile(0f, 1f, 1f, .5f);
        Near(InputProfile.Steering(1f, soft), .5f);
        Near(InputProfile.Steering(-1f, soft), -.5f);
        var hot = new SteeringProfile(0f, 1f, 1f, 2f);
        Near(InputProfile.Steering(.5f, hot), 1f);
        Near(InputProfile.Steering(1f, hot), 1f);
    }
}
