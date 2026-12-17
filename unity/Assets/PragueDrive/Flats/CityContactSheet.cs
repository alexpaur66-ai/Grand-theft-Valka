using System;
using System.Numerics;

namespace PragueDrive
{
    // Where a sheet entry came from. Every source is a texture the game made
    // during this drive; nothing is read from disk or a photo library.
    internal enum SheetSource { None, ShopPrint, Hung, Kept, Latest }

    // How one print sits in its square slot: the whole image, no crop.
    // Width and Height are metres on the paper; Portrait follows the pixels.
    internal readonly struct SheetCell
    {
        internal readonly float Width, Height;
        internal readonly bool Portrait;
        internal SheetCell(int w, int h, float slot)
        {
            float aspect = (float)w / h;
            Portrait = h > w;
            Width = aspect >= 1 ? slot : slot * aspect;
            Height = aspect >= 1 ? slot / aspect : slot;
        }
    }

    // Contact sheet on the photographer's desk in the Anděl flat.
    //
    // Pure C#: no Unity types, files or saves. T is the caller's handle for a
    // print (a Texture2D in the game). The sheet never owns a handle: it only
    // keeps the six it shows while somebody is reading, and drops them on
    // Close, Clear or when the caller reports one is gone. It therefore never
    // delays FlatView.ReleaseUnused and needs no entry in it.
    internal sealed class CityContactSheet<T> where T : class
    {
        internal const int Capacity = 6;
        internal const float Reach = 1.43f;

        readonly T[] handles = new T[Capacity];
        readonly int[] widths = new int[Capacity], heights = new int[Capacity];
        readonly SheetSource[] sources = new SheetSource[Capacity];
        int offered;

        internal int Shown { get; private set; }
        // Distinct valid prints offered while gathering, including any that
        // did not fit on the sheet.
        internal int Offered => offered;
        internal bool Reading { get; private set; }
        internal bool Proof => Reading && Shown == 0;
        internal T this[int i] => i >= 0 && i < Shown ? handles[i] : null;
        internal SheetSource SourceAt(int i) => i >= 0 && i < Shown ? sources[i] : SheetSource.None;
        internal SheetCell Cell(int i) =>
            i >= 0 && i < Shown ? new SheetCell(widths[i], heights[i], CityDeskLayout.Slot) : default;

        // Print i on the sheet as read, in 0..1 of the paper: X from the
        // reader's left, Y from the far (top) edge. The quad keeps the
        // print's own aspect, so the image is never stretched or cropped.
        internal (float X, float Y, float W, float H) Rect01(int i)
        {
            if (i < 0 || i >= Shown) return default;
            var c = Cell(i);
            var s = CityDeskLayout.Slots[i];
            float u = .5f - (s.X - CityDeskLayout.SheetX) / CityDeskLayout.SheetWidth;
            float v = .5f + (s.Z - CityDeskLayout.SheetZ) / CityDeskLayout.SheetDepth;
            float w = c.Width / CityDeskLayout.SheetWidth, h = c.Height / CityDeskLayout.SheetDepth;
            return (u - w * .5f, v - h * .5f, w, h);
        }

        // Same size rules as the wall frames.
        internal static bool Valid(int w, int h) => WallPrintRack<T>.Valid(w, h);

        // Nearest-point rule, as CityLamp.Owns: the desk owns E only when the
        // visitor stands on the floor, within reach, and no other action point
        // of the flat (reading lamp, frame, radio, exit) is closer.
        internal static bool Owns(FlatPlan city, FlatPlan inside)
        {
            if (inside == null || inside != city || !city.Places.TryGetValue("desk", out var desk)) return false;
            var w = city.Walker;
            if (!w.Active || w.GroundY <= city.FloorY - .01f) return false;
            var at = new Vector2(w.X, w.Z);
            float mine = Vector2.DistanceSquared(at, desk);
            if (mine > Reach * Reach) return false;
            foreach (var place in city.Places)
                if (place.Key != "desk" && Vector2.DistanceSquared(at, place.Value) < mine) return false;
            return true;
        }

        internal static string Prompt(bool reading, bool pad) => reading
            ? (pad ? "B  Back to the room" : "E or Esc  Back to the room")
            : (pad ? "A  Look over the contact sheet" : "E    Look over the contact sheet");

        // Start a fresh gather. Call Add for each candidate, newest first,
        // then Open. Duplicates and invalid sizes are skipped.
        internal void Begin()
        {
            Drop();
            offered = 0;
        }

        internal bool Add(T handle, int width, int height, SheetSource source)
        {
            if (handle == null || source == SheetSource.None || !Valid(width, height)) return false;
            for (int i = 0; i < Shown; i++) if (handles[i] == handle) return false;
            offered++;
            if (Shown == Capacity) return false;
            handles[Shown] = handle;
            widths[Shown] = width;
            heights[Shown] = height;
            sources[Shown] = source;
            Shown++;
            return true;
        }

        internal string Open()
        {
            Reading = true;
            if (Shown == 0) return "Proof sheet: no prints yet. Order one at Fotografie";
            return offered > Shown ? "Contact sheet: newest " + Shown + " of " + offered + " prints"
                                   : Shown == 1 ? "Contact sheet: 1 print" : "Contact sheet: " + Shown + " prints";
        }

        // Back to walking. Returns true when something was showing.
        internal bool Close()
        {
            if (!Reading) return false;
            Drop();
            return true;
        }

        // Per frame while inside. Closes when the visitor leaves the desk or
        // the room, or when any shown handle is no longer alive (released by
        // its owner). Returns true when the caller must refresh the quads.
        internal bool Step(bool ownsDesk, Func<T, bool> alive)
        {
            if (!Reading) return false;
            if (!ownsDesk) return Close();
            for (int i = 0; i < Shown; i++)
                if (!alive(handles[i])) return Close();
            return false;
        }

        internal bool Holds(T handle)
        {
            if (handle == null) return false;
            for (int i = 0; i < Shown; i++) if (handles[i] == handle) return true;
            return false;
        }

        internal void Clear() { Drop(); offered = 0; }

        void Drop()
        {
            Reading = false;
            for (int i = 0; i < Capacity; i++)
            {
                handles[i] = null;
                widths[i] = heights[i] = 0;
                sources[i] = SheetSource.None;
            }
            Shown = 0;
        }
    }
}
