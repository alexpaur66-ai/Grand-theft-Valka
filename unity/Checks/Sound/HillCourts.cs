using System;
using System.IO;
using PragueDrive;
using static PragueDrive.HillCourtsPlaces;

static partial class Program
{
    static void HillCourtsChecks()
    {
        string root = AppContext.BaseDirectory;
        var ground = new DistrictGround(File.ReadAllBytes(Path.Combine(root, "Ground.bytes")));
        var sight = new SightLine(ground.Obstacles, lowWalls: File.ReadAllText(Path.Combine(root, "CameraTops.csv")));
        HillCourtsListener At(float x, float z, float enclosure = 0, float rain = 0, float daylight = 1) =>
            HillCourtsAcoustics.At(x, ground.Sample(x, z).Height + 1.65f, z, 1, 0, enclosure, rain, daylight, sight);
        var court = At(-78.16f, -366f);
        var sheltered = At(-83f, -387f);
        var unobstructed = HillCourtsListener.At(-83f, -387f, 1, 0);
        Check(court.CourtLevel > .3f && court.CourtPan < -.45f, "The north courtyard path must hear the service opening on the left");
        Check(sheltered.CourtLevel < .3f * unobstructed.CourtLevel &&
              sheltered.CourtCorner < .5f * unobstructed.CourtCorner, "The central building wall must soften the sound behind it");
        Check(!At(-82.9557f, -339f).Audible, "The service sound must fade before the outer street");
        var garden = At(9.412f, -2074.662f);
        var verge = At(17.2f, -2090.4f);
        Check(garden.GardenLevel > .15f && verge.GardenLevel > 2 * garden.GardenLevel,
              "The garden must get louder from the bank steps towards the verge");
        Check(!At(-9.107f, -2055.262f).Audible && !At(-16.57f, 16.57f).Audible,
              "Yard work leaked to the far landing or the Anděl flat");

        var fence = new DriveObstacle(0, 0, .15f, 3, 0);
        var moving = new DriveObstacle(4, 0, 1, 3, 0);
        var wall = new SightLine(new[] { fence }, new[] { moving }, lowWalls:
            "x,z,halfWidth,halfLength,yaw,top\n0,0,.15,3,0,1.4");
        Check(wall.SoundClear(-2, 2, 0, 6, 2, 0) && !wall.SoundClear(-2, 1, 0, 6, 1, 0) &&
              !wall.SoundClear(-2, 2.5f, 0, 2, .15f, 0), "Sound rays must clear low fences and ignore moving cars");

        float closed = HillCourtsAcoustics.Enclosure(false, true, 0, 0);
        float open = HillCourtsAcoustics.Enclosure(false, true, .95f, 0);
        float room = HillCourtsAcoustics.Enclosure(true, false, 1, 1);
        var closedCourt = At(-78.16f, -366f, closed);
        var openCourt = At(-78.16f, -366f, open);
        var hillLanding = At(2.22f, -2082.18f);
        var hillFlat = At(2.22f, -2082.18f, room);
        Check(closedCourt.CourtLevel < .25f * court.CourtLevel && openCourt.CourtLevel > 3 * closedCourt.CourtLevel &&
              openCourt.CourtLevel < court.CourtLevel && hillFlat.GardenLevel < .25f * hillLanding.GardenLevel,
              "Street, car doors and the garden flat should have distinct attenuation");

        const int rate = 48000;
        var scene = new DriveFrame { Volume = .8f, Rpm = 900, Gear = 1, Walk = new WalkFrame { Active = true } };
        var wetGarden = scene;
        wetGarden.Rain = .72f;
        wetGarden.HillCourts = At(17.2f, -2090.4f, rain: wetGarden.Rain);
        var nightGarden = scene;
        nightGarden.HillCourts = At(17.2f, -2090.4f, daylight: 0);
        var wetCourt = wetGarden;
        wetCourt.HillCourts = At(-78.16f, -366f, rain: wetCourt.Rain, daylight: 0);
        wetCourt.Murmur = (.52f, .4f, .7f);
        var suppressed = wetCourt;
        suppressed.Levels = default(MixLevels).With(MixBus.Ambience, 0);
        var noEngine = wetCourt;
        noEngine.Levels = default(MixLevels).With(MixBus.Engine, 0).With(MixBus.Road, 0);
        var dry = scene;
        dry.HillCourts = verge;
        double lawn = HillCourtStem(rate, dry, out float lawnPeak);
        double ceramics = HillCourtStem(rate, wetCourt, out float courtPeak);
        Check(lawn > .0002 && ceramics > .00015 && courtPeak < .56f && lawnPeak < .56f,
              $"Garden or court should be audible without clipping ({lawn:G3} / {ceramics:G3} RMS)");
        Check(HillCourtStem(rate, wetGarden, out _) == 0 && HillCourtStem(rate, nightGarden, out _) == 0,
              "New garden phrases must stay quiet in heavy rain and at night");
        Check(HillCourtStem(rate, suppressed, out _) == 0 && HillCourtStem(rate, noEngine, out _) > .00015,
              "Court sound must follow Surroundings independently of the drive voices");

        foreach (int device in new[] { 22050, 44100, 96000, 192000 })
        {
            double other = HillCourtStem(device, wetCourt, out float peak);
            Check(other > .78 * ceramics && other < 1.22 * ceramics && peak < .56f,
                  $"The courtyard changed level or clipped at {device} Hz ({other:G3} RMS)");
        }

        var synth = new DriveSynth(rate, false);
        var block = new float[960];
        for (int i = 0; i < 650; i++) synth.Render(block, 2, wetCourt);
        var paused = wetCourt;
        paused.Paused = true;
        for (int i = 0; i < 20; i++) synth.Render(block, 2, paused);
        Check(Rms(block) == 0, "The courtyard must be silent when paused");
        long allocated = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 128; i++)
        {
            wetCourt.HillCourts = At(-78.16f + i * .005f, -366f, rain: wetCourt.Rain, daylight: 0);
            synth.Render(block, 2, wetCourt);
            synth.Render(block, 2, dry);
            synth.Render(block, 2, paused);
        }
        Check(GC.GetAllocatedBytesForCurrentThread() == allocated, "A hill courtyard allocated during movement or rendering");
        CheckCourtInterruption(court, verge);
        Console.WriteLine($"PASS  Hill courts and garden path, rain, moonlight, occlusion, doors, ambience, pause and rates. " +
            $"Garden {20 * Math.Log10(lawn):F1}, wet court with crowd {20 * Math.Log10(ceramics):F1} dBFS RMS");
    }

    static void CheckCourtInterruption(in HillCourtsListener court, in HillCourtsListener garden)
    {
        const int rate = 48000;
        var oldGarden = new HillCourtsSound(rate);
        var liveGarden = new HillCourtsSound(rate, includeCourt: false);
        var a = new float[2 * 480];
        var b = new float[a.Length];
        for (int i = 0; i < 1600; i++)
        {
            Array.Clear(a, 0, a.Length);
            Array.Clear(b, 0, b.Length);
            oldGarden.MixInto(a, 2, garden, 1, false);
            liveGarden.MixInto(b, 2, garden, 1, false);
            Check(Rms(a, b) == 0, "The courtyard reshuffled the garden phrases");
        }

        var mailbox = new DriveMailbox();
        var scene = new DriveFrame {
            Volume = .8f, Rpm = 900, Gear = 1, Walk = new WalkFrame { Active = true }, HillCourts = court
        };
        var dry = scene;
        dry.HillCourts = default;
        var mixed = new DriveSynth(rate, false);
        var control = new DriveSynth(rate, false);
        mailbox.Publish(scene);
        bool sounded = false;
        for (int i = 0; i < 700; i++)
        {
            mixed.Render(a, 2, mailbox.Read());
            control.Render(b, 2, dry);
            if (Rms(a, b) > .00002) { sounded = true; break; }
        }
        Check(sounded, "No audible crockery before the pause test");
        var paused = scene;
        paused.Paused = true;
        mailbox.Publish(paused, false);
        mailbox.Publish(scene);
        mixed.Render(a, 2, mailbox.Read());
        control.Render(b, 2, dry);
        Check(Rms(a, b) == 0, "An interrupted clink replayed when the callback missed the pause");
    }

    static double HillCourtStem(int rate, DriveFrame scene, out float peak)
    {
        var with = new DriveSynth(rate, false);
        var without = new DriveSynth(rate, false);
        var clean = scene;
        clean.HillCourts = default;
        var a = new float[2 * (rate / 100)];
        var b = new float[a.Length];
        double energy = 0;
        peak = 0;
        const int blocks = 850;
        for (int i = 0; i < blocks; ++i)
        {
            with.Render(a, 2, scene);
            without.Render(b, 2, clean);
            for (int j = 0; j < a.Length; ++j)
            {
                float sample = a[j] - b[j];
                energy += sample * sample;
                peak = Math.Max(peak, Math.Abs(a[j]));
            }
        }
        return Math.Sqrt(energy / (blocks * a.Length));
    }
}
