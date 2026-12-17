using System;
using PragueDrive;

static partial class Program
{
    static void WalkChecks()
    {
        const int hz = 48000;
        var car = new DriveModel();
        car.Reset(0, 0);

        DriveFrame At(float x, int right = 1)
        {
            var f = DriveFrame.FromCar(car, 1, true, true, false);
            var listener = new WalkListener(x, 0, 0, 0, DriveSurfaceKind.Cobble);
            var ears = new WalkAcoustics().Update(ref f, car, listener, right, 0, 0);
            Check(!f.Horn && !f.Cockpit && f.Speed == 0 && f.Rpm == 900, "Parked GT must idle outside");
            var pass = ears.Hear(new DriveObstacle(x + 3, 0, 1, 2, 0), 1, 12, false);
            Check(pass.Level > .8f && pass.Pan * right > .5, "Traffic stays with the walker");
            return f;
        }

        var far = Read(new DriveSynth(hz), At(70), hz/2);
        foreach (int direction in new[] { 1, -1 })
        {
            var near = Read(new DriveSynth(hz), At(-2, direction), hz/2);
            double left = 0, right = 0;
            for (int i = 0; i < near.Length; i += 2)
            {
                left += Math.Pow(near[i] - far[i], 2);
                right += Math.Pow(near[i+1] - far[i+1], 2);
            }
            Check(direction > 0 ? right > 5 * left : left > 5 * right, "Parked GT stereo pan");
            Check(Rms(Read(new DriveSynth(hz), At(-23), hz/2), far) < .20 * Rms(near, far), "GT falloff");
        }

        foreach (float speed in new[] { 1.68f, 4.6f })
        foreach (int fps in new[] { 10, 60, 144 })
        {
            var walk = new WalkAcoustics();
            var frame = Drive;
            void Advance(float d, float dt)
            {
                var listener = new WalkListener(d, 1, speed, d, DriveSurfaceKind.Gravel);
                walk.Update(ref frame, car, listener, 1, 0, dt);
            }
            Advance(0, 0);
            for (int i = 1; i <= 10 * fps; i++) Advance(speed * i / fps, 1f/fps);
            int count = frame.Walk.Step;
            Check(count == (speed < 2 ? 21 : 32), $"Distance cadence at {fps} fps, {speed} m/s");
            Advance(100, 1f/fps);
            Check(frame.Walk.Step == count && frame.Walk.Force == 0, "Jump while walking");
            Advance(0, 0);
            for (int i = 0; i < fps; ++i) Advance(0, 1f/fps);
            Check(frame.Walk.Step == count, "Blocked movement");
            frame.Paused = true;
            Advance(.3f, .1f);
            frame.Paused = false;
            Advance(.3f, 0);
            Check(frame.Walk.Step == count && frame.Walk.Force == 0, "Pause and resume");
        }

        // Quiet approaches ease the landing without changing the distance
        // trigger. A roof cuts wetness, and an indoor floor stays dry.
        WalkFrame Approach(WalkFloor floor, float cover)
        {
            var walk = new WalkAcoustics();
            var frame = Drive;
            frame.Rain = .8f;
            frame.RainCover = cover;
            const float pace = .72f, step = 1f / 60;
            walk.Update(ref frame, car, new WalkListener(0, 1, 0, 0, DriveSurfaceKind.Sidewalk, floor), 1, 0, 0);
            for (int i = 1; i <= 60 && frame.Walk.Step == 0; i++)
            {
                float d = pace * i * step;
                walk.Update(ref frame, car, new WalkListener(d, 1, pace, d, DriveSurfaceKind.Sidewalk, floor), 1, 0, step);
            }
            return frame.Walk;
        }
        var exposed = Approach(WalkFloor.Street, 0);
        var covered = Approach(WalkFloor.Street, 1);
        var indoors = Approach(WalkFloor.Oak, 0);
        Check(exposed.Step == 1 && exposed.Force > .4f && exposed.Force < .5f, "Slow walking lost its quiet contact cue");
        Check(covered.Step == exposed.Step && covered.Force == exposed.Force && exposed.Damp > 2 * covered.Damp && indoors.Damp == 0,
            "Rain or a shelter changed cadence, or wetness reached an indoor floor");

        // Matched random streams isolate the shoe, including its reflection.
        // Changing only the surface must change more than the overall level.
        var ground = new float[5][];
        var street = At(70);
        var control = new DriveSynth(hz, false);
        Read(control, street, hz/8);
        var steady = Read(control, street, hz/2);

        float[] Shoe(DriveSurfaceKind surface, float force, int step)
        {
            var synth = new DriveSynth(hz, false);
            Read(synth, street, hz/8);
            var target = street;
            target.Walk.Surface = surface;
            target.Walk.Step = step;
            target.Walk.Force = force;
            var data = Read(synth, target, hz/2);
            double left = 0, right = 0, rise = 0, contact = 0, detail = 0;
            for (int i = 0; i < data.Length; i++)
            {
                data[i] -= steady[i];
                double power = data[i] * data[i];
                if (i % 2 == 0) left += power;
                else right += power;
                if (i < hz/100) rise += power;     // first 5 ms, stereo
                if (i < hz/5) contact += power;    // first 100 ms
                if (i >= 2) detail += Math.Pow(data[i] - data[i-2], 2);
            }
            Check(step == 1 ? left > 1.5 * right : right > 1.5 * left, "Alternating foot stereo");
            Check(Rms(data) > .0015 && Rms(data) < .020, "Shoe level");
            Check(rise < .035 * contact && detail < .14 * (left + right), "Sharp shoe attack or excessive treble");
            double tail = 0;
            for (int i = hz * 9 / 10; i < data.Length; i++) tail += data[i] * data[i];
            Check(tail < .001, "Replayed shoe on held frame");
            return data;
        }
        for (int i = 0; i < ground.Length; i++)
        {
            ground[i] = Shoe((DriveSurfaceKind)i, .55f, 1);
            for (int j = 0; j < i; j++)
                Check(Rms(ground[i], ground[j]) > .001, "Indistinct material");
        }
        foreach (var surface in new[] { DriveSurfaceKind.Asphalt, DriveSurfaceKind.Grass })
            Check(Rms(Shoe(surface, 1, 2)) > 1.25 * Rms(ground[(int)surface]), "Sprint weight");

        var repeat = new DriveSynth(hz, false);
        control = new DriveSynth(hz, false);
        Read(repeat, street, hz/8);
        Read(control, street, hz/8);
        var stride = street;
        stride.Walk.Surface = DriveSurfaceKind.Sidewalk;
        stride.Walk.Force = .55f;
        double quietest = 1, loudest = 0;
        double leastLate = 1, mostLate = 0;
        for (int step = 1; step <= 15; step += 2)
        {
            stride.Walk.Step = step;
            var struck = Read(repeat, stride, hz/2);
            var plain = Read(control, street, hz/2);
            double energy = 0, late = 0;
            for (int i = 0; i < struck.Length; i++)
            {
                double sample = struck[i] - plain[i];
                double power = sample * sample;
                energy += power;
                if (i >= 2 * hz * .075 && i < 2 * hz * .16) late += power;
            }
            double level = Math.Sqrt(energy / struck.Length);
            quietest = Math.Min(quietest, level);
            loudest = Math.Max(loudest, level);
            leastLate = Math.Min(leastLate, late / energy);
            mostLate = Math.Max(mostLate, late / energy);
        }
        Check(loudest > 1.12 * quietest && loudest < 1.9 * quietest, "Repeated shoe contact variation");
        Check(mostLate - leastLate > .15, "Same-foot steps need different heel-to-forefoot pressure, even at a fixed pace");

        foreach (int rate in new[] { 22050, 96000 })
        {
            var live = new DriveSynth(rate, false);
            var idle = new DriveSynth(rate, false);
            Read(live, street, rate/8);
            Read(idle, street, rate/8);
            double level = Rms(Read(live, stride, rate/2), Read(idle, street, rate/2));
            double usual = Rms(ground[(int)DriveSurfaceKind.Sidewalk]);
            Check(level > .65 * usual && level < 1.55 * usual, "Footfall level varies by device rate");
        }

        var render = new DriveSynth(hz, false);
        var f = At(70);
        var block = new float[1600];
        f.Walk.Force = 1;
        f.Walk.Step = 1;
        render.Render(block, 2, f);
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 160; ++i)
        {
            if (i % 20 == 0) ++f.Walk.Step;
            render.Render(block, 2, f);
        }
        Check(before == GC.GetAllocatedBytesForCurrentThread(), "Walking callback allocations");
        f.Volume = 0;
        Read(render, f, 2048);
        Check(Rms(Read(render, f, 4096)) == 0, "Mute while walking");
        f.Volume = 1;
        Check(Rms(Read(render, f, 12000)) < .008, "Stale step on unmute");
        Console.WriteLine("Foot listener pan, distance, cadence, contact, device rate, mute, pause and allocation checks passed");
    }

    // Leave the idling car, cross three hard surfaces and run on the verge.
    // The second render removes the identical street mix for measurement.
    static (float[] mix, float[] shoes) WalkDemo()
    {
        const int hz = 48000, fps = 60;
        var car = new DriveModel();
        car.Reset(-2, 0);
        var synth = new DriveSynth(hz, false);
        var street = new DriveSynth(hz, false);
        var walk = new WalkAcoustics();
        var a = new float[2 * hz / fps];
        var b = new float[a.Length];
        var mix = new float[2 * hz * 18];
        var shoes = new float[mix.Length];
        float z = 0, peak = 0, jump = 0;
        for (int i = 0; i < fps * 18; i++)
        {
            float t = (float)i / fps;
            var frame = DriveFrame.FromCar(car, .8f, false, false, t >= 17.8f);
            if (t >= 1)
            {
                float speed = t < 1.5f || t >= 16.5f ? 0 : t < 10.5f ? 1.68f : 4.6f;
                z += speed / fps;
                var surface = t < 4.5f ? DriveSurfaceKind.Cobble : t < 7.5f ? DriveSurfaceKind.Sidewalk :
                    t < 10.5f ? DriveSurfaceKind.Asphalt : t < 13.5f ? DriveSurfaceKind.Grass : DriveSurfaceKind.Gravel;
                var listener = new WalkListener(0, z, speed, z, surface);
                var ears = walk.Update(ref frame, car, listener, 1, 0, 1f/fps);
                frame.Car0 = ears.Hear(new DriveObstacle(5, 12 * t - 79, 1, 2, 0), 2, 12, false);
                frame.SetTram(-7, 164 - 8*t - z, 1, 0, 8, t > 15.8f && t < 16 ? 1 : 0, false);
            }
            synth.Render(a, 2, frame);
            frame.Walk.Force = 0;
            street.Render(b, 2, frame);
            for (int j = 0; j < a.Length; j++)
            {
                int offset = i * a.Length + j;
                mix[offset] = a[j];
                shoes[offset] = a[j] - b[j];
                peak = Math.Max(peak, Math.Abs(a[j]));
                if (offset >= 2) jump = Math.Max(jump, Math.Abs(a[j] - mix[offset - 2]));
            }
        }
        double rms = Rms(shoes);
        Console.WriteLine($"18 s walk   shoes {20*Math.Log10(rms):F1} dBFS RMS   mix {20*Math.Log10(Rms(mix)):F1} dBFS RMS   peak {peak:F3}   max step {jump:F3}");
        Check(peak < .75 && jump < .28 && rms > .003 && rms < .012, "Walking mix headroom or loudness");
        return (mix, shoes);
    }
}
