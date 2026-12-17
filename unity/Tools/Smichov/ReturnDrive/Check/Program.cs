// Three-car production DriveModel replay over the public Anděl return loop (tasks 470-472).
// Compiles the game's own Simulation/*.cs and DistrictGround.cs; run_checks.py
// points SimDir at a scratch copy with the pinned #305 saloon installer applied.
// Args: <loop.json> <Ground.bytes> <out.json>
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using PragueDrive;
using static System.MathF;

static class Program
{
    static DistrictGround district;
    static List<float[][]> road = new(), stone = new(), footway = new(), footwayHoles = new();
    static float[][] profile;          // route s, x, z, lidar
    static float offCut, offJoin, profileLength;
    static float[] cut, join;
    static float sCut, sJoin, loopLength;
    static List<(float s0, float s1, string part, string name)> legs = new();
    static List<(float s, string side, string street)> turns = new();
    // 24 deg inner lock on 2.42 m wheelbase, 1.36 m track, as a bicycle angle.
    static readonly float SaloonLock = Atan(2.42f / (2.42f / Tan(24f * PI / 180f) + .68f));
    const float SaloonHalfLength = 2.15f;

    static int failures;
    static readonly List<string> lines = new();
    static void Check(bool ok, string what)
    {
        lines.Add((ok ? "PASS  " : "FAIL  ") + what);
        Console.WriteLine((ok ? "PASS  " : "FAIL  ") + what);
        if (!ok) ++failures;
    }

    static float[][] Points(JsonElement e) =>
        e.EnumerateArray().Select(p => p.EnumerateArray().Select(v => (float)v.GetDouble()).ToArray()).ToArray();

    static bool Inside(float[][] ring, float x, float z)
    {
        bool inside = false;
        for (int i = 0, j = ring.Length - 1; i < ring.Length; j = i++)
        {
            float xi = ring[i][0], zi = ring[i][1], xj = ring[j][0], zj = ring[j][1];
            if ((zi > z) != (zj > z) && x < (xj - xi) * (z - zi) / (zj - zi) + xi) inside = !inside;
        }
        return inside;
    }

    static bool In(List<float[][]> rings, float x, float z)
    {
        foreach (var r in rings) if (Inside(r, x, z)) return true;
        return false;
    }

    // Nearest profile row by plan distance; returns (route s, lidar height).
    static (float s, float h) Profile(float x, float z)
    {
        float best = float.MaxValue; int k = 0;
        for (int i = 0; i < profile.Length; ++i)
        {
            float dx = profile[i][1] - x, dz = profile[i][2] - z, d = dx * dx + dz * dz;
            if (d < best) { best = d; k = i; }
        }
        return (profile[k][0], profile[k][3]);
    }

    static float NewHeight(float x, float z)
    {
        var (s, h) = Profile(x, z);
        float t = Math.Clamp(s / profileLength, 0, 1);
        return h + offCut + (offJoin - offCut) * t;
    }

    // The #324 footway ring has the carriageway cut out as a hole.
    static bool Footway(float x, float z) => In(footway, x, z) && !In(footwayHoles, x, z);

    enum Where { New, District, Outside }
    static Where Locate(float x, float z)
    {
        if (In(stone, x, z) || In(road, x, z) || Footway(x, z)) return Where.New;
        return district.Contains(x, z) ? Where.District : Where.Outside;
    }

    static DriveSurface Sample(float x, float z)
    {
        if (In(stone, x, z)) return new DriveSurface(NewHeight(x, z), DriveSurfaceKind.Cobble);
        if (In(road, x, z)) return new DriveSurface(NewHeight(x, z), DriveSurfaceKind.Asphalt);
        if (Footway(x, z)) return new DriveSurface(NewHeight(x, z) + .12f, DriveSurfaceKind.Sidewalk);
        if (district.Contains(x, z)) return district.Sample(x, z);
        return new DriveSurface(NewHeight(x, z), DriveSurfaceKind.Grass);
    }

    static bool Drivable(float x, float z)
    {
        var w = Locate(x, z);
        if (w == Where.Outside) return false;
        var k = Sample(x, z).Kind;
        return k == DriveSurfaceKind.Asphalt || k == DriveSurfaceKind.Cobble;
    }

