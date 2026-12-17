using System;
using PragueDrive;
using PragueDrive.Signals;

static partial class Program
{
    // A near listener and a silent-pole control use the same street and mixer.
    static void CrossingMixChecks()
    {
        const int rate = 48000;
        static double Stem(WalkCue cue, float x, MixLevels mix, bool paused = false, float enclosed = 0)
        {
            var tracker = new WalkCueTracker();
            tracker.Update(cue, 0, false);
            var left = new DriveSynth(rate, false);
            var right = new DriveSynth(rate, false);
            var scene = new DriveFrame { Volume = .8f, Walk = new WalkFrame { Active = true },
                                         Levels = mix, Paused = paused };
            var control = scene;
            var a = new float[960];
            var b = new float[960];
            double energy = 0;
            for (int block = 0; block < 100; ++block)
            {
                scene.WalkSignal = WalkSignalListener.At(tracker, x, -38f, 1, 0, enclosed);
                left.Render(a, 2, scene);
                right.Render(b, 2, control);
                for (int i = 0; i < a.Length; ++i)
                {
                    float sample = a[i] - b[i];
                    energy += sample * sample;
                }
                tracker.Update(cue, .01f, paused);
            }
            return Math.Sqrt(energy / (100 * a.Length));
        }

        const float button = -195.2f;
        var street = default(MixLevels);
        double near = Stem(WalkCue.Walk, button, street);
        double cabin = Stem(WalkCue.Walk, button, street, enclosed: 1);
        Check(near > .0001 && cabin > 0 && cabin < .55 * near, "Signal should be audible and softer inside");
        Check(Stem(WalkCue.Wait, button, street) > 0 && Stem(WalkCue.Silent, button, street) == 0,
              "Only live walk and wait lamps may start ticks");
        Check(Stem(WalkCue.Walk, button, street.With(MixBus.Ambience, 0)) == 0 &&
              Stem(WalkCue.Walk, button, street.With(MixBus.Master, 0)) == 0 &&
              Stem(WalkCue.Walk, button, street, paused: true) == 0 &&
              Stem(WalkCue.Walk, button + 40, street) == 0,
              "Muted, paused and distant signals must leave the mix unchanged");
        Console.WriteLine($"PASS  South crossing through the mixer, {20*Math.Log10(near):F1} dBFS outside, {20*Math.Log10(cabin):F1} dBFS enclosed");
    }

    static float[] CrossingDemo()
    {
        // Five seconds into the signal plan we press the button. Listen to
        // the last few seconds of the wait, then walk west at 1.2 m/s.
        const int rate = 48000, hz = 60, start = 25, length = 15;
        const float dt = 1f / hz;
        var record = new float[rate * length * 2];
        var data = new float[2 * rate / hz];
        var plan = AndelJunction.Plan();
        var junction = new SignalController(plan);
        int group = plan.Index("WalkSouth");
        junction.Start();
        var cue = new WalkCueTracker();
        var sound = new DriveSynth(rate, false);
        var steps = new WalkAcoustics();
        var car = new DriveModel();
        car.Reset(-10, -4, 0);
        float distance = 0;
        bool crossing = false;
        for (int i = 0; i < (start + length) * hz; ++i)
        {
            junction.Step(dt);
            if (i == 5 * hz) junction.RequestWalk(group);
            cue.Update(WalkCueTracker.From(junction, group), dt, false);
            crossing |= cue.Cue == WalkCue.Walk;
            if (i < start * hz) continue;
            float speed = crossing ? 1.2f : 0;
            distance += speed * dt;
            float x = -195.2f - .994f * distance, z = -38f - .107f * distance;
            var frame = new DriveFrame { Volume = .8f, Murmur = (.24f, -.34f, .21f),
                WalkSignal = WalkSignalListener.At(cue, x, z, -.107f, .994f) };
            var feet = new WalkListener(x, z, speed, distance,
                distance < 2.6f ? DriveSurfaceKind.Sidewalk : DriveSurfaceKind.Asphalt);
            steps.Update(ref frame, car, feet, -.107f, .994f, dt);
            sound.Render(data, 2, frame);
            data.CopyTo(record, (i - start * hz) * data.Length);
        }
        return record;
    }
}
