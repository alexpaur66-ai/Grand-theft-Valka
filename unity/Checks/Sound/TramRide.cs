using System;
using System.Globalization;
using System.IO;
using System.Numerics;
using PragueDrive;

static partial class Program
{
    // Match the two camera anchors and the uninterrupted 120 Hz StreetTram
    // clock in the Anděl rider capture. Every video frame spans five ticks.
    const int RideTickRate = 120, RideStart = 8 * RideTickRate, RideEnd = 38 * RideTickRate;
    const int RideCut = 15 * RideTickRate + RideTickRate / 2, RideRequest = 24 * RideTickRate;

    static float InvariantFloat(string value) => float.Parse(value, CultureInfo.InvariantCulture);

    static void CheckRideFrame(string row, int tick, StreetTram tram, Vector3 forward, bool rear,
                               float yaw, float pitch)
    {
        var fields = row.Split(',');
        int frame = (tick - RideStart) / 5;
        float heading = MathF.Atan2(forward.X, forward.Z) * (180 / MathF.PI);
        Check(fields.Length == 13 && int.Parse(fields[0], CultureInfo.InvariantCulture) == frame
              && int.Parse(fields[2], CultureInfo.InvariantCulture) == tick
              && Math.Abs(InvariantFloat(fields[1]) - frame / 24f) < .00001f
              && Math.Abs(InvariantFloat(fields[3]) - tick / 120f) < .00001f
              && Math.Abs(InvariantFloat(fields[4]) - tram.Station) < .001f
              && Math.Abs(InvariantFloat(fields[5]) - tram.Speed) < .0001f
              && Math.Abs(InvariantFloat(fields[6]) - heading) < .003f
              && Math.Abs(InvariantFloat(fields[7]) - tram.Doors) < .0001f
              && fields[8] == (rear ? "rear-left" : "right") && InvariantFloat(fields[9]) == yaw
              && InvariantFloat(fields[10]) == pitch, $"Ride timing or camera differs at video frame {frame}");
    }

