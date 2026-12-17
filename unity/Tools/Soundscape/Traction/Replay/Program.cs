using System;
using System.Collections.Generic;
using System.IO;
using PragueDrive;

// Offline replay of the procedural tram traction layer.
//   dotnet run -c Release --project unity/Tools/Soundscape/Traction/Replay
//   ... -- --wav --out DIR    writes old and new layer WAVs of one stop cycle
// Also renders both street coaches through the game mixer when the
// checkout has the historical patch or the shipped integration.
static class Program
{
    static int failures, checks;

    static void Check(bool ok, string message)
    {
        ++checks;
        if (!ok) { ++failures; Console.WriteLine("FAIL  " + message); }
    }

    // StreetTram's game constants (Transit/StreetTram.cs).
    const float Accel = 1.18f, Brake = 1.5f, Limit = 12f;

    enum Phase { Stand, Depart, Cruise, Coast, Regen, Stopped }

    // One stop-to-stop cycle on a simulated game clock: departure at the game
    // acceleration up to 12 m/s, 5 s cruise, 4 s unpowered coast at
    // −0.3 m/s² (StreetTram has no coast state; this exercises the layer),
    // braking at the game deceleration with Braking set, then standing.
    static (float speed, bool braking, Phase phase) Coach(double t)
    {
        double t1 = 1, t2 = t1 + Limit / Accel, t3 = t2 + 5, t4 = t3 + 4;
        double vCoast = Limit - .3 * 4, t5 = t4 + vCoast / Brake;
        if (t < t1) return (0, false, Phase.Stand);
        if (t < t2) return ((float)((t - t1) * Accel), false, Phase.Depart);
        if (t < t3) return (Limit, false, Phase.Cruise);
        if (t < t4) return ((float)(Limit - .3 * (t - t3)), false, Phase.Coast);
        if (t < t5) return ((float)(vCoast - Brake * (t - t4)), true, Phase.Regen);
        return (0, true, Phase.Stopped);
    }

    static double CycleSeconds => 1 + Limit / Accel + 5 + 4 + (Limit - 1.2) / Brake + 1.5;

    // Copy of the replaced exterior hum, for comparison only.
    sealed class OldHum
    {
        readonly float dt; double drive, wheel;
        public OldHum(int rate) { dt = 1f / rate; }
        public float Next(float speed)
        {
            float motion = Math.Clamp(speed / 12, 0, 1);
            float turn = Tone(ref wheel, speed / 2.15f);
            return MathF.Sqrt(motion) * .041f * Tone(ref drive, 67 + 32 * speed + .6f * turn) * (1 + .17f * turn);
        }
        float Tone(ref double p, float hz) { p += dt * hz; p -= (int)p; return MathF.Sin((float)p * 2 * MathF.PI); }
    }

    struct Run
    {
        public float[] New, Old, Effort;
        public Phase[] Phases;
    }

    // Game updates at gameHz publish the coach speed; the audio side eases
    // it with the mixer's 37 ms "mid" constant, as TramVoice.MixBody does.
    static Run Render(int rate, double gameHz, bool keep = true)
    {
        int n = (int)(CycleSeconds * rate);
        var run = new Run { New = new float[n], Old = new float[n], Effort = new float[n], Phases = new Phase[n] };
        var layer = new TramTraction(rate);
        var old = new OldHum(rate);
        float mid = 1 - MathF.Exp(-1f / rate / .037f);
        float eased = 0;
        double nextTick = 0;
        (float speed, bool braking, Phase phase) state = default;
        for (int i = 0; i < n; ++i)
        {
            double t = (double)i / rate;
            if (t >= nextTick) { state = Coach(nextTick); nextTick += 1 / gameHz; }
            eased += mid * (state.speed - eased);
            run.New[i] = layer.Next(eased, state.braking);
            run.Old[i] = old.Next(eased);
            run.Effort[i] = layer.Effort;
            run.Phases[i] = state.phase;
        }
        return run;
    }

    static double Db(double x) => 20 * Math.Log10(Math.Max(1e-12, x));

