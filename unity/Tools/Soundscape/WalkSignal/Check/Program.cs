using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using PragueDrive;
using PragueDrive.Signals;

// Offline checks for the south-crossing tick, driven by the production
// signal controller (AndelJunction.Plan, SignalController) on a stepped clock.
static class Program
{
    static int failures, passes;

    static void Check(bool ok, string what)
    {
        if (ok) ++passes; else ++failures;
        Console.WriteLine((ok ? "PASS " : "FAIL ") + what);
    }

    // Listener a step east of the east pole, facing north (right = +X).
    const float ButtonX = -195.2f, ButtonZ = -38.0f;

    sealed class Run
    {
        public float[] Audio;            // interleaved stereo
        public int Rate;
        public List<(double t, WalkAspect a)> Changes = new List<(double, WalkAspect)>();
        public double WalkStart = double.NaN, ClearStart = double.NaN, WaitAgain = double.NaN;
        public long ClearSample = -1;    // first sample rendered with the clearing cue
        public long WalkSample = -1;     // first sample rendered with the walk cue
        public long PauseSample = -1;
        public int Ticks;
    }

    delegate (float x, float z, float rx, float rz, float indoor) Pose(double t);

    static Run Replay(int frameHz, int rate, int[] split, double seconds, Pose pose = null,
                      double press = 5, double pauseAt = double.NaN, double pauseFor = 0,
                      uint seed = 0x6A09E667u, float gain = 1, int channels = 2, Action<float[]> fill = null)
    {
        pose ??= _ => (ButtonX, ButtonZ, 1, 0, 0);
        var plan = AndelJunction.Plan();
        var c = new SignalController(plan);
        c.Start();
        int ws = plan.Index("WalkSouth");
        var cue = new WalkCueTracker();
        var sound = new WalkSignalSound(rate, seed);
        var run = new Run { Rate = rate };
        long total = (long)Math.Ceiling(seconds * rate) + rate;
        var audio = new float[total * channels];
        fill?.Invoke(audio);
        // A frame's audio covers the interval after the controller step that
        // produced it (the device plays it next), so the first frame is silent.
        double dt = 1.0 / frameHz, t = 0, acc = dt * rate;
        long done = (long)Math.Floor(acc);
        int part = 0;
        WalkAspect last = c.Walk(ws);
        bool pressed = false;
        while (t < seconds)
        {
            bool paused = t >= pauseAt && t < pauseAt + pauseFor;
            if (!paused)
            {
                c.Step((float)dt);
                if (!pressed && t >= press) { c.RequestWalk(ws); pressed = true; }
            }
            var a = c.Walk(ws);
            if (a != last)
            {
                run.Changes.Add((c.Clock, a));
                if (a == WalkAspect.Walk && double.IsNaN(run.WalkStart)) { run.WalkStart = c.Clock - c.SecondsInPhase; run.WalkSample = done; }
                if (a == WalkAspect.Clearing && double.IsNaN(run.ClearStart)) { run.ClearStart = c.Clock; run.ClearSample = done; }
                if (a == WalkAspect.DontWalk && !double.IsNaN(run.ClearStart) && double.IsNaN(run.WaitAgain)) run.WaitAgain = c.Clock;
                last = a;
            }
            cue.Update(WalkCueTracker.From(c, ws), (float)dt, paused);
            var p = pose(t);
            var ears = WalkSignalListener.At(cue, p.x, p.z, p.rx, p.rz, p.indoor);
            if (paused && run.PauseSample < 0) run.PauseSample = done;
            acc += dt * rate;
            long want = Math.Min(total, (long)Math.Floor(acc));
            while (done < want)
            {
                int n = (int)Math.Min(split[part++ % split.Length], want - done);
                sound.MixInto(new Span<float>(audio, (int)(done * channels), n * channels), channels, ears, gain, paused);
                done += n;
            }
            t += dt;
        }
        run.Audio = audio;
        run.Ticks = sound.Ticks;
        return run;
    }

    static float Mono(float[] a, long i) => .5f * (a[2 * i] + a[2 * i + 1]);

