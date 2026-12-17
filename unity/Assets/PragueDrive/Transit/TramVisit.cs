using System;
using System.Numerics;

namespace PragueDrive
{
    // A platform transfer is a short cut, like entering the GT. The gap to the
    // lowest tread exceeds the normal step limit at every door. Never remove
    // coach collisions for a pedestrian or snap a walker through the coach.
    internal sealed class TramVisit
    {
        public const string Stop = "Anděl tram";
        public const string ReturnStop = "Nádražní tram to Anděl";
        public const string Destination = "Nádražní";
        public const string ReturnDestination = "Anděl";
        public enum Transfer { None, Wait, Board, View, Leave }
        internal StreetTram Selected { get; private set; }

        // Metres in district coordinates. Matched against TramRide/doors.csv in
        // the actor check. The rear door is the shortest walk to the parked GT.
        static readonly Vector3[] Andel = {
            new Vector3(-27.277f, .342f, -9.551f),
            new Vector3(-21.917f, .316f, -8.899f),
            new Vector3(-16.555f, .286f, -8.257f)
        };
        static readonly Vector3[] Terminus = {
            new Vector3(53.867f, .571f, -122.798f),
            new Vector3(55.801f, .590f, -127.840f),
            new Vector3(57.930f, .601f, -132.807f)
        };
        // ReturnTrip/return.json, east pavement at Nádražní and the north
        // pavement beside the mapped Anděl U1040Z2 stop.
        static readonly Vector3[] ReturnBoard = {
            new Vector3(61.948f, .647f, -120.572f),
            new Vector3(60.049f, .602f, -115.517f),
            new Vector3(58.150f, .565f, -110.462f)
        };
        static readonly Vector3[] ReturnArrive = {
            new Vector3(-68.899f, 1.429f, -6.314f),
            new Vector3(-74.260f, 1.555f, -6.952f),
            new Vector3(-79.621f, 1.660f, -7.580f)
        };
        internal static ReadOnlySpan<Vector3> Landings(bool destination, bool returning = false) =>
            returning ? (destination ? ReturnArrive : ReturnBoard) : destination ? Terminus : Andel;
        static Vector2 XZ(Vector3 p) => new Vector2(p.X, p.Z);
        public static Vector2 Pin => XZ(Andel[0]);
        // The north crossing reaches the front door first.
        public static Vector2 ReturnPin => XZ(ReturnBoard[2]);

        static Vector2 Along(ReadOnlySpan<Vector3> doors) => Vector2.Normalize(XZ(doors[2]) - XZ(doors[0]));
        static Vector2 Outward(Vector2 along) => new Vector2(along.Y, -along.X);

        public static bool AtStop(WalkModel person, bool returning = false)
        {
            if (!person.Active) return false;
            var at = new Vector2(person.X, person.Z);
            var doors = Landings(false, returning);
            var outward = Outward(Along(doors));
            foreach (var door in doors)
            {
                var feet = XZ(door);
                var offset = at - feet;
                // Keep the whole body on the pavement side even when asking
                // for the next car while no coach is physically present.
                if (offset.LengthSquared() <= 1.25f * 1.25f &&
                    Vector2.Dot(offset, outward) >= -.30f &&
                    person.CanApproach(feet, door.Y)) return true;
            }
            return false;
        }

        internal static bool NearReturn(WalkModel person) =>
            person.Active && Vector2.DistanceSquared(new Vector2(person.X, person.Z), XZ(Terminus[1])) < 12*12;

        // Before transferring, require the same half-metre escape test as the
        // GT. A passing actor can block a door. Try the next, leaving the
        // visitor aboard if none is safe. Start facing along the platform.
        internal static bool TryLeave(WalkModel person, StreetTram tram, DriveModel car)
        {
            if (!person.Active || tram.StopType != TramStop.FarEnd || !tram.SafeAlighting) return false;
            var doors = Landings(true, tram.IsReturn);
            var back = -Along(doors);
            var outwards = Outward(-back);
            for (int i = 0; i < doors.Length; ++i)
            {
                if (!tram.CanRelease(car, i - 1)) continue;
                var door = doors[i];
                var feet = XZ(door);
                if (!person.ExitPath(feet, back * .55f, door.Y) &&
                    !person.ExitPath(feet, outwards * .55f, door.Y) &&
                    !person.ExitPath(feet, -back * .55f, door.Y)) continue;
                // No actor or contact can advance between the preflight and
                // release. A blocked escape leaves both actors unchanged.
                if (person.TryLanding(feet, door.Y, tram.IsReturn ? 83.4f : -21.1f)) return tram.Release(car, i - 1);
            }
            return false;
        }

