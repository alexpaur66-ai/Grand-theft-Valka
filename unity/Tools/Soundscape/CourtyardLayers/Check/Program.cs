using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Text;
using PragueDrive;
using static PragueDrive.HillCourtsPlaces;

// Offline A/B and contract checks for CourtCrockery against the production
// HillCourtsSound court layer. Usage:
//   dotnet run -c Release --project unity/Tools/Soundscape/CourtyardLayers/Check [-- --wav <dir>] [-- --json <file>]
static class Program
{
    static int failures, passes;
    static readonly CultureInfo Inv = CultureInfo.InvariantCulture;

    static void Check(bool ok, string what)
    {
        if (ok) passes++; else failures++;
        Console.WriteLine((ok ? "PASS " : "FAIL ") + what);
    }

    // The production check's north-court path position (unity/Checks/Sound/HillCourts.cs).
    static HillCourtsListener Reference => HillCourtsListener.At(-78.16f, -366f, 1, 0);
    static HillCourtsListener Near => HillCourtsListener.At(CourtX, CourtZ + 1, 1, 0);

    interface ILayer { void Mix(Span<float> d, in HillCourtsListener e, float g, bool p); long Onset { get; } long Count { get; } }
    sealed class Old : ILayer
    {
        public readonly HillCourtsSound S;
        public Old(int rate, uint seed = 0x6A1D2C3Bu) { S = new HillCourtsSound(rate, seed); }
        public void Mix(Span<float> d, in HillCourtsListener e, float g, bool p) => S.MixInto(d, 2, e, g, p);
        public long Onset => S.LastOnset(1);
        public long Count => S.Fired(1);
    }
    sealed class New : ILayer
    {
        public readonly CourtCrockery S;
        public New(int rate, uint seed = 0x2F6B1A93u) { S = new CourtCrockery(rate, seed); }
        public void Mix(Span<float> d, in HillCourtsListener e, float g, bool p) => S.MixInto(d, 2, e, g, p);
        public long Onset => S.LastOnset;
        public long Count => S.Fired;
    }

    // Render stereo; returns onsets (sample index) of each event.
    static float[] Render(ILayer layer, HillCourtsListener ear, double seconds, int rate, List<long> onsets = null, int block = 64)
    {
        int n = (int)(seconds * rate);
        var buf = new float[n * 2];
        long count = layer.Count;
        for (int at = 0; at < n; at += block)
        {
            int len = Math.Min(block, n - at);
            layer.Mix(buf.AsSpan(at * 2, len * 2), ear, 1, false);
            if (layer.Count != count)
            {
                if (layer.Count - count > 1) throw new Exception("block too long for onset capture");
                count = layer.Count;
                onsets?.Add(layer.Onset);
            }
        }
        return buf;
    }

    static float[] Mono(float[] st) { var m = new float[st.Length / 2]; for (int i = 0; i < m.Length; i++) m[i] = .5f * (st[2 * i] + st[2 * i + 1]); return m; }
    static double Rms(float[] x) { double s = 0; foreach (var v in x) s += (double)v * v; return Math.Sqrt(s / Math.Max(1, x.Length)); }
    static double Peak(float[] x) { double p = 0; foreach (var v in x) p = Math.Max(p, Math.Abs(v)); return p; }
    static double Db(double v) => 20 * Math.Log10(Math.Max(v, 1e-12));

    static readonly float[] Bands = { 125, 250, 500, 1000, 2000, 4000, 8000 };

    struct Bq
    {
        double b0, b2, a1, a2, z1, z2;
        public Bq(double hz, double q, double rate)
        {
            double w = 2 * Math.PI * hz / rate, al = Math.Sin(w) / (2 * q), a0 = 1 + al;
            b0 = al / a0; b2 = -al / a0; a1 = -2 * Math.Cos(w) / a0; a2 = (1 - al) / a0; z1 = z2 = 0;
        }
        public double Next(double x) { double y = b0 * x + z1; z1 = -a1 * y + z2; z2 = b2 * x - a2 * y; return y; }
    }

