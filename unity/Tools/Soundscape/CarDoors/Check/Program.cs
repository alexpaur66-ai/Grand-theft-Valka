using System;
using System.Collections.Generic;
using System.IO;
using System.Security.Cryptography;
using PragueDrive;

// Offline checks for CarDoorSound (tasks 446-448). Door openings come from the
// production GtDoorMotion stepped at the game rate, published once per game
// frame and read by audio blocks of another length, as in the game.
static class Program
{
    static int failures, passes;
    static readonly List<string> report = new List<string>();

    static void Check(bool ok, string message)
    {
        Console.WriteLine((ok ? "PASS " : "FAIL ") + message);
        if (ok) passes++; else failures++;
    }

    static void Note(string key, double value)
    {
        report.Add($"{key},{value:G6}");
        Console.WriteLine($"     {key} = {value:G6}");
    }

    // A swing history: per game frame (left, right) openings.
    sealed class History
    {
        public readonly List<(float l, float r)> Frames = new List<(float, float)>();
        public int Fps;
        public float Seconds => Frames.Count / (float)Fps;
        public (float, float) At(float t) => Frames[Math.Min(Frames.Count - 1, (int)MathF.Floor(t * Fps))];
    }

    // Script: a list of (seconds, action). Actions drive GtDoorMotion exactly as PragueGame does.
    static History Swing(int fps, float seconds, Func<float, (bool beside, float room, int toggle, int stepOut)> script, bool right = false)
    {
        var m = new GtDoorMotion();
        var h = new History { Fps = fps };
        float dt = 1f / fps;
        for (int i = 0; i < (int)(seconds * fps); i++)
        {
            var (beside, room, toggle, stepOut) = script(i * dt);
            if (stepOut == 1) m.StepOut(right, room);
            if (toggle == 1) m.Toggle(right, room);
            m.Step(dt, beside, room);
            h.Frames.Add(m.Right ? (0f, m.Open) : (m.Open, 0f));
        }
        return h;
    }

    static bool Near(float t, float at, float fps) => t >= at && t < at + 1f / fps;

    // Histories used throughout. All from GtDoorMotion.
    static Dictionary<string, History> Histories(int fps)
    {
        var d = new Dictionary<string, History>();
        // Step out: brief automatic swing and close.
        d["stepout"] = Swing(fps, 2.5f, t => (true, 1, 0, Near(t, .3f, fps) ? 1 : 0));
        // E holds the door open, E again releases it after 1.5 s.
        d["hold"] = Swing(fps, 3.5f, t => (true, 1, Near(t, .3f, fps) || Near(t, 1.8f, fps) ? 1 : 0, 0));
        // Kerb or wall beside: only 38 % of the arc is free.
        d["obstructed"] = Swing(fps, 3.0f, t => (true, .38f, Near(t, .3f, fps) || Near(t, 1.6f, fps) ? 1 : 0, 0));
        // A passer-by takes the arc mid-swing: the room drops to 0.2, then frees.
        d["passerby"] = Swing(fps, 3.0f, t => (true, t > .55f && t < 1.2f ? .2f : 1, Near(t, .3f, fps) || Near(t, 2f, fps) ? 1 : 0, 0));
        // Reversal: released at 0.6 open while still opening, grabbed again while closing.
        d["reverse"] = Swing(fps, 3.0f, t => (true, 1, Near(t, .3f, fps) || Near(t, .62f, fps) || Near(t, .82f, fps) || Near(t, 1.6f, fps) ? 1 : 0, 0));
        // Partial hold: walks away (not beside) while open, so it closes; then re-entry.
        d["reentry"] = Swing(fps, 4.0f, t => (!(t > 1.2f && t < 1.3f), 1, Near(t, .3f, fps) || Near(t, 2.2f, fps) || Near(t, 3.2f, fps) ? 1 : 0, 0));
        return d;
    }

    static GtDoorListener Ear(CarDoorBody body, float l, float r, bool inside)
    {
        // Outside: standing 1.3 m left of the left door, by the hinge line. Inside: driver's eye.
        float lx = inside ? -.36f : -2.1f, lz = inside ? -.1f : .2f;
        return CarDoorListener.At(body, l, r, 0, 0, 0, lx, lz, 1, 0);
    }

