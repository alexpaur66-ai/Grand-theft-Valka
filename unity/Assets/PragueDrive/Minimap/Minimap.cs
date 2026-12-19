using UnityEngine;

namespace PragueDrive
{
    /// <summary>
    /// Corner minimap: public switches and the marker API other features call.
    /// <code>Minimap.AddMarker("delivery-3", new Vector3(x, 0, z), Color.yellow);</code>
    /// Only x and z of the position are used. The same id moves and recolours the marker, so it can be called every
    /// frame. A marker outside the map is held on the edge at its bearing. Remove it with <see cref="RemoveMarker"/>.
    /// </summary>
    public static class Minimap
    {
        internal static readonly MinimapMarkers Markers = new MinimapMarkers();

        /// <summary>Off-switch for the whole feature. Default on.</summary>
        public static bool Enabled = true;

        /// <summary>North-up when false. Default heading-up (the map turns with the player).</summary>
        public static bool HeadingUp = true;

        /// <summary>Layers the top-down camera draws. Default: everything but UI, TransparentFX and Ignore Raycast.</summary>
        public static int CullingMask = ~((1 << 5) | (1 << 1) | (1 << 2));

        /// <summary>Adds a marker, or moves and recolours the one with this id. False for an empty id, a non-finite value, or 64 markers already.</summary>
        public static bool AddMarker(string id, Vector3 position, Color colour) =>
            Markers.Add(id, position.x, position.z, colour.r, colour.g, colour.b, colour.a);

        public static bool RemoveMarker(string id) => Markers.Remove(id);

        public static void ClearMarkers() => Markers.Clear();

        public static bool HasMarker(string id) => Markers.Contains(id);
    }
}
