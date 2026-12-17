using System;
using PragueDrive;

static partial class Program
{
    static PassingCar Hear(float x, float z, float speed, int model = 1, float yaw = 0,
                           float player = 0, bool rear = false) =>
        new TrafficListener(0, 0, rear ? -1 : 1, 0, 0, player)
            .Hear(new DriveObstacle(x, z, .9f, 2.15f, yaw), model, speed, false);

    static void Fleet(ref DriveFrame frame)
    {
        frame.Car0 = Hear(-3, 0, 10);
        frame.Car1 = Hear(3, 0, 10, 0);
        frame.Car2 = Hear(0, 5, 13, 3);
        frame.Car3 = Hear(0, -5, 13, 2);
        frame.Car4 = Hear(-4, 5, 6, 4);
        frame.Car5 = Hear(4, -5, 7, 0);
        frame.Car6 = Hear(-6, 0, 9, 2);
        frame.Car7 = Hear(6, 0, 12, 3);
        frame.Car8 = Hear(-5.4f, 0, 9, 4);
        frame.Car9 = Hear(5.4f, 0, 10, 1);
        frame.Car10 = Hear(-5.2f, 0, 11, 0);
    }

    static void Passing()
    {
        const int rate = 48000;
        var frame = new DriveFrame { Rpm = 900, Gear = 1, Volume = 1 };
        var baseline = Read(new DriveSynth(rate, false), frame, rate);
        // Compare identical GTs to isolate the traffic and its reflections.
        float[] Probe(PassingCar car, bool cabin = false)
        {
            frame.Cockpit = cabin;
            frame.Car0 = default;
            var reference = cabin ? Read(new DriveSynth(rate, false), frame, rate) : baseline;
            frame.Car0 = car;
            var samples = Read(new DriveSynth(rate, false), frame, rate);
            for (int i = 0; i < samples.Length; i++) samples[i] -= reference[i];
            return samples;
        }

        double Balance(float[] data)
        {
            double left = 0, right = 0;
            for (int i = 0; i < data.Length; i += 2)
            {
                left += data[i] * data[i];
                right += data[i+1] * data[i+1];
            }
            return 10 * Math.Log10(right / left);
        }

        int lanes = 0;
        var path = System.IO.Path.Combine(AppContext.BaseDirectory, "Lanes.csv");
        foreach (var row in System.IO.File.ReadLines(path))
            if (row.StartsWith('@')) ++lanes;
        Check(lanes == DriveFrame.TrafficVoices, "Every traffic lane needs a dedicated passing voice");

        // Remove one car at a time while the rest of the fleet is audible.
        var fleet = frame;
        Fleet(ref fleet);
        var full = Read(new DriveSynth(rate, false), fleet, rate);
        float[] Isolate(DriveFrame remaining)
        {
            var data = Read(new DriveSynth(rate, false), remaining, rate);
            for (int i = 0; i < data.Length; i++) data[i] = full[i] - data[i];
            return data;
        }
        var withoutLeft = fleet;
        withoutLeft.Car6 = default;
        var withoutRight = fleet;
        withoutRight.Car7 = default;
        var seventh = Isolate(withoutLeft);
        var eighth = Isolate(withoutRight);
        Check(Rms(seventh) > .01 && Balance(seventh) < -8, "Missing left pass from the seventh car");
        Check(Rms(eighth) > .01 && Balance(eighth) > 8, "Missing right pass from the eighth car");

        var withoutVan = fleet;
        withoutVan.Car8 = default;
        var withoutDownhill = fleet;
        withoutDownhill.Car9 = default;
        var withoutUphill = fleet;
        withoutUphill.Car10 = default;
        var van = Isolate(withoutVan);
        var downhill = Isolate(withoutDownhill);
        var uphill = Isolate(withoutUphill);
        Check(Rms(van) > .01 && Balance(van) < -8, "Missing Radlická delivery van");
        Check(Rms(downhill) > .01 && Balance(downhill) > 8, "Missing downhill Křížová saloon");
        Check(Rms(uphill) > .01 && Balance(uphill) < -8, "Missing uphill Křížová hatchback");

        var right = Hear(3, 0, 11);
        var near = Probe(right);
        double rms = Rms(near), cabin = Rms(Probe(right, true));
        Check(rms > .02 && rms < .06 && cabin > .008 && cabin < .55 * rms, "Exterior and cabin levels");
        Check(Balance(near) > 8 && Balance(Probe(Hear(3, 0, 11, rear: true))) < -8, "Perspective on looking back");
        double idle = Rms(Probe(Hear(3, 0, 0)));
        Check(idle > .006 && idle < .52 * rms, "Traffic must idle without rolling tires");
        Check(Rms(Probe(Hear(0, 24, 11))) < .24 * rms && Rms(Probe(Hear(0, 64, 11))) == 0,
            "Distance fade or out-of-range source");
        Check(new TrafficListener(0, 0, 1, 0, 0, 0).Hear(default, 0, 0, false).Level == 0,
            "Disabled traffic at map origin");
        Check(Hear(float.NaN, 0, 2).Level == 0 && Hear(2, 1, float.NaN).Level == 0, "Invalid traffic input");

        // At 11 m/s this saloon fires at 73.4 Hz. Check the sound itself
        // on approach and departure, including a moving listener.
        int Peak(PassingCar car)
        {
            var data = Probe(car);
            double max = 0;
            int peak = 0;
            for (int hz = 53; hz <= 85; hz++)
            {
                double strength = Tone(data, rate, hz);
                if (strength > max) { max = strength; peak = hz; }
            }
            Check(max > .004, "Missing passing engine");
            return peak;
        }

        int approach = Peak(Hear(0, -10, 11)), retreat = Peak(Hear(0, 10, 11));
        Check(approach == 76 && retreat == 71 && Peak(Hear(0, 10, 11, yaw: 180, player: 20)) == 80,
            "Traffic Doppler shift");
        Check(Peak(Hear(3, 0, 11, 4)) < 63 && Peak(Hear(3, 0, 11, 0)) > 76, "Van and hatch gearing");
        // A recovery may erase a nearby car without a final travel frame.
        // The first few milliseconds should match a continuing pass, then
        // only the GT, tram and the last of the street reflections remain.
        var jumped = new DriveSynth(rate, false);
        var continuous = new DriveSynth(rate, false);
        var empty = new DriveSynth(rate, false);
        frame.Car0 = right;
        frame.SetTram(4, 2, 1, 0, 7, 0, false);
        Read(jumped, frame, rate / 3);
        Read(continuous, frame, rate / 3);
        var ongoing = Read(continuous, frame, rate / 250);
        frame.Car0 = default;
        Read(empty, frame, rate / 3);
        Check(Rms(Read(jumped, frame, rate / 250), ongoing) < .007, "Traffic vanished abruptly on recovery");
        Read(jumped, frame, rate - rate / 250);
        Read(empty, frame, rate);
        Check(Rms(Read(jumped, frame, rate / 10), Read(empty, frame, rate / 10)) < .000001,
            "Stale traffic altered the GT and tram after recovery");

        PassingPan();
        Console.WriteLine($"Passing saloon   {Balance(near):0.0} dB right   {approach} to {retreat} Hz   " +
            $"exterior {rms:0.000} / hood {cabin:0.000} RMS");
    }

