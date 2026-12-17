using System;
using PragueDrive;

static partial class Program
{
    const int SaloonRate = 48000;

    static MixLevels SaloonBuses(int engine = 0, int road = 0, int ambience = 0, int master = 100) =>
        default(MixLevels).With(MixBus.Engine, engine).With(MixBus.Road, road)
            .With(MixBus.Ambience, ambience).With(MixBus.Master, master);

    static float[] SaloonSteady(DriveFrame frame, int rate = SaloonRate)
    {
        var synth = new DriveSynth(rate);
        Read(synth, frame, rate / 2);
        return Read(synth, frame, rate);
    }

    static double SaloonStep(float[] samples, float[] previous = null)
    {
        double step = 0;
        for (int i = 0; i < samples.Length; ++i)
        {
            float last = i >= 2 ? samples[i - 2] : previous == null ? 0 : previous[previous.Length - 2 + i];
            step = Math.Max(step, Math.Abs(samples[i] - last));
        }
        return step;
    }

    static void SaloonChecks()
    {
        var frame = Drive;
        frame.Saloon = frame.Cockpit = true;
        frame.Gear = 3;
        frame.Speed = 14;
        frame.Rpm = 3000;
        frame.Throttle = .46f;
        frame.Levels = SaloonBuses(engine: 100);
        var engine = SaloonSteady(frame);
        double reference = Rms(engine);
        Check(reference > .016 && reference < .11 && Tone(engine, SaloonRate, 100) > .009,
            "Saloon engine bus level or four-cylinder firing order");

        var off = frame;
        off.Speed = off.Throttle = 0;
        off.Gear = -1;
        foreach (float rpm in new[] { 0, -1, float.NaN, float.PositiveInfinity })
        {
            off.Rpm = rpm;
            Check(Rms(Read(new DriveSynth(SaloonRate), off, SaloonRate / 2)) == 0,
                "A stopped or invalid saloon engine must not start or grind");
        }
        off.Speed = frame.Speed;
        off.Rpm = 0;
        Check(Rms(SaloonSteady(off)) == 0, "A rolling saloon with no engine RPM has no combustion");

        off.Levels = SaloonBuses(road: 100);
        var stock = off;
        stock.Saloon = false;
        var stockRoad = SaloonSteady(stock);
        var road = SaloonSteady(off);
        double axle = Rms(road, stockRoad);
        Check(axle > .0007 && axle < .025, "Saloon rear axle must reach Road with the engine off");
        off.Levels = SaloonBuses(road: 25);
        stock.Levels = off.Levels;
        Check(Math.Abs(Rms(SaloonSteady(off), SaloonSteady(stock)) / axle - .125) < .002,
            "Saloon axle must follow the Road taper");
        off.Levels = SaloonBuses(ambience: 100);
        stock.Levels = off.Levels;
        Check(Rms(SaloonSteady(off), SaloonSteady(stock)) == 0, "Saloon axle must stay out of Ambience");

        var wet = frame;
        wet.Levels = SaloonBuses(ambience: 100);
        wet.Rain = .75f;
        wet.WiperSpeed = .62f;
        stock = wet;
        stock.Saloon = false;
        var shower = SaloonSteady(wet);
        Check(Rms(shower) > .002 && Rms(shower, SaloonSteady(stock)) == 0,
            "Saloon must preserve the existing cabin rain and wiper path");

        var idle = frame;
        idle.Speed = idle.Throttle = 0;
        idle.Rpm = 1000;
        idle.Gear = 0;
        var reverse = idle;
        reverse.Gear = -1;
        Check(Rms(SaloonSteady(reverse), SaloonSteady(idle)) == 0,
            "Stationary saloon must not grind on load or keep whining in reverse");
        idle.Speed = reverse.Speed = 2.5f;
        var reverseRolling = SaloonSteady(reverse);
        var neutralRolling = SaloonSteady(idle);
        for (int i = 0; i < reverseRolling.Length; i++) reverseRolling[i] -= neutralRolling[i];
        double reverseMesh = Tone(reverseRolling, SaloonRate, 225);
        Check(reverseMesh > .0015, $"Moving reverse whine missing at 225 Hz ({reverseMesh:G4})");

        idle.Speed = 0;
        var shifting = new DriveSynth(SaloonRate, false);
        var holding = new DriveSynth(SaloonRate, false);
        Read(shifting, idle, SaloonRate / 2);
        Read(holding, idle, SaloonRate / 2);
        var firstGear = idle;
        firstGear.Gear = 1;
        var shift = Read(shifting, firstGear, SaloonRate / 8);
        var noShift = Read(holding, idle, SaloonRate / 8);
        double Linkage(int ms)
        {
            int from = ms * (SaloonRate / 1000) * 2;
            int count = 11 * (SaloonRate / 1000) * 2;
            double energy = 0;
            for (int i = from; i < from + count; i++)
            {
                double delta = shift[i] - noShift[i];
                energy += delta * delta;
            }
            return Math.Sqrt(energy / count);
        }
        double outOfGear = Linkage(3), between = Linkage(58), intoGear = Linkage(73);
        Check(outOfGear > 1.8 * between && intoGear > 1.15 * between,
            $"Expected two saloon linkage thuds 70 ms apart ({outOfGear:G4}, {between:G4}, {intoGear:G4})");

        var large = SaloonSteady(frame);
        var split = new DriveSynth(SaloonRate);
        Read(split, frame, SaloonRate / 2);
        var small = new float[480 * 2];
        for (int i = 0; i < large.Length; i += small.Length)
        {
            split.Render(small, 2, frame);
            Check(large.AsSpan(i, small.Length).SequenceEqual(small),
                "Partitioning a saloon replay into callbacks changed samples");
        }

        var cut = frame;
        cut.Levels = SaloonBuses(engine: 25);
        Check(Math.Abs(Rms(SaloonSteady(cut)) / reference - .125) < .003, "Saloon Engine taper");
        cut.Levels = SaloonBuses(engine: 100, master: 25);
        Check(Math.Abs(Rms(SaloonSteady(cut)) / reference - .125) < .003, "Saloon Master taper");

        double spread = 0;
        foreach (int rate in new[] { 16000, 22050, 44100, 96000, 192000 })
        {
            var data = SaloonSteady(frame, rate);
            double difference = Math.Abs(20 * Math.Log10(Rms(data) / reference));
            spread = Math.Max(spread, difference);
            Check(difference < 1.1 && Tone(data, rate, 100) > .009, "Saloon level and firing order at " + rate);
        }

        var mono = new DriveSynth(SaloonRate);
        var stereo = new DriveSynth(SaloonRate);
        var modern = frame;
        modern.Crossover = true;
        modern.Saloon = false;
        var dual = modern;
        dual.Saloon = true;
        Check(Rms(SaloonSteady(dual), SaloonSteady(modern)) == 0, "Crossover takes precedence over stale Saloon flag");
        var last = Read(stereo, modern, 8192);
        Read(mono, modern, 8192, 1);
        double step = 0;
        foreach (var next in new[] { frame, modern, frame })
        {
            var data = Read(stereo, next, 2048);
            var downmix = Read(mono, next, 2048, 1);
            step = Math.Max(step, SaloonStep(data, last));
            for (int i = 0; i < downmix.Length; i++)
                Check((data[2*i]+data[2*i+1])*.5f == downmix[i], "Saloon mono and stereo must track the same swap");
            last = data;
        }
        Check(step < .06, "Saloon swaps introduced a discontinuity");

        var swapWhileMuting = modern;
        swapWhileMuting.Paused = true;
        var shortPause = Read(stereo, swapWhileMuting, 512);
        var crossoverResume = Read(stereo, modern, 2048);
        Check(SaloonStep(shortPause, last) < .06 && SaloonStep(crossoverResume, shortPause) < .06,
            "A car swap during the pause fade must stay continuous");

        frame.Gear = -1;
        Read(stereo, frame, 512);
        var pause = frame;
        pause.Paused = true;
        pause.Gear = 1;
        Read(stereo, pause, 8192);
        Check(Rms(Read(stereo, pause, 2048)) == 0, "Saloon pause must reach digital silence");
        var resume = Read(stereo, frame, 8192);
        Check(SaloonStep(resume) < .05 && Rms(resume) > .005, "Saloon reverse resumes without a queued grind or click");

        var block = new float[2048];
        frame.Rain = .75f;
        frame.WiperSpeed = .6f;
        stereo.Render(block, 2, frame);
        long bytes = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 470; ++i)
        {
            frame.Gear = i % 70 < 35 ? 2 : 3;
            frame.Throttle = i % 68 < 40 ? .8f : .03f;
            stereo.Render(block, 2, frame);
        }
        Check(GC.GetAllocatedBytesForCurrentThread() == bytes, "Saloon render allocated during replay");
        var demo = SaloonRollingDemo(true);
        double peak = 0;
        foreach (float sample in demo) peak = Math.Max(peak, Math.Abs(sample));
        Check(peak < .84 && Rms(demo) > .022, "Full wet/dry saloon replay level or headroom");
        Console.WriteLine($"Saloon engine {20*Math.Log10(reference):F1} dBFS   axle {20*Math.Log10(axle):F1} dBFS   " +
            $"rates within {spread:F2} dB   swap step {step:F4}   full mix peak {20*Math.Log10(peak):F1} dBFS   0 B allocated");
    }

    // Same inputs and surroundings for each render. These are synthetic
    // saloon controls until the actual saloon dynamics profile is available.
    static float[] SaloonRollingDemo(bool saloon)
    {
        var synth = new DriveSynth(SaloonRate, false);
        var audio = new float[12 * SaloonRate * 2];
        var block = new float[480 * 2];
        for (int i = 0; i < audio.Length / block.Length; ++i)
        {
            float t = i * .01f;
            float pull = Math.Clamp(t / 3, 0, 1);
            float coast = Math.Clamp((t - 9) / 3, 0, 1);
            var f = new DriveFrame {
                Volume = .8f, Saloon = saloon, Crossover = !saloon, Cockpit = t < 6,
                Speed = 4.5f + 11 * pull - 6 * coast, Braking = t >= 10,
                Rpm = t < 2.7f ? 1900 + 1100 * t : 2700 + 160 * (t - 3) - 1350 * coast,
                Gear = t < 2.7f ? 2 : 3, Throttle = t < 2.5f ? .74f : t < 2.9f ? .09f : t < 8.6f ? .29f : 0,
                Rain = .66f * Math.Clamp((t - 4) / 2, 0, 1),
                WiperSpeed = .69f * MathF.Sin(4.4f * t),
                Cobbles = .5f * Math.Clamp((t - 9) / 2, 0, 1),
                Car0 = Hear(t - 6, -6, 8)
            };
            synth.Render(block, 2, f);
            Array.Copy(block, 0, audio, i * block.Length, block.Length);
        }
        return audio;
    }
}