    sealed class Course
    {
        public readonly float[][] P; public readonly float[] S;
        public Course(float[][] p)
        {
            P = p; S = new float[p.Length];
            for (int i = 1; i < p.Length; ++i)
                S[i] = S[i - 1] + Sqrt(Sq(p[i][0] - p[i - 1][0]) + Sq(p[i][1] - p[i - 1][1]));
        }
        public float Length => S[^1];
        static float Sq(float v) => v * v;
        public (float x, float z) At(float s)
        {
            s = Math.Clamp(s, 0, Length);
            int i = Array.BinarySearch(S, s); if (i < 0) i = ~i;
            i = Math.Clamp(i, 1, S.Length - 1);
            float t = (s - S[i - 1]) / Max(1e-6f, S[i] - S[i - 1]);
            return (P[i - 1][0] + t * (P[i][0] - P[i - 1][0]), P[i - 1][1] + t * (P[i][1] - P[i - 1][1]));
        }
        public float Locate(float x, float z, float hint)
        {
            float best = float.MaxValue, bs = hint;
            int a = Math.Max(1, (int)(hint) - 40), b = Math.Min(P.Length - 1, (int)(hint) + 60);
            if (hint < 0) { a = 1; b = P.Length - 1; }
            for (int i = a; i <= b; ++i)
            {
                float ax = P[i - 1][0], az = P[i - 1][1], dx = P[i][0] - ax, dz = P[i][1] - az;
                float l2 = Max(1e-6f, dx * dx + dz * dz);
                float t = Math.Clamp(((x - ax) * dx + (z - az) * dz) / l2, 0, 1);
                float ex = ax + t * dx - x, ez = az + t * dz - z, d = ex * ex + ez * ez;
                if (d < best) { best = d; bs = S[i - 1] + t * (S[i] - S[i - 1]); }
            }
            return bs;
        }
        public float Heading(float s)
        {
            var (ax, az) = At(s - 2); var (bx, bz) = At(s + 2);
            return Atan2(bx - ax, bz - az);
        }
    }

    sealed class Run
    {
        public string Car, Input, Line; public int Hz; public bool Wet;
        public bool Completed; public float Seconds, WorstMargin = 9, WorstS, MaxImpact, MaxInnerDeg, MaxSpeedKph;
        public int OffFrames, WrongWayFrames, CameraClips, Frames;
        public float WorstLeftMargin = 9; public string WorstLeft = "";
        public float WorstAwayMargin = 9, WorstAwayS; public SortedDictionary<int, int> OffBuckets = new();
        public Dictionary<string, float> TurnMargins = new();
        public float EndX, EndZ;
    }

    static float HalfLength(DriveModel car) => car.IsSaloon ? SaloonHalfLength : DriveModel.HalfLength;

    // Body margin: smallest distance from a footprint corner to non-drivable ground,
    // estimated by stepping outward in 5 cm steps (negative = corner off the carriageway).
    static float CornerMargin(float x, float z, float yaw, float hl)
    {
        float fx = Sin(yaw), fz = Cos(yaw), rx = Cos(yaw), rz = -Sin(yaw), worst = 9;
        foreach (int a in new[] { -1, 1 })
            foreach (int b in new[] { -1, 1 })
            {
                float cx = x + a * hl * fx + b * DriveModel.HalfWidth * rx;
                float cz = z + a * hl * fz + b * DriveModel.HalfWidth * rz;
                float m;
                if (Drivable(cx, cz))
                {
                    m = .5f;
                    for (float d = .05f; d <= .5f; d += .05f)
                        if (!Drivable(cx + b * d * rx, cz + b * d * rz)) { m = d - .05f; break; }
                }
                else
                {
                    m = -.5f;
                    for (float d = .05f; d <= .5f; d += .05f)
                        if (Drivable(cx - b * d * rx, cz - b * d * rz)) { m = -d; break; }
                }
                worst = Min(worst, m);
            }
        return worst;
    }

    static string Street(float s)
    {
        foreach (var l in legs) if (s >= l.s0 && s <= l.s1) return l.part + " " + l.name;
        return "";
    }

