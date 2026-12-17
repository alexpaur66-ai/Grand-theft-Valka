using System;
using System.IO;
using PragueDrive;

// Offline checks for GtDoorSound. Doors are driven the way GtView.SetDoor
// would be: normalized openings published once per 60 Hz game frame, read by
// audio blocks of another length.
static class Program
{
    static int failures;

    static void Check(bool ok, string message)
    {
        Console.WriteLine((ok ? "PASS " : "FAIL ") + message);
        if (!ok) failures++;
    }

    // Car at the origin, yaw 0 unless given. Listener on foot by default, 1.5 m
    // left of the left door's trailing edge, right vector +X.
    static GtDoorListener At(float l, float r, float lx = -2.4f, float lz = -.5f, float yaw = 0,
        float rx = 1, float rz = 0) => GtDoorListener.At(l, r, 0, 0, yaw, lx, lz, rx, rz);

    delegate (float l, float r) Motion(float t);

    // Render seconds of audio while doors follow motion(t). Game frames at
    // 60 Hz, audio blocks of `block` frames.
    static float[] Render(GtDoorSound s, Motion motion, float seconds, int rate = 48000, int block = 512,
        int channels = 2, float lx = -2.4f, float lz = -.5f, float yaw = 0, float rx = 1, float rz = 0,
        float gain = 1, float cabin = 0, Func<float, bool> paused = null)
    {
        int total = (int)(seconds * rate);
        var output = new float[total * channels];
        var buffer = new float[block * channels];
        for (int start = 0; start < total; start += block)
        {
            float t = start / (float)rate;
            // The latest game frame published before this block.
            float game = MathF.Floor(t * 60) / 60;
            var (l, r) = motion(game);
            Array.Clear(buffer, 0, buffer.Length);
            s.Mix(buffer, channels, At(l, r, lx, lz, yaw, rx, rz), gain, cabin, paused != null && paused(t));
            Array.Copy(buffer, 0, output, start * channels, Math.Min(buffer.Length, (total - start) * channels));
        }
        return output;
    }

    static double Rms(float[] a, int from = 0, int to = -1, int stride = 1, int offset = 0)
    {
        if (to < 0) to = a.Length;
        double sum = 0;
        int n = 0;
        for (int i = from + offset; i < to; i += stride) { sum += a[i] * a[i]; n++; }
        return n == 0 ? 0 : Math.Sqrt(sum / n);
    }

    static float[] Slice(float[] a, int from, int to)
    {
        var r = new float[2 * (to - from)];
        Array.Copy(a, 2 * from, r, 0, r.Length);
        return r;
    }

    static float Peak(float[] a)
    {
        float p = 0;
        foreach (var v in a) p = Math.Max(p, Math.Abs(v));
        return p;
    }

    static int Onset(float[] a, int channels, float threshold)
    {
        for (int i = 0; i < a.Length; i++) if (Math.Abs(a[i]) > threshold) return i / channels;
        return -1;
    }

    // One-pole split at about 400 Hz into low and high energy.
    static (double low, double high) Split(float[] a, int rate)
    {
        float k = 1 - MathF.Exp(-2 * MathF.PI * 400 / rate), y = 0;
        double low = 0, high = 0;
        for (int i = 0; i < a.Length; i += 2)
        {
            float x = .5f * (a[i] + a[i + 1]);
            y += k * (x - y);
            low += y * y;
            high += (x - y) * (x - y);
        }
        return (low, high);
    }

    static float Ramp(float t, float t0, float t1, float a, float b)
    {
        if (t <= t0) return a;
        if (t >= t1) return b;
        return a + (b - a) * (t - t0) / (t1 - t0);
    }

    // Shut until 0.2 s, open to full over 0.8 s, hold, shut over 0.35 s from 1.6 s.
    static (float, float) OpenClose(float t)
    {
        float o = t < 1.4f ? Ramp(t, .2f, 1f, 0, 1) : Ramp(t, 1.6f, 1.95f, 1, 0);
        return (o, 0);
    }

