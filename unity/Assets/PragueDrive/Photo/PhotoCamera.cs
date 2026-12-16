using System;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>Per-frame photo controls. Every field is optional: zero or a non-finite value changes nothing.</summary>
    public struct PhotoControls
    {
        /// <summary>Seconds since the previous step. Only limits how fast the lens extends after a wall clears.</summary>
        public float DeltaTime;
        /// <summary>Mouse movement in pixels. Positive X orbits clockwise seen from above; positive Y lowers the lens.</summary>
        public float MouseX, MouseY;
        /// <summary>Change of the requested orbit radius in metres, e.g. from the scroll wheel.</summary>
        public float RadiusChange;
        /// <summary>Change of the focal length in millimetres (full-frame equivalent).</summary>
        public float FocalChange;
        /// <summary>Change of the horizon roll in degrees. Positive leans the camera's up vector to the right.</summary>
        public float RollChange;
        /// <summary>Return to the default composition behind the GT.</summary>
        public bool Reset;
    }

    /// <summary>Where to put the lens, in metres with +X east, +Y up, +Z north.</summary>
    public readonly struct PhotoView
    {
        public readonly float X, Y, Z;
        public readonly float TargetX, TargetY, TargetZ;
        /// <summary>Camera up vector including the horizon roll.</summary>
        public readonly float UpX, UpY, UpZ;
        public readonly float Roll, FieldOfView, FocalLength, FocusDistance;
        /// <summary>True when walls, vehicles, terrain or the district edge moved the lens from the requested orbit.</summary>
        public readonly bool Constrained;
        /// <summary>True when no lens position outside the GT clears the obstacles. The lens holds its last valid place.</summary>
        public readonly bool Enclosed;

        public PhotoView(float x, float y, float z, float tx, float ty, float tz, float ux, float uy, float uz,
                         float roll, float fov, float focal, bool constrained, bool enclosed)
        {
            X = x; Y = y; Z = z;
            TargetX = tx; TargetY = ty; TargetZ = tz;
            UpX = ux; UpY = uy; UpZ = uz;
            Roll = roll; FieldOfView = fov; FocalLength = focal;
            float dx = tx - x, dy = ty - y, dz = tz - z;
            FocusDistance = Sqrt(dx * dx + dy * dy + dz * dz);
            Constrained = constrained;
            Enclosed = enclosed;
        }
    }

    /// <summary>
    /// Orbit camera for a frozen-world photograph of the GT. The world does
    /// not advance, but passing vehicles in the shared SightLine array are
    /// still respected. The lens always lies on the clear part of a straight
    /// line from the car, so it never ends up behind a wall, and it stays above
    /// the baked terrain. Pure C#; no allocations per step.
    /// </summary>
    public sealed class PhotoCamera
    {
        public const float MinRadius = 3.2f, MaxRadius = 14f, DefaultRadius = 6.5f;
        public const float MinPitch = -8f, MaxPitch = 75f, DefaultPitch = 10f;
        public const float MinFocal = 18f, MaxFocal = 135f, DefaultFocal = 35f;
        public const float MaxRoll = 30f;
        /// <summary>Orbit degrees per pixel of mouse movement.</summary>
        public const float DegreesPerPixel = .2f;
        /// <summary>Height of the orbit centre above the GT body position.</summary>
        public const float TargetLift = .9f;
        /// <summary>Extra distance kept from walls beyond SightLine's own padding.</summary>
        public const float LensMargin = .25f;
        /// <summary>Minimum lens height above the terrain and above the sight line to the car.</summary>
        public const float GroundClearance = .45f;
        /// <summary>Metres per second the lens moves back out once a view clears.</summary>
        public const float ExtendRate = 6f;
        /// <summary>Highest lens position above the orbit centre.</summary>
        public const float MaxRise = MaxRadius + 2f;
        const float SensorHeight = 24f, MaxDeltaTime = .25f, MaxPixels = 10000f, Spacing = .5f;
        const float Radians = PI / 180f, Degrees = 180f / PI;

        readonly DistrictGround ground;
        readonly SightLine sight;
        float carX, carY, carZ, heading;
        float orbit, pitch, radius, focal, roll, reach;
        float lastX, lastY, lastZ;
        bool active, held;

        public bool Active => active;
        public float Orbit => orbit;
        public float Pitch => pitch;
        public float RequestedRadius => radius;
        public float Focal => focal;
        public float Roll => roll;

        public PhotoCamera(DistrictGround ground, SightLine sight)
        {
            this.ground = ground ?? throw new ArgumentNullException(nameof(ground));
            this.sight = sight ?? throw new ArgumentNullException(nameof(sight));
        }

        /// <summary>Vertical field of view in degrees for a full-frame focal length.</summary>
        public static float FieldOfViewFor(float focalLength) => 2 * Atan(SensorHeight * .5f / focalLength) * Degrees;

        static bool Finite(float v) => !float.IsNaN(v) && !float.IsInfinity(v);
        static float Clamp(float v, float lo, float hi) => v < lo ? lo : v > hi ? hi : v;
        static float Wrap(float degrees) => degrees - 360f * Floor((degrees + 180f) / 360f);

        /// <summary>Freeze the GT pose. Heading is clockwise from +Z in degrees; Y is the body height.</summary>
        public void Begin(float x, float y, float z, float headingDegrees)
        {
            if (!Finite(x) || !Finite(y) || !Finite(z) || !Finite(headingDegrees))
                throw new ArgumentException("The GT pose must be finite.");
            carX = x; carY = y; carZ = z;
            heading = Wrap(headingDegrees);
            active = true;
            held = false;
            Defaults();
        }

        public void End() => active = false;

        void Defaults()
        {
            orbit = 0;
            pitch = DefaultPitch;
            radius = DefaultRadius;
            focal = DefaultFocal;
            roll = 0;
            reach = -1; // Cut straight to the allowed distance.
        }

        public PhotoView Step(in PhotoControls c)
        {
            if (!active) throw new InvalidOperationException("Call Begin with the GT pose first.");
            if (c.Reset) Defaults();
            if (Finite(c.MouseX)) orbit = Wrap(orbit + Clamp(c.MouseX, -MaxPixels, MaxPixels) * DegreesPerPixel);
            if (Finite(c.MouseY)) pitch = Clamp(pitch - Clamp(c.MouseY, -MaxPixels, MaxPixels) * DegreesPerPixel, MinPitch, MaxPitch);
            if (Finite(c.RadiusChange)) radius = Clamp(radius + c.RadiusChange, MinRadius, MaxRadius);
            if (Finite(c.FocalChange)) focal = Clamp(focal + c.FocalChange, MinFocal, MaxFocal);
            if (Finite(c.RollChange)) roll = Clamp(roll + c.RollChange, -MaxRoll, MaxRoll);
            float dt = Finite(c.DeltaTime) ? Clamp(c.DeltaTime, 0, MaxDeltaTime) : 0;

            float tx = carX, ty = carY + TargetLift, tz = carZ;
            float azimuth = (heading + 180f + orbit) * Radians;
            float dirX = Sin(azimuth), dirZ = Cos(azimuth);
            float p = pitch * Radians;
            float wantReach = radius * Cos(p), wantRise = radius * Sin(p);

            float x, y, z;
            bool enclosed = sight.Fraction(tx, tz, tx, tz) == 0;
            if (enclosed)
            {
                // The car sits inside a mapped solid. Hold the last valid lens
                // rather than search for a spot on the far side of a wall.
                if (!held)
                {
                    lastX = tx; lastZ = tz;
                    lastY = sight.CameraY(tx, ty, tz, tx, ty + MinRadius, tz);
                    held = true;
                }
                x = lastX; y = lastY; z = lastZ;
                return Compose(x, y, z, tx, ty, tz, true, true);
            }

            float allowed = Allowed(tx, tz, dirX, dirZ, wantReach, wantRise);
            reach = reach < 0 ? allowed : Min(allowed, reach + ExtendRate * dt);
            float h = Max(0, reach), needed;
            for (int attempt = 0; ; ++attempt)
            {
                needed = Terrain(tx, ty, tz, dirX, dirZ, h);
                if (needed <= MaxRise || attempt >= 16 || h <= 0) break;
                h = h < .05f ? 0 : h * .7f; // A ridge in the way: come closer instead of flying up.
                reach = h;
            }
            float rise = Max(wantRise, needed);
            // Pulled in close: rise over the roof so the lens stays outside the GT.
            // Only a shortened arm or raised line of sight can reduce the
            // requested distance. Trig rounding at MinRadius must not flip
            // a clear negative pitch to its positive mirror.
            if ((h < wantReach || rise > wantRise) && h * h + rise * rise < MinRadius * MinRadius)
                rise = Sqrt(MinRadius * MinRadius - h * h);
            rise = Min(rise, MaxRise);
            x = tx + dirX * h;
            z = tz + dirZ * h;
            // The requested minimum radius yields to a low canopy. The
            // cap still leaves the lens above the GT when parked close in.
            y = sight.CameraY(tx, ty, tz, x, ty + rise, z);
            bool lowered = y < ty + rise;
            lastX = x; lastY = y; lastZ = z; held = true;
            bool constrained = lowered || Abs(h - wantReach) > .01f || Abs(rise - wantRise) > .01f;
            return Compose(x, y, z, tx, ty, tz, constrained, false);
        }

        // Horizontal distance from the car that is clear of walls, parked and
        // passing vehicles, and stays over baked terrain.
        float Allowed(float tx, float tz, float dirX, float dirZ, float want, float rise)
        {
            if (want <= 0) return 0;
            // Probe past the lens so it keeps the margin from a wall it does not reach.
            float probe = want + LensMargin;
            float fraction = sight.CameraFraction(tx, carY + TargetLift, tz,
                tx + dirX * probe, carY + TargetLift + rise, tz + dirZ * probe);
            float clear = fraction >= 1 ? want : Clamp(fraction * probe - LensMargin, 0, want);
            if (ground.Contains(tx, tz))
            {
                for (float s = Spacing; s < clear + Spacing; s += Spacing)
                {
                    float d = Min(s, clear);
                    if (!ground.Contains(tx + dirX * d, tz + dirZ * d))
                    {
                        clear = Max(0, d - Spacing - LensMargin);
                        break;
                    }
                }
            }
            return clear;
        }

        // Lowest rise above the target that keeps the lens and the straight
        // line to the car above the terrain.
        float Terrain(float tx, float ty, float tz, float dirX, float dirZ, float h)
        {
            float needed = ground.Sample(tx + dirX * h, tz + dirZ * h).Height + GroundClearance - ty;
            // Ignore the first metre: it is under the GT itself.
            for (float s = 1f; s < h; s += Spacing)
            {
                float t = s / h;
                float g = ground.Sample(tx + dirX * s, tz + dirZ * s).Height + GroundClearance - ty;
                needed = Max(needed, g / t);
            }
            return needed;
        }

        PhotoView Compose(float x, float y, float z, float tx, float ty, float tz, bool constrained, bool enclosed)
        {
            // Horizontal look direction follows the orbit even when the lens
            // is directly above the car.
            float azimuth = (heading + 180f + orbit) * Radians;
            float fx = -Sin(azimuth), fz = -Cos(azimuth);
            float hx = tx - x, hz = tz - z, flat = Sqrt(hx * hx + hz * hz);
            if (flat > 1e-4f) { fx = hx / flat; fz = hz / flat; }
            float elevation = Atan2(ty - y, flat);
            // Up without roll lies in the vertical plane through the view.
            float se = Sin(elevation), ce = Cos(elevation);
            float ux = -fx * se, uy = ce, uz = -fz * se;
            float rx = fz, rz = -fx; // Horizontal right of the view.
            float r = roll * Radians, cr = Cos(r), sr = Sin(r);
            return new PhotoView(x, y, z, tx, ty, tz, ux * cr + rx * sr, uy * cr, uz * cr + rz * sr,
                                 roll, FieldOfViewFor(focal), focal, constrained, enclosed);
        }
    }
}
