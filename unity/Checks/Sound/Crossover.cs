using System;
using PragueDrive;

static partial class Program
{
    const int CrossoverRate = 48000;

    static float[] SteadyCrossover(DriveFrame frame, int rate = CrossoverRate)
    {
        var sound = new DriveSynth(rate, false);
        Read(sound, frame, rate / 2);
        return Read(sound, frame, rate);
    }

    static double CrossoverPeak(float[] stereo, bool step = false)
    {
        double peak = 0;
        for (int i = step ? 2 : 0; i < stereo.Length; ++i)
            peak = Math.Max(peak, Math.Abs(stereo[i] - (step ? stereo[i - 2] : 0)));
        return peak;
    }

    static void CrossoverChecks()
    {
        var engine = default(MixLevels).With(MixBus.Road, 0).With(MixBus.Ambience, 0);
        var road = default(MixLevels).With(MixBus.Engine, 0).With(MixBus.Ambience, 0);
        var drive = Drive;
        drive.Crossover = true;
        drive.Levels = engine;
        drive.Rpm = 4200;
        drive.Throttle = .96f;
        var loaded = SteadyCrossover(drive);
        double load = Rms(loaded);
        var coast = drive;
        coast.Throttle = 0;
        double unloaded = Rms(SteadyCrossover(coast));
        var idle = coast;
        idle.Rpm = 900;
        idle.Speed = 0;
        idle.Gear = 1;
        var idling = SteadyCrossover(idle);
        var gt = drive;
        gt.Crossover = false;
        double gtDifference = Rms(loaded, SteadyCrossover(gt));
        Check(Tone(idling, CrossoverRate, 30) > .01 && Rms(idling) > .009, "Inline-four idle is missing");
        Check(Tone(loaded, CrossoverRate, 140) > .055 && load > 1.65 * unloaded,
            "Crossover needs an RPM-linked firing order and audible load contrast");
        Check(gtDifference > .025, "Crossover repeats the GT powertrain");

        var inside = drive;
        inside.Cockpit = true;
        var sealedCabin = SteadyCrossover(inside);
        double isolation = Rms(sealedCabin) / load;
        double intake = Tone(sealedCabin, CrossoverRate, 420) / Tone(loaded, CrossoverRate, 420);
        Check(isolation > .30 && isolation < .72 && intake < .62,
            $"Cabin should keep engine pitch while damping exhaust and intake: total {isolation:F3}, third harmonic {intake:F3}");
        var softer = inside;
        softer.Levels = engine.With(MixBus.Master, 25);
        Check(Math.Abs(Rms(SteadyCrossover(softer)) / Rms(sealedCabin) - .125) < .000001,
            "Crossover should follow the existing Master taper");

        var tyres = coast;
        tyres.Levels = road;
        tyres.Speed = 10;
        var townSpeed = SteadyCrossover(tyres);
        tyres.Speed = 20;
        var arterialSpeed = SteadyCrossover(tyres);
        double paceContrast = Rms(arterialSpeed) / Rms(townSpeed);
        Check(paceContrast > 1.65 &&
            Tone(arterialSpeed, CrossoverRate, 266) > 2 * Tone(townSpeed, CrossoverRate, 266),
            "Road bus needs a wheel-speed cue with both engine and throttle off");
        tyres.Cockpit = true;
        Check(Rms(SteadyCrossover(tyres)) < .88 * Rms(arterialSpeed), "Crossover road isolation");
        tyres.Speed = 5;
        double crawl = Tone(SteadyCrossover(tyres), CrossoverRate, 113);
        tyres.Gear = -1;
        Check(Tone(SteadyCrossover(tyres), CrossoverRate, 113) > 2 * crawl, "Crossover reverse mesh missing");
        tyres.Levels = road.With(MixBus.Road, 0);
        Check(Rms(SteadyCrossover(tyres)) < .000001, "Crossover road voice leaked from its bus");

        // The same RPM and pedals across the gear change isolate the
        // brief interruption in pull from the model's simultaneous RPM fall.
        var shift = new DriveSynth(CrossoverRate, false);
        Read(shift, drive, CrossoverRate / 2);
        drive.Gear++;
        var changing = Read(shift, drive, CrossoverRate / 32);
        Read(shift, drive, CrossoverRate / 2);
        Check(Rms(changing) < .92 * Rms(Read(shift, drive, CrossoverRate / 32)) &&
            CrossoverPeak(changing, true) < .15, "Crossover shift needs a soft and brief torque dip");

        drive.Rpm = 6800;
        drive.Speed = 24.5f;
        drive.Horn = true;
        drive.Levels = default;
        double high = CrossoverPeak(SteadyCrossover(drive));
        Check(high > .11 && high < .87, "Full-RPM crossover with horn hit the limiter or lost level");

        CrossoverControls(engine);
        CrossoverDevices(inside);
        CrossoverFiringTexture(engine);
        Console.WriteLine($"PASS  Crossover idle {20*Math.Log10(Rms(idling)):F1}, load {20*Math.Log10(load):F1}, coast {20*Math.Log10(unloaded):F1} dBFS; cabin {20*Math.Log10(isolation):F1} dB; road from 36 to 72 km/h +{20*Math.Log10(paceContrast):F1} dB; high load/horn peak {high:F3}");
    }

