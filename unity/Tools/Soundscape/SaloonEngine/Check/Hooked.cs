#if HOOKED
using System;
using System.Collections.Generic;
using PragueDrive;

// Runs against the production mixer and the historically installed study.
static class Hooked
{
    static float[] Read(DriveSynth synth, DriveFrame frame, int frames)
    {
        var data = new float[frames * 2];
        synth.Render(data, 2, frame);
        return data;
    }

    static double Rms(float[] x) { double e = 0; foreach (var v in x) e += v * (double)v; return Math.Sqrt(e / x.Length); }
    static double Step(float[] x) { double p = 0; for (int i = 2; i < x.Length; i++) p = Math.Max(p, Math.Abs(x[i] - x[i - 2])); return p; }
    static double Peak(float[] x) { double p = 0; foreach (var v in x) p = Math.Max(p, Math.Abs(v)); return p; }
    static double Db(double v) => 20 * Math.Log10(Math.Max(v, 1e-12));

    public static void Run(Action<bool, string, string> check, SortedDictionary<string, object> results)
    {
        var engine = default(MixLevels).With(MixBus.Road, 0).With(MixBus.Ambience, 0);
        var frame = new DriveFrame { Rpm = 3000, Throttle = .6f, Gear = 2, Speed = 10, Volume = 1, Levels = engine };
        var hooked = new SortedDictionary<string, object>();

        // Default frames are unchanged by the hook: Saloon is false.
        var a = new DriveSynth(48000, false); var b = new DriveSynth(48000, false);
        var gt = Read(a, frame, 24000); var gt2 = Read(b, frame, 24000);
        bool same = true; for (int i = 0; i < gt.Length; i++) same &= gt[i] == gt2[i];
        check(same, "Hooked GT default", "identical renders with Saloon unset");

        // Switching into the saloon at rest and back is click-free; the voice differs from the GT.
        var rest = frame; rest.Rpm = 900; rest.Throttle = 0; rest.Speed = 0; rest.Gear = 0;
        var sw = new DriveSynth(48000, false);
        Read(sw, rest, 24000);
        var saloonRest = rest; saloonRest.Saloon = true;
        var into = Read(sw, saloonRest, 24000);
        var back = Read(sw, rest, 24000);
        check(Step(into) < .05 && Step(back) < .05, "Hooked switch", $"largest sample step {Math.Max(Step(into), Step(back)):F4}");

        var s = frame; s.Saloon = true;
        var synth = new DriveSynth(48000, false);
        Read(synth, s, 24000);
        var loud = Read(synth, s, 24000);
        var gtRef = new DriveSynth(48000, false); Read(gtRef, frame, 24000);
        var gtLoud = Read(gtRef, frame, 24000);
        double diff = 0; for (int i = 0; i < loud.Length; i++) diff += Math.Pow(loud[i] - gtLoud[i], 2);
        check(Math.Sqrt(diff / loud.Length) > .01, "Hooked voice differs from GT", $"difference {Db(Math.Sqrt(diff / loud.Length)):F1} dBFS");
        check(Rms(loud) > .01, "Hooked level", $"{Db(Rms(loud)):F1} dBFS engine bus at 3000 rpm, 60 % pedal");
        hooked["engine_bus_3000rpm_dbfs"] = Math.Round(Db(Rms(loud)), 2);

        // With combustion and the street bus down, vehicle selection at the
        // same speed can change only the Road bus. This catches an axle
        // layer computed by the voice but omitted from the final mix.
        var roadGt = frame;
        roadGt.Levels = engine.With(MixBus.Engine, 0).With(MixBus.Road, 100);
        var roadSaloon = roadGt; roadSaloon.Saloon = true;
        var roadA = new DriveSynth(48000, false); var roadB = new DriveSynth(48000, false);
        Read(roadA, roadGt, 24000); Read(roadB, roadSaloon, 24000);
        var ground = Read(roadA, roadGt, 24000); var axle = Read(roadB, roadSaloon, 24000);
        for (int i = 0; i < axle.Length; ++i) axle[i] -= ground[i];
        check(Rms(axle) > .0004, "Hooked axle reaches the Road bus", $"{Db(Rms(axle)):F1} dBFS over identical GT road");

        // Pause: the shared mute ramp silences the saloon and resumes without a click.
        var paused = s; paused.Paused = true;
        Read(synth, paused, 4800);
        var still = Read(synth, paused, 24000);
        var resume = Read(synth, s, 24000);
        check(Peak(still) < 1e-6 && Step(resume) < .05, "Hooked pause",
            $"paused peak {Peak(still):E1}, resume largest step {Step(resume):F4}");

        // Master taper is followed.
        var quiet = s; quiet.Levels = engine.With(MixBus.Master, 25);
        var q1 = new DriveSynth(48000, false); var q2 = new DriveSynth(48000, false);
        Read(q1, s, 24000); Read(q2, quiet, 24000);
        double ratio = Rms(Read(q2, quiet, 24000)) / Rms(Read(q1, s, 24000));
        check(Math.Abs(ratio - .125) < 1e-4, "Hooked master taper", $"ratio {ratio:F5} at Master 25 (crossover check expects 0.125)");

        // Sample rates and allocation through the real render path.
        var rates = new SortedDictionary<string, object>();
        double reference = 0;
        foreach (int rate in new[] { 48000, 22050, 44100, 96000 })
        {
            var r = new DriveSynth(rate, false);
            Read(r, s, rate / 2);
            var x = Read(r, s, rate);
            if (rate == 48000) reference = Rms(x);
            double d = Db(Rms(x) / reference);
            rates[rate.ToString()] = Math.Round(d, 2) + 0.0;
            check(Math.Abs(d) < 1, $"Hooked rate {rate}", $"{Math.Round(d, 2) + 0:+0.00;-0.00;+0.00} dB against 48 kHz");
        }
        hooked["engine_bus_db_vs_48k"] = rates;

        var buffer = new float[1024 * 2];
        var live = new DriveSynth(48000, false);
        for (int i = 0; i < 20; i++) live.Render(buffer, 2, s);
        long start = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 470; i++)
        {
            var f = s; f.Gear = 1 + (i / 60) % 4; f.Throttle = (i / 30) % 2 == 0 ? .8f : 0;
            live.Render(buffer, 2, f);
        }
        long bytes = GC.GetAllocatedBytesForCurrentThread() - start;
        check(bytes == 0, "Hooked allocation", $"{bytes} bytes over 470 callbacks of 1024 frames with shifts and lifts");
        hooked["render_allocated_bytes"] = bytes;
        results["hooked_drivesynth"] = hooked;
    }
}
#endif
