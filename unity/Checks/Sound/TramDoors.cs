using System;
using System.Collections.Generic;
using System.IO;
using PragueDrive;

static partial class Program
{
    // One Anděl stop of the real StreetTram, heard from a fixed listener.
    sealed class DoorCycle
    {
        public float Stop = -1, Unlatch = -1, Open = -1, Closing = -1, Shut = -1, Depart = -1;
        public readonly List<float> Rms = new List<float>();
        public float[] Audio;
        public int FrameSamples;
    }

    // Listener offset from the middle doorway: right of the coach (+side) and along it.
    static TramDoorListener DoorEars(StreetTram tram, float side, float along, out float x, out float z,
                                     bool faceTram = true)
    {
        var box = tram.Boxes[0];
        x = tram.X + box.C * (1.243f + side) + box.S * along;
        z = tram.Z - box.S * (1.243f + side) + box.C * along;
        // Facing the direction of travel the doors are in the left ear;
        // facing back along the coach they are in the right ear.
        float rx = faceTram ? box.C : -box.C, rz = faceTram ? -box.S : box.S;
        return TramDoorListener.At(tram.Doors, tram.X, tram.Z, box.S, box.C, x, z, rx, rz);
    }

    static DriveModel FarCar()
    {
        var car = new DriveModel();
        car.SetEnvironment((x, z) => new DriveSurface(0));
        car.Reset(900, 900);
        return car;
    }

