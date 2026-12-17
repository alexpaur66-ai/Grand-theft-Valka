using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    // Mouth and axis from Tools/Smichov/HillGarage/site.json. The approach sits
    // on the street side of the threshold so Wayfinding stops outside the bay.
    internal static class HillGarage
    {
        internal const string Name = "Pod Děvínem · Garage";
        internal const float OutwardYaw = -9.4435f;
        internal const string DoorRoom = "Pull out and line up 35 cm off-centre";
        internal static readonly Vector2 Mouth = new(-151.3875f, -1786.5205f);
        static readonly Vector2 Outward = new(Sin(OutwardYaw * PI / 180), Cos(OutwardYaw * PI / 180));
        static readonly Vector2 Across = new(Outward.Y, -Outward.X);
        internal static readonly Vector2 Approach = At(0, 4.15f);

        internal static Vector2 At(float offset, float depth) => Mouth + Across * offset + Outward * depth;

        internal static (float X, float Z)? ApproachFor(string name) => name == Name ? (Approach.X, Approach.Y) : null;

        static (float offset, float depth) Local(float x, float z)
        {
            var delta = new Vector2(x, z) - Mouth;
            return (Abs(Vector2.Dot(delta, Across)), Vector2.Dot(delta, Outward));
        }

        internal static bool AtEntrance(float x, float z)
        {
            var (offset, depth) = Local(x, z);
            return offset < 1.45f && depth > -5.8f && depth < .7f;
        }

        internal static string DriveHint(DriveModel car, bool hasExit)
        {
            var (offset, depth) = Local(car.X, car.Z);
            if (offset > 11 || depth > 9 || depth < -5.8f) return null;
            if (depth > -1 || offset > 1.45f)
                return "Shift   Slow manoeuvres    /    Pull in or back in";
            // A real exit takes priority over the nominal guide stripe. Current
            // obstacles may close either side of an otherwise good parking pose.
            if (hasExit && depth <= -2.9f) return "F    Get out through the clear door";
            if (Abs(IEEERemainder(car.Yaw - OutwardYaw, 180)) > 2)
                return "Straighten the car in the opening";
            bool doorRoom = offset >= .34f && offset <= .40f;
            if (depth > -2.98f)
                return doorRoom ? "Ease farther into the bay" : "Aim 35 cm off-centre to leave room for a door";
            if (!doorRoom) return DoorRoom;
            if (depth < -3.8f) return "Move slightly toward the opening";
            return car.BodySpeed <= DriveModel.Stopped ? DoorRoom : "Space    Stop to get out";
        }
    }
}
