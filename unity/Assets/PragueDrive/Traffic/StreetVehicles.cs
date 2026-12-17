using PragueDrive.Signals;

namespace PragueDrive
{
    // The camera and GT keep the same obstacle array across every frame,
    // including recovery. Traffic yields to the tram's latest positions.
    internal sealed class StreetVehicles
    {
        public StreetTram Tram { get; }
        public StreetTraffic Traffic { get; }
        public DriveObstacle[] Boxes { get; }

        public StreetVehicles(StreetTram tram, DistrictGround ground, string lanes)
        {
            Tram = tram;
            Traffic = new StreetTraffic(lanes, ground, tram.Boxes);
            Tram.Occluders = Traffic.Occluders;
            Boxes = new DriveObstacle[tram.Boxes.Length + Traffic.Count];
            Refresh();
        }

        // Slots 2 and up belong to the player and walkers. One controller
        // tick precedes Step, both vehicles publish before the next tick.
        public void Signals(SignalController controller, JunctionOccupancy occupancy)
        {
            controller.Clearance = occupancy;
            Tram.Signals(controller, occupancy, slot: 0);
            Traffic.Signals(controller, occupancy, slot: 1);
        }

        void Refresh()
        {
            Tram.Boxes.CopyTo(Boxes, 0);
            Traffic.Boxes.CopyTo(Boxes, Tram.Boxes.Length);
        }

        public void MakeRoom(DriveModel car)
        {
            Tram.MakeRoom(car);
            Traffic.Passenger = false;
            Traffic.MakeRoom(car);
            Refresh();
        }

        public void Step(DriveModel car, float dt, DriveObstacle walker = default)
        {
            Tram.Step(car, dt, walker);
            Traffic.Passenger = Tram.Aboard;
            Traffic.Step(car, dt, walker);
            Refresh();
        }

#if !TRAM_CHECK
        internal void SetReplayHidden(bool hidden) => Tram.SetReplayHidden(hidden);
#endif
    }
}
