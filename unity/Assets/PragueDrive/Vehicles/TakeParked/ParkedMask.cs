using System;
using System.Collections.Generic;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>
    /// Fleet/Parked draws all parked cars in shared batches. Each triangle
    /// belongs to the car whose envelope, grown by Margin, holds its plan
    /// centroid. On the shipped pack no centroid lies more than .335 m
    /// past its envelope on either axis, and no centroid falls in two
    /// grown envelopes, so every triangle has exactly one owner
    /// (Checks/TakeParked verifies both).
    /// </summary>
    public static class ParkedMask
    {
        public const float Margin = .45f;
        const float Cell = 10f;

        static long Key(int x, int z) => ((long)x << 32) | unchecked((uint)z);

        /// <summary>Owner slot per triangle (index into cars), or -1.</summary>
        public static int[] Owners(ReadOnlySpan<float> positions, ReadOnlySpan<int> indices, IReadOnlyList<DriveObstacle> cars)
        {
            var cells = new Dictionary<long, List<int>>();
            for (int k = 0; k < cars.Count; k++)
            {
                var b = cars[k];
                float r = Sqrt(b.HalfWidth * b.HalfWidth + b.HalfLength * b.HalfLength) + Margin;
                for (int x = (int)Floor((b.X - r) / Cell); x <= (int)Floor((b.X + r) / Cell); x++)
                for (int z = (int)Floor((b.Z - r) / Cell); z <= (int)Floor((b.Z + r) / Cell); z++)
                {
                    if (!cells.TryGetValue(Key(x, z), out var list)) cells.Add(Key(x, z), list = new List<int>());
                    list.Add(k);
                }
            }
            var owners = new int[indices.Length / 3];
            for (int t = 0; t < owners.Length; t++)
            {
                int a = 3 * indices[3 * t], b = 3 * indices[3 * t + 1], c = 3 * indices[3 * t + 2];
                float x = (positions[a] + positions[b] + positions[c]) / 3;
                float z = (positions[a + 2] + positions[b + 2] + positions[c + 2]) / 3;
                owners[t] = -1;
                if (!cells.TryGetValue(Key((int)Floor(x / Cell), (int)Floor(z / Cell)), out var near)) continue;
                foreach (int k in near)
                {
                    var box = cars[k];
                    float dx = x - box.X, dz = z - box.Z;
                    if (Abs(dx * box.C - dz * box.S) <= box.HalfWidth + Margin &&
                        Abs(dx * box.S + dz * box.C) <= box.HalfLength + Margin)
                    {
                        owners[t] = k;
                        break;
                    }
                }
            }
            return owners;
        }

        /// <summary>Copy the triangles whose owner is not hidden. Returns the index count.</summary>
        public static int Keep(ReadOnlySpan<int> indices, int[] owners, Func<int, bool> hidden, int[] destination)
        {
            int n = 0;
            for (int t = 0; t < owners.Length; t++)
            {
                if (owners[t] >= 0 && hidden(owners[t])) continue;
                destination[n++] = indices[3 * t];
                destination[n++] = indices[3 * t + 1];
                destination[n++] = indices[3 * t + 2];
            }
            return n;
        }
    }
}
