using System;
using System.Collections.Generic;
using static System.MathF;

namespace PragueDrive
{
    internal enum ActorKind { Person, Dog, Bag, Parcel, Orange, Guitar, Hat, Van, Car }

    internal enum PersonPose { Stand, Walk, Carry, Play, Bend }

    // One thing on stage at one moment. The scripts below produce these from
    // time alone, so an event can be played, checked and cleaned up without
    // Unity. The view turns each pose into a figure, a car or a prop.
    internal struct ActorPose
    {
        internal int Id;            // 1 and up, stable through one event
        internal ActorKind Kind;
        internal int Style;         // wardrobe, bag colour or car body (0 to 3; the van is 4)
        internal float X, Z, Yaw;   // world metres; yaw clockwise from +Z in degrees
        internal float Lift;        // metres above the ground
        internal float Phase;       // stride or strum, radians
        internal float Tilt;        // lean or roll, degrees
        internal PersonPose Pose;
        internal int Signal;        // -1 left, 0 off, 1 right
        internal bool Hazard;
        internal float Travel;      // metres rolled, for wheels
        internal float Steer;       // degrees
        internal int Link;          // id of the actor this one is led by (a dog's leash), else 0

        internal bool IsVehicle => Kind == ActorKind.Van || Kind == ActorKind.Car;
    }

    internal readonly struct StreetEventSpot
    {
        internal readonly StreetEventKind Kind;
        internal readonly float Station;   // metres along the route
        internal readonly float Side;      // +1 right of the route line, -1 left
        internal readonly float Kerb;      // metres from the route line to the kerb
        internal readonly float Depth;     // metres of pavement beyond the kerb
        internal readonly float Dir;       // +1 or -1: which way people walk along the route
        internal readonly float Lane;      // metres beyond the kerb where people stand or walk
        internal readonly float X, Z;      // world position at the kerb

        internal StreetEventSpot(StreetEventKind kind, float station, float side, float kerb, float depth,
                                 float dir, float lane, float x, float z)
        {
            Kind = kind; Station = station; Side = side; Kerb = kerb; Depth = depth; Dir = dir; Lane = lane; X = x; Z = z;
        }
    }

    // u runs along the route, d across it from the kerb (negative into the road).
    // The route line is followed, so a script bends with the street.
    internal readonly struct EventFrame
    {
        readonly FreeDriveMap map;
        internal readonly float Station, Kerb, Side;

        internal EventFrame(FreeDriveMap map, float station, float kerb, float side)
        {
            this.map = map; Station = station; Kerb = kerb; Side = side;
        }

        internal void At(float u, float d, float yawOffset, out float x, out float z, out float yaw)
        {
            var p = map.At(Min(map.Length, Max(0, Station + u)));
            float v = Side * (Kerb + d), r = p.Yaw * (PI / 180);
            x = p.X + v * Cos(r);
            z = p.Z - v * Sin(r);
            yaw = p.Yaw + yawOffset;
        }

        // Heading in degrees from the route direction for a step of du along and dd across.
        internal float Heading(float du, float dd) => Atan2(Side * dd, du) * (180 / PI);
    }

    // A scripted event. Fill(t) gives every actor at t seconds after the start.
    internal sealed partial class StreetEvent
    {
        internal readonly StreetEventKind Kind;
        internal readonly StreetEventSpot Spot;
        internal readonly int Seed;
        readonly EventFrame frame;

        internal StreetEvent(StreetEventSpot spot, FreeDriveMap map, int seed)
        {
            Kind = spot.Kind;
            Spot = spot;
            Seed = seed & 0x7fffffff;
            frame = new EventFrame(map, spot.Station, spot.Kerb, spot.Side);
        }

        internal float Duration => StreetEventRules.Duration(Kind);

        // Pavement events stay on the pavement; the van and the parking swap
        // also cross the kerb and use the carriageway.
        internal bool UsesRoad => Kind == StreetEventKind.VanUnloading || Kind == StreetEventKind.ParkingSwap;

        internal void Fill(float t, List<ActorPose> into)
        {
            into.Clear();
            t = Max(0, Min(Duration, t));
            switch (Kind)
            {
                case StreetEventKind.VanUnloading: Van(t, into); break;
                case StreetEventKind.Busker: Busker(t, into); break;
                case StreetEventKind.DogWalker: Dog(t, into); break;
                case StreetEventKind.DroppedBags: Bags(t, into); break;
                default: Swap(t, into); break;
            }
        }

        static float Smooth(float x)
        {
            x = Max(0, Min(1, x));
            return x * x * (3 - 2 * x);
        }

