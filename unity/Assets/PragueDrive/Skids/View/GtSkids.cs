using System;
using System.Numerics;
using System.Runtime.InteropServices;
using static System.MathF;

namespace PragueDrive
{
    // Samples the two presented rear patches, then projects the trail's
    // strips onto the rendered ground. No Unity objects are needed here.
    sealed class GtSkids
    {
        internal const int Limit = 512, Sections = 5, VerticesPerStrip = 2 * (Sections + 1);
        internal const int IndicesPerStrip = 6 * Sections;
        internal const float Lifetime = 12f, ClockPeriod = 256f, GroundLift = .008f;

        [StructLayout(LayoutKind.Sequential)]
        internal readonly struct Vertex
        {
            public readonly Vector3 Position;
            // Across the tread, birth time, fresh opacity, cobble blend.
            public readonly Vector4 Tread;

            public Vertex(Vector3 position, float across, float birth, float opacity, float cobble)
            {
                Position = position;
                Tread = new Vector4(across, birth, opacity, cobble);
            }
        }

        struct Strip
        {
            public double Born;
            public Vector3 Min, Max;
        }

        readonly Func<float, float, DriveSurface> ground;
        readonly SkidTrail trail = new SkidTrail(capacity: Limit, lifetime: Lifetime, maxStep: 2.75f);
        readonly Strip[] strips = new Strip[Limit];
        readonly Vertex[] vertices = new Vertex[Limit * VerticesPerStrip];
        double clock;
        int first, count;

        internal GtSkids(Func<float, float, DriveSurface> ground) =>
            this.ground = ground ?? throw new ArgumentNullException(nameof(ground));

        internal Vertex[] Vertices => vertices;
        internal float Clock => (float)(clock % ClockPeriod);
        internal int First => first;
        internal int Count => count;
        // New writes form one consecutive range, possibly wrapping once.
        internal int WriteStart { get; private set; }
        internal int WriteCount { get; private set; }

        internal void Break() => trail.Break();

        internal void Reset()
        {
            trail.Reset();
            clock = 0;
            first = count = WriteCount = 0;
        }

        // Returns whether the mesh's active index range or bounds changed.
        internal bool Step(DriveModel car, float dt, float frameSeconds, float throttle, float brake, bool handbrake) =>
            Step(car, RidePose.Of(car), dt, frameSeconds, throttle, brake, handbrake);

        internal bool Step(DriveModel car, in RidePose pose, float dt, float frameSeconds, float throttle, float brake, bool handbrake)
        {
            WriteCount = 0;
            if (!(dt > 0f) || float.IsInfinity(dt)) return false;

            clock += dt;
            int oldFirst = first, oldCount = count;
            while (count > 0 && clock - strips[first].Born >= Lifetime)
            {
                first = (first + 1) % Limit;
                count--;
            }
            WriteStart = (first + count) % Limit;

            if (frameSeconds > .25f || dt > .25f)
            {
                Break();
                trail.Update(dt, default, default, SkidSurface.Other, 0f);
            }
            else
            {
                float slip = MarkingSlip(car, throttle, brake, handbrake);
                if (slip > trail.SlipThreshold)
                {
                    float yaw = pose.Yaw * (PI / 180f);
                    float sin = Sin(yaw), cos = Cos(yaw);
                    Vector3 left = Patch(car, pose, sin, cos, -car.HalfTrack, 2, out var leftSurface);
                    Vector3 right = Patch(car, pose, sin, cos, car.HalfTrack, 3, out var rightSurface);
                    trail.Update(dt, left, right, leftSurface, rightSurface, slip);
                }
                else
                    trail.Update(dt, default, default, SkidSurface.Other, 0f);

                // Each update can append at most one segment per tyre.
                int start = trail.Count;
                int oldestPossible = Math.Max(0, trail.Count - SkidTrail.Tyres);
                while (start > oldestPossible && trail[start - 1].Age == 0f) start--;
                for (int i = start; i < trail.Count; i++) Append(trail[i]);
            }
            return WriteCount > 0 || first != oldFirst || count != oldCount;
        }

        static float MarkingSlip(DriveModel car, float throttle, float brake, bool handbrake)
        {
            float speed = Abs(car.Speed);
            if (speed < 1.25f) return 0f;
            // DriveModel.Slip is lateral scrub mixed with rear parking brake
            // slip. Service brakes don't lock the wheels in the bicycle model;
            // add a lighter mark only under hard, fast braking.
            float service = car.Reversing ? throttle : brake;
            float braking = car.Braking ? Unit((service - .7f) / .3f) * Unit((speed - 8f) / 9f) * .67f : 0f;
            float parking = handbrake ? Unit((speed - 1.25f) / 5.75f) : 0f;
            return Max(car.Slip, Max(braking, parking));
        }

