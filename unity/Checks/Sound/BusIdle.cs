using System;
using PragueDrive;

static partial class Program
{
    const float BusX = 67.536f, BusZ = -380.290f;

    static DriveFrame BusFrame(float x, float z, float side = 1)
    {
        var frame = new DriveFrame { Volume = .8f, Walk = new WalkFrame { Active = true } };
        frame.SetDistrict(2.7f, x, z, side, 0);
        return frame;
    }

    static float[] BusOnly(DriveFrame frame, int rate, int time = 1)
    {
        var source = new DriveSynth(rate, false);
        var baseline = new DriveSynth(rate, false);
        var quiet = frame;
        quiet.RestingBus = default;
        Read(source, frame, rate / 4);
        Read(baseline, quiet, rate / 4);
        var active = Read(source, frame, rate * time);
        var normal = Read(baseline, quiet, rate * time);
        for (int i = 0; i < active.Length; ++i) active[i] -= normal[i];
        return active;
    }

    static void BusIdleChecks()
    {
        const int rate = 48000;
        var ground = People().Ground;
        var bus = Array.Find(ground.Obstacles, b => Math.Abs(b.X - 62.82748f) < .02f
            && Math.Abs(b.Z + 384.00286f) < .02f && b.HalfLength > 5.9f);
        var other = Array.Find(ground.Obstacles, b => Math.Abs(b.X - 49.55921f) < .02f
            && Math.Abs(b.Z + 356.72264f) < .02f && b.HalfLength > 5.9f);
        Check(bus.HalfLength > 0 && other.HalfLength > 0, "Baked station buses missing");
        Check(BusFrame(bus.X - 5.996f * bus.S, bus.Z - 5.996f * bus.C).RestingBus.Level > .99999f
            && BusFrame(other.X - 5.996f * other.S, other.Z - 5.996f * other.C).RestingBus.Level == 0,
            "Idle must come from the PŘESTÁVKA bus rear grille only");

        var close = BusFrame(BusX - 3, BusZ);
        var right = BusOnly(close, rate);
        var left = BusOnly(BusFrame(BusX - 3, BusZ, -1), rate);
        double rms = Rms(right), far = Rms(BusOnly(BusFrame(BusX - 16, BusZ), rate));
        double panned = 0, mirrored = 0;
        for (int i = 0; i < right.Length; i += 2)
        {
            panned += right[i+1] * right[i+1] - right[i] * right[i];
            mirrored += left[i+1] * left[i+1] - left[i] * left[i];
        }
        Check(panned > .8 * rms * rms * right.Length && mirrored < -.8 * rms * rms * right.Length,
            "The bus follows the listener's ears");
        Check(rms > .004 && rms < .011 && far > 0 && far < .17 * rms,
            "Idle close to the grille and gently falls back across the yard");
        Check(BusFrame(BusX + 25.1f, BusZ).RestingBus.Level == 0
            && BusFrame(float.NaN, BusZ).RestingBus.Level == 0, "Bus radius and invalid pose rejection");
        Check(Tone(right, rate, 63) > 2.5 * Tone(right, rate, 85), "The idle has a low engine body");
        var inCar = close;
        inCar.Walk = default;
        inCar.Rpm = 900;
        inCar.Cockpit = true;
        double cabin = Rms(BusOnly(inCar, rate));
        Check(cabin > .34 * rms && cabin < .45 * rms, "GT cabin must damp the idle");
        foreach (int hz in new[] { 22050, 96000 })
            Check(Math.Abs(Rms(BusOnly(close, hz)) - rms) < .015 * rms, "Bus idles consistently across device rates");
        foreach (var busMix in new[] { MixBus.Master, MixBus.Ambience })
        {
            var cut = close;
            cut.Levels = cut.Levels.With(busMix, 0);
            Check(Rms(BusOnly(cut, rate)) == 0, "Master and ambience must each mute the bus");
            cut.Levels = cut.Levels.With(busMix, 50);
            Check(Math.Abs(Rms(BusOnly(cut, rate)) / rms - cut.Levels.Gain(busMix)) < .0001,
                "Bus follows the fader taper");
        }

        var live = new DriveSynth(rate, false);
        var normal = new DriveSynth(rate, false);
        var quiet = close;
        quiet.RestingBus = default;
        // Leave the bus on its first purge. The street stream must match
        // exactly in the first off-site sample and through its shared delay.
        Read(live, close, rate * 10);
        Read(normal, quiet, rate * 10);
        (double edge, double level) Texture()
        {
            var active = Read(live, close, rate / 4);
            var background = Read(normal, quiet, rate / 4);
            double sum = 0;
            for (int i = 2; i < active.Length; ++i)
            {
                // The short air noise has more upper-band energy than the body.
                float diff = active[i] - background[i] - (active[i-2] - background[i-2]);
                sum += diff * diff;
            }
            return (Math.Sqrt(sum / active.Length), Rms(active, background));
        }
        var idleTexture = Texture();
        Texture();
        var purgeTexture = Texture();
        Check(purgeTexture.edge > 2 * idleTexture.edge && purgeTexture.level < 1.34 * idleTexture.level,
            $"Air purge must add a restrained wash, RMS {idleTexture.level:G4} to {purgeTexture.level:G4}");
        var offsite = BusFrame(53, -520);
        Check(Rms(Read(live, offsite, rate / 8), Read(normal, offsite, rate / 8)) == 0,
            "No purge, filter or random-sequence residue after travel");
        Read(live, close, rate / 8);
        Read(normal, quiet, rate / 8);
        close.Paused = quiet.Paused = true;
        Read(live, close, rate / 8);
        Read(normal, quiet, rate / 8);
        Check(Rms(Read(live, close, rate / 8)) == 0, "No bus during pause");
        close.Paused = quiet.Paused = false;
        Check(Rms(Read(live, close, rate / 8), Read(normal, quiet, rate / 8)) > .002, "Idle returns after pause");
        close.Volume = 0;
        Read(live, close, rate / 8);
        Check(Rms(Read(live, close, rate / 8)) == 0, "No bus during sound mute");
        close.Volume = .8f;

        // The listener has not moved at callback time but did teleport in
        // the interim. The mailbox must retain that discontinuity.
        var mailbox = new DriveMailbox();
        mailbox.Publish(close);
        var buffers = new float[1024];
        live.Render(buffers, 2, mailbox.Read());
        mailbox.Publish(offsite, advancing: false);
        mailbox.Publish(close);
        Check(mailbox.Read().DistrictEpoch != 0, "Skipped travel still resets the emitter");
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 250; ++i) live.Render(buffers, 2, mailbox.Read());
        Check(GC.GetAllocatedBytesForCurrentThread() == before, "Bus idle allocated on the sound thread");
        Console.WriteLine($"PŘESTÁVKA idle, 3 m / 16 m / cabin: {20*Math.Log10(rms):F1} / "
            + $"{20*Math.Log10(far):F1} / {20*Math.Log10(cabin):F1} dBFS; "
            + $"purge adds {20*Math.Log10(purgeTexture.level / idleTexture.level):F1} dB RMS");
    }

    static float[] BusIdleDemo()
    {
        const int rate = 48000, count = 450, block = rate / 60;
        var sound = new DriveSynth(rate, false);
        var street = People();
        var car = new DriveModel();
        car.Reset(43, -407, 0);
        street.Reset(car);
        var output = new float[count * block * 2];
        var frame = BusFrame(BusX + 11, BusZ + 3);
        Read(sound, frame, rate * 5);
        for (int i = 0; i < count; ++i)
        {
            float t = Math.Min(1, i / 324f);
            float x = BusX + 11 - 8.6f * t, z = BusZ + 3 - 1.7f * t;
            street.Step(car, 1f/60, new DriveObstacle(x, z, .28f, .28f, 0));
            frame.SetDistrict(1.20f - .135f * t, x, z, .67f, -.7424f);
            frame.Murmur = street.Conversations(x, z, .67f, -.7424f);
            var audio = Read(sound, frame, block);
            audio.CopyTo(output, i * audio.Length);
        }
        return output;
    }
}
