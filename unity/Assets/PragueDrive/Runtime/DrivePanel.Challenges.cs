using System;
using UnityEngine;

namespace PragueDrive
{
    sealed partial class DrivePanel
    {
        const float ChallengeWidth = 326;

        void ChallengeHud(PragueGame game)
        {
            if (Event.current.type != EventType.Repaint || game.OnFoot) return;
            var challenges = game.Challenges;
            if (challenges.Parking == null && !challenges.HillSelected) return;

            float x = width - ChallengeWidth - 28, y = 28;
            if (!challenges.Available)
            {
                ChallengeFrame(x, y, 72, challenges.HillSelected ? "HILL RUN" : "PRECISION PARK", "");
                ChallengeText(x, y + 29, "Use the Vltava GT", 22, Cream);
            }
            else if (challenges.Parking is ParkingAttempt parking) ParkingHud(game, parking, x, y);
            else HillHud(game, x, y);
        }

        void ChallengeFrame(float x, float y, float h, string title, string status)
        {
            Box(x, y, ChallengeWidth, h, Ink, 7);
            Box(x, y + 9, 3, 21, Mint);
            Text(x + 14, y + 7, 170, 24, title, 16, Gold, compact);
            Text(x + 185, y + 7, ChallengeWidth - 199, 24, status, 16, Mint, compact, TextAnchor.MiddleRight);
        }

        void ChallengeText(float x, float y, string text, int size, Color color)
            => Text(x + 14, y, ChallengeWidth - 28, 28, text, size, color, compact);

        static string ParkingName(ParkingPlace place) => place.Id switch
        {
            "radlicka-kerb" => "Radlická kerb",
            "pod-devinem-kerb" => "Pod Děvínem kerb",
            _ => "Ženské domovy · SC03"
        };

        void ParkingHud(PragueGame game, ParkingAttempt park, float x, float y)
        {
            string best = park.Best > 0 || park.Completions > 0 ? $"BEST  {park.Best:0}" : "";
            bool ready = park.Stage == ParkingStage.Ready;
            ChallengeFrame(x, y, ready ? 91 : 196, "PRECISION PARK", best);
            ChallengeText(x, y + 28, ParkingName(park.Place), 24, Cream);
            if (ready)
            {
                ChallengeText(x, y + 59, park.Place.EitherDirection ? "Approach through the raised south gate" :
                    "Approach beside the parked car", 17, Steel);
                return;
            }

            ParkingDiagram(park, x + 13, y + 64);
            float tx = x + 145;
            float distance = Mathf.Sqrt(park.Along * park.Along + park.Lateral * park.Lateral);
            float angle = Mathf.Abs(park.AngleError);
            bool complete = park.Stage == ParkingStage.Complete;
            bool departed = park.Stage == ParkingStage.Departed;
            if (complete || departed)
            {
                Text(tx, y + 61, 168, 33, complete ? $"Parked   {park.Score:0} / 100" : $"Last park   {park.Score:0} / 100",
                    22, Mint, compact);
                Text(tx, y + 98, 168, 25, $"Line {park.PositionScore:0}  ·  Angle {park.AngleScore:0}", 17, Steel, compact);
                Text(tx, y + 121, 168, 24, $"Clean {park.CleanScore:0}  ·  Steady {park.SteadyScore:0}", 17, Steel, compact);
                Text(tx, y + 153, 168, 27, departed ?
                    game.Car.BodySpeed < ParkingAttempt.StillSpeed ? "ENTER / A   Retry" : "Stop to retry" :
                    "Pull out to try again", 17, Cream, compact);
                return;
            }

            string cue = distance > 7 ? "Line up with the bay" : angle > 90 ? "Face along the kerb" :
                angle > ParkingAttempt.MaxAngle || !park.Inside && angle > 3 ? "Straighten" :
                park.Stage == ParkingStage.Holding ? "Hold still" : park.Cue();
            Text(tx, y + 61, 168, 33, cue, 22, park.Inside ? Mint : Cream, compact);
            Text(tx, y + 99, 168, 24, $"Heading error   {angle:0}°", 17, Steel, compact);
            Text(tx, y + 122, 168, 24, $"To bay centre   {distance:0.0} m", 17, Steel, compact);
            string hold = park.Stage == ParkingStage.Holding
                ? $"{Mathf.Max(0, ParkingAttempt.HoldSeconds - park.Hold):0.0} s left"
                : park.Inside ? "Stop to begin the hold" : "Shift   Slow manoeuvres";
            Text(tx, y + 149, 168, 26, hold, 16, Cream, compact);
            Box(tx, y + 179, 168, 4, Border, 2);
            if (park.HoldProgress > 0) Box(tx, y + 179, 168 * park.HoldProgress, 4, Mint, 2);
        }

