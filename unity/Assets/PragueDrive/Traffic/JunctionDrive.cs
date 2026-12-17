using System;
using System.Collections.Generic;
using PragueDrive.Signals;

namespace PragueDrive
{
    // One autonomous vehicle on a metre-sampled path. Both station clocks
    // track the body centre. The signal instead sees its front and rear.
    sealed class JunctionDrive
    {
        readonly SignalDispatcher dispatcher;
        readonly DriveObstacle[] sweep;
        readonly double half, stop;
        readonly float margin;

        public JunctionDrive(SignalController controller, JunctionOccupancy occupancy, int slot,
            string id, float[] path, Func<float, DriveObstacle> pose,
            float length, float brake, float reaction, float detect, float margin)
        {
            var plan = controller.Plan;
            int group = plan.Index(id);
            var head = Array.Find(AndelJunction.Heads, h => h.Id == id);
            var conflicts = new List<float[]>();
            foreach (var move in AndelJunction.Moves)
                if (plan.Conflict[group, plan.Index(move.Group)]) conflicts.Add(move.Points);
            foreach (var walk in AndelJunction.Crossings)
                if (plan.Conflict[group, plan.Index(walk.Id)]) conflicts.Add(walk.Points);

            // The head is mapped on the road centre line. Leave a metre
            // before its projection and a metre after the last conflict.
            float line = SignalPath.Station(path, head.X, head.Z, out float offset) - 1;
            float exit = SignalPath.LastConflict(path, 1.5f, conflicts.ToArray()) + 1;
            if (offset > 3 || !(line > length && exit + length + 4 < path.Length / 2 - 1))
                throw new ArgumentException("Unmatched Anděl approach: " + id);
            var approach = new SignalApproach(group, line, exit, length, brake, reaction, detect);
            dispatcher = new SignalDispatcher(controller, occupancy, approach, slot);
            this.margin = margin;
            half = length * .5;
            stop = line - half;

            // Carry a full vehicle through the turn, including the space
            // its normal yielding logic leaves before a stationary blocker.
            // No other lane uses this exit. Each agent retains its own
            // close-range collision checks even after a green commitment.
            sweep = new DriveObstacle[(int)Math.Ceiling((exit + half + 3 - stop) * 2) + 1];
            for (int i = 0; i < sweep.Length; ++i) sweep[i] = pose((float)(stop + .5 * i));
        }

        bool Blocked(in DriveObstacle body, float gap)
        {
            if (body.HalfWidth <= 0) return false;
            // A closely following car can touch our clearance margin at the
            // tail. It must not prevent the vehicle in front pulling away.
            var first = sweep[0];
            float dx = body.X - first.X, dz = body.Z - first.Z;
            if (dx*first.S + dz*first.C < -1) return false;
            foreach (var probe in sweep)
                if (DriveObstacle.Overlap(in probe, in body, gap)) return true;
            return false;
        }

        public void Reset() => dispatcher.Reset();

        public void Publish(double station, float speed) => dispatcher.Publish((float)(station + half), speed);

        // Return a speed ceiling, leaving the caller's normal road, player
        // and zebra yields in charge whenever they ask for a lower speed.
        public float Limit(double station, float speed, float dt, float target,
            in DriveObstacle gt, in DriveObstacle foot, out double boundary)
        {
            boundary = double.PositiveInfinity;
            double room = stop - station;
            if (room < 0 || room > dispatcher.Approach.Detect) return float.PositiveInfinity;
            // A coach already yielding to someone upstream cannot use a
            // stage either. Let ordinary yielding withdraw its call for now.
            bool clear = dispatcher.Committed || (target > 0 && !Blocked(in gt, margin) && !Blocked(in foot, .42f));
            var command = dispatcher.Update((float)(station + half), speed, clear);
            if (command.Proceed) return float.PositiveInfinity;

            // Keep the centre station in double precision through the
            // final metres. The public front and StopIn are floats.
            boundary = stop;
            // Include this tick's trapezoidal travel in the braking budget.
            // (v + next) dt / 2 + next² / (2 b) <= room. Without that term
            // clamping at the line causes a jolt even with a clear approach.
            double b = dispatcher.Approach.Brake * .99;
            double k = b * dt * .5;
            return (float)Math.Max(0, Math.Sqrt(Math.Max(0, k*k + 2*b*room - b*dt*speed)) - k);
        }
    }
}