    // Octave-band energy (one-octave band-pass, Q≈1.41) over [start, start+len).
    static double[] BandEnergy(float[] x, int rate, int start = 0, int len = -1)
    {
        if (len < 0) len = x.Length - start;
        len = Math.Min(len, x.Length - start);
        var e = new double[Bands.Length];
        for (int b = 0; b < Bands.Length; b++)
        {
            var f = new Bq(Bands[b], 1.41, rate);
            double s = 0;
            for (int i = 0; i < len; i++) { double y = f.Next(x[start + i]); s += y * y; }
            e[b] = s;
        }
        return e;
    }

    static double Centroid(double[] e) { double s = 0, w = 0; for (int b = 0; b < e.Length; b++) { s += e[b]; w += e[b] * Bands[b]; } return w / Math.Max(s, 1e-30); }

    static double Corr(double[] a, double[] b)
    {
        double ma = 0, mb = 0; for (int i = 0; i < a.Length; i++) { ma += a[i]; mb += b[i]; }
        ma /= a.Length; mb /= b.Length;
        double sab = 0, saa = 0, sbb = 0;
        for (int i = 0; i < a.Length; i++) { double da = a[i] - ma, db = b[i] - mb; sab += da * db; saa += da * da; sbb += db * db; }
        return sab / Math.Sqrt(Math.Max(saa * sbb, 1e-30));
    }

    sealed class Repetition { public int Events; public double MeanCorr, NearDup; public int Distinct; public double LevelSpreadDb; }

    // Fingerprint = log octave energies in the 150 ms after each event onset.
    static Repetition Repeat(float[] mono, List<long> onsets, int rate)
    {
        var prints = new List<double[]>();
        var levels = new List<double>();
        int win = (int)(.15 * rate);
        foreach (long o in onsets)
        {
            if (o + win > mono.Length) break;
            var e = BandEnergy(mono, rate, (int)o, win);
            double tot = 0; var p = new double[e.Length];
            for (int i = 0; i < e.Length; i++) { p[i] = 10 * Math.Log10(e[i] + 1e-20); tot += e[i]; }
            prints.Add(p); levels.Add(10 * Math.Log10(tot + 1e-20));
        }
        var r = new Repetition { Events = prints.Count };
        int dup = 0; double cs = 0;
        for (int i = 1; i < prints.Count; i++)
        {
            double c = Corr(prints[i - 1], prints[i]);
            cs += c;
            if (c >= .98 && Math.Abs(levels[i] - levels[i - 1]) < 1.5) dup++;
        }
        r.MeanCorr = cs / Math.Max(1, prints.Count - 1);
        r.NearDup = (double)dup / Math.Max(1, prints.Count - 1);
        var reps = new List<int>();
        for (int i = 0; i < prints.Count; i++)
        {
            bool found = false;
            foreach (int j in reps) if (Corr(prints[i], prints[j]) >= .98 && Math.Abs(levels[i] - levels[j]) < 1.5) { found = true; break; }
            if (!found) reps.Add(i);
        }
        r.Distinct = reps.Count;
        levels.Sort();
        if (levels.Count > 4) r.LevelSpreadDb = levels[(int)(.9 * (levels.Count - 1))] - levels[(int)(.1 * (levels.Count - 1))];
        return r;
    }

    static void Wav(string path, float[] st, int rate)
    {
        using var w = new BinaryWriter(File.Create(path));
        int n = st.Length;
        w.Write(Encoding.ASCII.GetBytes("RIFF")); w.Write(36 + n * 2); w.Write(Encoding.ASCII.GetBytes("WAVEfmt "));
        w.Write(16); w.Write((short)1); w.Write((short)2); w.Write(rate); w.Write(rate * 4); w.Write((short)4); w.Write((short)16);
        w.Write(Encoding.ASCII.GetBytes("data")); w.Write(n * 2);
        // +24 dB make-up so the distant court is audible when auditioning.
        foreach (var v in st) w.Write((short)Math.Clamp(v * 16f * 32767, -32767, 32767));
    }

