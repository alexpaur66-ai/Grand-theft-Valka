using UnityEngine;

namespace PragueDrive
{
    public sealed partial class PragueGame
    {
        WalkBackGuide walkBack;

        internal bool WalkBackAvailable => walk != null && walk.Active && ReferenceEquals(Person, walk) &&
            !Indoors && !InTransit && !seats.Active && (State == Mode.Map || State == Mode.Driving);

        internal WalkBackGuide ReturnWalk => WalkBackAvailable && walkBack?.Requested == true ? walkBack : null;

        internal void RequestWalkBack()
        {
            if (!WalkBackAvailable || ReturnWalk != null || !walk.AtParkedVehicle(Car)) return;
            ClearDestination();
            (walkBack ??= new WalkBackGuide(junctionPlayer.RedCrossingAhead)).Request(walk, Car);
        }

        internal void ToggleWalkBack()
        {
            if (ReturnWalk != null) CancelWalkBack();
            else RequestWalkBack();
        }

        internal void CancelWalkBack() => walkBack?.Cancel();

        internal void SelectDestination(float x, float z, string name, bool snap)
        {
            if (!Pin.Set(x, z, name, snap, HillGarage.ApproachFor(name) ?? DriveChallenges.ApproachFor(name))) return;
            CancelWalkBack();
            UpdatePin();
        }

        void StepWalkBack()
        {
            if (State == Mode.Map && dashboard.Mixing) return;
            if (walkBack?.Requested == true)
                walkBack.Step(walk, Car, WalkBackAvailable && !Pin.Active, State == Mode.Map, Time.unscaledDeltaTime);
        }
    }
}
