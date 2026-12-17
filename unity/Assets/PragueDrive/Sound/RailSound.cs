using static System.MathF;

namespace PragueDrive
{
    // Keep the latest contact of each wheel and rail in the mailbox. A
    // confirmation can arrive after the sample containing the actual contact.
    internal struct RailFrame
    {
        public struct Hit
        {
            public double Time, Confirmed;
            public float CrossSpeed;
        }

        public struct Track
        {
            public Hit FrontLeftA, FrontLeftB, FrontRightA, FrontRightB;
            public Hit RearLeftA, RearLeftB, RearRightA, RearRightB;

            public void Add(in RailPulse pulse, double confirmed)
            {
                var hit = new Hit { Time = confirmed - pulse.Age, Confirmed = confirmed, CrossSpeed = pulse.CrossSpeed };
                switch (2 * pulse.Wheel + (pulse.Side > 0 ? 1 : 0))
                {
                    case 0: FrontLeftA = hit; break;
                    case 1: FrontLeftB = hit; break;
                    case 2: FrontRightA = hit; break;
                    case 3: FrontRightB = hit; break;
                    case 4: RearLeftA = hit; break;
                    case 5: RearLeftB = hit; break;
                    case 6: RearRightA = hit; break;
                    case 7: RearRightB = hit; break;
                }
            }
        }

        public double Time;
        public int Generation;
        public Track Outward, Parallel;
    }

    // Main thread only. Use the wheel centres from the simulation, independent
    // of camera motion and the render interpolation of the car's body.
    internal sealed class WheelRails
    {
        readonly RailCrossings track, returnTrack, radlickaOpposite;
        readonly float[] x = new float[4], z = new float[4];
        RailFrame frame;

        public WheelRails(RailCrossings track, RailCrossings returnTrack = null, RailCrossings radlickaOpposite = null)
        {
            this.track = track;
            this.returnTrack = returnTrack;
            this.radlickaOpposite = radlickaOpposite;
        }

        public RailFrame Step(DriveModel car, float dt, bool silent)
        {
            bool reset = silent || car == null || !(dt > 0 && dt <= RailCrossings.MaxDelta);
            if (reset)
            {
                track.Reset();
                returnTrack?.Reset();
                radlickaOpposite?.Reset();
                frame = new RailFrame { Generation = unchecked(frame.Generation + 1) };
                if (car == null) return frame;
                dt = RailCrossings.MaxDelta;
            }
            else frame.Time += dt;
            float yaw = car.Yaw * (PI / 180), s = Sin(yaw), c = Cos(yaw);
            for (int w = 0; w < 4; w++)
            {
                float side = car.Side(w);
                float end = car.End(w);
                x[w] = car.X + side * c + end * s;
                z[w] = car.Z - side * s + end * c;
            }
            // A zero-step publication primes the new pose silently, including
            // a recovery that jumps less than the detector's distance limit.
            Detect(track, dt, ref frame.Outward);
            if (returnTrack != null) Detect(returnTrack, dt, ref frame.Parallel);
            // The mapped Radlická section is over 125 m from the return
            // service and can share its second set of wheel and rail slots.
            if (radlickaOpposite != null) Detect(radlickaOpposite, dt, ref frame.Parallel);
            return frame;
        }

        void Detect(RailCrossings geometry, float dt, ref RailFrame.Track hits)
        {
            int count = geometry.Step(dt, x, z, 4);
            for (int i = 0; i < count; i++)
            {
                var pulse = geometry[i];
                if (pulse.CrossSpeed > .04f * RailCrossings.FullSpeed) hits.Add(pulse, frame.Time);
            }
        }
    }
}
