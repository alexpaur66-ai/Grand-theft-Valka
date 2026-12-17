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
        internal const float CoverTravel = .096f, PaperStartY = .866f, PaperTravel = .047f;
        internal const float PhotoWidth = .100f, PhotoHeight = .062f;

        readonly Action<T> release;
        readonly Func<T, bool> alive;
        T waiting, candidate;
        int waitingW, waitingH, candidateW, candidateH;
        float collectedNotice;

        internal PrintLocker(Action<T> release, Func<T, bool> alive = null)
        {
            this.release = release ?? (_ => { });
            this.alive = alive ?? (h => h != null);
        }

        internal Mode State { get; private set; }
        internal bool Choosing => State == Mode.ConfirmPrint || State == Mode.ConfirmReplace;
        internal T Waiting => waiting;
        internal float Open { get; private set; }
        internal float CoverOffset => CoverTravel * Smooth(Open);
        internal float PaperFraction => Smooth(Math.Clamp((Open - .45f) / .55f, 0, 1));
        internal bool Ready => waiting != null && Open == 1;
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

        internal string Prompt(bool inReach, bool hasPhoto, bool newer = false, bool pad = false)
        {
            if (!inReach) return "";
            switch (State)
            {
                case Mode.ConfirmPrint: return pad ? "A  Print photo    B  Cancel" : "E  Print photo    Esc  Cancel";
                case Mode.ConfirmReplace: return "E  Replace print    Esc  Keep it";
                case Mode.Waiting:
                    if (!Ready) return "Preparing your print…";
                    if (pad) return "A  Collect print";
                    return newer ? "E  Collect print    Shift+E  Replace" : "E  Collect print";
                default:
                    if (collectedNotice > 0) return pad ? "Print collected · X at a home frame" : "Print collected · Shift+E at a home frame";
                    if (pad) return hasPhoto ? "A  Use print locker" : "Print locker · View for a photo";
                    return hasPhoto ? "E  Use print locker" : "Print locker · U for a photo";
            }
        }

        // Outside the UI loop so hidden HUD and walks around the cabinet
        // cannot keep an unconfirmed order alive. Animate only in live play.
        internal void Step(bool inReach, float seconds)
        {
            Drop();
            if (!inReach) Cancel();
            if (!(seconds > 0) || float.IsInfinity(seconds)) return;
            Open = waiting != null ? Math.Min(1, Open + seconds / .27f) : Math.Max(0, Open - seconds / .21f);
            collectedNotice = Math.Max(0, collectedNotice - seconds);
        }

        static float Smooth(float t) => t * t * (3 - 2 * t);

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
                    if (!photo) return "Take a photo first";
                    Hold(latest, w, h);
                    State = Mode.ConfirmPrint;
                    return "Print this photo?";
                case Mode.ConfirmPrint:
                case Mode.ConfirmReplace:
                    if (candidate == null || !alive(candidate)) { Cancel(); return "That photo is no longer available"; }
                    var old = waiting;
                    waiting = candidate; waitingW = candidateW; waitingH = candidateH;
                    candidate = null;
                    State = Mode.Waiting;
                    if (old != null && old != waiting) release(old);
                    return "Preparing your print…";
                case Mode.Waiting:
                    if (!Ready) return "Preparing your print…";
                    if (replace)
                    {
                        if (!photo) return "Take a photo first";
                        if (latest == waiting) return "This photo is already waiting";
                        Hold(latest, w, h);
                        State = Mode.ConfirmReplace;
                        return "Replace the waiting print?";
                    }
                    if (offer == null || !offer(waiting, waitingW, waitingH))
                        return "Your print stays in the locker for now";
                    var taken = waiting;
                    waiting = null;
                    State = Mode.Empty;
                    collectedNotice = 2.4f;
                    release(taken);
                    return "Print collected · Home frames";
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
            Open = 0;
            collectedNotice = 0;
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

        internal static int ClickLength(int rate) => (int)(.065f * rate);

        // A damped relay and the quieter plastic catch that follows it.
        // Band-limit the modes for the lowest supported output rate.
        internal static void RenderClick(float[] samples, int rate)
        {
            for (int i = 0; i < samples.Length; i++)
            {
                float t = (float)i / rate;
                float q = Math.Max(0, t - .013f);
                float catchTone = MathF.Sin(2 * MathF.PI * 1340 * q) * MathF.Exp(-230 * q);
                float relay = MathF.Sin(2 * MathF.PI * 2420 * t) * MathF.Exp(-185 * t);
                float fade = Math.Min(1, (samples.Length - 1 - i) / (.004f * rate));
                samples[i] = .038f * fade * (relay + .28f * catchTone);
            }
        }
    }
}
