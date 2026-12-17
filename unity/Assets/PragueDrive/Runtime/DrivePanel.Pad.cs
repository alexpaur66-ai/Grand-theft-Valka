namespace PragueDrive
{
    sealed partial class DrivePanel
    {
        static readonly string[] PadDrivingKeys = {
            "LEFT STICK", "Steer",
            "RT   LT", "Accelerate and brake",
            "B   X", "Handbrake and recover",
            "Y   LB", "Camera and replay",
            "D-PAD DOWN", "Get out when stopped",
            "VIEW", "Photo mode",
            "MENU", "Pause and open the map"
        };

        static readonly string[] PadWalkingKeys = {
            "LEFT STICK", "Walk and strafe",
            "L3", "Toggle sprint while moving",
            "RIGHT STICK", "Look around",
            "A", "Interact or board the tram",
            "Y", "Get in at a clear door",
            "VIEW", "Photo mode",
            "MENU", "Pause and open the map",
            "Y IN MAP", "Plan the walk back to the parked car"
        };

        static readonly string[] PadSeatedKeys = {
            "RIGHT STICK", "Look around",
            "LEFT STICK", "Push to stand up",
            "A   B   Y", "Stand up",
            "VIEW", "Photo mode",
            "MENU", "Pause and open the map"
        };

        static readonly string[] PadIndoorKeys = {
            "LEFT STICK", "Walk and strafe",
            "RIGHT STICK", "Look around",
            "A", "Interact or leave at the door",
            "X", "Choose a print at a counter or frame",
            "B", "Close a print view or cancel a choice",
            "RB   LB", "Next choice or music track",
            "VIEW", "Photo mode",
            "MENU", "Pause and open the map"
        };

        static readonly string[] PadTramKeys = {
            "RIGHT STICK", "Look around",
            "A", "Request a stop or step off",
            "RB", "Change seat",
            "VIEW", "Photo through the window",
            "MENU", "Pause and open the map"
        };

        static string[] PadKeys(PragueGame game) => game.OnTram ? PadTramKeys : game.OnBench ? PadSeatedKeys
            : game.Indoors ? PadIndoorKeys : game.OnFoot ? PadWalkingKeys : PadDrivingKeys;
    }
}
