using UnityEngine;

namespace PragueDrive
{
    sealed partial class DrivePanel
    {
        internal bool Mixing { get; private set; }
        bool movingFader, quickMix;
        int selectedBus;
        static readonly string[] Channels = { "MASTER", "ENGINE", "ROAD", "SURROUNDINGS", "VALKA RADIO" };
        static readonly string[] Sources = {
            "All sound", "Motor, gears and horn", "Tyres, wind and bumps",
            "Tram, traffic, rain and steps"
        };

        internal void OpenMix(bool quick)
        {
            CancelMapInput();
            Mixing = true;
            quickMix = quick;
        }

        void LeaveMix(PragueGame game)
        {
            CancelMapInput();
            Mixing = false;
            if (quickMix) game.ToggleMap();
        }

        void SetFader(PragueGame game, int level)
        {
            var bus = (MixBus)selectedBus;
            var next = game.Levels.With(bus, level);
            if (next[bus] != game.Levels[bus]) game.SetLevels(next);
        }

        internal bool MixKeys(PragueGame game)
        {
            if (!Mixing)
            {
                if (!Input.GetKeyDown(KeyCode.F2)) return false;
                OpenMix(false);
                return true;
            }
            if (Input.GetKeyDown(KeyCode.Escape) || Input.GetKeyDown(KeyCode.F2))
            {
                LeaveMix(game);
                return true;
            }
            int row = (Input.GetKeyDown(KeyCode.DownArrow) ? 1 : 0) - (Input.GetKeyDown(KeyCode.UpArrow) ? 1 : 0);
            int step = (Input.GetKeyDown(KeyCode.RightArrow) ? 1 : 0) - (Input.GetKeyDown(KeyCode.LeftArrow) ? 1 : 0);
            if (row == 0 && step == 0) return false;
            movingFader = false;
            selectedBus = Mathf.Clamp(selectedBus + row, 0, Channels.Length - 1);
            if (step != 0) SetFader(game, game.Levels[(MixBus)selectedBus] + step * 5);
            return true;
        }

        void FaderGesture(PragueGame game, float x, float y, float width)
        {
            Event e = Event.current;
            Vector2 pos = e.mousePosition;
            if (e.type == EventType.MouseDown && e.button == 0 &&
                new Rect(x, y, width, Channels.Length * 49).Contains(pos))
            {
                selectedBus = Mathf.Clamp((int)((pos.y - y) / 49), 0, Channels.Length - 1);
                movingFader = pos.y - y - selectedBus * 49 >= 22;
                if (movingFader) SetFader(game, Mathf.RoundToInt((pos.x - x - 7) * 100 / (width - 14)));
                e.Use();
            }
            else if (movingFader && e.button == 0 &&
                     (e.type == EventType.MouseDrag || e.type == EventType.MouseUp))
            {
                SetFader(game, Mathf.RoundToInt((pos.x - x - 7) * 100 / (width - 14)));
                if (e.type == EventType.MouseUp) movingFader = false;
                e.Use();
            }
        }

        void Mixer(PragueGame game, float b, float y)
        {
            const float w = 369;
            string radioSource = RadioSource(game);
            Text(b, y + 30, 175, 32, "SOUND MIX", 21, Mint, compact);
            if (Action(b + 218, y + 27, 151, 38, quickMix ? "F2    RETURN" : "F2    BACK")) LeaveMix(game);
            Text(b, y + 68, w, 26, "Drag a level    /    Up, Down select    /    Left, Right adjust", 15, Steel, compact);
            FaderGesture(game, b, y + 96, w);
            for (int i = 0; i < Channels.Length; ++i)
            {
                float top = y + 96 + i * 49;
                var bus = (MixBus)i;
                int level = game.Levels[bus];
                bool active = selectedBus == i;
                var colour = active ? Gold : Mint;
                Text(b, top, 109, 24, Channels[i], 16, active ? Gold : Cream, compact);
                string source = bus == MixBus.Radio ? radioSource : Sources[i];
                Text(b + 115, top, 196, 24, source, 15, Steel, compact);
                Text(b + 312, top, 57, 24, level + "%", 16, colour, compact, TextAnchor.MiddleRight);
                float filled = (w - 14) * level / 100;
                Box(b + 7, top + 31, w - 14, 5, Border, 2);
                Box(b + 7, top + 31, filled, 5, colour, 2);
                Box(b + filled, top + 26, 14, 15, colour, 6);
            }
            // Preserve the listener's master volume, including when changing presets.
            if (Action(b, y + 350, 117, 37, "STREET"))
                game.SetLevels(game.Levels.With(MixBus.Engine, 65).With(MixBus.Road, 70)
                    .With(MixBus.Ambience, 100).With(MixBus.Radio, 45));
            if (Action(b + 126, y + 350, 117, 37, "MUSIC"))
                game.SetLevels(game.Levels.With(MixBus.Engine, 50).With(MixBus.Road, 60)
                    .With(MixBus.Ambience, 65).With(MixBus.Radio, 100));
            if (Action(b + 252, y + 350, 117, 37, "ORIGINAL"))
                game.SetLevels(default(MixLevels).With(MixBus.Master, game.Levels[MixBus.Master]));
            string note = game.Muted ? "Sound muted    /    V to unmute" :
                game.Levels[MixBus.Master] == 0 ? "Master is silent    /    Raise it to hear the mix" :
                "Presets keep your master volume. Listen when you resume.";
            Text(b, y + 395, w, 25, note, 15, Steel, compact);
        }

        static string RadioSource(PragueGame game)
        {
            if (game.OnTram) return "Car radio muted on board";
            if (!game.Indoors && game.OnFoot && game.CarDistance >= 16) return "Away from the car";
            var receiver = game.Receiver;
            if (receiver && receiver.Powered) return receiver.Title;
            return game.Indoors ? "T to switch on the stereo" : "T in the car to switch on";
        }
    }
}
