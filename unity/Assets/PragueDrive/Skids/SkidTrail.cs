using System;
using System.Numerics;

namespace PragueDrive
{
    // Surfaces the trail distinguishes. Only Asphalt and Cobble take a mark;
    // every other surface ends the ribbon so it never bridges grass or a kerb.
    public enum SkidSurface { Asphalt, Cobble, Kerb, Grass, Other }

    // One quad of a tyre ribbon. Start and End are the two edges of the strip
    // at either end. Left and Right are always the car's left and right side of
    // the ribbon (seen from above, +X east and +Z north), whether the car drives
    // forward or in reverse, so triangle winding stays the same.
    public struct SkidSegment
    {
        public int Tyre;           // 0 = left rear, 1 = right rear
        public SkidSurface Surface;
        public Vector3 StartLeft, StartRight, EndLeft, EndRight;
        public float Opacity;      // 0..1, already faded for Age
        public float Age;          // seconds since the segment was laid
    }

    // Fading rear-tyre marks for one future dynamic mesh. The trail keeps a
    // fixed ring of segments, so memory is bounded and Update never allocates.
    // Feed it every simulation step. Read oldest to newest through Count and
    // the indexer, or CopyTo. Nothing here depends on Unity.
    public sealed class SkidTrail
    {
        public const int Tyres = 2;

        struct Stored
        {
            public SkidSegment Segment;
            public float Born, Strength;
        }

        struct Tyre
        {
            public bool Active;
            public Vector3 Anchor;
        }

        readonly Stored[] ring;
        readonly Tyre[] tyres = new Tyre[Tyres];
        int head, count;
        float clock;

        // Slip (0..1) below this lays no mark. Opacity rises to 1 at full slip.
        public float SlipThreshold { get; }
        // Seconds a mark lasts. Opacity falls linearly to nothing.
        public float Lifetime { get; }
        public float HalfWidth { get; }
        // A tyre must travel this far from its last mark to lay another.
        // Spinning or creeping in place therefore leaves nothing.
        public float MinStep { get; }
        // A move longer than this is a teleport or a hitch: the ribbon restarts.
        public float MaxStep { get; }
        public int Capacity => ring.Length;
        public int Count => count;

        public SkidTrail(int capacity = 512, float lifetime = 12f, float slipThreshold = .35f,
            float halfWidth = .11f, float minStep = .05f, float maxStep = 4f)
        {
            if (capacity < 1) throw new ArgumentOutOfRangeException(nameof(capacity));
            if (!(lifetime > 0f)) throw new ArgumentOutOfRangeException(nameof(lifetime));
            if (!(slipThreshold >= 0f && slipThreshold < 1f)) throw new ArgumentOutOfRangeException(nameof(slipThreshold));
            if (!(halfWidth > 0f)) throw new ArgumentOutOfRangeException(nameof(halfWidth));
            if (!(minStep > 0f && maxStep > minStep)) throw new ArgumentOutOfRangeException(nameof(maxStep));
            ring = new Stored[capacity];
            Lifetime = lifetime;
            SlipThreshold = slipThreshold;
            HalfWidth = halfWidth;
            MinStep = minStep;
            MaxStep = maxStep;
        }

        // Clears every mark and ribbon, for a respawn or a new drive.
        public void Reset()
        {
            head = count = 0;
            clock = 0f;
            Break();
        }

        // Ends both ribbons without removing existing marks (teleport, pause).
        public void Break()
        {
            tyres[0].Active = tyres[1].Active = false;
        }

        public SkidSegment this[int index]
        {
            get
            {
                if ((uint)index >= (uint)count) throw new ArgumentOutOfRangeException(nameof(index));
                return Read(ring[(head + index) % ring.Length]);
            }
        }

        // Copies up to destination.Length segments, oldest first. Returns how many.
        public int CopyTo(SkidSegment[] destination)
        {
            if (destination == null) throw new ArgumentNullException(nameof(destination));
            int n = Math.Min(count, destination.Length);
            for (int i = 0; i < n; i++) destination[i] = Read(ring[(head + i) % ring.Length]);
            return n;
        }

        SkidSegment Read(Stored s)
        {
            var result = s.Segment;
            float age = Math.Max(0f, clock - s.Born);
            result.Age = age;
            result.Opacity = s.Strength * Math.Max(0f, 1f - age / Lifetime);
            return result;
        }

        public void Update(float dt, Vector3 leftRear, Vector3 rightRear, SkidSurface surface, float slip) =>
            Update(dt, leftRear, rightRear, surface, surface, slip);

        // dt is the step in seconds; zero, negative or NaN means paused and is
        // ignored. A step over a quarter second is a hitch and breaks the ribbons.
        public void Update(float dt, Vector3 leftRear, Vector3 rightRear,
            SkidSurface leftSurface, SkidSurface rightSurface, float slip)
        {
            if (!(dt > 0f)) return;
            bool hitch = dt > .25f;
            clock += dt;
            Expire();
            if (hitch || !Finite(leftRear) || !Finite(rightRear) || float.IsNaN(slip))
            {
                Break();
                return;
            }
            float strength = Math.Min(1f, Math.Max(0f, (slip - SlipThreshold) / (1f - SlipThreshold)));
            bool slipping = slip > SlipThreshold;
            Vector3 axle = rightRear - leftRear;
            Lay(0, leftRear, leftSurface, slipping, strength, axle);
            Lay(1, rightRear, rightSurface, slipping, strength, axle);
        }

        static bool Finite(Vector3 v) =>
            !(float.IsNaN(v.X) || float.IsInfinity(v.X) || float.IsNaN(v.Y) || float.IsInfinity(v.Y) ||
              float.IsNaN(v.Z) || float.IsInfinity(v.Z));

        static float SurfaceFactor(SkidSurface s) =>
            s == SkidSurface.Asphalt ? 1f : s == SkidSurface.Cobble ? .6f : 0f;

        void Lay(int index, Vector3 position, SkidSurface surface, bool slipping, float strength, Vector3 axle)
        {
            float factor = SurfaceFactor(surface);
            if (!slipping || factor == 0f)
            {
                tyres[index].Active = false;
                return;
            }
            if (!tyres[index].Active)
            {
                tyres[index].Active = true;
                tyres[index].Anchor = position;
                return;
            }
            Vector3 from = tyres[index].Anchor;
            float dx = position.X - from.X, dz = position.Z - from.Z;
            float distance = MathF.Sqrt(dx * dx + dz * dz);
            if (distance > MaxStep)
            {
                // A jump: begin again at the new place, bridge nothing.
                tyres[index].Anchor = position;
                return;
            }
            if (distance < MinStep) return;

            // Perpendicular to travel, signed toward the car's right so the
            // winding does not flip when the car reverses or the axle turns.
            float px = dz / distance, pz = -dx / distance;
            if (px * axle.X + pz * axle.Z < 0f) { px = -px; pz = -pz; }
            var side = new Vector3(px * HalfWidth, 0f, pz * HalfWidth);

            if (count == ring.Length)
            {
                head = (head + 1) % ring.Length;
                count--;
            }
            ring[(head + count) % ring.Length] = new Stored
            {
                Born = clock,
                Strength = strength * factor,
                Segment = new SkidSegment
                {
                    Tyre = index,
                    Surface = surface,
                    StartLeft = from - side,
                    StartRight = from + side,
                    EndLeft = position - side,
                    EndRight = position + side
                }
            };
            count++;
            tyres[index].Anchor = position;
        }

        void Expire()
        {
            while (count > 0 && clock - ring[head].Born >= Lifetime)
            {
                head = (head + 1) % ring.Length;
                count--;
            }
        }
    }
}
