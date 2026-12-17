// Morning layer check. run_check.py copies this file into a scratch checkout
// as unity/Checks/MorningWake/Program.cs next to a copy of Sound.csproj.
// Built without MORNING on a pristine checkout it prints the reference
// hashes; built with MORNING on the installed checkout it prints the same
// hashes (the four existing looks) and runs the morning checks.
using System;
using System.IO;
using System.Security.Cryptography;
using PragueDrive;

static class Program
{
    static int failures;

    static void Check(bool ok, string what)
    {
        Console.WriteLine((ok ? "PASS " : "FAIL ") + what);
        if (!ok) failures++;
    }

    static float[] Read(DriveSynth synth, DriveFrame frame, int frames, int channels = 2)
    {
        var data = new float[frames * channels];
        synth.Render(data, channels, frame);
        return data;
    }

    static double Rms(float[] a, float[] b = null)
    {
        double e = 0;
        for (int i = 0; i < a.Length; i++) { double v = a[i] - (b == null ? 0 : b[i]); e += v * v; }
        return Math.Sqrt(e / a.Length);
    }

    static float Peak(float[] a, float[] b = null)
    {
        float p = 0;
        for (int i = 0; i < a.Length; i++) p = Math.Max(p, Math.Abs(a[i] - (b == null ? 0 : b[i])));
        return p;
    }

    static string Hash(float[] a)
    {
        var bytes = new byte[a.Length * 4];
        Buffer.BlockCopy(a, 0, bytes, 0, bytes.Length);
        return Convert.ToHexString(SHA256.HashData(bytes)).Substring(0, 16).ToLowerInvariant();
    }

    // Listener places. Flat garden: the walk outside the Na Konvářce flat
    // used by the existing garden check. Anděl: the Plzeňská pavement.
    const float GardenX = 7.3f, GardenZ = -2054, ShopX = -6.5f, ShopZ = -17.5f;

    static DriveFrame Walker(float x, float z, float rx, float rz, float rain = 0)
    {
        var f = new DriveFrame { Volume = .86f, Walk = new WalkFrame { Active = true }, Rain = rain };
        f.SetDistrict(54, x, z, rx, rz);
        return f;
    }

    // A real drive model: idle at rest, then pulling away.
    static DriveFrame Car(DriveModel car, float x, float z, float rx, float rz, bool cockpit, float rain = 0)
    {
        var f = DriveFrame.FromCar(car, 1, cockpit, false, false);
        f.Rain = rain;
        f.SetDistrict(car.BodyHeight, x, z, rx, rz);
        return f;
    }

#if MORNING
    static DriveFrame Morning(DriveFrame f, float x, float z, float rx, float rz, float closed = 0) =>
        WithMorning(f, MorningListener.At(true, f.Rain, x, z, rx, rz, closed));

    static DriveFrame WithMorning(DriveFrame f, MorningListener m)
    {
        f.Morning = m;
        return f;
    }
#endif

    // Existing-look scenarios. Rain and daylight are what the looks change
    // in the audio frame; Morning stays off for all of them.
    static void Reference(int rate)
    {
        foreach (var rain in new[] { 0f, .6f })
        {
            var g = Read(new DriveSynth(rate, false), Walker(GardenX, GardenZ, .86f, .51f, rain), rate * 4);
            Console.WriteLine($"HASH garden-walk rain{rain:0.0} {rate} {Hash(g)}");
            var s = Read(new DriveSynth(rate, false), Walker(ShopX, ShopZ, 1, 0, rain), rate * 4);
            Console.WriteLine($"HASH andel-walk rain{rain:0.0} {rate} {Hash(s)}");
            var car = new DriveModel();
            car.Reset(ShopX, ShopZ, 0);
            var synth = new DriveSynth(rate, true);
            var all = new float[0];
            var buf = new float[2 * rate / 60];
            using var sha = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            for (int i = 0; i < 240; i++)
            {
                car.Step(1f / 60, i < 60 ? 0 : .7f, 0, 0, false);
                synth.Render(buf, 2, Car(car, car.X, car.Z, 1, 0, true, rain));
                var bytes = new byte[buf.Length * 4];
                Buffer.BlockCopy(buf, 0, bytes, 0, bytes.Length);
                sha.AppendData(bytes);
            }
            Console.WriteLine($"HASH andel-car rain{rain:0.0} {rate} {Convert.ToHexString(sha.GetHashAndReset()).Substring(0, 16).ToLowerInvariant()}");
        }
    }

