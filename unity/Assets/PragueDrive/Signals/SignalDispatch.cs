using System;

// Task 227: pure adapters between the Anděl signal controller and the things
// that obey it: street traffic on its lanes and the approaching tram.
// Callers own positions along their paths. These classes use the station,
// speed and aspect to issue a stop command, remember a commitment once
// braking is no longer comfortable, and report detector demand and junction
// occupancy. See Traffic/JunctionDrive.cs.
// No allocation after construction.
namespace PragueDrive.Signals
{
    /// <summary>What an approaching vehicle should do this step.</summary>
    public struct StopCommand
    {
        /// <summary>True: keep going (green, or committed). False: stop at <see cref="StopIn"/>.</summary>
        public bool Proceed;
        /// <summary>Metres from the vehicle's front to the point it must stop at; +inf when proceeding.</summary>
        public float StopIn;
        /// <summary>The vehicle passed the point of no return on this approach.</summary>
        public bool Committed;
    }

    /// <summary>Which signal groups have something still inside the junction. A slot per
    /// actor, fixed capacity. Implements the controller's clearance question.</summary>
    public sealed class JunctionOccupancy : IJunctionClearance
    {
        readonly SignalPlan plan;
        readonly int[] group, detector;   // -1 when the slot is empty

        public JunctionOccupancy(SignalPlan plan, int slots)
        {
            this.plan = plan ?? throw new ArgumentNullException(nameof(plan));
            group = new int[slots];
            detector = new int[slots];
            Clear();
        }

        public int Slots => group.Length;
        public int GroupIn(int slot) => group[slot];
        public void Enter(int slot, int g) => group[slot] = g;
        public void Leave(int slot) => group[slot] = -1;
        public void Clear() { for (int i = 0; i < group.Length; ++i) group[i] = detector[i] = -1; }

        // Live approach demand is independent of both physical occupancy
        // and the controller's latched button presses. One departing actor
        // cannot cancel another actor waiting for the same stage.
        internal void Detect(int slot, int g) => detector[slot] = g;
        public bool Detected(int g) => Array.IndexOf(detector, g) >= 0;

        public int Count
        {
            get { int n = 0; foreach (var g in group) if (g >= 0) ++n; return n; }
        }

        /// <summary>False while anything inside belongs to a group that conflicts with a
        /// group the stage would release.</summary>
        public bool ClearFor(int stage)
        {
            var go = plan.Stages[stage].Go;
            foreach (var g in group)
            {
                if (g < 0) continue;
                foreach (var h in go) if (plan.Conflict[g, h]) return false;
            }
            return true;
        }
    }

    /// <summary>One approach to one head, measured in stations (metres) along the caller's
    /// own path: the lane polyline for traffic, the track for the tram.</summary>
    public sealed class SignalApproach
    {
        public readonly int Group;
        /// <summary>Station of the stop line (front of the vehicle stops here).</summary>
        public readonly float StopLine;
        /// <summary>Station where the vehicle's rear has left every conflict area.</summary>
        public readonly float Exit;
        /// <summary>Vehicle length, front to rear (m).</summary>
        public readonly float Length;
        /// <summary>Planned braking (m/s²) used to decide if a stop is still comfortable.</summary>
        public readonly float Brake;
        /// <summary>Reaction time before braking (s).</summary>
        public readonly float Reaction;
        /// <summary>Distance before the stop line at which the detector places a request.</summary>
        public readonly float Detect;

        public SignalApproach(int group, float stopLine, float exit, float length, float brake,
            float reaction, float detect)
        {
            if (!(exit > stopLine) || !(length > 0) || !(brake > 0) || reaction < 0 || detect < 0)
                throw new ArgumentException("Invalid approach.");
            Group = group; StopLine = stopLine; Exit = exit; Length = length;
            Brake = brake; Reaction = reaction; Detect = detect;
        }

        /// <summary>Distance needed to stop from <paramref name="speed"/> at this approach's braking.</summary>
        public float StoppingDistance(float speed) => speed * Reaction + speed * speed / (2 * Brake);
    }

    /// <summary>Per-vehicle dispatch for one approach. Call <see cref="Update"/> once per
    /// simulation step with the vehicle's front station and speed.</summary>
    public sealed class SignalDispatcher
    {
        public readonly SignalController Controller;
        public readonly JunctionOccupancy Occupancy;
        public readonly SignalApproach Approach;
        readonly int slot;
        bool committed, inside, stopping;

        public SignalDispatcher(SignalController controller, JunctionOccupancy occupancy,
            SignalApproach approach, int slot)
        {
            Controller = controller; Occupancy = occupancy; Approach = approach;
            if (slot < 0 || slot >= occupancy.Slots) throw new ArgumentOutOfRangeException(nameof(slot));
            this.slot = slot;
        }

        public bool Committed => committed;

        public bool Inside => inside;

