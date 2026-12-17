using System;
using PragueDrive;

static partial class Program
{
    static DriveFrame QuietTramStreet => new DriveFrame {
        Rpm = 900, Gear = 1, Volume = .72f,
        Levels = default(MixLevels).With(MixBus.Engine, 0).With(MixBus.Road, 0)
    };

    static void TwoTrams()
    {
        const int rate = 48000;
        var background = QuietTramStreet;
        background.Rain = .45f;
        background.Murmur = (.3f, .2f, .62f);
        var outward = background;
        outward.Tram = TramExterior.At(-5, 1, 1, 0, 7.5f, 1, true, -5, 1);
        var returning = background;
        returning.ReturnTram = TramExterior.At(5, 2, 1, 0, 5.2f, 1, false, 5, 2);
        var both = outward;
        both.ReturnTram = returning.ReturnTram;
        var bodies = SumTrams(rate, background, outward, returning, both, 1);
        Check(bodies.Left > .012 && bodies.Right > .012 && bodies.Peak < .49f && bodies.Error < .000002,
              $"Exterior trams must add separately under the limiter ({bodies.Left:F3}, {bodies.Right:F3}, {bodies.Error:G3})");
        Check(bodies.LeftBalance < -8 && bodies.RightBalance > 8, "The exterior bells lost their own stereo bearings");

        // Opposite headings place the three right-hand doorways on different
        // sides of the coach. All three rides follow the same opening curve.
        const int block = rate / 100;
        var dry = new DriveSynth(rate, false);
        var left = new DriveSynth(rate, false);
        var right = new DriveSynth(rate, false);
        var pair = new DriveSynth(rate, false);
        var c = new float[block * 2];
        var a = new float[c.Length];
        var b = new float[c.Length];
        var sum = new float[c.Length];
        double leftOnLeft = 0, rightOnRight = 0, leftOnRight = 0, rightOnLeft = 0, error = 0;
        for (int i = 0; i < 350; ++i)
        {
            float aperture = Math.Clamp(Math.Min((i - 15) / 95f, (300 - i) / 95f), 0, 1);
            var f = background;
            dry.Render(c, 2, f);
            f.TramDoors = TramDoorListener.At(aperture, -5, 0, 0, 1, 0, 0, 1, 0);
            left.Render(a, 2, f);
            f.ReturnTramDoors = TramDoorListener.At(aperture, 6, 1, 0, -1, 0, 0, 1, 0);
            pair.Render(sum, 2, f);
            f.TramDoors = default;
            right.Render(b, 2, f);
            for (int j = 0; j < c.Length; j += 2)
            {
                float ll = a[j] - c[j], lr = a[j+1] - c[j+1];
                float rl = b[j] - c[j], rr = b[j+1] - c[j+1];
                leftOnLeft += ll * ll;
                leftOnRight += lr * lr;
                rightOnLeft += rl * rl;
                rightOnRight += rr * rr;
                error += Math.Abs(sum[j] - c[j] - ll - rl) + Math.Abs(sum[j+1] - c[j+1] - lr - rr);
            }
        }
        Check(leftOnLeft > 2 * leftOnRight && rightOnRight > 2 * rightOnLeft && rightOnRight > .07 && leftOnLeft > .07,
              "Door latches and departure warnings must stay on their own platform sides");
        Check(error / (350 * c.Length) < .000002, "The two stop sequences altered one another's door sound");
        var empty = QuietTramStreet;
        empty.Tram = TramExterior.At(-4, 3, 1, 0, 0, 0, true, -4, 3);
        empty.ReturnTram = TramExterior.At(4, -3, 1, 0, 0, 0, true, 4, -3);
        empty.TramDoors = TramDoorListener.At(0, -4, 3, 0, 1, 0, 0, 1, 0);
        empty.ReturnTramDoors = TramDoorListener.At(0, 4, -3, 0, -1, 0, 0, 1, 0);
        Check(Rms(Read(new DriveSynth(rate, false), empty, rate),
                  Read(new DriveSynth(rate, false), QuietTramStreet, rate)) == 0,
              "Two closed, stationary trams must add no traction, bell or door cues");

        long allocated = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 128; ++i)
        {
            pair.Render(sum, 2, both);
            pair.Render(sum, 2, returning);
            pair.Render(sum, 2, empty);
        }
        Check(GC.GetAllocatedBytesForCurrentThread() == allocated, "The two-tram callback allocated");
        foreach (int device in new[] { 22050, 44100, 48000, 96000, 192000 }) TramRecovery(device);
        ReturningCabin();
        Console.WriteLine($"PASS  Two tram bearings {bodies.LeftBalance:F1}/{bodies.RightBalance:F1} dB, " +
                          $"peak {20 * Math.Log10(bodies.Peak):F1} dBFS, independent door sequences and no allocations");
    }

    static (double Left, double Right, double LeftBalance, double RightBalance, double Error, float Peak) SumTrams(
        int rate, DriveFrame background, DriveFrame first, DriveFrame other, DriveFrame both, int seconds)
    {
        var reference = Read(new DriveSynth(rate, false), background, rate * seconds);
        var left = Read(new DriveSynth(rate, false), first, rate * seconds);
        var right = Read(new DriveSynth(rate, false), other, rate * seconds);
        var pair = Read(new DriveSynth(rate, false), both, rate * seconds);
        double ll = 0, lr = 0, rl = 0, rr = 0, error = 0;
        float peak = 0;
        for (int i = 0; i < pair.Length; i += 2)
        {
            double a = left[i] - reference[i], b = left[i+1] - reference[i+1];
            double c = right[i] - reference[i], d = right[i+1] - reference[i+1];
            ll += a * a; lr += b * b; rl += c * c; rr += d * d;
            error += Math.Abs(pair[i] - reference[i] - a - c) + Math.Abs(pair[i+1] - reference[i+1] - b - d);
            peak = Math.Max(peak, Math.Max(Math.Abs(pair[i]), Math.Abs(pair[i+1])));
        }
        return (Math.Sqrt((ll + lr) / pair.Length), Math.Sqrt((rl + rr) / pair.Length),
                10 * Math.Log10(lr / ll), 10 * Math.Log10(rr / rl), error / pair.Length, peak);
    }

    static void TramRecovery(int rate)
    {
        var blank = QuietTramStreet;
        blank.Walk.Active = true;
        var ring = blank;
        ring.ReturnTram = TramExterior.At(4, -.5f, 1, 0, 0, 1, false, 4, -.5f);
        var paused = ring;
        paused.Paused = true;
        var pausedBlank = blank;
        pausedBlank.Paused = true;
        var sound = new DriveSynth(rate, false);
        var reference = new DriveSynth(rate, false);
        var mailbox = new DriveMailbox();
        mailbox.Publish(ring);
        var first = Read(sound, mailbox.Read(), rate / 6);
        Check(Rms(first, Read(reference, blank, rate / 6)) > .015,
              $"Missing return tram bell during the pause probe at {rate} Hz");
        Read(sound, paused, rate / 8);
        Read(reference, pausedBlank, rate / 8);
        Check(Rms(Read(sound, paused, rate / 8)) == 0, "Return tram leaked during pause");
        Read(reference, pausedBlank, rate / 8);
        double residue = Rms(Read(sound, ring, rate / 3), Read(reference, blank, rate / 3));
        Check(residue < .001, $"Return bell repeated or rang on resume at {rate} Hz ({residue:G3} RMS)");

        // The audio thread can miss every intervening publication.
        sound = new DriveSynth(rate, false);
        reference = new DriveSynth(rate, false);
        Read(sound, mailbox.Read(), rate / 6);
        Read(reference, blank, rate / 6);
        mailbox.Publish(paused);
        mailbox.Publish(ring);
        var resumed = Read(sound, mailbox.Read(), rate / 3);
        Check(Rms(resumed, Read(reference, blank, rate / 3)) < .001,
              "A skipped audio pause replayed the return bell");

        var jumped = ring;
        jumped.ReturnTram = TramExterior.At(4, -.5f, 1, 0, 0, 1, false, 300, 60);
        sound = new DriveSynth(rate, false);
        reference = new DriveSynth(rate, false);
        Read(sound, ring, rate / 6);
        Read(reference, blank, rate / 6);
        Read(sound, jumped, rate / 5);
        Read(reference, blank, rate / 5);
        Check(Rms(Read(sound, jumped, rate / 4), Read(reference, blank, rate / 4)) < .001,
              "A coach relocation carried its bell to the new stop");
    }

    static void ReturningCabin()
    {
        const int rate = 48000;
        var cabin = new TramCabinSound(rate, TramCabinTrack.WayJoints, TramCabinTrack.ReturnWayJoints);
        var noJoints = new TramCabinSound(rate, TramCabinTrack.WayJoints);
        float[] a = new float[960], b = new float[a.Length];
        double strikes = 0;
        for (int i = 0; i < 200; ++i)
        {
            var rider = new TramCabinInput(7, 47 + .07f * i, .015f, 0, 0, -4.93f, returning: true);
            Array.Clear(a, 0, a.Length);
            Array.Clear(b, 0, b.Length);
            cabin.Mix(a, 2, rider, 1, false);
            noJoints.Mix(b, 2, rider, 1, false);
            strikes += Rms(a, b);
        }
        Check(strikes > .004, "The return cabin is missing its mapped rail transitions");
        var outlook = new TramCabinInput(7, 61, .015f, 0, 1).At(1, 0, 0, 1, true);
        Check(outlook.Returning && outlook.RightX == -1 && outlook.WithChimes(3).Returning,
              "Return cabin identity and the listener's right axis must both follow the boarded coach");
        Check(!cabin.Listen(rate / 100, new TramCabinInput(7, 61, .015f, 0, 1), false),
              "A coach change must re-prime wheels and the request chime");
        var mailbox = new DriveMailbox();
        var frame = QuietTramStreet;
        frame.TramCabin = new TramCabinInput(7, 61, 0, 0, 0);
        mailbox.Publish(frame);
        uint epoch = mailbox.Read().TramCabinEpoch;
        frame.TramCabin = outlook;
        mailbox.Publish(frame);
        var newCoach = mailbox.Read();
        Check(newCoach.TramCabinEpoch != epoch && newCoach.TramCabin.Chimes == 0,
              "Switching coaches must consume the old chime and reset the cabin");
    }
}
