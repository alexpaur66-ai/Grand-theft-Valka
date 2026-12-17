// Task 188: the Anděl turn as one signal plan. The groups and the conflict
// matrix come from the mapped paths in AndelJunction.cs. The stage order
// and every duration are assumptions chosen to be playable; the real
// signal programme at Anděl is not known.
namespace PragueDrive.Signals
{
    public static partial class AndelJunction
    {
        public static string[] GroupIds()
        {
            var ids = new string[Heads.Length + Crossings.Length];
            for (int i = 0; i < Heads.Length; ++i) ids[i] = Heads[i].Id;
            for (int i = 0; i < Crossings.Length; ++i) ids[Heads.Length + i] = Crossings[i].Id;
            return ids;
        }

        public static SignalPlan Plan(SignalTimings timings = null)
        {
            timings ??= new SignalTimings();
            var ids = GroupIds();
            var walk = new bool[ids.Length];
            var length = new float[ids.Length];
            for (int i = 0; i < Crossings.Length; ++i)
            {
                walk[Heads.Length + i] = true;
                length[Heads.Length + i] = Crossings[i].Length;
            }
            var conflict = Conflicts.Compute(ids, Moves, Crossings);
            int I(string id) => System.Array.IndexOf(ids, id);
            // Green seconds per stage are assumptions.
            var stages = new[]
            {
                new Stage("Radlická from the north", 14f, I("RadlickaSouthbound"), I("WalkEast")),
                new Stage("Plzeňská from the east (the drive's turn)", 12f, I("PlzenskaWestbound"), I("WalkNorth")),
                // Task 227: called by a detector (the tram adapter or a vehicle on the
                // approach) instead of every cycle. No game lane uses these two heads
                // today, so the everyday cycle is stages 0 and 1 plus any walk press.
                new Stage("Radlická from the south, with the tram's turn", 12f, I("RadlickaNorthbound")) { OnDemand = true },
                new Stage("Plzeňská from the west", 10f, I("PlzenskaEastbound")) { OnDemand = true },
                // Both nodes of the south crossing are tagged button_operated=yes.
                new Stage("Walking across Radlická south", 7f, I("WalkSouth"), I("WalkNorth"), I("WalkEast")) { OnDemand = true },
            };
            var plan = new SignalPlan(ids, walk, length, conflict, stages, timings);
            // Task 227: size each all red from the mapped paths, so a vehicle that entered on
            // the last of its amber has passed every shared point before the next stage goes.
            var reach = Conflicts.Reach(ids, Moves, Crossings, 1.5f);
            for (int g = 0; g < ids.Length; ++g)
                for (int h = 0; h < ids.Length; ++h)
                    if (!walk[g] && conflict[g, h] && reach[g, h] > 0)
                        plan.Evacuate[g, h] = (reach[g, h] + timings.VehicleLength) / timings.ClearSpeed;
            return plan;
        }
    }
}