        static float Lerp(float a, float b, float t) => a + (b - a) * t;
        static float Clamp(float x, float lo, float hi) => Max(lo, Min(hi, x));

        // Metres driven t seconds after pulling away: gentle start, then 11 m/s.
        static float Drive(float t) => t <= 0 ? 0 : t < 5.5f ? t * t : 30.25f + 11f * (t - 5.5f);

        ActorPose At(int id, ActorKind kind, float u, float d, float yawOffset, int style = 0)
        {
            frame.At(u, d, yawOffset, out float x, out float z, out float yaw);
            return new ActorPose { Id = id, Kind = kind, Style = style, X = x, Z = z, Yaw = yaw };
        }

        ActorPose Person(int id, float u, float d, float yawOffset, PersonPose pose, float phase, int style)
        {
            var p = At(id, ActorKind.Person, u, d, yawOffset, style);
            p.Pose = pose;
            p.Phase = phase;
            return p;
        }

        const float Stride = 1.4f, Pace = 1.3f;
        // Centre of a car at the kerb, metres inside the kerb line.
        const float SlotD = -1.3f;
        static float Gait(float walked) => walked * (2 * PI / Stride);

        // ---- Dog walker: a person and a dog on a lead cross 44 m of pavement, pausing twice to sniff.
        void Dog(float t, List<ActorPose> into)
        {
            const float length = 44f, first = 13f, second = 27f, hold = 3f;
            float lane = Spot.Lane;
            float dir = Spot.Dir;
            float walked = Min(length, Pace * (t - Clamp(t - first, 0, hold) - Clamp(t - second, 0, hold)));
            bool sniffing = (t > first && t < first + hold) || (t > second && t < second + hold);
            bool moving = !sniffing && walked < length - .001f;
            float u = dir * (-length / 2 + walked);
            float off = dir > 0 ? 0 : 180;
            int style = Seed % 6;
            into.Add(Person(1, u, lane, off, moving ? PersonPose.Walk : PersonPose.Stand, Gait(walked), style));
            var dog = At(2, ActorKind.Dog, u + dir * 1.6f, sniffing ? lane - .2f : lane + .2f * Sin(t * .9f), off, Seed % 4);
            dog.Phase = walked * (2 * PI / .7f);
            dog.Tilt = sniffing ? 30 : 0;
            dog.Pose = moving ? PersonPose.Walk : PersonPose.Stand;
            dog.Link = 1;
            into.Add(dog);
        }

        // ---- Dropped bags: someone walks along, the bags slip, oranges roll, they pick everything up and go on.
        void Bags(float t, List<ActorPose> into)
        {
            const float drop = 10.8f, bendFrom = 12f, bendTo = 19.5f, up = 20.5f, carry = .4f;
            float lane = Spot.Lane, dir = Spot.Dir;
            float u, walked;
            PersonPose pose;
            if (t < drop) { walked = Pace * t; u = dir * (-14 + walked); pose = PersonPose.Walk; }
            else if (t < bendFrom) { walked = 14; u = 0; pose = PersonPose.Stand; }
            else if (t < bendTo) { walked = 14; u = dir * 1.6f * Smooth((t - bendFrom) / (bendTo - bendFrom)); pose = PersonPose.Bend; }
            else if (t < up) { walked = 14; u = dir * 1.6f; pose = PersonPose.Stand; }
            else { walked = 14 + Pace * (t - up); u = dir * (1.6f + Pace * (t - up)); pose = PersonPose.Walk; }
            float off = dir > 0 ? 0 : 180;
            int style = (Seed / 7) % 6;
            into.Add(Person(1, u, lane, off, pose, Gait(walked), style));

            // Bags: in hand, falling, lying, then lifted again.
            float fall = Smooth((t - drop) / .35f), raise = Smooth((t - 19f) / .5f);
            for (int i = 0; i < 2; i++)
            {
                float side = i == 0 ? -.3f : .3f;
                float restU = dir * (i == 0 ? .15f : .6f), restD = lane + (i == 0 ? -.3f : .3f);
                float bu = u, bd = lane + side, lift = carry, tilt = 0;
                if (t >= drop)
                {
                    bu = Lerp(0, restU, fall);
                    bd = Lerp(lane + side, restD, fall);
                    lift = Lerp(carry, 0, fall * fall);
                    tilt = 80 * fall;
                    if (raise > 0)
                    {
                        bu = Lerp(restU, u, raise);
                        bd = Lerp(restD, lane + side, raise);
                        lift = carry * raise;
                        tilt = 80 * (1 - raise);
                    }
                }
                var bag = At(2 + i, ActorKind.Bag, bu, bd, off, (Seed + i) % 3);
                bag.Lift = lift;
                bag.Tilt = tilt;
                bag.Phase = t < drop || raise >= 1 ? Gait(walked) + i * PI : 0;
                into.Add(bag);
            }

            // Oranges roll away from the first bag and are picked up one by one.
            float[] rollU = { .9f, 1.5f, 2.1f }, rollD = { lane - .3f, lane + .3f, lane };
            for (int k = 0; k < 3; k++)
            {
                float gone = 14.5f + 1.8f * k;
                if (t < drop + .1f || t >= gone) continue;
                float e = Smooth((t - drop - .1f) / 1.3f);
                var orange = At(4 + k, ActorKind.Orange, dir * Lerp(.15f, rollU[k], e), Lerp(lane - .3f, rollD[k], e), 0);
                orange.Lift = .04f;
                orange.Phase = e * 6;
                into.Add(orange);
            }
        }

