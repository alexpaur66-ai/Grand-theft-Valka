using System;
using System.Collections.Generic;
using System.Globalization;
using PragueDrive;

// Renders the shipped DriveSynth through one continuous session with the
// state changes a player makes: engine load, camera, getting out, mute and
// pause. Frames change only at callback boundaries, as in the game.
// No Unity, no audio assets, no network. Deterministic.
static class Program
{
    const int Block = 1024;          // Unity's default DSP buffer, best latency setting is 256
    const double StepLimit = 2.0;    // transition step vs. the larger steady step around it
    const double EnvelopeLimit = .6; // 10 ms RMS change as a share of the louder neighbour level
    const double EnvelopeMargin = 1.5; // ... and as a multiple of the steady envelope change around it
    const double SilenceAfter = .08; // seconds from a mute or pause until exact zero is required

    static readonly List<string> failures = new();

    static bool selfTesting;

    static void Fail(string message)
    {
        failures.Add(message);
        if (!selfTesting) Console.Error.WriteLine("FAIL  " + message);
    }

    sealed class Event
    {
        public string Name;
        public int At;              // stereo frame where the new state starts
        public bool ToSilence, FromSilence, Intended;
    }

    sealed class Session
    {
        public readonly int Rate;
        public readonly List<float> Samples = new();
        public readonly List<Event> Events = new();
        public readonly List<(int from, int to)> Silent = new();
        public Session(int rate) { Rate = rate; }
        public int Frames => Samples.Count / 2;
    }

    static DriveFrame Cruise(float rpm, float throttle, float speed) => new DriveFrame {
        Rpm = rpm, Throttle = throttle, Gear = 3, Speed = speed, Volume = .8f
    };

    static void Play(DriveSynth synth, Session s, double seconds, Func<double, DriveFrame> frame, int block)
    {
        int total = (int)(seconds * s.Rate);
        var data = new float[block * 2];
        for (int done = 0; done < total; done += block)
        {
            var f = frame((double)done / s.Rate);
            synth.Render(data, 2, f);
            s.Samples.AddRange(data);
        }
    }

    // Intended events play a deliberate one-shot (the gearbox sample). They are
    // measured and listed but not judged as abrupt.
    static void Mark(Session s, string name, bool toSilence = false, bool fromSilence = false, bool intended = false) =>
        s.Events.Add(new Event { Name = name, At = s.Frames, ToSilence = toSilence, FromSilence = fromSilence, Intended = intended });

    static float Lerp(float a, float b, double t) => a + (b - a) * (float)Math.Min(1, Math.Max(0, t));

    static Session Record(int rate, int block)
    {
        var s = new Session(rate);
        var synth = new DriveSynth(rate);
        Play(synth, s, 2, _ => Cruise(2400, .25f, 14), block);
        Mark(s, "throttle to full, 2400→5200 rpm");
        Play(synth, s, 1.5, t => Cruise(Lerp(2400, 5200, t / 1.2), 1, Lerp(14, 20, t / 1.5)), block);
        Mark(s, "lift off, 5200→2600 rpm");
        Play(synth, s, 1.5, t => Cruise(Lerp(5200, 2600, t / 1.0), 0, 20), block);
        Mark(s, "chase → driver's seat");
        Play(synth, s, 1.5, _ => { var f = Cruise(2600, .3f, 20); f.Cockpit = true; return f; }, block);
        Mark(s, "driver's seat → chase");
        Play(synth, s, 1.5, _ => Cruise(2600, .3f, 20), block);
        Mark(s, "brake to a stop");
        Play(synth, s, 1.5, t => {
            var f = Cruise(Lerp(2600, 900, t / 1.2), 0, Lerp(20, 0, t / 1.2));
            f.Braking = t < 1.2;
            return f;
        }, block);
        Mark(s, "shift 3→1 while stopped", intended: true);
        Play(synth, s, 1.5, _ => { var f = Cruise(900, 0, 0); f.Gear = 1; return f; }, block);
        Mark(s, "get out, idle heard from outside");
        Play(synth, s, 2.5, t => {
            var f = Cruise(900, 0, 0);
            f.Gear = 1;
            // First footstep 0.6 s after leaving, then one every 0.5 s on pavement.
            int step = t < .6 ? 0 : 1 + (int)((t - .6) / .5);
            f.Walk = new WalkFrame { Active = true, Motor = .45f, Pan = .35f, Generation = 1, Step = step,
                                     Force = step > 0 ? .6f : 0, Surface = DriveSurfaceKind.Sidewalk };
            return f;
        }, block);
        Mark(s, "get back in");
        Play(synth, s, 1.5, _ => { var f = Cruise(900, 0, 0); f.Gear = 1; return f; }, block);
        Mark(s, "pull away");
        Play(synth, s, 1.5, t => { var f = Cruise(Lerp(900, 3000, t / 1.0), .6f, Lerp(0, 8, t / 1.5)); f.Gear = 1; return f; }, block);
        Mark(s, "shift 1→2", intended: true);
        Play(synth, s, 1.5, _ => { var f = Cruise(3000, .4f, 10); f.Gear = 2; return f; }, block);
        Mark(s, "mute (V)", toSilence: true);
        int a = s.Frames;
        Play(synth, s, 1, _ => { var f = Cruise(3000, .4f, 10); f.Gear = 2; f.Volume = 0; return f; }, block);
        s.Silent.Add((a, s.Frames));
        Mark(s, "unmute", fromSilence: true);
        Play(synth, s, 1.5, _ => { var f = Cruise(3000, .4f, 10); f.Gear = 2; return f; }, block);
        Mark(s, "pause", toSilence: true);
        a = s.Frames;
        Play(synth, s, 1, _ => { var f = Cruise(3000, .4f, 10); f.Gear = 2; f.Paused = true; return f; }, block);
        s.Silent.Add((a, s.Frames));
        Mark(s, "resume", fromSilence: true);
        Play(synth, s, 1.5, _ => { var f = Cruise(3000, .4f, 10); f.Gear = 2; return f; }, block);
        return s;
    }

