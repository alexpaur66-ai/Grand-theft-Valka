using System;
using PragueDrive;

static partial class Program
{
    static MixLevels TramRoadOnly => default(MixLevels).With(MixBus.Ambience, 0).With(MixBus.Engine, 0);

    static DriveFrame TramCabinFrame(float station, float speed, int chimes = 0, float turn = 0)
    {
        return new DriveFrame { Volume = .8f, Rpm = 900, Levels = TramRoadOnly,
                               TramCabin = new TramCabinInput(speed, station, turn, 0, chimes, -4.93f) };
    }

    static float[] SteadyCabin(float speed, MixLevels levels)
    {
        const int rate = 48000, block = 480;
        var synth = new DriveSynth(rate, false);
        var audio = new float[block * 2];
        for (int i = 0; i < 100; ++i)
        {
            var frame = TramCabinFrame(300 + i * speed / 100, speed);
            frame.Levels = levels;
            synth.Render(audio, 2, frame);
        }
        return audio;
    }

    static void CabinFaders()
    {
        var road = TramRoadOnly;
        var moving = SteadyCabin(8, road);
        double roll = Rms(moving), idle = Rms(SteadyCabin(0, road));
        Check(roll > .02 && roll > 5 * idle && idle > .0001, "Cabin rolling or idle level");
        Check(Rms(SteadyCabin(8, road.With(MixBus.Road, 0))) == 0, "Cabin leaked through Road mute");
        Check(Rms(SteadyCabin(8, road.With(MixBus.Master, 0))) == 0, "Cabin leaked through Master mute");
        var quarter = SteadyCabin(8, road.With(MixBus.Master, 25));
        for (int i = 0; i < moving.Length; ++i)
            Check(quarter[i] == moving[i] * .125f, "Cabin Master is not post limiter");

        // A smooth Road fade must leave the synthesis advancing underneath it.
        var synth = new DriveSynth(48000, false);
        var reference = new DriveSynth(48000, false);
        var block = new float[960];
        var control = new float[960];
        for (int i = 0; i < 64; ++i)
        {
            var frame = TramCabinFrame(300 + i * .08f, 8, turn: .045f);
            reference.Render(control, 2, frame);
            if (i >= 25 && i < 45) frame.Levels = frame.Levels.With(MixBus.Road, 0);
            synth.Render(block, 2, frame);
            if (i == 25) Check(Rms(block) > 0, "Road change cut a playing cabin immediately");
            if (i >= 28 && i < 45) Check(Rms(block) == 0, "Road fade did not reach silence");
            if (i >= 48) Check(Rms(block, control) == 0, "Road mute changed cabin motion or phase");
        }
        Console.WriteLine($"PASS  Cabin Road and Master controls; idle {20*Math.Log10(idle):F1}, rolling {20*Math.Log10(roll):F1} dBFS");
    }

    static void CabinRequests()
    {
        const int rate = 48000;
        var synth = new DriveSynth(rate, false);
        var quiet = new DriveSynth(rate, false);
        var box = new DriveMailbox();
        var clean = new DriveMailbox();
        var block = new float[960];
        var control = new float[960];
        double heard = 0;
        for (int i = 0; i < 95; ++i)
        {
            var frame = TramCabinFrame(300, 0, i >= 14 ? 1 : 0);
            frame.Paused = i >= 17 && i < 54;
            box.Publish(frame);
            synth.Render(block, 2, box.Read());
            frame.TramCabin = frame.TramCabin.WithChimes(0);
            clean.Publish(frame);
            quiet.Render(control, 2, clean.Read());
            if (i >= 14 && i < 17) heard += Rms(block, control);
            if (i == 17) Check(Rms(block, control) > 0, "Pause cut off the sounding cabin note before the fade");
            if (i >= 20 && i < 54) Check(Rms(block) == 0, "Cabin did not reach pause silence");
            if (i >= 54) Check(Rms(block, control) == 0, "The pending low note replayed after pause");
        }
        Check(heard > .025, "The accepted stop request did not sound");

        var press = TramCabinFrame(303, 4);
        box = new DriveMailbox();
        box.Publish(press);
        int serial = box.Read().TramCabin.Chimes;
        foreach (var bus in new[] { MixBus.Road, MixBus.Master })
        {
            var muted = press;
            muted.Levels = muted.Levels.With(bus, 0);
            var next = press.TramCabin.Chimes + 1;
            muted.TramCabin = press.TramCabin.WithChimes(next);
            press.TramCabin = muted.TramCabin;
            box.Publish(muted); // Deliberately skip the muted callback.
            box.Publish(press);
            Check(box.Read().TramCabin.Chimes == serial, "Request queued while its fader was muted");
        }
        uint before = box.Read().TramCabinEpoch;
        var outside = press;
        outside.TramCabin = default;
        box.Publish(outside); // Even a skipped exit changes the DSP epoch.
        box.Publish(press);
        var again = box.Read();
        Check(again.TramCabinEpoch != before && again.TramCabin.Chimes == serial,
              "Reboarding failed to flush the old request");
        Console.WriteLine("PASS  Cabin request, pause before the low note, muted presses and skipped reboarding");
    }

    static void CabinTransitions()
    {
        var synth = new DriveSynth(48000, false);
        var mono = new DriveSynth(48000, false);
        var surround = new DriveSynth(48000, false);
        var wide = new float[480 * 4];
        var stereo = new float[480 * 2];
        var centre = new float[480];
        var box = new DriveMailbox();
        float peak = 0;
        var warm = TramCabinFrame(299, 8);
        box.Publish(warm);
        warm = box.Read();
        synth.Render(stereo, 2, warm);
        mono.Render(centre, 1, warm);
        surround.Render(wide, 4, warm);
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 450; ++i)
        {
            var frame = TramCabinFrame(299 + i * .08f, 8, i < 25 ? 0 : 1, .06f);
            if (i >= 27 && i < 45) frame.TramCabin = default;
            if (i >= 120) frame.TramCabin = frame.TramCabin.At(0, 1, .12f, .993f);
            box.Publish(frame);
            frame = box.Read();
            synth.Render(stereo, 2, frame);
            mono.Render(centre, 1, frame);
            surround.Render(wide, 4, frame);
            for (int j = 0; j < 480; ++j)
            {
                float l = stereo[j * 2], r = stereo[j * 2 + 1];
                Check(centre[j] == .5f * (l + r), "Cabin mono differs from stereo fold");
                Check(wide[j * 4] == l && wide[j * 4 + 1] == r
                      && wide[j * 4 + 2] == 0 && wide[j * 4 + 3] == 0, "Cabin surround front pair");
                peak = Math.Max(peak, Math.Max(Math.Abs(l), Math.Abs(r)));
            }
            if (i == 27) Check(Rms(stereo) > 0, "The cabin cut off at alighting");
            if (i >= 30 && i < 45) Check(Rms(stereo) == 0, "Cabin sound leaked after alighting");
        }
        Check(GC.GetAllocatedBytesForCurrentThread() == before, "Cabin mixer allocated during playback");
        Check(peak > .08f && peak < .87f, "Cabin transition headroom");
        Console.WriteLine("PASS  Cabin boarding and exit fades, stereo/mono/surround, zero allocations");
    }

    static void TramCabinChecks()
    {
        CabinFaders();
        CabinRequests();
        CabinTransitions();
    }
}