        // Also publish after motion, before the next controller tick. A late
        // obstacle can bring a committed driver to rest *before* the line.
        // It can then wait for another green without holding up other stages.
        public void Publish(float front, float speed)
        {
            float rear = front - Approach.Length;
            inside = front > Approach.StopLine && rear < Approach.Exit;
            if (rear >= Approach.Exit || front < Approach.StopLine - Approach.Detect - 200
                || (front <= Approach.StopLine && speed == 0)) committed = false;
            if (front > Approach.StopLine || front < Approach.StopLine - Approach.Detect)
                Occupancy.Detect(slot, -1);
            if (inside || committed) Occupancy.Enter(slot, Approach.Group);
            else Occupancy.Leave(slot);
        }

        /// <summary>The vehicle left the approach (teleport, despawn, new run).</summary>
        public void Reset()
        {
            committed = inside = stopping = false;
            Occupancy.Detect(slot, -1);
            Occupancy.Leave(slot);
        }

        /// <param name="front">Station of the vehicle's front along its path.</param>
        /// <param name="exitClear">False when the space beyond the junction cannot take the
        /// whole vehicle (queue on the turn exit). A vehicle that has not committed then
        /// waits at the line even on green so it never blocks the box.</param>
        public StopCommand Update(float front, float speed, bool exitClear = true)
        {
            var a = Approach;
            float toLine = a.StopLine - front;
            Publish(front, speed);
            if (toLine < 0)
            {
                return new StopCommand { Proceed = true, StopIn = float.PositiveInfinity, Committed = committed };
            }

            var aspect = Controller.Vehicle(a.Group);
            bool canStop = a.StoppingDistance(speed) <= toLine;
            // A commitment reserves the box through tail clearance. Decide
            // once on amber: counting reaction time again during braking
            // would turn an early-amber stop into a launch.
            bool mayCommit = aspect == Aspect.Green || (aspect == Aspect.Amber && !stopping);
            if (!committed && exitClear && !canStop && mayCommit)
            {
                committed = true;
                Occupancy.Enter(slot, a.Group);
            }
            stopping = !committed && (aspect != Aspect.Green || !exitClear);
            Occupancy.Detect(slot, stopping && exitClear && toLine <= a.Detect ? a.Group : -1);
            return new StopCommand
            {
                Proceed = !stopping,
                StopIn = stopping ? toLine : float.PositiveInfinity,
                Committed = committed
            };
        }
    }

    /// <summary>Plane geometry for building approaches from mapped points.</summary>
    public static class SignalPath
    {
        /// <summary>Station of the closest point on a polyline (x0, z0, x1, z1, ...), with its distance.</summary>
        public static float Station(float[] pts, float x, float z, out float distance)
        {
            float best = float.MaxValue, station = 0, run = 0;
            for (int i = 0; i + 3 < pts.Length; i += 2)
            {
                float ax = pts[i], az = pts[i + 1], vx = pts[i + 2] - ax, vz = pts[i + 3] - az;
                float l2 = vx * vx + vz * vz, l = MathF.Sqrt(l2);
                float t = l2 > 0 ? Math.Clamp(((x - ax) * vx + (z - az) * vz) / l2, 0, 1) : 0;
                float dx = ax + t * vx - x, dz = az + t * vz - z, d = dx * dx + dz * dz;
                if (d < best) { best = d; station = run + t * l; }
                run += l;
            }
            distance = MathF.Sqrt(best);
            return station;
        }

        /// <summary>Last station at which the polyline crosses any of the given lines or
        /// passes within <paramref name="radius"/> of any of their points. NaN if none.</summary>
        public static float LastConflict(float[] path, float radius, params float[][] lines)
        {
            float last = float.NaN, run = 0;
            for (int i = 0; i + 3 < path.Length; i += 2)
            {
                float ax = path[i], az = path[i + 1], bx = path[i + 2], bz = path[i + 3];
                float l = MathF.Sqrt((bx - ax) * (bx - ax) + (bz - az) * (bz - az));
                foreach (var line in lines)
                {
                    for (int j = 0; j + 3 < line.Length; j += 2)
                    {
                        if (!Conflicts.Cross(ax, az, bx, bz, line[j], line[j + 1], line[j + 2], line[j + 3]))
                            continue;
                        // Cross excludes parallel segments. Interpolate to the
                        // crossing itself: the GT's segment beyond WalkSouth
                        // continues another 100 m along Radlická.
                        float dx = line[j + 2] - line[j], dz = line[j + 3] - line[j + 1];
                        float t = ((line[j] - ax) * dz - (line[j + 1] - az) * dx)
                                / ((bx - ax) * dz - (bz - az) * dx);
                        last = MathF.Max(float.IsNaN(last) ? 0 : last, run + t * l);
                    }
                    for (int j = 0; j + 1 < line.Length; j += 2)
                    {
                        float vx = bx - ax, vz = bz - az, l2 = vx * vx + vz * vz;
                        float t = l2 > 0 ? Math.Clamp(((line[j] - ax) * vx + (line[j + 1] - az) * vz) / l2, 0, 1) : 0;
                        float dx = ax + t * vx - line[j], dz = az + t * vz - line[j + 1];
                        if (dx * dx + dz * dz <= radius * radius) last = MathF.Max(float.IsNaN(last) ? 0 : last, run + t * l);
                    }
                }
                run += l;
            }
            return last;
        }
    }
}
