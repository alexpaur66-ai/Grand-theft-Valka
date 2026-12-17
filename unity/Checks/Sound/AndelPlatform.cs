using System;
using System.IO;
using PragueDrive;

static partial class Program
{
    // A listener stands still beside the middle doorway. Play the exact
    // same tram cycle through two copies of the game mixer to isolate the
    // door machinery from the traction motor, arrival brakes and bell.
    static float[] AndelPlatform()
    {
        const int rate = 48000, fps = 60, n = rate/fps, total = 14*fps;
        var tram = new StreetTram(File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "Track.csv")));
        var gt = FarCar();
        var full = new DriveSynth(rate, false);
        var clean = new DriveSynth(rate, false);
        var box = new DriveMailbox();
        var audio = new float[total*n*2];
        var part = new float[n*2];
        var reference = new float[n*2];
        float x = -21.76f, z = -10.04f;
        double motor = 0, background = 0, signal = 0;
        float peak = 0;
        for (int i = 0; i < total; ++i)
        {
            tram.Step(gt, 1f/fps);
            var frame = new DriveFrame { Rpm = 900, Volume = .8f, Walk = new WalkFrame { Active = true } };
            frame.SetDistrict(2, x, z, .13f, -.99f);
            frame.SetTram(tram.X-x, tram.Z-z, .13f, -.99f, tram.Speed, tram.Bell, tram.Braking);
            var pose = tram.Boxes[0];
            frame.TramDoors = TramDoorListener.At(tram.Doors, tram.X, tram.Z, pose.S, pose.C,
                                                  x, z, .13f, -.99f);
            box.Publish(frame);
            full.Render(part, 2, box.Read());
            frame.TramDoors = default;
            clean.Render(reference, 2, frame);
            double diff = Rms(part, reference);
            float seconds = i/(float)fps;
            if (seconds >= 2.6f && seconds < 3.5f)
            {
                motor += diff;
                background += Rms(reference);
            }
            if (seconds >= 8.3f && seconds < 9.1f) signal += diff;
            if (seconds < 2.4f || seconds > 11 || (seconds > 5 && seconds < 8))
                Check(diff == 0, $"Spurious tram door contribution at {seconds}s");
            for (int j = 0; j < part.Length; ++j) peak = Math.Max(peak, Math.Abs(part[j]));
            Array.Copy(part, 0, audio, i*part.Length, part.Length);
        }
        Check(peak < .87 && motor > .015 && signal > .6 * motor && motor > .45 * background,
              $"Tram doors too quiet or clipped with bell and rolling noise ({motor}, {background}, {signal}, {peak})");
        Console.WriteLine($"PASS  Anděl platform mix, door motor {20*Math.Log10(motor/background):F1} dB " +
                          $"relative to background, whole scene peak {20*Math.Log10(peak):F1} dBFS");
        return audio;
    }

    static void CheckDoorFaders()
    {
        const int rate = 48000;
        double Play(bool cabin, MixLevels levels, bool paused)
        {
            var a = new DriveSynth(rate, false);
            var b = new DriveSynth(rate, false);
            var frame = new DriveFrame { Volume = 1, Cockpit = cabin, Levels = levels, Rpm = 900 };
            var data = new float[960];
            var dry = new float[960];
            double difference = 0;
            for (int i = 0; i < 95; ++i)
            {
                frame.Paused = paused && i >= 15;
                frame.TramDoors = TramDoorListener.At(i/100f, 0, 0, 0, 1, 3.5f, 0, 1, 0);
                a.Render(data, 2, frame);
                frame.TramDoors = default;
                b.Render(dry, 2, frame);
                if (i < 25) continue;
                if (paused) Check(Rms(data) == 0, "Door latch leaked through pause");
                difference += Rms(data, dry);
            }
            return difference;
        }

        MixLevels full = default;
        double street = Play(false, full, false), cabin = Play(true, full, false);
        Check(street > .02 && cabin > .05*street && cabin < .35*street, "GT must damp exterior doors");
        foreach (var bus in new[] { MixBus.Master, MixBus.Ambience })
            Check(Play(false, full.With(bus, 0), false) == 0, $"Door leaked through {bus}");
        Check(Play(false, full, true) == 0, "Door leaked while paused");
        Console.WriteLine("PASS  Tram doors on ambience and master, cockpit damping, pause");
    }
}
