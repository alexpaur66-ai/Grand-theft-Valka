using System.Numerics;

namespace PragueDrive
{
    // Read-only planning probes on the walker's own contact rules. They use
    // the same footing, step height, grade and swept body as WalkModel.Step,
    // against walls, treads and the parked GT. Traffic and residents move,
    // so they are left to the live walk rather than baked into a route.
    public sealed partial class WalkModel
    {
        internal const float BodyHalf = Half, StepReach = Reach;
        internal Vector2 Position => point;
        internal Vector2 ParkedCentre => Center;

        /// <summary>The two door landings used by TryExit, in the same order.</summary>
        internal Vector2 DoorLanding(int side) =>
            parkedBody == VehicleBody.Saloon ? SaloonLanding(side) : Center + Right*(side*(DriveModel.HalfWidth + .72f));

        internal Vector2 ParkedRight => Right;

        /// <summary>
        /// True when the static passage from the door edge to its landing is
        /// open, the same test TryEnter makes from that landing. Live actors
        /// are left out: they move, and LiveClear reports them separately.
        /// </summary>
        internal bool DoorPassage(int side)
        {
            if (!Active) return false;
            Vector2 door = Center + Right*(side*parked.HalfWidth), leg = DoorLanding(side) - door;
            if (leg.LengthSquared() > Reach*Reach) return false;
            var sweep = new Sweep { Start = door, Delta = leg, Fraction = 1 };
            if (cells.TryGetValue((Cell(door.X), Cell(door.Y)), out var local))
                foreach (var b in local) sweep.Test(in b);
            if (sweep.Fraction < 1) return false;
            float level = car.BodyHeight;
            int count = System.Math.Max(1, (int)System.MathF.Ceiling(leg.Length() / .08f));
            for (int i = 0; i <= count; ++i)
            {
                if (!Footing(door + leg*(i/(float)count), level, out var landing)) return false;
                level = landing.Height;
            }
            return true;
        }

        /// <summary>True when no live vehicle, tram or resident crosses the body's sweep along the leg.</summary>
        internal bool LiveClear(Vector2 from, Vector2 to)
        {
            // A sweep only sees boxes within one reach of its start, so walk the leg in pieces.
            Vector2 leg = to - from;
            int pieces = System.Math.Max(1, (int)System.MathF.Ceiling(leg.Length() / (Reach*.9f)));
            Vector2 step = leg / pieces;
            for (int p = 0; p < pieces; ++p)
            {
                var sweep = new Sweep { Start = from + step*p, Delta = step, Fraction = 1 };
                foreach (var b in moving) sweep.Test(in b);
                foreach (var b in residents) sweep.Test(in b);
                if (sweep.Fraction < 1) return false;
            }
            return true;
        }

        /// <summary>True when no live vehicle or tram crosses the body's sweep along the leg. Residents are left out.</summary>
        internal bool TrafficClear(Vector2 from, Vector2 to)
        {
            Vector2 leg = to - from;
            int pieces = System.Math.Max(1, (int)System.MathF.Ceiling(leg.Length() / (Reach*.9f)));
            Vector2 step = leg / pieces;
            for (int p = 0; p < pieces; ++p)
            {
                var sweep = new Sweep { Start = from + step*p, Delta = step, Fraction = 1 };
                foreach (var b in moving) sweep.Test(in b);
                if (sweep.Fraction < 1) return false;
            }
            return true;
        }

        internal float LevelAt(Vector2 at) => Support(at, sample(at.X, at.Y)).Height;
        internal DriveSurfaceKind KindAt(Vector2 at) => Support(at, sample(at.X, at.Y)).Kind;

        /// <summary>
        /// True when the body can walk the straight leg from a standing level.
        /// Legs longer than one reach are checked in equal pieces.
        /// </summary>
        internal bool Walkable(Vector2 from, Vector2 to, ref float level)
        {
            Vector2 leg = to - from;
            int pieces = System.Math.Max(1, (int)System.MathF.Ceiling(leg.Length() / (Reach*.9f)));
            Vector2 step = leg / pieces, at = from;
            float h = level;
            for (int p = 0; p < pieces; ++p)
            {
                var sweep = new Sweep { Start = at, Delta = step, Fraction = 1 };
                if (Active) sweep.Test(in parked);
                if (cells.TryGetValue((Cell(at.X), Cell(at.Y)), out var local))
                    foreach (var b in local) sweep.Test(in b);
                if (sweep.Fraction < 1) return false;
                int count = System.Math.Max(1, (int)System.MathF.Ceiling(step.Length() / .08f));
                for (int i = 1; i <= count; ++i)
                {
                    if (!Footing(at + step*(i/(float)count), h, out var landing)) return false;
                    h = landing.Height;
                }
                at += step;
            }
            level = h;
            return true;
        }
    }
}
