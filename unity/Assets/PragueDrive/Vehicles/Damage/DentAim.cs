using System;

namespace PragueDrive
{
    // Where on the body a hit lands. The driving model resolves contacts in
    // two dimensions and does not report a contact point, so the point is
    // read from the way the car was moving just before the hit: a ray from
    // the middle of the body's footprint along that motion meets the hull
    // rectangle, and the face it meets is the one that is pushed in.
    // Measured: nothing; the contact point is an estimate.
    public static class DentAim
    {
        /// <summary>Slower than this (m/s) the direction of travel is too uncertain to aim a dent.</summary>
        public const float MinSpeed = .8f;

        /// <summary>
        /// Velocity is in body axes (right, forward, m/s). Bounds are the body mesh bounds in local space.
        /// Returns false when the car was too slow or the input is not finite.
        /// </summary>
        public static bool Aim(float velRight, float velForward,
            float minX, float maxX, float minY, float maxY, float minZ, float maxZ,
            out float px, out float py, out float pz, out float dx, out float dy, out float dz)
        {
            px = py = pz = dx = dy = dz = 0f;
            if (float.IsNaN(velRight) || float.IsNaN(velForward) || float.IsInfinity(velRight) || float.IsInfinity(velForward)) return false;
            if (velRight * velRight + velForward * velForward < MinSpeed * MinSpeed) return false;
            float cx = (minX + maxX) * .5f, cz = (minZ + maxZ) * .5f;
            float hw = (maxX - minX) * .5f, hl = (maxZ - minZ) * .5f;
            if (!(hw > 0) || !(hl > 0)) return false;
            float ax = Math.Abs(velRight), az = Math.Abs(velForward);
            // Fraction of the way to each face along the ray.
            float tx = ax > 1e-6f ? hw / ax : float.MaxValue, tz = az > 1e-6f ? hl / az : float.MaxValue;
            float t = Math.Min(tx, tz);
            px = cx + velRight * t;
            pz = cz + velForward * t;
            py = (minY + maxY) * .5f;
            if (tx < tz) dx = velRight > 0 ? -1f : 1f;
            else dz = velForward > 0 ? -1f : 1f;
            return true;
        }
    }
}