    static int Main()
    {
        foreach (int rate in new[] { 44100, 48000 }) Reference(rate);
#if MORNING
        MorningChecks();
#endif
        Console.WriteLine(failures == 0 ? "ALL PASS" : $"{failures} FAILED");
        return failures == 0 ? 0 : 1;
    }

#if MORNING
    static float[] Layer(DriveFrame f, MorningListener m, int rate, int frames)
    {
        var on = Read(new DriveSynth(rate, false), WithMorning(f, m), frames);
        var off = Read(new DriveSynth(rate, false), f, frames);
        for (int i = 0; i < on.Length; i++) on[i] -= off[i];
        return on;
    }

    static double Side(float[] a)
    {
        double left = 0, right = 0;
        for (int i = 0; i < a.Length; i += 2) { left += a[i] * a[i]; right += a[i + 1] * a[i + 1]; }
        return (right - left) / Math.Max(1e-30, right + left);
    }

    static double Db(double v) => 20 * Math.Log10(Math.Max(v, 1e-12));

    static void MorningChecks()
    {
        const int rate = 48000;
        var garden = Walker(GardenX, GardenZ, .86f, .51f);
        var gm = MorningListener.At(true, 0, GardenX, GardenZ, .86f, .51f, 0);
        Check(gm.Present && gm.BirdA > .2f && gm.BirdB > .2f, $"Flat garden hears two perches ({gm.BirdA:F2}, {gm.BirdB:F2})");
        Check(!MorningListener.At(false, 0, GardenX, GardenZ, .86f, .51f, 0).Present, "Other looks: no morning sources");
        Check(!MorningListener.At(true, .02f, GardenX, GardenZ, .86f, .51f, 0).Present, "Wet morning: no morning sources");
        Check(!MorningListener.At(true, 0, float.NaN, GardenZ, 1, 0, 0).Present
              && !MorningListener.At(true, 0, 400, 900, 1, 0, 0).Present, "Invalid or distant listener is silent");

        var birds = Layer(garden, gm, rate, rate * 12);
        var gardenMix = Read(new DriveSynth(rate, false), garden, rate * 12);
        Console.WriteLine($"Garden sparrows: layer RMS {Db(Rms(birds)):F1} dBFS, peak {Db(Peak(birds)):F1} dBFS; existing mix at the same spot RMS {Db(Rms(gardenMix)):F1} dBFS");
        Check(Rms(birds) > 3e-4 && Peak(birds) < .1f, "Garden chirps audible and restrained");
        var turned = Layer(Walker(GardenX, GardenZ, -.86f, -.51f), MorningListener.At(true, 0, GardenX, GardenZ, -.86f, -.51f, 0), rate, rate * 12);
        double s1 = Side(birds), s2 = Side(turned);
        Console.WriteLine($"Stereo side facing / turned: {s1:+0.000;-0.000} / {s2:+0.000;-0.000}");
        Check(Math.Abs(s1) > .05 && Math.Abs(s1 + s2) < .02, "Turning around mirrors the chirps");

        var again = Layer(garden, gm, rate, rate * 12);
        Check(Hash(again) == Hash(birds), "Deterministic: identical renders");

        var shop = Walker(ShopX, ShopZ, 1, 0);
        var sm = MorningListener.At(true, 0, ShopX, ShopZ, 1, 0, 0);
        Check(sm.Present && sm.Shop > .3f && sm.BirdA == 0, $"Anděl pavement hears the shopfront only ({sm.Shop:F2})");
        var front = Layer(shop, sm, rate, rate * 20);
        double early = Rms(front[..(2 * rate * 6)]), late = Rms(front[(2 * rate * 7)..]);
        var shopMix = Read(new DriveSynth(rate, false), shop, rate * 20);
        Console.WriteLine($"Anděl existing mix RMS {Db(Rms(shopMix)):F1} dBFS");
        Console.WriteLine($"Anděl shopfront: before first event {Db(early):F1} dBFS, during {Db(late):F1} dBFS, peak {Db(Peak(front)):F1} dBFS");
        Check(early == 0 && late > 2e-4 && Peak(front) < .1f, "Shutter or trolley after the first wait, restrained");

        // Occlusion: closed flat window or shut car.
        var shut = Layer(garden, MorningListener.At(true, 0, GardenX, GardenZ, .86f, .51f, 1), rate, rate * 12);
        Console.WriteLine($"Closed window / cabin: {Db(Rms(shut)) - Db(Rms(birds)):F1} dB vs open");
        Check(Rms(shut) < .3 * Rms(birds) && Rms(shut) > 0, "Enclosure muffles but keeps the chirps");

        // Faders.
        var cut = garden;
        cut.Levels = cut.Levels.With(MixBus.Ambience, 0);
        Check(Rms(Layer(cut, gm, rate, rate * 6)) == 0, "Surroundings fader at zero removes the layer");
        var master = garden;
        master.Levels = master.Levels.With(MixBus.Master, 0);
        Check(Rms(Read(new DriveSynth(rate, false), WithMorning(master, gm), rate * 3)) == 0, "Master fader at zero is silent");

        // Pause and resume: the layer restarts from its seed after a pause.
        var onSynth = new DriveSynth(rate, false);
        var offSynth = new DriveSynth(rate, false);
        var paused = shop; paused.Paused = true;
        Read(onSynth, WithMorning(shop, sm), rate * 9);
        Read(offSynth, shop, rate * 9);
        Read(onSynth, WithMorning(paused, sm), rate / 4);
        Read(offSynth, paused, rate / 4);
        var tail = Read(onSynth, WithMorning(paused, sm), 512);
        Check(Rms(tail) == 0, "Pause reaches digital silence");
        var a = Read(onSynth, WithMorning(shop, sm), rate * 9);
        var b = Read(offSynth, shop, rate * 9);
        var c = Layer(shop, sm, rate, rate * 9);
        double mismatch = 0;
        for (int i = 0; i < a.Length; i++) mismatch = Math.Max(mismatch, Math.Abs(a[i] - b[i] - c[i]));
        Console.WriteLine($"Resume vs fresh start, largest difference {mismatch:E2}");
        Check(mismatch < 1e-6, "After a pause the layer resumes exactly like a fresh start (no stale event)");

        // Rain arriving mid-call fades the layer out within half a second.
        var wetSynth = new DriveSynth(rate, false);
        var dry = new DriveSynth(rate, false);
        Read(wetSynth, WithMorning(garden, gm), rate * 4);
        Read(dry, garden, rate * 4);
        var raining = garden; raining.Rain = .5f;
        var fadeA = Read(wetSynth, WithMorning(raining, MorningListener.At(true, .5f, GardenX, GardenZ, .86f, .51f, 0)), rate * 3);
        var fadeB = Read(dry, raining, rate * 3);
        float jump = 0;
        for (int i = 2; i < 2 * rate / 10; i++) jump = Math.Max(jump, Math.Abs((fadeA[i] - fadeB[i]) - (fadeA[i - 2] - fadeB[i - 2])));
        double after = Rms(fadeA[(2 * rate * 2)..], fadeB[(2 * rate * 2)..]);
        Console.WriteLine($"Rain mid-call: largest step {jump:E2}, layer after 2 s {after:E2}");
        Check(after == 0, "Rain removes the layer completely");

        // Sample rates.
        foreach (int dev in new[] { 22050, 44100, 96000 })
        {
            var x = Layer(Walker(GardenX, GardenZ, .86f, .51f), gm, dev, dev * 12);
            double diff = Db(Rms(x)) - Db(Rms(birds));
            Console.WriteLine($"{dev} Hz vs 48 kHz: {diff:+0.00;-0.00} dB");
            Check(Math.Abs(diff) < 1.5, $"Level holds at {dev} Hz");
        }

        // Real idle and moving car with the full mix: clipping and allocation.
        foreach (bool cockpit in new[] { false, true })
        {
            var car = new DriveModel();
            car.Reset(GardenX, GardenZ, 30);
            var synth = new DriveSynth(rate, true);
            var buf = new float[2 * rate / 60];
            float full = 0;
            for (int i = 0; i < 600; i++)
            {
                car.Step(1f / 60, i < 240 ? 0 : .6f, 0, 0, false);
                var f = Car(car, car.X, car.Z, .86f, .51f, cockpit);
                synth.Render(buf, 2, Morning(f, car.X, car.Z, .86f, .51f, cockpit ? 1 : 0));
                full = Math.Max(full, Peak(buf));
            }
            long before = GC.GetAllocatedBytesForCurrentThread();
            for (int i = 0; i < 600; i++)
            {
                car.Step(1f / 60, .6f, 0, 0, false);
                var f = Car(car, car.X, car.Z, .86f, .51f, cockpit);
                synth.Render(buf, 2, Morning(f, car.X, car.Z, .86f, .51f, cockpit ? 1 : 0));
                full = Math.Max(full, Peak(buf));
            }
            long bytes = GC.GetAllocatedBytesForCurrentThread() - before;
            Console.WriteLine($"Car {(cockpit ? "cabin" : "outside")}: full mix peak {Db(full):F1} dBFS, {bytes} B allocated over 600 callbacks");
            Check(full < 1 && bytes == 0, $"No clipping and no allocation ({(cockpit ? "cabin" : "outside")})");
        }

        // Mono fold-down keeps the layer.
        var pair = Read(new DriveSynth(rate, false), WithMorning(garden, gm), rate * 2);
        var mono = Read(new DriveSynth(rate, false), WithMorning(garden, gm), rate * 2, 1);
        bool same = true;
        for (int i = 0; i < mono.Length; i++) same &= mono[i] == .5f * (pair[2 * i] + pair[2 * i + 1]);
        Check(same, "Mono output is the exact fold-down");

        // Mailbox carries the listener by value.
        var box = new DriveMailbox();
        box.Publish(WithMorning(garden, gm));
        Check(box.Read().Morning.Present, "Mailbox delivers the morning listener");

        string dir = Environment.GetEnvironmentVariable("MORNING_CLIPS");
        if (!string.IsNullOrEmpty(dir)) Clips(dir);
    }

