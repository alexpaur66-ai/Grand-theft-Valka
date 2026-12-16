using System;
using System.Numerics;
using System.Runtime.InteropServices;
using static System.MathF;

namespace PragueDrive
{
    // One mesh of stationary seeds. The shader advances both the falling
    // drops and the much shorter-lived beads that rebound on hard surfaces.
    sealed class ShowerField
    {
        internal const int Drops = 11264, NearDrops = 3072;
        internal const int Period = 128, Span = 32;
        const int Cell = 4, Side = 8, PerCell = 16;
        internal const int Impacts = Side * Side * PerCell;
        internal const int Quads = Drops + Impacts;

        [StructLayout(LayoutKind.Sequential)]
        internal readonly struct Vertex
        {
            public readonly Vector3 Origin;
            public readonly Vector4 Motion;
            public readonly Vector2 Corner;

            public Vertex(Vector3 origin, Vector4 motion, int x, int y)
            {
                Origin = origin;
                Motion = motion;
                Corner = new Vector2(x, y);
            }
        }

        internal readonly Vertex[] Vertices = new Vertex[Quads * 4];
        readonly Func<float, float, DriveSurface> ground;
        int left, bottom;
        bool ready;

        // A private stream per cell makes returning to a street independent of
        // frame count, camera cuts, teleports and the route taken to get there.
        static float Next(ref uint seed)
        {
            unchecked
            {
                uint bits = seed += 0x9e3779b9u;
                bits = (bits ^ (bits >> 16)) * 0x7feb352du;
                bits = (bits ^ (bits >> 15)) * 0x846ca68bu;
                return ((bits ^ (bits >> 16)) >> 8) * (1f / 16777216);
            }
        }

        internal ShowerField(Func<float, float, DriveSurface> sample)
        {
            ground = sample ?? throw new ArgumentNullException(nameof(sample));
            uint seed = 23417;
            for (int i = 0; i < Drops; ++i)
            {
                var p = new Vector3(Next(ref seed), Next(ref seed), Next(ref seed)) * Span;
                // Whole tile crossings per period keep the motion continuous
                // at the clock wrap. Negative sizes select the denser near tile.
                var velocity = new Vector3(3 + Floor(4 * Next(ref seed)), -28 - Floor(12 * Next(ref seed)),
                    1 + Floor(3 * Next(ref seed))) * (Span / (float)Period);
                float size = .35f + .65f * Next(ref seed);
                Quad(i, p, new Vector4(velocity, i < NearDrops ? -size : size));
            }
        }

        void Quad(int index, Vector3 p, Vector4 motion)
        {
            int v = 4 * index;
            Vertices[v] = new Vertex(p, motion, -1, -1);
            Vertices[v + 1] = new Vertex(p, motion, 1, -1);
            Vertices[v + 2] = new Vertex(p, motion, -1, 1);
            Vertices[v + 3] = new Vertex(p, motion, 1, 1);
        }

        // Ring of 4 m squares. A changed row is already beyond the shader's
        // 12 m splash fade, even when the eye lies on a cell boundary.
        internal bool Centre(float eyeX, float eyeZ)
        {
            int x0 = (int)Floor(eyeX / Cell) - Side / 2;
            int z0 = (int)Floor(eyeZ / Cell) - Side / 2;
            if (ready && x0 == left && z0 == bottom) return false;
            for (int z = z0; z < z0 + Side; ++z)
            for (int x = x0; x < x0 + Side; ++x)
            {
                if (ready && x >= left && x < left + Side && z >= bottom && z < bottom + Side) continue;
                int slot = (z & (Side - 1)) * Side + (x & (Side - 1));
                uint seed = unchecked((uint)x * 0x85ebca6bu + (uint)z * 0xc2b2ae35u);
                for (int i = 0; i < PerCell; ++i)
                {
                    float px = Cell * (x + Next(ref seed)), pz = Cell * (z + Next(ref seed));
                    var surface = ground(px, pz);
                    float phase = Next(ref seed), frequency = (96 + Floor(128 * Next(ref seed))) / Period;
                    float size = .5f + Next(ref seed) * .5f;
                    if (surface.Kind > DriveSurfaceKind.Sidewalk) size = 0;
                    var motion = new Vector4(phase, frequency, Next(ref seed), size);
                    Quad(Drops + slot * PerCell + i, new Vector3(px, surface.Height, pz), motion);
                }
            }
            left = x0;
            bottom = z0;
            ready = true;
            return true;
        }

        internal static float Ramp(float current, bool enabled, float dt)
        {
            current = Level(current);
            if (!(dt > 0) || float.IsInfinity(dt)) return current;
            return Level(current + (enabled ? dt : -dt));
        }

        internal static float Level(float value) => value > 0 ? Min(1, value) : 0;
        internal static float Clock(float seconds) => seconds > 0 && !float.IsInfinity(seconds) ? seconds % Period : 0;
    }
}