    static (float, float) OpenCloseRight(float t) { var (o, _) = OpenClose(t); return (0, o); }

    static float[] CloseAfterHold(int rate, int block, float hold)
    {
        var sound = new GtDoorSound(rate);
        Render(sound, _ => (1, 0), hold, rate, block, lx: -1.3f, lz: -.6f);
        // A single published change from fully open to shut. The first audio
        // block of this render interpolates it, and later blocks stay shut.
        return Render(sound, _ => (0, 0), .25f, rate, block, lx: -1.3f, lz: -.6f);
    }

    static void CheckHeldSlam(float[] reference, int rate, int block)
    {
        double peak = Peak(reference);
        double catchRms = Rms(reference, 2 * block);
        foreach (float hold in new[] { .5f, 3f })
        {
            var heldSlam = CloseAfterHold(rate, block, hold);
            double peakRatio = Peak(heldSlam) / peak, rmsRatio = Rms(heldSlam, 2 * block) / catchRms;
            Check(Math.Abs(peakRatio - 1) < .005 && Math.Abs(rmsRatio - 1) < .005,
                $"{rate} Hz/{block} frames, {hold:G} s hold: one-update close peak {20 * Math.Log10(peakRatio):F2} dB "
                + $"and catch RMS {20 * Math.Log10(rmsRatio):F2} dB relative to a 0.1 s hold");
        }
    }

    static double LatchRms(float pace, int fps, int rate = 48000, int block = 512)
    {
        var synth = new GtDoorSound(rate);
        const int start = 1; // Start closing one second after priming the open door.
        int shutUpdate = start * fps + (int)Math.Ceiling(fps / pace);
        var data = new float[block * 2];
        int firstLatchBlock = -1;
        double energy = 0;
        int samples = 0;
        for (int first = 0; firstLatchBlock < 0 || first < firstLatchBlock + .15f * rate; first += block)
        {
            int update = first * fps / rate;
            float opening = Math.Clamp(1 - (update - start * fps) * pace / fps, 0, 1);
            Array.Clear(data, 0, data.Length);
            synth.Mix(data, 2, At(opening, 0, -1.3f, -.6f), 1, 0, false);
            if (update < shutUpdate) continue;
            if (firstLatchBlock < 0) firstLatchBlock = first;
            foreach (float sample in data) energy += sample * sample;
            samples += data.Length;
        }
        return Math.Sqrt(energy / samples);
    }

    static void CheckClippedClose()
    {
        double reference = Rms(CloseAfterHold(48000, 512, .1f), 0, (int)(.15f * 48000) * 2);
        foreach (int fps in new[] { 10, 24, 30, 60, 120, 144 })
        {
            double fast = LatchRms(2.7f, fps), gentle = LatchRms(.8f, fps);
            double level = 20 * Math.Log10(fast / reference);
            Check(Math.Abs(level) < 1.8 && gentle < .6 * fast,
                $"{fps} Hz clipped close: {level:F1} dB vs one-step slam, gentle {20 * Math.Log10(gentle / fast):F1} dB vs fast");
        }

        foreach (float hold in new[] { .08f, .25f, 0f })
        {
            bool reversed = hold == 0;
            var sound = new GtDoorSound(48000);
            Render(sound, _ => (1, 0), .1f);
            Render(sound, _ => (.2f, 0), .01f);
            Render(sound, _ => (reversed ? .003f : .009f, 0), reversed ? .01f : hold);
            if (reversed) Render(sound, _ => (.009f, 0), .01f);
            var catchSound = Render(sound, _ => (0, 0), .15f, lx: -1.3f, lz: -.6f);
            double relative = Rms(catchSound) / reference;
            Check(relative < .45, $"{(reversed ? "Reversing" : "Holding")} before the latch clears the previous slam speed "
                + $"({20 * Math.Log10(relative):F1} dB vs slam)");
        }
    }

