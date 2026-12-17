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
    // offset (same convention as FlatView.MountPrint) plus the visible
    // picture size on the wall. The whole image is always visible.
    internal readonly struct WallPrintFit
    {
        internal readonly float TileU, TileV, OffsetU, OffsetV, ShownWidth, ShownHeight;
        internal WallPrintFit(float tu, float tv, float w, float h)
        { TileU = tu; TileV = tv; OffsetU = (1 - tu) * .5f; OffsetV = (1 - tv) * .5f; ShownWidth = w; ShownHeight = h; }

        internal static (float U, float V) Tile(float mount, int width, int height)
        {
            float aspect = (float)width / height;
            return (Math.Max(1, mount / aspect), Math.Max(1, aspect / mount));
        }
    }

    // Where a print came from. Only game-created prints may be offered.
    internal enum PrintOrigin { None, ShopPrint, ShopSample, LatestPhoto }

    // Pure C#: no Unity types, files, network or saves. T is the caller's
    // handle for one print (a Texture2D in the game). The rack never
    // creates or destroys handles; it calls release once when it drops a
    // handle it no longer shows or offers, and the caller decides whether
    // anything else (desk, FlatView) still uses it.
    internal sealed class WallPrintRack<T> where T : class
    {
        internal const int Capacity = PrintShopDesk<T>.Capacity;
        internal const int MinSide = 16;
        internal const int MaxSide = 960;         // FlatView.KeepPhoto longest side
        internal const long MaxPixels = 960L * 720;
        internal static long Cost(int w, int h)
        {
            long size = 4L * w * h;
            while (w > 1 || h > 1)
            {
                w = Math.Max(1, w / 2);
                h = Math.Max(1, h / 2);
                size += 4L * w * h;
            }
            return size;
        }
        // Everything the rack can keep alive at once: offers plus hung.
        internal static readonly long Budget = (Capacity + 2) * Cost(960, 720);

        internal static readonly WallPrintSlot[] Slots =
        {
            new WallPrintSlot("hill.sofa", "Hill", .984f, .656f),
            new WallPrintSlot("city.hall", "City", .984f, .656f),
        };

        readonly struct Print
        {
            internal readonly T Handle;
            internal readonly int W, H;
            internal readonly PrintOrigin Origin;

            internal Print(T handle, int width, int height, PrintOrigin origin)
            { Handle = handle; W = width; H = height; Origin = origin; }
        }

        readonly List<Print> offers = new List<Print>(Capacity);
        readonly Print[] hung = new Print[2];
        readonly Action<T> release;
        int choosingSlot = -1, choice;

        internal WallPrintRack(Action<T> release) => this.release = release ?? (_ => { });

        internal int Offered => offers.Count;
        // Read-only view for the Anděl desk contact sheet, newest first.
        internal bool OfferAt(int i, out T handle, out int width, out int height)
        {
            bool ok = i >= 0 && i < offers.Count;
            handle = ok ? offers[i].Handle : null;
            width = ok ? offers[i].W : 0;
            height = ok ? offers[i].H : 0;
            return ok;
        }
        internal bool Choosing => choosingSlot >= 0;
        internal string ChoicePrompt { get; private set; } = "";
        internal string PadChoicePrompt { get; private set; } = "";
        internal long BytesHeld
        {
            get
            {
                long sum = 0;
                foreach (var p in offers) sum += Cost(p.W, p.H);
                for (int i = 0; i < hung.Length; i++)
                {
                    var p = hung[i];
                    if (p.Handle != null && (i == 0 || p.Handle != hung[0].Handle) && IndexOf(p.Handle) < 0)
                        sum += Cost(p.W, p.H);
                }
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

        // Counter orders arrive between home visits. Keep the offered
        // textures stable while a home frame is previewing them.
        internal bool Offer(T handle, int width, int height, PrintOrigin origin)
        {
            if (Choosing || handle == null || (origin != PrintOrigin.ShopPrint && origin != PrintOrigin.ShopSample) ||
                !Valid(width, height)) return false;
            int at = IndexOf(handle);
            if (at >= 0) offers.RemoveAt(at);
            offers.Insert(0, new Print(handle, width, height, origin));
            if (offers.Count > Capacity)
            {
                var dropped = offers[offers.Count - 1];
                offers.RemoveAt(offers.Count - 1);
                if (!IsHung(dropped.Handle)) release(dropped.Handle);
            }
            return true;
        }

        // Fit a w × h print inside a mount without cropping.
        internal static WallPrintFit Fit(WallPrintSlot slot, int w, int h)
        {
            var (tu, tv) = WallPrintFit.Tile(slot.Aspect, w, h);
            return new WallPrintFit(tu, tv, slot.Width / tu, slot.Height / tv);
        }

        internal T Hung(string slotId) { int s = SlotIndex(slotId); return s < 0 ? null : hung[s].Handle; }
        internal PrintOrigin HungOrigin(string slotId) { int s = SlotIndex(slotId); return s < 0 ? PrintOrigin.None : hung[s].Origin; }
        // Explicit in-game action at a frame. Returns a HUD line.
        internal string Begin(string slotId)
        {
            int s = SlotIndex(slotId);
            if (s < 0) return "Picture frame unavailable";
            if (offers.Count == 0) return "Collect a print at Fotografie or the locker";
            choosingSlot = s;
            choice = 0;
            UpdatePrompt();
            return ChoicePrompt;
        }

        // Options: offers newest first, then "take down" (back to linocut).
        internal void Next()
        {
            if (!Choosing) return;
            choice = (choice + 1) % (offers.Count + 1);
            UpdatePrompt();
        }

        void UpdatePrompt()
        {
            string action = choice < offers.Count ? "Hang print " + (choice + 1) + " of " + offers.Count : "Restore linocut";
            ChoicePrompt = "E  " + action + "    T  Next    Esc or walk away to cancel";
            PadChoicePrompt = "A  " + action + "    RB  Next    B  Cancel";
        }

        // Candidate shown on the mount while choosing (null = linocut).
        internal T Candidate => Choosing && choice < offers.Count ? offers[choice].Handle : null;

        internal string Confirm()
        {
            if (!Choosing) return "";
            int s = choosingSlot;
            var print = choice < offers.Count ? offers[choice] : default;
            Cancel();
            Place(s, print);
            return hung[s].Handle == null ? "The frame shows its own linocut again"
                                          : "Your print is on the wall for this drive";
        }

        // The original direct frame action uses the most recent exposure.
        // It does not add that exposure to the source list from Fotografie.
        internal bool FrameLatest(string slotId, T handle, int width, int height)
        {
            int s = SlotIndex(slotId);
            if (s < 0 || handle == null || Choosing || width < 1 || height < 1 || width > MaxSide ||
                height > MaxSide || (long)width * height > MaxPixels) return false;
            Place(s, new Print(handle, width, height, PrintOrigin.LatestPhoto));
            return true;
        }

        void Place(int s, Print print)
        {
            var previous = hung[s].Handle;
            hung[s] = print;
            if (previous != null && !Holds(previous)) release(previous);
        }

        internal bool Cancel()
        {
            if (!Choosing) return false;
            choosingSlot = -1;
            ChoicePrompt = "";
            PadChoicePrompt = "";
            return true;
        }

        internal bool Step(bool nearFrame) => !nearFrame && Cancel();

        internal bool Holds(T handle) => handle != null && (IndexOf(handle) >= 0 || IsHung(handle));

        // End of the drive: release every handle exactly once.
        internal void Clear()
        {
            Cancel();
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
