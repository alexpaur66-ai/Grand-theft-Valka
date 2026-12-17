using System;
using System.Collections.Generic;

namespace PragueDrive
{
    // One picture frame in an existing flat. Values come from slots.json,
    // which slots.py derives from the committed Resources/Flats packs.
    internal readonly struct WallPrintSlot
    {
        internal readonly string Id, Flat;
        internal readonly float Width, Height;     // mount, metres
        internal WallPrintSlot(string id, string flat, float width, float height)
        { Id = id; Flat = flat; Width = width; Height = height; }
        internal float Aspect => Width / Height;
    }

    // How a print sits in the fixed 3:2 mount: _BaseMap_ST tiling and
    // offset (same convention as FlatView.FramePhoto) plus the visible
    // picture size on the wall. The whole image is always visible.
    internal readonly struct WallPrintFit
    {
        internal readonly float TileU, TileV, OffsetU, OffsetV, ShownWidth, ShownHeight;
        internal WallPrintFit(float tu, float tv, float w, float h)
        { TileU = tu; TileV = tv; OffsetU = (1 - tu) * .5f; OffsetV = (1 - tv) * .5f; ShownWidth = w; ShownHeight = h; }
    }

    // Where a print came from. Only game-created prints may be offered.
    internal enum PrintOrigin { None, ShopPrint, ShopSample }

    // Pure C#: no Unity types, files, network or saves. T is the caller's
    // handle for one print (a Texture2D in the game). The rack never
    // creates or destroys handles; it calls release once when it drops a
    // handle it no longer shows or offers, and the caller decides whether
    // anything else (desk, FlatView) still uses it.
    internal sealed class WallPrintRack<T> where T : class
    {
        internal const int Capacity = 4;          // same as PrintShopDesk
        internal const int MinSide = 16;
        internal const int MaxSide = 960;         // FlatView.KeepPhoto longest side
        internal const long MaxPixels = 960L * 720;
        // Bytes for one RGBA32 texture with a full mip chain, rounded up.
        internal static long Cost(int w, int h) => (long)w * h * 4 * 4 / 3 + 4;
        // Everything the rack can keep alive at once: offers plus hung.
        internal static readonly long Budget = (Capacity + 2) * Cost(960, 720);

        internal static readonly WallPrintSlot[] Slots =
        {
            new WallPrintSlot("hill.sofa", "Hill", .984f, .656f),
            new WallPrintSlot("city.hall", "City", .984f, .656f),
        };

        struct Print { internal T Handle; internal int W, H; internal PrintOrigin Origin; }

        readonly List<Print> offers = new List<Print>(Capacity);
        readonly Print[] hung = new Print[2];
        readonly Action<T> release;
        int choosingSlot = -1, choice;

        internal WallPrintRack(Action<T> release) => this.release = release ?? (_ => { });

        internal int Offered => offers.Count;
        internal bool Choosing => choosingSlot >= 0;
        internal long BytesHeld
        {
            get
            {
                long sum = 0;
                foreach (var p in offers) sum += Cost(p.W, p.H);
                foreach (var p in hung) if (p.Handle != null && IndexOf(p.Handle) < 0) sum += Cost(p.W, p.H);
                return sum;
            }
        }

        internal static int SlotIndex(string id)
        {
            for (int i = 0; i < Slots.Length; i++) if (string.Equals(Slots[i].Id, id, StringComparison.Ordinal)) return i;
            return -1;
        }

        internal static bool Valid(int w, int h) =>
            w >= MinSide && h >= MinSide && w <= MaxSide && h <= MaxSide && (long)w * h <= MaxPixels;

        // The print shop hands over each print it makes. Anything else
        // (null, unknown origin, out-of-range size) is refused.
        internal bool Offer(T handle, int width, int height, PrintOrigin origin)
        {
            if (handle == null || origin == PrintOrigin.None || !Valid(width, height)) return false;
            int at = IndexOf(handle);
            if (at >= 0) offers.RemoveAt(at);
            offers.Insert(0, new Print { Handle = handle, W = width, H = height, Origin = origin });
            while (offers.Count > Capacity)
            {
                var dropped = offers[offers.Count - 1];
                offers.RemoveAt(offers.Count - 1);
                if (!IsHung(dropped.Handle)) release(dropped.Handle);
            }
            if (Choosing && choice > offers.Count) choice = offers.Count;
            return true;
        }

