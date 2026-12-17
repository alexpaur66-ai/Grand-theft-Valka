using System;
using PragueDrive;

static partial class Program
{
    // Match the parked coupe and camera in docs/unity/Vltava-GT-door.mp4.
    static DriveFrame OutsideGt(float open = 0)
    {
        const float carX = -36, carZ = 1.84f, x = -31.785313f, z = -2.1298494f;
        const float rx = .6726462f, rz = .7399642f;
        var f = new DriveFrame { Volume = .8f, Rpm = 900,
            Walk = new WalkFrame { Active = true, Motor = .14f } };
        f.SetDistrict(1.33f, x, z, rx, rz);
        f.GtDoors = GtDoorListener.At(open, 0, carX, carZ, -97.25f, x, z, rx, rz);
        f.Clock = CityClockListener.At(CityClockListener.VysehradX, CityClockListener.VysehradY,
            CityClockListener.VysehradZ, x, 1.33f, z, rx, rz);
        return f;
    }

    static float[] GtLatches()
    {
        const int rate = 48000, fps = 30;
        var s = new DriveSynth(rate, false);
        var audio = new float[6 * rate * 2];
        var frame = new float[rate / fps * 2];
        for (int i = 0; i < fps * 6; i++)
        {
            float t = i / (float)fps;
            float open = t < 3.4f ? (t - .75f) * 1.85f : 1 - (t - 3.4f) * 2.7f;
            s.Render(frame, 2, OutsideGt(Math.Clamp(open, 0, 1)));
            frame.CopyTo(audio, i * frame.Length);
        }
        return audio;
    }

    static void DetailChecks()
    {
        foreach (int hz in new[] { 10, 60, 144 })
        {
            var score = new CityClockScore();
            for (int i = 0; i < hz * 198; i++)
            {
                double elapsed = (i + 1.0) / hz;
                uint tone = score.Step(1f / hz, 3.25f);
                Check(score.Step(0, 3.25f) == tone, "Clock advanced in pause");
                uint expected = elapsed < 15.25 ? 0u : elapsed < 17.7 ? 1u :
                    elapsed < 195.25 ? 2u : elapsed < 197.7 ? 3u : 4u;
                Check(tone == expected, $"Chime {tone} at {elapsed} s, expected {expected}");
            }
        }
        foreach (int channels in new[] { 1, 2, 6 })
        {
            // Use more than a full scratch block and a partial final block.
            const int rate = 48000, count = 5011;
            var a = new DriveSynth(rate, false);
            var b = new DriveSynth(rate, false);
            var basic = OutsideGt();
            Read(a, basic, count, channels);
            Read(b, basic, count, channels);
            var moved = OutsideGt(.6f);
            var test = Read(a, moved, count, channels);
            var quiet = Read(b, basic, count, channels);
            Check(Rms(test, quiet) > .0001, "Missing GT latch in street mix");
            var muted = basic;
            muted.Levels = muted.Levels.With(MixBus.Ambience, 0);
            Read(a, muted, count, channels);
            Read(b, muted, count, channels);
            muted.Chime = 1;
            muted.GtDoors = moved.GtDoors;
            var control = muted;
            control.GtDoors = basic.GtDoors;
            control.Chime = 0;
            Check(Rms(Read(a, muted, count, channels), Read(b, control, count, channels)) == 0,
                "Muted surroundings leaked an accent");
            // A door held still or a muted bell should not replay on unmute.
            moved.Chime = 1;
            Check(Rms(Read(a, moved, count, channels), Read(b, basic, count, channels)) == 0,
                "Replayed while unmuting");
            moved.Chime++;
            test = Read(a, moved, count, channels);
            Check(Rms(test, Read(b, basic, count, channels)) > .0001, "City bell missing");
            for (int i = 0; i < test.Length; ++i)
            {
                Check(float.IsFinite(test[i]) && Math.Abs(test[i]) <= 1, "Invalid final sample");
                if (i % channels > 1) Check(test[i] == 0, "Surround output leak");
            }
            basic.Scene++;
            Check(Rms(Read(a, basic, count, channels), Read(b, basic, count, channels)) == 0,
                "Seat or bell sound carried across recovery");
            a.Render(test, channels, moved);
            long start = GC.GetAllocatedBytesForCurrentThread();
            for (int i = 0; i < 10; ++i) a.Render(test, channels, i % 2 == 0 ? basic : moved);
            Check(GC.GetAllocatedBytesForCurrentThread() == start, "Detail mix allocated");
        }
        Console.WriteLine("GT latch and city chime timing, fader, pause, recovery, channels and allocation passed");
    }
}
