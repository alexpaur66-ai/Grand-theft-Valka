namespace PragueDrive
{
    /// <summary>
    /// The local map can identify a side street anywhere in the district.
    /// Only drivers following the highlighted line see upcoming turns.
    /// </summary>
    internal sealed class RoadGuide
    {
        const float PreviewMetres = 250;
        readonly TurnCues turns;
        readonly StreetNames names;
        string current;

        internal bool Enabled { get; private set; } = true;
        internal string Street => current ?? "Smíchov";
        internal TurnCue Cue { get; private set; }

        internal RoadGuide(FreeDriveMap map, string streetData)
        {
            turns = new TurnCues(map);
            names = new StreetNames(streetData);
        }

        internal void Reset()
        {
            current = null;
            turns.Reset();
            Cue = default;
        }

        internal void Toggle()
        {
            Enabled = !Enabled;
            Cue = default;
            turns.Reset();
        }

        internal void Update(float x, float z, float heading, float speed,
                             in FreeDriveMap.Place nearest, bool onFoot = false)
        {
            // The direction a pedestrian is looking has little bearing on
            // which sidewalk they're standing on.
            current = names.Find(x, z, onFoot ? float.NaN : heading, current).Name;
            Cue = default;
            if (!Enabled || onFoot) return;
            var turn = turns.Update(nearest, heading);
            if (speed >= -.05f && turn.Visible && turn.Metres <= PreviewMetres)
                Cue = turn;
        }
    }
}
