using static System.MathF;

namespace PragueDrive
{
    // One sample per frame, before the walking step. Keep the actual body
    // for contact checks. A short extrapolation only influences braking.
    internal struct WalkingObserver
    {
        public DriveObstacle Body;
        public bool Active => Body.HalfWidth > 0 && Body.HalfLength > 0;
        public bool Moving => vx != 0 || vz != 0;
        float vx, vz, elapsed;

        public void Observe(in DriveObstacle body, float seconds)
        {
            // The walker advances at 120 Hz. A faster display can repeat a
            // position between ticks. Preserve the last estimate until the
            // next sample instead of cancelling braking on duplicate frames.
            const float tick = 1f/120;
            if (Active && elapsed < tick && body.HalfWidth > 0 && body.HalfLength > 0 &&
                body.X == Body.X && body.Z == Body.Z)
            {
                Body = body;
                elapsed += Min(.25f, seconds);
                return;
            }
            vx = vz = 0;
            if (Active && elapsed > 0 && body.HalfWidth > 0 && body.HalfLength > 0)
            {
                float dt = Max(tick, elapsed);
                float dx = (body.X - Body.X) / dt, dz = (body.Z - Body.Z) / dt;
                float speed2 = dx*dx + dz*dz;
                // Ignore sub-step jitter and relocations. Sprint tops out at 4.6 m/s.
                if (speed2 > .04f && speed2 < 25) { vx = dx; vz = dz; }
            }
            Body = body;
            elapsed = Min(.25f, seconds);
        }

        public bool Ahead(float x, float z, float s, float c, float horizon)
        {
            if (!Active) return false;
            float dx = Body.X-x, dz = Body.Z-z;
            // Allow for the tram's nose and a full sprint into the lane.
            return dx*dx + dz*dz < (horizon+14)*(horizon+14) && dx*s + dz*c > -1;
        }

        public DriveObstacle Predict(float distance, float speed)
        {
            float t = Min(1.25f, (distance+1.5f)/Max(3, speed));
            // The on-foot collision box is axis-aligned at all view angles.
            return new DriveObstacle(Body.X + t*vx, Body.Z + t*vz, Body.HalfWidth, Body.HalfLength, 0);
        }

        // The walking camera is directly above the body. Probe the centre
        // and both sides of the endpoint silhouette, including a tram's tail.
        public bool Hidden(SightLine walls, float x, float z, float radius)
        {
            if (!Active) return true;
            float dx = x-Body.X, dz = z-Body.Z, distance = Sqrt(dx*dx + dz*dz);
            if (distance > 800) return true;
            if (distance < 145 || walls == null) return false;
            for (int i = -2; i <= 2; ++i)
            {
                float offset = .5f*i*radius / distance;
                if (walls.ClearBeyond(Body.X, Body.Z, x + dz*offset, z - dx*offset, .97f))
                    return false;
            }
            return true;
        }
    }
}
