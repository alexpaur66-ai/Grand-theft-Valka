using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using PragueDrive;
using static System.MathF;

// Offline study and checks for TramCabinSound (tasks 161–163).
//   dotnet run -c Release                      study + checks, fails on a stale TrackFeatures.csv
//   dotnet run -c Release -- --write           rewrite TrackFeatures.csv
//   dotnet run -c Release -- --wav out.wav     render a ride preview (not committed)
static class Program
{
    static string Res(string name) => Path.Combine(AppContext.BaseDirectory, name);
    static readonly string TrackCsv = File.ReadAllText(Res("Track.csv"));
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(Res("Ground.bytes")));
    static readonly FreeDriveMap Map = new FreeDriveMap(File.ReadAllText(Res("Route.csv")));
    static readonly TramCabinTrack Track = new TramCabinTrack(TrackCsv);
    static int failures;

    static void Check(bool ok, string message)
    {
        Console.WriteLine((ok ? "PASS " : "FAIL ") + message);
        if (!ok) failures++;
    }

    // ---------- 161 · Study ----------

    // Section ends from Tools/Tram/bake.py `keys`, interior ones only: the
    // first lies before the cut at (55.09, -902.89) and the last is the
    // track's southern end.
    static readonly float[,] BakeKeys = { { -125.81f, -426.03f }, { -201.26f, -42.86f }, { -176.88f, -20.64f },
        { -13.09f, -5.52f }, { 19.17f, -26.2f } };

    static (float[] x, float[] z, int andel) Rows()
    {
        var lines = TrackCsv.Split('\n', StringSplitOptions.RemoveEmptyEntries);
        int n = lines.Length - 1, andel = -1;
        var x = new float[n];
        var z = new float[n];
        for (int i = 0; i < n; ++i)
        {
            var r = lines[i + 1].Trim().Split(',');
            x[i] = float.Parse(r[0]);
            z[i] = float.Parse(r[1]);
            if (r[4] == "1") andel = i;
        }
        return (x, z, andel);
    }

    // Project a point on the polyline, returning the fractional station and distance.
    static (float station, float distance) Project(float[] x, float[] z, float px, float pz)
    {
        float best = float.MaxValue, at = 0;
        for (int i = 0; i + 1 < x.Length; ++i)
        {
            float ax = x[i + 1] - x[i], az = z[i + 1] - z[i];
            float t = Math.Clamp(((px - x[i]) * ax + (pz - z[i]) * az) / (ax * ax + az * az), 0, 1);
            float dx = x[i] + t * ax - px, dz = z[i] + t * az - pz, d = Sqrt(dx * dx + dz * dz);
            if (d < best) { best = d; at = i + t * Sqrt(ax * ax + az * az); }
        }
        return (at, best);
    }

    struct Ride
    {
        public List<float> Station, Speed, Doors;
        public int ArriveAndel; // index of the sample where the Start leg opens its doors at Anděl
    }

    // The real service from a fresh StreetTram, with the GT parked away from
    // the rails, at a fixed 60 Hz. Records the peak speed per metre on the
    // Anděl -> far end leg (north leg in the file name sense: it starts at
    // Anděl) and on the southern start -> Anděl leg, plus the full southern leg.
    static Ride Simulate(out float[] legA, out float[] legB)
    {
        var tram = new StreetTram(TrackCsv);
        var gt = new DriveModel();
        gt.SetEnvironment(Ground.Sample);
        gt.SetMovingObstacles(tram.Boxes);
        gt.Reset(0, 31);
        int n = Track.Length + 2;
        legA = new float[n];
        legB = new float[n];
        var ride = new Ride { Station = new List<float>(), Speed = new List<float>(), Doors = new List<float>(), ArriveAndel = -1 };
        int leg = 0; // 0 Anděl -> far end, 1 southern start -> Anděl
        float prev = tram.Station;
        for (int f = 0; f < 60 * 900; ++f)
        {
            tram.Step(gt, 1f / 60);
            float s = tram.Station;
            if (s < prev - 100) leg = 1;
            int i = (int)Round(s);
            if (i >= 0 && i < n)
            {
                var arr = leg == 0 ? legB : legA;
                arr[i] = Math.Max(arr[i], tram.Speed);
            }
            prev = s;
            if (leg != 1) continue;
            ride.Station.Add(s);
            ride.Speed.Add(tram.Speed);
            ride.Doors.Add(tram.Doors);
            if (ride.ArriveAndel < 0 && tram.Doors > 0) ride.ArriveAndel = ride.Station.Count - 1;
            if (ride.ArriveAndel >= 0 && tram.Speed > 0 && ride.Station.Count > ride.ArriveAndel + 60) break;
        }
        return ride;
    }

    static string Study(out Ride ride)
    {
        var (x, z, andel) = Rows();
        int n = x.Length;
        ride = Simulate(out var legA, out var legB);
        var sb = new StringBuilder();
        sb.Append("kind,station,end,x,z,value,unit,speed_to_andel,speed_from_andel,axle_ms,bogie_ms\n");
        float axleGap = TramCabinSound.Axles[1] - TramCabinSound.Axles[0];
        float bogieGap = TramCabinSound.Axles[2] - TramCabinSound.Axles[1];
        void Row(string kind, float s, float e, float value, string unit)
        {
            int i = Math.Clamp((int)Round(s), 0, n - 1);
            float va = legA[i], vb = legB[i];
            float v = Math.Max(va, vb);
            string ms(float gap) => v > .1f ? (1000 * gap / v).ToString("F0") : "";
            sb.Append($"{kind},{s:F1},{e:F1},{x[i]:F2},{z[i]:F2},{value:F3},{unit},{va:F2},{vb:F2},{ms(axleGap)},{ms(bogieGap)}\n");
        }
        for (int k = 0; k < BakeKeys.GetLength(0); ++k)
        {
            var (s, d) = Project(x, z, BakeKeys[k, 0], BakeKeys[k, 1]);
            Row("way_joint", s, s, d, "m_from_key");
        }
        // Bends: |curvature| above 1/150 m for at least 4 m, by minimum radius.
        for (int i = 0; i < n; ++i)
        {
            if (!(Abs(Track.Turn(i)) > 1f / 150)) continue;
            int j = i, peak = i;
            while (j + 1 < n && Abs(Track.Turn(j + 1)) > 1f / 150) { ++j; if (Abs(Track.Turn(j)) > Abs(Track.Turn(peak))) peak = j; }
            if (j - i >= 3)
                Row(Track.Turn(peak) > 0 ? "bend_right" : "bend_left", peak, j, 1 / Abs(Track.Turn(peak)), "radius_m");
            i = j;
        }
        // Crests and sags: rail top (ground + 0.012 m), 9 m box smoothing,
        // a local extreme over ±25 m that stands 0.10 m clear of both ends.
        var h = new float[n];
        var ok = new bool[n];
        for (int i = 0; i < n; ++i)
        {
            ok[i] = Ground.Contains(x[i], z[i]);
            h[i] = Ground.Sample(x[i], z[i]).Height + .012f;
        }
        var sm = new float[n];
        var smOk = new bool[n];
        for (int i = 0; i < n; ++i)
        {
            float sum = 0; int c = 0; bool all = true;
            for (int j = i - 4; j <= i + 4; ++j)
            {
                if (j < 0 || j >= n) { all = false; continue; }
                all &= ok[j]; sum += h[j]; c++;
            }
            sm[i] = sum / c;
            smOk[i] = all;
        }
        const int w = 25;
        for (int i = w; i < n - w; ++i)
        {
            bool covered = true, isMax = true, isMin = true;
            for (int j = i - w; j <= i + w; ++j)
            {
                covered &= smOk[j];
                if (j == i) continue;
                if (sm[j] > sm[i] || (sm[j] == sm[i] && j < i)) isMax = false;
                if (sm[j] < sm[i] || (sm[j] == sm[i] && j < i)) isMin = false;
            }
            if (!covered) continue;
            float rise = Math.Min(Abs(sm[i] - sm[i - w]), Abs(sm[i] - sm[i + w]));
            if (isMax && rise >= .10f) Row("crest", i, i, rise, "m_above_both_ends_25m");
            if (isMin && rise >= .10f) Row("sag", i, i, rise, "m_below_both_ends_25m");
        }
        int coveredRows = 0;
        for (int i = 0; i < n; ++i) if (ok[i]) coveredRows++;
        sb.Append($"# rows={n} andel_stop={andel} rows_on_ground_model={coveredRows}\n");
        return sb.ToString().Replace("\r", "");
    }

    // ---------- Rendering helpers ----------

    static float[] Render(TramCabinSound s, Func<float, TramCabinInput> at, float seconds, int rate = 48000,
        int block = 512, int channels = 2, float gain = 1, Func<float, bool> paused = null, int fps = 60)
    {
        int total = (int)(seconds * rate);
        var output = new float[total * channels];
        var buffer = new float[block * channels];
        for (int start = 0; start < total; start += block)
        {
            float t = start / (float)rate;
            float game = Floor(t * fps) / fps;
            Array.Clear(buffer, 0, buffer.Length);
            s.Mix(buffer, channels, at(game), gain, paused != null && paused(t));
            Array.Copy(buffer, 0, output, start * channels, Math.Min(buffer.Length, (total - start) * channels));
        }
        return output;
    }

    static double Rms(float[] a, int from = 0, int to = -1)
    {
        if (to < 0) to = a.Length;
        double sum = 0;
        for (int i = from; i < to; ++i) sum += a[i] * a[i];
        return to > from ? Math.Sqrt(sum / (to - from)) : 0;
    }

    static float Peak(float[] a)
    {
        float p = 0;
        foreach (var v in a) p = Math.Max(p, Abs(v));
        return p;
    }

    static float[] Diff(float[] a, float[] b)
    {
        var d = new float[a.Length];
        for (int i = 0; i < a.Length; ++i) d[i] = a[i] - b[i];
        return d;
    }

    // Onsets in seconds: |x| over threshold after at least `gap` seconds below it.
    static List<float> Onsets(float[] a, int channels, int rate, float threshold, float gap = .05f)
    {
        var list = new List<float>();
        int quiet = int.MaxValue / 2, frames = a.Length / channels;
        for (int f = 0; f < frames; ++f)
        {
            float v = 0;
            for (int c = 0; c < channels; ++c) v = Math.Max(v, Abs(a[f * channels + c]));
            if (v > threshold)
            {
                if (quiet > gap * rate) list.Add(f / (float)rate);
                quiet = 0;
            }
            else quiet++;
        }
        return list;
    }

    // Goertzel magnitude of one frequency, mid channel, between two times.
    static double Tone(float[] s, int rate, float hz, float from, float to)
    {
        double w = 2 * Math.PI * hz / rate, c = 2 * Math.Cos(w), a = 0, b = 0;
        int i0 = (int)(from * rate), i1 = (int)(to * rate);
        for (int i = i0; i < i1; ++i)
        {
            double x = .5 * (s[2 * i] + s[2 * i + 1]), y = x + c * a - b;
            b = a;
            a = y;
        }
        return Math.Sqrt(a * a + b * b - c * a * b) / Math.Max(1, i1 - i0);
    }

    static float[] Channel(float[] s, int c) { var m = new float[s.Length / 2]; for (int i = 0; i < m.Length; ++i) m[i] = s[2 * i + c]; return m; }

    // Constant-speed run from a station.
    static Func<float, TramCabinInput> Run(float from, float speed, float turn = 0, int chimes = 0, float doors = 0) =>
        t => new TramCabinInput(speed, from + speed * t, turn, doors, chimes);

    static string Ms(List<float> v) => string.Join(" ", v.ConvertAll(t => (t * 1000).ToString("F0")));

    // ---------- 162–163 · Checks ----------

    static void Checks()
    {
        const int rate = 48000;
        var joints = TramCabinTrack.WayJoints;

        // Stopped vs moving, straight track away from joints.
        var stopped = Render(new TramCabinSound(rate, joints), Run(300, 0), 3);
        var moving = Render(new TramCabinSound(rate, joints), Run(300, 8), 3);
        var fast = Render(new TramCabinSound(rate, joints), Run(300, 11.6f), 3);
        int settle = 2 * rate * 2;
        double rs = Rms(stopped, settle), rm = Rms(moving, settle), rf = Rms(fast, settle);
        Check(rs > 0 && 20 * Math.Log10(rm / rs) > 10,
            $"Moving at 8 m/s is {20 * Math.Log10(rm / rs):F1} dB above the stopped coach ({20 * Math.Log10(rs):F1} dBFS RMS stopped)");
        Check(rf > rm, $"11.6 m/s is {20 * Math.Log10(rf / rm):F1} dB above 8 m/s ({20 * Math.Log10(rf):F1} dBFS RMS)");
        Check(Peak(fast) < .5f, $"Headroom at line speed: peak {20 * Math.Log10(Peak(fast)):F1} dBFS");

        // Wheel strikes at a way joint: four axles, spaced by axle gaps / speed.
        float j0 = joints[0];
        foreach (int fps in new[] { 10, 60, 144 })
        {
            var with = Render(new TramCabinSound(rate, joints), Run(j0 - 8, 6), 3, fps: fps);
            var without = Render(new TramCabinSound(rate), Run(j0 - 8, 6), 3, fps: fps);
            var diff = Diff(with, without);
            // Onsets on the sample-to-sample change, which keeps the short
            // metallic attack and drops the 96 Hz wheel-body ring.
            var edge = new float[diff.Length];
            for (int i = 2; i < diff.Length; ++i) edge[i] = diff[i] - diff[i - 2];
            var strikes = Onsets(edge, 2, rate, .004f);
            bool four = strikes.Count == 4;
            float a = four ? strikes[1] - strikes[0] : 0, b = four ? strikes[2] - strikes[1] : 0, c = four ? strikes[3] - strikes[2] : 0;
            // Each crossing is heard in the game frame that publishes it.
            float tol = 1.5f / fps + .003f;
            Check(four && Abs(a - 1.52f / 6) < tol && Abs(b - 5.18f / 6) < tol && Abs(c - 1.52f / 6) < tol,
                $"{fps} Hz game: way joint at {j0} m gives {strikes.Count} axle strikes at {Ms(strikes)} ms (gaps expected 253, 863, 253 ms)");
        }

        // Teleport across a joint: no strike.
        {
            Func<float, TramCabinInput> jump = t => new TramCabinInput(4, t < 1 ? j0 - 30 : j0 + 20 + 4 * (t - 1), 0, 0, 0);
            var d = Diff(Render(new TramCabinSound(rate, joints), jump, 2), Render(new TramCabinSound(rate), jump, 2));
            Check(Peak(d) == 0, "A 50 m station jump across a way joint adopts quietly, no strike");
        }

        // Request once.
        {
            var req = new TramStopRequest();
            bool first = req.Press(0), second = req.Press(0), third = req.Press(0);
            int chimes = req.Chimes;
            req.Update(1);
            bool openDoors = req.Press(1);
            bool next = req.Press(0);
            Check(first && !second && !third && chimes == 1 && !openDoors && next && req.Chimes == 2,
                "Stop request: 1 of 3 presses accepted, refused with doors open, re-armed after the stop");
        }
        {
            var with = Render(new TramCabinSound(rate, joints), t => new TramCabinInput(5, 300 + 5 * t, 0, 0, t < .5f ? 0 : 1), 3);
            var without = Render(new TramCabinSound(rate, joints), Run(300, 5), 3);
            var d = Diff(with, without);
            float press = .5f, gap = TramCabinSound.ChimeGap;
            double hiA = Tone(d, rate, TramCabinSound.ChimeHigh, press, press + gap), loA = Tone(d, rate, TramCabinSound.ChimeLow, press + .02f, press + gap);
            double loB = Tone(d, rate, TramCabinSound.ChimeLow, press + gap + .01f, press + gap + .25f);
            double before = Rms(d, 0, (int)(press * rate) * 2);
            double tail = Rms(d, (int)(2.6f * rate) * 2);
            Check(before == 0 && hiA > 20 * loA && loB > 20 * loA && tail < .01 * Peak(d),
                $"One press gives one two-tone chime: high tone first, low tone {gap * 1000:F0} ms later ({20 * Math.Log10(loB / loA):F0} dB step), tail {20 * Math.Log10(tail / Peak(d)):F0} dB under the peak");
            Check(Peak(d) < .2f && Peak(d) > .03f, $"Chime peak {20 * Math.Log10(Peak(d)):F1} dBFS");
        }

        // Pause and reset.
        {
            var s = new TramCabinSound(rate, joints);
            Func<float, TramCabinInput> ride = t => new TramCabinInput(8, 300 + 8 * t, 1f / 30, 0, t < .2f ? 0 : 1);
            var outp = Render(s, ride, 2.4f, paused: t => t >= .5f && t < 1.5f);
            double during = Rms(outp, (int)(.52f * rate) * 2, (int)(1.48f * rate) * 2);
            Check(during == 0, "Paused: nothing is mixed, the chime in flight is cut");
            // Same ride with the press already adopted before the start: no
            // chime at all. The chime uses no noise, so after the pause the
            // two must match sample for sample if nothing replays.
            var control = Render(new TramCabinSound(rate, joints), t => new TramCabinInput(8, 300 + 8 * t, 1f / 30, 0, 1), 2.4f,
                paused: t => t >= .5f && t < 1.5f);
            var resumeOk = true;
            var replay = Render(new TramCabinSound(rate, joints), ride, 2.4f, paused: t => t >= .5f && t < 1.5f);
            for (int i = (int)(1.5f * rate) * 2; i < replay.Length; ++i) if (replay[i] != control[i]) resumeOk = false;
            var on = new List<float>();
            if (!resumeOk) on.Add(1.5f);
            s.Reset();
            var buf = new float[1024];
            s.Mix(buf, 2, ride(3), 1, false);
            Check(Peak(buf) == 0 && on.Count == 0, "Reset and resume adopt quietly; the chime pressed before the pause does not replay");
            var muted = new float[1024];
            var m = new TramCabinSound(rate, joints);
            m.Mix(muted, 2, ride(1), 1, false);
            m.Mix(muted, 2, ride(1.01f), float.NaN, false);
            m.Mix(muted, 2, ride(1.02f), 0, false);
            Check(Peak(muted) == 0, "NaN and zero gain mute");
        }

        // Bend.
        {
            var straight = Render(new TramCabinSound(rate), Run(300, 5), 2);
            var bend = Render(new TramCabinSound(rate), Run(300, 5, 1f / 30), 2);
            var still = Render(new TramCabinSound(rate), Run(300, 0, 1f / 30), 2);
            var still0 = Render(new TramCabinSound(rate), Run(300, 0), 2);
            var d = Diff(bend, straight);
            double outer = Rms(Channel(d, 0)), inner = Rms(Channel(d, 1)), all = Rms(d, rate * 2);
            Check(all > 2e-3 && Peak(Diff(still, still0)) == 0 && outer > inner,
                $"30 m right-hand bend at 5 m/s adds {20 * Math.Log10(all):F1} dBFS RMS, outer (left) side {20 * Math.Log10(outer / inner):F1} dB louder; none at a stand");
        }

        // Output rates, mono and extra channels.
        {
            // 8 s each, the last 6 s measured: the low body modes need a long window.
            double reference = Rms(Render(new TramCabinSound(48000, joints), Run(300, 8), 8, 48000), 2 * 48000 * 2);
            foreach (int r in new[] { 22050, 44100, 96000 })
            {
                double level = Rms(Render(new TramCabinSound(r, joints), Run(300, 8), 8, r), 2 * r * 2);
                double db = 20 * Math.Log10(level / reference);
                Check(Math.Abs(db) < 1.5, $"{r} Hz output within {db:F2} dB of 48 kHz");
            }
            var st = Render(new TramCabinSound(rate, joints), Run(j0 - 6, 6), 2);
            var mo = Render(new TramCabinSound(rate, joints), Run(j0 - 6, 6), 2, channels: 1);
            float err = 0;
            for (int i = 0; i < mo.Length; ++i) err = Math.Max(err, Abs(mo[i] - .5f * (st[2 * i] + st[2 * i + 1])));
            Check(err < 1e-6f, "Mono output is the average of left and right");
            var extra = new float[512 * 4];
            for (int i = 0; i < extra.Length; ++i) extra[i] = i % 4 >= 2 ? .25f : 0;
            var s4 = new TramCabinSound(rate, joints);
            s4.Mix(extra, 4, Run(300, 8)(0), 1, false);
            s4.Mix(extra, 4, Run(300, 8)(.01f), 1, false);
            bool untouched = true;
            for (int i = 0; i < extra.Length; ++i) if (i % 4 >= 2 && extra[i] != .25f) untouched = false;
            Check(untouched, "Channels beyond 2 are untouched");
        }

        // Additive.
        {
            var a = new float[1024];
            var b = new float[1024];
            var sa = new TramCabinSound(rate, joints);
            var sb = new TramCabinSound(rate, joints);
            for (int k = 0; k < 3; ++k)
            {
                Array.Clear(a, 0, a.Length);
                for (int i = 0; i < b.Length; ++i) b[i] = .1f;
                sa.Mix(a, 2, Run(300, 8)(k * .01f), 1, false);
                sb.Mix(b, 2, Run(300, 8)(k * .01f), 1, false);
            }
            float err = 0;
            for (int i = 0; i < a.Length; ++i) err = Math.Max(err, Abs(b[i] - .1f - a[i]));
            Check(err < 1e-6f && Peak(a) > 0, "Mix adds into the buffer and never clears it");
        }

        // Allocation after construction.
        {
            var s = new TramCabinSound(rate, joints);
            var buf = new float[1024];
            var req = new TramStopRequest();
            s.Mix(buf, 2, Run(500, 8)(0), 1, false);
            long before = GC.GetAllocatedBytesForCurrentThread();
            for (int k = 0; k < 2000; ++k)
            {
                if (k == 100) req.Press(0);
                req.Update(0);
                float st = 500 + k * .085f;
                s.Mix(buf, 2, new TramCabinInput(8, st, Track.Turn(st), 0, req.Chimes), 1, k % 500 == 7);
            }
            long bytes = GC.GetAllocatedBytesForCurrentThread() - before;
            Check(bytes == 0, $"No allocation over 2000 blocks incl. chime, pauses, joints and track lookups ({bytes} bytes)");
        }

        // Cost.
        {
            var s = new TramCabinSound(rate, joints);
            var buf = new float[1024];
            var watch = System.Diagnostics.Stopwatch.StartNew();
            int blocks = 60 * rate / 512;
            for (int k = 0; k < blocks; ++k) s.Mix(buf, 2, new TramCabinInput(8, 400 + k * .085f, 1f / 30, 0, k / 200), 1, false);
            Console.WriteLine($"INFO 60 s of 48 kHz stereo in {watch.Elapsed.TotalMilliseconds:F0} ms on this machine (not a hardware budget)");
        }
    }

    // ---------- Preview ----------

    static void Wav(string path, Ride ride)
    {
        const int rate = 48000, block = 512;
        var s = new TramCabinSound(rate, TramCabinTrack.WayJoints);
        var req = new TramStopRequest();
        int n = ride.Station.Count;
        float seconds = n / 60f, press = Math.Max(1, ride.ArriveAndel / 60f - 25);
        int total = (int)(seconds * rate);
        var buffer = new float[block * 2];
        using var w = new BinaryWriter(File.Create(path));
        void Text(string t) => w.Write(Encoding.ASCII.GetBytes(t));
        Text("RIFF"); w.Write(36 + total * 4); Text("WAVEfmt "); w.Write(16); w.Write((short)1); w.Write((short)2);
        w.Write(rate); w.Write(rate * 4); w.Write((short)4); w.Write((short)16); Text("data"); w.Write(total * 4);
        float peak = 0;
        bool pressed = false;
        for (int start = 0; start < total; start += block)
        {
            float t = start / (float)rate;
            int f = Math.Min(n - 1, (int)(t * 60));
            if (!pressed && t >= press) pressed = req.Press(ride.Doors[f]);
            req.Update(ride.Doors[f]);
            Array.Clear(buffer, 0, buffer.Length);
            s.Mix(buffer, 2, new TramCabinInput(ride.Speed[f], ride.Station[f], Track.Turn(ride.Station[f]), ride.Doors[f], req.Chimes, 1.2f), 1, false);
            int frames = Math.Min(block, total - start);
            for (int i = 0; i < frames * 2; ++i)
            {
                peak = Math.Max(peak, Abs(buffer[i]));
                w.Write((short)Math.Clamp((int)Round(buffer[i] * 32767), -32768, 32767));
            }
        }
        Console.WriteLine($"Wrote {path}: {seconds:F1} s, stop request at {press:F1} s, Anděl doors at {ride.ArriveAndel / 60f:F1} s, peak {20 * Math.Log10(peak):F1} dBFS");
    }

    static int Main(string[] args)
    {
        CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
        var (x, z, _) = Rows();
        for (int k = 0; k < BakeKeys.GetLength(0); ++k)
        {
            var (s, d) = Project(x, z, BakeKeys[k, 0], BakeKeys[k, 1]);
            Check(d < .6f && Abs(s - TramCabinTrack.WayJoints[k]) < .15f,
                $"Way joint {k}: bake key ({BakeKeys[k, 0]}, {BakeKeys[k, 1]}) at station {s:F2}, {d:F2} m off the track, stored {TramCabinTrack.WayJoints[k]}");
        }
        string study = Study(out var ride);
        string file = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "../../../TrackFeatures.csv"));
        if (Array.IndexOf(args, "--write") >= 0)
        {
            File.WriteAllText(file, study);
            Console.WriteLine("Wrote " + file);
        }
        else Check(File.Exists(file) && File.ReadAllText(file).Replace("\r", "") == study, "TrackFeatures.csv matches the study");
        Check(ride.ArriveAndel > 0, $"StreetTram leg from the southern start opens its doors at Anděl after {ride.ArriveAndel / 60f:F1} s");
        int wav = Array.IndexOf(args, "--wav");
        if (wav >= 0 && wav + 1 < args.Length) { Wav(args[wav + 1], ride); return 0; }
        Checks();
        Console.WriteLine(failures == 0 ? "All tram cabin sound checks passed" : $"{failures} check(s) failed");
        return failures == 0 ? 0 : 1;
    }
}
