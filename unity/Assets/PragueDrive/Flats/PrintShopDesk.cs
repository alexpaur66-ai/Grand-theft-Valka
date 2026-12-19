using System;
using System.Collections.Generic;

namespace PragueDrive
{
    // Counter and light-table state for the fictional Anděl print shop.
    //
    // Pure C#: no Unity types, files, network, save data or gallery scans.
    // The only photographs it knows are the ones the game hands to Keep()
    // during this drive (FlatView.KeepPhoto), newest first. T is the
    // caller's handle for one kept frame, a Texture2D in the game.
    internal sealed class PrintShopDesk<T> where T : class
    {
        internal const int Capacity = 4;

        internal enum Mode { Browsing, Choosing }

        readonly List<T> recent = new List<T>(Capacity);
        readonly Action<T> release;
        readonly Action refreshPreview;
        int choice;

        internal Mode State { get; private set; } = Mode.Browsing;
        // What hangs on the photo wall: null with Sample false means the
        // shop's own linocut is showing, as when the room was baked.
        internal T Hung { get; private set; }
        internal bool SampleHung { get; private set; }
        internal bool LightTable { get; private set; } = true;
        // Off by default. When on, "sell photos" is one more choice after the
        // sample print; confirming it only raises SellRequested for the caller.
        internal bool SellOption
        {
            get => sellOption;
            set
            {
                sellOption = value;
                if (!value && State == Mode.Choosing && choice > recent.Count) choice = recent.Count;
            }
        }
        bool sellOption;
        bool sellRequested;
        internal int Count => recent.Count;
        // Read-only view for the Anděl desk contact sheet, newest first.
        internal T RecentAt(int i) => i >= 0 && i < recent.Count ? recent[i] : null;

        // release is called once for every handle the desk drops and nobody
        // still shows. The caller decides whether it owns the texture.
        internal PrintShopDesk(Action<T> release, Action refreshPreview = null)
        {
            this.release = release ?? (_ => { });
            this.refreshPreview = refreshPreview;
        }

        // Options while choosing: kept photos newest first, then the sample.
        int Options => recent.Count + 1 + (SellOption ? 1 : 0);
        internal bool ChoosingSample => State == Mode.Choosing && choice == recent.Count;
        internal bool ChoosingSell => State == Mode.Choosing && SellOption && choice == recent.Count + 1;

        // True once after the player confirms the sell choice.
        internal bool TakeSellRequest()
        {
            bool asked = sellRequested;
            sellRequested = false;
            return asked;
        }
        internal T Candidate => State == Mode.Choosing && choice < recent.Count ? recent[choice] : null;

        // The mount shows the candidate while choosing, otherwise the hung print.
        // While choosing to sell, the wall keeps what already hangs there.
        internal T Showing => State == Mode.Choosing && !ChoosingSell ? Candidate : Hung;
        internal bool ShowingSample => State == Mode.Choosing && !ChoosingSell ? ChoosingSample : SampleHung;

        internal void Keep(T photo)
        {
            if (photo == null) return;
            // Keep the same option selected while the list shifts under it.
            bool onSample = ChoosingSample;
            var current = Candidate;
            int at = recent.IndexOf(photo);
            if (at >= 0) recent.RemoveAt(at);
            T dropped = null;
            if (recent.Count == Capacity)
            {
                dropped = recent[Capacity - 1];
                recent.RemoveAt(Capacity - 1);
            }
            recent.Insert(0, photo);
            if (State == Mode.Choosing)
            {
                choice = onSample || current == null || !recent.Contains(current)
                    ? recent.Count : recent.IndexOf(current);
                // A new exposure can displace the print currently on the wall.
                // Bind the new candidate before releasing the previous texture.
                if (current != Candidate || onSample != ChoosingSample) refreshPreview?.Invoke();
            }
            if (dropped != null && dropped != Hung) release(dropped);
        }

        internal string Prompt(bool atCounter, bool atTable)
        {
            if (State == Mode.Choosing)
            {
                if (ChoosingSell) return "E   Sell photos    T   Next    Esc   Cancel";
                string what = ChoosingSample ? "sample"
                    : "photo " + (choice + 1) + " of " + recent.Count;
                return "E   Print " + what + "    T   Next    Esc   Cancel";
            }
            if (atCounter) return recent.Count == 0
                ? "E    Ask for a sample print" : "E    Order a print of a recent photo";
            if (atTable) return LightTable ? "E    Switch off the light table" : "E    Switch on the light table";
            return "";
        }

