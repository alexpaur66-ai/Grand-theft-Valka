using System;
using System.Numerics;

namespace PragueDrive
{
    // Wet-state binding for the player saloon's windscreen (tasks 428–430).
    // Same crank as the GT and crossover (WiperDrive) and the same glass
    // shader (PragueRainGlass.hlsl), which picks the saloon arc set when the
    // fourth wipe component is 2. Pure System.Numerics: the Unity side copies
    // the two vectors into a MaterialPropertyBlock and the poses into the four
    // mount transforms (spindleL/R, bladeL/R) under the body.
    sealed class SaloonWetScreen
    {
        public const float PaneFlag = 2f;
        readonly WiperDrive drive = new WiperDrive();
        float displayed = -1;

        public WiperDrive Drive => drive;
        public float Speed => drive.SignedSpeed;

        // A vehicle swap or reset passes restart = true: the crank parks and
        // forgets earlier strokes, so the glass never shows another car's wipe.
        public void Step(float intensity, float driveTime, float speed, bool restart = false) =>
            drive.Step(intensity, driveTime, speed, restart);

        // True when the mounts must move this frame.
        public bool PoseChanged()
        {
            if (displayed == drive.Sweep) return false;
            displayed = drive.Sweep;
            return true;
        }

        public void Pose(bool driver, out Vector3 pivot, out Quaternion spindle, out Vector3 hinge, out Quaternion blade) =>
            SaloonWipers.Pose(driver, drive.Sweep, out pivot, out spindle, out hinge, out blade);

        // False means clear the property block: out of the seat or dry. The
        // shader then returns the glass untouched (rain == 0 path).
        public bool Uniforms(bool seated, out Vector4 glass, out Vector4 wipe)
        {
            glass = wipe = Vector4.Zero;
            if (!seated || drive.Rain < .02f) return false;
            glass = new Vector4(drive.Rain, drive.AirSpeed, drive.Time, drive.Creep);
            wipe = new Vector4(drive.StrokeStart, drive.PreviousStroke, WiperDrive.Stroke, PaneFlag);
            return true;
        }
    }
}