    static int Main(string[] args)
    {
        const int rate = 48000;

        // 125 · Geometry matches the 98–100 door: trailing edge at x ±.909,
        // z -.566 shut and 2.121 m out, z about 0 at 60 degrees.
        GtDoorListener.Edge(true, 0, out float x0, out float z0);
        GtDoorListener.Edge(true, 1, out float x1, out float z1);
        GtDoorListener.Edge(false, 1, out float xl, out float zl);
        Check(Math.Abs(x0 - .909f) < .002f && Math.Abs(z0 + .566f) < .002f, $"Shut trailing edge at ({x0:F3}, {z0:F3})");
        // #162 gives 2.121 m outer reach at 60 degrees for the whole door; the
        // latch point at belt height sits within a few centimetres of it.
        Check(Math.Abs(x1 - 2.121f) < .03f && z1 > -.05f && z1 < .25f, $"Open trailing edge at ({x1:F3}, {z1:F3})");
        Check(xl == -x1 && zl == z1, "Left door mirrors the right");
        Check(GtDoorListener.Clamp(float.NaN) == 0 && GtDoorListener.Clamp(2) == 1, "Openings clamp like GtDoorSwing");

        GtDoorListener.Edge(true, 0, out float cx, out float cz, true);
        Check(Math.Abs(cx - .863f) < .002f && Math.Abs(cz + .155f) < .002f, "Crossover latch at the shorter seam");
        var beside = GtDoorListener.At(0, 0, 0, 0, 0, .845f, .765f, 1, 0, true);
        Check(beside.RightHinge == 1 && beside.RightHingePan == 0, "Crossover hinge sound at the pivot");

        // Priming: a door already open when sound starts makes no sound.
        var s = new GtDoorSound(rate);
        var held = Render(s, t => (.7f, 1f), 2, rate);
        Check(Peak(held) == 0 && !s.Sounding, "Held doors are silent from the first block");
        foreach (float hold in new[] { 0f, GtDoorSound.Detent, 1f, .3f })
        {
            var q = new GtDoorSound(rate);
            var h = Render(q, t => (hold, hold), 3, rate);
            Check(Peak(h) == 0, $"A door held at {hold:G3} never re-triggers");
        }

        // 126 · The whole cycle.
        s = new GtDoorSound(rate);
        var cycle = Render(s, OpenClose, 3.2f, rate);
        Check(!s.Sounding && Peak(cycle) > 0, "Cycle ends quiet");
        int open = Onset(cycle, 2, 1e-4f);
        // First frame past Unlatch: the game frame at 0.2167 s publishes .0208,
        // and the block interpolates from 0 to it.
        // The first block to see the published frame (0.2167 s) starts the click
        // where the interpolated opening crosses Unlatch.
        int seen = (int)Math.Ceiling(13f / 60 * rate / 512) * 512;
        float latency = (open - seen) / (float)rate;
        Check(latency >= 0 && latency < .004f, $"Handle click starts {1000 * latency:F1} ms into the first block that sees the door move");
        // 127 · Latency: the click must be at full strength within 3 ms of onset.
        int clickPeakAt = open;
        float clickPeak = 0;
        for (int i = open; i < open + (int)(.02f * rate); i++)
        {
            float v = Math.Max(Math.Abs(cycle[2 * i]), Math.Abs(cycle[2 * i + 1]));
            if (v > clickPeak) { clickPeak = v; clickPeakAt = i; }
        }
        Check((clickPeakAt - open) / (float)rate < .003f, $"Click peaks {1000f * (clickPeakAt - open) / rate:F2} ms after onset");

        // Two-part latch. The frame at 1.95 s publishes 0; the first block to
        // see it interpolates down from the previous frame's opening and
        // latches where that crosses Shut.
        int shutBlock = (int)Math.Ceiling(117f / 60 * rate / 512) * 512;
        float previous = OpenClose(116f / 60).Item1;
        int latch = shutBlock + (int)Math.Ceiling(512 * (1 - GtDoorSound.Shut / previous)) - 1;
        Check(Peak(Slice(cycle, latch, latch + (int)(.1f * rate))) > 10 * Peak(Slice(cycle, latch - (int)(.1f * rate), latch)), "Latch sounds when the door shuts, well over the closing swing");
        int gap = (int)(GtDoorSound.CatchGap * rate);
        double first = Rms(cycle, 2 * latch, 2 * (latch + gap));
        double second = Rms(cycle, 2 * (latch + gap), 2 * (latch + 2 * gap));
        Check(second > 1.2 * first && first > .05 * second, $"Second catch is the main one ({20 * Math.Log10(second / first):F1} dB over the first)");
        var thump = new float[2 * 3 * gap];
        Array.Copy(cycle, 2 * latch, thump, 0, thump.Length);
        var (low, high) = Split(thump, rate);
        Check(low > high, $"Cushioned latch: body under 400 Hz carries {10 * Math.Log10(low / high):F1} dB more than the clicks");
        // Cushioned: no single-sample edge at the catch.
        float jump = 0;
        for (int i = latch; i < latch + 3 * gap; i++) jump = Math.Max(jump, Math.Abs(cycle[2 * i] - cycle[2 * i - 2]));
        Check(jump < .5f * Peak(thump), "No hard edge in the latch");

        // Hinge creak while swinging, gone once held.
        double swing = Rms(cycle, 2 * (int)(.5f * rate), 2 * (int)(.9f * rate));
        double rest = Rms(cycle, 2 * (int)(1.3f * rate), 2 * (int)(1.55f * rate));
        Check(swing > 0 && rest == 0, $"Hinge sounds only while the door swings ({20 * Math.Log10(swing):F1} dBFS)");

        // Stereo: listener on the left hears the left door on the left.
        // Listener 1.5 m outboard of the left door, right vector +X: the car is
        // on their right.
        double lL = Rms(cycle, 0, -1, 2, 0), lR = Rms(cycle, 0, -1, 2, 1);
        Check(lR > 1.5 * lL, $"Listener left of the car hears the door on the right: R/L {20 * Math.Log10(lR / lL):F1} dB");
        var mirrorSound = new GtDoorSound(rate);
        var mirrored = Render(mirrorSound, OpenCloseRight, 3.2f, rate, lx: 2.4f);
        double mL = Rms(mirrored, 0, -1, 2, 0), mR = Rms(mirrored, 0, -1, 2, 1);
        Check(mL > 1.5 * mR && Math.Abs(mL - lR) < .01 * lR, "Right door mirrors the left");
        // Turned 180 degrees, the right door's edge lands at the left door's place
        // mirrored in Z, so the listener mirrors in Z too.
        var turned = Render(new GtDoorSound(rate), OpenCloseRight, 3.2f, rate, lz: .5f, yaw: 180);
        Check(Math.Abs(Rms(turned) - Rms(cycle)) < .02 * Rms(cycle), "Doors follow the car's yaw");
        // The far door, across the car, is quieter.
        var across = Render(new GtDoorSound(rate), OpenCloseRight, 3.2f, rate);
        Check(Rms(across) < .75 * Rms(cycle), "The far door is quieter than the near one");
        var far = Render(new GtDoorSound(rate), OpenClose, 3.2f, rate, lx: -20);
        Check(Rms(far) < .15 * Rms(cycle) && Rms(far) > 0, "Falls off with distance");
        var gone = Render(new GtDoorSound(rate), OpenClose, 3.2f, rate, lx: -40);
        Check(Peak(gone) == 0, "Silent beyond 30 m");

        // 127 · Peak levels: a slam from fully open in one frame with the ear
        // 0.4 m from the trailing edge, and a gentle close.
        var slam = CloseAfterHold(rate, 512, .1f);
        CheckHeldSlam(slam, rate, 512);
        var gentle = Render(new GtDoorSound(rate), t => (t < .5f ? 1 : Ramp(t, .5f, 1.7f, 1, 0), 0), 2.2f, rate, lx: -1.3f, lz: -.6f);
        Check(Peak(slam) < .5f && Peak(slam) > .08f, $"Slam peak {20 * Math.Log10(Peak(slam)):F1} dBFS at 0.4 m, gain 1");
        Check(Peak(gentle) < .6f * Peak(slam), $"Gentle close peak {20 * Math.Log10(Peak(gentle)):F1} dBFS");
        CheckClippedClose();
        foreach (var a in new[] { slam, gentle, cycle }) foreach (var v in a) if (!float.IsFinite(v)) { Check(false, "Non-finite sample"); break; }

        // Re-trigger guard: jitter around the detent, the full stop and shut.
        var jitter = Render(new GtDoorSound(rate), t => (t < .2f ? .45f : GtDoorSound.Detent + .01f * MathF.Sin(t * 37), 0), 3, rate);
        var creak = Render(new GtDoorSound(rate), t => (t < .2f ? .25f : .3f + .01f * MathF.Sin(t * 37), 0), 3, rate);
        Check(Peak(Slice(jitter, rate, 3 * rate)) < 1.5f * Peak(Slice(creak, rate, 3 * rate)), "No repeated detent ticks while wobbling about half open");
        var nudge = Render(new GtDoorSound(rate), t => (.002f + .0015f * MathF.Sin(t * 29), 0), 3, rate);
        Check(Peak(nudge) == 0, "A shut door nudged below the unlatch point stays silent");
        var hover = new GtDoorSound(rate);
        var hovered = Render(hover, t => (t < .2f ? 0 : .01f, 0), 1, rate);
        var hoverClose = Render(hover, t => (0, 0), .5f, rate);
        Check(Rms(hoverClose) < .02 * Rms(cycle), "A door that never opened past Arm latches without a thump");

        // Pause and reset release everything and adopt the doors.
        var p = new GtDoorSound(rate);
        Render(p, t => (t < .2f ? 1 : 0, 0), .21f, rate);
        Check(p.Sounding, "Slam is ringing");
        var paused = Render(p, t => (0, 0), .2f, rate, paused: t => true);
        Check(Peak(paused) == 0 && !p.Sounding, "Pause cuts the latch and adds nothing");
        var p2 = new GtDoorSound(rate);
        Render(p2, t => (1, 0), .3f, rate);
        Render(p2, t => (0, 0), .3f, rate, paused: t => true);
        var resumed = Render(p2, t => (0, 0), .5f, rate);
        Check(Peak(resumed) == 0, "A door shut during pause does not latch on resume");
        var r = new GtDoorSound(rate);
        Render(r, t => (t < .2f ? 1 : 0, 0), .21f, rate);
        r.Reset();
        Check(!r.Sounding && Peak(Render(r, t => (0, 0), .5f, rate)) == 0, "Reset silences and adopts");
        // Listener teleport mid-close: no thump at the new place.
        var tp = new GtDoorSound(rate);
        Render(tp, t => (1, 0), .3f, rate);
        Check(Peak(Render(tp, t => (0, 0), .3f, rate, lx: 15)) == 0, "Travel over 8 m adopts quietly");
        foreach (float g in new[] { 0f, float.NaN })
        {
            var m = new GtDoorSound(rate);
            Render(m, t => (1, 0), .3f, rate);
            Check(Peak(Render(m, t => (0, 0), .3f, rate, gain: g)) == 0, $"Gain {g} mutes");
        }
        var bad = new GtDoorSound(rate);
        var nan = new float[1024];
        bad.Mix(nan, 2, GtDoorListener.At(1, 0, float.NaN, 0, 0, 0, 0, 1, 0), 1, 0, false);
        Check(Peak(nan) == 0, "Invalid pose is silent");

        // Gain is linear.
        var half = Render(new GtDoorSound(rate), OpenClose, 3.2f, rate, gain: .5f);
        Check(Math.Abs(Rms(half) / Rms(cycle) - .5) < 1e-4, "Gain is linear");

        // Cabin: seat listener hears duller clicks, keeps the body.
        var seat = Render(new GtDoorSound(rate), OpenClose, 3.2f, rate, lx: -.36f, lz: -.1f, cabin: 1);
        var outside = Render(new GtDoorSound(rate), OpenClose, 3.2f, rate, lx: -.36f, lz: -.1f, cabin: 0);
        var (sl, sh) = Split(seat, rate);
        var (ol, oh) = Split(outside, rate);
        Check(sh < .4 * oh && sl > ol,
            $"Cabin dulls clicks and keeps more body ({10 * Math.Log10(sh / oh):F1} dB high, {10 * Math.Log10(sl / ol):F1} dB low)");

        // Block boundaries and channel layouts.
        foreach (int block in new[] { 64, 256, 1024, 4096 })
        {
            var b = Render(new GtDoorSound(rate), OpenClose, 3.2f, rate, block);
            double ratio = Rms(b) / Rms(cycle);
            Check(ratio > .85 && ratio < 1.15, $"Block {block}: RMS ratio {ratio:F3}");
        }
        var mono = Render(new GtDoorSound(rate), OpenClose, 3.2f, rate, channels: 1);
        double expectedMono = 0;
        for (int i = 0; i < mono.Length; i++) expectedMono = Math.Max(expectedMono, Math.Abs(mono[i] - .5f * (cycle[2 * i] + cycle[2 * i + 1])));
        Check(expectedMono < 1e-6, "Mono is the average of left and right");
        var quad = new GtDoorSound(rate);
        var four = Render(quad, OpenClose, 3.2f, rate, channels: 4);
        double extra = 0;
        for (int i = 0; i < four.Length; i += 4) extra += Math.Abs(four[i + 2]) + Math.Abs(four[i + 3]);
        Check(extra == 0, "Extra channels are untouched");

        // Device rates.
        foreach (int hz in new[] { 22050, 44100, 96000 })
        {
            var d = Render(new GtDoorSound(hz), OpenClose, 3.2f, hz, hz / 94);
            double ratio = Rms(d) / Rms(cycle);
            Check(ratio > .75 && ratio < 1.33, $"{hz} Hz: RMS ratio {ratio:F3}");
            CheckHeldSlam(CloseAfterHold(hz, hz / 94, .1f), hz, hz / 94);
        }

        // 127 · No allocation on the audio thread.
        var alloc = new GtDoorSound(rate);
        var buf = new float[1024];
        int frames = 0;
        alloc.Mix(buf, 2, At(0, 0), 1, 0, false);
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 400; i++)
        {
            float t = i * 512f / rate;
            var (l, rr) = OpenClose(t % 3.2f);
            alloc.Mix(buf, 2, At(l, rr), 1, i % 50 == 0 ? 1 : 0, i == 200);
            frames++;
        }
        Check(GC.GetAllocatedBytesForCurrentThread() == before, "No allocation in Mix");

