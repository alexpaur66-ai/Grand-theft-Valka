using System;
using System.Globalization;
using System.Text;

namespace PragueDrive
{
    /// <summary>What the HUD can show beside the hill run card.</summary>
    public enum PaceMode
    {
        None,   // No stored best, or the stored pace does not belong to it: show nothing.
        Gates,  // Only the best run's eight split times are known: compare at lines, estimate in between.
        Trace,  // A full progress trace of the best run: compare every 10 m of route.
    }

    /// <summary>
    /// Optional live comparison against the player's own best hill run (tasks 302–304).
    /// Pure C#. Call <see cref="Observe"/> once per frame after the game has fed
    /// HillRun. It reads only HillRun's public state, so the clock, gates, void
    /// rules and score-first best stay exactly HillRun's. The reference is always
    /// the run HillRun keeps as its best: highest score, then shorter time. No
    /// car is drawn; the HUD gets two numbers and two progress fractions.
    /// </summary>
    public sealed class PaceLine
    {
        public const int Version = 1;
        public const float BinMetres = 10f;
        public const int MaxBins = 1024;
        public const int MaxStoredChars = 32768;
        public const float FlashSeconds = 4f;
        public const float SplitSlack = .25f;
        const string Tag = "PaceLine";

        readonly HillRunCourse course;
        readonly int bins;
        readonly string courseKey;
        // Two preallocated buffers: the run being recorded and the reference.
        float[] recording, reference;
        float recordedTo;           // Furthest route station reached in this attempt.
        float lastElapsed;          // Clock at that station.
        int recorded;               // Bins filled so far.
        bool recordingLive;
        int lastSplits;
        HillRunState lastState = HillRunState.Idle;
        float refScore = float.NaN, refTime = float.NaN;

        public PaceLine(HillRunCourse course)
        {
            this.course = course;
            float length = course.Finish - course.Start;
            int whole = (int)MathF.Floor(length / BinMetres);
            bins = whole + 1 + (length - whole * BinMetres > 1e-3f ? 1 : 0);
            if (bins > MaxBins) throw new ArgumentException("Course too long for a pace trace");
            recording = new float[bins];
            reference = new float[bins];
            courseKey = Key(course);
        }

        public int Bins => bins;
        public string CourseKey => courseKey;
        public PaceMode Mode { get; private set; }
        /// <summary>True while a run is live and there is something to compare with.</summary>
        public bool Active { get; private set; }
        /// <summary>Seconds behind (+) or ahead (−) of the best run at the furthest point reached. NaN when inactive.</summary>
        public float LiveDelta { get; private set; } = float.NaN;
        /// <summary>Share of the way from the last line passed to the next one, for the player and for the best run at the same clock.</summary>
        public float YouProgress { get; private set; } = float.NaN;
        public float BestProgress { get; private set; } = float.NaN;
        /// <summary>The one line just crossed, its early (−) / late (+) seconds, and how long to keep showing it.</summary>
        public int FlashGate { get; private set; } = -1;
        public float FlashDelta { get; private set; } = float.NaN;
        public float FlashRemaining { get; private set; }

        float Station(int bin) => bin == bins - 1 ? course.Finish : course.Start + bin * BinMetres;

        /// <summary>Per frame, after HillRun.Update (or Cancel / Invalidate). seconds is the scaled frame time; paused freezes the flash.</summary>
        public void Observe(HillRun run, float seconds, bool paused = false)
        {
            var state = run.State;
            Sync(run);
            if (!paused && seconds > 0 && !float.IsInfinity(seconds) && FlashRemaining > 0)
                FlashRemaining = MathF.Max(0, FlashRemaining - seconds);

            // A new attempt: Running after anything else, or the clock went backwards.
            if (state == HillRunState.Running && (lastState != HillRunState.Running || run.Elapsed < lastElapsed))
                BeginAttempt();

            if (state == HillRunState.Running)
            {
                float station = course.Gates[run.NextGate].Station - run.NextGateDistance;
                Advance(station, run.Elapsed);
                if (run.Splits.Count > lastSplits) Flash(run);
                Compare(run, station);
            }
            else
            {
                if (lastState == HillRunState.Running && state == HillRunState.Finished && recordingLive)
                {
                    // HillRun stops the clock at the interpolated finish moment.
                    Advance(course.Finish, run.Elapsed);
                    if (run.Splits.Count > lastSplits) Flash(run);
                    if (run.NewBest && recorded == bins) Adopt(run);
                }
                // Void, cancel, dismiss or a pin change: the partial trace is never kept.
                recordingLive = false;
                Active = false;
                LiveDelta = YouProgress = BestProgress = float.NaN;
                if (state != HillRunState.Finished) FlashRemaining = 0;
            }
            lastState = state;
            lastSplits = run.Splits.Count;
            if (state != HillRunState.Running) lastElapsed = 0;
        }

