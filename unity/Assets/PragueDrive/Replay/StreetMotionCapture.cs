namespace PragueDrive.LookBack
{
    /// <summary>Reads the live fleet into a <see cref="StreetMotionTape"/>. Read-only.</summary>
    internal static class StreetMotionCapture
    {
        public static StreetMotionTape Tape(StreetVehicles vehicles, double windowSeconds = 12, double rateHz = 60) =>
            new StreetMotionTape(vehicles.Traffic.Count, vehicles.ReturnTram == null ? 1 : 2, windowSeconds, rateHz);

        public static void Record(StreetMotionTape tape, double time, StreetVehicles vehicles, bool discontinuity = false)
        {
            if (!tape.Begin(time, discontinuity)) return;
            var traffic = vehicles.Traffic;
            for (int i = 0; i < traffic.Count; i++)
            {
                var box = traffic.Boxes[i];
                tape.Car(i, box.HalfWidth > 0 && box.HalfLength > 0, (byte)traffic.Model(i),
                    box.X, box.Z, traffic.Yaw(i), traffic.Travel(i), traffic.Steer(i),
                    traffic.Braking(i), traffic.Signal(i));
            }
            double clock = vehicles.Tram.PassengerClock;
            Tram(tape, 0, vehicles.Tram, clock);
            if (vehicles.ReturnTram != null) Tram(tape, 1, vehicles.ReturnTram, clock);
            tape.End();
        }

        static void Tram(StreetMotionTape tape, int slot, StreetTram tram, double clock)
        {
            var flags = StreetTramFlags.None;
            if (tram.Braking) flags |= StreetTramFlags.Braking;
            if (tram.Repositioning) flags |= StreetTramFlags.Reverse;
            if (tram.OutOfService) flags |= StreetTramFlags.OutOfService;
            tape.Tram(slot, true, tram.Station, tram.Doors, flags,
                clock, tram.Speed, tram.PassengerForward, tram.PassengerLateral);
        }
    }
}
