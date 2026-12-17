using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Text;
using PragueDrive;
using static System.MathF;

// Offline checks for the SurfaceTravel rolling layer, through the real
// DriveSynth mixer of an installed scratch copy:
//   dotnet run -c Release -p:Root=/tmp/scratch/unity -- [wav-out-dir]
// The layer alone is the difference between two identical synths, one fed
// the per-wheel contact and one without it.
static class Program
{
    static readonly CultureInfo Inv = CultureInfo.InvariantCulture;
    static int failures;
    static readonly StringBuilder json = new StringBuilder();
    static string Base => AppContext.BaseDirectory;

    static void Check(bool ok, string what)
    {
        Console.WriteLine((ok ? "PASS  " : "FAIL  ") + what);
        if (!ok) failures++;
    }

    static void Record(string key, double value) =>
        json.Append(json.Length == 0 ? "" : ",\n").Append("  \"").Append(key).Append("\": ")
            .Append(double.IsFinite(value) ? Math.Round(value, 4).ToString(Inv) : "null");

    static double Db(double ratio) => 20 * Math.Log10(Math.Max(ratio, 1e-12));

    static double Rms(float[] x, int from = 0, int to = -1)
    {
        if (to < 0) to = x.Length;
        double s = 0;
        for (int i = from; i < to; i++) s += x[i] * (double)x[i];
        return Math.Sqrt(s / Math.Max(1, to - from));
    }

    static float Peak(float[] x) { float p = 0; foreach (var v in x) p = Math.Max(p, Abs(v)); return p; }

    // Energy above ~2 kHz: first difference, normalised to the plain RMS.
    static double HighShare(float[] x)
    {
        double d = 0, s = 0;
        for (int i = 2; i < x.Length; i++) { double e = x[i] - x[i - 2]; d += e * e; s += x[i] * (double)x[i]; }
        return s > 0 ? Math.Sqrt(d / s) : 0;
    }

    sealed class Lane { public string Name; public List<(float x, float z)> P = new List<(float, float)>(); }

    static List<Lane> Lanes()
    {
        var lanes = new List<Lane>();
        Lane cur = null;
        foreach (var line in File.ReadAllLines(Path.Combine(Base, "Lanes.csv")))
        {
            if (line.StartsWith("@")) { cur = new Lane { Name = line.Substring(1).Split(',')[0] }; lanes.Add(cur); continue; }
            if (cur == null) continue;
            var f = line.Split(',');
            cur.P.Add((float.Parse(f[0], Inv), float.Parse(f[1], Inv)));
        }
        return lanes;
    }

    static DistrictGround ground;

    static DriveModel NewCar(bool crossover = false)
    {
        var car = new DriveModel();
        car.SetEnvironment(ground.Sample);
        car.SetObstacles(ground.Obstacles);
        if (crossover) car.TrySwitchVehicle();
        return car;
    }

    // Pure pursuit along a lane polyline, with speed held by throttle/brake.
    static void Pilot(DriveModel car, Lane lane, ref int index, float targetKph, out float throttle, out float brake, out float steer, float offset = 0)
    {
        int best = index; float bestD = float.MaxValue;
        for (int i = Math.Max(0, index - 5); i < Math.Min(lane.P.Count, index + 40); i++)
        {
            float dx = lane.P[i].x - car.X, dz = lane.P[i].z - car.Z, d = dx * dx + dz * dz;
            if (d < bestD) { bestD = d; best = i; }
        }
        index = best;
        int look = Math.Min(lane.P.Count - 1, best + 7);
        var pa = lane.P[Math.Max(0, look - 1)]; var pb = lane.P[look];
        float ldx = pb.x - pa.x, ldz = pb.z - pa.z, ll = Max(1e-3f, Sqrt(ldx * ldx + ldz * ldz));
        // Positive offset keeps to the right of the lane line.
        float tx = pb.x + offset * ldz / ll - car.X, tz = pb.z - offset * ldx / ll - car.Z;
        float yaw = car.Yaw * PI / 180, fx = Sin(yaw), fz = Cos(yaw);
        float rx = fz, rz = -fx;
        float lat = tx * rx + tz * rz, dist = Max(1, Sqrt(tx * tx + tz * tz));
        steer = Math.Clamp(steerSign * 3.2f * lat / (dist * dist) * 4, -1, 1);
        float err = targetKph - car.Kph;
        throttle = Math.Clamp(err * .12f, 0, 1);
        brake = Math.Clamp(-err * .08f, 0, 1);
    }

