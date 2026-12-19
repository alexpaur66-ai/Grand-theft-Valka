namespace PragueDrive
{
    // Feature switch and listener lookup for the passage echo. The mixer hook
    // (Tools/Soundscape/Passages/hook.diff) calls PassageDepthAt once per game
    // frame; it is held back because DriveSound and DriveSynth belong to #398.
    public sealed partial class PragueGame
    {
        // Off-switch. Smoke and batch runs read the same flag.
        public static bool PassageEchoEnabled = true;

        internal static float PassageDepthAt(float x, float z) =>
            PassageEchoEnabled ? PassageField.DepthAt(x, z) : 0;
    }
}