    static int Main(string[] args)
    {
        string wavDir = null, jsonPath = null;
        for (int i = 0; i + 1 < args.Length; i++)
        {
            if (args[i] == "--wav") wavDir = args[i + 1];
            if (args[i] == "--json") jsonPath = args[i + 1];
        }
        const int rate = 48000;
        const double minutes = 10;
        var results = new StringBuilder();
        results.Append("{\n");

        // ---- A/B at the reference path position and 1 m from the source.
        var sw = Stopwatch.StartNew();
        var oldOn = new List<long>(); var newOn = new List<long>();
        var oldRef = Render(new Old(rate), Reference, minutes * 60, rate, oldOn);
        double oldSeconds = sw.Elapsed.TotalSeconds; sw.Restart();
        var crockery = new New(rate);
        var actions = new List<(long at, CourtCrockery.Act a)>();
        var contacts = new List<(long at, float speed)>();
        crockery.S.Trace = (t, a, start, s) => { if (start) actions.Add((t, a)); else contacts.Add((t, s)); };
        var newRef = Render(crockery, Reference, minutes * 60, rate, newOn);
        double newSeconds = sw.Elapsed.TotalSeconds;
        crockery.S.Trace = null;
        var oldNearOn = new List<long>(); var newNearOn = new List<long>();
        var oldNear = Mono(Render(new Old(rate), Near, minutes * 60, rate, oldNearOn));
        var newNear = Mono(Render(new New(rate), Near, minutes * 60, rate, newNearOn));

        var oldM = Mono(oldRef); var newM = Mono(newRef);
        double oldRms = Db(Rms(oldM)), newRms = Db(Rms(newM)), oldPk = Db(Peak(oldRef)), newPk = Db(Peak(newRef));
        double oldNearPk = Db(Peak(oldNear)), newNearPk = Db(Peak(newNear));
        Console.WriteLine($"Level at reference, 10 min: RMS old {oldRms:F2} new {newRms:F2} dBFS; peak old {oldPk:F2} new {newPk:F2} dBFS");
        Console.WriteLine($"Peak at 1 m: old {oldNearPk:F2} new {newNearPk:F2} dBFS");
        Check(Math.Abs(newRms - oldRms) <= 1, "Long-term level within 1 dB of the production court layer");
        Check(newNearPk <= oldNearPk + 1 && newNearPk < -20, "Peak at 1 m no more than 1 dB above production and under -20 dBFS");

        var eo = BandEnergy(oldNear, rate); var en = BandEnergy(newNear, rate);
        double so = 0, sn = 0; foreach (var v in eo) so += v; foreach (var v in en) sn += v;
        var sbOld = new StringBuilder(); var sbNew = new StringBuilder();
        for (int b = 0; b < Bands.Length; b++)
        {
            sbOld.Append((b > 0 ? "," : "") + (10 * Math.Log10(eo[b] / so)).ToString("F1", Inv));
            sbNew.Append((b > 0 ? "," : "") + (10 * Math.Log10(en[b] / sn)).ToString("F1", Inv));
        }
        double cOld = Centroid(eo), cNew = Centroid(en);
        Console.WriteLine($"Octave share at 1 m (dB re total, {string.Join("/", Bands)} Hz): old [{sbOld}] new [{sbNew}]");
        Console.WriteLine($"Band centroid at 1 m: old {cOld:F0} Hz new {cNew:F0} Hz");
        Check(Math.Abs(Math.Log(cNew / cOld, 2)) < 1, "Spectral centroid within one octave of production (same muffled character)");

        var ro = Repeat(oldNear, oldNearOn, rate); var rn = Repeat(newNear, newNearOn, rate);
        Console.WriteLine($"Repetition at 1 m: old {ro.Events} events, consecutive corr {ro.MeanCorr:F3}, near-duplicates {ro.NearDup:P1}, distinct {ro.Distinct}, level spread p10-p90 {ro.LevelSpreadDb:F1} dB");
        Console.WriteLine($"                   new {rn.Events} events, consecutive corr {rn.MeanCorr:F3}, near-duplicates {rn.NearDup:P1}, distinct {rn.Distinct}, level spread p10-p90 {rn.LevelSpreadDb:F1} dB");
        Check(rn.NearDup < ro.NearDup || rn.NearDup < .02, "Fewer near-identical consecutive events than production");
        Check(rn.Distinct >= ro.Distinct, "At least as many distinct event fingerprints as production");
        double perAction = (double)contacts.Count / Math.Max(1, actions.Count);
        Console.WriteLine($"Actions {actions.Count}, contacts {contacts.Count} ({perAction:F2} per action) in 10 min");
        Check(perAction > 2, "Actions are multi-hit (more than two contacts on average)");
        double rt = minutes * 60;
        Console.WriteLine($"CPU: old {oldSeconds / rt * 100:F3} %, new {newSeconds / rt * 100:F3} % of one core (10 min render incl. harness)");
        Check(newSeconds / rt < .02, "New layer renders under 2 % of one core");

        // ---- Physical ordering of contacts inside plate and mug actions.
        bool ordered = true; int checkedActions = 0;
        for (int k = 0; k < actions.Count; k++)
        {
            if (actions[k].a != CourtCrockery.Act.Plate && actions[k].a != CourtCrockery.Act.Mug) continue;
            long end = k + 1 < actions.Count ? actions[k + 1].at : long.MaxValue;
            var cs = contacts.FindAll(c => c.at >= actions[k].at && c.at < end);
            for (int i = 1; i < cs.Count; i++)
            {
                if (!(cs[i].speed < cs[i - 1].speed)) ordered = false;
                if (i >= 2 && !(cs[i].at - cs[i - 1].at <= cs[i - 1].at - cs[i - 2].at + 1)) ordered = false;
            }
            checkedActions++;
        }
        Check(ordered && checkedActions > 20, $"Bounces and rim rocks lose speed and shorten their gaps ({checkedActions} actions)");

        // ---- Cue timing.
        bool cue = true;
        if (newOn.Count == 0 || newOn[0] < (long)(CourtCrockery.SettleSeconds * rate)) cue = false;
        for (int i = 1; i < newOn.Count; i++)
        {
            double g = (newOn[i] - newOn[i - 1]) / (double)rate;
            if (!(g >= .699 && g <= 2.61 || g >= 6.99 && g <= 24.01)) cue = false;
        }
        Check(cue, "First action after the settle time; gaps are 0.7–2.6 s in a phrase or 7–24 s rests");

        // ---- Determinism across block sizes and seeds.
        float[] Blocks(int[] pattern, uint seed = 0x2F6B1A93u)
        {
            var l = new CourtCrockery(rate, seed);
            int n = 60 * rate; var buf = new float[n * 2]; int at = 0, p = 0;
            while (at < n) { int len = Math.Min(pattern[p++ % pattern.Length], n - at); l.MixInto(buf.AsSpan(at * 2, len * 2), 2, Reference, 1, false); at += len; }
            return buf;
        }
        var b64 = Blocks(new[] { 64 });
        bool same = true;
        foreach (var pat in new[] { new[] { 1 }, new[] { 333, 17, 1024 }, new[] { 4096 }, new[] { 800 } })
        {
            var b = Blocks(pat);
            for (int i = 0; i < b.Length; i++) if (b[i] != b64[i]) { same = false; break; }
        }
        Check(same, "Bit-identical output for block sizes 1, 64, 333/17/1024, 800 and 4096");
        var other = Blocks(new[] { 64 }, 12345);
        bool differs = false; for (int i = 0; i < other.Length; i++) if (other[i] != b64[i]) { differs = true; break; }
        Check(differs, "A different seed gives a different performance");
        bool finite = true; foreach (var v in newRef) if (float.IsNaN(v) || float.IsInfinity(v)) finite = false;
        Check(finite, "No NaN or infinity in 10 minutes");

        // ---- Device rates: same actions at the same times, similar level.
        double r48 = 0; List<long> on48 = null;
        foreach (int dev in new[] { 48000, 44100, 96000 })
        {
            var on = new List<long>();
            var m = Mono(Render(new New(dev), Near, 180, dev, on));
            double rms = Db(Rms(m));
            if (dev == 48000) { r48 = rms; on48 = on; continue; }
            bool timing = on.Count == on48.Count;
            for (int i = 0; timing && i < on.Count; i++)
                if (Math.Abs(on[i] / (double)dev - on48[i] / 48000.0) > 2.0 / 44100) timing = false;
            Console.WriteLine($"{dev} Hz: {on.Count} actions, RMS {rms:F2} dBFS (48 kHz {r48:F2})");
            Check(timing && Math.Abs(rms - r48) < 1, $"{dev} Hz: same action times within 2 samples, level within 1 dB of 48 kHz");
        }

        // ---- Occlusion, indoor and stereo through the production listener.
        double Lvl(HillCourtsListener e, int ch = -1)
        {
            var st = Render(new New(rate), e, 120, rate);
            if (ch < 0) return Db(Rms(Mono(st)));
            var c = new float[st.Length / 2]; for (int i = 0; i < c.Length; i++) c[i] = st[2 * i + ch];
            return Db(Rms(c));
        }
        var openEar = HillCourtsListener.At(-80f, -372f, 1, 0);
        var shutEar = HillCourtsListener.At(-80f, -372f, 1, 0, courtOpening: 0);
        var inEar = HillCourtsListener.At(-80f, -372f, 1, 0, indoor: 1);
        double lo = Lvl(openEar), ls = Lvl(shutEar), li = Lvl(inEar);
        var shutCent = Centroid(BandEnergy(Mono(Render(new New(rate), shutEar, 120, rate)), rate));
        var openCent = Centroid(BandEnergy(Mono(Render(new New(rate), openEar, 120, rate)), rate));
        Console.WriteLine($"Blocked opening {ls - lo:F1} dB, centroid {openCent:F0} -> {shutCent:F0} Hz; indoor {li - lo:F1} dB");
        Check(ls < lo - 6 && shutCent < openCent, "A blocked service opening is at least 6 dB quieter and duller");
        Check(li < lo - 10, "Indoors or in a closed cabin at least 10 dB quieter");
        // Source 6 m east of a listener facing north: right = +X.
        var east = HillCourtsListener.At(CourtX - 6, CourtZ, 1, 0);
        double L = Lvl(east, 0), R = Lvl(east, 1);
        Console.WriteLine($"Source on the right: L {L:F1} R {R:F1} dBFS");
        Check(R > L + 6, "A source on the right is at least 6 dB louder on the right");
        {
            var l = new CourtCrockery(rate); var mono = new float[30 * rate];
            var r2 = new CourtCrockery(rate); var st = new float[30 * rate * 2];
            for (int at = 0; at < mono.Length; at += 512) l.MixInto(mono.AsSpan(at, Math.Min(512, mono.Length - at)), 1, east, 1, false);
            for (int at = 0; at < mono.Length; at += 512) r2.MixInto(st.AsSpan(at * 2, Math.Min(512, mono.Length - at) * 2), 2, east, 1, false);
            double err = 0; for (int i = 0; i < mono.Length; i++) err = Math.Max(err, Math.Abs(mono[i] - .5f * (st[2 * i] + st[2 * i + 1])));
            Check(err < 1e-6, "Mono output is the average of left and right");
        }

        // ---- Pause, teleport, out of range.
        {
            var l = new CourtCrockery(rate);
            var buf = new float[1024];
            int guard = 0;
            while (l.Contacts == 0 && guard++ < 100000) { Array.Clear(buf); l.MixInto(buf, 2, Near, 1, false); }
            long clock = l.Clock, wait = l.WaitSamples, fired = l.Fired;
            bool silent = true;
            for (int k = 0; k < 500; k++)
            {
                Array.Clear(buf);
                l.MixInto(buf, 2, Near, 1, true);
                foreach (var v in buf) if (v != 0) silent = false;
            }
            Check(silent && l.Clock == clock && l.WaitSamples == wait && l.Fired == fired,
                  "Paused: exact silence from the first block, clock and phrase schedule frozen");
            Array.Clear(buf);
            l.MixInto(buf, 2, Near, 1, false);
            bool quietResume = true; foreach (var v in buf) if (Math.Abs(v) > 1e-3f) quietResume = false;
            Check(quietResume && l.WaitSamples == wait - 512, "Resume continues the same schedule without a burst from the cut action");
        }
        {
            var l = new CourtCrockery(rate);
            var buf = new float[1024];
            for (int k = 0; k < 60 * rate / 512; k++) l.MixInto(buf, 2, Near, 1, false);
            long fired = l.Fired;
            var jumped = HillCourtsListener.At(CourtX + 21, CourtZ + 1, 1, 0);
            bool quiet = true;
            for (int k = 0; k < (int)(CourtCrockery.SettleSeconds * rate / 512) - 1; k++)
            {
                Array.Clear(buf);
                l.MixInto(buf, 2, jumped, 1, false);
                if (l.Fired != fired) quiet = false;
            }
            Check(quiet, "A teleport over 20 m cuts the layer and waits at least the settle time");
        }
        {
            var l = new CourtCrockery(rate);
            var far = HillCourtsListener.At(CourtX + CourtReach + 1, CourtZ, 1, 0);
            var buf = new float[2048]; Array.Fill(buf, .25f);
            bool untouched = true;
            for (int k = 0; k < 2000; k++) { l.MixInto(buf, 2, far, 1, false); }
            foreach (var v in buf) if (v != .25f) untouched = false;
            Check(untouched && l.Fired == 0 && l.Clock == 0, "Out of range adds exactly nothing and keeps no clock");
            var tooQuiet = new float[2048];
            l.MixInto(tooQuiet, 2, Near, 0, false);
            bool z = true; foreach (var v in tooQuiet) if (v != 0) z = false;
            Check(z, "Ambience gain 0 adds nothing");
        }

        // ---- Zero steady allocation.
        {
            var l = new CourtCrockery(rate);
            var buf = new float[512 * 2];
            for (int k = 0; k < 400; k++) l.MixInto(buf, 2, Near, 1, false);
            long before = GC.GetAllocatedBytesForCurrentThread();
            for (int k = 0; k < 20000; k++) { l.MixInto(buf, 2, Near, 1, (k % 997) == 0); }
            long bytes = GC.GetAllocatedBytesForCurrentThread() - before;
            Console.WriteLine($"Allocated over 20,000 callbacks (~213 s): {bytes} B; contacts {l.Contacts}");
            Check(bytes == 0 && l.Contacts > 100, "Zero bytes allocated per audio callback in steady state, including pause");
        }

        if (wavDir != null)
        {
            Directory.CreateDirectory(wavDir);
            Wav(Path.Combine(wavDir, "court-A-production.wav"), Render(new Old(rate), Near, 90, rate), rate);
            Wav(Path.Combine(wavDir, "court-B-crockery.wav"), Render(new New(rate), Near, 90, rate), rate);
            Console.WriteLine($"Wrote 90 s A/B WAVs at 1 m (+24 dB make-up) to {wavDir}");
        }
        if (jsonPath != null)
        {
            string J(double v) => v.ToString("F3", Inv);
            results.Append($"  \"rate\": {rate},\n  \"minutes\": {minutes},\n");
            results.Append($"  \"reference_rms_dbfs\": {{\"production\": {J(oldRms)}, \"crockery\": {J(newRms)}}},\n");
            results.Append($"  \"reference_peak_dbfs\": {{\"production\": {J(oldPk)}, \"crockery\": {J(newPk)}}},\n");
            results.Append($"  \"near_peak_dbfs\": {{\"production\": {J(oldNearPk)}, \"crockery\": {J(newNearPk)}}},\n");
            results.Append($"  \"octave_bands_hz\": [{string.Join(",", Bands)}],\n");
            results.Append($"  \"near_octave_share_db\": {{\"production\": [{sbOld}], \"crockery\": [{sbNew}]}},\n");
            results.Append($"  \"near_centroid_hz\": {{\"production\": {J(cOld)}, \"crockery\": {J(cNew)}}},\n");
            results.Append($"  \"repetition\": {{\"production\": {{\"events\": {ro.Events}, \"consecutive_corr\": {J(ro.MeanCorr)}, \"near_duplicate_share\": {J(ro.NearDup)}, \"distinct\": {ro.Distinct}, \"level_spread_db\": {J(ro.LevelSpreadDb)}}}, ");
            results.Append($"\"crockery\": {{\"events\": {rn.Events}, \"consecutive_corr\": {J(rn.MeanCorr)}, \"near_duplicate_share\": {J(rn.NearDup)}, \"distinct\": {rn.Distinct}, \"level_spread_db\": {J(rn.LevelSpreadDb)}}}}},\n");
            results.Append($"  \"crockery_actions\": {actions.Count},\n  \"crockery_contacts\": {contacts.Count},\n");
            results.Append($"  \"blocked_opening_db\": {J(ls - lo)},\n  \"indoor_db\": {J(li - lo)},\n  \"right_minus_left_db\": {J(R - L)}\n}}\n");
            File.WriteAllText(jsonPath, results.ToString());
        }
        Console.WriteLine($"{passes} passed, {failures} failed");
        return failures == 0 ? 0 : 1;
    }
}
