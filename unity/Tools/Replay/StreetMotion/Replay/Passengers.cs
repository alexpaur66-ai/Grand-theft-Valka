using System;
using System.IO;
using PragueDrive;
using PragueDrive.LookBack;
using static System.Math;

static partial class Program
{
    static PassengerMotion.Coach Coach(in StreetTramPose frame) =>
        new PassengerMotion.Coach(frame.PassengerClock, frame.PassengerSpeed,
            frame.PassengerForward, frame.PassengerLateral, frame.Doors);

    static void PassengerChecks()
    {
        float maxJump = 0;
        bool bounded = true, independent = true, anchored = true;
        for (int i = 0; i < PassengerMotion.Seats.Length; i++)
        {
            var seat = PassengerMotion.Seats[i];
            var old = PassengerMotion.Evaluate(in seat, new PassengerMotion.Coach(0, 0, 0, 0, 0), false, 1);
            for (int f = 1; f <= 120 * 90; f++)
            {
                var state = new PassengerMotion.Coach(f / 120.0, 0, 0, 0, 0);
                var pose = PassengerMotion.Evaluate(in seat, in state, false, 1);
                maxJump = MathF.Max(maxJump, MathF.Max(Abs(pose.Yaw - old.Yaw), Abs(pose.Pitch - old.Pitch)));
                old = pose;
            }
            var still = new PassengerMotion.Coach(5, 0, 0, 0, 0);
            var open = new PassengerMotion.Coach(5, 0, 0, 0, 1);
            var full = new PassengerMotion.Coach(5, 4, 3, -3, 0);
            var idle = PassengerMotion.Evaluate(in seat, in still, false, 1);
            var doorway = PassengerMotion.Evaluate(in seat, in open, false, 1);
            var moving = PassengerMotion.Evaluate(in seat, in full, false, 1);
            var returnPose = PassengerMotion.Evaluate(in seat, in full, true, 1);
            var distant = PassengerMotion.Evaluate(in seat, in full, true, 0);
            bounded &= Abs(doorway.Yaw - seat.DoorYaw) < Abs(idle.Yaw - seat.DoorYaw)
                && Abs(doorway.Yaw) <= PassengerMotion.MaxYaw && Abs(moving.Pitch) <= PassengerMotion.MaxPitch
                && moving.Lean == -PassengerMotion.MaxLeanPitch && moving.Roll == -PassengerMotion.MaxRoll
                && Abs(moving.Breath) <= PassengerMotion.MaxBreath && moving.Hand == PassengerMotion.MaxHandLift;
            independent &= moving.Yaw != returnPose.Yaw;
            anchored &= distant.Yaw == 0 && distant.Lean == 0 && distant.Hand == 0 && distant.Breath == 0;
        }
        Check(maxJump < .006f && bounded && independent && anchored,
            $"Rider glances ease at 120 Hz (max {maxJump:F5} rad/tick), both coaches have distinct poses, close work fades to rest");
        Check(PassengerMotion.BodyWeight(1.2625f) == 0 && PassengerMotion.BodyWeight(.834f) == 0
            && PassengerMotion.NeckWeight(1.815f) == 0 && PassengerMotion.HandWeight(1.515f) == 0
            && PassengerMotion.NearStrength(16) == 1 && PassengerMotion.NearStrength(22) == .5f
            && PassengerMotion.NearStrength(28) == 0, "Seat and floor anchor weights and distance LOD thresholds");

        var tape = new StreetMotionTape(0, 2);
        var trams = new StreetTramPose[2];
        var noCars = Array.Empty<StreetCarPose>();
        void Pair(double time, double clock, float brake, bool cut = false)
        {
            tape.Begin(time, cut);
            tape.Tram(0, true, 20, .1f, 0, clock, 4, brake, 0);
            tape.Tram(1, true, 40, .4f, 0, clock, 6, -brake, 0);
            tape.End();
        }
        Pair(6, 120, 1);
        Pair(6.25, 120.25, 2);
        Pair(6.5, 120.5, 0, cut: true);
        bool blend = tape.TrySample(6.125, noCars, trams) &&
            trams[0].PassengerClock == 120.125 && trams[1].PassengerClock == 120.125 &&
            trams[0].PassengerForward == 1.5f && trams[1].PassengerForward == -1.5f;
        bool noCutMix = tape.TrySample(6.49, noCars, trams) && trams[0].PassengerClock == 120.25;
        bool newest = tape.TrySample(6.5, noCars, trams) && trams[0].PassengerClock == 120.5;
        tape.Clear();
        Check(blend && noCutMix && newest && !tape.TrySample(6.5, noCars, trams),
            "Both replay channels interpolate rider state between samples and hold it at cuts and clear");

        bool exact = true, sameClock = true, updates = true;
        foreach (int rate in new[] {30, 60, 144})
        {
            var fleet = Fleet();
            var car = new DriveModel();
            car.Reset(-325, -2030);
            var actors = StreetMotionCapture.Tape(fleet);
            var cars = new StreetCarPose[actors.CarCount];
            int count = 65 * rate;
            bool sawLiveSway = false, returned = false;
            for (int f = 1; f <= count; f++)
            {
                fleet.Step(car, 1f/rate);
                StreetMotionCapture.Record(actors, f/(double)rate, fleet);
                sawLiveSway |= Abs(fleet.Tram.PassengerForward) > .5f && Abs(fleet.Tram.PassengerLateral) > .01f;
                returned |= fleet.ReturnTram.SafeBoarding;
            }
            sameClock &= fleet.Tram.PassengerClock == 65 && fleet.ReturnTram.PassengerClock == 65;
            updates &= sawLiveSway && returned;
            long live = Hash(fleet);
            for (int i = 0; i < 61; ++i)
            {
                double time = 65 - (i*37 % 61) / 6.0;
                exact &= actors.TrySample(time, cars, trams) && trams[0].PassengerClock == trams[1].PassengerClock;
                var sampled = Coach(in trams[i%2]);
                var seat = PassengerMotion.Seats[i%4];
                var first = PassengerMotion.Evaluate(in seat, in sampled, i%2 != 0, 1);
                for (int pause = 0; pause < 3; pause++)
                {
                    // A pause or moving photo lens steps no coach state. A
                    // fresh arbitrary read must produce the same local pose.
                    actors.TrySample(time, cars, trams);
                    var snapshot = Coach(in trams[i%2]);
                    var repeat = PassengerMotion.Evaluate(in seat, in snapshot, i%2 != 0, 1);
                    exact &= sampled.SamePose(in snapshot) && first.Equals(repeat);
                }
            }
            exact &= live == Hash(fleet);
            fleet.Step(car, 1f/120);
            sameClock &= fleet.Tram.PassengerClock == 65 + 1.0/120;
        }
        Check(sameClock && updates && exact,
            "30/60/144 Hz live clocks, both services and spatial sway, repeatable out-of-order seeks and exact one-tick resume");
    }
}
