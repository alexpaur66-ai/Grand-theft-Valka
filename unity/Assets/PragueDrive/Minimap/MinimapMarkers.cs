using System;

namespace PragueDrive
{
    /// <summary>
    /// Registry behind <c>Minimap.AddMarker</c>: a fixed number of named points with a colour.
    /// Adding an id that exists moves and recolours it, so a job can call it every frame without growing the list.
    /// No Unity types, so a console check compiles this file.
    /// </summary>
    public sealed class MinimapMarkers
    {
        public const int Capacity = 64;

        public struct Marker
        {
            public string Id;
            public float X, Z;
            public float R, G, B, A;
        }

        readonly Marker[] items = new Marker[Capacity];
        int count;

        public int Count => count;
        public Marker this[int index]
        {
            get
            {
                if ((uint)index >= (uint)count) throw new ArgumentOutOfRangeException(nameof(index));
                return items[index];
            }
        }

        /// <summary>False for an empty id, a non-finite value, or a full registry. Nothing changes then.</summary>
        public bool Add(string id, float x, float z, float r, float g, float b, float a)
        {
            if (string.IsNullOrEmpty(id) || !Finite(x) || !Finite(z) || !Finite(r) || !Finite(g) || !Finite(b) || !Finite(a))
                return false;
            var marker = new Marker { Id = id, X = x, Z = z, R = r, G = g, B = b, A = a };
            int at = IndexOf(id);
            if (at >= 0) { items[at] = marker; return true; }
            if (count == Capacity) return false;
            items[count++] = marker;
            return true;
        }

        public bool Remove(string id)
        {
            int at = IndexOf(id);
            if (at < 0) return false;
            // Keep the order markers were added in.
            for (int i = at + 1; i < count; i++) items[i - 1] = items[i];
            items[--count] = default;
            return true;
        }

        public void Clear()
        {
            Array.Clear(items, 0, count);
            count = 0;
        }

        public bool Contains(string id) => IndexOf(id) >= 0;

        int IndexOf(string id)
        {
            if (id == null) return -1;
            for (int i = 0; i < count; i++)
                if (string.Equals(items[i].Id, id, StringComparison.Ordinal)) return i;
            return -1;
        }

        static bool Finite(float v) => !float.IsNaN(v) && !float.IsInfinity(v);
    }
}
