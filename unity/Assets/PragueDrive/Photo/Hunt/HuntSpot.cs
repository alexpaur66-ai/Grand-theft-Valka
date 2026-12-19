using System.Numerics;

namespace PragueDrive
{
    // One hidden detail. Positions are game metres (+X east, +Y up, +Z north).
    // Target is the middle of the detail's baked geometry; Stand is the
    // walkable eye that Tools/Photo/Hunt searched for it. Status is "seen" when
    // a source gives the thing's own position and "estimated" when the game
    // places it near a source's position.
    internal sealed class HuntSpot
    {
        internal readonly string Id, Title, Hint, District, Status, Source;
        internal readonly Vector3 Target, Stand;
        internal readonly float MinDistance, MaxDistance, FaceDegrees, FaceTolerance;

        internal HuntSpot(string id, string title, string hint, string district, string status, string source,
            float tx, float ty, float tz, float ex, float ey, float ez,
            float min, float max, float face, float tolerance)
        {
            Id = id; Title = title; Hint = hint; District = district; Status = status; Source = source;
            Target = new Vector3(tx, ty, tz);
            Stand = new Vector3(ex, ey, ez);
            MinDistance = min; MaxDistance = max; FaceDegrees = face; FaceTolerance = tolerance;
        }
    }
}
