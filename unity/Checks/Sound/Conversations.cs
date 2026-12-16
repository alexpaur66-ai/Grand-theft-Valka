using System;
using System.IO;
using PragueDrive;

static partial class Program
{
    static StreetLife People()
    {
        string root = AppContext.BaseDirectory;
        return new StreetLife(File.ReadAllText(root + "Promenades.csv"),
            new DistrictGround(File.ReadAllBytes(root + "Ground.bytes")), File.ReadAllText(root + "Track.csv"));
    }

    // More pairs than the live platforms ever place within earshot.
    static void DenseConversations()
    {
        const int rate = 48000;
        string root = AppContext.BaseDirectory;
        var rows = new System.Text.StringBuilder(File.ReadAllLines(root+"Promenades.csv")[0]+"\n");
        for (int x=55; x<=61; x+=2)
            for (int z=-388; z<=-385; ++z)
            {
                rows.AppendLine($"8,2,1,1,0,0,{x},{z},{x},{z},90,0.97");
                rows.AppendLine($"11,3,1,1,0,0,{x+1},{z},{x+1},{z},270,0.54");
            }
        var street = new StreetLife(rows.ToString(), People().Ground, File.ReadAllText(root+"Track.csv"));
        var car = new DriveModel();
        car.Reset(55, -375, 0);
        street.Reset(car);
        var live = new DriveSynth(rate, false);
        var control = new DriveSynth(rate, false);
        var frame = new DriveFrame { Volume = 1, Rpm = 900, Gear = 1 };
        float peak = 0, pan = 0, level = 0;
        var active = new float[2*rate/60];
        var quiet = new float[active.Length];
        double sum = 0;
        const int frames = 60*12;
        for (int i=0; i<frames; ++i)
        {
            street.Step(car, 1f/60);
            frame.Murmur = street.Conversations(53, -386, 1, 0);
            level = Math.Max(level, frame.Murmur.Level);
            pan = Math.Max(pan, frame.Murmur.Pan);
            live.Render(active, 2, frame);
            frame.Murmur = default;
            control.Render(quiet, 2, frame);
            for (int j=0; j<active.Length; ++j)
            {
                float v = active[j] - quiet[j];
                peak = Math.Max(peak, Math.Abs(v));
                sum += v*v;
            }
        }
        Console.WriteLine($"16 pairs at {rate} Hz, level {level:f3}, pan {pan:f3}, peak {peak:f6}, RMS {Math.Sqrt(sum/(active.Length*frames)):f6}");
        Check(level==1 && pan<=.78f && peak>.001f && peak<.08f, "Crowded platform gain");
    }