    static float[] TramRideDemo(string videoCsv)
    {
        const int rate = 48000, blockSize = rate / RideTickRate;
        string Baked(string name) => Path.Combine(AppContext.BaseDirectory, name);
        string trackCsv = File.ReadAllText(Baked("Track.csv"));
        string[] rows = trackCsv.Trim().Split('\n');
        var track = new Vector2[rows.Length - 1];
        for (int i = 0; i < track.Length; ++i)
        {
            var fields = rows[i + 1].Split(',');
            track[i] = new Vector2(InvariantFloat(fields[0]), InvariantFloat(fields[1]));
        }
        var ground = new DistrictGround(File.ReadAllBytes(Baked("Ground.bytes")));
        Vector3 Rail(float station)
        {
            int i = (int)station;
            Vector2 at = Vector2.Lerp(track[i], track[i + 1], station - i);
            return new Vector3(at.X, ground.Sample(at.X, at.Y).Height + .012f, at.Y);
        }

        var car = new DriveModel();
        car.Reset(99, -20, 0);
        var tram = new StreetTram(trackCsv);
        var curvature = new TramCabinTrack(trackCsv);
        var request = new TramStopRequest();
        var crowd = new StreetLife(File.ReadAllText(Baked("Promenades.csv")), ground, trackCsv);
        crowd.Reset(car);
        var traffic = new StreetTraffic(File.ReadAllText(Baked("Lanes.csv")), ground, tram.Boxes);
        var synth = new DriveSynth(rate, false);
        var street = new DriveSynth(rate, false);
        var box = new DriveMailbox();
        var streetBox = new DriveMailbox();
        var block = new float[blockSize * 2];
        var reference = new float[block.Length];
        var audio = new float[(RideEnd - RideStart) * block.Length];
        string[] video = videoCsv == null ? null : File.ReadAllLines(videoCsv);
        if (video != null) Check(video.Length == 721 && video[0].StartsWith("frame,film_seconds,simulation_tick_120hz,"),
                                 "Expected the 720-frame ride timeline CSV");

        double rideEnergy = 0, streetEnergy = 0;
        float peak = 0;
        float requestStation = 0;
        for (int tick = 0; tick < RideEnd; ++tick)
        {
            if (tick == 5 * RideTickRate)
            {
                for (int door = 0; door <= 2 && !tram.Aboard; ++door)
                {
                    tram.Door(door == 2 ? -1 : door, out float x, out float z, out _, out _);
                    tram.Board(car, new DriveObstacle(x, z, .28f, .28f, 0));
                }
                Check(tram.Aboard, "Could not board during the Anděl dwell used by the video");
            }
            request.Update(tram.Doors);
            if (tick == RideRequest)
            {
                Check(tram.Aboard && request.Press(tram.Doors), "Film stop request was refused");
                requestStation = tram.Station;
            }
            Vector3 rearBogie = Rail(tram.Station - 3.35f), frontBogie = Rail(tram.Station + 3.35f);
            Vector3 origin = (rearBogie + frontBogie) * .5f;
            Vector3 forward = Vector3.Normalize(frontBogie - rearBogie);
            Vector3 right = Vector3.Normalize(Vector3.Cross(Vector3.UnitY, forward));
            Vector3 up = Vector3.Cross(forward, right);
            bool rear = tick >= RideCut;
            float yaw = rear ? -83 : 78, pitch = rear ? -9 : -7;
            float yawRad = yaw * (MathF.PI / 180);
            float seat = rear ? -4.930f : 3.882f;
            Vector3 at = origin + (rear ? -.834f : .834f) * right + 1.985f * up + seat * forward;
            Vector3 across = MathF.Cos(yawRad) * right - MathF.Sin(yawRad) * forward;
            var coach = tram.Boxes[0];
            var input = tram.Aboard ? new TramCabinInput(tram.Speed, tram.Station, curvature.Turn(tram.Station),
                tram.Doors, request.Chimes, seat).At(coach.S, coach.C, across.X, across.Z) : default;
            if (video != null && tick >= RideStart && (tick - RideStart) % 5 == 0)
                CheckRideFrame(video[(tick - RideStart) / 5 + 1], tick, tram, forward, rear, yaw, pitch);

            var frame = DriveFrame.FromCar(car, .8f, false, false, false);
            frame.TramCabin = input;
            frame.SetDistrict(at.Y, at.X, at.Z, across.X, across.Z);
            frame.Tram = TramExterior.At(tram.X - at.X, tram.Z - at.Z, across.X, across.Z,
                                        tram.Speed, tram.Bell, tram.Braking, tram.X, tram.Z, tram.DriveEffort);
            frame.TramDoors = TramDoorListener.At(tram.Doors, tram.X, tram.Z, coach.S, coach.C,
                at.X, at.Z, across.X, across.Z);
            frame.Murmur = crowd.Conversations(at.X, at.Z, across.X, across.Z);
            var ears = new TrafficListener(at.X, at.Z, across.X, across.Z, tram.Frame.Yaw, tram.Speed);
            PassingCar Hear(int i) => i >= traffic.Count ? default :
                ears.Hear(traffic.Boxes[i], traffic.Model(i), traffic.Speed(i), traffic.Braking(i));
            frame.Car0 = Hear(0); frame.Car1 = Hear(1); frame.Car2 = Hear(2); frame.Car3 = Hear(3);
            frame.Car4 = Hear(4); frame.Car5 = Hear(5); frame.Car6 = Hear(6); frame.Car7 = Hear(7);
            frame.Car8 = Hear(8); frame.Car9 = Hear(9); frame.Car10 = Hear(10);
            box.Publish(frame);
            synth.Render(block, 2, box.Read());
            frame.Levels = frame.Levels.With(MixBus.Road, 0);
            streetBox.Publish(frame);
            street.Render(reference, 2, streetBox.Read());
            if (tick >= RideStart) Array.Copy(block, 0, audio, (tick - RideStart) * block.Length, block.Length);
            for (int i = 0; i < block.Length; ++i)
            {
                if (tick >= RideStart) peak = Math.Max(peak, Math.Abs(block[i]));
                if (tram.Speed < 4 || tick >= RideRequest && tick < RideRequest + RideTickRate) continue;
                double difference = block[i] - reference[i];
                rideEnergy += difference * difference;
                streetEnergy += reference[i] * reference[i];
            }
            tram.Step(car, 1f / RideTickRate);
            traffic.Step(car, 1f / RideTickRate);
            crowd.Step(car, 1f / RideTickRate, new DriveObstacle(origin.X, origin.Z, .28f, .28f, 0));
        }
        double balance = 10*Math.Log10(rideEnergy/streetEnergy);
        Check(peak > .04f && peak < .87f && balance > -8 && balance < 18,
              $"Ride mix headroom or moving cabin balance ({peak:F3}, {balance:F1} dB)");
        Check(tram.SafeAlighting, "Ride did not finish with the passenger at the open terminal stop");
        Console.WriteLine($"Ride mix: 30 s, cut at 7.500 s, E request at 16.000 s / station {requestStation:F3}.");
        Console.WriteLine($"Moving cabin {balance:+0.0;-0.0;0.0} dB versus the street, peak {20*Math.Log10(peak):F1} dBFS, RMS {20*Math.Log10(Rms(audio)):F1} dBFS.");
        if (video != null) Console.WriteLine("PASS  All 720 stations, speeds, door positions, clocks and camera angles match the film CSV.");
        return audio;
    }
}
