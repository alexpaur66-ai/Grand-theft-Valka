using System;

namespace PragueDrive
{
    // The taxi job as a small state machine without Unity. Off until the
    // driver goes on duty, Looking while no fare is out, Waving while a fare
    // stands at the kerb, Riding once the fare is in the car. The fare is
    // paid through the callback when the car stops within DropRadius of the
    // destination street's point. There is no fail state: a fare who is left
    // waving too long, or too far behind, simply walks off.
    internal sealed class TaxiJob
    {
        internal enum Phase { Off, Looking, Waving, Riding }
        internal enum Event { None, Boarded, Paid, Gone }

        internal const float WaveSeconds = 120f;    // design
        internal const float GoneMetres = 250f;     // design
        internal const float LookSeconds = 8f;      // pause between fares (design)

        readonly Action<int> pay;
        float wait;

        internal Phase State { get; private set; }
        internal float FareX { get; private set; }
        internal float FareZ { get; private set; }
        internal string DestName { get; private set; } = "";
        internal float DestX { get; private set; }
        internal float DestZ { get; private set; }
        internal int Fare { get; private set; }
        internal int Trips { get; private set; }
        internal int Earned { get; private set; }

        internal TaxiJob(Action<int> pay) => this.pay = pay ?? throw new ArgumentNullException(nameof(pay));

        internal bool OnDuty => State != Phase.Off;
        internal bool WantsFare => State == Phase.Looking && wait >= LookSeconds;

        internal void GoOnDuty()
        {
            if (State != Phase.Off) return;
            State = Phase.Looking;
            wait = 0;
        }

        // Going off duty with a fare aboard drops the fare for nothing.
        internal void GoOffDuty()
        {
            State = Phase.Off;
            wait = 0;
            Fare = 0;
        }

        internal bool Offer(float fareX, float fareZ, string destName, float destX, float destZ)
        {
            if (State != Phase.Looking || string.IsNullOrEmpty(destName)) return false;
            FareX = fareX; FareZ = fareZ;
            DestName = destName; DestX = destX; DestZ = destZ;
            Fare = TaxiFare.Quote(TaxiFare.Distance(fareX, fareZ, destX, destZ));
            State = Phase.Waving;
            wait = 0;
            return true;
        }

        // Metres from the car to whatever it should head for now, or 0 off duty.
        internal float Target(float carX, float carZ) => State switch
        {
            Phase.Waving => TaxiFare.Distance(carX, carZ, FareX, FareZ),
            Phase.Riding => TaxiFare.Distance(carX, carZ, DestX, DestZ),
            _ => 0f,
        };

        internal Event Step(float seconds, float carX, float carZ, float speed, bool inCar)
        {
            if (!(seconds >= 0) || float.IsInfinity(seconds)) seconds = 0;
            wait += seconds;
            switch (State)
            {
                case Phase.Waving:
                {
                    float metres = TaxiFare.Distance(carX, carZ, FareX, FareZ);
                    if (wait > WaveSeconds || metres > GoneMetres)
                    {
                        State = Phase.Looking;
                        wait = 0;
                        Fare = 0;
                        return Event.Gone;
                    }
                    if (inCar && TaxiFare.CanBoard(metres, speed))
                    {
                        State = Phase.Riding;
                        wait = 0;
                        return Event.Boarded;
                    }
                    return Event.None;
                }
                case Phase.Riding:
                    if (inCar && TaxiFare.CanDrop(TaxiFare.Distance(carX, carZ, DestX, DestZ), speed))
                    {
                        pay(Fare);
                        Earned += Fare;
                        Trips++;
                        State = Phase.Looking;
                        wait = 0;
                        return Event.Paid;
                    }
                    return Event.None;
                default:
                    return Event.None;
            }
        }
    }
}
