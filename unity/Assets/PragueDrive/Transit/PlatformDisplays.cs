using UnityEngine;

namespace PragueDrive
{
    // Two instanced housings and one screen mesh per stop. MeshLibrary owns
    // the shared assets. Only the changed screen gets new atlas coordinates.
    sealed class PlatformDisplays
    {
        sealed class Display
        {
            static readonly int BaseMapTransform = Shader.PropertyToID("_BaseMap_ST");
            readonly PlatformBoard board;
            readonly bool returning;
            readonly MeshRenderer face;
            readonly MaterialPropertyBlock material = new MaterialPropertyBlock();
            PlatformScreen shown;
            bool ready;

            internal Display(MeshLibrary art, Transform parent, DistrictGround ground, StreetTram tram)
            {
                board = new PlatformBoard(tram);
                returning = tram.IsReturn;
                var location = returning ? PlatformSites.Nadrazni : PlatformSites.Andel;
                MeshRenderer panel = null;
                var root = art.Load("Transit/PlatformBoard", parent, (part, renderer) =>
                {
                    if (part == "Screen") panel = renderer;
                    else if (part == "Stand" && !returning) renderer.enabled = false;
                });
                face = panel ?? throw new System.InvalidOperationException("Missing the tram platform display face.");
                root.name = returning ? "Nádražní platform display" : "Anděl platform display";
                root.transform.SetPositionAndRotation(
                    new Vector3(location.X, ground.Sample(location.X, location.Y).Height, location.Y),
                    Quaternion.Euler(0, returning ? PlatformSites.NadrazniYaw : PlatformSites.AndelYaw, 0));
                Show(board.Screen);
            }

            internal void Step(float dt) { board.Step(dt); Show(board.Screen); }
            internal void Reset() { board.Reset(); Show(board.Screen); }

            internal PlatformScreen Live => board.Screen;

            internal void Show(PlatformScreen screen)
            {
                if (ready && screen == shown) return;
                var uv = PlatformSites.ScreenUv(screen, returning);
                material.SetVector(BaseMapTransform, new Vector4(uv.X, uv.Y, uv.Z, uv.W));
                face.SetPropertyBlock(material);
                shown = screen;
                ready = true;
            }
        }

        readonly Display outbound, inbound;

        internal PlatformDisplays(MeshLibrary art, Transform parent, DistrictGround ground, StreetVehicles vehicles)
        {
            outbound = new Display(art, parent, ground, vehicles.Tram);
            if (vehicles.ReturnTram != null) inbound = new Display(art, parent, ground, vehicles.ReturnTram);
        }

        internal void Step(float dt) { outbound.Step(dt); inbound?.Step(dt); }
        internal void Reset() { outbound.Reset(); inbound?.Reset(); }
        internal byte Live => PlatformSites.Capture(outbound.Live, inbound?.Live ?? PlatformScreen.Destination);

        internal void Show(byte screens)
        {
            outbound.Show(PlatformSites.Read(screens, false));
            inbound?.Show(PlatformSites.Read(screens, true));
        }
    }
}