    static float steerSign = 1;

    static void StartOn(DriveModel car, Lane lane, int at)
    {
        var a = lane.P[at]; var b = lane.P[Math.Min(lane.P.Count - 1, at + 3)];
        car.Reset(a.x, a.z, Atan2(b.x - a.x, b.z - a.z) * 180 / PI);
    }

    struct Run
    {
        public float[] Mix, Layer;
        public int Seams;
        public float Metres, MaxOff;
        public double[] KindShare;
    }

    // Drive one lane for `seconds`, rendering the full mix and the layer alone.
    static Run DriveLane(Lane lane, int start, float kph, float seconds, int rate, bool cockpit = false, float rain = 0,
                         bool crossover = false, bool reverse = false, Func<float, (float th, float br)> pedals = null,
                         float stopAfter = -1, bool forceCobble = false, RailCrossings rails = null, float offset = 0)
    {
        const int fps = 60;
        var car = NewCar(crossover);
        StartOn(car, lane, start);
        var wheels = rails != null ? new WheelRails(rails) : null;
        wheels?.Step(car, 0, false);
        var synth = new DriveSynth(rate, false);
        var plain = new DriveSynth(rate, false);
        int frames = (int)(seconds * fps), per = rate / fps;
        var block = new float[2 * per]; var other = new float[2 * per];
        var run = new Run { Mix = new float[2 * per * frames], Layer = new float[2 * per * frames], KindShare = new double[5] };
        int index = start;
        float sx = car.X, sz = car.Z;
        var lastKinds = new DriveSurfaceKind[4];
        int samples = 0;
        for (int n = 0; n < frames; n++)
        {
            float t = (float)n / fps;
            Pilot(car, lane, ref index, kph, out float th, out float br, out float st, offset);
            if (pedals != null) (th, br) = pedals(t);
            bool hand = false;
            if (stopAfter >= 0 && t >= stopAfter) { th = 0; br = car.Speed > .3f ? 1 : 0; hand = car.Speed <= .3f; }
            if (reverse)
            {
                // Hold reverse: throttle selects it once stopped.
                car.Step(1f / fps, 0, th, -st, false);
            }
            else car.Step(1f / fps, th, br, st, hand);
            run.MaxOff = Math.Max(run.MaxOff, Sqrt(Sq(lane.P[index].x - car.X) + Sq(lane.P[index].z - car.Z)));
            var frame = DriveFrame.FromCar(car, 1, cockpit, false, false);
            frame.Rain = rain;
            if (wheels != null) frame.Rails = wheels.Step(car, 1f / fps, false);
            if (forceCobble) frame.Travel = SurfaceContact.Uniform(DriveSurfaceKind.Cobble);
            for (int w = 0; w < 4; w++)
            {
                var k = frame.Travel[w];
                run.KindShare[(int)k] += .25;
                if (n > 0 && k != lastKinds[w]) run.Seams++;
                lastKinds[w] = k;
            }
            samples++;
            var without = frame; without.Travel = default;
            synth.Render(block, 2, frame);
            plain.Render(other, 2, without);
            for (int j = 0; j < block.Length; j++)
            {
                run.Mix[n * block.Length + j] = block[j];
                run.Layer[n * block.Length + j] = block[j] - other[j];
            }
        }
        for (int k = 0; k < 5; k++) run.KindShare[k] /= Math.Max(1, samples);
        run.Metres = Sqrt(Sq(car.X - sx) + Sq(car.Z - sz));
        return run;
    }

    static float Sq(float v) => v * v;

