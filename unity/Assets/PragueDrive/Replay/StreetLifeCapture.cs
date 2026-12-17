using System;

namespace PragueDrive.LookBack
{
    /// <summary>
    /// Stages the crowd's final drawn poses into a <see cref="StreetLifeTape"/>.
    /// Read-only: it copies values the crowd has already solved for drawing.
    /// </summary>
    internal static class StreetLifeCapture
    {
        // A 130 m envelope around the mapped resident routes, including the
        // waiting paths, counted at most 63 people across a district grid.
        public static StreetLifeTape Tape(int residents) =>
            new StreetLifeTape(Math.Max(1, Math.Min(64, residents)), residents, Stride.Bind.Length);

        /// <summary>Call after the pose is final (gait and attention applied), before drawing.</summary>
        public static void Stage(StreetLifeTape tape, int index, StreetLife.Resident person, Stride pose, int umbrellaStyle)
        {
            if (tape == null) return;
            tape.Stage(index, person.DistanceSquared, person.Batch, umbrellaStyle, Umbrellas.Visible(pose.UmbrellaArm), pose.UmbrellaOpen,
                pose.Origin, pose.Rotation, pose.Scale, pose.UmbrellaGrip, pose.UmbrellaRotation);
            var joints = pose.Joints;
            for (int j = 0; j < joints.Length; j++) tape.StageJoint(index, j, joints[j].Point, joints[j].Rotation);
        }
    }
}