        void BeginAttempt()
        {
            recordingLive = true;
            recorded = 1;
            recording[0] = 0;
            recordedTo = course.Start;
            lastElapsed = 0;
            lastSplits = 0;
            FlashRemaining = 0;
            FlashGate = -1;
            FlashDelta = float.NaN;
        }

        // Fill every bin passed since the last frame, interpolating the clock along the route.
        void Advance(float station, float elapsed)
        {
            if (!recordingLive) return;
            if (station > recordedTo)
            {
                while (recorded < bins && Station(recorded) <= station)
                {
                    float at = Station(recorded);
                    float t = (at - recordedTo) / (station - recordedTo);
                    recording[recorded++] = lastElapsed + t * (elapsed - lastElapsed);
                }
                recordedTo = station;
            }
            lastElapsed = elapsed;
        }

        void Flash(HillRun run)
        {
            var split = run.Splits[run.Splits.Count - 1];
            if (float.IsNaN(split.DeltaTime)) return;
            FlashGate = run.Splits.Count;   // Index into Course.Gates.
            FlashDelta = split.DeltaTime;
            FlashRemaining = FlashSeconds;
        }

        void Compare(HillRun run, float station)
        {
            Active = Mode != PaceMode.None;
            if (!Active) { LiveDelta = YouProgress = BestProgress = float.NaN; return; }
            float reached = MathF.Max(recordedTo, station);
            LiveDelta = run.Elapsed - ReferenceTime(run, reached);
            float a = course.Gates[run.NextGate - 1].Station, b = course.Gates[run.NextGate].Station;
            YouProgress = Math.Clamp((reached - a) / (b - a), 0, 1);
            BestProgress = Math.Clamp((ReferenceStation(run, run.Elapsed) - a) / (b - a), 0, 1);
        }

        /// <summary>Clock of the best run when it first reached a route station.</summary>
        public float ReferenceTime(HillRun run, float station)
        {
            station = Math.Clamp(station, course.Start, course.Finish);
            if (Mode == PaceMode.Trace)
            {
                int i = Math.Min(bins - 2, (int)((station - course.Start) / BinMetres));
                float a = Station(i), b = Station(i + 1);
                return reference[i] + (station - a) / (b - a) * (reference[i + 1] - reference[i]);
            }
            if (Mode == PaceMode.Gates)
            {
                var g = course.Gates;
                int k = 1;
                while (k < g.Length - 1 && g[k].Station < station) k++;
                float t0 = k == 1 ? 0 : run.BestTimes[k - 2], t1 = run.BestTimes[k - 1];
                return t0 + (station - g[k - 1].Station) / (g[k].Station - g[k - 1].Station) * (t1 - t0);
            }
            return float.NaN;
        }

        /// <summary>Where the best run was at a given clock.</summary>
        public float ReferenceStation(HillRun run, float elapsed)
        {
            if (Mode == PaceMode.Trace)
            {
                if (elapsed >= reference[bins - 1]) return course.Finish;
                int lo = 0, hi = bins - 1;   // reference[lo] <= elapsed < reference[hi]
                while (hi - lo > 1) { int mid = (lo + hi) >> 1; if (reference[mid] <= elapsed) lo = mid; else hi = mid; }
                float span = reference[hi] - reference[lo];
                float t = span > 0 ? (elapsed - reference[lo]) / span : 1;
                return Station(lo) + t * (Station(hi) - Station(lo));
            }
            if (Mode == PaceMode.Gates)
            {
                var g = course.Gates;
                float t0 = 0;
                for (int k = 1; k < g.Length; ++k)
                {
                    float t1 = run.BestTimes[k - 1];
                    if (elapsed < t1) return g[k - 1].Station + (elapsed - t0) / (t1 - t0) * (g[k].Station - g[k - 1].Station);
                    t0 = t1;
                }
                return course.Finish;
            }
            return float.NaN;
        }

