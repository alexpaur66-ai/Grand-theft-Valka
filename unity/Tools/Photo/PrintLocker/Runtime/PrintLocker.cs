using System;

namespace PragueDrive
{
    // One compartment of an existing parcel locker on the Radlická lawn edge
    // (Smichov/Terminal/radlicka.py, variant chosen by locker_site.py). Pure C#: no
    // Unity types, files, saves or network. T is the caller's print handle
    // (a Texture2D in the game). The locker never creates or destroys a
    // handle. It calls release once for every handle it stops holding; the
    // caller destroys it only if nothing else (desk, rack, latest) holds it.
    internal sealed class PrintLocker<T> where T : class
    {
        internal enum Mode { Empty, ConfirmPrint, Waiting, ConfirmReplace }

        readonly Action<T> release;
        readonly Func<T, bool> alive;
        T waiting, candidate;
        int waitingW, waitingH, candidateW, candidateH;

        internal PrintLocker(Action<T> release, Func<T, bool> alive = null)
        {
            this.release = release ?? (_ => { });
            this.alive = alive ?? (h => h != null);
        }

        internal Mode State { get; private set; }
        internal bool Choosing => State == Mode.ConfirmPrint || State == Mode.ConfirmReplace;
        internal T Waiting => waiting;
        internal bool Holds(T handle) => handle != null && (handle == waiting || handle == candidate);

        // True when a walker centred at (x, z) looking along yaw (degrees,
        // forward = (sin, cos) as in WalkModel) can use the control panel.
        internal static bool InReach(float x, float z, float yaw)
        {
            if (float.IsNaN(x) || float.IsNaN(z) || float.IsNaN(yaw) || float.IsInfinity(x) || float.IsInfinity(z)) return false;
            float dx = x - PrintLockerSite.UseX, dz = z - PrintLockerSite.UseZ;
            if (dx * dx + dz * dz > PrintLockerSite.Radius * PrintLockerSite.Radius) return false;
            float fx = x - PrintLockerSite.PanelX, fz = z - PrintLockerSite.PanelZ;
            if (fx * PrintLockerSite.NormalX + fz * PrintLockerSite.NormalZ <= 0) return false;
            double a = yaw * (Math.PI / 180);
            double look = -(Math.Sin(a) * PrintLockerSite.NormalX + Math.Cos(a) * PrintLockerSite.NormalZ);
            return look >= PrintLockerSite.FacingCos;
        }

        // Polled every frame for the HUD. Leaving reach cancels a pending choice.
        internal string Prompt(bool inReach, bool hasPhoto)
        {
            Drop();
            if (!inReach) { Cancel(); return ""; }
            switch (State)
            {
                case Mode.ConfirmPrint: return "E    Print your latest photo here    /    Esc    Cancel";
                case Mode.ConfirmReplace: return "E    Replace the waiting print    /    Esc    Keep it";
                case Mode.Waiting: return "E    Collect your print" + (hasPhoto ? "    /    Shift+E    Print a newer photo" : "");
                default: return hasPhoto ? "E    Print locker    /    Your latest photo" : "Print locker    /    U    Take a photo first";
            }
        }

        // Explicit action at the panel. replace = Shift held (keyboard only).
        // offer hands a collected print to the home frames (WallPrintRack.Offer).
        internal string Use(bool inReach, bool replace, T latest, int w, int h, Func<T, int, int, bool> offer)
        {
            Drop();
            if (!inReach) { Cancel(); return ""; }
            bool photo = latest != null && alive(latest) && WallPrintRack<T>.Valid(w, h);
            switch (State)
            {
                case Mode.Empty:
                    if (!photo) return "U    Take a photo first";
                    Hold(latest, w, h);
                    State = Mode.ConfirmPrint;
                    return "E    Print your latest photo here    /    Esc    Cancel";
                case Mode.ConfirmPrint:
                case Mode.ConfirmReplace:
                    if (candidate == null || !alive(candidate)) { Cancel(); return "That photo is no longer available"; }
                    var old = waiting;
                    waiting = candidate; waitingW = candidateW; waitingH = candidateH;
                    candidate = null;
                    State = Mode.Waiting;
                    if (old != null && old != waiting) release(old);
                    return "Print ready in the locker    /    E    Collect";
                case Mode.Waiting:
                    if (replace)
                    {
                        if (!photo) return "U    Take a photo first";
                        if (latest == waiting) return "This photo is already waiting";
                        Hold(latest, w, h);
                        State = Mode.ConfirmReplace;
                        return "E    Replace the waiting print    /    Esc    Keep it";
                    }
                    if (offer == null || !offer(waiting, waitingW, waitingH))
                        return "Your print stays in the locker for now";
                    var taken = waiting;
                    waiting = null;
                    State = Mode.Empty;
                    release(taken);
                    return "Print collected    /    Shift+E at a home frame";
            }
            return "";
        }

        internal bool Cancel()
        {
            if (!Choosing) return false;
            var c = candidate;
            candidate = null;
            State = waiting != null ? Mode.Waiting : Mode.Empty;
            if (c != null && c != waiting) release(c);
            return true;
        }

        // End of the drive: release every handle once.
        internal void Clear()
        {
            Cancel();
            var w = waiting;
            waiting = null;
            State = Mode.Empty;
            if (w != null) release(w);
        }

        void Hold(T handle, int w, int h) { candidate = handle; candidateW = w; candidateH = h; }

        // A waiting print whose texture is gone is forgotten.
        void Drop()
        {
            if (waiting != null && !alive(waiting))
            {
                var w = waiting;
                waiting = null;
                if (State == Mode.Waiting) State = Mode.Empty;
                if (State == Mode.ConfirmReplace) State = Mode.ConfirmPrint;
                release(w);
            }
        }
    }
}