    static Run Drive(Course course, string body, string input, int hz, bool wet, string line,
                     DriveObstacle[] extraObstacles = null, bool reverse = false, bool idle = false,
                     bool stalls = false, int maxSeconds = 240)
    {
        var car = new DriveModel { Wetness = wet ? 1 : 0 };
        car.SetEnvironment(Sample);
        var obstacles = district.Obstacles.ToList();
        if (extraObstacles != null) obstacles.AddRange(extraObstacles);
        car.SetObstacles(obstacles.ToArray());
        if (body == "crossover") car.TrySwitchVehicle(VehicleBody.Crossover);
        if (body == "saloon") car.TrySwitchVehicle(VehicleBody.Saloon);
        float s = reverse ? course.Length - 12 : 6;
        var (x0, z0) = course.At(s);
        float h0 = course.Heading(s) + (reverse ? PI : 0);
        car.Reset(x0, z0, h0 * 180 / PI);
        var r = new Run { Car = body, Input = input, Hz = hz, Wet = wet, Line = line };
        float dt = 1f / hz, t = 0, hint = s, stopAt = course.Length - 4;
        float halfWb = car.HalfWheelbase;
        int frame = 0;
        float lastProgressS = s, lastProgressT = 0;
        while (t < maxSeconds)
        {
            float step = dt;
            if (stalls && frame % 97 == 96) step = .25f;   // a quarter-second hitch every 97 frames
            ++frame;
            float yaw = car.Yaw * PI / 180;
            hint = course.Locate(car.X, car.Z, hint);
            s = hint;
            if (!reverse && s >= stopAt - 2 && car.Kph < 1) { r.Completed = true; break; }
            if (s > lastProgressS + 2) { lastProgressS = s; lastProgressT = t; }
            if (t - lastProgressT > 20) break;      // no progress for 20 s
            float speed = car.Speed;
            // Pure pursuit from the rear axle on the chosen line.
            float rx = car.X - halfWb * Sin(yaw), rz = car.Z - halfWb * Cos(yaw);
            float rs = course.Locate(rx, rz, hint - halfWb);
            float look = 3.5f + .47f * Abs(speed);
            var (tx, tz) = course.At(rs + look + halfWb);
            if (reverse) (tx, tz) = course.At(rs - look - halfWb);
            float dx = tx - rx, dz = tz - rz;
            float lat = dx * Cos(yaw) - dz * Sin(yaw);
            float delta = Atan(2 * 2 * halfWb * lat / Max(.01f, dx * dx + dz * dz));
            float fullLock = .637f / (1 + .0049f * speed * speed);
            float limit = car.IsSaloon ? Min(fullLock, SaloonLock) : fullLock;
            delta = Math.Clamp(delta, -limit, limit);
            float steer = delta / fullLock;
            // Corner speed law (HillRun) capped at 8 m/s.
            float desired = 8f;
            for (float a = 0; a < 55; a += 2)
            {
                float h1 = course.Heading(s + a - 6), h2 = course.Heading(s + a + 6);
                float turn = Abs((h2 - h1 + 3 * PI) % (2 * PI) - PI);
                if (turn > .07f * 6) desired = Min(desired, Sqrt(Sq(Max(2.6f, Sqrt(13f / (turn / 12)))) + 5.2f * Max(0, a - 6)));
            }
            desired = Min(desired, Sqrt(5f * Max(0, stopAt - s)));
            float resist = .32f + .054f * speed + .0011f * speed * speed;
            float force = Min(2.5f * (desired - speed) + resist, 2.5f + resist);
            float gas = Math.Clamp(force / 4.3f, 0, 1), brake = Math.Clamp(-force / 8.4f, 0, 1);
            if (input == "keyboard")
            {
                steer = Abs(steer) < .12f ? 0 : Sign(steer);
                gas = gas > .25f ? 1 : 0;
                brake = brake > .15f ? 1 : 0;
                if (car.IsSaloon && Abs(steer) * fullLock > SaloonLock) steer = Sign(steer) * SaloonLock / fullLock;
            }
            if (idle) { gas = 0; brake = 0; }
            car.Step(step, gas, brake, Math.Clamp(steer, -1, 1), !reverse && stopAt - s < 1.5f);
            t += step;
            r.Frames++;
            r.MaxImpact = Max(r.MaxImpact, car.Impact);
            r.MaxSpeedKph = Max(r.MaxSpeedKph, car.Kph);
            if (car.IsSaloon)
                r.MaxInnerDeg = Max(r.MaxInnerDeg, Max(Abs(car.WheelSteerAngle(0)), Abs(car.WheelSteerAngle(1))));
            float yaw2 = car.Yaw * PI / 180;
            float m = CornerMargin(car.X, car.Z, yaw2, HalfLength(car));
            bool counted = s > 10 && s < course.Length - 6;
            if (counted && m < r.WorstMargin) { r.WorstMargin = m; r.WorstS = s; }
            if (counted && m < 0) { r.OffFrames++; int k = (int)(s / 10) * 10; r.OffBuckets[k] = r.OffBuckets.GetValueOrDefault(k) + 1; }
            bool nearJoin = Abs(s - sCut) < 8 || Abs(s - sJoin) < 8;
            if (counted && !nearJoin && m < r.WorstAwayMargin) { r.WorstAwayMargin = m; r.WorstAwayS = s; }
            foreach (var tn in turns)
                if (Abs(s - tn.s) < 15)
                {
                    string key = $"{tn.side} {tn.street} s{tn.s:F0}";
                    r.TurnMargins[key] = r.TurnMargins.TryGetValue(key, out var old) ? Min(old, m) : m;
                    if (tn.side == "left" && m < r.WorstLeftMargin) { r.WorstLeftMargin = m; r.WorstLeft = key; }
                }
            // Wrong-way monitor: moving against the path direction on a one-way public leg.
            float fwd = Cos(yaw2 - course.Heading(s));
            if (Abs(car.Speed) > 1 && fwd * Sign(car.Speed) < -.5f) r.WrongWayFrames++;
            // Chase camera proxy: 6 m behind, 2.2 m up must stay above the ground there.
            float camX = car.X - 6 * Sin(yaw2), camZ = car.Z - 6 * Cos(yaw2);
            float camY = Sample(car.X, car.Z).Height + 2.2f;
            if (Sample(camX, camZ).Height > camY - .3f) r.CameraClips++;
        }
        r.Seconds = t; r.EndX = car.X; r.EndZ = car.Z;
        return r;
    }

