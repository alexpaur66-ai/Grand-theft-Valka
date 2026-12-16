using static System.MathF;

namespace PragueDrive
{
    // The mechanical return follows the GT's steering column. No navigation
    // input is used, so a driver can signal a turn anywhere in the district.
    internal struct TurnSignals
    {
        enum Mode { Off, Left, Right, Hazards }

        Mode mode;
        float pulse, heading, turn, returning;
        bool armed;

        public bool Left => (mode == Mode.Left || mode == Mode.Hazards) && pulse < .38f;
        public bool Right => (mode == Mode.Right || mode == Mode.Hazards) && pulse < .38f;
        public bool Active => mode != Mode.Off;

        public void Update(DriveModel car, float seconds, bool left, bool right, bool hazards)
        {
            var request = hazards ? Mode.Hazards : right ? Mode.Right : left ? Mode.Left : Mode.Off;
            if (request != Mode.Off)
            {
                var next = request == mode ? Mode.Off : request;
                this = default;
                mode = next;
                heading = car.Yaw;
            }
            if (!Active || seconds <= 0) return;
            pulse = (pulse + seconds) % .76f;
            if (mode == Mode.Hazards) return;

            int side = mode == Mode.Left ? -1 : 1;
            float change = side * IEEERemainder(car.Yaw - heading, 360);
            heading = car.Yaw;
            if (car.Speed < .25f) return;
            float steer = side * car.SteerAngle;
            // A 12:1 steering box turns the wheel by a quarter turn at 7.5°.
            // Require a real change of heading too. Small corrections and
            // feathering a steering key mid-corner should leave the signal on.
            if (steer >= 7.5f) armed = true;
            if (!armed) return;
            turn = Max(0, turn + change);
            returning = turn >= 35 && steer <= 3 ? returning + seconds : 0;
            if (returning >= .22f) this = default;
        }
    }
}