    // ---- Measurements ----------------------------------------------------

    static float Step(List<float> x, int frame)
    {
        if (frame <= 0) return 0;
        return Math.Max(Math.Abs(x[2 * frame] - x[2 * frame - 2]), Math.Abs(x[2 * frame + 1] - x[2 * frame - 1]));
    }

    static float MaxStep(List<float> x, int from, int to)
    {
        float m = 0;
        for (int i = Math.Max(1, from); i < to; i++) m = Math.Max(m, Step(x, i));
        return m;
    }

    static double Rms(List<float> x, int from, int to)
    {
        double e = 0;
        for (int i = from; i < to; i++) e += x[2 * i] * x[2 * i] + x[2 * i + 1] * x[2 * i + 1];
        return Math.Sqrt(e / Math.Max(1, 2 * (to - from)));
    }

    static (double ratio, double share) Stereo(List<float> x, int from, int to)
    {
        double side = 0, mid = 0, lr = 0, ll = 0, rr = 0;
        for (int i = from; i < to; i++)
        {
            double l = x[2 * i], r = x[2 * i + 1];
            side += (l - r) * (l - r);
            mid += (l + r) * (l + r);
            lr += l * r; ll += l * l; rr += r * r;
        }
        return (Math.Sqrt(side / Math.Max(1e-30, mid)), lr / Math.Sqrt(Math.Max(1e-30, ll * rr)));
    }

    // Largest change between consecutive 10 ms RMS windows, relative to the louder
    // window. A 26 ms linear fade gives about 0.4. A hard cut gives 1.
    static double Envelope(List<float> x, int rate, int from, int to)
    {
        int w = rate / 100;
        double worst = 0, last = -1;
        for (int i = from; i + w <= to; i += w)
        {
            double r = Rms(x, i, i + w);
            if (last >= 0 && Math.Max(r, last) > 1e-4) worst = Math.Max(worst, Math.Abs(r - last) / Math.Max(r, last));
            last = r;
        }
        return worst;
    }

    sealed class Verdict
    {
        public string Name;
        public double Fade = double.NaN;
        public double StepRatio, Envelope, SteadyEnvelope, RmsBefore, RmsAfter;
        public bool Abrupt, Intended, ToSilence;
    }

    static Verdict Judge(Session s, Event e, Event next)
    {
        int r = s.Rate;
        int before0 = Math.Max(1, e.At - r), before1 = e.At - r / 10;
        int win0 = e.At - r / 20, win1 = e.At + (int)(.3 * r);
        int after0 = e.At + r / 2, after1 = Math.Min(next?.At ?? s.Frames, e.At + r);
        if (after1 <= after0) { after0 = win1; after1 = Math.Min(next?.At ?? s.Frames, win1 + r / 5); }
        float steadyBefore = MaxStep(s.Samples, before0, before1);
        float steadyAfter = MaxStep(s.Samples, after0, after1);
        float steady = Math.Max(steadyBefore, steadyAfter);
        float inWindow = MaxStep(s.Samples, win0, win1);
        var v = new Verdict {
            Name = e.Name,
            Intended = e.Intended,
            ToSilence = e.ToSilence,
            StepRatio = steady > 0 ? inWindow / steady : (inWindow > 0 ? double.PositiveInfinity : 0),
            Envelope = Envelope(s.Samples, r, win0, win1),
            SteadyEnvelope = Math.Max(Envelope(s.Samples, r, before0, before1), Envelope(s.Samples, r, after0, after1)),
            RmsBefore = Rms(s.Samples, before0, before1),
            RmsAfter = Rms(s.Samples, after0, after1)
        };
        // Into or out of silence the envelope must move, so only the step test applies there.
        v.Abrupt = !e.Intended && (v.StepRatio > StepLimit ||
            (!e.ToSilence && !e.FromSilence && v.Envelope > EnvelopeLimit && v.Envelope > EnvelopeMargin * v.SteadyEnvelope));
        return v;
    }

