using System;
using PragueDrive;

static partial class Program
{
    static void RainChecks()
    {
        WiperChecks();
        const int hz = 48000;
        var frame = Drive;
        frame.Speed = 0;
        frame.Levels = default(MixLevels).With(MixBus.Engine, 0).With(MixBus.Road, 0);

        // Two synchronized streets, the only difference is the shower.
        float[] Isolate(DriveFrame f, int rate, float intensity = 1)
        {
            var dry = Read(new DriveSynth(rate, false), f, rate / 2);
            f.Rain = intensity;
            var wet = Read(new DriveSynth(rate, false), f, rate / 2);
            for (int i = 0; i < wet.Length; i++) wet[i] -= dry[i];
            return wet;
        }

        static double Brightness(float[] data)
        {
            double energy = 0;
            for (int i = 2; i < data.Length; i++) energy += Math.Pow(data[i] - data[i-2], 2);
            return Math.Sqrt(energy / data.Length) / Rms(data);
        }

        foreach (int rate in new[] { 22050, 48000, 96000, 192000 })
        {
            var rain = Isolate(frame, rate);
            double sum = 0, side = 0;
            for (int i = 0; i < rain.Length; i += 2)
            {
                sum += Math.Pow(rain[i] + rain[i+1], 2);
                side += Math.Pow(rain[i] - rain[i+1], 2);
            }
            Check(Rms(rain) > .006 && Rms(rain) < .016, "Rain level across output rates");
            Check(side > .14 * sum && side < .8 * sum, "Rain stereo spread or mono cancellation");
        }

        var outside = Isolate(frame, hz);
        var quiet = Isolate(frame, hz, .4f);
        Check(Rms(quiet) > .2 * Rms(outside) && Rms(quiet) < .55 * Rms(outside), "Rain intensity");
        Check(Rms(Isolate(frame, hz, float.NaN)) == 0, "Invalid intensity");
        frame.Cockpit = true;
        var inside = Isolate(frame, hz);
        Check(Rms(inside) < .8 * Rms(outside) && Rms(inside) > .32 * Rms(outside)
            && Brightness(inside) < .8 * Brightness(outside), "Cabin should soften rain");
        frame.Cockpit = false;
        frame.Speed = 23;
        var spray = Isolate(frame, hz);
        frame.Grass = 1;
        Check(Rms(spray) > 1.26 * Rms(outside) && Rms(Isolate(frame, hz)) < .85 * Rms(spray), "Tyre wash");
        frame.Levels = frame.Levels.With(MixBus.Ambience, 0);
        Check(Rms(Isolate(frame, hz)) == 0, "Rain bypassed ambience");

        frame = Drive;
        var a = new DriveSynth(hz);
        var b = new DriveSynth(hz);
        var dryStreet = new DriveSynth(hz);
        var part = new float[2 * 251];
        foreach (float amount in new[] { 1f, .3f, 1f, 0f })
        {
            frame.Rain = amount;
            var whole = Read(a, frame, 50 * 251);
            for (int i = 0; i < whole.Length; i += part.Length)
            {
                b.Render(part, 2, frame);
                for (int j = 0; j < part.Length; j++)
                    Check(whole[i+j] == part[j], "Rain depends on buffer size or other synth instances");
            }
            frame.Rain = 0;
            var dry = Read(dryStreet, frame, 50 * 251);
            if (amount == 0)
                for (int i = hz * 2 / 5; i < dry.Length; i++)
                    Check(whole[i] == dry[i], "Rain tail or changed dry generator after switch-off");
        }
        frame.Rain = 1;
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 120; i++)
        {
            frame.Cockpit = i >= 50;
            a.Render(part, 2, frame);
        }
        Check(GC.GetAllocatedBytesForCurrentThread() == before, "Rain allocated on audio thread");
        foreach (bool pause in new[] { true, false })
        {
            frame.Paused = pause;
            frame.Volume = pause ? 1 : 0;
            Read(a, frame, hz / 10);
            Check(Rms(Read(a, frame, 4096)) == 0, "Rain leaked through pause or mute");
            frame.Paused = false;
            frame.Volume = 1;
            Check(Rms(Read(a, frame, hz / 10)) > .025, "Silent on resume");
        }
        // Switch off while the synth is frozen. A dry first frame on
        // resume should not briefly replay the preceding shower.
        a = new DriveSynth(hz);
        b = new DriveSynth(hz);
        foreach (int state in new[] { 0, 1, 2 })
        {
            frame.Paused = state == 1;
            frame.Rain = state == 2 ? 0 : 1;
            var wet = Read(a, frame, hz / 4);
            frame.Rain = 0;
            var dry = Read(b, frame, hz / 4);
            if (state == 2) Check(Rms(wet, dry) == 0, "Rain returned after dry resume");
        }
        Console.WriteLine("Rain intensity, stereo, device rates, cabin, spray, dry recovery, pause and allocation checks passed");
    }

    static void WiperChecks()
    {
        const int hz = 48000;
        var blades = new WiperDrive();
        var moving = new DriveSynth(hz, false);
        var parked = new DriveSynth(hz, false);
        var a = new float[2 * hz / 60];
        var b = new float[a.Length];
        double Brush(DriveFrame f)
        {
            moving.Render(a, 2, f);
            f.WiperSpeed = 0;
            parked.Render(b, 2, f);
            return Rms(a, b);
        }

        var seat = Drive;
        seat.Cockpit = true;
        seat.Rain = 1;
        double up = 0, down = 0;
        // Straddle the world shower shader's wrap, using the unwrapped drive clock.
        blades.Step(0, 127.5f);
        for (int i = 0; i <= 78; ++i)
        {
            float time = 127.5f + i / 60f;
            blades.Step(1, time);
            seat.WiperSpeed = blades.SignedSpeed;
            double level = Brush(seat);
            if (i == 18)
            {
                up = level;
                seat.Paused = true;
                Brush(seat);
                Brush(seat);
                blades.Step(1, time);
                Check(blades.SignedSpeed == seat.WiperSpeed && seat.WiperSpeed > .99f &&
                      Brush(seat) == 0 && Rms(a) == 0, "Mid-sweep pause");
                seat.Paused = false;
            }
            if (i == 53) { down = level; Check(seat.WiperSpeed < -.99f, "Return stroke"); }
            if (i >= 73) Check(level == 0 && seat.WiperSpeed == 0, "Wiping during dwell");
        }
        Check(up > .002 && up < .01 && down > .001 && down < up, "Wet blade balance");

        // Each transition starts mid-sweep. Allow the existing 26 ms fades.
        seat.WiperSpeed = 1;
        void Fade(DriveFrame target, string label)
        {
            Brush(seat);
            Check(Brush(seat) > 0, "No brush after resume");
            Brush(target);
            Brush(target);
            Check(Brush(target) == 0, label);
        }
        var f = seat;
        f.Cockpit = false;
        Fade(f, "Exterior wiper");
        f = seat;
        f.Walk.Active = true;
        Fade(f, "Wiper on foot");
        f = seat;
        f.Rain = 0;
        Fade(f, "Dry wiper");
        f = seat;
        f.Volume = 0;
        Fade(f, "Muted wiper");
        f = seat;
        f.WiperSpeed = float.NaN;
        Fade(f, "Invalid brush speed");
        f = seat;
        f.Levels = seat.Levels.With(MixBus.Ambience, 0);
        Fade(f, "Wiper bypassed surroundings");
        f.Levels = seat.Levels.With(MixBus.Master, 0);
        Fade(f, "Wiper bypassed master");
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 60; i++)
        {
            seat.Rain = i < 30 ? 1 : 0;
            moving.Render(a, 2, seat);
        }
        Check(GC.GetAllocatedBytesForCurrentThread() == before, "Wiper audio allocated");
        Console.WriteLine("Wiper strokes, dwell, pause, view, mix and allocation checks passed");
    }

    // First the game at normal volume, then the same rain in isolation
    // at +12 dB. Start on foot, idle in the GT, then accelerate.
    static float[] RainDemo()
    {
        const int hz = 48000, fps = 60, frames = 16 * fps;
        var car = new DriveModel();
        car.Reset(0, 0);
        var wet = new DriveSynth(hz, false);
        var dry = new DriveSynth(hz, false);
        var block = new float[2 * hz / fps];
        var reference = new float[block.Length];
        int pass = frames * block.Length;
        var data = new float[2 * pass];
        for (int i = 0; i < frames; i++)
        {
            float t = (float)i / fps;
            car.Step(1f / fps, t >= 8 ? .65f : 0, 0, 0, false);
            var frame = DriveFrame.FromCar(car, .8f, t >= 5 && t < 12, false, t >= 15.8f);
            if (t < 5) frame.Walk = new WalkFrame { Active = true, Motor = .07f, Pan = .54f };
            frame.SetDistrict(46, -25, -1690, 1, 0);
            dry.Render(reference, 2, frame);
            frame.Rain = t >= 1 && t < 15 ? 1 : 0;
            wet.Render(block, 2, frame);
            for (int j = 0; j < block.Length; j++)
            {
                int at = i * block.Length + j;
                data[at] = block[j];
                data[pass + at] = 4 * (block[j] - reference[j]);
                Check(Math.Abs(data[at]) < .87 && Math.Abs(data[pass + at]) < .95, "Rain preview peak");
            }
        }
        return data;
    }
}
