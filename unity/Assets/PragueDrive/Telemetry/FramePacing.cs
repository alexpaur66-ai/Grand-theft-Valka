using System;

namespace PragueDrive
{
    /// <summary>Frame-time statistics for one window, in milliseconds. Percentages run 0 to 100.</summary>
    public readonly struct FramePacingStats
    {
        public readonly int Count;
        public readonly float MedianMs, P95Ms, P99Ms, WorstMs, PercentOver33Ms;

        public FramePacingStats(int count, float median, float p95, float p99, float worst, float percentOver)
        {
            Count = count; MedianMs = median; P95Ms = p95; P99Ms = p99; WorstMs = worst; PercentOver33Ms = percentOver;
        }
    }

    /// <summary>
    /// Bounded rolling frame-time statistics for a local display. Keeps only the newest
    /// <see cref="Capacity"/> frame durations in memory. It never writes to disk, records
    /// identifiers, uses the network or reads machine details. Allocates only in the constructor.
    /// </summary>
    public sealed class FramePacing
    {
        /// <summary>Frames slower than this count towards the over-budget percentage (about 30 fps).</summary>
        public const float SlowFrameMs = 33.33f;
        /// <summary>Longest duration accepted. Anything above is treated as an invalid sample.</summary>
        public const float MaxValidMs = 10000f;
        public const int DefaultCapacity = 600;

        readonly float[] ring, scratch;
        int head, count;

        public FramePacing(int capacity = DefaultCapacity)
        {
            if (capacity < 1) throw new ArgumentOutOfRangeException(nameof(capacity));
            ring = new float[capacity];
            scratch = new float[capacity];
        }

        public int Capacity => ring.Length;
        /// <summary>Samples currently in the window.</summary>
        public int Count => count;
        /// <summary>Samples accepted since construction or <see cref="Reset"/>, including those that rolled out.</summary>
        public long TotalAccepted { get; private set; }
        /// <summary>Samples refused since construction or <see cref="Reset"/>.</summary>
        public long TotalRejected { get; private set; }

        /// <summary>Records one frame. Paused, non-finite, non-positive or over-long samples are excluded. Returns whether it was kept.</summary>
        public bool Add(float frameMs, bool paused = false)
        {
            if (paused || !(frameMs > 0f) || frameMs > MaxValidMs) { ++TotalRejected; return false; }
            ring[head] = frameMs;
            if (++head == ring.Length) head = 0;
            if (count < ring.Length) ++count;
            ++TotalAccepted;
            return true;
        }

        /// <summary>Seconds variant for callers holding an unscaled delta time.</summary>
        public bool AddSeconds(float seconds, bool paused = false) => Add(seconds * 1000f, paused);

        /// <summary>Clears the window and counters, for example after a scene load or teleport.</summary>
        public void Reset()
        {
            Array.Clear(ring, 0, ring.Length);
            head = 0; count = 0; TotalAccepted = 0; TotalRejected = 0;
        }

        /// <summary>Statistics for the current window. All zero when it is empty. Percentiles use nearest rank.</summary>
        public FramePacingStats Snapshot()
        {
            int n = count;
            if (n == 0) return default;
            int start = n < ring.Length ? 0 : head;
            int slow = 0;
            for (int i = 0; i < n; ++i)
            {
                float v = ring[(start + i) % ring.Length];
                scratch[i] = v;
                if (v > SlowFrameMs) ++slow;
            }
            Array.Sort(scratch, 0, n);
            float median = (n & 1) == 1 ? scratch[n / 2] : (scratch[n / 2 - 1] + scratch[n / 2]) * .5f;
            return new FramePacingStats(n, median, Rank(n, 95), Rank(n, 99), scratch[n - 1], 100f * slow / n);
        }

        float Rank(int n, int percent)
        {
            int rank = (n * percent + 99) / 100; // ceil(n * p / 100), 1-based
            return scratch[Math.Max(1, Math.Min(n, rank)) - 1];
        }
    }
}