    static void CrossoverFiringTexture(MixLevels engine)
    {
        const int firingHz = 100, cycles = 64;
        const int samplesPerCycle = 4 * CrossoverRate / firingHz;
        var frame = Drive;
        frame.Crossover = frame.Cockpit = true;
        frame.Rpm = 30 * firingHz;
        frame.Levels = engine;
        var cycle = new float[2 * samplesPerCycle];
        foreach (float throttle in new[] { .24f, .95f })
        {
            frame.Throttle = throttle;
            var whole = new DriveSynth(CrossoverRate, false);
            var split = new DriveSynth(CrossoverRate, false);
            Read(whole, frame, CrossoverRate);
            Read(split, frame, CrossoverRate);
            var recording = Read(whole, frame, cycles * samplesPerCycle);
            double sum = 0, square = 0;
            for (int n = 0; n < cycles; n++)
            {
                split.Render(cycle, 2, frame);
                for (int i = 0; i < cycle.Length; i++)
                    Check(cycle[i] == recording[n * cycle.Length + i], "Firing variation follows DSP callback size");
                double a = Tone(cycle, CrossoverRate, firingHz);
                sum += a;
                square += a * a;
            }
            double mean = sum / cycles;
            double variation = Math.Sqrt(square / cycles - mean * mean) / mean;
            Check(variation > .008 && variation < .045, $"Crossover pressure variation at {throttle:P0}: {variation:P2}");
            Check(Tone(recording, CrossoverRate, firingHz) > .985 * mean, "Pressure variation moved the firing pitch");
            Console.WriteLine($"Crossover firing pressure at {throttle:P0}: {variation:P2} cycle variation at 3000 rpm");
        }
    }

