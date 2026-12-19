using PragueDrive.Signals;

namespace PragueDrive
{
    // The camera and GT keep the same obstacle array across every frame,
    // including recovery. Traffic yields to the tram's latest positions.
    internal sealed class StreetVehicles
    {
        public StreetTram Tram { get; }
        public StreetTram ReturnTram { get; }
        public StreetTram PassengerTram => Tram.Aboard ? Tram : ReturnTram?.Aboard == true ? ReturnTram : null;
        public StreetTraffic Traffic { get; }
        public DriveObstacle[] Boxes { get; }
        readonly DriveObstacle[] tramBoxes;

        public StreetVehicles(StreetTram tram, DistrictGround ground, string lanes, StreetTram returnTram = null,
                              int followerTiers = 0)
        {
            Tram = tram;
            ReturnTram = returnTram;
            tramBoxes = new DriveObstacle[tram.Boxes.Length + (returnTram?.Boxes.Length ?? 0)];
            RefreshTrams();
            Traffic = new StreetTraffic(lanes, ground, tramBoxes, followerTiers);
            Tram.Occluders = Traffic.Occluders;
            Tram.Other = returnTram;
            if (ReturnTram != null)
            {
                ReturnTram.Occluders = Traffic.Occluders;
                ReturnTram.Other = tram;
                tram.RoadTraffic = ReturnTram.RoadTraffic = Traffic.Boxes;
            }
            Boxes = new DriveObstacle[tramBoxes.Length + Traffic.Count];
            RefreshBoxes();
        }

        // Slots 2 and up belong to the player and walkers. One controller
        // tick precedes Step, both vehicles publish before the next tick.
        public void Signals(SignalController controller, JunctionOccupancy occupancy)
        {
            controller.Clearance = occupancy;
            // The Radlická signal box is west of the entire return track.
            // Near Nádražní the two coaches use live swept clearance.
            Tram.Signals(controller, occupancy, slot: 0);
            Traffic.Signals(controller, occupancy, slot: 1);
        }

        void RefreshBoxes()
        {
            tramBoxes.CopyTo(Boxes, 0);
            Traffic.Boxes.CopyTo(Boxes, tramBoxes.Length);
        }

        void RefreshTrams()
        {
            Tram.Boxes.CopyTo(tramBoxes, 0);
            ReturnTram?.Boxes.CopyTo(tramBoxes, Tram.Boxes.Length);
        }

        public void MakeRoom(DriveModel car)
        {
            Tram.MakeRoom(car);
            ReturnTram?.MakeRoom(car);
            RefreshTrams();
            Traffic.PassengerCoach = default;
            Traffic.MakeRoom(car);
            RefreshBoxes();
        }

        public void Step(DriveModel car, float dt, DriveObstacle walker = default)
        {
            Tram.Step(car, dt, walker);
            ReturnTram?.Step(car, dt, walker);
            RefreshTrams();
            Traffic.PassengerCoach = PassengerTram?.Boxes[0] ?? default;
            Traffic.Step(car, dt, walker);
            RefreshBoxes();
        }

#if !TRAM_CHECK
        internal void DrawPassengers(UnityEngine.Vector3 eye, bool photoFreeze)
        {
            double clock = Tram.PassengerClock;
            Tram.DrawPassengers(eye, clock, photoFreeze);
            ReturnTram?.DrawPassengers(eye, clock, photoFreeze);
        }

        internal void SetReplayHidden(bool hidden)
        {
            Tram.SetReplayHidden(hidden);
            ReturnTram?.SetReplayHidden(hidden);
        }
#endif
    }
}
