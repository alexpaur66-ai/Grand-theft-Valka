using System;
using System.Collections.Generic;
using System.Numerics;
using System.Runtime.InteropServices;

namespace PragueDrive
{
    // Only lamp centres survive fixture decoding. In the shader each position
    // has a fourth component for its weight. Keep Slots in sync with _PragueLamps.
    internal sealed class LampField
    {
        public const int Slots = 8;
        const float Radius = 52;
        readonly List<Vector3> lights = new List<Vector3>();
        readonly Vector4[] selected = new Vector4[Slots];
        readonly float[] distances = new float[Slots + 1];
        internal IReadOnlyList<Vector3> Lights => lights;

        public void Collect(MeshPack.Geometry batch)
        {
            if (batch.Info.mode != "unlit" || !batch.Info.hasColor) return;
            var points = MemoryMarshal.Cast<float, Vector3>(batch.Positions);
            // fixtures.py lamp() emits one compact group of identically
            // tinted vertices per lens. Other colours include traffic signals.
            for (int i = 0; i < points.Length;)
            {
                var c = batch.Colors.Slice(4 * i, 4);
                if (c[0] != 255 || !((c[1] == 237 && c[2] == 199) || (c[1] == 243 && c[2] == 212)))
                {
                    i++;
                    continue;
                }
                int start = i;
                Vector3 sum = Vector3.Zero;
                do { sum += points[i++]; }
                while (i < points.Length && batch.Colors.Slice(4 * i, 4).SequenceEqual(c)
                       && Vector3.DistanceSquared(points[i], points[start]) < 1);
                lights.Add(sum / (i - start));
            }
        }

        // Maintain a ninth distance as the fade boundary. When two lamps
        // exchange the last shader slot, their contributions approach zero.
        public ReadOnlySpan<Vector4> Select(Vector3 camera)
        {
            Array.Fill(distances, Radius * Radius);
            foreach (var lamp in lights)
            {
                float d = Vector3.DistanceSquared(lamp, camera);
                if (d >= distances[Slots]) continue;
                int j = Slots;
                while (j > 0 && d < distances[j - 1])
                {
                    distances[j] = distances[j - 1];
                    if (j < Slots) selected[j] = selected[j - 1];
                    j--;
                }
                distances[j] = d;
                if (j < Slots) selected[j] = new Vector4(lamp, 0);
            }
            for (int i = 0; i < Slots; i++)
            {
                float t = Math.Min(1, (distances[Slots] - distances[i]) / 650);
                selected[i].W = t * t * (3 - 2 * t);
            }
            return selected;
        }
    }
}