        static void ParkingDiagram(ParkingAttempt park, float x, float y)
        {
            const float w = 117, h = 119, scale = 14;
            var centre = new Vector2(x + w * .5f, y + h * .5f);
            Box(x, y, w, h, Sea, 4);
            float bw = park.Place.Width * scale, bl = park.Place.Length * scale;
            float bx = centre.x - bw * .5f, by = centre.y - bl * .5f;
            Color line = park.Inside ? Mint : Steel;
            Box(bx, by, bw, bl, Slate);
            Box(bx, by, 1.5f, bl, line);
            Box(bx + bw - 1.5f, by, 1.5f, bl, park.Place.EitherDirection ? line : Gold);
            Box(bx, by, bw, 1.5f, line);
            Box(bx, by + bl - 1.5f, bw, 1.5f, line);
            for (int i = -2; i <= 2; ++i)
                Box(centre.x - .5f, centre.y + 10 * i - 2, 1, 4, line);

            float angle = park.AngleError + (park.FacingReverse ? 180 : 0);
            float rad = angle * Mathf.Deg2Rad, s = Mathf.Abs(Mathf.Sin(rad)), c = Mathf.Abs(Mathf.Cos(rad));
            float hw = DriveModel.HalfWidth * scale, hl = DriveModel.HalfLength * scale;
            float rx = c * hw + s * hl + 3, ry = s * hw + c * hl + 3;
            float px = Mathf.Clamp(centre.x + park.Lateral * scale, x + rx, x + w - rx);
            float py = Mathf.Clamp(centre.y - park.Along * scale, y + ry, y + h - ry);
            bool offDiagram = px != centre.x + park.Lateral * scale || py != centre.y - park.Along * scale;
            var original = GUI.matrix;
            try
            {
                GUIUtility.RotateAroundPivot(angle, new Vector2(px, py));
                Box(px - hw, py - hl, 2 * hw, 2 * hl, offDiagram ? Steel : park.Inside ? Mint : Aqua, 4);
                Box(px - hw + 3, py - hl + 9, 2 * hw - 6, 12, Sea, 3);
                Box(px - hw + 3, py + hl - 13, 2 * hw - 6, 7, Sea, 2);
                Box(px - 4, py - hl + 3, 8, 2, Cream);
            }
            finally { GUI.matrix = original; }
        }