        // Counter interaction. Returns the status line for the HUD.
        internal string Use()
        {
            if (State == Mode.Browsing)
            {
                State = Mode.Choosing;
                choice = 0;
                return recent.Count == 0 ? "No photos this drive    /    E for a sample print"
                                         : "Choose a photo    /    T next    ·    E print";
            }
            if (ChoosingSell)
            {
                State = Mode.Browsing;
                sellRequested = true;
                return "";
            }
            var previous = Hung;
            if (ChoosingSample)
            {
                Hung = null;
                SampleHung = true;
            }
            else
            {
                Hung = recent[choice];
                SampleHung = false;
            }
            State = Mode.Browsing;
            if (previous != null && previous != Hung && !recent.Contains(previous)) release(previous);
            return SampleHung ? "The sample print is on the wall for this drive"
                              : "Your print is on the wall for this drive";
        }

        internal string Next()
        {
            if (State != Mode.Choosing) return "";
            choice = (choice + 1) % Options;
            if (ChoosingSell) return "Sell photos";
            return ChoosingSample ? "Sample print" : "Photo " + (choice + 1) + " of " + recent.Count;
        }

        // Cancel, walking away from the counter or leaving the shop all end
        // the choice without changing what hangs on the wall.
        internal string Cancel()
        {
            if (State != Mode.Choosing) return "";
            State = Mode.Browsing;
            return "Print cancelled";
        }

        internal void Step(bool atCounter)
        {
            if (!atCounter) Cancel();
        }

        internal string ToggleLight()
        {
            LightTable = !LightTable;
            return LightTable ? "Light table on" : "Light table off";
        }

        internal bool Holds(T photo) => photo != null && (photo == Hung || recent.Contains(photo));

        // End of the drive: hand back every handle exactly once.
        internal void Clear()
        {
            State = Mode.Browsing;
            var previous = Hung;
            Hung = null;
            SampleHung = false;
            if (previous != null && !recent.Contains(previous)) release(previous);
            while (recent.Count > 0)
            {
                int last = recent.Count - 1;
                var photo = recent[last];
                recent.RemoveAt(last);
                release(photo);
            }
        }
    }

    // The shop's own sample print: an original contact-sheet pattern of six
    // frames on a film strip, drawn in code so it needs no image file.
    internal static class PrintShopSample
    {
        internal const int Width = 480, Height = 320;

        // Rows bottom-up, RGBA32, as Texture2D.LoadRawTextureData expects.
        internal static byte[] Pixels()
        {
            var px = new byte[Width * Height * 4];
            for (int y = 0; y < Height; y++)
            for (int x = 0; x < Width; x++)
            {
                var (r, g, b) = Colour(x, y);
                int i = (y * Width + x) * 4;
                px[i] = r; px[i+1] = g; px[i+2] = b; px[i+3] = 255;
            }
            return px;
        }

        static (byte, byte, byte) Colour(int x, int y)
        {
            const int margin = 16, strip = 132;
            // Cream paper around two strips of film.
            int row = y < Height / 2 ? 0 : 1;
            int top = row == 0 ? margin : Height - margin - strip;
            if (x < margin || x >= Width - margin || y < top || y >= top + strip) return (238, 228, 206);
            int ly = y - top, lx = x - margin;
            // Sprocket holes along both film edges.
            bool edge = ly < 14 || ly >= strip - 14;
            if (edge) return (lx % 18 >= 5 && lx % 18 < 12 && (ly % (strip - 14)) >= 4 && (ly % (strip - 14)) < 10)
                ? ((byte)238, (byte)228, (byte)206) : ((byte)34, (byte)30, (byte)28);
            int frame = lx / 149, fx = lx % 149;
            if (frame > 2 || fx < 6 || fx >= 143) return (34, 30, 28);
            // Each frame: a sky gradient, a sun and a ridge line, varied per frame.
            int n = row * 3 + frame;
            float u = (fx - 6) / 137f, v = (ly - 14) / (float)(strip - 28);
            float ridge = .34f + .12f * (float)Math.Sin(u * (3 + n) + n) + .05f * (float)Math.Sin(u * 17 + 2 * n);
            if (v < ridge) return ((byte)(40 + 9 * n), (byte)(62 + 4 * n), (byte)(58 + 3 * n));
            float sx = .25f + .1f * n, sy = .72f - .03f * n;
            float d = (u - sx) * (u - sx) + (v - sy) * (v - sy) * 2.25f;
            if (d < .006f) return (232, 168, 74);
            float t = (v - ridge) / (1 - ridge);
            return ((byte)(214 - 70 * t), (byte)(176 - 40 * t + 6 * n), (byte)(120 + 60 * t));
        }
    }
}
