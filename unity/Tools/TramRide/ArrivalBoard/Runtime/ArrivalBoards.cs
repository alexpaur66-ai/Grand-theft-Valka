using UnityEngine;

namespace PragueDrive
{
    // Both stop displays. Positions are measured in Tools/TramRide/ArrivalBoard.
    sealed class ArrivalBoards
    {
        // Anděl U1040Z1 pole as placed by Tools/Smichov/fixtures.py (5c8d8d5).
        static readonly Vector2 AndelPole = new Vector2(-14.674923f, -8.270143f);
        const float AndelYaw = 83.13547f;
        // No pole is placed at Nádražní. This copies the Anděl pole's offset
        // from the front door onto the return coach's stop (an inference).
        static readonly Vector2 NadrazniPole = new Vector2(57.558f, -108.691f);
        const float NadrazniYaw = 339.16f;

        readonly ArrivalBoard outbound, inbound;
        readonly ArrivalBoardView outboundView, inboundView;

        ArrivalBoards(ArrivalBoard outbound, ArrivalBoardView outboundView, ArrivalBoard inbound, ArrivalBoardView inboundView)
        {
            this.outbound = outbound;
            this.outboundView = outboundView;
            this.inbound = inbound;
            this.inboundView = inboundView;
        }

        internal static ArrivalBoards Create(Transform parent, DistrictGround ground, StreetVehicles vehicles)
        {
            Vector3 Foot(Vector2 p) => new Vector3(p.x, ground.Sample(p.x, p.y).Height, p.y);
            var a = new ArrivalBoard(vehicles.Tram, Resources.Load<TextAsset>("Transit/Track").text, TramVisit.Destination);
            var av = new ArrivalBoardView(a, parent, Foot(AndelPole), AndelYaw);
            if (vehicles.ReturnTram == null) return new ArrivalBoards(a, av, null, null);
            var r = new ArrivalBoard(vehicles.ReturnTram, Resources.Load<TextAsset>("Transit/ReturnTrack").text, TramVisit.ReturnDestination);
            var foot = Foot(NadrazniPole);
            var pole = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
            Object.Destroy(pole.GetComponent<Collider>());
            pole.name = "Nádražní stop pole";
            pole.transform.SetParent(parent, false);
            pole.transform.position = foot + Vector3.up * 1.14f;
            pole.transform.localScale = new Vector3(.11f, 1.14f, .11f);
            var rv = new ArrivalBoardView(r, parent, foot, NadrazniYaw);
            return new ArrivalBoards(a, av, r, rv);
        }

        /// <summary>Call after StreetVehicles.Step with the same simulation seconds.</summary>
        internal void Step(float dt)
        {
            outbound.Update(dt);
            outboundView.Refresh();
            if (inbound == null) return;
            inbound.Update(dt);
            inboundView.Refresh();
        }
    }
}