    static void Wav(string path, float[] stereo, int rate)
    {
        using var w = new BinaryWriter(File.Create(path));
        int n = stereo.Length;
        w.Write(Encoding.ASCII.GetBytes("RIFF")); w.Write(36 + 2 * n); w.Write(Encoding.ASCII.GetBytes("WAVEfmt "));
        w.Write(16); w.Write((short)1); w.Write((short)2); w.Write(rate); w.Write(rate * 4); w.Write((short)4); w.Write((short)16);
        w.Write(Encoding.ASCII.GetBytes("data")); w.Write(2 * n);
        foreach (var v in stereo) w.Write((short)Math.Clamp((int)Math.Round(v * 32767), -32768, 32767));
    }

    // The layer on its own, on a fixed synthetic contact, for rate and cost tests.
    static float[] Alone(int rate, float speed, DriveSurfaceKind kind, float seconds, float wet = 0, float cabin = 0)
    {
        var t = new SurfaceTravel(rate);
        var c = SurfaceContact.Uniform(kind);
        var rails = default(RailFrame);
        t.Prepare(in c, in rails, speed, wet, false);
        int n = (int)(seconds * rate);
        var o = new float[2 * n];
        for (int i = 0; i < n; i++) { float l = 0, r = 0; t.Mix(1, cabin, 0, ref l, ref r); o[2 * i] = l; o[2 * i + 1] = r; }
        return o;
    }

