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
        public const string Destination = "Nádražní";
        public enum Transfer { None, Wait, Board, View, Leave }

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
        internal static ReadOnlySpan<Vector3> Landings(bool destination) => destination ? Terminus : Andel;
        static Vector2 XZ(Vector3 p) => new Vector2(p.X, p.Z);
        public static Vector2 Pin => XZ(Andel[0]);

        public static bool AtStop(WalkModel person)
        {
            if (!person.Active) return false;
            var at = new Vector2(person.X, person.Z);
            foreach (var door in Andel)
            {
                var feet = XZ(door);
                var offset = at - feet;
                // Keep the whole body on the pavement side even when asking
                // for the next car while no coach is physically present.
                if (offset.LengthSquared() <= 1.25f * 1.25f &&
                    offset.X * .115f - offset.Y * .993f >= -.30f &&
                    person.CanApproach(feet, door.Y)) return true;
            }
            return false;
        }

        // Before transferring, require the same half-metre escape test as the
        // GT. A passing actor can block a door. Try the next, leaving the
        // visitor aboard if none is safe. Start facing along the platform.
        internal static bool TryLeave(WalkModel person)
        {
            var back = Vector2.Normalize(XZ(Terminus[0]) - XZ(Terminus[2]));
            var outwards = new Vector2(-back.Y, back.X);
            foreach (var door in Terminus)
            {
                var feet = XZ(door);
                if (!person.ExitPath(feet, back * .55f, door.Y) &&
                    !person.ExitPath(feet, outwards * .55f, door.Y) &&
                    !person.ExitPath(feet, -back * .55f, door.Y)) continue;
                if (person.TryLanding(feet, door.Y, -21.1f)) return true;
            }
            return false;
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
            pending = Transfer.None;
            elapsed = 0;
            ChooseView(false);
        }
    }
}