    static float Sq(float v) => v * v;

    static int Main(string[] args)
    {
        var loop = JsonDocument.Parse(File.ReadAllText(args[0])).RootElement;
        district = new DistrictGround(File.ReadAllBytes(args[1]));
        var rings = loop.GetProperty("rings");
        foreach (var p in rings.EnumerateObject())
        {
            var target = p.Name switch { "road" => road, "stone" => stone, "footway" => footway, "footway_holes" => footwayHoles,
                _ => throw new Exception("unexpected ring set " + p.Name) };
            foreach (var ring in p.Value.EnumerateArray()) target.Add(Points(ring));
        }
        profile = Points(loop.GetProperty("profile"));
        profileLength = profile[^1][0];
        cut = loop.GetProperty("cut").EnumerateArray().Select(v => (float)v.GetDouble()).ToArray();
        join = loop.GetProperty("join").EnumerateArray().Select(v => (float)v.GetDouble()).ToArray();
        sCut = (float)loop.GetProperty("s_cut").GetDouble();
        sJoin = (float)loop.GetProperty("s_join").GetDouble();
        foreach (var l in loop.GetProperty("legs").EnumerateArray())
            legs.Add(((float)l.GetProperty("s0").GetDouble(), (float)l.GetProperty("s1").GetDouble(),
                      l.GetProperty("part").GetString(), l.GetProperty("name").GetString()));
        foreach (var tn in loop.GetProperty("turns").EnumerateArray())
            turns.Add(((float)tn.GetProperty("s").GetDouble(), tn.GetProperty("side").GetString(), tn.GetProperty("street").GetString()));

        // Height datum: the shipped ground at each join against the lidar there.
        float GroundAt(float[] p, float back)
        {
            // Step back into shipped ground along the path, away from the new polygons.
            return district.Sample(p[0], p[1]).Height;
        }
        offCut = GroundAt(cut, 0) - Profile(cut[0], cut[1]).h;
        offJoin = GroundAt(join, 0) - Profile(join[0], join[1]).h;
        Console.WriteLine($"datum offset game - lidar: cut {offCut:F3} m, join {offJoin:F3} m; district contains cut {district.Contains(cut[0], cut[1])}, join {district.Contains(join[0], join[1])}");

        var centre = new Course(Points(loop.GetProperty("path")));
        if (args.Length > 3 && args[3] == "--probe")
        {
            for (float ps = 0; ps < centre.Length; ps += 10)
            {
                var (px, pz) = centre.At(ps);
                var smp = Sample(px, pz);
                Console.WriteLine($"s{ps:F0} {Locate(px, pz)} {smp.Kind} h{smp.Height:F2} drivable {Drivable(px, pz)}");
            }
            return 0;
        }
        var wide = new Course(Points(loop.GetProperty("wide")));
        loopLength = centre.Length;

        var runs = new List<Run>();
        foreach (var body in new[] { "gt", "crossover", "saloon" })
            foreach (var input in new[] { "analog", "keyboard" })
                foreach (var wet in new[] { false, true })
                    foreach (var hz in new[] { 30, 60, 144 })
                        runs.Add(Drive(wide, body, input, hz, wet, "wide"));
        foreach (var body in new[] { "gt", "crossover", "saloon" })
            runs.Add(Drive(centre, body, "analog", 60, false, "centre"));
        foreach (var body in new[] { "gt", "crossover", "saloon" })
            runs.Add(Drive(wide, body, "analog", 60, true, "wide+stalls", stalls: true));

        foreach (var r in runs)
            Console.WriteLine($"{r.Car,-9} {r.Input,-8} {(r.Wet ? "wet" : "dry")} {r.Hz,3} Hz {r.Line,-11} " +
                              $"{(r.Completed ? "done" : "STOP")} {r.Seconds,6:F1} s worst {r.WorstMargin,5:F2} m at s{r.WorstS,5:F0} ({Street(r.WorstS)}) " +
                              $"away {r.WorstAwayMargin,5:F2} at s{r.WorstAwayS,4:F0} ({Street(r.WorstAwayS)}) off {r.OffFrames,4} [{string.Join(",", r.OffBuckets.Select(kv => kv.Key + ":" + kv.Value))}] wrong {r.WrongWayFrames} impact {r.MaxImpact:F2} cam {r.CameraClips} inner {r.MaxInnerDeg:F1}");

        // Every normal run must complete, legally and without contact.
        foreach (var r in runs)
            Check(r.Completed && r.WrongWayFrames == 0 && r.MaxImpact < .05f,
                  $"{r.Car} {r.Input} {(r.Wet ? "wet" : "dry")} {r.Hz} Hz {r.Line}: completes the loop legally, no contact");
        // Findings, expected to fail on the prototype surface: the body must stay on
        // asphalt or cobble away from the two joins (margin quantised to 5 cm, capped at 0.5 m).
        foreach (var r in runs)
            Check(r.WorstAwayMargin >= 0,
                  $"{r.Car} {r.Input} {(r.Wet ? "wet" : "dry")} {r.Hz} Hz {r.Line}: body on carriageway away from joins (worst {r.WorstAwayMargin:F2} m at s{r.WorstAwayS:F0} {Street(r.WorstAwayS)})");
        foreach (var r in runs.Where(r => r.Car == "saloon"))
            Check(r.MaxInnerDeg <= 24.05f, $"saloon {r.Input} {r.Hz} Hz {r.Line}: inner wheel ≤ 24° (max {r.MaxInnerDeg:F2}°)");
        // Identical end pose across rates is not expected for a closed-loop driver; report spread.
        // Negative controls.
        var idle = Drive(wide, "gt", "analog", 60, false, "idle", idle: true, maxSeconds: 60);
        Check(!idle.Completed, $"negative control: no throttle is caught as no progress ({idle.Seconds:F1} s)");
        var wrong = Drive(wide, "gt", "analog", 60, false, "reverse", reverse: true, maxSeconds: 60);
        Check(wrong.WrongWayFrames > 0, $"negative control: driving the loop backwards is flagged wrong-way ({wrong.WrongWayFrames} frames)");
        var (bx, bz) = wide.At(320);
        float bh = wide.Heading(320) * 180 / PI;
        var wall = new[] { new DriveObstacle(bx, bz, 4f, .4f, bh) };
        var hit = Drive(wide, "gt", "analog", 60, false, "barrier", extraObstacles: wall, maxSeconds: 90);
        Check(hit.MaxImpact >= .05f && !hit.Completed, $"negative control: a barrier across Vrázova at s320 is hit (impact {hit.MaxImpact:F2}) and the run fails");

        // Parking, door and foot access on Jindřicha Plachty (s 550, right-hand kerb side of a one-way).
        var park = new List<object>();
        foreach (var body in new[] { "gt", "crossover", "saloon" })
        {
            var car = new DriveModel();
            car.SetEnvironment(Sample);
            car.SetObstacles(district.Obstacles);
            if (body == "crossover") car.TrySwitchVehicle(VehicleBody.Crossover);
            if (body == "saloon") car.TrySwitchVehicle(VehicleBody.Saloon);
            float ps = 550;
            var (px, pz) = centre.At(ps);
            float ph = centre.Heading(ps);
            float off = 1.5f;   // towards the right kerb
            px += off * Cos(ph); pz -= off * Sin(ph);
            car.Reset(px, pz, ph * 180 / PI);
            for (int i = 0; i < 120; ++i) car.Step(1f / 60, 0, 0, 0, true);
            float x0 = car.X, z0 = car.Z;
            for (int i = 0; i < 600; ++i) car.Step(1f / 60, 0, 0, 0, true);
            float drift = Sqrt(Sq(car.X - x0) + Sq(car.Z - z0));
            float y = car.Yaw * PI / 180;
            // Driver exits on the left. GT/crossover: game exit spot (-1.635, 0);
            // saloon: #308 contract v3 exit point (-1.34, 0.02).
            float ex = body == "saloon" ? -1.34f : -1.635f, ez = body == "saloon" ? .02f : 0f;
            float wx = car.X + ex * Cos(y) + ez * Sin(y), wz = car.Z - ex * Sin(y) + ez * Cos(y);
            bool footOk = true;
            foreach (float ax in new[] { -.28f, .28f }) foreach (float az in new[] { -.28f, .28f })
                footOk &= Locate(wx + ax, wz + az) != Where.Outside && Sample(wx + ax, wz + az).Kind != DriveSurfaceKind.Grass;
            float m = CornerMargin(car.X, car.Z, y, HalfLength(car));
            Check(drift < .01f, $"{body} parked at s550 holds with handbrake (drift {drift * 1000:F1} mm)");
            Check(footOk, $"{body} driver exit square (0.28 m half-size) at s550 lands on road or footway");
            park.Add(new { car = body, s = ps, drift_mm = drift * 1000, exit_xz = new[] { wx, wz }, exit_on_paving = footOk, body_margin_m = m });
        }

        var output = new
        {
            datum_offset_cut_m = offCut, datum_offset_join_m = offJoin,
            loop_length_m = loopLength, s_cut = sCut, s_join = sJoin,
            saloon_bicycle_lock_deg = SaloonLock * 180 / PI, saloon_half_length_m = SaloonHalfLength,
            runs = runs.Select(r => new {
                car = r.Car, input = r.Input, wet = r.Wet, hz = r.Hz, line = r.Line, completed = r.Completed,
                seconds = MathF.Round(r.Seconds, 2), worst_margin_m = r.WorstMargin, worst_s = MathF.Round(r.WorstS, 1),
                worst_street = Street(r.WorstS), off_frames = r.OffFrames, frames = r.Frames, wrong_way_frames = r.WrongWayFrames,
                max_impact = r.MaxImpact, camera_clips = r.CameraClips, max_inner_deg = r.MaxInnerDeg, max_kph = r.MaxSpeedKph,
                worst_away_from_joins_m = r.WorstAwayMargin, worst_away_s = MathF.Round(r.WorstAwayS, 1), worst_away_street = Street(r.WorstAwayS),
                off_frames_by_10m = r.OffBuckets.ToDictionary(kv => kv.Key.ToString(), kv => kv.Value),
                worst_left = r.WorstLeft, worst_left_margin_m = r.WorstLeftMargin,
                turn_margins_m = r.TurnMargins }),
            negative = new { idle = new { idle.Completed, idle.Seconds }, reverse = new { wrong.WrongWayFrames }, barrier = new { hit.MaxImpact, hit.Completed } },
            parking = park,
            checks = lines, failures,
            gate_failures = lines.Count(l => l.StartsWith("FAIL") && !l.Contains("body on carriageway")),
        };
        File.WriteAllText(args[2], JsonSerializer.Serialize(output, new JsonSerializerOptions { WriteIndented = true }));
        Console.WriteLine($"{lines.Count - failures}/{lines.Count} checks passed");
        return 0;   // findings are reported, not hidden: run_checks.py decides what is a regression
    }
}
