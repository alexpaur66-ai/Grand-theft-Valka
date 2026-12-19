using System;
using static System.MathF;

namespace PragueDrive
{
    // An original two-note city-car horn, rendered once at start-up. The two
    // reeds beat against each other and are softly clipped for the brassy edge.
    internal static class TrafficHorn
    {
        internal const float Short = .45f, Long = 1.2f;
        const float Low = 392, High = 493, Attack = .012f, Release = .06f;

        internal static int Length(int rate, float seconds) => (int)Ceiling(rate*(seconds + Release));

        internal static void Render(float[] data, int rate, float seconds)
        {
            if (data == null) throw new ArgumentNullException(nameof(data));
            if (rate < 8000) throw new ArgumentOutOfRangeException(nameof(rate));
            for (int n = 0; n < data.Length; n++)
            {
                float t = n/(float)rate;
                float envelope = Min(1, t/Attack) * Math.Clamp((seconds + Release - t)/Release, 0, 1);
                // Slight pitch sag as the reed settles keeps it from sounding synthetic.
                float sag = 1 - .006f*Exp(-t*18);
                float a = Sin(2*PI*Low*sag*t), b = Sin(2*PI*High*sag*t);
                float reed = a + .55f*Sin(6*PI*Low*sag*t) + b + .5f*Sin(6*PI*High*sag*t);
                data[n] = .42f*envelope*MathF.Tanh(1.6f*reed);
            }
        }
    }
}
