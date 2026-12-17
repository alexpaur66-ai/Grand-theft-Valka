#if (UNITY_STANDALONE_WIN && !UNITY_EDITOR) || PRAGUE_SMOKE_TEST
using System;
using System.Collections.Generic;

namespace PragueDrive
{
    internal static class PragueSmokeChecks
    {
        internal const string Flag = "--prague-smoke";
        const string ViewsFlag = "--prague-views", CrossFlag = "--prague-crossover";

        // Only the explicit command sequence opts into extra game captures.
        // A bare views switch never starts the smoke player.
        internal static bool ReadOptions(string[] args, int index, out bool views, out bool crossover)
        {
            views = crossover = false;
            if (index < 0 || index >= args.Length - 1 || args[index] != Flag ||
                Array.IndexOf(args, Flag) != index || Array.LastIndexOf(args, Flag) != index)
                return false;
            int at = Array.IndexOf(args, ViewsFlag);
            if (at >= 0 && (at != index + 2 || at != Array.LastIndexOf(args, ViewsFlag))) return false;
            int cross = Array.IndexOf(args, CrossFlag);
            if (cross >= 0 && (cross != index + (at < 0 ? 2 : 3) ||
                               cross != Array.LastIndexOf(args, CrossFlag))) return false;
            views = at >= 0;
            crossover = cross >= 0;
            return true;
        }

        [Serializable]
        internal struct FrameEvidence
        {
            public int samples;
            public int colorBins;
            public int luminanceSpread;
            public float errorPinkFraction;

            public bool HasSceneDetail => colorBins >= 12 && luminanceSpread >= 24;
            public bool HasErrorPink => errorPinkFraction >= .01f;
        }

        [Serializable]
        internal struct DriveEvidence
        {
            public float forwardMetres;
            public float lateralMetres;
            public float speedMetresPerSecond;
            public float simulatedSeconds;

            public bool Passed => simulatedSeconds >= 2.25f && forwardMetres >= 3f &&
                forwardMetres < 25f && Math.Abs(lateralMetres) < 2f && speedMetresPerSecond >= 2f;
        }

        [Serializable]
        internal struct TimingEvidence
        {
            public int frames;
            public float medianMilliseconds;
            public float p95Milliseconds;
            public float worstMilliseconds;
            public int framesOver50Milliseconds;
        }

        internal static FrameEvidence MeasureFrame(ReadOnlySpan<byte> rgb)
        {
            if (rgb.Length == 0 || rgb.Length % 3 != 0)
                throw new ArgumentException("Expected a nonempty RGB sample.", nameof(rgb));

            var luminance = new int[32];
            var occupied = new bool[512];
            int colorBins = 0, pink = 0;
            for (int i = 0; i < rgb.Length; i += 3)
            {
                int r = rgb[i], g = rgb[i + 1], b = rgb[i + 2];
                ++luminance[(54 * r + 183 * g + 19 * b) >> 11];
                int bin = ((r >> 5) << 6) | ((g >> 5) << 3) | (b >> 5);
                if (!occupied[bin])
                {
                    occupied[bin] = true;
                    ++colorBins;
                }
                if (r >= 200 && b >= 200 && g <= 70) ++pink;
            }

            int count = rgb.Length / 3;
            return new FrameEvidence
            {
                samples = count,
                colorBins = colorBins,
                luminanceSpread = 8 * (PercentileBin(luminance, count, .9f) -
                                      PercentileBin(luminance, count, .1f)),
                errorPinkFraction = (float)pink / count
            };
        }

        static int PercentileBin(int[] histogram, int count, float percentile)
        {
            int rank = (int)Math.Ceiling(count * percentile);
            int seen = 0;
            for (int i = 0; i < histogram.Length; i++)
            {
                seen += histogram[i];
                if (seen >= rank) return i;
            }
            return histogram.Length - 1;
        }

        internal static DriveEvidence MeasureDrive(float x, float z, float yawDegrees, float endX,
            float endZ, float speed, float simulatedSeconds)
        {
            float yaw = yawDegrees * (MathF.PI / 180);
            float dx = endX - x, dz = endZ - z;
            float sin = MathF.Sin(yaw), cos = MathF.Cos(yaw);
            return new DriveEvidence
            {
                forwardMetres = dx * sin + dz * cos,
                lateralMetres = dx * cos - dz * sin,
                speedMetresPerSecond = speed,
                simulatedSeconds = simulatedSeconds
            };
        }

        internal static TimingEvidence MeasureTiming(List<float> milliseconds)
        {
            if (milliseconds.Count == 0) return default;
            var sorted = milliseconds.ToArray();
            Array.Sort(sorted);
            int slow = 0;
            foreach (float value in sorted)
                if (value > 50) ++slow;
            return new TimingEvidence
            {
                frames = sorted.Length,
                medianMilliseconds = .5f * (sorted[(sorted.Length - 1) / 2] + sorted[sorted.Length / 2]),
                p95Milliseconds = sorted[(int)Math.Ceiling(.95 * sorted.Length) - 1],
                worstMilliseconds = sorted[sorted.Length - 1],
                framesOver50Milliseconds = slow
            };
        }
    }
}
#endif
