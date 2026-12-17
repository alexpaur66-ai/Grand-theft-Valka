using System;
using PragueDrive;

// Footsteps on indoor surfaces. Each floor must sound distinct from the street.
static partial class Program
{
    static readonly WalkFloor[] Floors = { WalkFloor.Street, WalkFloor.Oak, WalkFloor.Parquet, WalkFloor.Rug, WalkFloor.Terrazzo };

    // Share of a contact's energy between lo and hi Hz, from 2 Hz bins.
    static double BandShare(float[] data, int rate, int lo, int hi)
    {
        int frames = data.Length / 2;
        double all = 0, band = 0;
        for (int i = 0; i < frames; i++)
        {
            double v = (data[2*i] + data[2*i+1]) * .5;
            all += v * v;
        }
        for (int f = lo; f <= hi; f += rate / frames)
        {
            // Goertzel recursion for one bin.
            double c = 2 * Math.Cos(2 * Math.PI * f / rate), s1 = 0, s2 = 0;
            for (int i = 0; i < frames; i++)
            {
                double s0 = (data[2*i] + data[2*i+1]) * .5 + c * s1 - s2;
                s2 = s1;
                s1 = s0;
            }
            band += s1 * s1 + s2 * s2 - c * s1 * s2;
        }
        return 2 * band / (frames * all + 1e-30);
    }