        static float Unit(float v) => Min(1f, Max(0f, v));

        Vector3 Patch(DriveModel car, in RidePose pose, float sin, float cos, float side, int wheel, out SkidSurface surface)
        {
            float x = (float)pose.X + side * cos - car.HalfWheelbase * sin;
            float z = (float)pose.Z - side * sin - car.HalfWheelbase * cos;
            var road = ground(x, z);
            float tyreBottom = pose.WheelHeight(wheel) - car.WheelRadius;
            surface = tyreBottom - road.Height <= .018f ? Markable(road.Kind) : SkidSurface.Other;
            return new Vector3(x, road.Height, z);
        }

        static SkidSurface Markable(DriveSurfaceKind kind) => kind switch
        {
            DriveSurfaceKind.Asphalt => SkidSurface.Asphalt,
            DriveSurfaceKind.Cobble => SkidSurface.Cobble,
            _ => SkidSurface.Other
        };

        void Append(SkidSegment segment)
        {
            Span<Vector3> points = stackalloc Vector3[VerticesPerStrip];
            if (!Project(segment, points)) return;

            int slot = (first + count) % Limit;
            var min = points[0];
            var max = min;
            float birth = Clock, cobble = segment.Surface == SkidSurface.Cobble ? 1f : 0f;
            for (int i = 0; i < VerticesPerStrip; i++)
            {
                min = Vector3.Min(min, points[i]);
                max = Vector3.Max(max, points[i]);
                vertices[slot * VerticesPerStrip + i] = new Vertex(points[i], i & 1, birth, segment.Opacity, cobble);
            }
            strips[slot] = new Strip { Born = clock, Min = min, Max = max };
            if (count == Limit) first = (first + 1) % Limit;
            else count++;
            WriteCount++;
        }

        bool Project(SkidSegment segment, Span<Vector3> points)
        {
            Vector3 travel = (segment.EndLeft + segment.EndRight - segment.StartLeft - segment.StartRight) * .5f;
            int sections = Math.Clamp((int)Ceiling(Sqrt(travel.X * travel.X + travel.Z * travel.Z) / .55f), 1, Sections);
            for (int row = 0; row <= sections; row++)
            {
                float t = (float)row / sections;
                Vector3 left = Vector3.Lerp(segment.StartLeft, segment.EndLeft, t);
                Vector3 right = Vector3.Lerp(segment.StartRight, segment.EndRight, t);
                var l = ground(left.X, left.Z);
                var r = ground(right.X, right.Z);
                var m = ground((left.X + right.X) * .5f, (left.Z + right.Z) * .5f);
                if (Markable(l.Kind) == SkidSurface.Other || Markable(r.Kind) == SkidSurface.Other
                    || Markable(m.Kind) == SkidSurface.Other || Abs(l.Height - r.Height) > .06f
                    || Abs((l.Height + r.Height) * .5f - m.Height) > .025f)
                    return false;

                int index = row * 2;
                left.Y = l.Height + GroundLift;
                right.Y = r.Height + GroundLift;
                if (row > 0)
                {
                    var lastLeft = points[index - 2];
                    var lastRight = points[index - 1];
                    if (Vector3.Cross(left - lastLeft, lastRight - lastLeft).Y <= 0f
                        || Vector3.Cross(left - lastRight, right - lastRight).Y <= 0f)
                        return false;
                }
                points[index] = left;
                points[index + 1] = right;
            }
            // Pad the short strips with zero-area triangles so a fixed index
            // buffer can address every slot with the same layout.
            for (int row = sections + 1; row <= Sections; row++)
            {
                points[row * 2] = points[sections * 2];
                points[row * 2 + 1] = points[sections * 2 + 1];
            }
            return true;
        }

        internal void Bounds(out Vector3 min, out Vector3 max)
        {
            min = max = Vector3.Zero;
            if (count == 0) return;
            min = strips[first].Min;
            max = strips[first].Max;
            for (int i = 1; i < count; i++)
            {
                var strip = strips[(first + i) % Limit];
                min = Vector3.Min(min, strip.Min);
                max = Vector3.Max(max, strip.Max);
            }
        }
    }
}
