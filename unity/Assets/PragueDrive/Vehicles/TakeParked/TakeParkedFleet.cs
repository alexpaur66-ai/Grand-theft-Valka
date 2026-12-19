using System;
using System.Collections.Generic;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>
    /// Session state for taking parked cars. A parked car is a PG01 obstacle
    /// with a parked envelope. Taking it clears that obstacle in place
    /// (a default entry occupies no space) and the car you left stays where
    /// it stood, as a "left" car you can take back without a break-in.
    /// Nothing here is saved between launches.
    /// </summary>
    public sealed class TakeParkedFleet
    {
        /// <summary>Largest gap from the walker's centre to the car's box.</summary>
        public const float Reach = 1.1f;
        /// <summary>Design value: a short break-in, no lock-picking game.</summary>
        public const float BreakInSeconds = 2.4f;

        public sealed class Slot
        {
            /// <summary>Index in the ground obstacles, or -1 for a car the player left.</summary>
            public int Index { get; internal set; }
            /// <summary>Order among the parked cars, or -1 for a car the player left.</summary>
            public int Serial { get; internal set; }
            public DriveObstacle Box { get; internal set; }
            public ParkedStyle Style { get; internal set; }
            public VehicleBody Body { get; internal set; }
            public bool Taken { get; internal set; }
            public bool Left => Index < 0;
            public int Paint { get; internal set; }
            /// <summary>Opaque handle for the drawn shell of a left car.</summary>
            public object Shell { get; internal set; }
            public string Name => Left ? "your " + BodyName(Body) : "parked " + ParkedBodies.Name(Style);
        }

        static string BodyName(VehicleBody body) => body switch
        {
            VehicleBody.Saloon => "saloon",
            VehicleBody.Crossover => "crossover",
            _ => "Vltava GT",
        };

        readonly DriveObstacle[] ground;
        readonly List<Slot> parked = new List<Slot>(), left = new List<Slot>();
        public IReadOnlyList<Slot> Parked => parked;
        public IReadOnlyList<Slot> Left => left;
        public Slot Target { get; private set; }
        public float Progress => Target == null ? 0 : Min(1, elapsed / BreakInSeconds);
        float elapsed;

        /// <summary>Keeps a reference: Take clears entries of this array in place.</summary>
        public TakeParkedFleet(DriveObstacle[] groundObstacles)
        {
            ground = groundObstacles ?? throw new ArgumentNullException(nameof(groundObstacles));
            for (int i = 0; i < ground.Length; i++)
                if (ParkedBodies.TryClassify(in ground[i], out var style))
                    parked.Add(new Slot
                    {
                        Index = i, Serial = parked.Count, Box = ground[i], Style = style,
                        Body = ParkedBodies.Drivable(style), Paint = -1
                    });
        }

        /// <summary>Plan distance from a point to the edge of a box, 0 inside.</summary>
        public static float Gap(in DriveObstacle b, float x, float z)
        {
            float dx = x - b.X, dz = z - b.Z;
            float across = Abs(dx * b.C - dz * b.S) - b.HalfWidth;
            float along = Abs(dx * b.S + dz * b.C) - b.HalfLength;
            float ox = Max(0, across), oz = Max(0, along);
            return Sqrt(ox * ox + oz * oz);
        }

        /// <summary>The closest car within reach that can be taken, or null.</summary>
        public Slot Nearest(float x, float z)
        {
            Slot best = null;
            float bestGap = Reach;
            foreach (var list in new[] { left, parked })
                foreach (var s in list)
                {
                    if (s.Taken) continue;
                    var box = s.Box;
                    if (Abs(box.X - x) > 8 || Abs(box.Z - z) > 8) continue;
                    float gap = Gap(in box, x, z);
                    if (gap <= bestGap)
                    {
                        best = s;
                        bestGap = gap;
                    }
                }
            return best;
        }

        /// <summary>Start breaking into a parked car. A left car needs none.</summary>
        public void Begin(Slot slot)
        {
            if (slot == null || slot.Taken) return;
            Target = slot;
            elapsed = 0;
        }

        public void Cancel()
        {
            Target = null;
            elapsed = 0;
        }

        /// <summary>
        /// Advance the break-in. Walking out of reach of the target cancels it.
        /// Returns the target once it opens.
        /// </summary>
        public Slot Advance(float seconds, Slot near)
        {
            if (Target == null) return null;
            if (near != Target || !(seconds >= 0))
            {
                Cancel();
                return null;
            }
            elapsed += seconds;
            if (elapsed < BreakInSeconds) return null;
            var open = Target;
            Cancel();
            return open;
        }

        /// <summary>Clear the car's obstacle. A left car leaves the session list.</summary>
        public void Take(Slot slot)
        {
            if (slot == null || slot.Taken) throw new InvalidOperationException("Car already taken.");
            slot.Taken = true;
            if (slot.Left) left.Remove(slot);
            else ground[slot.Index] = default;
            if (Target == slot) Cancel();
        }

        /// <summary>Record the car the player stepped away from.</summary>
        public Slot Leave(in DriveObstacle box, VehicleBody body, int paint, object shell)
        {
            var slot = new Slot
            {
                Index = -1, Serial = -1, Box = box, Body = body, Paint = paint, Shell = shell,
                Style = body == VehicleBody.Saloon ? ParkedStyle.Saloon : ParkedStyle.Crossover
            };
            left.Add(slot);
            return slot;
        }

        /// <summary>The ground obstacles with taken cars cleared, plus every left car.</summary>
        public DriveObstacle[] Obstacles()
        {
            var all = new DriveObstacle[ground.Length + left.Count];
            Array.Copy(ground, all, ground.Length);
            for (int i = 0; i < left.Count; i++) all[ground.Length + i] = left[i].Box;
            return all;
        }

        /// <summary>True when the box overlaps none of the obstacles.</summary>
        public static bool Fits(in DriveObstacle box, DriveObstacle[] obstacles)
        {
            foreach (var b in obstacles)
                if (Abs(b.X - box.X) < 30 && Abs(b.Z - box.Z) < 30 && DriveObstacle.Overlap(in box, in b, 0))
                    return false;
            return true;
        }
    }
}
