using System;
using PragueDrive;

static partial class Program
{
    static DriveFrame GardenListener(float right = 1)
    {
        var frame = new DriveFrame { Volume = .86f, Walk = new WalkFrame { Active = true } };
        frame.SetDistrict(54, 7.3f, -2054, .86f * right, .51f * right);
        return frame;
    }

    static DriveFrame WithoutGardenBirds(DriveFrame frame)
    {
        frame.BendBird = frame.GateBird = default;
        return frame;
    }

    static float[] GardenDifference(DriveFrame frame, int rate, int seconds)
    {
        var output = Read(new DriveSynth(rate, false), frame, rate * seconds);
        var reference = Read(new DriveSynth(rate, false), WithoutGardenBirds(frame), rate * seconds);
        for (int i = 0; i < output.Length; i++) output[i] -= reference[i];
        return output;
    }

    static double BirdSide(float[] audio, int rate, double from, double to)
    {
        double left = 0, right = 0;
        for (int i = 2 * (int)(rate * from); i < 2 * (int)(rate * to); i += 2)
        {
            left += audio[i] * audio[i];
            right += audio[i + 1] * audio[i + 1];
        }
        Check(left + right > .0005, "A phrase must be audible at its garden");
        return (right - left) / (right + left);
    }

    static void GardenBirdChecks()
    {
        const int rate = 48000;
        var near = GardenListener();
        Check(near.BendBird.Level > .3f && near.GateBird.Level > .3f
            && near.BendBird.Pan > .2f && near.GateBird.Pan < -.2f,
            "The two hedge positions straddle the listener");
        var far = near;
        far.SetDistrict(20, -40, -1800, 0, 1);
        Check(Rms(GardenDifference(far, rate, 6)) == 0, "Outside the gardens the mix is bit-identical");
        far.SetDistrict(0, float.NaN, float.PositiveInfinity, 1, 0);
        Check(far.BendBird.Level == 0 && far.GateBird.Level == 0, "Invalid location must be silent");

        var dry = GardenDifference(near, rate, 6);
        var reverse = GardenDifference(GardenListener(-1), rate, 4);
        double call = BirdSide(dry, rate, .50, 1.65), answer = BirdSide(dry, rate, 1.88, 3.32);
        Check(call * answer < -.14, "The answer must come from the other hedge");
        Check(Math.Abs(call + BirdSide(reverse, rate, .50, 1.65)) < .00004
            && Math.Abs(answer + BirdSide(reverse, rate, 1.88, 3.32)) < .00004,
            "Turning around reverses both birds");
        Check(Rms(dry) > .001 && Math.Abs(dry[0]) < .0001, "Subtle call with a natural onset");
        for (int i = 2 * 4 * rate; i < dry.Length; i++)
            Check(dry[i] == 0, "Leave the generic bird and its shared reflection undisturbed");
        foreach (int device in new[] { 22050, 44100, 96000 })
        {
            float[] voice = GardenDifference(near, device, 4);
            Check(BirdSide(voice, device, .50, 1.65) * BirdSide(voice, device, 1.88, 3.32) < -.14,
                "Preserve the pair at different device sample rates");
        }

        var wet = near;
        wet.Rain = 1;
        Check(Rms(GardenDifference(wet, rate, 6)) < .11 * Rms(dry), "Fade the pair in heavy rain");
        var cabin = near;
        cabin.Cockpit = true;
        cabin.Walk = default;
        Check(Rms(GardenDifference(cabin, rate, 6)) < .19 * Rms(dry), "Muffle the pair inside the cabin");
        var cut = near;
        cut.Levels = cut.Levels.With(MixBus.Ambience, 0);
        Check(Rms(GardenDifference(cut, rate, 4)) == 0, "Surroundings fader controls the pair");
        cut.Levels = near.Levels.With(MixBus.Master, 0);
        Check(Rms(Read(new DriveSynth(rate, false), cut, 3 * rate)) == 0, "Master fader controls the pair");

        var synth = new DriveSynth(rate, false);
        var control = new DriveSynth(rate, false);
        Read(synth, near, rate);
        Read(control, WithoutGardenBirds(near), rate);
        var paused = near;
        paused.Paused = true;
        Read(synth, paused, rate / 6);
        Read(control, WithoutGardenBirds(paused), rate / 6);
        Check(Rms(Read(synth, paused, 256)) == 0, "Pausing must reach digital silence");
        Check(Rms(Read(synth, near, rate / 3), Read(control, WithoutGardenBirds(near), rate / 3)) == 0,
            "Pause must discard the syllable and pending answer");
        near.Volume = 0;
        Read(synth, near, rate / 6);
        Check(Rms(Read(synth, near, 256)) == 0, "Mute must reach digital silence");

        // Force a skipped pause or relocation while the first song is
        // active. The garden must be quiet for the new arrival delay.
        near = GardenListener();
        foreach (var (transition, advancing) in new[] { (paused, true), (near, false), (BusFrame(BusX - 2, BusZ), true) })
        {
            var mailbox = new DriveMailbox();
            synth = new DriveSynth(rate, false);
            control = new DriveSynth(rate, false);
            mailbox.Publish(near);
            var active = mailbox.Read();
            var song = Read(synth, active, rate);
            var silent = Read(control, WithoutGardenBirds(active), rate);
            Check(Rms(song, silent) > 0, "A phrase must be playing before a skipped publication");
            mailbox.Publish(transition, advancing: advancing);
            mailbox.Publish(near);
            var back = mailbox.Read();
            Check(back.DistrictEpoch != active.DistrictEpoch, "Sound change lost between callbacks");
            Check(Rms(Read(synth, back, rate / 3), Read(control, WithoutGardenBirds(back), rate / 3)) == 0,
                "A syllable resumed across a skipped pause, recovery or direct trip to the terminal");
        }

        foreach (var ear in new[] { near, BusFrame(BusX - 2, BusZ) })
        {
            var pair = Read(new DriveSynth(rate, false), ear, rate * 2);
            var mono = Read(new DriveSynth(rate, false), ear, rate * 2, 1);
            for (int i = 0; i < mono.Length; ++i)
                Check(mono[i] == .5f * (pair[i * 2] + pair[i * 2 + 1]), "Local sound lost in mono");
        }

        // Cover active clips, pauses and inter-phrase silence after warming.
        near = GardenListener();
        var block = new float[1024];
        for (int i = 0; i < 16; i++) synth.Render(block, 2, near);
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 620; i++) synth.Render(block, 2, near);
        Check(GC.GetAllocatedBytesForCurrentThread() == before, "Garden callback allocated memory");
        Console.WriteLine($"Na Konvářce fluting call and answer   stereo {call:+0.00;-0.00} / {answer:+0.00;-0.00}, {20 * Math.Log10(Rms(dry)):F1} dBFS isolated RMS");
    }

    static float[] GardenBirdDemo()
    {
        const int rate = 48000, frames = 368, perFrame = rate / 60;
        var audio = new float[frames * perFrame * 2];
        var block = new float[perFrame * 2];
        var synth = new DriveSynth(rate, false);
        for (int i = 0; i < frames; i++)
        {
            var frame = GardenListener();
            // From the quiet street to the garden pavement, with a slow
            // head turn after the answering trill.
            float t = (float)i / (frames - 1);
            float angle = .535f - .30f * t;
            frame.SetDistrict(53.16f + .16f * t, 7.3f + 3.6f * t, -2054 - 7 * t,
                              MathF.Cos(angle), MathF.Sin(angle));
            frame.Paused = i >= frames - 7;
            synth.Render(block, 2, frame);
            Array.Copy(block, 0, audio, i * block.Length, block.Length);
        }
        return audio;
    }
}
