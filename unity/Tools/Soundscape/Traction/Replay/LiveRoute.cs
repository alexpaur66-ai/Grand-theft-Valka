using System;
using System.IO;
using PragueDrive;

// Replay actual board/alight calls on the two mapped tracks. The Nádražní
// platform crossing is a listener cut so the comparison stays short.
sealed class LiveRoute : IDisposable
{
    const int Hz = 60, Rate = 48000;
    const float Step = 1f / Hz;
    readonly StreetTram outward, returning;
    readonly TramCabinTrack outboundRail, returnRail;
    readonly DriveModel car = new DriveModel();
    readonly DistrictGround ground;
    readonly DriveSynth synth = new DriveSynth(Rate, false);
    readonly DriveMailbox mailbox = new DriveMailbox();
    readonly float[] audio = new float[2 * Rate / Hz];
    readonly BinaryWriter pcm;
    readonly StreamWriter trace;
    TramStopRequest request;
    StreetTram passenger;
    DriveObstacle walker;
    float x, z, yaw;
    bool leftWindow, paused, muted;
    int frame;
    float peak;

    public LiveRoute(string directory)
    {
        Directory.CreateDirectory(directory);
        string Baked(string name) => Path.Combine(AppContext.BaseDirectory, name);
        string standard = File.ReadAllText(Baked("Track.csv"));
        string back = File.ReadAllText(Baked("ReturnTrack.csv"));
        ground = new DistrictGround(File.ReadAllBytes(Baked("Ground.bytes")));
        car.SetEnvironment(ground.Sample);
        car.Reset(36, -330, 90);
        outward = new StreetTram(standard);
        returning = new StreetTram(back, returnService: true);
        outward.Other = returning;
        returning.Other = outward;
        outboundRail = new TramCabinTrack(standard);
        returnRail = new TramCabinTrack(back);
        pcm = new BinaryWriter(File.Create(Path.Combine(directory, "journey.pcm")));
        trace = new StreamWriter(Path.Combine(directory, "journey.csv"));
        trace.WriteLine("time,stage,x,z,outbound_station,outbound_speed,outbound_doors,outbound_bell," +
                        "return_station,return_speed,return_doors,return_bell,passenger,empty_reverse,paused,muted,rms,peak");
    }

    void AtPlatform(TramFrame stop, int door, float look)
    {
        x = stop.WorldX(StreetTram.LandingX, door * StreetTram.DoorSpacing);
        z = stop.WorldZ(StreetTram.LandingX, door * StreetTram.DoorSpacing);
        yaw = stop.Yaw + look;
        walker = new DriveObstacle(x, z, .28f, .28f, yaw);
    }

