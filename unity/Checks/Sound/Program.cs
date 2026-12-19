using System;
using System.Diagnostics;
using System.IO;
using System.Threading;
using PragueDrive;

static partial class Program
{
    static void Check(bool ok, string description)
    {
        if (!ok) throw new InvalidOperationException(description);
    }

    static DriveFrame Drive => new DriveFrame {
        Rpm = 3600, Throttle = .8f, Gear = 3, Speed = 16, Volume = 1
    };

    static float[] Read(DriveSynth synth, DriveFrame frame, int frames, int channels = 2)
    {
        var data = new float[frames * channels];
        synth.Render(data, channels, frame);
        return data;
    }

    static double Rms(float[] data, float[] reference = null)
    {
        double energy = 0;
        for (int i = 0; i < data.Length; i++)
        {
            double sample = data[i] - (reference == null ? 0 : reference[i]);
            energy += sample * sample;
        }
        return Math.Sqrt(energy / data.Length);
    }

    static double Tone(float[] data, int rate, int hz)
    {
        // Analyse an interleaved stereo buffer at one frequency.
        double re = 0, im = 0;
        for (int i = 0; i < data.Length; i += 2)
        {
            double v = (data[i] + data[i+1]) * .5;
            double omega = i * Math.PI * hz / rate;
            re += v * Math.Cos(omega);
            im += v * Math.Sin(omega);
        }
        return Math.Sqrt(re*re + im*im) * 4 / data.Length;
    }

    static void Device(int rate)
    {
        var synth = new DriveSynth(rate);
        var frame = Drive;
        frame.Horn = true;
        frame.Car0 = Hear(3, 2, 10);
        var mono = new DriveSynth(rate);
        Read(synth, frame, rate / 4);
        Read(mono, frame, rate / 4, 1);
        var data = Read(synth, frame, rate);
        var downmix = Read(mono, frame, rate, 1);
        double lateral = 0, dc = 0;
        for (int i = 0; i < downmix.Length; i++)
        {
            float l = data[2*i], r = data[2*i+1];
            Check((l+r)*.5f == downmix[i], "Mono must equal stereo sum / 2");
            lateral += Math.Abs(l-r);
            dc += downmix[i];
        }
        Check(lateral / rate > .004, "Missing stereo spread");
        Check(Math.Abs(dc / rate) < .002, "Unexpected DC offset");
        Check(Tone(data, rate, 377) > .036 && Tone(data, rate, 448) > .036, "Both horn reeds must track device rate");
        Check(Rms(data) > .044 && Rms(data) < .25, "Horn plus engine loudness");
        frame.Paused = true;
        var tail = Read(synth, frame, rate / 4);
        for (int i = rate / 10; i < tail.Length; ++i) Check(tail[i] == 0, "Pause must reach digital silence");
        Check(Rms(Read(synth, frame, 4096)) == 0, "No audio during pause");
        frame.Paused = frame.Horn = false;
        var resume = Read(synth, frame, rate / 4);
        Check(Math.Abs(resume[0]) < .02 && Rms(resume) > .025, "Resume fade and powertrain");
        frame.Volume = 0;
        Read(synth, frame, rate / 10);
        Check(Rms(Read(synth, frame, 4096)) == 0, "Mute must reach digital silence");
        Console.WriteLine($"{rate,6} Hz   horn {20*Math.Log10(Rms(data)):0.0} dBFS   stereo, mono, pause, resume and mute passed");
    }