        // ---- Busker: plays to a small crowd that leaves one by one; a late passer-by drops a coin in the hat.
        void Busker(float t, List<ActorPose> into)
        {
            float dir = Spot.Dir, side = Spot.Side;
            float b = Spot.Lane;
            const float playUntil = 48f, watchWalk = 8f, buskWalk = 10f;
            float facing = 90 * side;

            // The busker, then the instrument and the hat that travel with them.
            float bu = 0, bwalked = 0;
            PersonPose bpose = PersonPose.Play;
            float boff = facing;
            if (t >= playUntil + 1f)
            {
                bwalked = Min(buskWalk, Pace * (t - playUntil - 1f));
                bu = dir * bwalked;
                bpose = bwalked >= buskWalk ? PersonPose.Stand : PersonPose.Walk;
                boff = dir > 0 ? 0 : 180;
            }
            else if (t >= playUntil) bpose = PersonPose.Stand;
            var busker = Person(1, bu, b, boff, bpose, bpose == PersonPose.Play ? t * 9 : Gait(bwalked), Seed % 6);
            into.Add(busker);
            var guitar = At(2, ActorKind.Guitar, bu, b, boff);
            guitar.Lift = bpose == PersonPose.Play ? .85f : .55f;
            guitar.Tilt = bpose == PersonPose.Play ? 12 : 70;
            into.Add(guitar);
            var hat = At(3, ActorKind.Hat, t >= playUntil + .5f ? bu : 0, t >= playUntil + .5f ? b : b - 1f, 0);
            hat.Lift = t >= playUntil + .5f ? .9f : .02f;
            into.Add(hat);

            // The crowd. Spots are (u, d); each watcher faces the busker.
            float[] wu = { -1.9f, 1.9f, 0, -dir * 2.4f };
            float[] wd = { b - 1.3f, b - 1.3f, b - 2.1f, b - .3f };
            float[] leave = { 46.5f, 47.5f, 48.5f, 49.5f };
            float[] sign = { -1f, 1f, 1f, -dir };
            for (int i = 0; i < 4; i++)
            {
                float u = wu[i], d = wd[i], walked = 0;
                PersonPose pose = PersonPose.Stand;
                float off = frame.Heading(-u, b - d);
                if (i == 3 && Pace * t < 16 - 2.4f)
                {
                    // The late arrival walks in along the pavement.
                    u = -dir * (16 - Pace * t);
                    walked = Pace * t;
                    pose = PersonPose.Walk;
                    off = dir > 0 ? 0 : 180;
                }
                if (i == 2 && t >= 16f && t < 20f)
                {
                    // Steps up to the hat, bends over it, steps back.
                    float hatD = b - 1.25f;
                    if (t < 17f) { d = Lerp(wd[2], hatD, t - 16f); pose = PersonPose.Walk; walked = Pace * (t - 16f); off = frame.Heading(0, hatD - wd[2]); }
                    else if (t < 19f) { d = hatD; pose = PersonPose.Bend; off = frame.Heading(0, hatD - wd[2]); }
                    else { d = Lerp(hatD, wd[2], t - 19f); pose = PersonPose.Walk; walked = Pace * (t - 19f); off = frame.Heading(0, wd[2] - hatD); }
                }
                if (t >= leave[i])
                {
                    walked = Min(watchWalk, Pace * (t - leave[i]));
                    u += sign[i] * walked;
                    pose = walked >= watchWalk ? PersonPose.Stand : PersonPose.Walk;
                    off = sign[i] > 0 ? 0 : 180;
                }
                into.Add(Person(4 + i, u, d, off, pose, Gait(walked), (Seed + 1 + i) % 6));
            }
        }