        void Adopt(HillRun run)
        {
            var swap = reference;
            reference = recording;
            recording = swap;
            refScore = run.BestScore;
            refTime = run.BestTime;
            reference[bins - 1] = refTime;   // Exact finish clock.
            Mode = PaceMode.Trace;
        }

        // The reference must describe HillRun's own best. Anything else falls back to the gate times or nothing.
        void Sync(HillRun run)
        {
            if (run.BestTimes == null || run.BestTimes.Length != course.Gates.Length - 1) Mode = PaceMode.None;
            else if (Mode == PaceMode.Trace && Same(refScore, run.BestScore) && Same(refTime, run.BestTime)) return;
            else { Mode = PaceMode.Gates; refScore = refTime = float.NaN; }
        }

        static bool Same(float a, float b) => BitConverter.SingleToInt32Bits(a) == BitConverter.SingleToInt32Bits(b);

        /// <summary>Stored pace for a separate PlayerPrefs key. Empty when there is no trace.</summary>
        public string Export()
        {
            if (Mode != PaceMode.Trace) return "";
            var c = CultureInfo.InvariantCulture;
            var text = new StringBuilder(16 * bins);
            text.Append(Tag).Append(';').Append(Version).Append(';').Append(courseKey).Append(';')
                .Append(BinMetres.ToString("R", c)).Append(';')
                .Append(refScore.ToString("R", c)).Append(';').Append(refTime.ToString("R", c)).Append(';')
                .Append(bins).Append(';');
            for (int i = 0; i < bins; ++i)
            {
                if (i > 0) text.Append(',');
                text.Append(reference[i].ToString("R", c));
            }
            return text.ToString();
        }

        /// <summary>
        /// Restore a stored pace after HillRun.ImportBest. Fails closed: on any problem
        /// nothing changes and the HUD falls back to gate times or nothing.
        /// </summary>
        public bool Import(string stored, HillRun run)
        {
            if (string.IsNullOrEmpty(stored) || stored.Length > MaxStoredChars) return false;
            if (run.BestTimes == null) return false;
            var parts = stored.Split(';');
            var c = CultureInfo.InvariantCulture;
            var style = NumberStyles.Float;
            if (parts.Length != 8 || parts[0] != Tag || parts[1] != Version.ToString(c) || parts[2] != courseKey) return false;
            if (!float.TryParse(parts[3], style, c, out float bin) || bin != BinMetres) return false;
            if (!float.TryParse(parts[4], style, c, out float score) || !float.TryParse(parts[5], style, c, out float time)) return false;
            if (!Same(score, run.BestScore) || !Same(time, run.BestTime)) return false;
            if (!int.TryParse(parts[6], NumberStyles.None, c, out int n) || n != bins) return false;
            var values = parts[7].Split(',');
            if (values.Length != bins) return false;
            var loaded = new float[bins];
            float last = 0;
            for (int i = 0; i < bins; ++i)
            {
                if (!float.TryParse(values[i], style, c, out loaded[i]) || float.IsNaN(loaded[i]) || float.IsInfinity(loaded[i])) return false;
                if (i == 0 ? loaded[i] != 0 : loaded[i] < last) return false;
                last = loaded[i];
            }
            if (!Same(last, time)) return false;
            // Each split must fall within the trace bins around its line, give or take a
            // quarter second: HillRun times a line where the car crosses it, which can be
            // off the route line, while the trace uses route stations.
            var g = course.Gates;
            for (int k = 1; k < g.Length - 1; ++k)
            {
                int i = (int)((g[k].Station - course.Start) / BinMetres);
                float bt = run.BestTimes[k - 1];
                if (bt < loaded[i] - SplitSlack || bt > loaded[Math.Min(bins - 1, i + 1)] + SplitSlack) return false;
            }
            Array.Copy(loaded, reference, bins);
            refScore = score;
            refTime = time;
            Mode = PaceMode.Trace;
            return true;
        }

        /// <summary>FNV-1a over the gate stations and names, so a changed course never reuses an old pace.</summary>
        static string Key(HillRunCourse course)
        {
            uint h = 2166136261;
            void Mix(string s) { foreach (char ch in s) { h ^= ch; h *= 16777619; } h ^= ';'; h *= 16777619; }
            foreach (var gate in course.Gates) { Mix(gate.Name); Mix(gate.Station.ToString("R", CultureInfo.InvariantCulture)); }
            return h.ToString("x8", CultureInfo.InvariantCulture);
        }
    }
}