        Console.WriteLine($"Levels at gain 1, ear 1.5 m from the left door: cycle RMS {20 * Math.Log10(Rms(cycle)):F1} dBFS, "
            + $"peak {20 * Math.Log10(Peak(cycle)):F1} dBFS; slam at 0.4 m peak {20 * Math.Log10(Peak(slam)):F1} dBFS");

        int wav = Array.IndexOf(args, "--wav");
        if (wav >= 0 && wav + 1 < args.Length) Write(args[wav + 1], cycle, rate);
        Console.WriteLine(failures == 0 ? "GtDoorSound: all checks passed" : $"GtDoorSound: {failures} failed");
        return failures == 0 ? 0 : 1;
    }

    static void Write(string path, float[] stereo, int rate)
    {
        using var w = new BinaryWriter(File.Create(path));
        int bytes = stereo.Length * 2;
        w.Write(System.Text.Encoding.ASCII.GetBytes("RIFF")); w.Write(36 + bytes); w.Write(System.Text.Encoding.ASCII.GetBytes("WAVEfmt "));
        w.Write(16); w.Write((short)1); w.Write((short)2); w.Write(rate); w.Write(rate * 4); w.Write((short)4); w.Write((short)16);
        w.Write(System.Text.Encoding.ASCII.GetBytes("data")); w.Write(bytes);
        foreach (var v in stereo) w.Write((short)Math.Clamp(v * 32767, -32768, 32767));
    }
}
