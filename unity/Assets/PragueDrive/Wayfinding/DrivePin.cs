using System.Collections.Generic;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>One destination for the district map. The line follows only Wayfinding roads.</summary>
    public sealed class DrivePin
    {
        const float SnapMetres = 15;
        readonly Wayfinding roads;
        readonly List<(float X, float Z)> line = new(384);
        bool connected;
        (float X, float Z)? approach;
        float lastX, lastZ;

        public bool Active { get; private set; }
        public bool Routed => line.Count > 0;
        public bool Arrived { get; private set; }
        public bool Snapped { get; private set; }
        public float X { get; private set; }
        public float Z { get; private set; }
        public float Metres { get; private set; }
        public string Name { get; private set; } = "";
        public IReadOnlyList<(float X, float Z)> Line { get; }

        public DrivePin(FreeDriveMap map, DistrictGround ground)
        {
            roads = new Wayfinding(map, ground);
            Line = line.AsReadOnly();
        }

        // Preview the existing click snap without moving the selected destination.
        internal bool TryRoadAlternative(out float metres)
        {
            metres = 0;
            if (!Active || connected || !roads.TrySnap(X, Z, SnapMetres, out float x, out float z))
                return false;
            float dx = X - x, dz = Z - z;
            metres = Sqrt(dx * dx + dz * dz);
            return true;
        }

        /// <summary>Invalid clicks preserve the current pin. Call Update after a successful selection.</summary>
        public bool Set(float x, float z, string name, bool snap)
            => Set(x, z, name, snap, approach: null);

        // The road trace can end at the entrance to a court while the visible pin stays on the bay.
        internal bool Set(float x, float z, string name, bool snap, (float X, float Z)? approach)
        {
            if (!(FreeDriveMap.EdgeDistance(x, z) >= 0)) return false;
            Clear();
            Active = true;
            Name = string.IsNullOrWhiteSpace(name) ? "Map pin" : name;
            if (snap && roads.TrySnap(x, z, SnapMetres, out float laneX, out float laneZ))
            {
                x = laneX;
                z = laneZ;
                Snapped = true;
            }
            X = x;
            Z = z;
            if (approach is { } entry && roads.TryRoute(entry.X, entry.Z, entry.X, entry.Z, line, out _))
                this.approach = entry;
            // Test an exact selection once. A failed 15 m snap is already
            // outside the stricter connection limit for driving.
            connected = this.approach.HasValue || (snap ? Snapped : roads.TryRoute(x, z, x, z, line, out _));
            line.Clear();
            return true;
        }

        public void Clear()
        {
            Active = Arrived = Snapped = connected = false;
            approach = null;
            X = Z = Metres = 0;
            Name = "";
            line.Clear();
            lastX = lastZ = float.NaN;
        }

        public void Update(float playerX, float playerZ, bool onFoot, bool? atEntrance = null)
        {
            if (!Active) return;
            float dx = X - playerX, dz = Z - playerZ;
            float direct = Sqrt(dx * dx + dz * dz);
            bool valid = direct < float.PositiveInfinity;
            // A street-sized arrival circle also covers the pavement opposite
            // some doorways. Let the walking interaction resolve those pins.
            Arrived = onFoot && atEntrance.HasValue ? atEntrance.Value : direct <= (Arrived ? 12 : 8);
            var via = approach ?? (X, Z);
            float entryX = via.X - playerX, entryZ = via.Z - playerZ;
            if (onFoot || Arrived || !connected || !valid || approach.HasValue && entryX * entryX + entryZ * entryZ <= 6 * 6)
            {
                line.Clear();
                lastX = lastZ = float.NaN;
                Metres = valid ? direct : 0;
                return;
            }

            // Reuse the last trace while stopped or within the width of the GT
            // on its verified centreline. At lane edges recheck even small moves.
            if (playerX == lastX && playerZ == lastZ) return;
            if (Routed)
            {
                dx = line[0].X - playerX;
                dz = line[0].Z - playerZ;
                if (dx * dx + dz * dz < .75f * .75f) return;
            }
            lastX = playerX;
            lastZ = playerZ;
            float lastLegX = X - via.X, lastLegZ = Z - via.Z;
            Metres = roads.TryRoute(playerX, playerZ, via.X, via.Z, line, out float length)
                ? length + Sqrt(lastLegX * lastLegX + lastLegZ * lastLegZ) : direct;
        }
    }
}