    // Onsets in the mono mix: rising through `threshold` after `quiet` seconds below it.
    static List<double> Onsets(Run r, double from, double to, float threshold, double quiet = .03)
    {
        var list = new List<double>();
        long a = (long)(from * r.Rate), b = Math.Min(r.Audio.Length / 2, (long)(to * r.Rate));
        long lastAbove = -(long)(quiet * r.Rate) - 1;
        // An onset needs `quiet` seconds below the threshold, including before the window.
        for (long i = Math.Max(0, a - (long)(quiet * r.Rate) - 1); i < a; i++)
            if (Math.Abs(Mono(r.Audio, i)) >= threshold) lastAbove = i;
        for (long i = Math.Max(0, a); i < b; i++)
        {
            float v = Math.Abs(Mono(r.Audio, i));
            if (v >= threshold)
            {
                if (i - lastAbove > quiet * r.Rate) list.Add((double)i / r.Rate);
                lastAbove = i;
            }
        }
        return list;
    }

    static float Peak(float[] a, long from, long to, int ch = -1)
    {
        float p = 0;
        for (long i = from; i < to; i++)
        {
            if (ch < 0) p = Math.Max(p, Math.Max(Math.Abs(a[2 * i]), Math.Abs(a[2 * i + 1])));
            else p = Math.Max(p, Math.Abs(a[2 * i + ch]));
        }
        return p;
    }

    static double Energy(float[] a, long from, long to, int ch)
    {
        double e = 0;
        for (long i = from; i < to; i++) e += a[2 * i + ch] * a[2 * i + ch];
        return e;
    }

    static double Db(double x) => 20 * Math.Log10(Math.Max(x, 1e-12));

