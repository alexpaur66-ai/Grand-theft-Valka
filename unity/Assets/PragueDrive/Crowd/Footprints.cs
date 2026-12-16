using System;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    // A broad ambient footprint plus two tighter penumbras, fitted to the
    // local pavement gradient. The shoe penumbra fades as that foot lifts.
    // Shared buffers feed one transparent draw for all nearby residents.
    internal sealed class Footprints
    {
        const int Sides = 14, Vertices = 1+Sides*2, Triangles = Sides*3;
        static readonly Vector2[] Rim = Circle();
        internal readonly Vector3[] Points;
        internal readonly byte[] Opacity;
        internal readonly int[] Indices;
        internal int Count { get; private set; }
        internal int IndexCount => (Count/Vertices) * Triangles*3;

        static Vector2[] Circle()
        {
            var result = new Vector2[Sides];
            for (int i=0; i<Sides; i++)
            {
                float angle = 2*PI*i/Sides;
                result[i] = new Vector2(Sin(angle), Cos(angle));
            }
            return result;
        }

        internal Footprints(int people)
        {
            Points = new Vector3[people*3*Vertices];
            Opacity = new byte[Points.Length];
            Indices = new int[people*3*Triangles*3];
            int offset = 0;
            for (int i=0; i<Points.Length; i+=Vertices)
            for (int n=0; n<Sides; n++)
            {
                int a = i+1+n, b = i+1+(n+1)%Sides;
                Indices[offset++] = i;
                Indices[offset++] = a;
                Indices[offset++] = b;
                Indices[offset++] = a;
                Indices[offset++] = a+Sides;
                Indices[offset++] = b+Sides;
                Indices[offset++] = a;
                Indices[offset++] = b+Sides;
                Indices[offset++] = b;
            }
        }

        internal void Clear() => Count = 0;

        internal void Add(Stride pose, StreetLife street, StreetLife.Resident person)
        {
            if (person.DistanceSquared > 38*38) return;
            Vector3 center = pose.Origin;
            float Gradient(Vector3 axis)
            {
                var at = center + axis*.27f;
                var below = street.Ground.Sample(at.X, at.Z);
                return Math.Clamp((below.Height-center.Y)/.27f, -.21f, .21f);
            }
            var right = Vector3.Transform(Vector3.UnitX, pose.Rotation);
            var forward = Vector3.Transform(Vector3.UnitZ, pose.Rotation);
            right.Y = Gradient(right);
            forward.Y = Gradient(forward);
            right *= pose.Scale.X;
            forward *= pose.Scale.Z;
            center.Y += .009f;
            float fade = Math.Clamp((38-Sqrt(person.DistanceSquared))*.20f, 0, 1);
            Patch(center, right*.46f, forward*.56f, 77*fade);
            for (int i=0; i<2; i++)
            {
                Vector3 ankle = pose.Joints[11+6*i].Point;
                Vector3 contact = center + right*ankle.X + forward*(ankle.Z+.043f);
                Patch(contact, right*.14f, forward*.24f, 134*pose.Contact(i)*fade);
            }
        }

        void Patch(Vector3 center, Vector3 right, Vector3 forward, float alpha)
        {
            Points[Count] = center;
            Opacity[Count++] = (byte)alpha;
            for (int i=0; i<Sides; i++)
            {
                Vector3 radial = Rim[i].X*right + Rim[i].Y*forward;
                Points[Count] = center+radial*.46f;
                Opacity[Count] = (byte)(alpha*.47f);
                Points[Count+Sides] = center+radial;
                Opacity[Count+Sides] = 0;
                Count++;
            }
            Count += Sides;
        }
    }
}
