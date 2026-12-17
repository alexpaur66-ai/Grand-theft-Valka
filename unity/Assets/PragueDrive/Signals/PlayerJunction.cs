using System;
using System.Numerics;

namespace PragueDrive.Signals
{
    // Signals advise the driver. The pedals and steering always belong to the player.
    internal sealed class PlayerJunction
    {
        internal const string SouthStop = "Radlická · Crossing";
        internal const string Call = "E    Request a crossing";
        internal const string Waiting = "Request lit    /    Wait for the green walker";
        internal const string Walk = "Green walker    /    Check both ways";
        internal const string Clearing = "Clear the crossing    /    Watch for traffic";

        readonly SignalController lights;
        readonly JunctionOccupancy occupancy;
        readonly int slot, south;
        readonly Vector2[] directions;
        readonly Vector2[] buttons = new Vector2[2];
        int approach = -1;
        int committed = -1;

        internal Vector2 Pin { get; }

        internal PlayerJunction(SignalController controller, JunctionOccupancy actors, int slot = 2)
        {
            lights = controller;
            occupancy = actors;
            this.slot = slot;
            if ((uint)slot >= actors.Slots) throw new ArgumentOutOfRangeException(nameof(slot));
            int index = Array.FindIndex(AndelJunction.Crossings, c => c.Id == "WalkSouth");
            south = lights.Plan.Index("WalkSouth");
            for (int side = 0; side < buttons.Length; ++side)
            {
                var pole = AndelJunction.WalkPoles[index * 2 + side];
                var opposite = AndelJunction.WalkPoles[index * 2 + 1 - side];
                var axis = Vector2.Normalize(new Vector2(pole.x - opposite.x, pole.z - opposite.z));
                // Measure reach from the button itself, independently of the pin.
                buttons[side] = new Vector2(pole.x, pole.z) + .17f * axis;
                if (side == 0)
                {
                    var start = AndelJunction.Crossings[index].Points;
                    // The kerb east of the OSM line is about one metre farther
                    // out in the current terrain. Approach beside the post.
                    Pin = new Vector2(start[0], start[1] + .78f) + axis * 1.17f;
                }
            }

            directions = new Vector2[AndelJunction.Heads.Length];
            for (int i = 0; i < directions.Length; ++i)
            {
                var h = AndelJunction.Heads[i];
                if (lights.Plan.Index(h.Id) != i) throw new ArgumentException("Unexpected Anděl signal order.");
                directions[i] = Forward(h.TravelDeg);
            }
        }

        static Vector2 Forward(float yaw)
        {
            float angle = yaw * MathF.PI / 180;
            return new Vector2(MathF.Sin(angle), MathF.Cos(angle));
        }

        static bool Nearby(float x, float z) => MathF.Abs(x + 206) <= 87 && MathF.Abs(z + 21) <= 88;

        internal bool AtButton(float x, float z)
        {
            var p = new Vector2(x, z);
            return Vector2.DistanceSquared(p, buttons[0]) <= 1.5f * 1.5f ||
                   Vector2.DistanceSquared(p, buttons[1]) <= 1.5f * 1.5f;
        }

        internal bool Press(float x, float z)
        {
            if (!AtButton(x, z)) return false;
            lights.RequestWalk(south);
            return true;
        }

        // Follow the actual bends of each set of stripes. Waiting on the
        // pavement, even just beside a button, must leave the junction clear.
        int OnStripes(float x, float z)
        {
            if (!Nearby(x, z)) return -1;
            var p = new Vector2(x, z);
            foreach (var c in AndelJunction.Crossings)
            {
                float[] path = c.Points;
                var a = new Vector2(path[0], path[1]);
                if (c.Id == "WalkSouth")
                    a += .96f * Vector2.Normalize(a - new Vector2(path[2], path[3]));
                for (int j = 2; j < path.Length; j += 2)
                {
                    var b = new Vector2(path[j], path[j + 1]);
                    Vector2 delta = b - a;
                    float along = Vector2.Dot(p - a, delta) / delta.LengthSquared();
                    if ((j > 2 || along >= 0) && (j + 2 < path.Length || along <= 1) &&
                        Vector2.DistanceSquared(p, a + Math.Clamp(along, 0, 1) * delta) <= 2.25f * 2.25f)
                        return lights.Plan.Index(c.Id);
                    a = b;
                }
            }
            return -1;
        }

        internal string FootHint(float x, float z)
        {
            if (AtButton(x, z))
            {
                if (lights.Walk(south) == WalkAspect.Walk) return Walk;
                return lights.Requested(south) ? Waiting : Call;
            }
            int group = OnStripes(x, z);
            if (group < 0) return "";
            return lights.Walk(group) == WalkAspect.Walk ? Walk : Clearing;
        }

        internal bool RedCrossingAhead(Vector2 from, Vector2 to)
        {
            // A player already on the stripes needs room to finish crossing.
            if (!Nearby(from.X, from.Y) || OnStripes(from.X, from.Y) >= 0) return false;
            Vector2 leg = to - from;
            float length = leg.Length();
            if (length > 2.4f) to = from + leg * (2.4f / length);
            int steps = Math.Max(1, (int)MathF.Ceiling(MathF.Min(length, 2.4f) / .6f));
            for (int i = 1; i <= steps; ++i)
            {
                Vector2 p = Vector2.Lerp(from, to, i / (float)steps);
                int group = OnStripes(p.X, p.Y);
                if (group >= 0) return lights.Walk(group) != WalkAspect.Walk;
            }
            return false;
        }

        internal string DriverHint => approach < 0 ? null : lights.Vehicle(approach) switch
        {
            Aspect.Red => "Red    /    Stop before the crossing",
            Aspect.RedAmber => "Red and amber    /    Wait for green",
            Aspect.Amber => "Amber    /    Stop if you can",
            _ => "Green    /    Check the crossing"
        };

        internal void Reset()
        {
            approach = committed = -1;
            occupancy.Leave(slot);
            occupancy.Detect(slot, -1);
        }

        internal void WalkAt(float x, float z)
        {
            Reset();
            int group = OnStripes(x, z);
            if (group >= 0) occupancy.Enter(slot, group);
        }

        internal void DriveAt(float x, float z, float yaw)
        {
            if (!Nearby(x, z)) { Reset(); return; }
            var p = new Vector2(x, z);
            Vector2 forward = Forward(yaw);
            bool inside = true;
            approach = -1;
            // Each surveyed road centre marks an inward-facing line. The car
            // leaves the box when its rear passes any of those four lines.
            for (int i = 0; i < directions.Length; ++i)
            {
                var head = AndelJunction.Heads[i];
                Vector2 d = directions[i], offset = p - new Vector2(head.X, head.Z);
                float beyond = Vector2.Dot(offset, d);
                if (beyond < -2.3f) inside = false;
                float across = offset.X * d.Y - offset.Y * d.X;
                if (beyond < -44 || beyond > 3 || MathF.Abs(across) > 5.6f ||
                    Vector2.Dot(forward, d) < .68f) continue;
                if (beyond >= -2.15f) committed = i;
                else approach = i;
            }
            if (!inside) committed = -1;
            if (committed >= 0) approach = -1;
            occupancy.Detect(slot, approach);
            if (committed >= 0) occupancy.Enter(slot, committed);
            else occupancy.Leave(slot);
        }
    }
}
