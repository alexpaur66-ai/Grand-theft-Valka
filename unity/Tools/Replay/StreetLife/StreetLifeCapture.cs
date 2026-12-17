namespace PragueDrive.LookBack
{
    /// <summary>
    /// Stages the crowd's final drawn poses into a <see cref="StreetLifeTape"/>.
    /// Read-only: it copies values the crowd has already solved for drawing.
    /// </summary>
    internal static class StreetLifeCapture
    {
        /// <summary>Eight people, a 12-second window, thinned to 30 Hz.</summary>
        public static StreetLifeTape Tape(int residents, int slots = 8, double windowSeconds = 12, double rateHz = 30) =>
            new StreetLifeTape(slots, residents, Stride.Bind.Length, windowSeconds, rateHz);

        /// <summary>Call after the pose is final (gait and attention applied), before drawing.</summary>
        public static void Stage(StreetLifeTape tape, int index, StreetLife.Resident person, Stride pose, int umbrellaStyle)
        {
            if (tape == null) return;
            tape.Stage(index, person.DistanceSquared, person.Batch, umbrellaStyle, pose.UmbrellaArm, pose.UmbrellaOpen,
                pose.Origin, pose.Rotation, pose.Scale, pose.UmbrellaGrip, pose.UmbrellaRotation);
            var joints = pose.Joints;
            for (int j = 0; j < joints.Length; j++) tape.StageJoint(index, j, joints[j].Point, joints[j].Rotation);
        }
    }
}