    void Tick(string stage)
    {
        if (!paused)
        {
            outward.Step(car, Step, walker);
            returning.Step(car, Step, walker);
            if (passenger != null) request.Update(passenger.Doors);
        }

        var state = DriveFrame.FromCar(car, muted ? 0 : .8f, false, false, paused);
        float atX = x, atZ = z, facing = yaw, seat = leftWindow ? -4.93f : 3.882f;
        if (passenger != null)
        {
            var body = passenger.Frame;
            atX = body.WorldX(leftWindow ? -.834f : .834f, seat);
            atZ = body.WorldZ(leftWindow ? -.834f : .834f, seat);
            facing = body.Yaw + (leftWindow ? -83 : 78);
        }
        else state.Walk.Active = true;
        float angle = facing * (MathF.PI / 180);
        float rx = MathF.Cos(angle), rz = -MathF.Sin(angle);
        if (passenger != null)
        {
            var body = passenger.Boxes[0];
            var rail = passenger.IsReturn ? returnRail : outboundRail;
            state.TramCabin = new TramCabinInput(passenger.Speed, passenger.Station, rail.Turn(passenger.Station),
                passenger.Doors, request.Chimes, seat).At(body.S, body.C, rx, rz, passenger.IsReturn);
        }
        state.SetDistrict(ground.Sample(atX, atZ).Height + (passenger == null ? 1.65f : 1.985f),
                          atX, atZ, rx, rz);
        void Hear(StreetTram coach, out TramExterior body, out TramDoorListener doors)
        {
            var pose = coach.Boxes[0];
            body = TramExterior.At(coach.X - atX, coach.Z - atZ, rx, rz, coach.Speed, coach.Bell,
                                   coach.Braking, coach.X, coach.Z
#if TRACTION_LIVE
                                   , coach.DriveEffort
#endif
            );
            doors = TramDoorListener.At(coach.Doors, coach.X, coach.Z, pose.S, pose.C, atX, atZ, rx, rz);
        }
        Hear(outward, out state.Tram, out state.TramDoors);
        Hear(returning, out state.ReturnTram, out state.ReturnTramDoors);
        mailbox.Publish(state, !paused);
        synth.Render(audio, 2, mailbox.Read());
        double sum = 0;
        float high = 0;
        foreach (float v in audio)
        {
            high = Math.Max(high, Math.Abs(v));
            sum += v * v;
            pcm.Write((short)Math.Clamp(v * 32767, -32768, 32767));
        }
        peak = Math.Max(peak, high);
        string aboard = passenger == null ? "street" : passenger.IsReturn ? "return" : "outbound";
        trace.WriteLine(FormattableString.Invariant(
            $"{frame++ / (double)Hz:F6},{stage},{atX:F4},{atZ:F4},{outward.Station:F4},{outward.Speed:F4},{outward.Doors:F4},{outward.Bell:F4},{returning.Station:F4},{returning.Speed:F4},{returning.Doors:F4},{returning.Bell:F4},{aboard},{returning.Repositioning},{paused},{muted},{Math.Sqrt(sum / audio.Length):F7},{high:F7}"));
    }

    void Wait(string stage, float seconds)
    {
        for (int i = 0; i < seconds * Hz; ++i) Tick(stage);
    }

    void Until(string stage, Func<bool> done)
    {
        for (int i = 0; i < 65 * Hz && !done(); ++i) Tick(stage);
        if (!done()) throw new InvalidOperationException($"Timed out at {stage}");
    }

    void Board(StreetTram coach, int door, string platform)
    {
        AtPlatform(coach.StopFrame(TramStop.Andel), door, -82);
        coach.RequestWait(car, walker);
        Until(platform, () => coach.SafeBoarding);
        Wait(platform, .8f);
        if (!coach.Board(car, walker)) throw new InvalidOperationException("Could not board at " + platform);
        passenger = coach;
        walker = default;
        leftWindow = false;
        request.Clear();
    }

    void Leave(StreetTram coach)
    {
        if (!coach.Release(car, 0)) throw new InvalidOperationException("Could not leave the coach");
        passenger = null;
        AtPlatform(coach.Frame, 0, -77);
    }

    public void Run()
    {
        Board(outward, -1, "Andel-platform");
        Until("outbound-departure", () => outward.RideFraction > .22f);
        leftWindow = true;
        if (!request.Press(outward.Doors)) throw new InvalidOperationException("No outbound stop request");
        Wait("outbound-stop-request", 1.1f);
        paused = true;
        Wait("pause", .45f);
        paused = false;
        Until("outbound-running", () => outward.SafeAlighting);
        Leave(outward);
        Wait("Nadrazni-west-platform", 1);

        Board(returning, 0, "Nadrazni-east-platform");
        Until("return-departure", () => returning.RideFraction > .18f);
        leftWindow = true;
        muted = true;
        Wait("volume-mute", .55f);
        muted = false;
        Until("return-running", () => returning.SafeAlighting);
        Leave(returning);
        Until("Andel-north-platform", () => returning.Repositioning);
        Wait("empty-reverse", 6);
        if (returning.Doors != 0 || returning.Bell > .001f)
            throw new InvalidOperationException("Empty coach left the platform with an open door or stale bell");
        Console.WriteLine($"Journey {frame / (double)Hz:F2} s, peak {20 * Math.Log10(peak):F1} dBFS");
    }

    public void Dispose()
    {
        trace.Dispose();
        pcm.Dispose();
    }
}
