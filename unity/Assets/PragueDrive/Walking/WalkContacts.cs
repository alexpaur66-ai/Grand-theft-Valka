using System.Collections.Generic;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    public sealed partial class WalkModel
    {
        // A square fixed in world space keeps mouse look independent of contact.
        // Use the same dimensions for the live traffic and pedestrian queries.
        const float Half = .28f, Reach = 1.35f, CellSize = 12;
        readonly Dictionary<(int, int), List<DriveObstacle>> cells = new Dictionary<(int, int), List<DriveObstacle>>();
        readonly DriveObstacle[] moving, residents;
        static int Cell(float x) => (int)Floor(x / CellSize);

        readonly (DriveObstacle area, float height)[] steps = System.Array.Empty<(DriveObstacle, float)>();

        DriveSurface Support(Vector2 point, DriveSurface ground)
        {
            // At distant coordinates, allow a millimetre at each shared seam.
            // If two treads cover the centre, stand on the higher one.
            foreach (var (b, height) in steps)
            {
                if (height <= ground.Height) continue;
                float dx = point.X - b.X, dz = point.Y - b.Z;
                if (Abs(dx*b.C - dz*b.S) <= b.HalfWidth + .001f &&
                    Abs(dx*b.S + dz*b.C) <= b.HalfLength + .001f)
                    ground = new DriveSurface(height, DriveSurfaceKind.Sidewalk);
            }
            return ground;
        }

        void Index(DriveObstacle[] obstacles)
        {
            // Even the longest sweep (a door check) fits in this margin, so
            // only the cell under the start of a segment needs to be visited.
            foreach (var b in obstacles)
            {
                float dx = Reach + Half + Abs(b.C)*b.HalfWidth + Abs(b.S)*b.HalfLength;
                float dz = Reach + Half + Abs(b.S)*b.HalfWidth + Abs(b.C)*b.HalfLength;
                for (int x = Cell(b.X-dx); x <= Cell(b.X+dx); ++x)
                for (int z = Cell(b.Z-dz); z <= Cell(b.Z+dz); ++z)
                {
                    if (!cells.TryGetValue((x,z), out var local))
                        cells.Add((x,z), local = new List<DriveObstacle>());
                    local.Add(b);
                }
            }
        }

        // Clip the swept player footprint against both pairs of box axes.
        // This also catches thin rails between the sill and a clear landing.
        struct Sweep
        {
            public Vector2 Start, Delta, Normal;
            public float Fraction;

            float enter, leave;
            Vector2 face;

            bool Axis(Vector2 offset, Vector2 axis, float extent)
            {
                float d = Vector2.Dot(offset, axis);
                float v = Vector2.Dot(Delta, axis);
                // Roundoff must never turn a grazing pass into an overlap.
                // Grow the entry margin only up to the current clearance so
                // a neighbour can move close without preventing retreat.
                extent += Min(.001f, Max(0, Abs(d)-extent));
                if (Abs(v) < 1e-7f) return Abs(d) < extent;
                float a = (-extent-d) / v, b = (extent-d) / v;
                float near = Min(a,b);
                if (near > enter)
                {
                    enter = near;
                    face = v > 0 ? -axis : axis;
                }
                leave = Min(leave, Max(a,b));
                return leave > Max(0, enter);
            }

            public void Test(in DriveObstacle b)
            {
                if (b.HalfWidth <= 0 || b.HalfLength <= 0) return;
                float radius = b.HalfWidth + b.HalfLength + Half + Reach;
                Vector2 p = Start - new Vector2(b.X, b.Z);
                if (Abs(p.X) > radius || Abs(p.Y) > radius) return;
                enter = float.NegativeInfinity;
                leave = Fraction;
                float c = Abs(b.C), s = Abs(b.S);
                float width = Half*(c+s);
                if (!Axis(p, Vector2.UnitX, Half + c*b.HalfWidth + s*b.HalfLength) ||
                    !Axis(p, Vector2.UnitY, Half + s*b.HalfWidth + c*b.HalfLength) ||
                    !Axis(p, new Vector2(b.C,-b.S), b.HalfWidth + width) ||
                    !Axis(p, new Vector2(b.S, b.C), b.HalfLength + width)) return;
                Fraction = Max(0, enter);
                Normal = face;
            }
        }

        Sweep Trace(Vector2 start, Vector2 delta, bool includeCar) =>
            Trace(start, delta, includeCar ? parked : default);

        Sweep Trace(Vector2 start, Vector2 delta, in DriveObstacle carBox)
        {
            var sweep = new Sweep { Start = start, Delta = delta, Fraction = 1 };
            sweep.Test(in carBox);
            if (cells.TryGetValue((Cell(start.X),Cell(start.Y)), out var local))
                foreach (var b in local) sweep.Test(in b);
            foreach (var b in moving) sweep.Test(in b);
            foreach (var b in residents) sweep.Test(in b);
            return sweep;
        }

        Vector2 Slide(Vector2 point)
        {
            Vector2 move = velocity * Dt + residual;
            for (int i = 0; i < 2; ++i)
            {
                // At the district edge even a sub-millimetre rounding error
                // can push a long slide into a wall. Sweep to the rounded
                // destination and preserve the remainder for the next tick.
                Vector2 next = point + move;
                Vector2 delta = next - point;
                var hit = Trace(point, delta, true);
                if (hit.Fraction >= 1)
                {
                    residual = move - delta;
                    return next;
                }
                residual = default;
                // Stop a millimetre short along the contact normal, including
                // on the last street two kilometres from the world origin.
                float approach = -Vector2.Dot(delta, hit.Normal);
                float t = Max(0, hit.Fraction - .001f / Max(.001f, approach));
                point += delta*t;
                velocity -= hit.Normal * Vector2.Dot(velocity, hit.Normal);
                move = velocity * (Dt*(1-t));
                if (move.LengthSquared() < 1e-10f) break;
                // If rounding a tangent would aim back into the same wall,
                // bias it out by one float step and test it against all walls.
                if (Vector2.Dot((point + move) - point, hit.Normal) < 0)
                    move += hit.Normal * .0003f;
            }
            return point;
        }
    }
}