    static void PassingPan()
    {
        var source = new DriveObstacle(3, 0, .9f, 2.15f, 0);
        var centred = new TrafficListener(0, 0, 0, 1, 0, 0).Hear(source, 1, 11, false);
        var right = new TrafficListener(0, 0, 1, 0, 0, 0).Hear(source, 1, 11, false);
        var left = new TrafficListener(0, 0, -1, 0, 0, 0).Hear(source, 1, 11, false);
        double gain = 1 / Math.Sqrt(1 + right.Pan * right.Pan);
        var street = new DriveFrame { Rpm = 900, Gear = 1, Volume = .8f };
        var wet = street;
        wet.Rain = .9f;
        var seat = wet;
        seat.Cockpit = true;
        var flat = wet;
        flat.Volume = .44f;
        flat.Walk.Active = true;
        flat.Garage.Blocked = true;
        var garage = seat;
        garage.Garage = new GarageFrame { Listener = 1, Motor = 1, Across = .5f };

        var scenes = new[] { ("street", street), ("wet", wet), ("cockpit", seat), ("flat", flat), ("garage", garage) };
        foreach (int rate in new[] { 22050, 44100, 48000, 96000, 192000 })
        {
            foreach (var (name, scene) in scenes)
            {
                int count = rate / 5;
                var background = Pulse(rate, scene, default, count);
                var middle = Pulse(rate, scene, centred, count);
                var east = Pulse(rate, scene, right, count);
                var west = Pulse(rate, scene, left, count);

                // The first street reflection arrives at 19.3 ms.
                double middlePower = 0, rightPower = 0, leftPower = 0;
                double powerL = 0, powerR = 0;
                double error = 0;
                for (int i = 0; i < middle.Length; i++)
                {
                    double centre = middle[i] - background[i];
                    double a = east[i] - background[i], b = west[i] - background[i];
                    int channel = i & 1;
                    if (i < 2 * (rate / 70))
                    {
                        middlePower += centre * centre;
                        rightPower += a * a;
                        leftPower += b * b;
                        if (channel == 0) powerL += a * a;
                        else powerR += a * a;
                    }
                    // The shared reflections cancel in the difference between
                    // opposite bearings, leaving the direct voice for this ear.
                    double direct = (a - b) / ((channel == 1 ? 2 : -2) * right.Pan * gain);
                    double residual = (a + b) * .5 - centre - (gain - 1) * direct;
                    error += residual * residual;
                }
                double powerDrift = 10 * Math.Max(Math.Abs(Math.Log10(rightPower / middlePower)),
                                                  Math.Abs(Math.Log10(leftPower / middlePower)));
                double balance = 10 * Math.Log10(powerR / powerL);
                double reflectionDrift = Math.Sqrt(error / middle.Length);
                Check(Math.Abs(powerDrift) < .015 && balance > 10 && balance < 13,
                    $"Passing direct power or bearing drift at {rate} Hz {name} ({powerDrift:F3}, {balance:F2} dB)");
                Check(reflectionDrift < .000002,
                    $"Passing bearing changed the wall send at {rate} Hz {name} ({reflectionDrift:G3} RMS)");
            }

            var idle = new DriveSynth(rate, false);
            var mutedPass = new DriveSynth(rate, false);
            var paused = flat;
            paused.Car0 = right;
            Read(mutedPass, paused, rate / 9);
            Read(idle, flat, rate / 9);
            paused.Paused = true;
            Read(mutedPass, paused, rate / 9);
            paused.Car0 = default;
            Read(idle, paused, rate / 9);
            Check(Rms(Read(mutedPass, paused, rate / 16)) == 0, $"Passing traffic leaked through pause at {rate} Hz");
            Read(idle, paused, rate / 16);
            double fadeResidue = Rms(Read(mutedPass, flat, rate / 9), Read(idle, flat, rate / 9));
            double stalePass = Rms(Read(mutedPass, flat, rate / 9), Read(idle, flat, rate / 9));
            Check(fadeResidue < .001 && stalePass < .00001,
                $"A stale passing voice returned after pause at {rate} Hz ({fadeResidue:G3} / {stalePass:G3} RMS)");
        }
        Console.WriteLine("Passing direct power, bearing, wall send and pause verified at five rates across five listening scenes");

        static float[] Pulse(int rate, DriveFrame frame, PassingCar car, int count)
        {
            frame.Car0 = car;
            return Read(new DriveSynth(rate, false), frame, count);
        }
    }

    // Two opposing passes, a crossing and another pass with closed windows.
    static float[] TrafficDemo()
    {
        const int hz = 48000, fps = 60;
        var synth = new DriveSynth(hz, false);
        var chunk = new float[2 * hz / fps];
        var data = new float[chunk.Length * fps * 16];
        for (int i = 0; i < data.Length / chunk.Length; ++i)
        {
            float t = (float)i / fps;
            var frame = new DriveFrame { Rpm = 900, Gear = 1, Volume = 1, Cockpit = t >= 11, Paused = t > 15.9f };
            frame.Car0 = Hear(-3, 12 * (3 - t), 12, 1, 180);
            frame.Car4 = Hear(3, 7 * (t - 7), 7, 4);
            frame.Car1 = Hear(11 * (t - 10), 4, 11, 0, 90);
            frame.Car2 = Hear(-3, 12 * (14 - t), 12, 3, 180);
            synth.Render(chunk, 2, frame);
            Array.Copy(chunk, 0, data, i * chunk.Length, chunk.Length);
        }
        return data;
    }
}
