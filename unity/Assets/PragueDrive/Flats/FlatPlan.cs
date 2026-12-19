using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    // Geometry, approach and furniture contact share the same local frame.
    // The local Z axis leads into the house. Distances are in metres.
    internal sealed class FlatPlan
    {
        internal const string PrintShop = "PrintShop", Cafe = "Cafe";
        internal readonly string Key;
        internal readonly Vector2 Door, Outward, Arrival;
        internal readonly float ApproachY, FloorY, Yaw, ArrivalYaw;
        internal readonly WalkModel Walker;
        internal readonly List<DriveObstacle> Walls = new List<DriveObstacle>();
        internal readonly Dictionary<string, Vector2> Places = new Dictionary<string, Vector2>();
        readonly List<DriveObstacle> rugs = new List<DriveObstacle>();
        internal bool Ceiling = true, Lamp = true;
        internal string Name => Key == "Hill" ? "Na Konvářce" : Key == Cafe ? "Plzeňská" : "Anděl";
        internal string Title => Key switch
        {
            "Hill" => "The garden flat",
            PrintShop => "Fotografie",
            Cafe => "Kavárna",
            _ => "The photographer’s flat"
        };

        public FlatPlan(string key, string plan)
        {
            if (key != "Hill" && key != "City" && key != PrintShop && key != Cafe) throw new ArgumentException(nameof(key));
            Key = key;
            var rows = plan.Split(new[] { '\n', '\r' }, StringSplitOptions.RemoveEmptyEntries);
            if (rows.Length == 0) throw new InvalidDataException("Missing apartment layout");
            var door = rows[0].Split(',');
            if (door.Length != 11 || door[0] != "door" || door[1] != key)
                throw new InvalidDataException("Wrong apartment layout for " + key);
            Door = new Vector2(Read(door[2]), Read(door[3]));
            Outward = new Vector2(Read(door[4]), Read(door[5]));
            if (Abs(Outward.LengthSquared()-1) > .00001f)
                throw new InvalidDataException("Invalid entrance direction");
            Outward = Vector2.Normalize(Outward);
            ApproachY = Read(door[6]);
            FloorY = Read(door[7]);
            Yaw = Atan2(-Outward.X, -Outward.Y) * (180 / PI);
            Arrival = At(Read(door[8]), Read(door[9]));
            ArrivalYaw = Yaw + Read(door[10]);
            var levels = new List<(DriveObstacle, float)>();
            float low = FloorY;
            for (int i = 1; i < rows.Length; ++i)
            {
                var f = rows[i].Split(',');
                switch (f[0])
                {
                    case "rug" when f.Length == 5:
                        rugs.Add(Box(f, 1, 0));
                        break;
                    case "block" when f.Length == 7:
                        Walls.Add(Box(f, 2, Read(f[6])));
                        break;
                    case "tread" when f.Length == 6:
                        float height = FloorY + Read(f[5]);
                        levels.Add((Box(f, 1, 0), height));
                        low = Min(low, height);
                        break;
                    case "use" when f.Length == 4:
                        Places.Add(f[1], At(Read(f[2]), Read(f[3])));
                        break;
                    default: throw new InvalidDataException("Invalid apartment row " + i);
                }
            }
            if (!Places.ContainsKey("exit") || Walls.Count < 4)
                throw new InvalidDataException("Missing apartment walls or exit");
            if (Key == PrintShop && (!Places.ContainsKey("counter") || !Places.ContainsKey("print") ||
                                    !Places.ContainsKey("lamp") || !Places.ContainsKey("cameras")))
                throw new InvalidDataException("Missing Fotografie interaction point");
            if (Key == Cafe && (!Places.ContainsKey("counter") || !Places.ContainsKey("pickup") ||
                                !Places.ContainsKey("table0")))
                throw new InvalidDataException("Missing café interaction point");
            Walker = new WalkModel(low, Walls.ToArray(), levels.ToArray());
        }

        static float Read(string field)
        {
            if (!float.TryParse(field, NumberStyles.Float, CultureInfo.InvariantCulture, out float value)
                || !(Abs(value) < 4000)) throw new InvalidDataException("Invalid apartment dimension");
            return value;
        }

        DriveObstacle Box(string[] fields, int i, float rotation)
        {
            var p = At(Read(fields[i]), Read(fields[i+1]));
            float w = Read(fields[i+2]), d = Read(fields[i+3]);
            if (w <= 0 || d <= 0) throw new InvalidDataException("Invalid furniture footprint");
            return new DriveObstacle(p.X, p.Y, w*.5f, d*.5f, Yaw + rotation);
        }

        internal Vector2 At(float x, float z)
            => Door + x * new Vector2(-Outward.Y, Outward.X) - z * Outward;

        // Use the woven footprint from the mesh generator. A rug changes
        // contact sound without adding a wall or a step to the walking model.
        internal bool OnRug(float x, float z)
        {
            foreach (var rug in rugs)
            {
                float dx = x - rug.X, dz = z - rug.Z;
                if (Abs(dx*rug.C - dz*rug.S) <= rug.HalfWidth &&
                    Abs(dx*rug.S + dz*rug.C) <= rug.HalfLength) return true;
            }
            return false;
        }

        internal bool AtDoor(float x, float height, float z)
        {
            var leg = new Vector2(x, z) - Door;
            float across = leg.Y*Outward.X - leg.X*Outward.Y;
            float depth = Vector2.Dot(Outward, leg);
            return Abs(height-ApproachY) < .24f && depth >= .1f && depth <= 1.45f && Abs(across) <= .84f;
        }

        internal bool Near(string action, float reach = 1.43f)
        {
            if (!Walker.Active || !Places.TryGetValue(action, out var where)) return false;
            return Vector2.DistanceSquared(where, new Vector2(Walker.X, Walker.Z)) <= reach*reach;
        }
    }

    internal sealed class FlatVisit
    {
        internal readonly FlatPlan Hill, City, Shop, Cafe;
        internal FlatPlan Inside { get; private set; }

        internal FlatVisit(string hill, string city, string shop = null, string cafe = null)
        {
            Hill = new FlatPlan("Hill", hill);
            City = new FlatPlan("City", city);
            if (shop != null) Shop = new FlatPlan(FlatPlan.PrintShop, shop);
            if (cafe != null) Cafe = new FlatPlan(FlatPlan.Cafe, cafe);
        }

        internal FlatPlan AtDoor(WalkModel walker)
        {
            if (Inside != null || !walker.Active) return null;
            if (Hill.AtDoor(walker.X, walker.GroundY, walker.Z)) return Hill;
            if (City.AtDoor(walker.X, walker.GroundY, walker.Z)) return City;
            if (Shop != null && Shop.AtDoor(walker.X, walker.GroundY, walker.Z)) return Shop;
            if (Cafe != null && Cafe.AtDoor(walker.X, walker.GroundY, walker.Z)) return Cafe;
            return null;
        }

        internal bool Enter(WalkModel outside, DriveModel car)
        {
            var plan = AtDoor(outside);
            if (plan == null) return false;
            // Keep the pavement landing reserved in the same pedestrian and
            // traffic simulation. Nobody can move into it during the visit.
            outside.StopAndFace(plan.Yaw + 180);
            plan.Walker.Arrive(car, plan.Arrival, plan.ArrivalYaw);
            Inside = plan;
            return true;
        }

        internal bool CanLeave => Inside != null && Inside.Near("exit", 1.19f) &&
            (Inside != Hill || Inside.Walker.GroundY < Hill.FloorY-.44f);

        // Furniture by the banister is in reach only from the room, never
        // through a stair wall or directly from the entrance.
        internal bool Near(string action) => Inside != null &&
            Inside.Walker.GroundY > Inside.FloorY-.01f && Inside.Near(action);

        internal void Reset()
        {
            Inside?.Walker.Reset();
            Inside = null;
        }
    }
}