    static List<Verdict> Analyse(Session s, string label, bool print)
    {
        var verdicts = new List<Verdict>();
        // Finite output and clipping over the whole session.
        float peak = 0;
        int nonFinite = 0;
        foreach (float v in s.Samples)
        {
            if (!float.IsFinite(v)) nonFinite++;
            else peak = Math.Max(peak, Math.Abs(v));
        }
        if (nonFinite > 0) Fail($"{label}: {nonFinite} non-finite samples");
        if (peak >= 1) Fail($"{label}: peak {peak:F3} clips");

        // Stale sound: exact zero from shortly after mute or pause until the state ends.
        foreach (var (from, to) in s.Silent)
        {
            int start = from + (int)(SilenceAfter * s.Rate);
            int lastNonZero = -1;
            for (int i = from; i < to; i++)
                if (s.Samples[2 * i] != 0 || s.Samples[2 * i + 1] != 0) lastNonZero = i;
            if (lastNonZero >= start)
                Fail($"{label}: sound {1000.0 * (lastNonZero - from) / s.Rate:F1} ms into a muted span");
            if (print) Console.WriteLine($"  silent span at {from / (double)s.Rate:F2} s: last non-zero sample after {(lastNonZero < from ? 0 : 1000.0 * (lastNonZero - from) / s.Rate):F1} ms");
        }

        for (int i = 0; i < s.Events.Count; i++)
        {
            var e = s.Events[i];
            var v = Judge(s, e, i + 1 < s.Events.Count ? s.Events[i + 1] : null);
            verdicts.Add(v);
            if (e.ToSilence)
            {
                // A mute or pause must fade, not cut. The gate needs about 19 ms at this volume.
                int last = e.At - 1;
                for (int k = e.At; k < e.At + s.Rate / 10; k++)
                    if (s.Samples[2 * k] != 0 || s.Samples[2 * k + 1] != 0) last = k;
                double fade = 1000.0 * (last + 1 - e.At) / s.Rate;
                v.Fade = fade;
                if (fade < 5) Fail($"{label}: {e.Name} cuts instead of fading ({fade:F1} ms)");
            }
            if (e.FromSilence)
            {
                // A resume must fade in, not replay held state at full level: the first
                // 10 ms stay well below the steady level that follows.
                double head = Rms(s.Samples, e.At, e.At + s.Rate / 100);
                v.Fade = head / Math.Max(1e-12, v.RmsAfter);
                if (head > .6 * v.RmsAfter) Fail($"{label}: {e.Name} starts at {Db(head)}, near the steady {Db(v.RmsAfter)}");
            }
            if (v.Abrupt) Fail($"{label}: abrupt '{e.Name}' (step ×{v.StepRatio:F2}, envelope {v.Envelope:F2})");
        }

        var (side, corr) = Stereo(s.Samples, 0, s.Events[0].At);
        if (side < .02) Fail($"{label}: driving output is effectively mono");
        if (print)
        {
            Console.WriteLine($"  peak {peak:F3} ({20 * Math.Log10(peak):F1} dBFS), non-finite {nonFinite}, stereo side/mid {side:F3}, L/R correlation {corr:F3}");
            Console.WriteLine("  | Transition | Judged | Step ratio | 10 ms envelope (steady) | RMS before | RMS after | Fade |");
            Console.WriteLine("  | --- | --- | --- | --- | --- | --- | --- |");
            foreach (var v in verdicts)
                Console.WriteLine($"  | {v.Name} | {(v.Intended ? "one-shot, listed only" : "yes")} | {v.StepRatio:F2} | {v.Envelope:F2} ({v.SteadyEnvelope:F2}) | {Db(v.RmsBefore)} | {Db(v.RmsAfter)} | {FadeText(v)} |");
        }
        return verdicts;
    }