    static float[] RenderCar(CarDoorSound s, CarDoorBody body, History h, int rate, int block, bool inside,
        Func<float, float> gainAt = null, Func<float, bool> pausedAt = null, Func<float, CarDoorBody> bodyAt = null)
    {
        int total = (int)(h.Seconds * rate);
        var output = new float[total * 2];
        var buffer = new float[block * 2];
        for (int start = 0; start < total; start += block)
        {
            float t = start / (float)rate;
            var (l, r) = h.At(t);
            var b = bodyAt != null ? bodyAt(t) : body;
            Array.Clear(buffer, 0, buffer.Length);
            s.MixInto(buffer, 2, Ear(b, l, r, inside), b, gainAt != null ? gainAt(t) : 1, inside ? 1 : 0, pausedAt != null && pausedAt(t));
            Array.Copy(buffer, 0, output, start * 2, Math.Min(buffer.Length, (total - start) * 2));
        }
        return output;
    }

    static float[] RenderGt(GtDoorSound s, History h, int rate, int block, bool inside,
        Func<float, float> gainAt = null, Func<float, bool> pausedAt = null)
    {
        int total = (int)(h.Seconds * rate);
        var output = new float[total * 2];
        var buffer = new float[block * 2];
        for (int start = 0; start < total; start += block)
        {
            float t = start / (float)rate;
            var (l, r) = h.At(t);
            float lx = inside ? -.36f : -2.1f, lz = inside ? -.1f : .2f;
            Array.Clear(buffer, 0, buffer.Length);
            s.Mix(buffer, 2, GtDoorListener.At(l, r, 0, 0, 0, lx, lz, 1, 0), gainAt != null ? gainAt(t) : 1, inside ? 1 : 0, pausedAt != null && pausedAt(t));
            Array.Copy(buffer, 0, output, start * 2, Math.Min(buffer.Length, (total - start) * 2));
        }
        return output;
    }

    static bool BitEqual(float[] a, float[] b)
    {
        if (a.Length != b.Length) return false;
        for (int i = 0; i < a.Length; i++) if (BitConverter.SingleToInt32Bits(a[i]) != BitConverter.SingleToInt32Bits(b[i])) return false;
        return true;
    }

    static float Peak(float[] a, int from = 0, int to = -1)
    {
        if (to < 0) to = a.Length;
        float p = 0;
        for (int i = from; i < to; i++) p = Math.Max(p, Math.Abs(a[i]));
        return p;
    }

    static double Rms(float[] a, int from = 0, int to = -1)
    {
        if (to < 0) to = a.Length;
        double s = 0; int n = 0;
        for (int i = from; i < to; i++) { s += a[i] * (double)a[i]; n++; }
        return n == 0 ? 0 : Math.Sqrt(s / n);
    }

    // Rising edges of the 2 ms peak envelope through 30 % of the clip peak,
    // at least 15 ms apart: the distinct audible events.
    static List<double> Onsets(float[] a, int rate, float relative = .3f)
    {
        float top = Peak(a);
        int w = Math.Max(1, rate / 500);
        var on = new List<double>();
        bool above = false; double last = -1;
        for (int i = 0; i + 2 * w <= a.Length; i += 2 * w)
        {
            float p = Peak(a, i, i + 2 * w);
            bool now = p > relative * top;
            double t = i / 2.0 / rate;
            if (now && !above && (last < 0 || t - last > .015)) { on.Add(t); last = t; }
            above = now;
        }
        return on;
    }

    // Seconds for the 5 ms RMS envelope to fall 40 dB from its peak after the onset at `from`.
    static double Decay40(float[] a, int rate, double from)
    {
        int w = rate / 200, start = (int)(from * rate) * 2;
        double top = 0; int topAt = start;
        for (int i = start; i + 2 * w <= Math.Min(a.Length, start + rate / 5 * 2); i += 2 * w)
        { double r = Rms(a, i, i + 2 * w); if (r > top) { top = r; topAt = i; } }
        for (int i = topAt; i + 2 * w <= a.Length; i += 2 * w)
            if (Rms(a, i, i + 2 * w) < top * .01) return (i - start) / 2.0 / rate;
        return double.NaN;
    }