    static void IndoorFloorChecks()
    {
        const int hz = 48000;
        var car = new DriveModel();
        car.Reset(0, 0);
        var street = DriveFrame.FromCar(car, 1, true, true, false);
        new WalkAcoustics().Update(ref street, car, new WalkListener(70, 0, 0, 0, DriveSurfaceKind.Sidewalk), 1, 0, 0);

        // 122. The optional argument defaults to the street.
        var plain = new WalkListener(1, 2, 1.5f, 3, DriveSurfaceKind.Cobble);
        Check(plain.Floor == WalkFloor.Street, "Listener floor must default to the street");

        // One isolated contact: the same frame with and without a step.
        var control = new DriveSynth(hz, false);
        Read(control, street, hz/8);
        var steady = Read(control, street, hz/2);
        float[] Contact(WalkFloor floor, int step, float force = .55f, WalkFloor? across = null, int rate = hz)
        {
            var synth = new DriveSynth(rate, false);
            Read(synth, street, rate/8);
            var target = street;
            target.Walk.Surface = DriveSurfaceKind.Sidewalk;
            target.Walk.Step = step;
            target.Walk.Force = force;
            target.Walk.Floor = floor;
            target.Walk.From = across ?? floor;
            target.Walk.Threshold = target.Walk.From != floor;
            var data = Read(synth, target, rate/2);
            if (rate != hz)
            {
                var idle = new DriveSynth(rate, false);
                Read(idle, street, rate/8);
                var reference = Read(idle, street, rate/2);
                for (int i = 0; i < data.Length; i++) data[i] -= reference[i];
            }
            else for (int i = 0; i < data.Length; i++) data[i] -= steady[i];
            return data;
        }

        // 124. Both channels, level, tail, attack and a numerical comparison.
        var one = new float[Floors.Length][];
        var level = new double[Floors.Length];
        var bright = new double[Floors.Length];
        var low = new double[Floors.Length];
        var mid = new double[Floors.Length];
        var high = new double[Floors.Length];
        var late = new double[Floors.Length];
        Console.WriteLine("floor      RMS dBFS   120-300 Hz   300-900 Hz   1.5-6 kHz   after 60 ms");
        for (int k = 0; k < Floors.Length; k++)
        {
            foreach (int step in new[] { 1, 2 })
            {
                var data = Contact(Floors[k], step);
                double left = 0, right = 0, rise = 0, contact = 0, detail = 0, tail = 0, after = 0;
                for (int i = 0; i < data.Length; i++)
                {
                    double power = data[i] * data[i];
                    if (i % 2 == 0) left += power;
                    else right += power;
                    if (i < hz/100) rise += power;
                    if (i < hz/5) contact += power;
                    if (i >= 2) detail += Math.Pow(data[i] - data[i-2], 2);
                    if (i >= hz * 9 / 10) tail += power;
                    if (i >= hz * 6 / 50) after += power;
                }
                Check(step == 1 ? left > 1.5 * right : right > 1.5 * left, $"{Floors[k]}: alternating foot stereo");
                Check(rise < .035 * contact, $"{Floors[k]}: sharp attack");
                Check(tail < .001, $"{Floors[k]}: replayed contact on a held frame");
                if (step == 1)
                {
                    one[k] = data;
                    level[k] = Rms(data);
                    bright[k] = detail / (left + right);
                    late[k] = after / (left + right);
                    low[k] = BandShare(data, hz, 120, 300);
                    mid[k] = BandShare(data, hz, 300, 900);
                    high[k] = BandShare(data, hz, 1500, 6000);
                }
            }
            Console.WriteLine($"{Floors[k],-8} {20*Math.Log10(level[k]),10:F1} {low[k],12:F3} {mid[k],12:F3} " +
                              $"{high[k],11:F4} {late[k],12:F3}");
            Check(level[k] > .0008 && level[k] < .020, $"{Floors[k]}: contact level");
            for (int j = 0; j < k; j++) Check(Rms(one[k], one[j]) > .22 * Math.Max(level[k], level[j]), $"{Floors[k]}: indistinct from {Floors[j]}");
        }
        int S = 0, O = 1, P = 2, R = 3, T = 4;
        Check(low[O] > 1.3 * low[S] && high[O] < .6 * high[S], "Oak: missing warm timber resonance");
        Check(high[P] > 1.5 * high[S] && high[P] > 3 * high[O] && mid[P] > mid[S] && low[P] < low[S],
              "Parquet: herringbone step not brighter than street and oak");
        Check(level[R] < .7 * level[O] && level[R] < .7 * level[S] && level[R] > .25 * level[S]
              && high[R] < high[S] && high[R] < high[P] && late[R] > late[S],
              "Rug: not soft, damped and audible");
        Check(high[T] > high[O] && low[T] < low[O], "Terrazzo: expected a hard contact with less low resonance than oak");
        Check(Rms(Contact(WalkFloor.Oak, 2, 1)) > 1.25 * level[O], "Oak: running weight");

        // A threshold contact sits between the two floors and is never the loudest.
        foreach (var (from, to) in new[] { (WalkFloor.Street, WalkFloor.Oak), (WalkFloor.Oak, WalkFloor.Street),
                                           (WalkFloor.Parquet, WalkFloor.Rug), (WalkFloor.Rug, WalkFloor.Parquet),
                                           (WalkFloor.Terrazzo, WalkFloor.Rug), (WalkFloor.Rug, WalkFloor.Terrazzo) })
        {
            var cross = Contact(to, 1, .55f, from);
            Console.WriteLine($"threshold {from} to {to}: {20*Math.Log10(Rms(cross)):F1} dBFS, differs from {to} by {Rms(cross, one[Array.IndexOf(Floors, to)]) / level[Array.IndexOf(Floors, to)]:F2}");
            double a = level[Array.IndexOf(Floors, from)], b = level[Array.IndexOf(Floors, to)];
            Check(Rms(cross) < Math.Max(a, b) && Rms(cross) > .4 * Math.Min(a, b), $"Threshold {from} to {to} level");
            Check(Rms(cross, one[Array.IndexOf(Floors, to)]) > .15 * b, $"Threshold {from} to {to} not blended");
        }

        // Entry and exit through WalkAcoustics: cadence carries on, the first
        // contact on each new floor is the threshold, nothing is released.
        {
            const int fps = 60;
            const float speed = 1.68f;
            var walk = new WalkAcoustics();
            var frame = Drive;
            int thresholds = 0, lastStep = 0, generation = 0;
            var seen = new System.Collections.Generic.List<WalkFloor>();
            WalkFloor FloorAt(float d) => d < 3 ? WalkFloor.Street : d < 7 ? WalkFloor.Oak : d < 11 ? WalkFloor.Rug
                                        : d < 14 ? WalkFloor.Parquet : WalkFloor.Street;
            walk.Update(ref frame, car, new WalkListener(0, 1, speed, 0, DriveSurfaceKind.Sidewalk), 1, 0, 0);
            generation = frame.Walk.Generation;
            for (int i = 1; i <= 10 * fps; i++)
            {
                float d = speed * i / fps;
                walk.Update(ref frame, car, new WalkListener(d, 1, speed, d, DriveSurfaceKind.Sidewalk, FloorAt(d)), 1, 0, 1f/fps);
                if (frame.Walk.Step != lastStep)
                {
                    lastStep = frame.Walk.Step;
                    Check(frame.Walk.Floor == FloorAt(d), "Contact floor lags the listener");
                    bool change = seen.Count > 0 && seen[seen.Count - 1] != frame.Walk.Floor;
                    Check(frame.Walk.Threshold == change, "Threshold must mark only the first contact on a new floor");
                    if (change) Check(frame.Walk.From == seen[seen.Count - 1], "Threshold source floor");
                    if (change) thresholds++;
                    seen.Add(frame.Walk.Floor);
                }
            }
            Check(frame.Walk.Step == 21 && thresholds == 4, "Indoor cadence or threshold count");
            Check(frame.Walk.Generation == generation, "Changing floor must not release the shoes");

            // 124. Quiet when stopped: standing on oak adds no contact.
            int count = frame.Walk.Step;
            for (int i = 0; i < 2 * fps; i++)
                walk.Update(ref frame, car, new WalkListener(16.8f, 1, 0, 16.8f, DriveSurfaceKind.Sidewalk, WalkFloor.Oak), 1, 0, 1f/fps);
            Check(frame.Walk.Step == count, "Standing indoors must not step");
        }

        // Render that walk: no clicks at doorways, quiet once stopped, and the
        // same samples for short and long buffers.
        float[] Corridor(int block, out double jump, out double still)
        {
            const int fps = 60;
            var synth = new DriveSynth(hz, false);
            var plainSynth = new DriveSynth(hz, false);
            var walk = new WalkAcoustics();
            var buffer = new float[2 * block];
            var reference = new float[2 * block];
            var shoes = new float[2 * hz * 6];
            int written = 0;
            float d = 0;
            jump = still = 0;
            int frames = 0;
            for (int i = 0; written < shoes.Length; i++)
            {
                float t = (float)i / fps;
                float speed = t < 4 ? 1.68f : 0;
                d += speed / fps;
                var floor = d < 2 ? WalkFloor.Street : d < 4 ? WalkFloor.Oak : d < 5.5f ? WalkFloor.Rug : WalkFloor.Parquet;
                var frame = street;
                walk.Update(ref frame, car, new WalkListener(70, d, speed, d, DriveSurfaceKind.Sidewalk, floor), 1, 0, 1f/fps);
                // Render one game frame of audio in blocks of the given size.
                for (frames += hz / fps; frames >= block && written < shoes.Length; frames -= block)
                {
                    synth.Render(buffer, 2, frame);
                    var quiet = frame;
                    quiet.Walk.Force = 0;
                    plainSynth.Render(reference, 2, quiet);
                    for (int j = 0; j < buffer.Length && written < shoes.Length; j++, written++)
                    {
                        shoes[written] = buffer[j] - reference[j];
                        if (written >= 2) jump = Math.Max(jump, Math.Abs(shoes[written] - shoes[written - 2]));
                        if (written >= 2 * hz * 5) still = Math.Max(still, Math.Abs(shoes[written]));
                    }
                }
            }
            return shoes;
        }
        // Both sizes divide one 60 fps frame, so frames land on the same samples.
        var shortBlocks = Corridor(16, out double click, out double rest);
        var longBlocks = Corridor(800, out _, out _);
        Check(Rms(shortBlocks) > .001, "Indoor corridor silent");
        Check(click < .12, $"Click at a doorway ({click:F3})");
        Check(rest < 1e-6, "Footsteps continue after stopping");
        int n = Math.Min(shortBlocks.Length, longBlocks.Length);
        for (int i = 0; i < n; i++) Check(shortBlocks[i] == longBlocks[i], "Block-dependent indoor footsteps");

        // Device rates keep the floors in proportion.
        foreach (int rate in new[] { 22050, 96000 })
        foreach (int k in new[] { O, R })
        {
            double ratio = Rms(Contact(Floors[k], 1, .55f, Floors[k], rate)) / level[k];
            Check(ratio > .65 && ratio < 1.55, $"{Floors[k]} level at {rate} Hz");
        }

        // No allocations on any floor, and mute still reaches silence.
        var render = new DriveSynth(hz, false);
        var f = street;
        var block2 = new float[1600];
        f.Walk.Force = 1;
        f.Walk.Step = 1;
        f.Walk.Floor = WalkFloor.Oak;
        render.Render(block2, 2, f);
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 160; ++i)
        {
            if (i % 20 == 0)
            {
                ++f.Walk.Step;
                f.Walk.From = f.Walk.Floor;
                f.Walk.Floor = Floors[(i / 20) % Floors.Length];
                f.Walk.Threshold = f.Walk.From != f.Walk.Floor;
            }
            render.Render(block2, 2, f);
        }
        Check(before == GC.GetAllocatedBytesForCurrentThread(), "Indoor footstep allocations");
        f.Volume = 0;
        Read(render, f, 2048);
        Check(Rms(Read(render, f, 4096)) == 0, "Mute indoors");
        Console.WriteLine("Indoor floor stereo, timbre, threshold, cadence, stop, block, device rate and allocation checks passed");
    }

    // Walk from the pavement over oak, a rug and parquet, then stop. Shoes only.
    static float[] FloorsDemo()
    {
        const int hz = 48000, fps = 60;
        var car = new DriveModel();
        car.Reset(0, 0);
        var synth = new DriveSynth(hz, false);
        var plain = new DriveSynth(hz, false);
        var walk = new WalkAcoustics();
        var a = new float[2 * hz / fps];
        var b = new float[a.Length];
        var shoes = new float[2 * hz * 14];
        float d = 0;
        for (int i = 0; i < fps * 14; i++)
        {
            float t = (float)i / fps;
            float speed = t < .5f || t > 13 ? 0 : 1.68f;
            d += speed / fps;
            var floor = d < 4 ? WalkFloor.Street : d < 9 ? WalkFloor.Oak : d < 14 ? WalkFloor.Rug : WalkFloor.Parquet;
            var frame = DriveFrame.FromCar(car, .8f, false, false, false);
            walk.Update(ref frame, car, new WalkListener(70, d, speed, d, DriveSurfaceKind.Sidewalk, floor), 1, 0, 1f/fps);
            synth.Render(a, 2, frame);
            frame.Walk.Force = 0;
            plain.Render(b, 2, frame);
            for (int j = 0; j < a.Length; j++) shoes[i * a.Length + j] = 6 * (a[j] - b[j]);
        }
        return shoes;
    }
}
