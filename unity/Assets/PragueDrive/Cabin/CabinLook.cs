using System;

namespace PragueDrive
{
    // Angles relative to the driver's normal sightline. Positive pitch looks down.
    struct CabinLook
    {
        public const float FieldOfView = 68f;
        public float Yaw { get; private set; }
        public float Pitch { get; private set; }

        bool dragging;
        float x, y, releaseYaw, releasePitch, elapsed;

        // Keep the frozen direction but discard mouse movement in another view.
        public void CancelDrag() => dragging = false;

        public void Step(float dt, bool held, float mouseX, float mouseY, int width, float aspect)
        {
            if (held)
            {
                if (dragging)
                {
                    float scale = 200f / Math.Max(width, 320);
                    Yaw += (mouseX - x) * scale;
                    Pitch = Math.Clamp(Pitch - (mouseY - y) * scale, -8f, 5f);
                }
                x = mouseX;
                y = mouseY;
                elapsed = 0;
            }
            else if (Yaw != 0 || Pitch != 0)
            {
                // Ease away from rest and settle exactly on the original pose.
                if (elapsed == 0)
                {
                    releaseYaw = Yaw;
                    releasePitch = Pitch;
                }
                elapsed += dt;
                float t = Math.Min(1, elapsed / .48f);
                float remaining = 1 - t * t * (3 - 2 * t);
                Yaw = releaseYaw * remaining;
                Pitch = releasePitch * remaining;
            }
            dragging = held;

            // Wide screens already show more of the side windows. Keep the
            // outer horizontal ray forward of the ends of the door trim.
            if (Yaw != 0)
            {
                double halfWidth = aspect * Math.Tan(FieldOfView * Math.PI / 360);
                float limit = Math.Min(40, 90 - (float)(Math.Atan(halfWidth) * 180 / Math.PI));
                Yaw = Math.Clamp(Yaw, -limit, limit);
            }
        }
    }
}