    static void District()
    {
        // A stationary walker beyond the parked GT, before the first bird.
        const int hz = 48000;
        var town = new DriveFrame { Volume = .8f, Walk = new WalkFrame { Active = true } };
        town.SetDistrict(0, 0, 0, 0, 1);
        var hill = town;
        hill.SetDistrict(67, -163, -1919, 0, 1);
        var reverse = town;
        reverse.SetDistrict(0, 0, 0, 0, -1);

        // The first difference emphasises upper frequencies. The hill
        // should have less low rumble even after correcting for level.
        static (double balance, double brightness) Measure(float[] data)
        {
            double left = 0, right = 0, detail = 0;
            for (int i = 2; i < data.Length; i += 2)
            {
                left += data[i] * data[i];
                right += data[i+1] * data[i+1];
                detail += Math.Pow(data[i] - data[i-2], 2) + Math.Pow(data[i+1] - data[i-1], 2);
            }
            return (right / left, Math.Sqrt(detail / (left + right)));
        }

        var synth = new DriveSynth(hz);
        var low = Read(synth, town, hz * 2);
        var high = Read(new DriveSynth(hz), hill, hz * 2);
        var street = Measure(low);
        Check(street.balance < .65 && Measure(Read(new DriveSynth(hz), reverse, hz * 2)).balance > 1.55,
            "Distant traffic should follow the valley when looking back");
        Check(Rms(high) > .001 && Rms(high) < .67 * Rms(low) && Rms(low) < .008,
            "Uphill wind and street levels");
        Check(Measure(high).brightness > 1.5 * street.brightness, "Missing change of tone uphill");
        var steady = new DriveSynth(hz);
        Read(steady, town, hz * 2);
        Check(Rms(Read(synth, hill, 192), Read(steady, town, 192)) < .0002,
            "Abrupt change of ambience on travel");
        Console.WriteLine($"Anděl and Pod Děvínem on foot   {20*Math.Log10(Rms(low)):F1} / {20*Math.Log10(Rms(high)):F1} dBFS");
    }

    static void Voices()
    {
        var frame = Drive;
        var synth = new DriveSynth(48000);
        Read(synth, frame, 14400);
        float[] baseline = Read(synth, frame, 24000);
        var changed = new DriveFrame[11];
        Array.Fill(changed, frame);
        changed[0].Paving = 1;
        changed[1].Cobbles = 1;
        changed[2].Grass = 1;
        changed[3].Gravel = 1;
        changed[4].Bump = .7f;
        changed[5].Impact = .8f;
        changed[6].Braking = true;
        changed[7].Gear = 4;
        changed[8].Gear = -1;
        changed[9].Slip = 1;
        changed[10].Cockpit = true;
        string[] labels = { "tiles", "cobble", "grass", "gravel", "curb", "impact", "brakes", "upshift", "reverse", "slip", "cockpit" };
        for (int i = 0; i < changed.Length; i++)
        {
            var probe = new DriveSynth(48000);
            Read(probe, frame, 14400);
            var samples = Read(probe, changed[i], 24000);
            double diff = Rms(samples, baseline);
            Console.WriteLine($"{labels[i],10}   RMS {20*Math.Log10(Rms(samples)):0.0} dBFS   difference {diff:0.0000}");
            Check(diff > .001, "No audible response from " + labels[i]);
        }

        // Lock the combustion order to two firings per revolution even with
        // the idle flutter, then check transposition by an exact octave.
        foreach (int rpm in new[] { 1800, 3600 })
        {
            int freq = rpm / 30;
            frame.Rpm = rpm;
            Read(synth, frame, 24000);
            var data = Read(synth, frame, 48000);
            double energy = 0;
            for (int hz = freq - 2; hz <= freq + 2; hz++)
                energy += Math.Pow(Tone(data, 48000, hz), 2);
            Check(Math.Sqrt(energy) > .011, $"Expected firing order near {freq} Hz");
        }
    }

    static void Intake()
    {
        // At a fixed road speed and RPM, subtract matching noise streams
        // to hear only what opening the throttle adds.
        const int rate = 48000;
        float[] Hold(float throttle)
        {
            var frame = Drive;
            frame.Speed = 17;
            frame.Rpm = 3900;
            frame.Throttle = throttle;
            var synth = new DriveSynth(rate);
            Read(synth, frame, rate / 2);
            return Read(synth, frame, rate);
        }
        var pull = Hold(1);
        var coast = Hold(0);
        for (int i = 0; i < pull.Length; i++) pull[i] -= coast[i];
        double level = Rms(pull), fifth = 0, hiss = 0;
        // Five times the 130 Hz firing rate, allowing for flutter.
        for (int hz = 643; hz <= 657; hz++) fifth += Math.Pow(Tone(pull, rate, hz), 2);
        // Second differences emphasise hiss while rejecting low engine orders.
        for (int i = 4; i < pull.Length; i++)
            hiss += Math.Pow(pull[i] - 2 * pull[i-2] + pull[i-4], 2);
        Check(level > .03 && Math.Sqrt(fifth) > .30 * level, "Missing loaded intake harmonic");
        Check(Math.Sqrt(hiss / pull.Length) < .08 * level, "Throttle adds excessive hiss");
    }

