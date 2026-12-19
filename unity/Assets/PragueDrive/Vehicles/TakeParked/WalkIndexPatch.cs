using System;
using System.Collections.Generic;
using System.Reflection;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>
    /// WalkModel indexes the static obstacles once, privately. Packet 5 may
    /// not edit Walking/, so this updates that index by reflection: remove
    /// a taken car's box, add the box of the car the player left behind.
    /// Checks/TakeParked fails if WalkModel's index changes shape. A small
    /// internal WalkModel method would replace this once Walking/ is free.
    /// </summary>
    public static class WalkIndexPatch
    {
        const BindingFlags Private = BindingFlags.Instance | BindingFlags.NonPublic;
        static readonly FieldInfo Cells = typeof(WalkModel).GetField("cells", Private);
        static readonly FieldInfo CellSizeField = typeof(WalkModel).GetField("CellSize", BindingFlags.Static | BindingFlags.NonPublic);
        /// <summary>Covers WalkModel's own margin (Reach + Half = 1.63 m) with room to spare.</summary>
        const float Margin = 2.5f;

        public static bool Available => Cells?.FieldType == typeof(Dictionary<(int, int), List<DriveObstacle>>) &&
                                        CellSizeField?.IsLiteral == true && CellSizeField.FieldType == typeof(float);

        static Dictionary<(int, int), List<DriveObstacle>> Index(WalkModel walk) =>
            Available && walk != null ? (Dictionary<(int, int), List<DriveObstacle>>)Cells.GetValue(walk) : null;

        static bool Same(in DriveObstacle a, in DriveObstacle b) =>
            a.X == b.X && a.Z == b.Z && a.HalfWidth == b.HalfWidth && a.HalfLength == b.HalfLength && a.S == b.S && a.C == b.C;

        /// <summary>Remove every indexed copy of the box. Returns how many were removed.</summary>
        public static int Remove(WalkModel walk, DriveObstacle box)
        {
            var cells = Index(walk);
            if (cells == null) return 0;
            int removed = 0;
            foreach (var list in cells.Values)
                removed += list.RemoveAll(b => Same(in b, in box));
            return removed;
        }

        /// <summary>Index the box in every cell its padded extent touches.</summary>
        public static bool Add(WalkModel walk, DriveObstacle box)
        {
            var cells = Index(walk);
            if (cells == null || box.HalfWidth <= 0 || box.HalfLength <= 0) return false;
            float size = (float)CellSizeField.GetRawConstantValue();
            float dx = Margin + Abs(box.C) * box.HalfWidth + Abs(box.S) * box.HalfLength;
            float dz = Margin + Abs(box.S) * box.HalfWidth + Abs(box.C) * box.HalfLength;
            for (int x = (int)Floor((box.X - dx) / size); x <= (int)Floor((box.X + dx) / size); x++)
            for (int z = (int)Floor((box.Z - dz) / size); z <= (int)Floor((box.Z + dz) / size); z++)
            {
                if (!cells.TryGetValue((x, z), out var list)) cells.Add((x, z), list = new List<DriveObstacle>());
                list.Add(box);
            }
            return true;
        }
    }
}