        // Only an offscreen service reset needs a cut. If the tram is
        // already stopping, reserve its doors immediately so a late boarding
        // press cannot lose the opening during the short fade.
        internal TramWait Call(WalkModel person, StreetTram tram, DriveModel car)
        {
            if (Busy || Selected?.Aboard == true || !AtStop(person, tram.IsReturn)) return TramWait.TooFar;
            var answer = tram.CanWait(car, person.Body);
            if (answer > TramWait.Holding) return answer;
            if (Selected != tram) Selected?.CancelWait();
            Selected = tram;
            person.StopAndFace(tram.IsReturn ? -110.59f : -6.61f);
            if (answer == TramWait.Moved) Begin(Transfer.Wait);
            else
            {
                tram.RequestWait(car, person.Body);
                if (tram.SafeBoarding) Begin(Transfer.Board);
            }
            return answer;
        }

        internal Transfer Advance(float dt, WalkModel person, StreetTram tram, DriveModel car)
        {
            if (Selected != null && Selected != tram) return Transfer.None;
            var doors = Landings(false, tram.IsReturn);
            if (tram.Waiting && (!person.Active ||
                Vector2.DistanceSquared(new Vector2(person.X, person.Z), XZ(doors[1])) > 9 * 9))
                tram.CancelWait();

            var action = Step(dt);
            switch (action)
            {
                case Transfer.Wait:
                    if (!AtStop(person, tram.IsReturn) || tram.RequestWait(car, person.Body) > TramWait.Holding)
                        return Transfer.None;
                    break;
                case Transfer.Board:
                    if (!AtStop(person, tram.IsReturn) || !tram.Board(car, person.Body)) return Transfer.None;
                    ChooseView(false);
                    break;
                case Transfer.View:
                    if (!tram.Aboard) return Transfer.None;
                    ChooseView(true);
                    break;
                case Transfer.Leave:
                    if (!TryLeave(person, tram, car)) return Transfer.None;
                    break;
            }
            if (!Busy && !tram.Waiting && !tram.Aboard) Selected = null;
            return action;
        }

        // Points in the coach frame, +X to the doors and +Z to the driver.
        // Keeping the eye fixed relative to the shell prevents drift at bends.
        static readonly (Vector3 eye, float yaw, float pitch, string name)[] Views = {
            (new Vector3(.834f, 1.985f, 3.882f), 78, 7, "Right window"),
            (new Vector3(-.834f, 1.985f, -4.930f), -83, 9, "Left window"),
            (new Vector3(-.300f, 2.484f, 1.600f), 8, 11, "Aisle")
        };
        int place;
        public Vector3 Eye => Views[place].eye;
        public string View => Views[place].name;
        public float Yaw { get; private set; }
        public float Pitch { get; private set; }

        public void ChooseView(bool next)
        {
            place = next ? (place + 1) % Views.Length : 0;
            Yaw = Views[place].yaw;
            Pitch = Views[place].pitch;
        }

        public void Look(float horizontal, float vertical)
        {
            if (Busy) return;
            Yaw = MathF.IEEERemainder(Yaw + horizontal, 360);
            Pitch = Math.Clamp(Pitch + vertical, -82, 82);
        }

        // The caller performs the transfer only on the fully hidden frame.
        // Map, pause and photo mode stop the clock. A cut cannot fire twice.
        const float Fade = .20f;
        Transfer pending;
        float elapsed;
        public bool Busy => pending != Transfer.None || elapsed > 0;
        public float Cover => elapsed * elapsed * (3 - 2 * elapsed);

        public bool Begin(Transfer action)
        {
            if (Busy || action == Transfer.None) return false;
            pending = action;
            return true;
        }

        public Transfer Step(float seconds)
        {
            if (!Busy || !(seconds > 0)) return Transfer.None;
            if (pending == Transfer.None)
            {
                elapsed = Math.Max(0, elapsed - seconds / Fade);
                return Transfer.None;
            }
            elapsed = Math.Min(1, elapsed + seconds / Fade);
            if (elapsed < 1) return Transfer.None;
            var action = pending;
            pending = Transfer.None;
            return action;
        }

        public void Reset()
        {
            Selected?.CancelWait();
            Selected = null;
            pending = Transfer.None;
            elapsed = 0;
            ChooseView(false);
        }
    }
}
