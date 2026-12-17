using static System.MathF;

// Original flat-heading proposal. The integrated rule in WalkingObserver.cs
// evaluates walkers at the upcoming lane and coach poses.
namespace PragueDrive
{
    // Anticipates a walker who is about to step into a vehicle's path, the
    // way a driver reads someone heading for the kerb. Shared by the lane
    // cars and both tram services. No allocation, no randomness.
    internal static class StepOutYield
    {
        // Lateral room kept beyond both bodies, in metres.
        public const float Corridor = .55f;
        // A standing walker this far beyond the corridor is "at the kerb".
        public const float Kerb = 1.2f;
        // Seconds of anticipation beyond the vehicle's own arrival time.
        public const float Lead = 1.2f;
        // Seconds a vehicle that stopped for a walker waits once they clear.
        public const float Hold = .8f;
        // Passing speed beside someone standing at the kerb, in m/s.
        public const float KerbPass = 4.2f;
        // Walkers beyond this lateral offset never count as entering.
        const float Reach = 7f;

        // Returns a speed target for the vehicle (infinity when unaffected).
        // decel is the braking rate the caller may use this tick: the
        // service rate, or up to the emergency rate when only that stops
        // short of the walker. conflict is true while the walker is in or
        // entering the path ahead.
        public static float Limit(float x, float z, float s, float c, float halfWidth, float halfFront,
            in WalkingObserver foot, float speed, float service, float emergency, float stopShort,
            out float decel, out bool conflict)
        {
            decel = service;
            conflict = false;
            if (!foot.Active) return float.PositiveInfinity;
            float dx = foot.Body.X - x, dz = foot.Body.Z - z;
            float ahead = dx*s + dz*c, right = dx*c - dz*s;
            float half = foot.Body.HalfWidth;
            float room = ahead - halfFront - half;
            // Already beside the body: braking cannot help, and the existing
            // contact safeguard still stops the vehicle on any overlap.
            if (room < 0 || room > 70) return float.PositiveInfinity;
            float width = halfWidth + half + Corridor, side = Abs(right);
            if (side > width + Reach) return float.PositiveInfinity;
            float vx = foot.VelocityX, vz = foot.VelocityZ;
            float across = vx*c - vz*s;
            bool inside = side < width;
            bool entering = false;
            if (!inside && right*across < 0)
            {
                float arrive = Max(0, room) / Max(1, speed);
                entering = side - width < Abs(across) * (arrive + Lead);
            }
            float gap = Max(0, room - stopShort);
            if (inside || entering)
            {
                conflict = true;
                float need = speed*speed / (2*Max(.05f, gap));
                if (need > service) decel = Min(emergency, need);
                return Sqrt(2*service*gap);
            }
            // Standing still close to the path: cover the brake and pass at
            // no more than KerbPass, slowing on the ordinary service curve.
            if (side < width + Kerb && vx*vx + vz*vz < .04f)
                return Max(KerbPass, Sqrt(2*service*gap));
            return float.PositiveInfinity;
        }
    }
}