    static string FadeText(Verdict v) =>
        double.IsNaN(v.Fade) ? "" : v.ToSilence ? $"{v.Fade:F1} ms to zero" : $"first 10 ms at {100 * v.Fade:F0} % of steady";

    static string Db(double rms) => rms > 0 ? $"{20 * Math.Log10(rms):F1} dB" : "silent";

    // ---- Verification of the detectors themselves -----------------------

    static void SelfTest(Session clean)
    {
        selfTesting = true;
        int saved = failures.Count;
        var quiet = new List<string>();
        // Whatever the undamaged recording reports is not credited to an injected fault.
        Analyse(clean, "self-test", false);
        var baseline = new HashSet<string>(failures.GetRange(saved, failures.Count - saved));
        failures.RemoveRange(saved, failures.Count - saved);

        Session Copy()
        {
            var c = new Session(clean.Rate);
            c.Samples.AddRange(clean.Samples);
            c.Events.AddRange(clean.Events);
            c.Silent.AddRange(clean.Silent);
            return c;
        }

        bool Detects(string what, Action<Session> damage)
        {
            var c = Copy();
            damage(c);
            int before = failures.Count;
            Analyse(c, "self-test", false);
            bool caught = false;
            for (int k = before; k < failures.Count; k++) caught |= !baseline.Contains(failures[k]);
            failures.RemoveRange(before, failures.Count - before);
            Console.WriteLine($"  {(caught ? "caught" : "MISSED")}  {what}");
            if (!caught) quiet.Add(what);
            return caught;
        }

        var pull = clean.Events.Find(e => e.Name == "chase → driver's seat");
        var mute = clean.Events.Find(e => e.ToSilence);
        var resume = clean.Events.FindLast(e => e.FromSilence);
        int r = clean.Rate;

        Detects("hard cut to zero at a camera change", c => {
            for (int i = pull.At; i < pull.At + r / 50; i++) c.Samples[2 * i] = c.Samples[2 * i + 1] = 0;
        });
        Detects("0.25 step offset at a camera change", c => {
            for (int i = pull.At; i < pull.At + r / 5; i++) { c.Samples[2 * i] += .25f; c.Samples[2 * i + 1] += .25f; }
        });
        Detects("instant mute without fade", c => {
            for (int i = mute.At; i < mute.At + r / 10; i++) c.Samples[2 * i] = c.Samples[2 * i + 1] = 0;
        });
        Detects("one stale block 200 ms into a mute", c => {
            int at = mute.At + r / 5;
            for (int i = at; i < at + Block; i++) { c.Samples[2 * i] = clean.Samples[2 * (i - r)]; c.Samples[2 * i + 1] = clean.Samples[2 * (i - r) + 1]; }
        });
        Detects("resume at full level", c => {
            for (int i = resume.At; i < resume.At + r / 100; i++) { c.Samples[2 * i] = clean.Samples[2 * (i + r / 2)]; c.Samples[2 * i + 1] = clean.Samples[2 * (i + r / 2) + 1]; }
        });
        Detects("single NaN", c => c.Samples[c.Samples.Count / 2] = float.NaN);
        Detects("one clipped sample", c => c.Samples[c.Samples.Count / 3] = 1.0f);
        Detects("mono collapse", c => {
            for (int i = 0; i < c.Frames; i++) c.Samples[2 * i + 1] = c.Samples[2 * i];
        });
        Detects("+12 dB jump at a camera change", c => {
            for (int i = pull.At; i < pull.At + r / 5; i++) { c.Samples[2 * i] *= 4; c.Samples[2 * i + 1] *= 4; }
        });

        selfTesting = false;
        if (failures.Count != saved) throw new InvalidOperationException("self-test leaked failures");
        foreach (var q in quiet) Fail("detector missed: " + q);
    }

    static int Main()
    {
        CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
        foreach (int rate in new[] { 44100, 48000 })
        foreach (int block in new[] { Block, 256 })
        {
            string label = $"{rate} Hz, {block}-frame callbacks";
            Console.WriteLine(label);
            var s = Record(rate, block);
            Analyse(s, label, true);
            if (block == Block)
            {
                Console.WriteLine("  detector self-test on this recording:");
                SelfTest(s);
            }
            // The same input must give the same output.
            var again = Record(rate, block);
            bool same = again.Samples.Count == s.Samples.Count;
            for (int i = 0; same && i < s.Samples.Count; i++) same = again.Samples[i] == s.Samples[i];
            if (!same) Fail($"{label}: two renders differ");
            Console.WriteLine();
        }
        Console.WriteLine($"{failures.Count} failures");
        return failures.Count == 0 ? 0 : 1;
    }
}
