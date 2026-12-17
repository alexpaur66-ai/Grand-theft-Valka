using System;
using System.IO;
using System.Numerics;
using PragueDrive;

// A fixed listener by the garden window. Use the production district mix and
// mechanical cues with an approximate wall filter and latch pan. Dynamic
// traffic, radio and conversations are omitted from this offline take.
static class WindowTake
{
    const int Hz = 60, Rate = 48000, Samples = Rate / Hz;
    const float Pi = MathF.PI;
    public static void Record(FlatPlan room, string root, string folder)
    {
        Directory.CreateDirectory(folder);
        string Read(string name) => File.ReadAllText(Path.Combine(root, name + ".csv"));
        var ground = new DistrictGround(File.ReadAllBytes(Path.Combine(root, "Ground.bytes")));
        var sight = new SightLine(ground.Obstacles, overhangs:Read("Overhangs"), lowWalls:Read("CameraTops"));
        var at = room.At(-3.33f,.79f);
        var right = new Vector2(room.Outward.Y,-room.Outward.X);
        var vent = new GardenVent();
        var engine = new DriveSynth(Rate, false);
        var frame = new DriveFrame { Volume = .44f, Rpm = 900, Gear = 1,
                                    Walk = new WalkFrame { Active = true } };
        frame.SetDistrict(room.FloorY+1.65f,at.X,at.Y,right.X,right.Y);
        var tap = new float[GardenVent.Length(Rate)];
        var buffer = new float[2*Samples];
        float left = 0, rightLow = 0;
        var hand = GardenVent.LatchPoint(room);
        float distance = (hand-new Vector3(at.X,room.FloorY+1.65f,at.Y)).Length();
        float rolloff = Math.Clamp((14-distance)/(14-.6f),0,1);
        int next = tap.Length;
        float gain = .44f*MathF.Sqrt(.44f);
        float peak = 0;
        using var track = new BinaryWriter(new FileStream(Path.Combine(folder,"garden.f32"),FileMode.CreateNew));
        using var poses = new StreamWriter(new FileStream(Path.Combine(folder,"poses.csv"),FileMode.CreateNew));
        poses.WriteLine("frame,fraction,qx,qy,qz,qw,x,y,z,cordY,cutoff,enclosure,gain,corner,cue");
        for (int i=0; i<Hz*16; i++)
        {
            if (i == Hz*3 || i == Hz*12) vent.Toggle();
            var cue = vent.Step(1f/Hz);
            if (cue != GardenVent.Cue.None)
            {
                GardenVent.Render(cue,tap,Rate);
                next=0;
            }
            float cutoff = vent.WallCutoff(room);
            var listener = HillCourtsAcoustics.At(at.X,room.FloorY+1.65f,at.Y,
                right.X,right.Y,vent.Enclosure(room),0,.3f,sight);
            if (!listener.Audible) throw new Exception("Inaudible garden at the window");
            Array.Clear(buffer,0,buffer.Length);
            frame.HillCourts = listener;
            engine.Render(buffer,2,frame);
            float mix = 1-MathF.Exp(-2*Pi*cutoff/Rate);
            for (int n=0; n<Samples; n++)
            {
                left += mix*(buffer[2*n]-left);
                rightLow += mix*(buffer[2*n+1]-rightLow);
                float latch = next < tap.Length ? tap[next++]*rolloff*.7071f : 0;
                float l = left+gain*latch, r = rightLow+gain*latch;
                peak = Math.Max(peak,Math.Max(Math.Abs(l),Math.Abs(r)));
                track.Write(l);
                track.Write(r);
            }
            vent.SashPose(room,out var q,out var p);
            poses.WriteLine(FormattableString.Invariant(
                $"{i},{vent.Fraction:R},{q.X:R},{q.Y:R},{q.Z:R},{q.W:R},{p.X:R},{p.Y:R},{p.Z:R},{vent.CordOffset.Y:R},{cutoff:R},{vent.Enclosure(room):R},{listener.GardenLevel:R},{listener.GardenCorner:R},{cue}"));
        }
        Console.WriteLine($"Window at {at}, stereo peak {peak:R}");
        if (!(peak > 0 && peak < 1)) throw new Exception("Invalid preview signal");
    }
}
