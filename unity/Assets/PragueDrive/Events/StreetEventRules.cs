using static System.MathF;

namespace PragueDrive
{
    internal enum StreetEventKind { VanUnloading, Busker, DogWalker, DroppedBags, ParkingSwap }

    // The rules of the little street events, without Unity. Every number is a
    // game design value, not a measurement: how often, how far away, how long.
    internal static class StreetEventRules
    {
        // Time between the end of one event and the start of the next, and the
        // wait before the first one after the game goes live.
        internal const float FirstDelay = 60f, IntervalMin = 150f, IntervalMax = 300f;
        // Try again soon after a failed placement; wait longer after the player
        // went indoors or onto a tram.
        internal const float RetryDelay = 6f, PauseDelay = 20f;
        // Where an event may start, in metres from the player in a straight line.
        internal const float MinDistance = 45f, MaxDistance = 220f;
        // A spot is out of sight when it is more than HalfView degrees off the
        // camera heading, or at least FarClear metres away.
        internal const float HalfView = 60f, FarClear = 170f;
        // A finished event only vanishes while out of sight or this far away.
        internal const float VanishDistance = 120f;
        // An event may never outlast this, and one that the player left far
        // behind ends at once.
        internal const float MaxAlive = 90f, GoneDistance = 350f;
        // Time a vehicle of one event may stand in the carriageway.
        internal const float RoadLimit = 40f;
        // New events keep this far (metres) from the last SpacingMemory spots.
        internal const float MinSpacing = 150f;
        internal const int SpacingMemory = 4;
        // The player must be this close (metres) to the route for events to be placed.
        internal const float RouteReach = 80f;
        // Keep this far (metres of route) from both ends: vehicles drive off along it.
        internal const float EdgeMargin = 100f;
        // One event at a time.
        internal const int Cap = 1;
        internal const int Tries = 24;

        // Seconds of script. Each event ends by itself at this time.
        internal static float Duration(StreetEventKind kind)
        {
            switch (kind)
            {
                case StreetEventKind.VanUnloading: return 34f;
                case StreetEventKind.Busker: return 58f;
                case StreetEventKind.DogWalker: return 40f;
                case StreetEventKind.DroppedBags: return 34f;
                default: return 28f;
            }
        }

        internal static float Weight(StreetEventKind kind)
        {
            switch (kind)
            {
                case StreetEventKind.DogWalker: return 1.3f;
                case StreetEventKind.ParkingSwap: return .8f;
                default: return 1f;
            }
        }

        internal static string Name(StreetEventKind kind)
        {
            switch (kind)
            {
                case StreetEventKind.VanUnloading: return "Van unloading";
                case StreetEventKind.Busker: return "Busker";
                case StreetEventKind.DogWalker: return "Dog walker";
                case StreetEventKind.DroppedBags: return "Dropped shopping";
                default: return "Parking space swap";
            }
        }

        // Degrees between where the camera looks (yaw clockwise from +Z) and the
        // direction from the camera to the point.
        internal static float OffAxis(float camX, float camZ, float camYaw, float x, float z)
        {
            float dx = x - camX, dz = z - camZ;
            if (dx * dx + dz * dz < .0001f) return 0;
            float to = Atan2(dx, dz) * (180 / PI);
            float diff = Abs(to - camYaw) % 360;
            return diff > 180 ? 360 - diff : diff;
        }

        internal static bool Hidden(float camX, float camZ, float camYaw, float halfView, float x, float z)
        {
            float dx = x - camX, dz = z - camZ;
            if (dx * dx + dz * dz >= FarClear * FarClear) return true;
            return OffAxis(camX, camZ, camYaw, x, z) > halfView;
        }

        internal static bool Vanishable(float camX, float camZ, float camYaw, float halfView, float x, float z)
        {
            float dx = x - camX, dz = z - camZ;
            return dx * dx + dz * dz >= VanishDistance * VanishDistance ||
                   OffAxis(camX, camZ, camYaw, x, z) > halfView;
        }
    }
}