    static int Main(string[] args)
    {
        int wavAt = Array.IndexOf(args, "--wav");
        if (wavAt >= 0) return RenderWav(wavAt + 1 < args.Length ? args[wavAt + 1] : "walk-signal.wav");

        // Lose the ambience bus in the middle of a wait cue. Restart 30 ms
        // before its next pulse. A frozen or reset oscillator misses that beat.
        {
            const int rate = 48000;
            var cue = new WalkCueTracker();
            var sound = new WalkSignalSound(rate);
            cue.Update(WalkCue.Wait, 0, false);
            WalkSignalListener Ears() => WalkSignalListener.At(cue, ButtonX, ButtonZ, 1, 0);
            var block = new float[2 * rate / 20];
            sound.Mix(block, 2, Ears(), 1);
            int before = sound.Ticks;
            cue.Update(WalkCue.Wait, .05f, false);
            Array.Clear(block, 0, block.Length);
            sound.Mix(block, 2, Ears(), 0);
            bool silent = true;
            foreach (var value in block) silent &= value == 0;
            cue.Update(WalkCue.Wait, .59f, false);
            sound.Mix(block, 2, Ears(), 1);
            Check(silent && before > 0 && sound.Ticks > before, "resume on the next live beat after a muted wait");
        }

        // 1. Constants against the decree and the production poles.
        Check(WalkSignalSound.WaitRate == 1.5f && WalkSignalSound.WalkRate == 8f, "cadences 1.5 / 8 ticks per second (294/2015 Sb. § 14 (4), (5))");
        Check(WalkSignalSound.Body >= 450 && WalkSignalSound.Body <= 550, $"lowest mode {WalkSignalSound.Body} Hz inside 450–550 Hz (§ 14 (2))");
        var poles = AndelJunction.WalkPoles;
        Check(poles[2] == (WalkSignalListener.EastX, WalkSignalListener.EastZ) && poles[3] == (WalkSignalListener.WestX, WalkSignalListener.WestZ),
              "sources sit on AndelJunction.WalkPoles[2], [3] (south crossing)");

        // 2. Production phase replay at 60 Hz, 48 kHz.
        var r = Replay(60, 48000, new[] { 800 }, 80);
        Console.WriteLine($"     walk {r.WalkStart:F3} s, clearing {r.ClearStart:F3} s, don't walk {r.WaitAgain:F3} s (controller clock)");
        Check(!double.IsNaN(r.WalkStart) && !double.IsNaN(r.ClearStart) && !double.IsNaN(r.WaitAgain), "the south request reaches walk, clearing and don't walk");
        float near = Peak(r.Audio, 0, (long)(r.WalkStart * r.Rate));
        Console.WriteLine($"     peak at the button {Db(near):F1} dBFS (gain 1)");
        var wait = Onsets(r, 1, r.WalkStart - .05, .5f * near);
        var walk = Onsets(r, (double)r.WalkSample / r.Rate, r.ClearStart, .4f * near, .002);
        double Mean(List<double> o) { double s = 0; for (int i = 1; i < o.Count; i++) s += o[i] - o[i - 1]; return s / Math.Max(1, o.Count - 1); }
        double Worst(List<double> o, double p) { double w = 0; for (int i = 1; i < o.Count; i++) w = Math.Max(w, Math.Abs(o[i] - o[i - 1] - p)); return w; }
        Console.WriteLine($"     wait onsets {wait.Count}, mean {Mean(wait) * 1000:F2} ms; walk onsets {walk.Count}, mean {Mean(walk) * 1000:F2} ms");
        Check(wait.Count > 10 && Worst(wait, 1 / 1.5) < .0005, $"wait cadence 666.7 ms, worst error {Worst(wait, 1 / 1.5) * 1000:F3} ms");
        double walkLen = r.ClearStart - r.WalkStart;
        Check(walk.Count >= (int)(walkLen * 8) - 1 && walk.Count <= (int)(walkLen * 8) + 1 && Worst(walk, .125) < .0005,
              $"walk cadence 125 ms: {walk.Count} ticks in {walkLen:F2} s, worst error {Worst(walk, .125) * 1000:F3} ms");
        double lag = walk.Count > 0 ? walk[0] - r.WalkStart : double.NaN;
        Check(lag >= 0 && lag <= 1.0 / 60 + .004, $"first walk tick {lag * 1000:F1} ms after the lamp (≤ one 60 Hz frame + travel)");
        // Clearance: silent within 4 ms of the first block rendered with the clearing cue, until don't walk.
        long cut = r.ClearSample + (long)(.004 * r.Rate), back = (long)(r.WaitAgain * r.Rate) - 1;
        float after = Peak(r.Audio, cut, back);
        Check(after == 0, $"clearing: exactly silent from 4 ms after the cut to don't walk ({(back - cut) / (double)r.Rate:F2} s)");
        float during = Peak(r.Audio, r.ClearSample, cut);
        Console.WriteLine($"     cut tail peak {Db(during):F1} dBFS within 4 ms");
        var again = Onsets(r, r.WaitAgain, 80, .5f * near);
        Check(again.Count > 3 && again[0] - r.WaitAgain < 1.0 / 60 + .004, $"don't walk resumes the slow tick {(again.Count > 0 ? (again[0] - r.WaitAgain) * 1000 : double.NaN):F1} ms after the lamp");

        // 3. Frame and device rates: same counts, onsets within a frame.
        foreach (int hz in new[] { 20, 30, 144, 240 })
            foreach (int sr in new[] { 44100, 48000, 96000 })
            {
                var x = Replay(hz, sr, new[] { 512 }, 80);
                float pk = Peak(x.Audio, 0, (long)(x.WalkStart * sr));
                var wk = Onsets(x, (double)x.WalkSample / sr, x.ClearStart, .4f * pk, .002);
                double first = wk.Count > 0 ? wk[0] - x.WalkStart : double.NaN;
                double lampShift = x.WalkStart - r.WalkStart, jitter = Worst(wk, .125);
                bool ok = Math.Abs(lampShift) < .5 / hz && Math.Abs(wk.Count - walk.Count) <= 1
                          && first >= -.0005 && first <= 1.0 / hz + .004 && jitter < 1.0 / sr + .0005
                          && Math.Abs(Db(pk) - Db(near)) < 1.5;
                Check(ok, $"{hz} Hz frames, {sr} Hz audio: lamp {lampShift * 1000:+0.0;-0.0} ms vs 60 Hz, {wk.Count} walk ticks, first +{first * 1000:F1} ms, beat error {jitter * 1000:F3} ms, peak {Db(pk):F1} dBFS");
            }

        // 4. Block seams: the same frames split into odd block sizes give identical samples.
        var a1 = Replay(60, 48000, new[] { 800 }, 40).Audio;
        bool same = true;
        foreach (var split in new[] { new[] { 1 }, new[] { 64 }, new[] { 333, 17, 1024 }, new[] { 4096 } })
        {
            var b = Replay(60, 48000, split, 40).Audio;
            for (int i = 0; i < a1.Length && same; i++) same = BitConverter.SingleToInt32Bits(a1[i]) == BitConverter.SingleToInt32Bits(b[i]);
        }
        Check(same, "block sizes 1, 64, 333/17/1024 and 4096 are bit-identical to 800");

        // 5. Pause: silent within 10 ms, holds its beat.
        var pz = Replay(60, 48000, new[] { 800 }, 80, pauseAt: 30, pauseFor: 3);
        long ps = pz.PauseSample;
        Check(Peak(pz.Audio, ps + (long)(.015 * 48000), ps + 3 * 48000 - 800) == 0, "pause: exactly silent from 15 ms after the pause for its 3 s");
        Check(Math.Abs(pz.WalkStart - r.WalkStart - (r.WalkStart > 30 ? 3 : 0)) < .02, $"pause holds the cycle (walk at {pz.WalkStart:F2} s)");

        // 6. Range: nothing at all written beyond 30 m.
        foreach (float dist in new[] { 30.5f, 60f, 400f })
        {
            var far = Replay(60, 48000, new[] { 800 }, 40, _ => (WalkSignalListener.EastX + dist, WalkSignalListener.EastZ, 1, 0, 0),
                             fill: buf => Array.Fill(buf, 0.25f));
            bool untouched = true;
            foreach (var v in far.Audio) if (v != .25f) { untouched = false; break; }
            Check(untouched && far.Ticks == 0, $"{dist} m from the near pole: buffer untouched, 0 ticks");
        }

        // 7. Distance law, measured.
        float prev = float.MaxValue;
        bool falls = true;
        var table = new List<string>();
        foreach (float dist in new[] { 1f, 2f, 4f, 8f, 16f, 22f, 26f })
        {
            // Listener east of the east pole, on the line away from the west pole.
            var x = Replay(60, 48000, new[] { 800 }, 4, _ => (WalkSignalListener.EastX + dist, WalkSignalListener.EastZ, 0, 1, 0), press: 999);
            float pk = Peak(x.Audio, 0, x.Audio.Length / 2);
            falls &= pk < prev;
            prev = pk;
            table.Add($"{dist} m {Db(pk):F1}");
        }
        Console.WriteLine("     peak dBFS by distance: " + string.Join(", ", table));
        Check(falls, "peak level falls with every step out to 26 m");
        var two = Replay(60, 48000, new[] { 800 }, 4, _ => (WalkSignalListener.EastX + 2, WalkSignalListener.EastZ, 0, 1, 0), press: 999);
        float pk2 = Peak(two.Audio, 0, two.Audio.Length / 2);
        Check(Db(pk2 * 2) < -6, $"no clipping: 2 m peak {Db(pk2):F1} dBFS, {Db(pk2 * 2):F1} at the clock's gain × 2");

        // 8. Stereo bearing (facing north, right = +X; facing south, right = −X).
        Pose Between(float rx) => _ => (WalkSignalListener.EastX + 3, WalkSignalListener.EastZ + 1, rx, 0, 0);
        var north = Replay(60, 48000, new[] { 800 }, 6, Between(1), press: 999);
        var south = Replay(60, 48000, new[] { 800 }, 6, Between(-1), press: 999);
        long n = north.Audio.Length / 2;
        double nl = Energy(north.Audio, 0, n, 0), nr = Energy(north.Audio, 0, n, 1);
        double sl = Energy(south.Audio, 0, n, 0), sr2 = Energy(south.Audio, 0, n, 1);
        Check(nl > 4 * nr, $"poles to the west, facing north: left {10 * Math.Log10(nl / nr):F1} dB over right");
        Check(sr2 > 4 * sl, $"facing south: right {10 * Math.Log10(sr2 / sl):F1} dB over left");
        var mid = Replay(60, 48000, new[] { 800 }, 6, _ => (.5f * (WalkSignalListener.EastX + WalkSignalListener.WestX),
                         .5f * (WalkSignalListener.EastZ + WalkSignalListener.WestZ), 1, 0, 0), press: 999);
        double ml = Energy(mid.Audio, 0, n, 0), mr = Energy(mid.Audio, 0, n, 1);
        Check(Math.Abs(10 * Math.Log10(ml / mr)) < 1.5, $"mid-crossing: left/right within 1.5 dB ({10 * Math.Log10(ml / mr):F2} dB)");
        var midOn = Onsets(mid, .5, 6, .3f * Peak(mid.Audio, 0, n), .01);
        Console.WriteLine($"     mid-crossing onsets: {midOn.Count} in 5.5 s (two poles, same beat, equal travel)");

        // 9. Indoors / GT cabin.
        var inside = Replay(60, 48000, new[] { 800 }, 4, _ => (WalkSignalListener.EastX + 2, WalkSignalListener.EastZ, 0, 1, 1), press: 999);
        float pin = Peak(inside.Audio, 0, inside.Audio.Length / 2);
        Check(Db(pk2) - Db(pin) >= 14, $"indoor or cabin: {Db(pk2) - Db(pin):F1} dB quieter at 2 m");

        // 10. Seeds.
        var s1 = Replay(60, 48000, new[] { 800 }, 10, seed: 7).Audio;
        var s2 = Replay(60, 48000, new[] { 256 }, 10, seed: 7).Audio;
        var s3 = Replay(60, 48000, new[] { 800 }, 10, seed: 8).Audio;
        bool eq = true, diff = false;
        for (int i = 0; i < s1.Length; i++) { eq &= s1[i] == s2[i]; diff |= s1[i] != s3[i]; }
        Check(eq && diff, "same seed repeats exactly at another block size; another seed differs");

        // 11. Channels: mono and 5.1.
        var st = Replay(60, 48000, new[] { 800 }, 3, press: 999).Audio;
        var mono = Replay(60, 48000, new[] { 800 }, 3, press: 999, channels: 1).Audio;
        var six = Replay(60, 48000, new[] { 800 }, 3, press: 999, channels: 6, fill: buf => Array.Fill(buf, 0f)).Audio;
        bool mok = true, sok = true;
        for (int i = 0; i < mono.Length; i++) mok &= Math.Abs(mono[i] - .5f * (st[2 * i] + st[2 * i + 1])) < 1e-6f;
        for (int i = 0; i < mono.Length; i++)
        {
            sok &= six[6 * i] == st[2 * i] && six[6 * i + 1] == st[2 * i + 1];
            for (int c = 2; c < 6; c++) sok &= six[6 * i + c] == 0;
        }
        Check(mok, "mono receives (left + right) / 2");
        Check(sok, "5.1: front pair as stereo, channels 2–5 untouched");

        // 11b. Cut a ringing walk tick at clearance.
        {
            var cue = new WalkCueTracker();
            cue.Update(WalkCue.Walk, 0, false);
            var snd = new WalkSignalSound(48000);
            var buf = new float[2 * 480];
            snd.MixInto(buf, 2, WalkSignalListener.At(cue, ButtonX, ButtonZ, 1, 0), 1, false); // 10 ms: tick at 3.9 ms
            float ringing = Math.Abs(buf[2 * 479]);
            cue.Update(WalkCue.Silent, 1f / 60, false);
            var tail = new float[2 * 4800];
            snd.MixInto(tail, 2, WalkSignalListener.At(cue, ButtonX, ButtonZ, 1, 0), 1, false);
            int lastNonZero = -1;
            for (int i = 0; i < 4800; i++) if (tail[2 * i] != 0 || tail[2 * i + 1] != 0) lastNonZero = i;
            Check(ringing > 1e-3f && lastNonZero < 48 * 4 && !snd.Sounding,
                  $"a tick ringing at {Db(ringing):F1} dBFS is cut to exact zero after {(lastNonZero + 1) / 48.0:F2} ms (limit 4 ms)");
        }

        // 12. Teleport and reset.
        {
            var cue = new WalkCueTracker();
            cue.Update(WalkCue.Walk, 0, false);
            var snd = new WalkSignalSound(48000);
            var buf = new float[2 * 4800];
            var nearEars = WalkSignalListener.At(cue, ButtonX, ButtonZ, 1, 0);
            snd.MixInto(buf, 2, nearEars, 1, false);
            Check(snd.Sounding, "a walk tick is ringing at the button");
            snd.Reset();
            Array.Clear(buf, 0, buf.Length);
            var farEars = WalkSignalListener.At(cue, 500, 500, 1, 0);
            snd.MixInto(buf, 2, farEars, 1, false);
            bool zero = true;
            foreach (var v in buf) zero &= v == 0;
            Check(zero && !snd.Sounding, "Reset() then a teleport out of range: next block exactly silent");
            var muted = new WalkSignalSound(48000);
            Array.Clear(buf, 0, buf.Length);
            muted.MixInto(buf, 2, nearEars, 0, false);
            zero = true;
            foreach (var v in buf) zero &= v == 0;
            Check(zero, "gain 0 (muted or Ambience at 0): nothing written");
            Check(!WalkSignalListener.At(cue, float.NaN, 0, 1, 0).Audible, "non-finite listener is silent");
            var off = new SignalController(AndelJunction.Plan());
            Check(WalkCueTracker.From(off, 0) == WalkCue.Silent && WalkCueTracker.From(null, 0) == WalkCue.Silent, "signals off or missing: silent");
        }

        // 13. Allocation and cost.
        {
            var cue = new WalkCueTracker();
            cue.Update(WalkCue.Walk, 0, false);
            var snd = new WalkSignalSound(48000);
            var buf = new float[2 * 512];
            var ears = WalkSignalListener.At(cue, ButtonX, ButtonZ, 1, 0);
            for (int i = 0; i < 200; i++) snd.MixInto(buf, 2, ears, 1, false);
            var sw = new Stopwatch();
            long before = GC.GetAllocatedBytesForCurrentThread();
            sw.Start();
            int blocks = 48000 * 60 / 512;
            for (int i = 0; i < blocks; i++) { snd.MixInto(buf, 2, ears, 1, i % 97 == 50); }
            sw.Stop();
            long bytes = GC.GetAllocatedBytesForCurrentThread() - before;
            Check(bytes == 0, $"0 bytes allocated over {blocks} callbacks (got {bytes})");
            Console.WriteLine($"     60 s of walk ticks in {sw.Elapsed.TotalMilliseconds:F1} ms ({sw.Elapsed.TotalSeconds / 60 * 100:F3} % of one core; shared container)");
        }

        Console.WriteLine($"{passes} passed, {failures} failed");
        return failures == 0 ? 0 : 1;
    }

