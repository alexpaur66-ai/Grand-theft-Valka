using UnityEngine;

namespace PragueDrive
{
    public sealed partial class PragueGame
    {
        readonly WalkPad walkPad = new();

        internal bool PadReady => useController && controller.Status == XboxInputStatus.Connected;
        internal bool PadEnabled => useController;
        internal bool OnBench => seats?.Active == true;
        string InteractKey => PadReady ? "A / E" : "E";
        string EnterKey => PadReady ? "Y / F" : "F";
        string PhotoKey => PadReady ? "View / U" : "U";

        void ResetControllerInput()
        {
            controller.Reset();
            walkPad.Reset();
        }

        WalkPadContext PadContext()
        {
            if (State == Mode.Map) return WalkPadContext.Map;
            if (State == Mode.Photo) return WalkPadContext.Photo;
            if (State != Mode.Driving || visit.Busy) return WalkPadContext.Off;
            if (OnTram) return WalkPadContext.OnTram;
            if (!OnFoot) return WalkPadContext.InCar;
            if (seats.Active) return WalkPadContext.Seated;
            return Indoors ? WalkPadContext.Indoors : WalkPadContext.OnFoot;
        }

        void ReadKeyboardPedals(out bool go, out bool stop)
        {
            bool w = Held(KeyCode.W), s = Held(KeyCode.S);
            if (State == Mode.Driving || State == Mode.Ready)
            {
                holdLensKeys &= w || s;
                holdShutter &= Held(KeyCode.Space);
            }
            go = (w && !holdLensKeys) || Held(KeyCode.UpArrow);
#if UNITY_STANDALONE_WIN && !UNITY_EDITOR
            go |= PragueSmokeRun.Accelerating;
#endif
            stop = (s && !holdLensKeys) || Held(KeyCode.DownArrow);
        }

        WalkPadFrame ReadWalkInput(float dt, bool go, bool stop, bool menu)
        {
            controller.Raw(out ushort buttons, out short leftX, out short leftY, out short rightX, out short rightY);
            var sample = new WalkPadSample((PadButtons)buttons, leftX, leftY, rightX, rightY);
            var keys = WalkKeys.FromDigital(go, stop, Held(KeyCode.A), Held(KeyCode.D),
                Held(KeyCode.LeftShift) || Held(KeyCode.RightShift));
            return walkPad.Step(PadContext(), PadReady, sample, dt, keys, menu);
        }

        void Walk(float dt, in WalkPadFrame foot)
        {
            float turn = (Held(KeyCode.RightArrow) ? 1 : 0) - (Held(KeyCode.LeftArrow) ? 1 : 0);
            float yaw = turn * 105 * dt + foot.Yaw, pitch = foot.Pitch;
            bool drag = Input.GetMouseButton(0) || Input.GetMouseButton(1);
            var pointer = Input.mousePosition;
            if (drag && walkingDrag)
            {
                float scale = 255f / Mathf.Max(Screen.width, 320);
                yaw += (pointer.x - walkMouse.x) * scale;
                pitch -= (pointer.y - walkMouse.y) * scale;
            }
            walkMouse = pointer;
            walkingDrag = drag;
            if (InTransit)
            {
                if (OnTram) visit.Look(yaw, pitch);
                return;
            }
            if (seats.Active)
            {
                seats.Step(walk, dt, yaw, pitch);
                return;
            }
            Person.Step(dt, foot.Forward, foot.Right, foot.Sprint, yaw, pitch);
        }
    }
}
