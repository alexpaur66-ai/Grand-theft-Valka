namespace PragueDrive
{
    // F7: how busy the streets are. Companion walkers share the surveyed
    // pavement routes on parallel lines (StreetLife.AddCompanions) and
    // follower cars share the surveyed traffic lanes (StreetTraffic).
    public sealed partial class PragueGame
    {
        const int StreetDensityTiers = StreetCrowd.CompanionTiers;
        const int DefaultCrowdDensity = 1;
        static readonly string[] DensityNames = { "Surveyed", "Busier", "Busiest" };

        void CycleStreetDensity()
        {
            if (crowd == null || vehicles == null) return;
            int next = (crowd.Density + 1) % (StreetDensityTiers + 1);
            crowd.Density = next;
            vehicles.Traffic.Density = next;
            Show("Street life   /   " + DensityNames[next]);
        }
    }
}
