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

    // The automatic swing after stepping out is brief. On foot E holds the
    // door open for inspection. A parked GT can have just one active door.
    internal struct GtDoorMotion
    {
        const float Minimum = .1f;
        const float HoldTime = .75f;
        float hold;
        public float Open { get; private set; }
        public bool Right { get; private set; }
        public bool Held { get; private set; }
        public bool Active => Open > 0 || hold > 0 || Held;

        public void StepOut(bool right, float room)
        {
            this = default;
            Right = right;
            if (room >= Minimum) hold = HoldTime;
        }

        public bool Toggle(bool right, float room)
        {
            if (Held && Right == right)
            {
                Held = false;
                return true;
            }
            if (!(room >= Minimum)) return false;
            if (right != Right) Open = 0;
            Right = right;
            Held = true;
            hold = 0;
            return true;
        }

        public void Step(float dt, bool beside, float room)
        {
            if (!(dt > 0)) return; // Freeze the pose when there is no simulation step.
            room = GtDoorSwing.Clamp(room);
            if (!beside || room < Minimum)
            {
                Held = false;
                hold = 0;
            }
            float swing = Math.Min(dt, hold);
            hold -= swing;
            // Do not chase someone with the door. A person or a passing
            // vehicle may invalidate part of the swept arc in a single step.
            float opening = Held ? dt : swing;
            Open = Math.Min(room, Open + opening * 1.85f);
            Open = Math.Max(0, Open - (dt - opening) * 2.7f);
        }
    }
}