    // Spectral centroid by zero-crossing proxy: mean frequency from a 1st-difference / signal energy ratio.
    static double Brightness(float[] a, int rate, int from, int to)
    {
        double e = 0, d = 0;
        for (int i = from + 2; i < to; i += 2)
        {
            double x = .5 * (a[i] + a[i + 1]), p = .5 * (a[i - 2] + a[i - 1]);
            e += x * x; d += (x - p) * (x - p);
        }
        return e == 0 ? 0 : rate / (2 * Math.PI) * Math.Sqrt(d / e);
    }

    static float MaxStep(float[] a, int from, int to)
    {
        float m = 0;
        for (int i = Math.Max(2, from); i < to; i++) m = Math.Max(m, Math.Abs(a[i] - a[i - 2]));
        return m;
    }

    static void WriteWav(string path, float[] stereo, int rate, float scale)
    {
        using var w = new BinaryWriter(File.Create(path));
        int n = stereo.Length;
        w.Write(new[] { (byte)'R', (byte)'I', (byte)'F', (byte)'F' }); w.Write(36 + n * 2);
        w.Write(new[] { (byte)'W', (byte)'A', (byte)'V', (byte)'E', (byte)'f', (byte)'m', (byte)'t', (byte)' ' });
        w.Write(16); w.Write((short)1); w.Write((short)2); w.Write(rate); w.Write(rate * 4); w.Write((short)4); w.Write((short)16);
        w.Write(new[] { (byte)'d', (byte)'a', (byte)'t', (byte)'a' }); w.Write(n * 2);
        foreach (var v in stereo) w.Write((short)Math.Clamp(Math.Round(v * scale * 32767), -32768, 32767));
    }

