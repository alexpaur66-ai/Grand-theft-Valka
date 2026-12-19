using UnityEngine;

namespace PragueDrive
{
    // Rare local cars on the one-way Na Konvářce climb and on Pod Závěrkou.
    // HillClimb runs a second StreetTraffic from Resources/Traffic/HillClimb
    // and gives way to the crowd's residents. Its boxes follow the main
    // traffic boxes in one array shared with the GT and the walker.
    public sealed partial class PragueGame
    {
        HillClimb hillClimb;

        // After the crowd exists. Re-registers the combined obstacle array.
        void SetUpHillClimb()
        {
            var lanes = Resources.Load<TextAsset>("Traffic/HillClimb");
            if (!lanes) return;
            hillClimb = new HillClimb(lanes.text, ground, vehicles.Boxes, crowd.Boxes);
            hillClimb.Show(art, transform, ground);
            Car.SetMovingObstacles(hillClimb.Boxes);
            walk = new WalkModel(ground, hillClimb.Boxes, crowd.Boxes, Data("WalkSteps").text);
        }

        // After vehicles.Step and again after vehicles.MakeRoom.
        void StepHillClimb(float dt, DriveObstacle walker)
        {
            if (hillClimb == null) return;
            hillClimb.Step(Car, dt, walker);
            hillClimb.Sync(DriveTime);
        }

        void MakeRoomHillClimb()
        {
            if (hillClimb == null) return;
            hillClimb.MakeRoom(Car);
            hillClimb.Sync(DriveTime);
        }

        void SetHillClimbReplayHidden(bool hidden)
        {
            if (hillClimb == null) return;
            hillClimb.SetReplayHidden(hidden);
            if (!hidden) hillClimb.Sync(DriveTime);
        }

        void DisposeHillClimb() => hillClimb?.Dispose();
    }
}