        void HillHud(PragueGame game, float x, float y)
        {
            var challenges = game.Challenges;
            var run = challenges.Hill;
            if (run.State == HillRunState.Armed || run.State == HillRunState.Running)
            {
                bool armed = run.State == HillRunState.Armed;
                int count = run.Course.Gates.Length - 1;
                bool compare = !armed && challenges.Pace.Active;
                ChallengeFrame(x, y, compare ? 180 : 151, "HILL RUN", armed ? "ARMED" : $"GATE {run.NextGate} / {count}");
                ChallengeText(x, y + 29, armed ? "Cross the Anděl start line" : run.NextGateName, 23, Cream);
                HillMetric(x + 14, y + 62, "TO LINE", $"{Mathf.CeilToInt(Mathf.Max(0, run.NextGateDistance))} m");
                HillMetric(x + 112, y + 62, "TIME", RunTime(run.Elapsed));
                HillMetric(x + 210, y + 62, "CLEAN SCORE", $"{run.Score:0} pts");
                for (int i = 0; i < count; ++i)
                {
                    float segment = (ChallengeWidth - 28) / count;
                    Box(x + 14 + segment * i, y + 112, segment - 3, 3,
                        i < run.Splits.Count ? Mint : i + 1 == run.NextGate ? Gold : Border, 1);
                }
                string cue = armed ? "Clock starts at the line" :
                    run.NextGateDistance < -4 ? "Outside the gate · return to its approach" :
                    game.Car.Impact > .02f ? "Contact · clean score reduced" :
                    game.Car.Kph > HillRun.SpeedLimitKph ? "Ease off · 50 km/h scoring limit" :
                    game.Car.SurfaceWeight(DriveSurfaceKind.Sidewalk) > .5f ? "Keep the wheels on the road" :
                    run.LateralAccel > HillRun.LateralLimit ? "Take the bend more gently" : "Follow the gold route";
                if (compare) HillPace(challenges.Pace, x, y + 120);
                ChallengeText(x, y + (compare ? 148 : 119), cue, 16, Steel);
                return;
            }

            bool finished = run.State == HillRunState.Finished, ended = run.State == HillRunState.Void;
            string best = float.IsNaN(run.BestScore) ? "" : $"BEST  {run.BestScore:0}";
            ChallengeFrame(x, y, finished ? 158 : ended ? 138 : 113, "HILL RUN",
                finished && run.NewBest ? "NEW BEST" : best);
            if (finished)
            {
                ChallengeText(x, y + 28, $"Kesnerka  ·  {run.Score:0} / 1000", 25, Mint);
                ChallengeText(x, y + 58, $"{RunTime(run.Elapsed)}   ·   {run.Contacts} {(run.Contacts == 1 ? "contact" : "contacts")}" +
                    $"   ·   {run.SpeedingSeconds:0.0} s over 50", 18, Cream);
                ChallengeText(x, y + 82,
                    $"Harsh inputs {run.HarshSeconds:0.0} s   ·   Pavement {run.PavementSeconds:0.0} s", 16, Steel);
                ChallengeText(x, y + 115, "Return to Anděl to try again", 17, Steel);
            }
            else if (ended)
            {
                ChallengeText(x, y + 28, "Run ended", 25, Cream);
                ChallengeText(x, y + 60, HillEndReason(run.VoidReason), 19, Gold);
                ChallengeText(x, y + 94, challenges.CanArm(game.Car, game.OnFoot) ? "ENTER / A   Try again" :
                    "Return to the Anděl start", 17, Steel);
            }
            else
            {
                ChallengeText(x, y + 28, "Anděl to Kesnerka", 24, Cream);
                ChallengeText(x, y + 57, "3.1 km   ·   Score for clean driving", 17, Steel);
                ChallengeText(x, y + 81, challenges.CanArm(game.Car, game.OnFoot) ? "ENTER / A   Arm the run" :
                    "Stop before the Anděl start line", 18, Gold);
            }
        }

        void HillPace(PaceLine pace, float x, float y)
        {
            bool split = pace.FlashRemaining > 0;
            float gap = split ? pace.FlashDelta : pace.LiveDelta;
            string label = split ? $"LINE {pace.FlashGate}" :
                pace.Mode == PaceMode.Gates ? "EST. GAP" : "VS BEST";
            string sign = Mathf.Abs(gap) < .05f ? "" : gap < 0 ? "−" : "+";
            Color ink = gap < -.049f ? Mint : gap > .049f ? Gold : Cream;
            Text(x + 14, y, 70, 24, label, 15, Steel, compact);
            Text(x + 83, y, 96, 24, $"{sign}{Mathf.Abs(gap):0.0} s", 19, ink, compact);
            // Compare progress within the current gate. Keep both ticks visible at a tie.
            const float track = 131;
            float left = x + 177;
            Box(left, y + 11, track + 4, 3, Border, 1);
            Box(left + track * pace.BestProgress, y + 4, 4, 8, Mint, 1);
            Box(left + track * pace.YouProgress, y + 13, 4, 8, Cream, 1);
        }