    static void CrossoverControls(MixLevels engine)
    {
        const int rate = CrossoverRate;
        var car = new DriveModel();
        var mailbox = new DriveMailbox();
        var sound = new DriveSynth(rate, false);
        var reference = new DriveSynth(rate, false);
        var stayingInCrossover = new DriveSynth(rate, false);
        DriveFrame State()
        {
            var state = DriveFrame.FromCar(car, 1, false, false, false);
            state.Levels = engine;
            mailbox.Publish(state, false);
            return mailbox.Read();
        }
        var gt = State();
        const int firstCallback = rate / 2 + 137, secondCallback = rate / 2 + 379;
        var original = Read(reference, gt, firstCallback);
        Read(stayingInCrossover, gt, firstCallback);
        Check(!gt.Crossover && Rms(Read(sound, gt, firstCallback), original) == 0, "Default GT changed");

        Check(car.TrySwitchVehicle(), "Stationary crossover switch");
        var modern = State();
        Check(modern.Crossover && modern.Speed == 0 && modern.Rpm == gt.Rpm, "New car voice was not published at rest");
        var into = Read(sound, modern, secondCallback);
        var expectingGt = Read(reference, gt, secondCallback);
        Read(stayingInCrossover, modern, secondCallback);
        Check(car.TrySwitchVehicle(), "Stationary return to GT");
        var back = Read(sound, State(), rate / 2);
        var expectingCrossover = Read(stayingInCrossover, modern, rate / 2);
        Check(!State().Crossover && CrossoverPeak(into, true) < .05 && CrossoverPeak(back, true) < .05 &&
            Math.Abs(into[0] - expectingGt[0]) < .0005 && Math.Abs(into[1] - expectingGt[1]) < .0005 &&
            Math.Abs(back[0] - expectingCrossover[0]) < .0005 && Math.Abs(back[1] - expectingCrossover[1]) < .0005,
            "Stationary vehicle switch clicks");
        Read(reference, gt, rate / 2);
        Check(Rms(Read(sound, gt, rate / 2), Read(reference, gt, rate / 2)) < .00001,
            "Returning to GT left the alternate voice or disturbed the original");

        // Walking past the parked crossover is quieter and panned, then the
        // same synth follows a passenger from the rails back to the driver's seat.
        modern.Walk = new WalkFrame { Active = true, Motor = .32f, Pan = .65f };
        Read(sound, modern, rate / 2);
        double parked = Rms(Read(sound, modern, rate / 4));
        modern.Walk = new WalkFrame { Active = true };
        var departing = Read(sound, modern, rate / 2);
        Check(parked > .001 && parked < Rms(into) * .55 && CrossoverPeak(departing, true) < .08 &&
            Rms(Read(sound, modern, rate / 4)) < .00001, "Crossover exterior walk attenuation");

        var rider = TramCabinFrame(300, 7);
        var plainCabin = SteadyCrossover(rider);
        rider.Crossover = true;
        Check(Rms(plainCabin, SteadyCrossover(rider)) == 0, "Parked vehicle selection changed the active tram cabin");
        var riding = new float[960];
        for (int i = 0; i < 50; ++i)
        {
            rider.TramCabin = new TramCabinInput(7, 300 + i * .07f, 0, 0, 0, -4.93f);
            sound.Render(riding, 2, rider);
        }
        modern.Walk = default;
        var afterRide = Read(sound, modern, rate / 2);
        Check(Rms(riding) > .012 && Rms(afterRide) > .012 && CrossoverPeak(afterRide, true) < .18 &&
            Math.Abs(afterRide[0] - riding[^2]) < .18,
            $"Boarding the tram and returning to the crossover: ride {Rms(riding):F4}, return {Rms(afterRide):F4}, step {CrossoverPeak(afterRide, true):F4}");

        modern.Levels = engine.With(MixBus.Engine, 0);
        Read(sound, modern, rate / 2);
        Check(Rms(Read(sound, modern, rate / 4)) < .000001, "Crossover engine leaked from its bus");
        modern.Levels = engine.With(MixBus.Master, 0);
        Read(sound, modern, rate / 10);
        Check(Rms(Read(sound, modern, rate / 4)) == 0, "Crossover Master mute is not silent");
        modern.Levels = engine;
        modern.Volume = 0;
        Read(sound, modern, rate / 10);
        Check(Rms(Read(sound, modern, rate / 4)) == 0, "Crossover volume mute is not silent");
        modern.Volume = 1;
        Read(sound, modern, rate / 10);
        modern.Paused = true;
        modern.Horn = true;
        Read(sound, modern, rate / 10);
        Check(Rms(Read(sound, modern, rate / 4)) == 0, "Paused crossover is not silent");
        modern.Paused = modern.Horn = false;
        var resumed = Read(sound, modern, rate / 4);
        Check(Math.Abs(resumed[0]) < .002 && Rms(resumed) > .01 &&
            Tone(resumed, rate, 377) < .004, "Crossover resume fade or leftover horn");

        var block = new float[800];
        for (int i = 0; i < 4; ++i) sound.Render(block, 2, modern);
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 300; ++i)
        {
            modern.Crossover = i % 28 < 21;
            modern.Rpm = 900 + i * 17;
            modern.Speed = i / 15f;
            modern.Throttle = i % 3 * .4f;
            modern.Cockpit = i % 19 < 11;
            mailbox.Publish(modern);
            sound.Render(block, 2, mailbox.Read());
        }
        Check(GC.GetAllocatedBytesForCurrentThread() == before, "Crossover allocated during audio callbacks");
    }

    static void CrossoverDevices(DriveFrame drive)
    {
        // Cross-rate firing cadence and noise floor, plus the device mix
        // channel conventions while the new voice and isolation are active.
        double nominal = Rms(SteadyCrossover(drive));
        foreach (int rate in new[] { 22050, 48000, 96000, 192000 })
        {
            var data = SteadyCrossover(drive, rate);
            Check(Tone(data, rate, 140) > .028 && Math.Abs(Rms(data) / nominal - 1) < .10,
                "Crossover level or pitch depends on device sample rate");
        }
        var mono = Read(new DriveSynth(48000, false), drive, 4096, 1);
        var stereo = Read(new DriveSynth(48000, false), drive, 4096, 2);
        var surround = Read(new DriveSynth(48000, false), drive, 4096, 6);
        for (int i = 0; i < mono.Length; ++i)
        {
            Check(mono[i] == (stereo[2 * i] + stereo[2 * i + 1]) * .5f, "Crossover mono differs from stereo downmix");
            for (int c = 0; c < 6; ++c)
                Check(surround[6 * i + c] == (c < 2 ? stereo[2 * i + c] : 0), "Crossover surround routing");
        }
    }

    static float[] TwoCarsDemo()
    {
        // Both drives follow the same pedal and camera inputs on one flat
        // strip, so model acceleration determines their shift timing.
        const int rate = CrossoverRate, ticks = 120, seconds = 13;
        const int frames = ticks * seconds, gapFrames = ticks / 2;
        var block = new float[2 * rate / ticks];
        var audio = new float[(2 * frames + gapFrames) * block.Length];
        for (int run = 0; run < 2; ++run)
        {
            var car = new DriveModel();
            car.SetEnvironment((x, z) => new DriveSurface(0, DriveSurfaceKind.Asphalt));
            car.Reset(0, 0);
            if (run == 1) Check(car.TrySwitchVehicle(), "Demo crossover switch");
            var sound = new DriveSynth(rate, false);
            var mailbox = new DriveMailbox();
            float highestSpeed = 0, highestRpm = 0;
            int highestGear = 1, gear = 1;
            string name = car.IsCrossover ? "Crossover" : "GT";
            Console.WriteLine($"{name} starts at {run * (seconds + .5):F2} s");
            for (int frame = 0; frame < frames; ++frame)
            {
                float t = (float)frame / ticks;
                float pedal = t < .6f ? 0 : t < 1.9f ? .56f : t < 8.55f ? .98f : t < 9.75f ? 0 :
                    t < 10.35f ? .66f : 0;
                float brake = t >= 10.35f && car.Speed > .15f ? .89f : 0;
                bool parked = t >= 10.35f && car.Speed <= .15f;
                car.Step(1f / ticks, pedal, brake, 0, parked);
                var state = DriveFrame.FromCar(car, .80f, t >= 3.6f && t < 9.5f, false, t >= 12.94f);
                mailbox.Publish(state);
                sound.Render(block, 2, mailbox.Read());
                Array.Copy(block, 0, audio, (run * (frames + gapFrames) + frame) * block.Length, block.Length);
                highestSpeed = Math.Max(highestSpeed, car.Kph);
                highestRpm = Math.Max(highestRpm, car.Rpm);
                highestGear = Math.Max(highestGear, car.Gear);
                if (car.Gear != gear)
                {
                    gear = car.Gear;
                    Console.WriteLine($"  {t,5:F2} s   gear {gear}   {car.Kph,4:F1} km/h   {car.Rpm,4:F0} rpm");
                }
            }
            Console.WriteLine($"  Reached {highestSpeed:F1} km/h and {highestRpm:F0} rpm");
            Check(highestGear == 4 && highestRpm > 3500 && car.Kph < 3, "Demo must reach fourth and brake back to a stop");
        }
        Check(CrossoverPeak(audio) < .87 && CrossoverPeak(audio, true) < .2, "Demo exceeded headroom or clicked");
        return audio;
    }
}
