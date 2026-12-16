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
}