        // Fit a w × h print inside a mount without cropping.
        internal static WallPrintFit Fit(WallPrintSlot slot, int w, int h)
        {
            float aspect = (float)w / h, mount = slot.Aspect;
            float tu = Math.Max(1, mount / aspect), tv = Math.Max(1, aspect / mount);
            return new WallPrintFit(tu, tv, slot.Width / tu, slot.Height / tv);
        }

        internal T Hung(string slotId) { int s = SlotIndex(slotId); return s < 0 ? null : hung[s].Handle; }
        internal PrintOrigin HungOrigin(string slotId) { int s = SlotIndex(slotId); return s < 0 ? PrintOrigin.None : hung[s].Origin; }
        internal bool TryFit(string slotId, out WallPrintFit fit)
        {
            int s = SlotIndex(slotId);
            fit = default;
            if (s < 0 || hung[s].Handle == null) return false;
            fit = Fit(Slots[s], hung[s].W, hung[s].H);
            return true;
        }

        // Explicit in-game action at a frame. Returns a HUD line.
        internal string Begin(string slotId)
        {
            int s = SlotIndex(slotId);
            if (s < 0) return "Picture frame unavailable";
            if (offers.Count == 0)
                return hung[s].Handle == null ? "Order a print at the Anděl shop first" : "E    Take the print down";
            choosingSlot = s;
            choice = 0;
            return Label();
        }

        // Options: offers newest first, then "take down" (back to linocut).
        internal string Next()
        {
            if (!Choosing) return "";
            choice = (choice + 1) % (offers.Count + 1);
            return Label();
        }

        string Label() => choice < offers.Count
            ? "E    Hang print " + (choice + 1) + " of " + offers.Count + "    ·    T    Next    ·    step back to cancel"
            : "E    Leave the frame’s own linocut    ·    T    Next    ·    step back to cancel";

        // Candidate shown on the mount while choosing (null = linocut).
        internal T Candidate => Choosing && choice < offers.Count ? offers[choice].Handle : null;

        internal string Confirm()
        {
            if (!Choosing) return "";
            int s = choosingSlot;
            choosingSlot = -1;
            var previous = hung[s].Handle;
            hung[s] = choice < offers.Count ? offers[choice] : default;
            if (previous != null && !Holds(previous)) release(previous);
            return hung[s].Handle == null ? "The frame shows its own linocut again"
                                          : "Your print is on the wall for this drive";
        }

        // Take down without choosing (when there are no offers left).
        internal string TakeDown(string slotId)
        {
            int s = SlotIndex(slotId);
            if (s < 0 || hung[s].Handle == null) return "";
            var previous = hung[s].Handle;
            hung[s] = default;
            if (!Holds(previous)) release(previous);
            return "The frame shows its own linocut again";
        }

        internal string Cancel()
        {
            if (!Choosing) return "";
            choosingSlot = -1;
            return "Nothing changed";
        }

        internal bool Holds(T handle) => handle != null && (IndexOf(handle) >= 0 || IsHung(handle));

        // End of the drive: release every handle exactly once.
        internal void Clear()
        {
            choosingSlot = -1;
            var seen = new List<T>(Capacity + 2);
            foreach (var p in offers) if (!seen.Contains(p.Handle)) seen.Add(p.Handle);
            foreach (var p in hung) if (p.Handle != null && !seen.Contains(p.Handle)) seen.Add(p.Handle);
            offers.Clear();
            hung[0] = hung[1] = default;
            foreach (var h in seen) release(h);
        }

        int IndexOf(T handle)
        {
            for (int i = 0; i < offers.Count; i++) if (offers[i].Handle == handle) return i;
            return -1;
        }

        bool IsHung(T handle) => hung[0].Handle == handle || hung[1].Handle == handle;
    }
}