    static void Tram()
    {
        const int hz = 48000;
        var frame = Drive;
        var quiet = Read(new DriveSynth(hz), frame, 24000);
        frame.SetTram(300, 0, 1, 0, 10, 1, true);
        Check(Rms(Read(new DriveSynth(hz), frame, 24000), quiet) == 0,
            "A tram outside hearing range changed the engine mix");

        foreach (int side in new[] { -1, 1 })
        {
            var synth = new DriveSynth(hz);
            frame.SetTram(5 * side, 0, 1, 0, 0, 1, true);
            var sound = Read(synth, frame, 24000);
            double near = 0, far = 0;
            for (int i = 0; i < sound.Length; ++i)
            {
                double v = sound[i] - quiet[i];
                if (i % 2 == (side == 1 ? 1 : 0)) near += v * v;
                else far += v * v;
            }
            Check(near > 6 * far && Rms(sound, quiet) > .017, "Tram bell stereo direction or gain");
            Check(Tone(sound, hz, 888) > .018, "Casting resonance missing");
            var tail = Read(synth, frame, hz * 2);
            Check(Tone(tail, hz, 888) < .008, "Sustained bell flag repeatedly struck the bell");
            frame.Paused = true;
            Read(synth, frame, 4096);
            Check(Rms(Read(synth, frame, 4096)) == 0, "Tram was audible on the map");
            frame.Paused = false;
        }
        frame.SetTram(3, 0, 1, 0, 8, 0, false);
        var rolling = Read(new DriveSynth(hz), frame, 24000);
        Check(Rms(rolling, quiet) > .01, "Missing tram traction and rail sound");
        frame.SetTram(3, 0, 1, 0, 8, 0, true);
        Check(Rms(Read(new DriveSynth(hz), frame, 24000), rolling) > .003, "Missing tram brake rub");
        Console.WriteLine("Tram distance, left/right bell, decay, traction, brakes and pause passed");
    }

    static void FourTires()
    {
        var car = new DriveModel();
        car.SetEnvironment((x, z) => new DriveSurface(0, x < 0
            ? (z > 0 ? DriveSurfaceKind.Sidewalk : DriveSurfaceKind.Grass)
            : (z > 0 ? DriveSurfaceKind.Cobble : DriveSurfaceKind.Gravel)));
        car.Reset(0, 0);
        var idle = DriveFrame.FromCar(car, .85f, false, false, false);
        Check(idle.Paving == .25f && idle.Cobbles == .25f && idle.Grass == .25f && idle.Gravel == .25f,
            "Each tire contributes its own road surface");
        var key = Read(new DriveSynth(48000), idle, 20480);
        var hotplug = Read(new DriveSynth(48000, false), idle, 20480);
        Check(Rms(key, hotplug) > .008, "Starter must play on first ignition only");
        Check(Rms(hotplug) > .01, "Idle must be audible after a device reset");
        var mailbox = new DriveMailbox();
        var synth = new DriveSynth(48000);
        mailbox.Publish(idle);
        Read(synth, mailbox.Read(), 30000);
        idle.Horn = true;
        mailbox.Publish(idle);
        idle.Horn = false;
        mailbox.Publish(idle);
        Check(Tone(Read(synth, mailbox.Read(), 4800), 48000, 377) > .03, "Short tap must be audible");
        Read(synth, mailbox.Read(), 20000);
        idle.Paused = true;
        idle.Horn = true;
        mailbox.Publish(idle);
        Read(synth, mailbox.Read(), 4096);
        idle.Paused = idle.Horn = false;
        mailbox.Publish(idle);
        Check(Tone(Read(synth, mailbox.Read(), 4800), 48000, 377) < .02, "No delayed horn from pause");
        Console.WriteLine("Four independent tires, idle and starter, hotplug and horn timing passed");
    }

