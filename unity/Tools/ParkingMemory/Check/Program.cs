using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text.Json;
using PragueDrive;

// Runs the shared vectors through the C# rules, then parks both cars at real
// spots with the production DriveModel, DistrictGround and FreeDriveMap.
// Reads files from the build folder only; writes nothing.
static class Program
{
    static int failures, checks;

    static void Expect(bool ok, string what)
    {
        ++checks;
        if (ok) return;
        ++failures;
        Console.WriteLine("FAIL " + what);
    }

    static string Name(ParkVerdict v) => v switch
    {
        ParkVerdict.Ok => "ok", ParkVerdict.NoRecord => "no_record", ParkVerdict.Corrupt => "corrupt",
        ParkVerdict.WrongVersion => "wrong_version", ParkVerdict.StaleVehicle => "stale_vehicle",
        ParkVerdict.NotDriving => "not_driving", ParkVerdict.Moving => "moving",
        ParkVerdict.NotSettled => "not_settled", ParkVerdict.NoHandbrake => "no_handbrake",
        ParkVerdict.OutsideDistrict => "outside_district", ParkVerdict.OffRoad => "off_road",
        ParkVerdict.OnRails => "on_rails", ParkVerdict.Occupied => "occupied",
        ParkVerdict.ChangedRoads => "changed_roads", _ => "?",
    };

    static float F(JsonElement e) => e.ValueKind == JsonValueKind.String ? float.NaN : e.GetSingle();
    static float Gap(JsonElement e) { float v = e.GetSingle(); return v >= 1e8f ? float.PositiveInfinity : v; }

    static PlaceSample Place(JsonElement s) => new PlaceSample(
        s.GetProperty("edge_distance").GetSingle(), s.GetProperty("wheels_on_road").GetInt32(),
        Gap(s.GetProperty("rail_gap")), Gap(s.GetProperty("obstacle_gap")), s.GetProperty("station").GetSingle());

