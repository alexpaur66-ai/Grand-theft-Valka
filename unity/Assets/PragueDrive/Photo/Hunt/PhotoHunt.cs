using System;
using System.Numerics;
using System.Text;

namespace PragueDrive
{
    // The hidden-details photo hunt: twenty small real details to find and
    // photograph. Pure C#, no Unity types, files or save data; the caller
    // supplies the camera pose and a line-of-sight test, and persists Saved.
    //
    // A photo counts for a detail when the camera stands inside the detail's
    // distance range and on its facing side, the detail sits well inside the
    // frame, and nothing static blocks the line. Each detail counts once.
    // Fotografie pays PerFind for every new detail and SetBonus for all of
    // them. Prices are invented for the game.
    internal sealed class PhotoHunt
    {
        internal const int PerFind = 30, SetBonus = 400;
        // A detail counts when it lies within this share of the half field of view.
        internal const float FrameShare = .8f;

        internal delegate bool Clear(Vector3 eye, Vector3 end);

        readonly HuntSpot[] spots;
        readonly bool[] found, paid;
        bool setPaid;

        internal PhotoHunt(HuntSpot[] spots)
        {
            if (spots == null || spots.Length == 0 || spots.Length > 30) throw new ArgumentException("Expected 1 to 30 details.");
            this.spots = spots;
            found = new bool[spots.Length];
            paid = new bool[spots.Length];
        }

        // The hunt can be switched off; nothing is recorded or offered then.
        internal bool Enabled { get; set; } = true;
        internal int Total => spots.Length;
        internal HuntSpot[] Spots => spots;
        internal int Found { get { int n = 0; foreach (bool f in found) if (f) n++; return n; } }
        internal bool Complete => Found == spots.Length;
        internal bool Has(int index) => found[index];

        // One bit per detail, in table order, for Unity's local preferences.
        internal int Saved
        {
            get { int bits = 0; for (int i = 0; i < found.Length; i++) if (found[i]) bits |= 1 << i; return bits; }
        }

        // Finds come back from the previous session. The wallet does not
        // persist, so the pay for them is owed again once in this session.
        internal void Restore(int bits)
        {
            for (int i = 0; i < found.Length; i++) found[i] = (bits & 1 << i) != 0;
        }

        internal readonly struct Hit
        {
            internal readonly int Index;
            internal readonly bool New;
            internal Hit(int index, bool isNew) { Index = index; New = isNew; }
        }

        static float Bearing(Vector3 from, Vector3 to) =>
            (float)(Math.Atan2(to.X - from.X, to.Z - from.Z) * 180 / Math.PI);

        static float Off(float a, float b) => Math.Abs((float)Math.IEEERemainder(a - b, 360));

        // Does this camera pose frame this detail? Forward is the camera's look vector.
        internal static bool Frames(HuntSpot spot, Vector3 eye, Vector3 forward, float vfovDegrees, float aspect, Clear clear)
        {
            if (!(aspect > 0) || !(vfovDegrees > 1) || forward.LengthSquared() < .5f) return false;
            var to = spot.Target - eye;
            float distance = to.Length();
            if (distance < spot.MinDistance || distance > spot.MaxDistance) return false;
            if (Off(Bearing(spot.Target, eye), spot.FaceDegrees) > spot.FaceTolerance) return false;
            float half = (float)(vfovDegrees * Math.PI / 360);
            float halfWide = (float)Math.Atan(Math.Tan(half) * aspect);
            float limit = FrameShare * Math.Min(half, halfWide);
            float cos = Vector3.Dot(Vector3.Normalize(forward), to / distance);
            if (Math.Acos(Math.Clamp(cos, -1f, 1f)) > limit) return false;
            // Stop 0.8 m short so the wall the detail sits on does not hide it.
            var end = eye + to * ((distance - Math.Min(.8f, distance * .5f)) / distance);
            return clear == null || clear(eye, end);
        }

        // A photo was taken from this pose. Returns the detail it counts for, if any;
        // the nearest to the middle of the frame wins.
        internal Hit? Take(Vector3 eye, Vector3 forward, float vfovDegrees, float aspect, Clear clear)
        {
            if (!Enabled) return null;
            int best = -1;
            float bestScore = float.MaxValue;
            for (int i = 0; i < spots.Length; i++)
            {
                if (!Frames(spots[i], eye, forward, vfovDegrees, aspect, clear)) continue;
                float centred = Vector3.Dot(Vector3.Normalize(forward), Vector3.Normalize(spots[i].Target - eye));
                float score = -centred;       // smaller is nearer the middle of the frame
                if (found[i]) score += 4;     // an unfound detail in frame beats a repeat
                if (score < bestScore) { bestScore = score; best = i; }
            }
            if (best < 0) return null;
            bool isNew = !found[best];
            found[best] = true;
            return new Hit(best, isNew);
        }

        internal string Toast(Hit hit)
        {
            var spot = spots[hit.Index];
            if (!hit.New) return $"{spot.Title}    /    already in your hunt";
            string text = $"Hidden detail {Found} of {Total}    /    {spot.Title}";
            return Complete ? text + "    /    all found, Fotografie pays a set bonus" : text + $"    /    Fotografie pays {Wallet.Format(PerFind)}";
        }

        // What Fotografie owes now: the per-detail pay for unpaid finds plus the set bonus.
        internal int Owed
        {
            get
            {
                int total = 0;
                for (int i = 0; i < found.Length; i++) if (found[i] && !paid[i]) total += PerFind;
                if (Complete && !setPaid) total += SetBonus;
                return total;
            }
        }

        // Pays everything owed and returns a status line, or "" when nothing is owed.
        internal string Claim(Wallet wallet)
        {
            if (wallet == null) throw new ArgumentNullException(nameof(wallet));
            if (!Enabled) return "";
            int finds = 0;
            for (int i = 0; i < found.Length; i++) if (found[i] && !paid[i]) { paid[i] = true; finds++; }
            bool bonus = Complete && !setPaid;
            if (bonus) setPaid = true;
            if (finds == 0 && !bonus) return "";
            int pay = finds * PerFind;
            if (finds > 0) wallet.Earn(pay, "Hidden details");
            if (bonus) wallet.Earn(SetBonus, "Hunt set");
            var text = new StringBuilder($"Hunt    {finds} detail{(finds == 1 ? "" : "s")}    +{Wallet.Format(pay)}");
            if (bonus) text.Append($"    /    all {Total} found    +{Wallet.Format(SetBonus)}");
            return text.Append($"    /    wallet {wallet.Text}").ToString();
        }

        internal string Progress => $"Hidden details {Found} of {Total}";
    }
}