    static void Headroom()
    {
        var synth = new DriveSynth(48000);
        var chunk = new float[2048];
        var frame = Drive;
        frame.Rpm = 7400;
        frame.Speed = 24.5f;
        frame.Throttle = frame.Slip = frame.Cobbles = 1;
        frame.Horn = frame.Braking = true;
        Fleet(ref frame);
        float peak = 0, last = 0, step = 0;
        for (int i = 0; i < 250; i++)
        {
            frame.Bump = i % 6 == 0 ? 1 : 0;
            frame.Impact = i % 13 == 0 ? 1 : 0;
            frame.Roll = i % 32 - 16;
            frame.Gear = i % 32 < 16 ? 3 : 4;
            synth.Render(chunk, 2, frame);
            for (int j = 0; j < chunk.Length; j += 2)
            {
                peak = Math.Max(peak, Math.Max(Math.Abs(chunk[j]), Math.Abs(chunk[j+1])));
                step = Math.Max(step, Math.Abs(chunk[j] - last));
                last = chunk[j];
            }
        }
        Check(peak > .50 && peak < .87 && step < .4, "Simultaneous peaks must stay bounded and continuous");
        Console.WriteLine($"Stress test with sustained horn, skidding and simultaneous impacts   peak {peak:0.000}   max step {step:0.000}");
    }

