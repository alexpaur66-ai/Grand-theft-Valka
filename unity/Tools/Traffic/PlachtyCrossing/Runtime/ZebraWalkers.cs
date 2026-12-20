using System;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    // A small group of residents that use one uncontrolled zebra. Each walker
    // keeps its own stripe lane and its own half of the pavement, so two
    // walkers never pass through each other. Each walker loops: pause at a pavement end, walk to the kerb, wait for a safe gap or
    // a car that has stopped, cross on its own stripe lane, walk away along the
    // far pavement. Positions only ever move at walking pace, so nobody pops
    // in. The model runs on fixed 120 Hz ticks and is a pure function of its
    // state, the cars it is shown and the weather, so F9 can restore it.
    internal sealed class ZebraWalkers
    {
        internal const float Tick = 1f/120, MaxFrame = .25f, Body = .28f, Umbrella = .55f;
        internal const float DryPace = 1.35f, WetPace = 1.2f, DrySafety = 1.5f, WetSafety = 2f;
        internal const float StoppedSpeed = .3f, CommitDistance = 1f, WalkerBrake = 6f;
        internal const float FarReset = 80f;

        internal enum Phase : byte { Dwell, Approach, Wait, Cross, Leave, Abort }

        internal struct Walker
        {
            internal Vector2 Position;
            internal Phase Phase;
            internal sbyte Side;          // -1 left of travel, +1 right; side the walker starts from
            internal float Timer;         // dwell or wait time
            internal int Cycle;
            internal int Aborts;
            internal Vector2 Facing;
        }

        internal readonly struct Car
        {
            internal readonly Vector2 Position, Forward;
            internal readonly float Speed, HalfWidth, HalfLength;
            internal Car(Vector2 position, Vector2 forward, float speed, float halfWidth, float halfLength)
            { Position = position; Forward = forward; Speed = speed; HalfWidth = halfWidth; HalfLength = halfLength; }
        }

        readonly Vector2 centre, forward, right;
        readonly float halfLeft, halfRight, zebraHalf, shoulder, approach;
        readonly float[] lanes;
        readonly Walker[] walkers;
        double accumulator;

        internal bool Rain { get; set; }
        internal int Count => walkers.Length;
        internal ref readonly Walker this[int i] => ref walkers[i];
        internal int Crossings { get; private set; }
        internal float Pace => Rain ? WetPace : DryPace;

        internal ZebraWalkers(Vector2 centre, Vector2 forward, float halfLeft, float halfRight,
                              float zebraLength, float shoulder, float approach, int count = 2)
        {
            this.centre = centre;
            this.forward = Vector2.Normalize(forward);
            right = new Vector2(this.forward.Y, -this.forward.X);
            this.halfLeft = halfLeft; this.halfRight = halfRight;
            zebraHalf = zebraLength * .5f; this.shoulder = shoulder; this.approach = approach;
            lanes = new float[count];
            walkers = new Walker[count];
            for (int i = 0; i < count; ++i) lanes[i] = count == 1 ? 0 : (i - (count - 1) * .5f) * 1.8f;
            Reset();
        }

        internal void Reset()
        {
            accumulator = 0; Crossings = 0;
            for (int i = 0; i < walkers.Length; ++i)
            {
                sbyte side = (sbyte)(i % 2 == 0 ? -1 : 1);
                walkers[i] = new Walker { Side = side, Phase = Phase.Dwell, Timer = 1.5f + 2.7f * i,
                                          Position = PavementEnd(i, side, 0), Facing = -side * right };
            }
        }

        // After a long-distance move: only re-seed when nobody near can see it.
        internal bool Relocate(Vector2 player)
        {
            if (Vector2.Distance(player, centre) < FarReset) return false;
            Reset();
            return true;
        }

        internal Vector2 At(float across, float along) => centre + right * across + forward * along;
        float HalfWidth(int side) => side < 0 ? halfLeft : halfRight;
        float WaitAcross(int side) => side * (HalfWidth(side) + (Rain ? .15f + Umbrella : .22f + Body));
        float PavementAcross(int side) => side * (HalfWidth(side) + shoulder * .5f);
        Vector2 WaitPoint(int i, int side) => At(WaitAcross(side), lanes[i]);
        Vector2 PavementEnd(int i, int side, int cycle) =>
            At(PavementAcross(side), Sign(lanes[i]) * approach + lanes[i]);

        internal float Across(Vector2 p) => Vector2.Dot(p - centre, right);
        internal float Along(Vector2 p) => Vector2.Dot(p - centre, forward);
        internal bool OnCarriageway(Vector2 p) => Across(p) > -halfLeft && Across(p) < halfRight;

        // Seconds a walker needs from the kerb wait point to the far wait point.
        internal float CrossTime(int i, int side) =>
            Vector2.Distance(WaitPoint(i, side), WaitPoint(i, -side)) / Pace + (Rain ? WetSafety : DrySafety);

        // Distance from the car's front to the near stripe edge (negative once
        // the body overlaps the stripes) and its closing speed.
        internal bool Approach(in Car car, out float gap, out float closing, out bool onStripes)
        {
            gap = float.PositiveInfinity; closing = 0; onStripes = false;
            Vector2 rel = car.Position - centre;
            float t = Vector2.Dot(rel, forward), a = Vector2.Dot(rel, right);
            float cosine = Abs(Vector2.Dot(car.Forward, forward));
            float sine = Abs(Vector2.Dot(car.Forward, right));
            float reachAlong = car.HalfLength * cosine + car.HalfWidth * sine;
            float reachAcross = car.HalfLength * sine + car.HalfWidth * cosine;
            if (a - reachAcross > halfRight + .5f || a + reachAcross < -halfLeft - .5f) return false;
            float vt = car.Speed * Vector2.Dot(car.Forward, forward);
            if (Abs(t) < reachAlong + zebraHalf) { onStripes = true; gap = -1; closing = Abs(vt); return true; }
            if (t < 0) { gap = -zebraHalf - (t + reachAlong); closing = vt; }
            else { gap = (t - reachAlong) - zebraHalf; closing = -vt; }
            return closing > -StoppedSpeed;
        }

        bool SafeToStart(int i, int side, ReadOnlySpan<Car> cars)
        {
            float need = CrossTime(i, side);
            for (int c = 0; c < cars.Length; ++c)
            {
                if (!Approach(in cars[c], out float gap, out float closing, out bool onStripes)) continue;
                if (onStripes) return false;                        // never step out beside a car body
                if (closing < StoppedSpeed) { if (gap > .5f) continue; return false; }
                if (gap / closing <= need) return false;
            }
            return true;
        }

        bool MustAbort(int i, int side, ReadOnlySpan<Car> cars)
        {
            ref Walker w = ref walkers[i];
            float done = Abs(Across(w.Position) - WaitAcross(side));
            if (done > CommitDistance + Abs(WaitAcross(side)) - HalfWidth(side)) return false;
            float left = (Vector2.Distance(w.Position, WaitPoint(i, -side))) / Pace;
            for (int c = 0; c < cars.Length; ++c)
            {
                if (!Approach(in cars[c], out float gap, out float closing, out bool onStripes)) continue;
                if (onStripes) return closing >= StoppedSpeed;
                if (closing < StoppedSpeed) continue;
                bool canStop = closing * closing / (2 * WalkerBrake) < gap - .5f;
                if (!canStop && gap / closing < left + .5f) return true;
            }
            return false;
        }

        static uint Hash(int a, int b) { uint h = (uint)(a * 73856093) ^ (uint)(b * 19349663); h ^= h >> 13; h *= 0x5bd1e995; return h ^ (h >> 15); }

        internal void Step(float seconds, ReadOnlySpan<Car> cars)
        {
            if (!(seconds > 0)) return;                                // pause and NaN
            accumulator += Min(MaxFrame, seconds);
            // Round to whole ticks with a small tolerance so one 0.25 s stall
            // and 30 frames of 1/120 s run the same number of ticks.
            int ticks = (int)Math.Floor(accumulator / Tick + 1e-4);
            accumulator -= ticks * (double)Tick;
            for (int t = 0; t < ticks; ++t)
                for (int i = 0; i < walkers.Length; ++i) TickWalker(i, cars);
        }

        bool MoveTo(ref Walker w, Vector2 target)
        {
            Vector2 d = target - w.Position;
            float len = d.Length(), step = Pace * Tick;
            if (len <= step) { w.Position = target; return true; }
            w.Facing = d / len;
            w.Position += d * (step / len);
            return false;
        }

        void TickWalker(int i, ReadOnlySpan<Car> cars)
        {
            ref Walker w = ref walkers[i];
            int side = w.Side;
            switch (w.Phase)
            {
                case Phase.Dwell:
                    w.Timer -= Tick;
                    if (w.Timer <= 0) w.Phase = Phase.Approach;
                    break;
                case Phase.Approach:
                    if (MoveTo(ref w, WaitPoint(i, side))) { w.Phase = Phase.Wait; w.Timer = 0; w.Facing = -side * right; }
                    break;
                case Phase.Wait:
                    w.Timer += Tick;
                    if (!MoveTo(ref w, WaitPoint(i, side))) break;     // umbrella step-back in rain
                    w.Facing = -side * right;
                    if (w.Timer > .6f && SafeToStart(i, side, cars)) w.Phase = Phase.Cross;
                    break;
                case Phase.Cross:
                    if (MustAbort(i, side, cars)) { w.Phase = Phase.Abort; ++w.Aborts; break; }
                    if (MoveTo(ref w, WaitPoint(i, -side))) { w.Phase = Phase.Leave; ++Crossings; }
                    break;
                case Phase.Abort:
                    if (MoveTo(ref w, WaitPoint(i, side))) { w.Phase = Phase.Wait; w.Timer = 0; }
                    break;
                case Phase.Leave:
                    if (MoveTo(ref w, PavementEnd(i, -side, w.Cycle + 1)))
                    {
                        w.Side = (sbyte)-side; ++w.Cycle; w.Phase = Phase.Dwell;
                        w.Timer = 2f + (Hash(i, w.Cycle) % 4000) * .001f;
                    }
                    break;
            }
        }

        // For traffic: true when a walker is on the stripes or waiting at the
        // kerb, so a driver must let them cross. stopAlong is the station
        // offset (metres along the travel direction from the zebra centre)
        // the car's front should stop at for a car arriving from that end.
        internal bool Occupied(bool fromBehind, out float stopAlong)
        {
            stopAlong = fromBehind ? -zebraHalf - 1f : zebraHalf + 1f;
            for (int i = 0; i < walkers.Length; ++i)
            {
                Phase p = walkers[i].Phase;
                if (p == Phase.Cross || p == Phase.Abort || p == Phase.Wait) return true;
            }
            return false;
        }

        internal DriveObstacle Contact(int i) =>
            new DriveObstacle(walkers[i].Position.X, walkers[i].Position.Y, Body, Body, 0);

        // F9 and save points: value copies only, no allocation.
        internal void Capture(Span<Walker> into, out double clock, out int crossings)
        {
            walkers.AsSpan().CopyTo(into); clock = accumulator; crossings = Crossings;
        }

        internal void Restore(ReadOnlySpan<Walker> from, double clock, int crossings)
        {
            from.CopyTo(walkers); accumulator = clock; Crossings = crossings;
        }
    }
}