    public static int Main(string[] args)
    {
        string clipDir = args.Length > 0 ? args[0] : null;
        if (Environment.GetEnvironmentVariable("CD_DIAG") == "norattle") CarDoorVoicing.Saloon.Rattle = 0;
        if (Environment.GetEnvironmentVariable("CD_DIAG") == "nosqueak") CarDoorVoicing.Saloon.Squeak = 0;
        var bodies = new[] { CarDoorBody.Gt, CarDoorBody.Crossover, CarDoorBody.Saloon };

        // 1. GT reference: bit for bit against production GtDoorSound.
        int compared = 0; bool allEqual = true;
        foreach (int fps in new[] { 30, 60, 144 })
            foreach (var (name, h) in Histories(fps))
                foreach (int rate in new[] { 44100, 48000 })
                    foreach (int block in new[] { 256, 1024 })
                        foreach (bool inside in new[] { false, true })
                        {
                            Func<float, float> g = t => t > 1.0f && t < 1.1f ? 0 : 1;   // mute blip
                            Func<float, bool> p = t => t > 2.0f && t < 2.2f;             // pause
                            var a = RenderGt(new GtDoorSound(rate), h, rate, block, inside, g, p);
                            var b = RenderCar(new CarDoorSound(rate), CarDoorBody.Gt, h, rate, block, inside, g, p);
                            allEqual &= BitEqual(a, b); compared += a.Length;
                        }
        Check(allEqual, $"GT voicing bit-identical to production GtDoorSound: {compared:N0} samples, 6 swing histories x 30/60/144 Hz x 44.1/48 kHz x 256/1024 blocks x outside/inside, with mute and pause");
        bool ears = true;
        var rnd = new Random(7);
        for (int i = 0; i < 2000; i++)
        {
            float l = (float)rnd.NextDouble(), r = (float)rnd.NextDouble(), x = (float)(rnd.NextDouble() * 40 - 20), z = (float)(rnd.NextDouble() * 40 - 20);
            float yaw = (float)(rnd.NextDouble() * 360), lx = (float)(rnd.NextDouble() * 20 - 10), lz = (float)(rnd.NextDouble() * 20 - 10);
            foreach (bool cross in new[] { false, true })
            {
                var a = GtDoorListener.At(l, r, x, z, yaw, lx, lz, 1, 0, cross);
                var b = CarDoorListener.At(cross ? CarDoorBody.Crossover : CarDoorBody.Gt, l, r, x, z, yaw, lx, lz, 1, 0);
                ears &= a.Equals(b);
            }
        }
        Check(ears, "GT and crossover listeners identical to GtDoorListener.At over 2,000 random poses");

        // 2. Identities: open, hold, firm shut; outside on foot.
        int R = 48000;
        var stepout = Histories(60)["hold"];
        var shut = new Dictionary<CarDoorBody, float[]>();
        foreach (var b in bodies) shut[b] = RenderCar(new CarDoorSound(R), b, stepout, R, 512, false);
        // Find the shut: last onset cluster after 1.8 s release.
        var gap = new Dictionary<CarDoorBody, double>();
        foreach (var b in bodies)
        {
            var seg = shut[b][(int)(2.0 * R * 2)..];
            var on = Onsets(seg, R, .25f);
            // Latch clacks: onsets of the sample-to-sample difference, which favours the metal over the thump.
            var hp = new float[seg.Length];
            for (int i = 2; i < seg.Length; i++) hp[i] = seg[i] - seg[i - 2];
            var clacks = Onsets(hp, R, .3f);
            gap[b] = clacks.Count >= 2 ? clacks[1] - clacks[0] : double.NaN;
            Note($"{b}.shut_onsets", on.Count);
            Note($"{b}.catch_gap_ms", 1000 * gap[b]);
            Note($"{b}.shut_decay40_ms", 1000 * Decay40(seg, R, on.Count > 0 ? on[0] : 0));
            Note($"{b}.shut_brightness_hz", Brightness(seg, R, 0, seg.Length));
            var open = shut[b][(int)(.3 * R * 2)..(int)(1.2 * R * 2)];
            Note($"{b}.open_rms_db", 20 * Math.Log10(Rms(open) + 1e-12));
            Note($"{b}.shut_peak_dbfs_gain1.65", 20 * Math.Log10(1.65 * Peak(seg) + 1e-12));
        }
        Check(gap[CarDoorBody.Saloon] > gap[CarDoorBody.Gt] + .015 && gap[CarDoorBody.Gt] > gap[CarDoorBody.Crossover],
            $"two-stage latch spacing differs: saloon {1000 * gap[CarDoorBody.Saloon]:F0} ms, GT {1000 * gap[CarDoorBody.Gt]:F0} ms, crossover {1000 * gap[CarDoorBody.Crossover]:F0} ms");
        // Hinge squeak at a slow swing: saloon only.
        var slow = new History { Fps = 60 };
        for (int i = 0; i < 180; i++) slow.Frames.Add((Math.Min(1, i / 150f) * .9f + .05f * (i > 0 ? 1 : 0), 0));
        var squeak = new Dictionary<CarDoorBody, double>();
        foreach (var b in bodies)
        {
            var a = RenderCar(new CarDoorSound(R), b, slow, R, 512, false);
            squeak[b] = Rms(a, (int)(.6 * R * 2), (int)(2.4 * R * 2));
            Note($"{b}.slow_swing_hinge_rms_db", 20 * Math.Log10(squeak[b] + 1e-12));
        }
        Check(squeak[CarDoorBody.Saloon] > 2 * squeak[CarDoorBody.Gt], $"slow-swing hinge: saloon {20 * Math.Log10(squeak[CarDoorBody.Saloon] / squeak[CarDoorBody.Gt]):F1} dB over GT");

        // 3. Swing histories per car: no stale repeats while held, re-entry re-triggers, renders repeat exactly.
        foreach (var b in bodies)
            foreach (var (name, h) in Histories(60))
            {
                var a = RenderCar(new CarDoorSound(R), b, h, R, 512, false);
                var a2 = RenderCar(new CarDoorSound(R), b, h, R, 512, false);
                bool finite = true; foreach (var v in a) finite &= float.IsFinite(v);
                Check(BitEqual(a, a2) && finite, $"{b} {name}: deterministic and finite, peak {20 * Math.Log10(1.65 * Peak(a) + 1e-12):F1} dBFS at mixer gain 1.65");
            }
        foreach (var b in bodies)
        {
            // Held fully open from 1.2 s to 1.8 s: nothing after the full-open tick rings out.
            var h = Histories(60)["hold"];
            var a = RenderCar(new CarDoorSound(R), b, h, R, 512, false);
            double held = Rms(a, (int)(1.45 * R * 2), (int)(1.78 * R * 2));
            Check(held < 1e-5, $"{b}: door held open 1.45-1.78 s stays silent (RMS {held:E1})");
            var re = Histories(60)["reentry"];
            var e = RenderCar(new CarDoorSound(R), b, re, R, 512, false);
            int opens = 0;
            float prev = 0; foreach (var f in re.Frames) { if (prev < CarDoorSound.Unlatch && f.l > CarDoorSound.Unlatch) opens++; prev = f.l; }
            double second = Rms(e, (int)(2.2 * R * 2), (int)(2.5 * R * 2));
            Check(opens >= 2 && second > 1e-4, $"{b}: re-entry unlatches again ({opens} openings in the history, second-opening RMS {20 * Math.Log10(second):F1} dB)");
            var ob = Histories(60)["obstructed"];
            var o = RenderCar(new CarDoorSound(R), b, ob, R, 512, false);
            var on = Onsets(o[(int)(.25 * R * 2)..(int)(1.5 * R * 2)], R, .3f);
            Note($"{b}.obstructed_open_onsets", on.Count);
        }

        // 4. Mute, pause and swap: no clicks.
        foreach (var b in bodies)
        {
            var h = Histories(60)["stepout"];
            // Mute and unmute mid-swing, pause and resume.
            var muted = RenderCar(new CarDoorSound(R), b, h, R, 512, false, t => t > .45f && t < .6f ? 0 : 1, t => t > .8f && t < .9f);
            var clean = RenderCar(new CarDoorSound(R), b, h, R, 512, false);
            float normal = MaxStep(clean, 0, clean.Length);
            float resume = Math.Max(MaxStep(muted, (int)(.6 * R * 2) - 2048, (int)(.6 * R * 2) + 2048), MaxStep(muted, (int)(.9 * R * 2) - 2048, (int)(.9 * R * 2) + 2048));
            float duringMute = Peak(muted, (int)(.47 * R * 2), (int)(.59 * R * 2));
            float duringPause = Peak(muted, (int)(.82 * R * 2), (int)(.89 * R * 2));
            Check(duringMute == 0 && duringPause == 0 && resume <= normal,
                $"{b}: silent while muted and paused; largest step at resume {resume:E2} vs {normal:E2} in an uninterrupted render");
        }
        {
            // Swap while the saloon latch rings: the old voicing finishes, the new one applies once quiet.
            var h = Histories(60)["stepout"];
            var clean = RenderCar(new CarDoorSound(R), CarDoorBody.Saloon, h, R, 256, false);
            var on = Onsets(clean, R, .25f);
            float swapAt = (float)on[^1] + .01f;
            var s = new CarDoorSound(R, CarDoorBody.Saloon);
            var swapped = RenderCar(s, CarDoorBody.Saloon, h, R, 256, false, bodyAt: t => t >= swapAt ? CarDoorBody.Gt : CarDoorBody.Saloon);
            // Until the voices fall quiet the output matches the unswapped render apart from listener geometry.
            int cmpTo = (int)((swapAt + .05f) * R * 2);
            double diff = 0; for (int i = (int)(swapAt * R * 2); i < cmpTo; i++) diff = Math.Max(diff, Math.Abs(swapped[i] - clean[i]));
            float step = MaxStep(swapped, (int)(swapAt * R * 2), swapped.Length);
            Check(s.Body == CarDoorBody.Gt && step <= MaxStep(clean, 0, clean.Length) * 1.01f,
                $"swap saloon->GT during the latch ring: no new step (max {step:E2}), ring kept (largest difference from the unswapped ring in 50 ms {diff:E2}), GT voicing active once quiet");
            var rest = new CarDoorSound(R, CarDoorBody.Saloon);
            var buf = new float[1024];
            rest.MixInto(buf, 2, Ear(CarDoorBody.Gt, 0, 0, false), CarDoorBody.Gt, 1, 0, false);
            Check(rest.Body == CarDoorBody.Gt, "swap at rest applies at once");
        }

        // 5. Inside vs outside, and sample rates.
        foreach (var b in bodies)
        {
            var h = Histories(60)["hold"];
            var outside = RenderCar(new CarDoorSound(R), b, h, R, 512, false)[(int)(2.0 * R * 2)..];
            var inside = RenderCar(new CarDoorSound(R), b, h, R, 512, true)[(int)(2.0 * R * 2)..];
            double bo = Brightness(outside, R, 0, outside.Length), bi = Brightness(inside, R, 0, inside.Length);
            Note($"{b}.shut_brightness_outside_hz", bo);
            Note($"{b}.shut_brightness_inside_hz", bi);
            Check(bi < bo, $"{b}: shut heard from the seat is duller ({bi:F0} Hz vs {bo:F0} Hz outside)");
            // Level over all six histories, outside and in, so one noise draw does not decide it.
            double e44 = 0, e48 = 0;
            foreach (var (_, hh) in Histories(60))
                foreach (bool seat in new[] { false, true })
                {
                    double r44 = Rms(RenderCar(new CarDoorSound(44100), b, hh, 44100, 512, seat));
                    double r48 = Rms(RenderCar(new CarDoorSound(48000), b, hh, 48000, 512, seat));
                    e44 += r44 * r44; e48 += r48 * r48;
                }
            double d = 10 * Math.Log10(e44 / e48);
            Check(Math.Abs(d) < 1.0, $"{b}: 44.1 vs 48 kHz level over 12 renders {d:+0.00;-0.00} dB");
        }

        // 6. Allocation: 10 s of mixing with swings and swaps.
        {
            var s = new CarDoorSound(R);
            var buf = new float[1024];
            var h = Histories(60)["reentry"];
            for (int k = 0; k < 50; k++) s.MixInto(buf, 2, Ear(CarDoorBody.Gt, 0, 0, false), CarDoorBody.Gt, 1, 0, false);
            long before = GC.GetAllocatedBytesForCurrentThread();
            int blocks = 10 * R / 512;
            for (int k = 0; k < blocks; k++)
            {
                float t = (k * 512f / R) % h.Seconds;
                var (l, r) = h.At(t);
                var b = (CarDoorBody)((k / 300) % 3);
                Array.Clear(buf, 0, buf.Length);
                s.MixInto(buf, 2, Ear(b, l, r, false), b, 1, 0, false);
            }
            long bytes = GC.GetAllocatedBytesForCurrentThread() - before;
            Check(bytes == 0, $"0 B allocated over {blocks} blocks (10 s) with swings and car swaps ({bytes} B)");
        }

        // 7. Clips: each car opens, holds and shuts outside, then the same from the seat.
        //    Level-matched: every car scaled so its clip RMS equals the GT clip RMS.
        if (clipDir != null)
        {
            Directory.CreateDirectory(clipDir);
            foreach (int rate in new[] { 44100, 48000 })
            {
                double reference = 0;
                foreach (var b in bodies)
                {
                    var h = Histories(60)["hold"];
                    var o = RenderCar(new CarDoorSound(rate), b, h, rate, 512, false);
                    var i = RenderCar(new CarDoorSound(rate), b, h, rate, 512, true);
                    var clip = new float[o.Length + i.Length];
                    o.CopyTo(clip, 0); i.CopyTo(clip, o.Length);
                    double rms = Rms(clip);
                    if (b == CarDoorBody.Gt) reference = rms;
                    float scale = (float)(1.65 * reference / rms);
                    Note($"{b}.clip_{rate}_scale_db", 20 * Math.Log10(scale / 1.65));
                    Note($"{b}.clip_{rate}_peak_dbfs", 20 * Math.Log10(scale * Peak(clip)));
                    WriteWav(Path.Combine(clipDir, $"{b.ToString().ToLowerInvariant()}-{rate}.wav"), clip, rate, scale);
                }
            }
        }

        File.WriteAllLines("metrics.csv", report);
        Console.WriteLine($"{passes} passed, {failures} failed");
        return failures == 0 ? 0 : 1;
    }
}