    static int Main(string[] args)
    {
        string wavDir = args.Length > 0 ? args[0] : null;
        if (wavDir != null) Directory.CreateDirectory(wavDir);
        ground = new DistrictGround(File.ReadAllBytes(Path.Combine(Base, "Ground.bytes")));
        var lanes = Lanes();
        const int rate = 48000;

        // Steering sign: try both on the first lane and keep the one that follows it.
        {
            var lane = lanes.Find(l => l.Name == "Ostrovského");
            float best = float.MaxValue, keep = 1;
            foreach (var s in new[] { 1f, -1f })
            {
                steerSign = s;
                var car = NewCar(); StartOn(car, lane, 0); int idx = 0; float off = 0;
                for (int n = 0; n < 600; n++)
                {
                    Pilot(car, lane, ref idx, 30, out float th, out float br, out float st);
                    car.Step(1f / 60, th, br, st, false);
                    off = Math.Max(off, Sqrt(Sq(lane.P[idx].x - car.X) + Sq(lane.P[idx].z - car.Z)));
                }
                if (off < best) { best = off; keep = s; }
            }
            steerSign = keep;
            Console.WriteLine($"Autopilot steer sign {keep}, worst offset on Ostrovského {best:F2} m");
        }

        // 1. Survey: what the real lanes are made of, under the four wheels.
        Console.WriteLine("Lane surfaces under the wheels (asphalt, cobble, footway, grass, gravel), 30 km/h:");
        var shares = new Dictionary<string, double[]>();
        foreach (var lane in lanes)
        {
            var car = NewCar(); StartOn(car, lane, 0); int idx = 0;
            var share = new double[5]; int n = 0;
            for (int f = 0; f < 60 * 40 && idx < lane.P.Count - 9; f++, n++)
            {
                Pilot(car, lane, ref idx, 30, out float th, out float br, out float st);
                car.Step(1f / 60, th, br, st, false);
                for (int w = 0; w < 4; w++) share[(int)car.WheelSurface(w)] += .25;
            }
            for (int k = 0; k < 5; k++) share[k] /= Math.Max(1, n);
            shares[lane.Name] = share;
            Console.WriteLine($"  {lane.Name,-24} {share[0]:P0} {share[1]:P0} {share[2]:P0} {share[3]:P0} {share[4]:P0}  ({n / 60f:F0} s)");
        }

        // The whole baked ground on a 2 m grid: which materials exist at all.
        {
            var area = new int[5]; int off = 0;
            for (float gx = -700; gx <= 700; gx += 2)
                for (float gz = -1800; gz <= 400; gz += 2)
                {
                    if (!ground.Contains(gx, gz)) { off++; continue; }
                    area[(int)ground.Sample(gx, gz).Kind]++;
                }
            double cx = 0, cz = 0; int cn = 0;
            for (float gx = -700; gx <= 700; gx += 2)
                for (float gz = -1800; gz <= 400; gz += 2)
                    if (ground.Contains(gx, gz) && ground.Sample(gx, gz).Kind == DriveSurfaceKind.Cobble) { cx += gx; cz += gz; cn++; if (cn % 20 == 1) Console.Write($"({gx},{gz}) "); }
            Console.WriteLine();
            Console.WriteLine($"  baked ground, 2 m grid cells: asphalt {area[0] * 4} m², cobble {area[1] * 4}, footway {area[2] * 4}, grass {area[3] * 4}, gravel {area[4] * 4}");
            for (int k = 0; k < 5; k++) Record("ground_m2_" + ((DriveSurfaceKind)k).ToString().ToLowerInvariant(), area[k] * 4);
        }

        // Where the other materials are: sideways from each lane, both sides.
        foreach (var lane in lanes)
        {
            var near = new float[5]; for (int k = 0; k < 5; k++) near[k] = 99;
            var counts = new int[5];
            for (int i = 0; i + 1 < lane.P.Count; i += 2)
            {
                var a = lane.P[i]; var b = lane.P[i + 1];
                float dx = b.x - a.x, dz = b.z - a.z, len = Max(1e-3f, Sqrt(dx * dx + dz * dz));
                float nx = dz / len, nz = -dx / len;
                for (float o = -8; o <= 8; o += .25f)
                {
                    if (!ground.Contains(a.x + nx * o, a.z + nz * o)) continue;
                    var k = (int)ground.Sample(a.x + nx * o, a.z + nz * o).Kind;
                    counts[k]++;
                    near[k] = Math.Min(near[k], Abs(o));
                }
            }
            Console.WriteLine($"  within 8 m of {lane.Name,-24} nearest cobble {near[1]:F2} footway {near[2]:F2} grass {near[3]:F2} gravel {near[4]:F2} m; samples a/c/f/g/g {string.Join("/", counts)}");
        }

        // 2. Real routes, both cars, with clips.
        // Offsets put the right-hand wheels over the real footway (1.2 m) or
        // the verge beyond it (3.0 m); 0 follows the lane line on asphalt.
        var routes = new (string lane, float kph, bool crossover, float offset, string clip)[] {
            ("Ostrovského", 35, true, 0f, "ostrovskeho-asphalt-crossover"),
            ("Na Konvářce", 20, false, 1.2f, "na-konvarce-kerb-gt"),
            ("Dobříšská south", 15, true, 2.8f, "dobrisska-verge-crossover"),
            ("Křížová downhill", 30, false, 0f, "krizova-downhill-gt"),
        };
        foreach (var r in routes)
        {
            var lane = lanes.Find(l => l.Name == r.lane);
            var run = DriveLane(lane, 0, r.kph, 10, rate, cockpit: true, crossover: r.crossover, offset: r.offset);
            double mixRms = Rms(run.Mix), layerRms = Rms(run.Layer);
            Console.WriteLine($"  {r.lane,-18} {(r.crossover ? "crossover" : "GT"),-9} {run.Metres:F0} m, max {run.MaxOff:F1} m off lane, " +
                $"seams {run.Seams}, cobble {run.KindShare[1]:P0} footway {run.KindShare[2]:P0} grass {run.KindShare[3]:P0}; " +
                $"layer {Db(layerRms):F1} dBFS RMS vs mix {Db(mixRms):F1}, mix peak {Db(Peak(run.Mix)):F1} dBFS");
            string key = r.clip.Replace('-', '_');
            Record(key + "_layer_rms_dbfs", Db(layerRms));
            Record(key + "_mix_rms_dbfs", Db(mixRms));
            Record(key + "_mix_peak_dbfs", Db(Peak(run.Mix)));
            Record(key + "_seams", run.Seams);
            Record(key + "_footway_share", run.KindShare[2]);
            Record(key + "_grass_share", run.KindShare[3]);
            Check(Peak(run.Mix) < .95f, $"{r.lane}: no clipping in the full mix");
            if (wavDir != null) Wav(Path.Combine(wavDir, r.clip + ".wav"), run.Mix, rate);
        }

        // 3. Parked silence: drive in on cobbles, stop, then 3 s at rest.
        {
            var lane = lanes.Find(l => l.Name == "Na Konvářce");
            var run = DriveLane(lane, 0, 20, 8, rate, stopAfter: 3, forceCobble: true);
            int restFrom = 6 * rate * 2;
            float restPeak = 0; for (int i = restFrom; i < run.Layer.Length; i++) restPeak = Math.Max(restPeak, Abs(run.Layer[i]));
            Console.WriteLine($"  parked: layer peak over the last 2 s {restPeak:E2}");
            Record("parked_layer_peak", restPeak);
            Check(restPeak == 0, "Parked: the layer adds exactly nothing at rest");
        }

        // 4. Seams: the per-wheel blend moves with distance, not time.
        {
            var t = new SurfaceTravel(rate);
            var rails = default(RailFrame);
            var a = SurfaceContact.Uniform(DriveSurfaceKind.Cobble);
            t.Prepare(in a, in rails, 0, 0, false);
            float l = 0, r = 0;
            for (int i = 0; i < rate; i++) t.Mix(1, 0, 0, ref l, ref r);
            var b = SurfaceContact.Uniform(DriveSurfaceKind.Asphalt);
            t.Prepare(in b, in rails, 0, 0, false);
            int before = t.Events;
            l = r = 0;
            for (int i = 0; i < rate; i++) t.Mix(1, 0, 0, ref l, ref r);
            Check(l == 0 && r == 0 && t.Events == before, "Seam at rest: a material change while stopped is silent");

            // A real kerb pass: count where single wheels change material.
            var lane = lanes.Find(l2 => l2.Name == "Na Konvářce");
            var run = DriveLane(lane, 0, 20, 10, rate, offset: 1.2f);
            Record("kerb_pass_wheel_seams", run.Seams);
            Console.WriteLine($"  Na Konvářce kerb pass at 20 km/h: {run.Seams} single-wheel material changes, each blended over {SurfaceTravel.BlendMetres} m of that wheel's travel");
        }

        // 5. Tram rails: one impact. Radlická crossing from Rails.cs, contact forced to cobbles.
        {
            var track = new RailCrossings(File.ReadAllText(Path.Combine(Base, "Track.csv")));
            const float x = -8.3636f, z = -768.9366f;
            float yaw = Atan2(-.3181f, .9481f);
            var car = NewCar();
            car.Reset(x - 9 * Cos(yaw), z + 9 * Sin(yaw), yaw * 180 / PI + 90);
            var wheels = new WheelRails(track);
            wheels.Step(car, 0, false);
            var t = new SurfaceTravel(rate);
            int per = rate / 60, contacts = 0, overlap = 0;
            var wheelGuard = new double[4];
            for (int n = 0; n < 240; n++)
            {
                float time = n / 60f;
                car.Step(1f / 60, time < 1.65f ? 1 : 0, time > 2.08f && car.Speed > 0 ? 1 : 0, 0, false);
                var rf = wheels.Step(car, 1f / 60, false);
                contacts += track.PulseCount;
                var c = SurfaceContact.Uniform(DriveSurfaceKind.Cobble);
                int ev = t.Events, sup = t.Suppressed;
                t.Prepare(in c, in rf, car.Speed, 0, false);
                float l = 0, r = 0;
                for (int i = 0; i < per; i++) t.Mix(1, 0, 0, ref l, ref r);
                if (track.PulseCount > 0 && t.Events > ev && t.Suppressed == sup) overlap++;
            }
            Console.WriteLine($"  Radlická rails on cobbles: {contacts} rail contacts, {t.Suppressed} joints skipped, {t.Events} joints played, {overlap} frames with a joint and a rail together");
            Record("rail_contacts", contacts);
            Record("rail_joints_skipped", t.Suppressed);
            Check(contacts == 8 && t.Suppressed > 0 && overlap == 0, "Rails: joints under a wheel are skipped while it crosses a rail");
        }

        // 6. Reverse and 7. low speed: the joint rate follows the wheels.
        {
            foreach (var (speed, name) in new[] { (-2f, "reverse 2 m/s"), (1f, "crawl 1 m/s"), (13.9f, "50 km/h") })
            {
                var t = new SurfaceTravel(rate);
                var c = SurfaceContact.Uniform(DriveSurfaceKind.Cobble);
                var rails = default(RailFrame);
                t.Prepare(in c, in rails, speed, 0, false);
                float l = 0, r = 0;
                for (int i = 0; i < rate / 2; i++) t.Mix(1, 0, 0, ref l, ref r); // settle the speed
                int e0 = t.Events;
                for (int i = 0; i < 4 * rate; i++) t.Mix(1, 0, 0, ref l, ref r);
                double perSecond = (t.Events - e0) / 4.0, expect = 4 * Math.Abs(speed) / SurfaceTravel.SettPitch;
                var o = Alone(rate, speed, DriveSurfaceKind.Cobble, 3);
                Console.WriteLine($"  cobbles {name}: {perSecond:F0} joints/s (4 wheels × speed / pitch = {expect:F0}); RMS {Db(Rms(o)):F1} dBFS");
                Record("cobble_" + name.Replace(' ', '_').Replace("/", "") + "_joints_per_s", perSecond);
                Check(Math.Abs(perSecond / expect - 1) < .06, $"Cobbles {name}: joint rate follows travelled distance");
            }
            Check(Alone(rate, .2f, DriveSurfaceKind.Cobble, 2).AsSpan().IndexOfAnyExcept(0f) < 0, "Below 0.25 m/s nothing starts");
        }

        // 8. Wet turn and 9. cabin filtering.
        {
            var lane = lanes.Find(l => l.Name == "Na Konvářce");
            var dry = DriveLane(lane, 0, 30, 6, rate, forceCobble: true);
            var wet = DriveLane(lane, 0, 30, 6, rate, rain: 1, forceCobble: true);
            var cab = DriveLane(lane, 0, 30, 6, rate, cockpit: true, forceCobble: true);
            double hd = HighShare(dry.Layer), hw = HighShare(wet.Layer), hc = HighShare(cab.Layer);
            Console.WriteLine($"  cobbles at 30 km/h, outside: dry {Db(Rms(dry.Layer)):F1}, wet {Db(Rms(wet.Layer)):F1}, cabin {Db(Rms(cab.Layer)):F1} dBFS; " +
                $"high share dry {hd:F3} wet {hw:F3} cabin {hc:F3}; layer vs full mix outside {Db(Rms(dry.Layer) / Rms(dry.Mix)):F1} dB, cabin {Db(Rms(cab.Layer) / Rms(cab.Mix)):F1} dB");
            Record("wet_high_share_ratio", hw / hd);
            Record("cabin_high_share_ratio", hc / hd);
            Record("cabin_level_change_db", Db(Rms(cab.Layer) / Rms(dry.Layer)));
            Record("layer_vs_mix_outside_db", Db(Rms(dry.Layer) / Rms(dry.Mix)));
            Record("layer_vs_mix_cabin_db", Db(Rms(cab.Layer) / Rms(cab.Mix)));
            Check(hw < hd && hc < hd, "Wet and cabin both soften the stone tick");
        }

        // Steep descent: Křížová downhill, coasting with light braking.
        {
            var lane = lanes.Find(l => l.Name == "Křížová downhill");
            var run = DriveLane(lane, 0, 40, 10, rate, pedals: t => (t < 3 ? 1 : 0, t > 5 ? .12f : 0));
            Console.WriteLine($"  Křížová downhill coasting: {run.Metres:F0} m, mix peak {Db(Peak(run.Mix)):F1} dBFS, layer {Db(Rms(run.Layer)):F1} dBFS");
            Check(Peak(run.Mix) < .95f && double.IsFinite(Rms(run.Layer)), "Descent: finite, unclipped");
        }

        // 10. Sample rates: the same 3 s on cobbles at 30 km/h.
        {
            double reference = Rms(Alone(48000, 8.33f, DriveSurfaceKind.Cobble, 3));
            double worst = 0;
            foreach (int sr in new[] { 22050, 44100, 96000 })
            {
                double d = Db(Rms(Alone(sr, 8.33f, DriveSurfaceKind.Cobble, 3)) / reference);
                worst = Math.Max(worst, Math.Abs(d));
                Console.WriteLine($"  {sr} Hz: {d:+0.00;-0.00} dB vs 48 kHz");
            }
            Record("sample_rate_worst_db", worst);
            Check(worst < .75, "Sample rates 22.05-96 kHz within 0.75 dB of 48 kHz");
            float peak = 0;
            foreach (var k in new[] { DriveSurfaceKind.Cobble, DriveSurfaceKind.Sidewalk, DriveSurfaceKind.Grass, DriveSurfaceKind.Asphalt })
                peak = Math.Max(peak, Peak(Alone(48000, 20, k, 3)));
            Record("layer_peak_72kph_dbfs", Db(peak));
            Console.WriteLine($"  layer alone, peak at 72 km/h on any surface {Db(peak):F1} dBFS");
            Check(peak < .25f, "Layer headroom: peak below -12 dBFS before the mixer");
        }

        // 11. Allocation and 12. cost.
        {
            var t = new SurfaceTravel(48000);
            var c = SurfaceContact.Uniform(DriveSurfaceKind.Cobble);
            var rails = default(RailFrame);
            t.Prepare(in c, in rails, 10, .5f, false);
            float l = 0, r = 0;
            for (int i = 0; i < 48000; i++) t.Mix(1, .5f, 0, ref l, ref r);
            var sw = new Stopwatch();
            long before = GC.GetAllocatedBytesForCurrentThread();
            sw.Start();
            for (int i = 0; i < 480000; i++) { if (i % 800 == 0) t.Prepare(in c, in rails, 10, .5f, false); t.Mix(1, .5f, 0, ref l, ref r); }
            sw.Stop();
            long bytes = GC.GetAllocatedBytesForCurrentThread() - before;
            sw.Stop();
            double ns = sw.Elapsed.TotalMilliseconds * 1e6 / 480000;
            var synth = new DriveSynth(48000, false);
            var car = NewCar(); car.Reset();
            var frame = DriveFrame.FromCar(car, 1, false, false, false);
            frame.Speed = 10; frame.Rpm = 2500; frame.Throttle = .5f; frame.Gear = 2;
            frame.Travel = SurfaceContact.Uniform(DriveSurfaceKind.Cobble);
            var buf = new float[2 * 800];
            for (int i = 0; i < 60; i++) synth.Render(buf, 2, frame);
            sw.Restart();
            for (int i = 0; i < 600; i++) synth.Render(buf, 2, frame);
            sw.Stop();
            double synthNs = sw.Elapsed.TotalMilliseconds * 1e6 / (600 * 800);
            Console.WriteLine($"  cost {ns:F0} ns per sample (whole DriveSynth {synthNs:F0} ns, Release, this container); {bytes} B allocated over 10 s");
            Record("layer_ns_per_sample", ns);
            Record("drivesynth_ns_per_sample", synthNs);
            Record("allocated_bytes_10s", bytes);
            Check(bytes == 0, "No allocation in Prepare or Mix");
        }

        // Pause: fades within 5 ms and stays silent, resumes cleanly.
        {
            var t = new SurfaceTravel(48000);
            var c = SurfaceContact.Uniform(DriveSurfaceKind.Cobble);
            var rails = default(RailFrame);
            t.Prepare(in c, in rails, 10, 0, false);
            float l = 0, r = 0;
            for (int i = 0; i < 48000; i++) t.Mix(1, 0, 0, ref l, ref r);
            t.Prepare(in c, in rails, 10, 0, true);
            float tail = 0;
            for (int i = 0; i < 48000; i++) { float a = 0, b = 0; t.Mix(1, 0, 0, ref a, ref b); if (i > 240) tail = Math.Max(tail, Abs(a) + Abs(b)); }
            Check(tail == 0 && t.Idle, "Pause: silent after 5 ms");
        }

        File.WriteAllText(Path.Combine(Base, "results.json"), "{\n" + json + "\n}\n");
        Console.WriteLine(failures == 0 ? "All checks passed" : $"{failures} check(s) failed");
        return failures == 0 ? 0 : 1;
    }
}
