using System;
using System.IO;
using PragueDrive;
using static System.MathF;

static partial class Program
{
    // Find attacks in the difference between identical drives. Ignore the
    // short reflection and decay after each attack, but keep both rails.
    static double[] Attacks(float[] delta, int rate, int expected)
    {
        var times = new double[expected];
        int count = 0;
        for (int i = 0; i < delta.Length; i += 2)
        {
            if (Max(Abs(delta[i]), Abs(delta[i+1])) < .066f) continue;
            Check(count < expected, "Repeated rail attack");
            times[count++] = i / (2.0 * rate);
            i += 2 * (rate / 20);
        }
        Check(count == expected, "Missing rail attack");
        return times;
    }

    static (float[] mix, float[] isolated) RailDrive()
    {
        const int rate = 48000, fps = 60;
        var track = new RailCrossings(File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "Track.csv")));
        var ground = new DistrictGround(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Ground.bytes")));
        var car = new DriveModel();
        car.SetEnvironment(ground.Sample);
        car.SetObstacles(ground.Obstacles);
        var wheels = new WheelRails(track);
        var synth = new DriveSynth(rate, false);
        var clean = new DriveSynth(rate, false);
        var block = new float[2 * rate / fps];
        var empty = new float[block.Length];
        var mix = new float[2 * rate * 4];
        var isolated = new float[mix.Length];

        // Radlická, Track.csv line 151. Drive across from 9 m west of
        // the rails on the baked surface, then brake to a stop.
        const float x = -8.3636f, z = -768.9366f;
        float yaw = Atan2(-.3181f, .9481f);
        car.Reset(x - 9 * Cos(yaw), z + 9 * Sin(yaw), yaw * 180/PI + 90);
        wheels.Step(car, 0, false);
        int contacts = 0;
        for (int n = 0; n < mix.Length / block.Length; n++)
        {
            float t = (float)n / fps;
            car.Step(1f/fps, t < 1.65f ? 1 : 0, t > 2.08f && car.Speed > 0 ? 1 : 0, 0, false);
            Check(car.Impact == 0 && car.Surface == DriveSurfaceKind.Asphalt, "Obstructed Radlická test drive");
            var frame = DriveFrame.FromCar(car, 1, false, false, t >= 3.9f);
            clean.Render(empty, 2, frame);
            frame.Rails = wheels.Step(car, 1f/fps, frame.Paused);
            synth.Render(block, 2, frame);
            contacts += track.PulseCount;
            for (int j = 0; j < block.Length; j++)
            {
                int i = n * block.Length + j;
                mix[i] = block[j];
                isolated[i] = block[j] - empty[j];
            }
        }
        Check(contacts == 8, "Each wheel must cross both rails");
        var times = Attacks(isolated, rate, 4);
        Check(Math.Abs(times[0] - 1.718) < .02 && Math.Abs(times[1] - times[0] - .175) < .014
            && Math.Abs(times[2] - times[1] - .129) < .014 && Math.Abs(times[3] - times[2] - .190) < .014,
            "Rail and axle spacing or braking response");
        Console.WriteLine($"Radlická, eight contacts   attacks at {times[0]:F3}, {times[1]:F3}, " +
            $"{times[2]:F3}, {times[3]:F3} s   RMS {Rms(isolated):F4}");

        // Same start on the centreline. The wheels run just outside
        // the steel heads here. Rolling parallel must stay silent.
        car.Reset(x, z, yaw * 180/PI);
        wheels.Step(car, 0, false);
        for (int i = 0; i < 180; i++)
        {
            car.Step(1f/fps, 1, 0, 0, false);
            wheels.Step(car, 1f/fps, false);
            Check(track.Covered(0) && track.PulseCount == 0, "Clacks on straight track");
        }
        Check(car.Speed > 9, "Parallel rail test did not move");
        return (mix, isolated);
    }

    static void RailTiming()
    {
        var line = new RailCrossings(new float[] { 0, 0 }, new float[] { -30, 30 });
        var wheels = new WheelRails(line);
        var car = new DriveModel();
        var mailbox = new DriveMailbox();
        var frame = Drive;
        car.Reset(-2.24f, 0, 90);
        frame.Rails = wheels.Step(car, 0, false);
        // 20 m/s, both front wheels over both rails within a single slow
        // update. Publish another frame before the callback consumes it.
        car.Reset(-.24f, 0, 90);
        frame.Rails = wheels.Step(car, .1f, false);
        Check(line.PulseCount == 4, "Expected four front contacts");
        mailbox.Publish(frame);
        frame.Rails = wheels.Step(car, .005f, false);
        mailbox.Publish(frame);
        var hits = mailbox.Read();
        foreach (int rate in new[] { 22050, 48000, 96000 })
        {
            var a = new DriveSynth(rate);
            var b = new DriveSynth(rate);
            var mono = new DriveSynth(rate);
            Read(a, Drive, rate/10);
            Read(b, Drive, rate/10);
            Read(mono, Drive, rate/10, 1);
            var data = Read(a, hits, rate/3);
            var plain = Read(b, Drive, rate/3);
            var centre = Read(mono, hits, rate/3, 1);
            for (int i = 0; i < data.Length; i++)
            {
                if (i % 2 == 0) Check(.5f * (data[i]+data[i+1]) == centre[i/2], "Mono rail mix");
                data[i] -= plain[i];
            }
            var times = Attacks(data, rate, 2);
            Check(Math.Abs(times[1] - times[0] - RailCrossings.Gauge / 20) < .002,
                "Same-frame rail ticks merged or shifted");
        }

        // A recovery over the other rail in less than MaxStep metres must
        // cancel a pending attack even if the intermediate frame was lost.
        car.Reset(-2.24f, 0, 90);
        frame.Rails = wheels.Step(car, 0, false);
        mailbox.Publish(frame);
        var test = new DriveSynth(48000);
        var reference = new DriveSynth(48000);
        Read(test, hits, 96);
        Read(reference, Drive, 96);
        Check(Rms(Read(test, mailbox.Read(), 9600), Read(reference, Drive, 9600)) == 0, "Late tick after recovery");
        hits.Paused = true;
        Read(test, hits, 4800);
        Read(reference, hits, 4800);
        hits.Paused = false;
        Check(Rms(Read(test, hits, 9600), Read(reference, Drive, 9600)) == 0, "Late tick after pause");
        // Repeat full crossings in both directions, including detection,
        // mailbox transfer, scheduled attacks and the actual mix.
        var buffer = new float[9600];
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 24; i++)
        {
            car.Reset((i & 1) == 0 ? -.24f : -2.24f, 0, 90);
            frame.Rails = wheels.Step(car, .1f, false);
            mailbox.Publish(frame);
            test.Render(buffer, 2, mailbox.Read());
        }
        Check(GC.GetAllocatedBytesForCurrentThread() == before, "Rail query, handoff or rendering allocated");
    }

    static void RailTyreAngles()
    {
        const float speed = 50 / 3.6f;
        const int rate = 48000;
        float[] Crossing(float degrees, out float cross, out int shallow)
        {
            var geometry = new RailCrossings(new[] { 0f, 0f }, new[] { -30f, 30f });
            var wheels = new WheelRails(geometry);
            var car = new DriveModel();
            float angle = degrees * PI / 180;
            float dx = speed * Sin(angle), dz = speed * Cos(angle);
            car.Reset(-2 - car.HalfWheelbase * Sin(angle) + car.HalfTrack * Cos(angle), 0, degrees);
            float x = car.X;
            wheels.Step(car, 0, false);
            RailFrame frame = default;
            for (int i = 1; i <= 150; i++)
            {
                car.Reset(x + i * dx / 60f, i * dz / 60f, degrees);
                frame = wheels.Step(car, 1 / 60f, false);
                if (frame.Outward.FrontLeftA.Confirmed > 0) break;
            }
            var hit = frame.Outward.FrontLeftA;
            cross = hit.CrossSpeed;
            Check(Abs(cross - dx) < .001, $"50 km/h at {degrees}° lost measured lateral speed {cross:F3}");
            var isolated = new RailFrame { Time = .04, Generation = 1 };
            isolated.Outward.FrontLeftA = new RailFrame.Hit { Time = .01, Confirmed = .04, CrossSpeed = cross };
            var tyre = new RailTyreSound(rate);
            var wave = new float[rate / 4];
            tyre.Prepare(isolated, speed, 0, false, false);
            for (int i = 0; i < wave.Length && tyre.Active; i++)
            {
                float left = 0, right = 0;
                tyre.Mix(0, 1, ref left, ref right);
                wave[i] = left;
            }
            shallow = tyre.Shallow;
            return wave;
        }

        var square = Crossing(90, out float normal, out int squareScrub);
        var oblique = Crossing(45, out float obliqueSpeed, out _);
        var shallow = Crossing(5, out float shallowSpeed, out int crept);
        Check(normal > RailCrossings.FullSpeed && obliqueSpeed > RailCrossings.FullSpeed && Rms(square, oblique) > .004,
            "Saturated strength must not give the same groove spacing and waveform");
        Check(squareScrub == 0 && crept == 1 && Rms(shallow) < .4 * Rms(square),
            "A shallow rail crossing must scrub without the square strike");
        Console.WriteLine($"50 km/h rail crossings: {normal:F2}, {obliqueSpeed:F2}, {shallowSpeed:F2} m/s across at 90°, 45°, 5°");

        // A shallow hit can be confirmed several updates after it crossed the
        // line. Keep the original timing even when simulation steps differ.
        var line = new RailCrossings(new[] { 0f, 0f }, new[] { -3f, 3f });
        var wheelX = new[] { RailCrossings.HalfGauge - .1f };
        var wheelZ = new[] { 0f };
        line.Step(.01f, wheelX, wheelZ, 1);
        wheelX[0] += .11f;
        Check(line.Step(.02f, wheelX, wheelZ, 1) == 0, "Strike in the rail dead band");
        wheelX[0] += .01f;
        Check(line.Step(.011f, wheelX, wheelZ, 1) == 0, "Strike before leaving the rail dead band");
        wheelX[0] += .02f;
        Check(line.Step(.02f, wheelX, wheelZ, 1) == 1 && Math.Abs(line[0].Age - (.031 + .02 / 11)) < .00001,
              "Delayed confirmation must remember the physical crossing time");
    }

    static void ParallelRails()
    {
        string resources = AppContext.BaseDirectory;
        string outwardCsv = File.ReadAllText(Path.Combine(resources, "Track.csv"));
        var outward = new RailCrossings(outwardCsv);
        var returning = new RailCrossings(File.ReadAllText(Path.Combine(resources, "ReturnTrack.csv")));
        var radlicka = new RailCrossings(File.ReadAllText(Path.Combine(resources, "RadlickaOpposite.csv")));
        var ground = new DistrictGround(File.ReadAllBytes(Path.Combine(resources, "Ground.bytes")));
        var wheels = new WheelRails(outward, returning, radlicka);
        var isolatedTrack = new RailCrossings(outwardCsv);
        var isolatedWheels = new WheelRails(isolatedTrack);
        const float speed = 30 / 3.6f, dt = 1f / 60;
        var sites = new[] {
            (name: "Anděl", x: -22.1863f, z: -6.5746f, s: -.11515f, c: .99335f),
            (name: "Radlická", x: -8.3636f, z: -768.9366f, s: .9481f, c: .3181f)
        };
        foreach (var site in sites)
        foreach (bool crossover in new[] { false, true })
        {
            var car = new DriveModel();
            if (crossover) Check(car.TrySwitchVehicle(), "Parallel rail crossover setup");
            float yaw = Atan2(site.s, site.c) * 180 / PI;
            var tyre = new RailTyreSound(48000);
            int mainHits = 0, returnHits = 0, radlickaHits = 0;
            for (int k = 0; k < 90; k++)
            {
                float t = -6.2f + speed * k * dt;
                car.Reset(site.x + site.s * t, site.z + site.c * t, yaw);
                var f = wheels.Step(car, k == 0 ? 0 : dt, false);
                isolatedWheels.Step(car, k == 0 ? 0 : dt, false);
                Check(isolatedTrack.PulseCount == outward.PulseCount, "The extra line changed the first track's contact count");
                for (int i = 0; i < outward.PulseCount; i++)
                    Check(isolatedTrack[i].Age == outward[i].Age, "The extra line shifted an outward rail contact");
                mainHits += outward.PulseCount;
                returnHits += returning.PulseCount;
                radlickaHits += radlicka.PulseCount;
                void CheckRoad(RailCrossings track)
                {
                    for (int i = 0; i < track.PulseCount; i++)
                    {
                        var hit = track[i];
                        float side = car.Side(hit.Wheel), end = car.End(hit.Wheel) - speed * (float)hit.Age;
                        var kind = ground.Sample(car.X + side * site.c + end * site.s,
                                                 car.Z - side * site.s + end * site.c).Kind;
                        Check(kind == DriveSurfaceKind.Asphalt || kind == DriveSurfaceKind.Cobble,
                              site.name + " rail contact off the paved road");
                    }
                }
                CheckRoad(outward);
                CheckRoad(returning);
                CheckRoad(radlicka);
                tyre.Prepare(f, speed, 0, crossover, false);
                for (int i = 0; i < 800 && tyre.Active; i++)
                {
                    float left = 0, right = 0;
                    tyre.Mix(0, 1, ref left, ref right);
                }
            }
            int near = site.name == "Anděl" ? returnHits : radlickaHits;
            int far = site.name == "Anděl" ? radlickaHits : returnHits;
            Check(mainHits == 8 && near == 8 && far == 0 && tyre.Started == 16,
                $"{site.name} must have four independent rails for {(crossover ? "crossover" : "GT")}: {mainHits}+{near}/{tyre.Started}");
        }
        Console.WriteLine("Anděl and Radlická: 16 supported contacts each, same outward timing, both vehicles");
    }

    static void RailTyreMix()
    {
        const int rate = 48000;
        var scene = Drive;
        scene.Rain = .9f;
        scene.Bump = .65f;
        scene.Tram = TramExterior.At(6, 1, 1, 0, 6, 1, false, 6, 1);
        scene.ReturnTram = TramExterior.At(-7, -2, 1, 0, 3, 0, true, -7, -2);
        var rails = new RailFrame { Time = .05, Generation = 1 };
        rails.Parallel.FrontLeftA = new RailFrame.Hit { Time = .02, Confirmed = .05, CrossSpeed = 11 };
        float[] Isolate(DriveFrame frame)
        {
            var clear = Read(new DriveSynth(rate, false), frame, rate / 4);
            frame.Rails = rails;
            var withRail = Read(new DriveSynth(rate, false), frame, rate / 4);
            for (int i = 0; i < clear.Length; i++)
            {
                Check(Abs(withRail[i]) < .86f, "Tyres, curb, rain and both trams must share the limiter");
                withRail[i] -= clear[i];
            }
            return withRail;
        }
        double Brightness(float[] audio)
        {
            double energy = 0;
            for (int i = 2; i < audio.Length; i++) energy += Math.Pow(audio[i] - audio[i - 2], 2);
            return Math.Sqrt(energy / audio.Length) / Rms(audio);
        }
        var wet = Isolate(scene);
        scene.RainRoadCover = 1;
        var sheltered = Isolate(scene);
        Check(Rms(wet) > .003 && Brightness(wet) > 1.1 * Brightness(sheltered),
              "A sheltered running head must sound less wet than open track");
        scene.Cockpit = true;
        Check(Rms(Isolate(scene)) < .65 * Rms(sheltered), "Rail thump must be damped from the seat");
        var off = scene;
        off.Levels = off.Levels.With(MixBus.Road, 0);
        Check(Rms(Isolate(off)) == 0, "Rail tyres leaked into the other faders");
        scene.TramCabin = new TramCabinInput(4, 55, .03f, 0, 0, returning: true);
        Check(Rms(Isolate(scene)) == 0, "The parked car's rail tyres played in the tram saloon");
        Console.WriteLine("PASS  Rail tyres, road fader, wet shelter, curb, both trams and cabin blend");
    }
}
