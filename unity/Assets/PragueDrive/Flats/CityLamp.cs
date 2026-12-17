using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    // Bedside wall lamp in the Anděl flat (Tools/Flats/CityLamp). Its rocker
    // switch is on the bedroom face of the partition by the opening. Values
    // are in the flat's local frame from layout.py and must match lamp.py.
    // State lasts for the session, like FlatPlan.Lamp and FlatPlan.Ceiling.
    internal sealed class CityLamp
    {
        internal const float SwitchX = -1.32f, SwitchZ = 5.30f, Partition = 5.28f, Reach = 1.43f;
        internal const float BulbX = -1.93f, BulbY = 1.42f, BulbZ = 8.545f, Zone = 5.12f;
        readonly FlatPlan plan;
        readonly Vector2 switchAt;
        // xyz: bulb in district metres. Zone: xy outward, z its offset, so
        // local depth = Zone.z - dot(p.xz, Zone.xy). Both fixed per flat.
        internal readonly Vector4 Bulb, ZonePlane;
        internal bool On { get; private set; }

        internal CityLamp(FlatPlan city)
        {
            plan = city;
            switchAt = city.At(SwitchX, SwitchZ);
            var bulb = city.At(BulbX, BulbZ);
            Bulb = new Vector4(bulb.X, city.FloorY + BulbY, bulb.Y, 0);
            ZonePlane = new Vector4(city.Outward.X, city.Outward.Y, Vector2.Dot(city.Door, city.Outward), Zone);
        }

        // Local depth into the flat of a district position.
        internal float Depth(float x, float z) => -Vector2.Dot(new Vector2(x, z) - plan.Door, plan.Outward);

        // The switch owns E when the visitor stands on the bedroom side of
        // the partition, within the usual reach, and is closer to it than to
        // any other interaction point of the flat. No allocation.
        internal bool Owns(FlatPlan inside)
        {
            if (inside != plan) return false;
            var w = plan.Walker;
            if (!w.Active || w.GroundY <= plan.FloorY - .01f) return false;
            var at = new Vector2(w.X, w.Z);
            if (Depth(w.X, w.Z) <= Partition) return false;
            float mine = Vector2.DistanceSquared(at, switchAt);
            if (mine > Reach * Reach) return false;
            foreach (var place in plan.Places)
                if (Vector2.DistanceSquared(at, place.Value) < mine) return false;
            return true;
        }

        internal string Prompt => On ? "E    Switch off the bedside lamp" : "E    Switch on the bedside lamp";

        internal string Toggle()
        {
            On = !On;
            return On ? "Bedside lamp on" : "Bedside lamp off";
        }

        // Shader global for the current visit. Zero outside this flat.
        internal Vector4 Light(FlatPlan inside) =>
            inside == plan && On ? new Vector4(Bulb.X, Bulb.Y, Bulb.Z, 1) : Vector4.Zero;
    }
}