    static void Continuity()
    {
        const int size = 511;
        var a = new DriveSynth(44100);
        var b = new DriveSynth(44100);
        var frame = Drive;
        frame.Cobbles = 1;
        frame.SetDistrict(44, 12, -1865, 0, 1);
        frame.Bump = .8f;
        frame.Slip = .6f;
        frame.Horn = true;
        Fleet(ref frame);
        var small = new float[size * 2];
        void CompareBlocks(DriveFrame test)
        {
            var large = Read(a, test, size * 116);
            for (int i = 0; i < large.Length; i += small.Length)
            {
                b.Render(small, 2, test);
                for (int j = 0; j < small.Length; j++) Check(large[i+j] == small[j], "Block-dependent DSP");
            }
        }
        CompareBlocks(frame);
        CompareBlocks(Drive); // All cars suddenly disappear on a map jump.
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 80; i++) b.Render(small, 2, frame);
        Check(GC.GetAllocatedBytesForCurrentThread() == before, "Audio thread allocations");
        frame.SetDistrict(float.NaN, float.PositiveInfinity, 0, 1, 0);
        frame.Speed = float.PositiveInfinity;
        frame.Rpm = frame.Slip = float.NaN;
        frame.Impact = float.NegativeInfinity;
        var wide = Read(b, frame, 1024, 6);
        for (int i = 0; i < wide.Length; i++)
            Check(float.IsFinite(wide[i]) && (i % 6 < 2 || wide[i] == 0), "Nonfinite or invalid surround signal");
        Array.Fill(small, 1f);
        a.Render(small, 3, frame);
        Check(Rms(small) == 0, "Invalid buffers must be cleared");
        Console.WriteLine("Identical playback across buffer sizes, zero steady-state callback allocations and clean surround output");
    }

    static void Handoff()
    {
        var mailbox = new DriveMailbox();
        var audible = new DriveFrame { Volume = 1, Horn = true };
        mailbox.Publish(audible);
        audible.Horn = false;
        mailbox.Publish(audible);
        var tap = mailbox.Read();
        Check(tap.Tap == 1 && !tap.Horn, "Short horn tap lost between callbacks");

        foreach (float volume in new[] { 0, float.NaN, float.PositiveInfinity })
        {
            var muted = new DriveFrame { Volume = volume, Horn = true };
            mailbox.Publish(muted);
            muted.Horn = false;
            mailbox.Publish(muted);
            mailbox.Publish(audible);
            Check(mailbox.Read().Tap == tap.Tap, "Muted horn replayed after skipped callbacks");
        }

        const int frames = 100000;
        var writer = new Thread(() => {
            for (int i = 1; i <= frames; i++)
                mailbox.Publish(new DriveFrame { Rpm = i, Speed = -i, Gear = i, Cobbles = i });
        });
        writer.Start();
        int last = 0;
        do
        {
            var f = mailbox.Read();
            Check(f.Gear >= last && f.Rpm == f.Gear && f.Speed == -f.Gear && f.Cobbles == f.Gear,
                "Main and audio threads exchanged a torn frame");
            last = f.Gear;
        } while (writer.IsAlive);
        writer.Join();
        Check(mailbox.Read().Gear == frames, "Missed final handoff");
        Console.WriteLine("100000 game-to-audio publications and short horn tap passed");
    }

    // Same listener, seed and GT distance at each height. No nearby tram or traffic.
    static float[] DistrictDemo()
    {
        const int hz = 48000, fps = 60, frames = 10 * fps;
        var block = new float[2 * hz / fps];
        var output = new float[2 * frames * block.Length];
        for (int scene = 0; scene < 2; ++scene)
        {
            var synth = new DriveSynth(hz, false);
            var car = new DriveModel();
            car.SetEnvironment((x, z) => new DriveSurface(scene * 65));
            car.Reset(-2, 0);
            var walk = new WalkAcoustics();
            var listener = new WalkListener(0, 75, 0, 0, DriveSurfaceKind.Sidewalk);
            for (int i = 0; i < frames; ++i)
            {
                var frame = DriveFrame.FromCar(car, .8f, false, false, i >= frames - 3);
                walk.Update(ref frame, car, listener, 1, 0, 1f / fps);
                frame.SetDistrict(car.BodyHeight, scene * -163, scene * -1919, 1, 0);
                synth.Render(block, 2, frame);
                Array.Copy(block, 0, output, (scene * frames + i) * block.Length, block.Length);
            }
        }
        return output;
    }

    static float[] PlayDrive()
    {
        const int hz = 48000, fps = 60;
        var car = new DriveModel();
        car.SetEnvironment((x, z) => z < -20 ? new DriveSurface(0, DriveSurfaceKind.Cobble)
            : z < -8 ? new DriveSurface(.14f, DriveSurfaceKind.Sidewalk)
            : z < 64 ? new DriveSurface(0)
            : z < 90 ? new DriveSurface(0, DriveSurfaceKind.Gravel)
            : new DriveSurface(0, DriveSurfaceKind.Grass));
        var synth = new DriveSynth(hz);
        var chunk = new float[2 * hz / fps];
        var data = new float[chunk.Length * fps * 17];
        int maxGear = 0;
        bool sawBump = false, sawSlip = false, reversed = false;
        for (int frame = 0; frame < data.Length / chunk.Length; frame++)
        {
            double t = (double)frame / fps;
            car.Step(1f / fps, t >= 1.25 && t < 8.6 ? 1 : 0, t >= 9.3 && t < 14.8 ? 1 : 0,
                0, t >= 9.1 && t < 9.8);
            var state = DriveFrame.FromCar(car, .90f, t > 11, t >= 3.2 && t < 3.5, t >= 16.8);
            state.SetTram(-6, 15 - (float)t * 6 - car.Z, 1, 0, 6,
                t >= .63 && t < .94 ? 1 : 0, false);
            synth.Render(chunk, 2, state);
            Array.Copy(chunk, 0, data, frame * chunk.Length, chunk.Length);
            maxGear = Math.Max(maxGear, car.Gear);
            sawBump |= car.Bump > .23f;
            sawSlip |= car.Slip > .4f;
            reversed |= car.Gear == -1;
        }
        Check(maxGear == 4 && sawBump && sawSlip && reversed, "Test drive must cover wheel impacts, slip, four gears and reverse");
        float peak = 0, step = 0;
        for (int i = 2; i < data.Length; i++)
        {
            peak = Math.Max(peak, Math.Abs(data[i]));
            step = Math.Max(step, Math.Abs(data[i] - data[i-2]));
        }
        double rms = Rms(data);
        Console.WriteLine($"17 s drive at 48 kHz   {20*Math.Log10(rms):0.0} dBFS RMS   {20*Math.Log10(peak):0.0} dBFS peak   max step {step:0.000}");
        Check(peak < .87 && rms > .017 && rms < .2 && step < .3, "Headroom, dynamics or waveform continuity");
        return data;
    }

    static void Save(string path, float[] audio)
    {
        using var output = new BinaryWriter(File.Create(path));
        output.Write("RIFF".ToCharArray());
        output.Write(36 + audio.Length * 2);
        output.Write("WAVEfmt ".ToCharArray());
        output.Write(16); output.Write((short)1); output.Write((short)2);
        output.Write(48000); output.Write(48000 * 4); output.Write((short)4); output.Write((short)16);
        output.Write("data".ToCharArray()); output.Write(audio.Length * 2);
        foreach (float s in audio) output.Write((short)Math.Round(s * 32767));
        Console.WriteLine("Saved stereo PCM preview " + path);
    }

    public static void Main(string[] args)
    {
        if (args.Length == 3 && args[0] == "--saloon-wav")
        {
            Save(args[1], SaloonRollingDemo(true));
            Save(args[2], SaloonRollingDemo(false));
            return;
        }
        if (args.Length == 2 && args[0] == "--crossing-wav")
        {
            Save(args[1], CrossingDemo());
            return;
        }
        if (args.Length == 2 && args[0] == "--garage-wav")
        {
            Save(args[1], GarageDemo());
            return;
        }
        if (args.Length == 2 && args[0] == "--shelter-wav")
        {
            Save(args[1], ShelterRainDemo());
            return;
        }
        if (args.Length == 2 && args[0] == "--two-cars-wav")
        {
            Save(args[1], TwoCarsDemo());
            return;
        }
        if ((args.Length == 2 || args.Length == 3) && args[0] == "--ride-wav")
        {
            Save(args[1], TramRideDemo(args.Length == 3 ? args[2] : null));
            return;
        }
        if (args.Length == 2 && args[0] == "--gt-door-wav")
        {
            Save(args[1], GtLatches());
            return;
        }
        if (args.Length == 2 && args[0] == "--andel-wav")
        {
            Save(args[1], AndelPlatform());
            return;
        }
        if (args.Length == 2 && args[0] == "--tram-doors-wav")
        {
            Save(args[1], TramDoorDemo());
            return;
        }
        if (args.Length == 2 && (args[0] == "--garden-bird-wav" || args[0] == "--bus-wav"))
        {
            Save(args[1], args[0] == "--garden-bird-wav" ? GardenBirdDemo() : BusIdleDemo());
            return;
        }
        Conversations();
        if (args.Length == 2 && args[0] == "--murmur-wav")
        {
            var demo = ConversationDemo();
            Save(args[1], demo.mix);
            Save(Path.ChangeExtension(args[1], "isolated.wav"), demo.isolated);
            return;
        }
        Handoff();
        RelayChecks();
        if (args.Length == 2 && args[0] == "--relay-wav") Save(args[1], RelayDemo());
        Mixer();
        RainChecks();
        RainShelterChecks();
        GarageChecks();
        if (args.Length == 2 && args[0] == "--rain-wav") Save(args[1], RainDemo());
        District();
        BusIdleChecks();
        GardenBirdChecks();
        CityAmbienceChecks();
        HillCourtsChecks();
        CrossingMixChecks();
        WalkChecks();
        if (args.Length == 2 && args[0] == "--walk-wav") Save(args[1], WalkDemo().mix);
        if (args.Length == 2 && args[0] == "--shoes-wav") Save(args[1], WalkDemo().shoes);
        IndoorFloorChecks();
        if (args.Length == 2 && args[0] == "--floors-wav") Save(args[1], FloorsDemo());
        Tram();
        TwoTrams();
        TramTractionChecks();
        DetailChecks();
        TramDoorChecks();
        AndelPlatform();
        CheckDoorFaders();
        TramCabinChecks();
        CrossoverChecks();
        SaloonChecks();
        Passing();
        RailTiming();
        RailTyreAngles();
        ParallelRails();
        RailTyreMix();
        var rail = RailDrive();
        FourTires();
        Headroom();
        Continuity();
        foreach (int rate in new[] { 22050, 44100, 48000, 96000, 192000 }) Device(rate);
        Voices();
        Intake();
        var timer = Stopwatch.StartNew();
        var drive = PlayDrive();
        Console.WriteLine($"Synthesized the drive in {timer.Elapsed.TotalMilliseconds:0} ms");
        if (args.Length == 2 && args[0] == "--wav") Save(args[1], drive);
        if (args.Length == 2 && args[0] == "--rail-wav") Save(args[1], rail.mix);
        if (args.Length == 2 && args[0] == "--rail-only-wav") Save(args[1], rail.isolated);
        if (args.Length == 2 && args[0] == "--traffic-wav") Save(args[1], TrafficDemo());
        if (args.Length == 2 && args[0] == "--district-wav") Save(args[1], DistrictDemo());
    }
}