    static void Conversations()
    {
        DenseConversations();
        var street = People();
        var car = new DriveModel();
        // Stationary pair near the Ženské domovy bicycle stand.
        const float x = -60.2f, z = -371.7f;
        car.Reset(-90, -360, 0);
        street.Reset(car);
        var pair = Array.Find(street.Residents, p => p.Role == 2 && Math.Abs(p.Start.X-x)<.05f && Math.Abs(p.Start.Y-z)<.05f);
        Check(pair != null, "Missing courtyard pair");
        var hear = street.Conversations(x-2, z, 1, 0);
        for (int i=0; i<90 && hear.Level < .45f; ++i)
        {
            street.Step(car, 1/60f);
            hear = street.Conversations(x-2, z, 1, 0);
        }
        Check(hear.Level >= .45f && hear.Pan > .6f && street.Conversations(x-2, z, -1, 0).Pan < -.6f, "Conversation pan");
        Check(street.Conversations(x, z-30, 1, 0).Level == 0, "Outside hearing range");
        street.Step(car, 1/60f, new DriveObstacle(x-.9f, z, .28f, .28f, 0));
        Check(pair.Yielding && street.Conversations(x-2, z, 1, 0).Level == 0, "Partner speaks during retreat");
        car.Reset(0, 0, 0);
        street.Reset(car);
        Check(!pair.Visible && street.Conversations(x-2, z, 1, 0).Level == 0, "Hidden pair audible");
        car.Reset(55, -375, 0);
        street.Reset(car);
        float station = 0;
        for (int i=0; i<90; ++i)
        {
            street.Step(car, 1/60f);
            station = Math.Max(station, street.Conversations(53, -369, 1, 0).Level);
        }
        Check(station > .4f, "Missing platform conversation");

        const int rate = 48000;
        var frame = new DriveFrame { Volume = 1, Rpm = 900, Gear = 1, Murmur = hear };
        double Isolate(DriveFrame a)
        {
            var b = a;
            b.Murmur = default;
            return Rms(Read(new DriveSynth(rate, false), a, rate), Read(new DriveSynth(rate, false), b, rate));
        }
        double outside = Isolate(frame);
        frame.Cockpit = true;
        double inside = Isolate(frame);
        Console.WriteLine($"Conversation at 2 m: {outside:f6} exterior, {inside:f6} cabin");
        Check(outside > .0001 && outside < .015 && inside < .35*outside, "Murmur mix");
        frame.Levels = frame.Levels.With(MixBus.Ambience, 0);
        Check(Isolate(frame) == 0, "Murmur bypassed surroundings");
        frame.Levels = default;
        frame.Cockpit = false;
        var synth = new DriveSynth(rate, false);
        var output = new float[1024];
        synth.Render(output, 2, frame);
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i=0; i<200; i++)
        {
            street.Conversations(53, -369, 1, 0);
            synth.Render(output, 2, frame);
        }
        Check(GC.GetAllocatedBytesForCurrentThread()==before, "Conversation allocated memory");
        frame.Paused = true;
        Read(synth, frame, rate/8);
        Check(Rms(Read(synth, frame, rate/10)) == 0, "Conversation during pause");
        frame.Paused = false;
        frame.Murmur = default;
        frame.Levels = frame.Levels.With(MixBus.Ambience, 0).With(MixBus.Engine, 0).With(MixBus.Road, 0);
        Check(Rms(Read(synth, frame, rate/10)) == 0, "Murmur leaked after travel");
        Console.WriteLine("PASS  speaking pairs, visibility, giving way, stereo, cabin, fader, pause and memory");
    }

    static (float[] mix, float[] isolated) ConversationDemo()
    {
        const int rate = 48000, frames = 60*6, block = rate/60;
        var street = People();
        var car = new DriveModel();
        car.Reset(55, -390, 0);
        street.Reset(car);
        var mix = new float[2*block*frames];
        var isolated = new float[mix.Length];
        var live = new DriveSynth(rate, false);
        var control = new DriveSynth(rate, false);
        var listener = new DriveObstacle(52.95f, -369, .28f, .28f, 0);
        var frame = new DriveFrame { Volume = .8f, Rpm = 900, Gear = 1, Walk = new WalkFrame { Active = true, Motor = .045f } };
        for (int i=0; i<frames; ++i)
        {
            street.Step(car, 1f/60, listener);
            float angle = 1.24f*MathF.Cos(i*MathF.PI/frames);
            float rx = MathF.Cos(angle), rz = MathF.Sin(angle);
            frame.SetDistrict(5, listener.X, listener.Z, rx, rz);
            frame.Murmur = street.Conversations(listener.X, listener.Z, rx, rz);
            var active = Read(live, frame, block);
            frame.Murmur = default;
            var quiet = Read(control, frame, block);
            for (int j=0; j<active.Length; ++j)
            {
                mix[i*active.Length+j] = active[j];
                isolated[i*active.Length+j] = active[j]-quiet[j];
            }
        }
        Console.WriteLine($"Demo RMS {Rms(mix):f6} full, {Rms(isolated):f6} isolated");
        return (mix, isolated);
    }
}
