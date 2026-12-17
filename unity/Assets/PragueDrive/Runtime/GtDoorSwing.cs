using System;

namespace PragueDrive
{
    // Exterior swing of the GT's two doors. Tools/Car/doors.mjs cuts each door
    // out along its shut lines and stores it relative to a vertical hinge at
    // the foot of the A-pillar. Unity metres, +X right, +Y up, +Z forward.
    static class GtDoorSwing
    {
        // Must match HINGE and MAX_OPEN in Tools/Car/doors.mjs (see doors.json).
        public const float HingeX = .87f, HingeZ = .881f, MaxAngle = 60;

        // Normalized opening: 0 shut, 1 fully open. NaN stays shut.
        public static float Clamp(float open) => open > 0 ? Math.Min(open, 1) : 0;

        // Degrees about +Y. Unity turns +Z toward +X for a positive angle, so the
        // left door's trailing edge swings to -X and the right door's to +X.
        public static float Yaw(bool right, float open) => (right ? -MaxAngle : MaxAngle) * Clamp(open);

        public static float SideX(bool right) => right ? HingeX : -HingeX;

        // Car-frame X and Z of a hinge-relative door point at this opening.
        public static (float X, float Z) Swing(bool right, float open, float x, float z)
        {
            float a = Yaw(right, open) * MathF.PI / 180, c = MathF.Cos(a), s = MathF.Sin(a);
            return (SideX(right) + x * c + z * s, HingeZ - x * s + z * c);
        }
    }
}
