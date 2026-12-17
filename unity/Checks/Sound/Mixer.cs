using System;
using PragueDrive;

static partial class Program
{
    static void Mixer()
    {
        const int hz = 48000;
        MixLevels full = default;
        var buses = (MixBus[])Enum.GetValues(typeof(MixBus));
        foreach (var bus in buses)
        {
            var changed = full.With(bus, 25);
            foreach (var b in buses)
                Check(full[b] == 100 && changed[b] == (b == bus ? 25 : 100), "Mix state isolation");
            Check(changed.Gain(bus) == .125f && changed.With(bus, int.MinValue).Gain(bus) == 0
                && changed.With(bus, int.MaxValue).Gain(bus) == 1, "Fader taper or clamp");
        }

        var frame = Drive;
        frame.Horn = frame.Braking = true;
        frame.Slip = frame.Cobbles = frame.Bump = frame.Impact = 1;
        frame.SetTram(2, 1, 1, 0, 12, 1, true);
        frame.Rails.Time = .04;
        frame.Rails.Outward.FrontRightA = new RailFrame.Hit { Time = .015, Confirmed = .04, CrossSpeed = 8 };
        Fleet(ref frame);
        var off = full.With(MixBus.Engine, 0).With(MixBus.Road, 0).With(MixBus.Ambience, 0);
        float[] Render(DriveFrame scene, MixLevels levels)
        {
            scene.Levels = levels;
            return Read(new DriveSynth(hz), scene, hz / 5);
        }

        Check(Rms(Render(frame, off)) == 0, "Driving signal leaks with all three groups down");
        var foot = frame;
        foot.Walk = new WalkFrame { Active = true, Step = 1, Motor = 1, Force = 1 };
        Check(Rms(Render(foot, off)) == 0, "Footstep or parked GT leaks");
        Check(Rms(Render(frame, full), Render(frame, full.With(MixBus.Radio, 0))) == 0, "Radio leaks into synth");
        var engine = off.With(MixBus.Engine, 100);
        var road = off.With(MixBus.Road, 100);
        var street = off.With(MixBus.Ambience, 100);
        var plain = Drive;
        var horn = plain;
        horn.Horn = true;
        var skid = plain;
        skid.Slip = skid.Cobbles = 1;
        var traffic = plain;
        Fleet(ref traffic);
        Check(Rms(Render(horn, engine), Render(plain, engine)) > .02, "GT horn routing");
        Check(Rms(Render(skid, road), Render(plain, road)) > .01, "Tyre routing");
        Check(Rms(Render(traffic, street), Render(plain, street)) > .01, "Ambient traffic routing");
        Check(Rms(Render(frame, engine), Render(horn, engine)) == 0, "Non-engine signal in engine group");
        Check(Rms(Render(frame, road), Render(horn, road)) > .01, "Road effects missing");
        Check(Rms(Render(horn, street), Render(plain, street)) == 0, "Horn in street group");

        // Master attenuation follows limiting. The underlying synthesis and
        // reflections must advance identically through silence.
        var synth = new DriveSynth(hz);
        var reference = new DriveSynth(hz);
        foreach (int percent in new[] { 25, 0, 100 })
        {
            frame.Levels = full;
            var expected = Read(reference, frame, hz / 10);
            frame.Levels = full.With(MixBus.Master, percent);
            var actual = Read(synth, frame, hz / 10);
            for (int i = 0; i < actual.Length; i++)
            {
                Check(Math.Abs(actual[i]) < .87f, "Master headroom");
                if (percent == 25 || i > 2 * hz * .03)
                    Check(actual[i] == expected[i] * frame.Levels.Gain(MixBus.Master), "Master mute or restoration");
            }
        }
        frame.Paused = true;
        Read(synth, frame, hz / 10);
        frame.Levels = off;
        frame.Paused = false;
        Check(Rms(Read(synth, frame, hz / 10)) == 0, "Pre-pause reflection leaked on resume");

        var buffer = new float[2 * 257];
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 150; i++)
        {
            frame.Levels = frame.Levels.With(buses[i % buses.Length], (i * 43) % 101);
            synth.Render(buffer, 2, frame);
            foreach (float v in buffer) Check(Math.Abs(v) < .87f, "Headroom during adjustments");
        }
        Check(GC.GetAllocatedBytesForCurrentThread() == before, "Mix adjustments allocated");
        Console.WriteLine("Mix isolation, attenuation, pause, mute, restoration and allocation checks passed");
    }
}
