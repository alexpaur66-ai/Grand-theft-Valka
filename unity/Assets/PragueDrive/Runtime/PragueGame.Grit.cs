using UnityEngine;

namespace PragueDrive
{
    // F10: how lived-in Anděl looks. "Lived-in" (default) shows the grit layer
    // (stains, litter, overflowing bins, graffiti and posters, Grit/StreetGrit)
    // and the street people (StreetLife street people: sitters, sleepers,
    // drifters and loiterers). "Tidy" hides both and restores the surveyed crowd.
    public sealed partial class PragueGame
    {
        GritView grit;
        bool livedIn = true;
        float gritLight = -1;

        void SetUpGrit()
        {
            grit = new GritView(transform, ground, Resources.Load<Shader>("Shaders/PragueSurface"));
            ApplyGrit();
        }

        void ApplyGrit()
        {
            if (grit != null) grit.Visible = livedIn;
            if (crowd != null) crowd.StreetPeople = livedIn;
        }

        void ToggleGrit()
        {
            livedIn = !livedIn;
            ApplyGrit();
            Show("Anděl   /   " + (livedIn ? "Lived-in" : "Tidy"));
        }

        // Blended decals ignore scene light, so dim them with the time of day.
        void TickGritLight()
        {
            if (grit == null) return;
            float level = .3f + .7f*SignalDaylight;
            if (Mathf.Approximately(level, gritLight)) return;
            gritLight = level;
            grit.SetDecalLight(level);
        }
    }
}
