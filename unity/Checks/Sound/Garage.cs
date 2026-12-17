using System;
using System.IO;
using System.Numerics;
using PragueDrive;

static partial class Program
{
    const int GarageRate = 48000;

    static CoveredBay GarageBay() =>
        CoveredBay.Read(File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "CoveredLighting.csv")));

    static Vector2 BayPoint(in CoveredBay bay, float across, float inward) =>
        new Vector2(bay.X + across * bay.C - inward * bay.S, bay.Z - across * bay.S - inward * bay.C);

    static float AtBay(in CoveredBay bay, float across, float inward, float height)
    {
        Vector2 p = BayPoint(in bay, across, inward);
        return bay.EnclosureAt(p.X, height, p.Y);
    }

    static void GarageChecks()
    {
        var bay = GarageBay();
        float ear = bay.Floor + 1.64f;
        Check(!CoveredBay.Read(null).Configured && !CoveredBay.Read(" \n ").Configured,
            "Missing and unused enclosed geometry must be silent");
        Check(AtBay(bay, 0, -.01f, ear) == 0 && AtBay(bay, 0, 2.8f, bay.Ceiling + .04f) == 0 &&
            AtBay(bay, 0, bay.Depth + .1f, ear) == 0 && AtBay(bay, 2, 2.8f, ear) == 0 &&
            AtBay(bay, 0, 2.8f, bay.Floor - .02f) == 0 && bay.EnclosureAt(.968f, 1.7f, -28) == 0,
            "Concrete reflection escaped to outdoors, above the roof, behind a wall or an open arcade");
        float mouth = AtBay(bay, 0, .22f, ear), sheltered = AtBay(bay, 0, 1.10f, ear);
        Check(mouth > 0 && mouth < .1f && sheltered > .6f && sheltered < .9f &&
            AtBay(bay, 0, 2.8f, ear) == 1, "The open mouth must fade into the enclosed depth");

        var engine = default(MixLevels).With(MixBus.Ambience, 0).With(MixBus.Road, 0);
        var frame = new DriveFrame { Volume = 1, Rpm = 1420, Throttle = .35f, Gear = 1, Speed = 1.8f, Levels = engine };
        frame.Garage = new GarageFrame { Listener = 1, Motor = 1, Across = .85f };
        var outdoor = frame;
        outdoor.Garage = default;
        float[] Steady(DriveFrame input, int rate = GarageRate)
        {
            var sound = new DriveSynth(rate, false);
            Read(sound, input, rate / 3);
            return Read(sound, input, rate / 2);
        }
        var dry = Steady(outdoor);
        var wet = Steady(frame);
        double motorReturn = Rms(wet, dry) / Rms(dry);
        Check(motorReturn > .035 && motorReturn < .23 && CrossoverPeak(wet) < .87,
            $"Concrete motor reflection is missing or too strong ({motorReturn:F3} direct)");
        var noMotor = frame;
        noMotor.Garage.Motor = 0;
        Check(Rms(Steady(noMotor), dry) == 0, "A motor outside the bay fed the reflection");
        var cockpit = frame;
        cockpit.Cockpit = true;
        var cockpitDry = cockpit;
        cockpitDry.Garage = default;
        double seenInside = Rms(Steady(cockpit), Steady(cockpitDry));
        Check(seenInside < Rms(wet, dry) * .62, "Cockpit should hold back the reflected motor");

        foreach (int rate in new[] { 22050, 96000, 192000 })
        {
            var otherDry = Steady(outdoor, rate);
            double ratio = Rms(Steady(frame, rate), otherDry) / Rms(otherDry);
            Check(ratio > .77 * motorReturn && ratio < 1.26 * motorReturn, "Concrete echo changed with output rate");
        }

        GarageTransientChecks(out double shoes, out double door);
        GarageTransitionChecks(frame, outdoor);
        Console.WriteLine($"PASS  Bay echo relative to its source: motor {20*Math.Log10(motorReturn):F1}, shoes {20*Math.Log10(shoes):F1}, door {20*Math.Log10(door):F1} dB");
    }

    static void GarageTransientChecks(out double shoes, out double door)
    {
        const int rate = GarageRate, blockSize = 480;
        var frame = new DriveFrame {
            Volume = 1, Rpm = 900, Walk = new WalkFrame { Active = true },
            Levels = default(MixLevels).With(MixBus.Engine, 0).With(MixBus.Road, 0),
            Garage = new GarageFrame { Listener = 1, Motor = 0, Doors = 1, Across = 1 }
        };
        var bay = GarageBay();
        Vector2 body = BayPoint(bay, -.34f, 3.3f), ears = BayPoint(bay, 1.02f, 3.3f);
        float heading = MathF.Atan2(-bay.S, -bay.C) * 180f / MathF.PI;
        GtDoorListener DoorAt(float angle) => GtDoorListener.At(angle, 0, body.X, body.Y, heading,
                                                               ears.X, ears.Y, bay.C, -bay.S);
        float[] Event(bool step, bool moveDoor, bool reflected, bool ambient = true, bool block = false)
        {
            var f = frame;
            if (!reflected) f.Garage = default;
            if (block) f.Garage.Blocked = true;
            if (!ambient) f.Levels = f.Levels.With(MixBus.Ambience, 0);
            var sound = new DriveSynth(rate, false);
            f.GtDoors = DoorAt(0);
            var end = new float[blockSize * 2];
            for (int i = 0; i < 20; ++i) sound.Render(end, 2, f);
            var data = new float[end.Length * 44];
            for (int i = 0; i < 44; ++i)
            {
                if (step && i == 0)
                {
                    f.Walk.Step++;
                    f.Walk.Force = .85f;
                    f.Walk.Surface = DriveSurfaceKind.Sidewalk;
                }
                if (moveDoor) f.GtDoors = DoorAt(Math.Min(.76f, (i + 1) * .032f));
                sound.Render(end, 2, f);
                end.CopyTo(data, i * end.Length);
            }
            return data;
        }

        var quiet = Event(false, false, false);
        Check(Rms(Event(false, false, true), quiet) == 0, "The bay reflected the town, weather or an unattended source");
        var dryStep = Event(true, false, false);
        var wetStep = Event(true, false, true);
        shoes = Rms(wetStep, dryStep) / Rms(dryStep, quiet);
        for (int i = 0; i < rate * 2 * .006f; ++i)
            Check(wetStep[i] == dryStep[i], "A reflected step preceded the shortest concrete path");
        double sides = 0;
        for (int i = 0; i < wetStep.Length; i += 2)
            sides += Math.Abs((wetStep[i] - dryStep[i]) - (wetStep[i+1] - dryStep[i+1]));
        Check(shoes > .11 && shoes < .51 && sides / (wetStep.Length / 2) > .00012,
            "Concrete footstep reflection lost stereo or overwhelmed the step");
        var dryDoor = Event(false, true, false);
        var wetDoor = Event(false, true, true);
        door = Rms(wetDoor, dryDoor) / Rms(dryDoor, quiet);
        Check(door > .10 && door < .52, "Door reflection missing or too strong");
        Check(Rms(Event(false, true, true, block: true), dryDoor) == 0,
            "An apartment would inherit the garage door reflection");
        Check(Rms(Event(true, true, true, ambient: false)) == 0, "The wet door or shoe bypassed Surroundings");
    }

    static void GarageTransitionChecks(DriveFrame frame, DriveFrame dry)
    {
        const int rate = GarageRate;
        var wetSound = new DriveSynth(rate, false);
        var drySound = new DriveSynth(rate, false);
        Read(wetSound, frame, rate / 3);
        Read(drySound, dry, rate / 3);
        var wetOut = Read(wetSound, dry, rate / 8);
        var dryOut = Read(drySound, dry, rate / 8);
        Check(CrossoverPeak(wetOut, true) < .09 && Rms(wetOut[(rate / 12)..], dryOut[(rate / 12)..]) == 0,
            "Leaving the bay clicked or kept a reflection outside");
        Read(wetSound, frame, rate / 5);
        Read(drySound, dry, rate / 5);
        dry.Scene = 1;
        Check(Rms(Read(wetSound, dry, rate / 8), Read(drySound, dry, rate / 8)) == 0, "Recovery carried garage sound");
        frame.Scene = 1;
        Read(wetSound, frame, rate / 3);
        Read(drySound, dry, rate / 3);
        frame.Paused = true;
        dry.Paused = true;
        Read(wetSound, frame, rate / 10);
        Read(drySound, dry, rate / 10);
        Check(Rms(Read(wetSound, frame, rate / 8)) == 0, "Garage can be heard while paused");
        Read(drySound, dry, rate / 8);
        frame.Paused = dry.Paused = false;
        var resume = Read(wetSound, frame, rate / 4);
        Read(drySound, dry, rate / 4);
        Check(Math.Abs(resume[0]) < .003 && Rms(resume) > .012, "Garage pause recovery");
        var muted = frame;
        muted.Levels = muted.Levels.With(MixBus.Engine, 0);
        dry.Levels = muted.Levels;
        Read(wetSound, muted, rate / 12);
        Read(drySound, dry, rate / 12);
        Check(Rms(Read(wetSound, muted, rate / 10), Read(drySound, dry, rate / 10)) == 0,
            "Engine fader left a garage tail on top of the existing outdoor mix");
        muted.Levels = frame.Levels.With(MixBus.Master, 0);
        Read(wetSound, muted, rate / 10);
        Check(Rms(Read(wetSound, muted, rate / 10)) == 0, "Garage bypassed Master");

        var rider = TramCabinFrame(300, 7);
        var test = new DriveSynth(rate, false);
        var unchanged = new DriveSynth(rate, false);
        var aboard = Read(unchanged, rider, 9600);
        rider.Garage = frame.Garage;
        Check(Rms(Read(test, rider, 9600), aboard) == 0, "Tram listener acquired garage reflections");

        const int frames = 137;
        var whole = Read(new DriveSynth(rate, false), frame, frames * 19);
        var chunks = new DriveSynth(rate, false);
        for (int i = 0; i < 19; ++i)
        {
            var piece = Read(chunks, frame, frames);
            for (int j = 0; j < piece.Length; ++j)
                Check(piece[j] == whole[i * piece.Length + j], "Garage echo depends on callback size");
        }

        var stereo = Read(new DriveSynth(rate, false), frame, 4400);
        var mono = Read(new DriveSynth(rate, false), frame, 4400, 1);
        var surround = Read(new DriveSynth(rate, false), frame, 4400, 6);
        for (int i = 0; i < mono.Length; ++i)
        {
            Check((stereo[2*i] + stereo[2*i+1]) * .5f == mono[i], "Garage mono downmix");
            Check(surround[6*i] == stereo[2*i] && surround[6*i+1] == stereo[2*i+1] &&
                surround[6*i+2] == 0 && surround[6*i+5] == 0, "Garage surround routing");
        }

        var block = new float[862];
        wetSound.Render(block, 2, frame);
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 350; ++i)
        {
            frame.Garage.Listener = .1f * (i % 11);
            frame.Garage.Across = .1f * (i % 21) - 1;
            frame.Scene = (uint)(i / 29);
            wetSound.Render(block, 2, frame);
        }
        Check(before == GC.GetAllocatedBytesForCurrentThread(), "Garage callback allocated");
    }

    static float[] GarageDemo()
    {
        const int rate = GarageRate, fps = 120, seconds = 14, gap = fps / 2;
        var bay = GarageBay();
        var ground = new DistrictGround(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Ground.bytes")));
        float heading = MathF.Atan2(-bay.S, -bay.C) * 180f / MathF.PI;
        var block = new float[2 * rate / fps];
        var audio = new float[(2 * seconds * fps + gap) * block.Length];
        for (int run = 0; run < 2; ++run)
        {
            var car = new DriveModel();
            car.SetEnvironment(ground.Sample);
            car.SetObstacles(ground.Obstacles);
            Vector2 spawn = BayPoint(bay, -.34f, -2.25f);
            car.Reset(spawn.X, spawn.Y, heading);
            var sound = new DriveSynth(rate, false);
            var feet = new WalkAcoustics();
            float walked = 0;
            Vector2 previous = default;
            for (int i = 0; i < seconds * fps; ++i)
            {
                float t = i / (float)fps;
                float depth = -(car.X - bay.X) * bay.S - (car.Z - bay.Z) * bay.C;
                if (t < 5)
                {
                    bool entering = t > .55f && depth < 2.52f;
                    float brake = depth >= 2.52f && car.Speed > .12f ? .64f : 0;
                    car.Step(1f / fps, entering ? .65f : 0, brake, 0, !entering && brake == 0, true);
                }
                if (i == 5 * fps)
                {
                    float parked = -(car.X - bay.X) * bay.S - (car.Z - bay.Z) * bay.C;
                    Check(parked > 3.25f && parked < 3.80f && Math.Abs(car.Speed) < .2f,
                        $"Demo missed the bay ({parked:F2} m)");
                    Console.WriteLine($"Take {run + 1}, parked at {parked:F2} m inside at 5.00 s");
                    car.Park();
                }

                float door = Math.Clamp((t - 5.27f) / .64f, 0, .72f) * (1 - Math.Clamp((t - 6.32f) / .45f, 0, 1));
                bool walking = t >= 5.36f;
                var seat = new Vector2(car.X + .4f * bay.C, car.Z - .4f * bay.S);
                float walkIn = Math.Clamp((t - 7.05f) * 1.20f, 0, 1.60f);
                float walkOut = Math.Clamp((t - 9.25f) * 1.44f, 0, 6.05f);
                Vector2 foot = BayPoint(bay, 1.11f, depth + .20f + walkIn - walkOut);
                Vector2 eye = walking ? Vector2.Lerp(seat, foot, Math.Clamp((t - 5.36f) / .35f, 0, 1)) : seat;
                var surface = ground.Sample(eye.X, eye.Y);
                float y = walking ? surface.Height + 1.64f : car.BodyHeight + 1.25f;
                float facing = -MathF.Cos(MathF.PI * Math.Clamp((t - 8.55f) / .62f, 0, 1));
                var f = DriveFrame.FromCar(car, .80f, !walking, false, t >= seconds - .07f);
                if (walking)
                {
                    float travel = t > 5.37f ? Vector2.Distance(previous, eye) : 0;
                    walked += travel;
                    feet.Update(ref f, car, new WalkListener(eye.X, eye.Y, travel * fps, walked, surface.Kind),
                                facing * bay.C, -facing * bay.S, 1f / fps);
                }
                f.GtDoors = GtDoorListener.At(door, 0, car.X, car.Z, car.Yaw, eye.X, eye.Y,
                                               facing * bay.C, -facing * bay.S);
                f.SetDistrict(y, eye.X, eye.Y, facing * bay.C, -facing * bay.S);
                if (run == 1) f.Garage = new GarageFrame {
                    Listener = bay.EnclosureAt(eye.X, y, eye.Y), Across = facing,
                    Motor = bay.EnclosureAt(car.X - .9f * bay.S, car.BodyHeight + .57f, car.Z - .9f * bay.C),
                    Doors = bay.EnclosureAt(car.X, car.BodyHeight + .86f, car.Z)
                };
                sound.Render(block, 2, f);
                Array.Copy(block, 0, audio, (run * (seconds * fps + gap) + i) * block.Length, block.Length);
                previous = eye;
            }
        }
        Check(CrossoverPeak(audio) < .87 && CrossoverPeak(audio, true) < .20, "Garage preview clipped or clicked");
        Console.WriteLine("Original at 0.0 s. Concrete reflection at 14.5 s. Park at 5 s, door at 5.3–6.8 s, walk at 7–14 s in each take.");
        return audio;
    }
}
