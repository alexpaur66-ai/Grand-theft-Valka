using System;
using System.Globalization;
using System.IO;
using static System.MathF;

namespace PragueDrive
{
    // What the stop display shows for one service at its boarding platform.
    enum BoardState { BoardNow, AtStop, Arriving, Due, Delayed, Departed, OnRequest }

    // A stop display that only reads a StreetTram's own simulated state.
    // Minutes are shown only while the coach moves freely toward the stop;
    // a coach standing short of the platform (signal, parked car, walker,
    // terminus hold) shows Delayed, never a countdown. Paused frames do not
    // call Update, so the display freezes with the simulation clock.
    sealed class ArrivalBoard
    {
        // StreetTram's kinematics and the return coach's reverse limit.
        const float Acceleration = 1.18f, Deceleration = 1.5f, ReverseLimit = 6, Turnaround = 3;
        const float Dwell = 7.8f, ArrivingWithin = 30, DepartedFor = 45, Refresh = 1;
        const int MaxMinutes = 30;
        static readonly string[] Minutes = BuildMinutes();

        readonly StreetTram tram;
        readonly float[] limit;
        readonly int board, end;
        float clock, sinceDeparture = float.PositiveInfinity;
        float lastStation = float.NaN;

        public readonly string Destination;
        public BoardState State { get; private set; } = BoardState.OnRequest;
        /// <summary>Free-run estimate in seconds, NaN unless State is Due or Arriving.</summary>
        public float Estimate { get; private set; } = float.NaN;
        /// <summary>Right-hand text; one of a fixed set of cached strings.</summary>
        public string Status { get; private set; } = "";
        /// <summary>Incremented whenever Status changes, so a view can skip unchanged frames.</summary>
        public int Revision { get; private set; }

        internal ArrivalBoard(StreetTram tram, string trackCsv, string destination)
        {
            this.tram = tram ?? throw new ArgumentNullException(nameof(tram));
            Destination = destination;
            var lines = trackCsv.Split(new[] { '\n' }, StringSplitOptions.RemoveEmptyEntries);
            if (lines.Length < 80 || lines[0].Trim().TrimStart('\ufeff') != "x,z,wire,limit,andel")
                throw new InvalidDataException("Expected a metre-spaced tram line.");
            limit = new float[lines.Length - 1];
            board = -1;
            for (int i = 0; i < limit.Length; ++i)
            {
                var row = lines[i + 1].Trim().Split(',');
                limit[i] = float.Parse(row[3], CultureInfo.InvariantCulture);
                if (row[4] == "1") board = i;
            }
            end = limit.Length - 1 - 10;
            if (board < 0) throw new InvalidDataException("Missing boarding stop.");
            Set(BoardState.OnRequest, float.NaN);
            Update(0);
        }

        static string[] BuildMinutes()
        {
            var text = new string[MaxMinutes + 1];
            for (int i = 1; i <= MaxMinutes; ++i) text[i] = i + " min";
            text[0] = "1 min";
            return text;
        }

        float Limit(float s, bool reverse)
        {
            int i = Math.Clamp((int)s, 0, limit.Length - 1);
            return reverse ? Min(ReverseLimit, limit[i]) : limit[i];
        }

        // Time to come to rest at the platform with nothing in the way,
        // following the same accelerate, limit and brake rules as the coach.
        internal float FreeRun(float from, float speed, int direction)
        {
            float distance = (board - from) * direction;
            if (distance <= 0) return 0;
            float time = 0, travelled = 0;
            const float Step = .5f;
            bool reverse = direction < 0;
            while (travelled < distance)
            {
                float d = Min(Step, distance - travelled);
                float mid = travelled + d * .5f;
                float v = Min(Limit(from + direction * mid, reverse),
                          Min(Sqrt(2 * Deceleration * (distance - mid)),
                              Sqrt(speed * speed + 2 * Acceleration * mid)));
                time += d / Max(v, .25f);
                travelled += d;
            }
            return time;
        }

        void Set(BoardState state, float estimate)
        {
            string text;
            switch (state)
            {
                case BoardState.BoardNow: text = "board now"; break;
                case BoardState.AtStop: text = "at stop"; break;
                case BoardState.Arriving: text = "arriving"; break;
                case BoardState.Due: text = Minutes[Math.Min(MaxMinutes, (int)Ceiling(estimate / 60))]; break;
                case BoardState.Delayed: text = "delayed"; break;
                case BoardState.Departed: text = "departed"; break;
                default: text = "on request"; break;
            }
            State = state;
            Estimate = state == BoardState.Due || state == BoardState.Arriving ? estimate : float.NaN;
            if (!ReferenceEquals(text, Status))
            {
                Status = text;
                ++Revision;
            }
        }

        /// <summary>Advance with simulation seconds after the coach has stepped.</summary>
        public void Update(float seconds)
        {
            if (!(seconds >= 0) || float.IsInfinity(seconds)) return;
            float s = tram.Station;
            bool atBoard = s == board && tram.Speed == 0 && tram.StopType != TramStop.None;
            // Leaving the platform starts the departed notice.
            if (lastStation == board && s > board && !tram.Repositioning) sinceDeparture = 0;
            else sinceDeparture += seconds;
            lastStation = s;
            clock += seconds;
            // Door and boarding states follow the coach on the same frame,
            // so the display and the E prompt can never disagree.
            if (tram.SafeBoarding) { Set(BoardState.BoardNow, float.NaN); return; }
            if (atBoard) { Set(BoardState.AtStop, float.NaN); return; }
            if (clock < Refresh && seconds > 0 && (State == BoardState.Due || State == BoardState.Arriving)
                && tram.Speed > 0) return;
            clock = 0;
            Classify(s);
        }

        void Classify(float s)
        {
            bool reverse = tram.Repositioning;
            bool toward = reverse ? s > board : s < board;
            if (toward)
            {
                // Nothing physical moves a standing coach toward the platform
                // until whatever holds it clears, so no number is honest.
                if (tram.Speed == 0) { Set(BoardState.Delayed, float.NaN); return; }
                float eta = FreeRun(s, tram.Speed, reverse ? -1 : 1);
                Set(eta <= ArrivingWithin ? BoardState.Arriving : BoardState.Due, eta);
                return;
            }
            // Doors shut on the platform: the coach is leaving.
            if (s == board && !reverse) { Set(BoardState.Departed, float.NaN); return; }
            // The return coach turns round at Anděl and runs back empty. Its
            // dwell and turnaround are fixed, so the estimate is an upper
            // bound by at most one dwell plus turnaround (10.8 s).
            if (tram.IsReturn && !tram.Aboard && s >= end && tram.Speed == 0)
            {
                Set(BoardState.Due, Dwell + Turnaround + FreeRun(end, 0, -1));
                return;
            }
            if (sinceDeparture < DepartedFor || tram.Aboard) { Set(BoardState.Departed, float.NaN); return; }
            if (!tram.IsReturn) { Set(BoardState.OnRequest, float.NaN); return; }
            Set(tram.Speed == 0 ? BoardState.Delayed : BoardState.Departed, float.NaN);
        }
    }
}