        void HillMetric(float x, float y, string label, string value)
        {
            Text(x, y, 93, 20, label, 13, Steel, compact);
            Text(x, y + 15, 93, 30, value, 22, Cream, compact);
        }

        static string RunTime(float seconds)
        {
            int tenths = Mathf.FloorToInt(seconds * 10);
            return $"{tenths / 600}:{tenths / 10 % 60:00}.{tenths % 10}";
        }

        static string HillEndReason(HillRunVoid reason) => reason switch
        {
            HillRunVoid.LeftCar => "You left the GT",
            HillRunVoid.ChangedCar => "You switched cars",
            HillRunVoid.WrongWay => "Wrong way across the course",
            HillRunVoid.SkippedGate => "A gate was missed",
            HillRunVoid.LeftCourse => "You left the course",
            HillRunVoid.Discontinuity => "Recovery or travel ended the run",
            HillRunVoid.Jump => "The GT left the road",
            _ => "Run cancelled"
        };

        static string ChallengeMapNote(PragueGame game)
        {
            var challenges = game.Challenges;
            if (!challenges.HillSelected && challenges.Parking == null) return null;
            if (!challenges.Available) return "Use the Vltava GT for this challenge.";
            if (game.OnFoot) return "Return to the GT to take part.";
            if (challenges.Parking is ParkingAttempt park)
            {
                if (park.Stage == ParkingStage.Complete) return $"Parked   {park.Score:0} / 100";
                return park.Place.EitherDirection ? "Enter through the raised south gate." : "Shift for a slow reverse behind the car.";
            }
            return challenges.Hill.State switch
            {
                HillRunState.Armed => "Armed. Cross the start line to begin.",
                HillRunState.Running => $"Paused   ·   {RunTime(challenges.Hill.Elapsed)}   ·   {challenges.Hill.Score:0} pts",
                HillRunState.Finished => $"Finished   ·   {challenges.Hill.Score:0} / 1000",
                _ => "Stop before the line and press Enter to arm."
            };
        }

        static bool NearHillStart(PragueGame game) => game.Challenges.HillSelected && game.Pin.Metres < 28;

        static void ChallengeGates(PragueGame game, Rect area, float west, float north, float scale, bool overview)
        {
            var challenges = game.Challenges;
            if (!challenges.HillSelected || !overview && !challenges.HillDriving && !NearHillStart(game) ||
                Event.current.type != EventType.Repaint) return;
            var run = challenges.Hill;
            var gates = run.Course.Gates;
            int next = challenges.HillDriving ? run.NextGate : run.State == HillRunState.Finished ? gates.Length : 0;
            for (int i = 0; i < gates.Length; i++)
            {
                var gate = gates[i];
                float x = area.x + (gate.X - west) * scale, y = area.y + (north - gate.Z) * scale;
                float room = Mathf.Min(Mathf.Min(x - area.x, area.xMax - x), Mathf.Min(y - area.y, area.yMax - y));
                if (room < 6) continue;
                if (i == next)
                {
                    var original = GUI.matrix;
                    var point = new Vector2(x, y);
                    float half = Mathf.Min(Mathf.Max(4, gate.HalfWidth * scale), room - 2);
                    GUIUtility.RotateAroundPivot(Mathf.Atan2(gate.DirX, gate.DirZ) * Mathf.Rad2Deg, point);
                    Box(x - half, y - 2.5f, 2 * half, 5, Sea, 2);
                    Box(x - half + 1, y - 1.5f, 2 * half - 2, 3, Mint, 1);
                    GUI.matrix = original;
                }
                else
                {
                    float radius = i == gates.Length - 1 ? 4 : 3;
                    Box(x - radius, y - radius, 2 * radius, 2 * radius, i < next ? Steel : Gold, radius);
                }
            }
        }
    }
}