    static DoorCycle RunCycle(int rate, int fps, int split, float side = 2.2f, float along = 0,
                              bool faceTram = true, int channels = 2)
    {
        var tram = new StreetTram(File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "Track.csv")));
        var car = FarCar();
        var sound = new TramDoorSound(rate);
        var cycle = new DoorCycle { FrameSamples = rate / fps };
        int frames = fps * 16;
        cycle.Audio = new float[frames * cycle.FrameSamples * channels];
        var block = new float[cycle.FrameSamples * channels];
        bool wasOpen = false;
        for (int f = 0; f < frames; ++f)
        {
            float t = (float)f / fps;
            tram.Step(car, 1f / fps);
            if (cycle.Stop < 0 && tram.Speed == 0) cycle.Stop = t;
            if (cycle.Unlatch < 0 && tram.Doors > 0) cycle.Unlatch = t;
            if (cycle.Open < 0 && tram.Doors == 1) cycle.Open = t;
            wasOpen |= tram.Doors == 1;
            if (wasOpen && cycle.Closing < 0 && tram.Doors < 1) cycle.Closing = t;
            if (cycle.Closing > 0 && cycle.Shut < 0 && tram.Doors == 0) cycle.Shut = t;
            if (cycle.Shut > 0 && cycle.Depart < 0 && tram.Speed > 0) cycle.Depart = t;
            var ears = DoorEars(tram, side, along, out _, out _, faceTram);
            Array.Clear(block, 0, block.Length);
            // Render the same frame as several callbacks of `split` samples.
            for (int start = 0; start < cycle.FrameSamples; start += split)
            {
                int n = Math.Min(split, cycle.FrameSamples - start);
                var part = new float[n * channels];
                sound.Mix(part, channels, ears, 1);
                Array.Copy(part, 0, block, start * channels, part.Length);
            }
            Array.Copy(block, 0, cycle.Audio, f * block.Length, block.Length);
            cycle.Rms.Add((float)Rms(block));
        }
        Check(cycle.Stop > 0 && cycle.Unlatch > cycle.Stop && cycle.Open > cycle.Unlatch
            && cycle.Closing > cycle.Open && cycle.Shut > cycle.Closing && cycle.Depart > cycle.Shut,
            "StreetTram did not complete an Anděl door cycle");
        return cycle;
    }

    static double Window(DoorCycle c, float from, float to, int channels = 2)
    {
        int fps = c.Rms.Count / 16, a = Math.Max(0, (int)(from * fps)), b = Math.Min(c.Rms.Count, (int)(to * fps));
        var slice = new float[(b - a) * c.FrameSamples * channels];
        Array.Copy(c.Audio, a * c.FrameSamples * channels, slice, 0, slice.Length);
        return slice.Length == 0 ? 0 : Rms(slice);
    }

    static float[] Slice(DoorCycle c, float from, float to)
    {
        int fps = c.Rms.Count / 16, a = (int)(from * fps), b = (int)(to * fps);
        var slice = new float[(b - a) * c.FrameSamples * 2];
        Array.Copy(c.Audio, a * c.FrameSamples * 2, slice, 0, slice.Length);
        return slice;
    }

    static void TramDoorChecks()
    {
        const int rate = 48000, fps = 60;
        var c = RunCycle(rate, fps, 800);
        float frame = 1f / fps;

        // 107: the cycle the sounds follow, measured from StreetTram itself.
        Console.WriteLine($"Tram doors at Anděl: stop {c.Stop:F2} s, doors moving {c.Unlatch - c.Stop:F2} s after stop, " +
            $"fully open {c.Open - c.Stop:F2} s, closing {c.Closing - c.Stop:F2} s, shut {c.Shut - c.Stop:F2} s, " +
            $"moving off {c.Depart - c.Stop:F2} s");

        // Silent while the coach brakes into the stop and before the doors move.
        Check(Window(c, 0, c.Unlatch) == 0, "Door sound before the doors moved");
        // Unlatch and motor within two frames of the first door movement.
        Check(Window(c, c.Unlatch, c.Unlatch + .25f) > .001, "No unlatch at the start of opening");
        Check(Window(c, c.Unlatch + .3f, c.Open - .25f) > .002, "No door motor while opening");
        // Open-stop rattle, then quiet while the doors stand open.
        double stop = Window(c, c.Open - .1f, c.Open + .25f), still = Window(c, c.Open + 1.2f, c.Closing - .05f);
        Check(stop > .001 && still == 0, $"Open stop rattle {stop:G3} or quiet dwell {still:G3}");
        // Departure signal: a 1180 Hz tone in the first 0.6 s of closing.
        var signal = Slice(c, c.Closing, c.Closing + .6f);
        Check(Tone(signal, rate, 1180) > .004, $"Missing departure signal as the doors start to close {Tone(signal, rate, 1180):G3}");
        Check(Tone(Slice(c, c.Unlatch, c.Open), rate, 1180) < .0015, "Departure signal while opening");
        // Latch as the doors shut, then a clean release before the tram moves off.
        Check(Window(c, c.Shut - frame * 2, c.Shut + .15f) > .005, "No latch when the doors shut");
        int shutFrame = (int)((c.Shut + 1f) * fps);
        for (int f = shutFrame; f < c.Rms.Count; ++f) Check(c.Rms[f] == 0, "Door voices did not release to digital silence");

        // 109: stereo. The listener faces along the coach with the doors on
        // the left, then turned round with the doors on the right.
        void Sides(DoorCycle cycle, out double left, out double right)
        {
            left = right = 0;
            for (int i = 0; i < cycle.Audio.Length; i += 2)
            {
                left += cycle.Audio[i] * cycle.Audio[i];
                right += cycle.Audio[i + 1] * cycle.Audio[i + 1];
            }
        }
        Sides(c, out double l1, out double r1);
        Sides(RunCycle(rate, fps, 800, faceTram: false), out double l2, out double r2);
        Check(l1 > 4 * r1 && r2 > 4 * l2, "Doors must sit in the ear facing the coach");

        // Approach: louder at the platform edge than across the street, silent far away.
        double near = Rms(c.Audio), mid = Rms(RunCycle(rate, fps, 800, side: 12).Audio),
            far = Rms(RunCycle(rate, fps, 800, side: 30).Audio), gone = Rms(RunCycle(rate, fps, 800, side: 45).Audio);
        Check(near > 2.2 * mid && mid > 3 * far && far > 0 && gone == 0,
            $"Distance law for the doorways {near:G3} / {mid:G3} / {far:G3} / {gone:G3}");
        // Along the coach the end doorway carries the sound, not the bogie centre.
        double end = Rms(RunCycle(rate, fps, 800, along: 5.4f).Audio);
        Check(Math.Abs(end / near - 1) < .25, "End doorway should be as loud as the middle one");

        // Block boundaries: one sample, odd and large callbacks are identical.
        foreach (int split in new[] { 1, 37, 256, 800 })
        {
            var other = RunCycle(rate, fps, split);
            for (int i = 0; i < c.Audio.Length; ++i)
                Check(other.Audio[i] == c.Audio[i], $"Block-dependent door sound at {split} samples");
        }

        // Mono is the stereo sum / 2. Extra channels are left untouched.
        var mono = RunCycle(rate, fps, 800, channels: 1);
        for (int i = 0; i < mono.Audio.Length; ++i)
            Check(mono.Audio[i] == .5f * (c.Audio[2 * i] + c.Audio[2 * i + 1]), "Mono must equal stereo sum / 2");

        // Device rates: same events and similar level.
        foreach (int hz in new[] { 22050, 44100, 96000 })
        {
            var other = RunCycle(hz, fps, hz / fps);
            double ratio = Rms(other.Audio) / near;
            Check(ratio > .8 && ratio < 1.25, $"Door level changed at {hz} Hz: {ratio:F2}");
            Check(Tone(Slice(other, other.Closing, other.Closing + .6f), hz, 1180) > .004, $"Signal tone at {hz} Hz");
        }

        PauseMuteAndTravel(rate);

        // Headroom and finite output.
        float peak = 0;
        foreach (float s in c.Audio)
        {
            Check(float.IsFinite(s), "Nonfinite door sample");
            peak = Math.Max(peak, Math.Abs(s));
        }
        Check(peak > .01 && peak < .12, $"Door peak {peak:F3}");
        Console.WriteLine($"Tram doors: unlatch, motor, open-stop rattle, signal and latch at the platform edge, " +
            $"{20 * Math.Log10(near):F1} dBFS, peak {20 * Math.Log10(peak):F1} dBFS; stereo, distance, blocks, mono and rates passed");
    }

    static void PauseMuteAndTravel(int rate)
    {
        // A synthetic door ramp from closed to open at StreetTram's speed.
        static TramDoorListener Ears(float doors, float x = 2, float rightX = -1) =>
            TramDoorListener.At(doors, 0, 0, 0, 1, x, 0, rightX, 0);
        var sound = new TramDoorSound(rate);
        var block = new float[2 * 480];
        float Play(float doors, bool paused = false, float gain = 1, float x = 2)
        {
            Array.Clear(block, 0, block.Length);
            sound.Mix(block, 2, Ears(doors, x), gain, 0, paused);
            return (float)Rms(block);
        }
        Play(0);
        for (int i = 1; i <= 30; ++i) Play(i / 100f);
        Check(sound.Sounding, "Motor should be running mid-opening");

        // Pause mid-motion: fade to digital silence within 50 ms, then nothing.
        var tail = new float[2 * rate / 10];
        sound.Mix(tail, 2, Ears(.3f), 1, 0, true);
        for (int i = 2 * rate / 20; i < tail.Length; ++i) Check(tail[i] == 0, "Pause must reach digital silence");
        Check(Math.Abs(tail[0]) > 0, "Pause should fade, not cut");
        Check(Play(.3f, paused: true) == 0 && !sound.Sounding, "No door sound during pause");
        // Resume with the doors still moving: a soft start, then the motor.
        Array.Clear(block, 0, block.Length);
        sound.Mix(block, 2, Ears(.31f), 1);
        Check(Math.Abs(block[0]) < .001 && Rms(block) > 0, "Resume must fade in");

        // Muted while the doors finish opening: unmuting replays no stop rattle.
        for (int i = 32; i <= 100; ++i) Play(i / 100f, gain: 0);
        Check(!sound.Sounding, "Mute must clear the door voices");
        float after = 0;
        for (int i = 0; i < 10; ++i) after += Play(1);
        Check(after == 0, "Unmuting replayed a missed door event");

        // A coach reset (doors jump from open to shut) is not a closing.
        Check(Play(0) == 0 && !sound.Sounding, "Reset doors must not latch or signal");
        // Travel: the listener jumps beside a moving door. No glide from the old position.
        for (int i = 1; i <= 20; ++i) Play(i / 100f, x: 30);
        Array.Clear(block, 0, block.Length);
        sound.Mix(block, 2, Ears(.21f, 2), 1);
        Check(Rms(block) < .0005, $"Teleport must restart quietly instead of jumping in level {Rms(block):G3}");
        // Invalid poses and buffers.
        Array.Fill(block, .25f);
        sound.Mix(block, 2, TramDoorListener.At(float.NaN, float.NaN, 0, 0, 1, 2, 0, 1, 0), 1);
        foreach (float s in block) Check(s == .25f, "Invalid pose must add nothing");
        sound.Mix(block, 0, Ears(.5f), 1);
        sound.Mix(null, 2, Ears(.5f), 1);

        // No allocation on the audio thread across a whole cycle.
        var alloc = new TramDoorSound(rate);
        var small = new float[2 * 256];
        alloc.Mix(small, 2, Ears(0), 1);
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i <= 400; ++i)
        {
            float d = i < 100 ? i / 100f : i < 300 ? 1 : Math.Max(0, 1 - (i - 300) / 100f);
            alloc.Mix(small, 2, Ears(d), 1, i % 2 == 0 ? 0 : .5f, i == 200);
        }
        Check(GC.GetAllocatedBytesForCurrentThread() == before, "Door sound allocated on the audio thread");
        Console.WriteLine("Tram doors: pause fade, mute, reset, travel, invalid input and zero allocations passed");
    }

    // Stereo preview of one stop, heard from the platform edge facing the coach.
    static float[] TramDoorDemo() => RunCycle(48000, 60, 800, side: 2.2f).Audio;
}
