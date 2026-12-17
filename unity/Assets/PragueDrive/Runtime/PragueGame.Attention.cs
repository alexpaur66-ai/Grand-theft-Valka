using UnityEngine;
using Vector3 = System.Numerics.Vector3;

namespace PragueDrive
{
    public sealed partial class PragueGame
    {
        bool hornEngaged;

        Vector3 WalkingEye => seats.Active ? seats.Eye : new Vector3(Person.X, Person.EyeY, Person.Z);

        bool CanHorn => State == Mode.Driving && !lostFocus && !OnFoot && !Indoors && !InTransit;
        bool PlayerHorn => hornEngaged && CanHorn && Held(KeyCode.G);

        void UpdateHorn()
        {
            // A hold that started on the map or on foot must never sound on return.
            hornEngaged = CanHorn && Held(KeyCode.G) && (hornEngaged || Pressed(KeyCode.G));
        }

        CrowdAttention.Stimulus AttentionPlayer
        {
            get
            {
                if (State != Mode.Driving || lostFocus || Indoors || InTransit) return default;
                if (OnFoot)
                    return new CrowdAttention.Stimulus { OnFoot = true, Player = WalkingEye };
                return new CrowdAttention.Stimulus
                {
                    InCar = true,
                    Player = new Vector3(Car.X, Car.BodyHeight + .95f, Car.Z),
                    CarSpeed = Car.Speed,
                    Horn = PlayerHorn && Pressed(KeyCode.G)
                };
            }
        }
    }
}