    static int Main()
    {
        string dir = AppContext.BaseDirectory;
        using var doc = JsonDocument.Parse(File.ReadAllText(Path.Combine(dir, "vectors.json")));
        var root = doc.RootElement;
        string route = File.ReadAllText(Path.Combine(dir, "Route.csv"));
        uint key = ParkingMemory.MapKey(route);
        Expect(key.ToString("x8") == root.GetProperty("map_key").GetString(), "map key");

        // 1. Shared vectors.
        foreach (var c in root.GetProperty("decode").EnumerateArray())
        {
            var v = ParkingMemory.Decode(c.GetProperty("text").GetString(), out var spot);
            string label = c.GetProperty("label").GetString();
            Expect(Name(v) == c.GetProperty("verdict").GetString(), $"decode '{label}': {Name(v)}");
            if (c.GetProperty("spot").ValueKind == JsonValueKind.Object)
            {
                var s = c.GetProperty("spot");
                Expect(spot.Car == s.GetProperty("car").GetInt32() && spot.X == s.GetProperty("x").GetSingle() &&
                       spot.Z == s.GetProperty("z").GetSingle() && spot.Yaw == s.GetProperty("yaw").GetSingle() &&
                       spot.Station == s.GetProperty("station").GetSingle() &&
                       spot.MapKey == s.GetProperty("map_key").GetUInt32(), $"decode fields '{label}'");
                if (v == ParkVerdict.Ok)
                    Expect(ParkingMemory.Encode(spot) == c.GetProperty("text").GetString(), $"re-encode '{label}'");
            }
        }
        foreach (var c in root.GetProperty("stop").EnumerateArray())
        {
            var s = c.GetProperty("sample");
            var v = ParkingMemory.CheckStop(new StopSample(s.GetProperty("driving").GetBoolean(), s.GetProperty("car").GetInt32(),
                F(s.GetProperty("speed")), F(s.GetProperty("still_seconds")), s.GetProperty("handbrake").GetBoolean()));
            Expect(Name(v) == c.GetProperty("verdict").GetString(), $"stop '{c.GetProperty("label").GetString()}': {Name(v)}");
        }
        foreach (var c in root.GetProperty("restore").EnumerateArray())
        {
            ParkingMemory.Decode(c.GetProperty("text").GetString(), out var spot);
            uint now = uint.Parse(c.GetProperty("current_key").GetString(), NumberStyles.HexNumber, CultureInfo.InvariantCulture);
            var v = ParkingMemory.CheckRestore(spot, now, c.GetProperty("available").GetInt32(), Place(c.GetProperty("sample")));
            Expect(Name(v) == c.GetProperty("verdict").GetString(), $"restore '{c.GetProperty("label").GetString()}': {Name(v)}");
        }
        foreach (var c in root.GetProperty("geometry").EnumerateArray())
        {
            var b = new float[10]; int i = 0;
            foreach (var e in c.GetProperty("boxes").EnumerateArray()) b[i++] = e.GetSingle();
            float g = ParkingMemory.BoxGap(b[0], b[1], b[2], b[3], b[4], b[5], b[6], b[7], b[8], b[9]);
            Expect(Math.Abs(g - c.GetProperty("gap").GetSingle()) < 1e-4, $"box gap {g}");
        }
        foreach (var c in root.GetProperty("rail").EnumerateArray())
        {
            var p = c.GetProperty("pose"); var t = c.GetProperty("track");
            float g = ParkingMemory.RailGap(p[0].GetSingle(), p[1].GetSingle(), p[2].GetSingle(),
                new[] { t[0][0].GetSingle(), t[1][0].GetSingle() }, new[] { t[0][1].GetSingle(), t[1][1].GetSingle() });
            Expect(Math.Abs(g - c.GetProperty("gap").GetSingle()) < 1e-4, $"rail gap {g}");
        }
        int vectorChecks = checks;

        // 2. The real district, sampled by the production classes.
        var ground = new DistrictGround(File.ReadAllBytes(Path.Combine(dir, "Ground.bytes")));
        var map = new FreeDriveMap(route);
        var trackFiles = new[] { "Track.csv", "ReturnTrack.csv", "RadlickaOpposite.csv" };
        var tracks = Array.ConvertAll(trackFiles, f => ParkingMemory.ParseTrack(File.ReadAllText(Path.Combine(dir, f))));
        Expect(ParkingMemory.ParseTrack(null).x.Length == 0 && ParkingMemory.ParseTrack("x,z\n1,NaN\n").x.Length == 0,
               "bad track tables give no track");
        var hx = new float[4]; var hz = new float[4];
        PlaceSample Sample(int car, float x, float z, float yaw)
        {
            ParkingMemory.Hubs(car, x, z, yaw, hx, hz);
            int road = 0;
            for (int i = 0; i < 4; ++i)
            {
                var k = ground.Sample(hx[i], hz[i]).Kind;
                if (k == DriveSurfaceKind.Asphalt || k == DriveSurfaceKind.Cobble) ++road;
            }
            float rail = float.PositiveInfinity;
            foreach (var (tx, tz) in tracks) rail = Math.Min(rail, ParkingMemory.RailGap(x, z, yaw, tx, tz));
            return new PlaceSample(FreeDriveMap.EdgeDistance(x, z), road, rail,
                ParkingMemory.ObstacleGap(x, z, yaw, ground.Obstacles), map.Closest(x, z).Station);
        }
        foreach (var s in root.GetProperty("spots").EnumerateArray())
        {
            string name = s.GetProperty("name").GetString();
            float x = s.GetProperty("x").GetSingle(), z = s.GetProperty("z").GetSingle(), yaw = s.GetProperty("yaw").GetSingle();
            foreach (var c in s.GetProperty("cars").EnumerateArray())
            {
                int car = c.GetProperty("car").GetInt32();
                var p = Sample(car, x, z, yaw);
                var want = Place(c.GetProperty("sample"));
                Expect(p.WheelsOnRoad == want.WheelsOnRoad, $"{name} car {car} wheels {p.WheelsOnRoad}");
                Expect(Close(p.RailGap, want.RailGap, 2e-3f) && Close(p.ObstacleGap, want.ObstacleGap, 2e-3f) &&
                       Close(p.EdgeDistance, want.EdgeDistance, 2e-3f) && Close(p.Station, want.Station, .05f),
                       $"{name} car {car} sample rail {p.RailGap} obstacle {p.ObstacleGap} station {p.Station}");
                Expect(Name(ParkingMemory.CheckPlace(p)) == c.GetProperty("verdict").GetString(),
                       $"{name} car {car} place {Name(ParkingMemory.CheckPlace(p))}");
            }
        }

        // 3. Park, remember and restore with the real drive model at three rates.
        string[] good = { "andel-radlicka-kerb", "konvarce-right-2216", "devin-kerb", "domovy-sc03" };
        Console.WriteLine("spot                  car  Hz  still_s  drift_mm  hold_drift_mm  record");
        foreach (var s in root.GetProperty("spots").EnumerateArray())
        {
            string name = s.GetProperty("name").GetString();
            if (Array.IndexOf(good, name) < 0) continue;
            float x = s.GetProperty("x").GetSingle(), z = s.GetProperty("z").GetSingle(), yaw = s.GetProperty("yaw").GetSingle();
            for (int car = 0; car < 2; ++car)
            foreach (int hz2 in new[] { 30, 60, 144 })
            {
                float dt = 1f / hz2;
                var model = new DriveModel();
                model.SetEnvironment(ground.Sample);
                model.SetObstacles(ground.Obstacles);
                model.Reset(x, z, yaw);
                if (car == 1) Expect(model.TrySwitchVehicle() && model.IsCrossover, $"{name} swap to crossover");
                float still = 0; var verdicts = new HashSet<ParkVerdict>();
                float x0 = model.X, z0 = model.Z;
                for (int i = 0; i < 3 * hz2; ++i)
                {
                    model.Step(dt, 0, 0, 0, true, true);
                    still = model.BodySpeed <= ParkingMemory.Stopped ? still + dt : 0;
                    verdicts.Add(ParkingMemory.CheckStop(new StopSample(true, car, model.BodySpeed, still, true)));
                }
                var stop = ParkingMemory.CheckStop(new StopSample(true, car, model.BodySpeed, still, true));
                Expect(stop == ParkVerdict.Ok, $"{name} car {car} {hz2} Hz stop {Name(stop)}");
                Expect(!verdicts.Contains(ParkVerdict.Ok) || verdicts.Contains(ParkVerdict.NotSettled),
                       $"{name} car {car} {hz2} Hz accepted before settling");
                float drift = Dist(model.X, model.Z, x0, z0);
                var spot = new ParkedSpot(car, model.X, model.Z, model.Yaw, map.Closest(model.X, model.Z).Station, key);
                string text = ParkingMemory.Encode(spot);
                Expect(text.Length <= ParkingMemory.MaxLength, $"{name} record length {text.Length}");
                Expect(ParkingMemory.Decode(text, out var back) == ParkVerdict.Ok, $"{name} decode");
                var restore = ParkingMemory.CheckRestore(back, key, 3, Sample(back.Car, back.X, back.Z, back.Yaw));
                Expect(restore == ParkVerdict.Ok, $"{name} car {car} {hz2} Hz restore {Name(restore)}");
                // Restore into a fresh model: the active car may differ from the record.
                var next = new DriveModel();
                next.SetEnvironment(ground.Sample);
                next.SetObstacles(ground.Obstacles);
                next.Reset(back.X, back.Z, back.Yaw);
                if (back.Car == 1 && !next.IsCrossover) next.TrySwitchVehicle();
                Expect(next.IsCrossover == (car == 1), $"{name} restored body");
                float bx = next.X, bz = next.Z;
                for (int i = 0; i < 2 * hz2; ++i) next.Step(dt, 0, 0, 0, true, true);
                float hold = Dist(next.X, next.Z, bx, bz);
                Expect(hold < .05f && Dist(bx, bz, model.X, model.Z) < .01f, $"{name} car {car} {hz2} Hz restored hold {hold}");
                Console.WriteLine($"{name,-21} {car,3} {hz2,3} {still,8:F2} {drift * 1000,9:F1} {hold * 1000,14:F1}  {text}");
            }
        }

        // 3b. Drive in: 10 m back along the heading, creep forward, brake, then handbrake.
        Console.WriteLine("drive-in              car  Hz  verdicts seen (in order)                 final restore");
        foreach (var s in root.GetProperty("spots").EnumerateArray())
        {
            string name = s.GetProperty("name").GetString();
            // SC03 is entered by reversing through a gate; a straight run-in starts off the court.
            if (Array.IndexOf(good, name) < 0 || name == "domovy-sc03") continue;
            float x = s.GetProperty("x").GetSingle(), z = s.GetProperty("z").GetSingle(), yaw = s.GetProperty("yaw").GetSingle();
            float fx = MathF.Sin(yaw * MathF.PI / 180), fz = MathF.Cos(yaw * MathF.PI / 180);
            for (int car = 0; car < 2; ++car)
            foreach (int hz2 in new[] { 30, 60, 144 })
            {
                float dt = 1f / hz2;
                var model = new DriveModel();
                model.SetEnvironment(ground.Sample);
                model.SetObstacles(ground.Obstacles);
                model.Reset(x - 10 * fx, z - 10 * fz, yaw);
                if (car == 1) model.TrySwitchVehicle();
                var seen = new List<ParkVerdict>();
                float still = 0;
                for (int i = 0; i < 8 * hz2; ++i)
                {
                    float t = i * dt;
                    bool go = t < 2.5f, hand = t > 5f;
                    // Brake only while still rolling forward: a held brake at rest engages reverse.
                    model.Step(dt, go ? 1 : 0, !go && model.Speed > ParkingMemory.Stopped ? 1 : 0, 0, hand, true);
                    still = model.BodySpeed <= ParkingMemory.Stopped ? still + dt : 0;
                    var v = ParkingMemory.CheckStop(new StopSample(true, car, model.BodySpeed, still, hand));
                    if (seen.Count == 0 || seen[seen.Count - 1] != v) seen.Add(v);
                }
                Expect(seen[seen.Count - 1] == ParkVerdict.Ok, $"{name} drive-in car {car} {hz2} Hz ends {Name(seen[seen.Count - 1])}");
                int mi = seen.IndexOf(ParkVerdict.Moving), ok = seen.IndexOf(ParkVerdict.Ok);
                Expect(mi >= 0 && ok > mi && seen.GetRange(mi, ok - mi).Contains(ParkVerdict.NotSettled),
                       $"{name} drive-in car {car} {hz2} Hz order");
                var p = Sample(car, model.X, model.Z, model.Yaw);
                var spot = new ParkedSpot(car, model.X, model.Z, model.Yaw, p.Station, key);
                ParkingMemory.Decode(ParkingMemory.Encode(spot), out var back);
                var r = ParkingMemory.CheckRestore(back, key, 3, Sample(car, back.X, back.Z, back.Yaw));
                Expect(r == ParkingMemory.CheckPlace(p), $"{name} drive-in restore matches live check");
                Console.WriteLine($"{name,-21} {car,3} {hz2,3}  {string.Join(" > ", seen.ConvertAll(Name)),-40} {Name(r)}");
            }
        }

        // 4. Without the handbrake on the steepest spot the record is refused whatever the car does.
        {
            var model = new DriveModel();
            model.SetEnvironment(ground.Sample);
            model.SetObstacles(ground.Obstacles);
            model.Reset(1.651f, -1857.728f, -65.445f);
            float still = 0;
            for (int i = 0; i < 180; ++i)
            {
                model.Step(1f / 60, 0, 0, 0, false, true);
                still = model.BodySpeed <= ParkingMemory.Stopped ? still + 1f / 60 : 0;
            }
            var v = ParkingMemory.CheckStop(new StopSample(true, 0, model.BodySpeed, still, false));
            Expect(v == ParkVerdict.NoHandbrake || v == ParkVerdict.Moving || v == ParkVerdict.NotSettled,
                   $"Na Konvářce without handbrake {Name(v)}");
            Console.WriteLine($"Na Konvářce 9% without handbrake, 3 s at 60 Hz: speed {model.BodySpeed:F3} m/s, verdict {Name(v)}");
        }

        Console.WriteLine($"{checks - failures}/{checks} checks passed ({vectorChecks} from vectors.json)");
        return failures == 0 ? 0 : 1;
    }

    static bool Close(float a, float b, float tol) =>
        (float.IsPositiveInfinity(a) && float.IsPositiveInfinity(b)) || Math.Abs(a - b) <= tol;
    static float Dist(float ax, float az, float bx, float bz) => MathF.Sqrt((ax - bx) * (ax - bx) + (az - bz) * (az - bz));
}