    // A/B clips: the same inputs with the layer off then on, back to back.
    static void Clips(string dir)
    {
        const int rate = 48000;
        Directory.CreateDirectory(dir);
        void Write(string name, Func<bool, int, DriveFrame> frameAt, int frames, bool ignition)
        {
            var output = new float[2 * frames * (rate / 60) * 2];
            for (int pass = 0; pass < 2; pass++)
            {
                var synth = new DriveSynth(rate, ignition);
                var car = new DriveModel();
                var buf = new float[2 * rate / 60];
                for (int i = 0; i < frames; i++)
                {
                    synth.Render(buf, 2, frameAt(pass == 1, i));
                    Array.Copy(buf, 0, output, (pass * frames + i) * buf.Length, buf.Length);
                }
            }
            using var w = new BinaryWriter(File.Create(Path.Combine(dir, name + ".f32")));
            foreach (var v in output) w.Write(v);
        }
        Write("garden-walk-ab", (on, i) => {
            var f = Walker(GardenX, GardenZ, .86f, .51f);
            return on ? Morning(f, GardenX, GardenZ, .86f, .51f) : f;
        }, 60 * 10, false);
        var idle = new DriveModel(); idle.Reset(GardenX, GardenZ, 30);
        Write("garden-car-idle-ab", (on, i) => {
            if (i == 0) idle.Reset(GardenX, GardenZ, 30);
            idle.Step(1f / 60, 0, 0, 0, false);
            var f = Car(idle, idle.X, idle.Z, .86f, .51f, false);
            return on ? Morning(f, idle.X, idle.Z, .86f, .51f) : f;
        }, 60 * 10, true);
        var moving = new DriveModel();
        Write("andel-car-moving-ab", (on, i) => {
            if (i == 0) moving.Reset(-2, -40, 0);
            moving.Step(1f / 60, i < 60 * 3 ? 0 : .35f, 0, 0, false);
            var f = Car(moving, moving.X, moving.Z, 1, 0, false);
            return on ? Morning(f, moving.X, moving.Z, 1, 0) : f;
        }, 60 * 12, true);
        Write("andel-walk-ab", (on, i) => {
            var f = Walker(ShopX, ShopZ, 1, 0);
            return on ? Morning(f, ShopX, ShopZ, 1, 0) : f;
        }, 60 * 14, false);
    }
#endif
}