        // ---- Van unloading: hazards on at the kerb, a courier carries three parcels to a doorstep, the van leaves.
        void Van(float t, List<ActorPose> into)
        {
            const float first = 2f, trip = 6f, doneAt = 20f, boardAt = 21f, leaveAt = 22f;
            const float rearU = -3.4f, rearD = SlotD;
            float doorD = Spot.Lane;
            float s = Drive(t - leaveAt);
            if (s < 90f)
            {
                var van = At(1, ActorKind.Van, s, rearD, 0, 4);
                van.Hazard = t < leaveAt - .4f;
                van.Travel = s;
                into.Add(van);
            }

            float cu = rearU, cd = rearD, cOff = 0;
            PersonPose pose = PersonPose.Stand;
            float walked = 0;
            if (t >= first && t < doneAt)
            {
                int k = Math.Min(2, (int)((t - first) / trip));
                float tau = t - first - trip * k;
                float doorU = -5.4f - .6f * k;
                if (tau >= .5f && tau < 3.2f)
                {
                    float p = (tau - .5f) / 2.7f;
                    cu = Lerp(rearU, doorU, p); cd = Lerp(rearD, doorD, p);
                    cOff = frame.Heading(doorU - rearU, doorD - rearD);
                    pose = PersonPose.Carry; walked = (tau - .5f) * Pace;
                }
                else if (tau >= 3.2f && tau < 3.5f) { cu = doorU; cd = doorD; cOff = frame.Heading(doorU - rearU, doorD - rearD); }
                else if (tau >= 3.5f)
                {
                    float p = (tau - 3.5f) / 2.5f;
                    cu = Lerp(doorU, rearU, p); cd = Lerp(doorD, rearD, p);
                    cOff = frame.Heading(rearU - doorU, rearD - doorD);
                    pose = PersonPose.Walk; walked = (tau - 3.5f) * Pace;
                }
            }
            if (t < boardAt) into.Add(Person(2, cu, cd, cOff, pose, Gait(walked), Seed % 6));

            // Parcels: taken from the van, carried, left on the step.
            for (int k = 0; k < 3; k++)
            {
                float t0 = first + trip * k;
                if (t < t0) break;
                float tau = t - t0;
                float doorU = -5.4f - .6f * k;
                ActorPose parcel;
                if (tau < .5f) { parcel = At(3 + k, ActorKind.Parcel, rearU, rearD, 0, k); parcel.Lift = .9f; }
                else if (tau < 3.2f)
                {
                    float p = (tau - .5f) / 2.7f;
                    parcel = At(3 + k, ActorKind.Parcel, Lerp(rearU, doorU, p), Lerp(rearD, doorD, p), 0, k);
                    parcel.Lift = .9f;
                }
                else { parcel = At(3 + k, ActorKind.Parcel, doorU, doorD, 0, k); }
                into.Add(parcel);
            }
        }

        // ---- Parking swap: one car pulls out and drives off, the car waiting behind reverses into the space.
        void Swap(float t, List<ActorPose> into)
        {
            const float slotD = SlotD, pullAt = 6f;
            float laneD = -Min(2.9f, Spot.Kerb - .5f);
            int a = Seed % 4, b = (a + 1 + (Seed / 4) % 3) % 4;

            float s = Drive(t - pullAt);
            if (s < 90f)
            {
                float merge = Smooth(s / 6f), mergeAhead = Smooth((s + .05f) / 6f);
                float d = Lerp(slotD, laneD, merge);
                var car = At(1, ActorKind.Car, s, d, 0, a);
                float heading = s > 0 ? frame.Heading(.05f, Lerp(slotD, laneD, mergeAhead) - d) : 0;
                car.Yaw += heading;
                car.Steer = Clamp(heading * 2.5f, -24, 24);
                car.Travel = s;
                car.Signal = t >= 3.5f && t < 9.5f ? -1 : 0;
                into.Add(car);
            }

            float u = -8f, bd = laneD, off = 0, travel = 0, steer = 0;
            if (t >= 8.5f && t < 13.5f) { u = -8f + 11.2f * Smooth((t - 8.5f) / 5f); travel = u + 8f; }
            else if (t >= 13.5f && t < 14.5f) { u = 3.2f; travel = 11.2f; }
            else if (t >= 14.5f)
            {
                float p = Smooth((t - 14.5f) / 7f);
                u = 3.2f * (1 - p);
                bd = Lerp(laneD, slotD, p);
                off = -16f * Sin(PI * p);
                steer = 16f * Sin(PI * p);
                travel = 11.2f - 3.4f * p;
            }
            var other = At(2, ActorKind.Car, u, bd, off, b);
            other.Travel = travel;
            other.Steer = steer;
            other.Signal = t < 21.5f ? 1 : 0;
            into.Add(other);
        }
    }
}
