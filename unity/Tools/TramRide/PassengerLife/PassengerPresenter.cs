// Sketch, not compiled and not installed (needs UnityEngine). Shows how the
// coach would drive four seated crowd figures with PassengerMotion. Each
// figure is a seated resident built from the existing wardrobe
// (Crowd/Residents.bytes, same style number as the baked tram rider) and
// parented under StreetTram.Saloon at its seat, so it moves with the coach
// and is hidden with it in F9 (SetReplayHidden) like the rest of the saloon.
using UnityEngine;

namespace PragueDrive
{
    internal sealed class PassengerPresenter
    {
        readonly Transform[] hip, chest, head, rightHand;
        readonly Vector3[] handRest;
        readonly PassengerMotion.Seat[] seats;

        internal PassengerPresenter(Transform[] hip, Transform[] chest, Transform[] head, Transform[] rightHand,
                                    PassengerMotion.Seat[] seats)
        {
            this.hip = hip; this.chest = chest; this.head = head; this.rightHand = rightHand; this.seats = seats;
            handRest = new Vector3[rightHand.Length];
            for (int i = 0; i < rightHand.Length; i++) handRest[i] = rightHand[i].localPosition;
        }

        // Call once per rendered frame with the coach's latest fixed-tick
        // state (live) or the recorded state (F9). No other input.
        internal void Apply(in PassengerMotion.Coach coach)
        {
            for (int i = 0; i < seats.Length; i++)
            {
                var p = PassengerMotion.Evaluate(seats[i], coach);
                hip[i].localRotation = Quaternion.Euler(p.LeanPitch*Mathf.Rad2Deg, 0, -p.LeanRoll*Mathf.Rad2Deg);
                head[i].localRotation = Quaternion.Euler(-p.GazePitch*Mathf.Rad2Deg, p.GazeYaw*Mathf.Rad2Deg, 0);
                chest[i].localScale = new Vector3(1 + p.Breath, 1, 1 + p.Breath);
                rightHand[i].localPosition = handRest[i] + new Vector3(0, p.HandLift, 0);
            }
        }
    }
}
