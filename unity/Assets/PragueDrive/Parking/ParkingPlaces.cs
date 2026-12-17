using System;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>
    /// One optional precision parking place in district metres
    /// (+X east, +Z north, yaw clockwise from north, as DriveModel).
    /// Centre, width, length and yaw describe the target rectangle the whole
    /// GT footprint must fit in. Start is a suggested pose before the place.
    /// </summary>
    public sealed class ParkingPlace
    {
        public readonly string Id, Name, Hint, Source;
        public readonly float X, Z, Yaw, Width, Length;
        public readonly float StartX, StartZ, StartYaw;
        /// <summary>An unmarked or perpendicular bay accepts the GT facing either way.</summary>
        public readonly bool EitherDirection;

        public ParkingPlace(string id, string name, float x, float z, float yaw, float width, float length,
                            bool eitherDirection, float startX, float startZ, float startYaw, string hint, string source)
        {
            Id = id; Name = name; X = x; Z = z; Yaw = yaw; Width = width; Length = length;
            EitherDirection = eitherDirection; StartX = startX; StartZ = startZ; StartYaw = startYaw;
            Hint = hint; Source = source;
        }
    }

    /// <summary>
    /// The places offered. Positions come from Checks/Parking (kerb spaces
    /// behind the game's own parked cars) and Tools/Smichov/SouthCourt
    /// (bay SC03). Sizes are estimates, not surveyed markings.
    /// </summary>
    public static class ParkingPlaces
    {
        public static readonly ParkingPlace[] All =
        {
            new ParkingPlace("radlicka-kerb", "Radlická kerb near Anděl",
                -200.07f, -101.12f, 171.3f, 2.2f, 6.0f, false,
                -199.20f, -90.87f, 171.3f,
                "Pull alongside the parked car on your right, then reverse in behind it with the kerb on your right.",
                "Checks/Parking space at route station 311 m"),
            new ParkingPlace("pod-devinem-kerb", "Pod Děvínem hill kerb",
                -133.61f, -1937.45f, -55.3f, 2.2f, 6.0f, false,
                -126.74f, -1945.09f, -55.3f,
                "Uphill, pull alongside the parked car on your right, then reverse in behind it with the kerb on your right.",
                "Checks/Parking space at route station 2542 m"),
            new ParkingPlace("domovy-sc03", "Ženské domovy court bay SC03",
                -66.281f, -409.438f, 261.64f, 2.5f, 5.0f, true,
                -43f, -426.15f, -100f,
                "Through the raised gate, stop abreast of the bay on your left and reverse in, or drive in nose first.",
                "Tools/Smichov/SouthCourt court.json bay SC03"),
        };

        public static ParkingPlace Find(string id) => Array.Find(All, p => p.Id == id);
    }

    public enum ParkingStage { Ready, Approaching, Holding, Complete, Departed }

    /// <summary>
    /// Scores an optional precision park. Call Update once per frame with the
    /// GT pose after DriveModel.Step. No timer, no teleport: the attempt arms
    /// when the GT comes near, completes after a steady hold inside the place
    /// and stays complete until the GT leaves. Paused frames change nothing.
    /// </summary>
    public sealed class ParkingAttempt
    {
        public const float ArmRadius = 25, LeaveRadius = 30;
        public const float HoldSeconds = 1.5f, StillSpeed = .1f, MaxAngle = 10;
        const float MaxStep = .1f;   // a long hitch counts as at most 0.1 s of hold

        public readonly ParkingPlace Place;
        readonly float halfWidth, halfLength;

        public ParkingStage Stage { get; private set; }
        // Live feedback, valid on every update.
        public float Along { get; private set; }        // + the GT centre is ahead of the place centre
        public float Lateral { get; private set; }      // + to the right of the place centre line
        public float AngleError { get; private set; }   // degrees, + clockwise of the nearest accepted heading
        public float SideMargin { get; private set; }   // smallest footprint margin to a long edge (negative = over)
        public float EndMargin { get; private set; }    // smallest footprint margin to a short edge (negative = over)
        public bool Inside => SideMargin >= 0 && EndMargin >= 0;
        public bool FacingReverse { get; private set; } // parked opposite to Place.Yaw (EitherDirection only)
        public float Hold { get; private set; }         // seconds held still inside
        public float HoldProgress => Min(1, Hold / HoldSeconds);
        public int Contacts { get; private set; }       // contact events since the attempt armed
        // Result of the last completed attempt, 0–100 each.
        public float AngleScore { get; private set; }
        public float PositionScore { get; private set; }
        public float CleanScore { get; private set; }
        public float SteadyScore { get; private set; }
        public float Score { get; private set; }
        public float Best { get; private set; }
        public int Completions { get; private set; }

        bool touching;
        float holdDrift;
        float holdX, holdZ;

        /// <summary>Measure one attempt against the body present when it starts.</summary>
        public ParkingAttempt(ParkingPlace place, DriveModel car)
            : this(place, DriveModel.HalfWidth, car.ContactHalfLength) { }

        public ParkingAttempt(ParkingPlace place, float halfWidth = DriveModel.HalfWidth, float halfLength = DriveModel.HalfLength)
        {
            Place = place;
            this.halfWidth = halfWidth;
            this.halfLength = halfLength;
        }

        /// <summary>Clear the current attempt. The best score stays.</summary>
        public void Reset()
        {
            Stage = ParkingStage.Ready;
            Hold = 0; Contacts = 0; touching = false; holdDrift = 0;
            AngleScore = PositionScore = CleanScore = SteadyScore = Score = 0;
        }

        /// <summary>Clear the best score as well, e.g. for a new session.</summary>
        public void ClearBest() { Reset(); Best = 0; Completions = 0; }

        internal void RestoreBest(int score)
        {
            if (score > Best && score <= 100) Best = score;
        }

        /// <param name="seconds">Real frame delta. Zero or paused frames only refresh the feedback.</param>
        /// <param name="speed">Signed GT speed in m/s.</param>
        /// <param name="contact">The GT touches scenery, traffic or a kerb this frame.</param>
        public void Update(float seconds, float x, float z, float yaw, float speed, bool contact, bool paused = false)
        {
            Measure(x, z, yaw);
            if (paused || !(seconds > 0)) return;
            float dt = Min(seconds, MaxStep);
            float distance = Sqrt((x - Place.X) * (x - Place.X) + (z - Place.Z) * (z - Place.Z));

            if (Stage == ParkingStage.Ready)
            {
                if (distance > ArmRadius) return;
                Stage = ParkingStage.Approaching;
                Contacts = 0; Hold = 0; touching = false;
            }
            if (Stage == ParkingStage.Departed)
            {
                if (distance > LeaveRadius) Stage = ParkingStage.Ready;
                return;
            }
            if (Stage == ParkingStage.Complete)
            {
                if (!Inside) Stage = ParkingStage.Departed;
                return;
            }
            if (distance > LeaveRadius) { Stage = ParkingStage.Ready; return; }

            if (contact && !touching) ++Contacts;
            touching = contact;

            bool settled = Inside && Abs(AngleError) <= MaxAngle && Abs(speed) < StillSpeed && !contact;
            if (!settled)
            {
                // Rolling back out or moving again restarts the hold.
                Stage = ParkingStage.Approaching;
                Hold = 0;
                return;
            }
            if (Stage != ParkingStage.Holding)
            {
                Stage = ParkingStage.Holding;
                Hold = 0; holdDrift = 0; holdX = x; holdZ = z;
            }
            Hold += dt;
            holdDrift = Max(holdDrift, Sqrt((x - holdX) * (x - holdX) + (z - holdZ) * (z - holdZ)));
            if (Hold >= HoldSeconds) Finish();
        }

        void Finish()
        {
            float slackSide = Max(.01f, Place.Width / 2 - halfWidth);
            float slackEnd = Max(.01f, Place.Length / 2 - halfLength);
            AngleScore = 100 * Clamp01(1 - Abs(AngleError) / MaxAngle);
            // Centred scores 100; touching a line scores 0.
            PositionScore = 100 * Clamp01(Min(SideMargin / slackSide, EndMargin / slackEnd) * 2);
            CleanScore = 100 * Clamp01(1 - .34f * Contacts);
            SteadyScore = 100 * Clamp01(1 - holdDrift / .05f);
            Score = Round((AngleScore + PositionScore + CleanScore + SteadyScore) / 4);
            Best = Max(Best, Score);
            ++Completions;
            Stage = ParkingStage.Complete;
        }

        void Measure(float x, float z, float yaw)
        {
            float a = Place.Yaw * PI / 180, s = Sin(a), c = Cos(a);
            float dx = x - Place.X, dz = z - Place.Z;
            Along = dx * s + dz * c;
            Lateral = dx * c - dz * s;
            float err = Wrap(yaw - Place.Yaw);
            FacingReverse = false;
            if (Place.EitherDirection && Abs(err) > 90)
            {
                err = Wrap(err + 180);
                FacingReverse = true;
            }
            AngleError = err;
            float r = err * PI / 180, cr = Abs(Cos(r)), sr = Abs(Sin(r));
            float reachAlong = halfLength * cr + halfWidth * sr;
            float reachSide = halfWidth * cr + halfLength * sr;
            EndMargin = Place.Length / 2 - Abs(Along) - reachAlong;
            SideMargin = Place.Width / 2 - Abs(Lateral) - reachSide;
        }

        /// <summary>Short real-time cue for a HUD, in place terms.</summary>
        public string Cue()
        {
            switch (Stage)
            {
                case ParkingStage.Ready: return "";
                case ParkingStage.Complete: return $"Parked · {Score:0}";
                case ParkingStage.Departed: return $"Last park {Score:0} · best {Best:0}";
            }
            if (Abs(AngleError) > MaxAngle || (!Inside && Abs(AngleError) > 3))
                return AngleError > 0 ? $"Straighten {AngleError:0}° anticlockwise" : $"Straighten {-AngleError:0}° clockwise";
            if (SideMargin < 0)
            {
                bool left = Lateral > 0;   // in place terms; the driver's sides swap when facing back
                if (FacingReverse) left = !left;
                return $"{(left ? "Left" : "Right")} {-SideMargin:0.0} m";
            }
            if (EndMargin < 0)
            {
                bool ahead = Along > 0;
                if (FacingReverse) ahead = !ahead;
                return $"{(ahead ? "Back" : "Forward")} {-EndMargin:0.0} m";
            }
            if (Stage == ParkingStage.Holding) return $"Hold still {HoldSeconds - Hold:0.0} s";
            return "Inside · stop";
        }

        static float Clamp01(float v) => v < 0 ? 0 : v > 1 ? 1 : v;
        static float Wrap(float a) => ((a % 360) + 540) % 360 - 180;
    }
}