    static void Main(string[] args)
    {
        if (args.Length == 2 && args[0] == "--journey")
        {
            using var journey = new LiveRoute(args[1]);
            journey.Run();
            return;
        }
        string outDir = null;
        bool wav = false;
        for (int i = 0; i < args.Length; ++i)
        {
            if (args[i] == "--wav") wav = true;
            else if (args[i] == "--out" && i + 1 < args.Length) outDir = args[++i];
        }

        const int rate = 48000;
        var reference = Render(rate, 60);
        Console.WriteLine("Phase     effort  new RMS dBFS  old RMS dBFS   (layer alone, 48 kHz, 60 Hz game clock)");
        var phaseRms = new Dictionary<Phase, (double n, double o, double e, int c)>();
        for (int i = 0; i < reference.New.Length; ++i)
        {
            var p = reference.Phases[i];
            phaseRms.TryGetValue(p, out var acc);
            phaseRms[p] = (acc.n + reference.New[i] * reference.New[i], acc.o + reference.Old[i] * reference.Old[i],
                           acc.e + reference.Effort[i], acc.c + 1);
        }
        foreach (var kv in phaseRms)
        {
            var (n, o, e, c) = kv.Value;
            Console.WriteLine($"{kv.Key,-8} {e / c,7:F2}  {Db(Math.Sqrt(n / c)),12:F1}  {Db(Math.Sqrt(o / c)),12:F1}");
        }
        double Rms(Phase p, bool fresh) { var a = phaseRms[p]; return Math.Sqrt((fresh ? a.n : a.o) / a.c); }
        double Eff(Phase p) => phaseRms[p].e / phaseRms[p].c;
        Check(Eff(Phase.Depart) > .75, $"Departure effort too low ({Eff(Phase.Depart):F2})");
        Check(Eff(Phase.Cruise) > .15 && Eff(Phase.Cruise) < .4, "Cruise should draw a light current");
        Check(Eff(Phase.Coast) < .1 && Eff(Phase.Coast) > -.05, $"Coast should cut the current ({Eff(Phase.Coast):F2})");
        Check(Eff(Phase.Regen) < -.4, $"Braking should regenerate ({Eff(Phase.Regen):F2})");
        Check(Rms(Phase.Stand, true) == 0 && Rms(Phase.Stopped, true) < 1e-4, "A standing coach must stay silent");
        Check(Rms(Phase.Depart, true) > 2 * Rms(Phase.Coast, true), "Departure must be clearly louder than coasting");
        Check(Rms(Phase.Regen, true) > 1.5 * Rms(Phase.Coast, true), "Electric braking must be audible over coasting");
        // The old hum depends on speed only, so coasting and cruising differ
        // only by the 12 → 10.8 m/s drop.
        Console.WriteLine($"Old hum coast/cruise {Db(Rms(Phase.Coast, false) / Rms(Phase.Cruise, false)):+0.0;-0.0} dB, " +
                          $"new {Db(Rms(Phase.Coast, true) / Rms(Phase.Cruise, true)):+0.0;-0.0} dB");

        // Peaks.
        float peak = 0, oldPeak = 0, step = 0;
        for (int i = 0; i < reference.New.Length; ++i)
        {
            peak = Math.Max(peak, Math.Abs(reference.New[i]));
            oldPeak = Math.Max(oldPeak, Math.Abs(reference.Old[i]));
            if (i > 0) step = Math.Max(step, Math.Abs(reference.New[i] - reference.New[i - 1]));
        }
        Console.WriteLine($"Layer peak {Db(peak):F1} dBFS (old hum {Db(oldPeak):F1}), max sample step {step:F4}");
        Check(peak < .09f, "Layer peak above the old hum budget");

        // Effort trajectory at other game rates and device rates.
        foreach (double hz in new[] { 30.0, 144.0 })
        {
            var other = Render(rate, hz);
            double worst = 0;
            for (int i = 0; i < other.Effort.Length; ++i)
                worst = Math.Max(worst, Math.Abs(other.Effort[i] - reference.Effort[i]));
            Console.WriteLine($"{hz,5} Hz game clock: max effort difference from 60 Hz {worst:F3}");
            Check(worst < .12, $"Effort depends on the game rate at {hz} Hz ({worst:F3})");
        }
        foreach (int device in new[] { 44100, 96000 })
        {
            var other = Render(device, 60);
            double worst = 0;
            for (int i = 0; i < other.Effort.Length; i += 7)
            {
                int j = (int)((long)i * rate / device);
                if (j < reference.Effort.Length) worst = Math.Max(worst, Math.Abs(other.Effort[i] - reference.Effort[j]));
            }
            Console.WriteLine($"{device,6} Hz device: max effort difference from 48 kHz {worst:F3}");
            Check(worst < .05, $"Effort depends on the device rate at {device} Hz");
        }

        // Phase restart: reset while motoring at 8 m/s, as a relocation does.
        {
            var layer = new TramTraction(rate);
            for (int i = 0; i < rate; ++i) layer.Next(Math.Min(8, i * Accel / rate * 1f), false);
            layer.Reset();
            float first = layer.Next(8, false);
            float rampStep = Math.Abs(first);
            float prev = first;
            for (int i = 1; i < rate / 100; ++i) { float s = layer.Next(8, false); rampStep = Math.Max(rampStep, Math.Abs(s - prev)); prev = s; }
            Console.WriteLine($"Reset at 8 m/s: first sample {first:F5}, max step in 10 ms {rampStep:F5}");
            Check(rampStep < .01f, "Reset restarts with a click");
        }

        // Allocation and cost.
        {
            var layer = new TramTraction(rate);
            var sw = new System.Diagnostics.Stopwatch();
            long before = GC.GetAllocatedBytesForCurrentThread();
            sw.Start();
            float sink = 0;
            int samples = rate * 60;
            for (int i = 0; i < samples; ++i) sink += layer.Next(6 + 6 * MathF.Sin(i * 1e-4f), (i / rate) % 7 == 0);
            sw.Stop();
            long bytes = GC.GetAllocatedBytesForCurrentThread() - before;
            Console.WriteLine($"60 s of one layer: {sw.Elapsed.TotalMilliseconds:F0} ms on this machine " +
                              $"({sw.Elapsed.TotalMilliseconds * 1e6 / samples:F1} ns/sample, not a hardware budget), {bytes} B allocated, sink {sink:F1}");
            Check(bytes == 0, "Layer allocated");
        }

        // Tone positions at a few speeds (authored, for the README table).
        foreach (float v in new[] { 1f, 4f, 8f, 12f, 18f })
        {
            float fs = v / 2.15f * 7 * 2;
            Console.WriteLine($"{v,4} m/s: stator {fs,6:F1} Hz, carrier sidebands {1150 - 2 * fs,6:F0}/{1150 + 2 * fs,6:F0} Hz, gear mesh {v / 2.15f * 7 * 17,6:F0} Hz");
        }

        if (wav && outDir != null)
        {
            Directory.CreateDirectory(outDir);
            WriteWav(Path.Combine(outDir, "traction-old.wav"), reference.Old, rate, 8);
            WriteWav(Path.Combine(outDir, "traction-new.wav"), reference.New, rate, 8);
            Console.WriteLine($"Wrote traction-old.wav and traction-new.wav (+18 dB) to {outDir}");
        }

#if TRACTION_PATCHED || TRACTION_LIVE
        GameMixer.Run(Check);
#else
        Console.WriteLine("Using the reference checkout's original game mixer. Pass --journey DIR to render it.");
#endif
        Console.WriteLine(failures == 0 ? $"All {checks} traction checks passed" : $"{failures} of {checks} checks failed");
        Environment.Exit(failures == 0 ? 0 : 1);
    }

    static byte[] Ascii(string s) => System.Text.Encoding.ASCII.GetBytes(s);

    static void WriteWav(string path, float[] mono, int rate, float gain)
    {
        using var w = new BinaryWriter(File.Create(path));
        int bytes = mono.Length * 2;
        w.Write(Ascii("RIFF")); w.Write(36 + bytes); w.Write(Ascii("WAVEfmt "));
        w.Write(16); w.Write((short)1); w.Write((short)1); w.Write(rate); w.Write(rate * 2); w.Write((short)2); w.Write((short)16);
        w.Write(Ascii("data")); w.Write(bytes);
        foreach (float s in mono) w.Write((short)Math.Clamp(s * gain * 32767, -32767, 32767));
    }
}