    // A walk along the Plzeňská pavement to the button, a press, the wait,
    // and a walk across on green, rendered for listening.
    static int RenderWav(string path)
    {
        const int rate = 48000;
        double arrive = 20; // s: 26 m at 1.3 m/s
        Pose route = t =>
        {
            float x, z;
            if (t < arrive) { float u = (float)(t / arrive); x = -169.2f + u * (ButtonX + 169.2f); z = ButtonZ; }
            else { x = ButtonX; z = ButtonZ; }
            return (x, z, 0, -1, 0); // facing west along the pavement: right = north
        };
        var r = Replay(60, rate, new[] { 512 }, 80, route, press: arrive);
        // Second pass: cross on walk at 1.2 m/s from the button to the west pole.
        double ws = r.WalkStart;
        Pose cross = t =>
        {
            var p = route(t);
            if (t < ws) return p;
            float u = (float)Math.Min(1, (t - ws) * 1.2 / 16.3);
            return (ButtonX + u * (WalkSignalListener.WestX - ButtonX), ButtonZ + u * (WalkSignalListener.WestZ - ButtonZ), 0, -1, 0);
        };
        r = Replay(60, rate, new[] { 512 }, 80, cross, press: arrive);
        long frames = (long)(80 * rate);
        using var f = new BinaryWriter(File.Create(path));
        f.Write(System.Text.Encoding.ASCII.GetBytes("RIFF")); f.Write((int)(36 + frames * 4)); f.Write(System.Text.Encoding.ASCII.GetBytes("WAVE"));
        f.Write(System.Text.Encoding.ASCII.GetBytes("fmt ")); f.Write(16); f.Write((short)1); f.Write((short)2); f.Write(rate); f.Write(rate * 4); f.Write((short)4); f.Write((short)16);
        f.Write(System.Text.Encoding.ASCII.GetBytes("data")); f.Write((int)(frames * 4));
        for (long i = 0; i < frames * 2; i++) f.Write((short)Math.Clamp(Math.Round(r.Audio[i] * 32767), -32768, 32767));
        Console.WriteLine($"wrote {path}: 80 s, walk at {r.WalkStart:F1} s, clearing at {r.ClearStart:F1} s");
        return 0;
    }
}
