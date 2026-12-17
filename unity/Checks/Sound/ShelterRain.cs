using System;
using System.IO;
using PragueDrive;

static partial class Program
{
    static void RainShelterChecks()
    {
        ShopRoof(new SightLine(Array.Empty<DriveObstacle>(),
            overhangs: File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "Overhangs.csv"))));
        const int rate = 48000;
        var street = new DriveFrame {
            Rain = 1, Volume = 1, Rpm = 900, Walk = new WalkFrame { Active = true },
            Levels = default(MixLevels).With(MixBus.Engine, 0).With(MixBus.Road, 0)
        };
        var shelter = street;
        shelter.RainCover = 1;
        var open = new DriveSynth(rate, false);
        var covered = new DriveSynth(rate, false);
        Read(open, street, rate / 4);
        Read(covered, shelter, rate / 4);
        var outside = Read(open, street, rate);
        var inside = Read(covered, shelter, rate);
        double outsideLevel = Rms(outside), insideLevel = Rms(inside);
        static double Detail(float[] stereo)
        {
            double energy = 0;
            for (int i = 2; i < stereo.Length; ++i)
                energy += Math.Pow(stereo[i] - stereo[i - 2], 2);
            return Math.Sqrt(energy / stereo.Length) / Rms(stereo);
        }
        Check(insideLevel > .26 * outsideLevel && insideLevel < .73 * outsideLevel &&
            Detail(inside) < .82 * Detail(outside),
            $"Shelter should leave a softer outside bed ({outsideLevel:F4} outdoors, {insideLevel:F4} under cover)");

        // Follow the same samples and random rain through the eave. Once
        // outside again the shelter filter must have no audible memory.
        Read(open, street, rate / 16);
        var exit = Read(covered, street, rate / 16);
        Check(Math.Abs(exit[0] - inside[^2]) < .025 &&
            Rms(Read(open, street, rate / 4), Read(covered, street, rate / 4)) == 0,
            "Shelter exit clicked or changed the open street after its fade");

        var chase = Drive;
        chase.Rain = 1;
        chase.Levels = street.Levels;
        chase.Speed = 23;
        double spray = Rms(Read(new DriveSynth(rate, false), chase, rate / 2));
        chase.RainRoadCover = 1;
        double reducedWash = Rms(Read(new DriveSynth(rate, false), chase, rate / 2));
        Check(reducedWash > .005 && reducedWash < .91 * spray,
            "Dry tyres under a roof should soften wash while the chase camera still hears rain");
        chase.RainCover = 1;
        chase.RainRoadCover = 0;
        Check(Rms(Read(new DriveSynth(rate, false), chase, rate / 2)) < reducedWash,
            "A sheltered camera should damp rain independently from wheel exposure");

        foreach (var bus in new[] { MixBus.Ambience, MixBus.Master })
        {
            var muted = shelter;
            muted.Levels = muted.Levels.With(bus, 0);
            Check(Rms(Read(new DriveSynth(rate, false), muted, rate / 2)) == 0, "Sheltered rain bypassed a fader");
        }
        var silent = shelter;
        silent.Paused = true;
        Read(covered, silent, rate / 10);
        Check(Rms(Read(covered, silent, rate / 10)) == 0, "Rain under shelter leaked through pause");
        silent.RainCover = 0;
        Read(open, silent, rate / 10);
        Read(open, silent, rate / 10);
        var reset = street;
        reset.Rain = 0;
        reset.Scene++;
        Check(Rms(Read(covered, reset, rate / 10), Read(open, reset, rate / 10)) == 0,
            "Rain survived a paused, dry restart");
        reset.Rain = 1;
        Check(Rms(Read(covered, reset, rate / 3)) > .7 * outsideLevel, "Rain did not return when restarting outside");

        var buffer = new float[826];
        covered.Render(buffer, 2, shelter);
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 200; ++i)
        {
            shelter.RainCover = i % 31 / 31f;
            shelter.RainRoadCover = i % 17 / 17f;
            covered.Render(buffer, 2, shelter);
        }
        Check(GC.GetAllocatedBytesForCurrentThread() == before, "Shelter allocated in the rain callback");
        Console.WriteLine($"PASS  Shelter rain {20*Math.Log10(insideLevel / outsideLevel):F1} dB; independent listener and tyre cover, faders, pause, dry restart and no allocations");
    }

    // Keep the demo at the hi-fi recess as other canopies are added.
    static (DriveObstacle area, float ceiling) ShopRoof(SightLine sight)
    {
        int matches = 0;
        (DriveObstacle area, float ceiling) shop = default;
        foreach (var (b, y) in sight.Overhangs)
        {
            if (Math.Abs(b.X + 189.10f) > .02f || Math.Abs(b.Z + 62.772f) > .02f) continue;
            shop = (b, y);
            ++matches;
        }
        Check(matches == 1 && Math.Abs(shop.ceiling - 5.919f) < .01f &&
            shop.area.HalfLength > 2.19f, "Missing or altered Radlická display shelter");
        return shop;
    }

    static float[] ShelterRainDemo()
    {
        const int rate = 48000, fps = 60, seconds = 9, gap = fps / 2;
        var district = new DistrictGround(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Ground.bytes")));
        var sight = new SightLine(district.Obstacles,
            overhangs: File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "Overhangs.csv")));
        var (roof, ceiling) = ShopRoof(sight);
        var car = new DriveModel();
        car.Reset(roof.X + 60, roof.Z);
        var block = new float[2 * rate / fps];
        var audio = new float[(2 * seconds * fps + gap) * block.Length];
        Console.WriteLine($"Walking rain A/B at ({roof.X:F3}, {roof.Z:F3}), ceiling {ceiling:F3} m");
        for (int run = 0; run < 2; ++run)
        {
            var sound = new DriveSynth(rate, false);
            var steps = new WalkAcoustics();
            bool reachedShelter = false;
            float walked = 0, previous = roof.HalfLength + 1.15f;
            // Same listener path along the mapped roof axis in both takes.
            // Walk into the first few metres of the roof and back outside.
            for (int i = 0; i < seconds * fps; ++i)
            {
                float t = (float)i / fps;
                float motion = Math.Clamp(Math.Min(t - 1.1f, 8.2f - t), 0, 2.7f);
                float along = roof.HalfLength + 1.15f - 1.44f * motion;
                walked += Math.Abs(along - previous);
                previous = along;
                float x = roof.X + along * roof.S, z = roof.Z + along * roof.C;
                var paving = district.Sample(x, z);
                float speed = motion > 0 && motion < 2.7f ? 1.44f : 0;
                float cover = ShowerField.CoverAt(sight.Overhangs, x, paving.Height + 1.65f, z);
                reachedShelter |= cover >= .95f;
                var frame = DriveFrame.FromCar(car, .80f, false, false, t > seconds - .06f);
                frame.Rain = ShowerField.Level(.5f + 1.8f * t);
                frame.RainCover = run == 1 ? cover : 0;
                steps.Update(ref frame, car, new WalkListener(x, z, speed, walked, paving.Kind),
                             -roof.C, roof.S, 1f / fps);
                frame.SetDistrict(paving.Height + 1.65f, x, z, -roof.C, roof.S);
                sound.Render(block, 2, frame);
                Array.Copy(block, 0, audio, (run * (seconds * fps + gap) + i) * block.Length, block.Length);
            }
            Check(reachedShelter, "Demo missed the shelter at walking eye height");
        }
        Console.WriteLine("Original starts at 0.0 s. Shelter starts at 9.5 s. The eave is crossed near 1.9 s in each take.");
        return audio;
    }
}
