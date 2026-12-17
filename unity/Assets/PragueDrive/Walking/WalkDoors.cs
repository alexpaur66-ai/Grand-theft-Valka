using System;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    public sealed partial class WalkModel
    {
        const int DoorIntervals = 30; // Two degrees per interval over the 60 degree swing.
        const float DoorHingeX = .870f, DoorHingeZ = .881f;
        // A vertex within 1.48 m of the hinge moves less than 26 mm in one degree.
        // The extra margin covers fit rounding and the small left/right mesh differences.
        const float DoorSweepPad = .032f;

        // Hinge-relative convex outline: X points outwards and Z forwards.
        // Intersect the outer, rear and front supports at the five angles in
        // Tools/Car/DOORS.md, using bake.py's 0.30 m limit on inboard vertices.
        // The outboard shoulder contains the mirror. Both sides use this outline.
        static readonly Vector2[] DoorOutline =
        {
            new(-.300f, -1.255f), new(-.198f, -1.437f), new(-.130f, -1.454f),
            new(.003f, -1.454f), new(.170f, -.830f), new(.170f, -.217f),
            new(.155f, -.190f), new(.060f, -.093f), new(-.080f, -.016f), new(-.300f, -.016f)
        };

        // Both front doors, including their panes and mirror repeaters.
        // Bounds measured relative to the hinges in Tools/PlayerCar/exterior.py.
        static readonly Vector2[] CrossOutline =
        {
            new(-.20f, -1.08f), new(.04f, -1.08f), new(.04f, .055f), new(-.20f, .055f)
        };

        /// <summary>
        /// An eligible door beside the parked car. The opening is the safe fraction
        /// of the 60 degree sweep from closed. Along is metres forward of the car centre.
        /// A zero opening does not prevent the instantaneous seat transition.
        /// Requery for the current snapshot of the walker, scenery and live actors.
        /// </summary>
        public bool TryGetGtDoor(out bool right, out float safeOpening, out float along)
        {
            right = false;
            safeOpening = along = 0;
            if (!CanEnterFrom(out float offset)) return false;

            right = offset > 0;
            along = Vector2.Dot(point - Center, new Vector2(parked.S, parked.C));
            safeOpening = GtClearance(right);
            return true;
        }

        // Even when a person walks out of reach, the closing arc still has
        // to clear the moving traffic, residents and the walker on this side.
        internal float GtClearance(bool right)
        {
            if (!Active) return 0;
            float safeOpening = 0;
            var outward = right ? Right : -Right;
            var forward = new Vector2(parked.S, parked.C);
            var profile = car.IsCrossover ? CrossOutline : DoorOutline;
            var hinge = car.IsCrossover
                ? Center + outward * DriveModel.CrossHingeX + forward * DriveModel.CrossHingeZ
                : Center + outward * DoorHingeX + forward * DoorHingeZ;
            var body = Body;
            DoorPadding pad = DoorLeanPad(forward);
            // The profile fits within .8 m of its centre, and the walk index
            // supplies at least Reach + Half around a query. Beyond that, stay shut.
            if (!(pad.Maximum <= Reach + Half - .8f)) return 0;

            Span<Vector2> outline = stackalloc Vector2[profile.Length];
            for (int step = 0; step < DoorIntervals; ++step)
            {
                float angle = (2 * step + 1) * (PI / 180);
                float s = Sin(angle), c = Cos(angle);
                var axisX = outward * c + forward * s;
                var axisZ = forward * c - outward * s;
                for (int i = 0; i < profile.Length; ++i)
                    outline[i] = axisX * profile[i].X + axisZ * profile[i].Y;

                var centre = hinge - axisZ * (car.IsCrossover ? .51f : .735f);
                if (DoorOverlap(outline, hinge, in body, pad)) break;
                if (cells.TryGetValue((Cell(centre.X), Cell(centre.Y)), out var local) &&
                    DoorOverlap(outline, hinge, local, pad)) break;
                if (DoorOverlap(outline, hinge, moving, pad) ||
                    DoorOverlap(outline, hinge, residents, pad)) break;
                safeOpening = (step + 1f) / DoorIntervals;
            }
            return safeOpening;
        }

        readonly struct DoorPadding
        {
            readonly Vector2 lateral, longitudinal;
            public readonly float Maximum;

            public DoorPadding(Vector2 right, Vector2 forward, float x, float z)
            {
                lateral = right * x;
                longitudinal = forward * z;
                Maximum = DoorSweepPad + Sqrt(x*x + z*z);
            }

            // Pitch mainly moves the profile along the car, and roll mainly
            // across it. Each collision axis only needs the relevant projection.
            public float Project(Vector2 axis) => DoorSweepPad * axis.Length() +
                Abs(Vector2.Dot(axis, lateral)) + Abs(Vector2.Dot(axis, longitudinal));
        }

        DoorPadding DoorLeanPad(Vector2 forward)
        {
            // Bound the horizontal displacement when GtView rolls about its .508 m
            // suspension pivot, then pitches. Limits come from the door's X/Y/Z extents.
            float roll = car.Roll * (PI / 180), pitch = car.Pitch * (PI / 180);
            float sr = Abs(Sin(roll)), cr = 1 - Cos(roll);
            float height = car.IsCrossover ? .94f : .78f;
            float x = 2.15f * cr + height * sr;
            float y = height + 2.15f * sr + height * cr;
            float z = 1 - Cos(pitch) + y * Abs(Sin(pitch));
            return new DoorPadding(Right, forward, x, z);
        }

        static bool DoorOverlap(ReadOnlySpan<Vector2> outline, Vector2 hinge,
            System.Collections.Generic.IReadOnlyList<DriveObstacle> boxes, in DoorPadding pad)
        {
            for (int i = 0; i < boxes.Count; ++i)
            {
                var box = boxes[i];
                if (DoorOverlap(outline, hinge, in box, pad)) return true;
            }
            return false;
        }

        static bool DoorOverlap(ReadOnlySpan<Vector2> outline, Vector2 hinge, in DriveObstacle box, in DoorPadding pad)
        {
            if (box.HalfWidth <= 0 || box.HalfLength <= 0) return false;
            var delta = new Vector2(box.X, box.Z) - hinge;
            var right = new Vector2(box.C, -box.S);
            var forward = new Vector2(box.S, box.C);
            float radius = 1.48f + pad.Maximum;
            if (Abs(delta.X) > radius + Abs(right.X)*box.HalfWidth + Abs(forward.X)*box.HalfLength ||
                Abs(delta.Y) > radius + Abs(right.Y)*box.HalfWidth + Abs(forward.Y)*box.HalfLength) return false;
            if (DoorSeparated(outline, right, delta, right, forward, in box, pad) ||
                DoorSeparated(outline, forward, delta, right, forward, in box, pad)) return false;
            for (int i = 0; i < outline.Length; ++i)
            {
                var edge = outline[(i + 1) % outline.Length] - outline[i];
                var normal = new Vector2(-edge.Y, edge.X);
                if (DoorSeparated(outline, normal, delta, right, forward, in box, pad)) return false;
            }
            return true;
        }

        static bool DoorSeparated(ReadOnlySpan<Vector2> outline, Vector2 axis, Vector2 delta,
            Vector2 right, Vector2 forward, in DriveObstacle box, in DoorPadding pad)
        {
            float extent = Abs(Vector2.Dot(axis, right)) * box.HalfWidth +
                           Abs(Vector2.Dot(axis, forward)) * box.HalfLength + pad.Project(axis);
            float centre = Vector2.Dot(axis, delta);
            float low = centre - extent, high = centre + extent;
            bool below = true, above = true;
            foreach (var vertex in outline)
            {
                float value = Vector2.Dot(axis, vertex);
                below &= value < low;
                above &= value > high;
                if (!below && !above) return false;
            }
            return true;
        }
    }
}
