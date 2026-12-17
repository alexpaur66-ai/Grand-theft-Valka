using UnityEngine;

namespace PragueDrive
{
    sealed partial class DrivePanel
    {
        bool replayDragging;

        void ReplayDeck(PragueGame game)
        {
            var player = game.Replay;
            const float panel = 858, rail = panel - 44;
            float x = (width - panel) * .5f;
            const float y = 28;
            Box(x, y, panel, 164, Ink, 8);
            Text(x + 22, y + 12, 255, 32, "INSTANT REPLAY", 27, Cream, compact);
            Text(x + 280, y + 14, 181, 28, $"{player.Frame.Kph:0} km/h", 20, Mint, compact);
            Text(x + panel - 255, y + 14, 233, 28, $"{player.Position:0.0} / {player.Length:0.0} s", 21,
                Cream, compact, TextAnchor.MiddleRight);

            var line = new Rect(x + 22, y + 45, rail, 34);
            float progress = (float)(player.Position / player.Length);
            Box(line.x, line.y + 14, line.width, 5, Slate, 2);
            Box(line.x, line.y + 14, line.width * progress, 5, Mint, 2);
            Box(line.x + line.width * progress - 5, line.y + 9, 10, 15, Gold, 2);
            Scrub(game, line);

            bool pad = game.ReplayPad;
            string rate = player.Rate == 1 ? "1×" : player.Rate == .5f ? "½×" : "¼×";
            float buttons = y + 83;
            if (Action(x + 22, buttons, 140, 37, (pad ? "A" : "SPACE") + (player.Paused ? "    PLAY" : "    PAUSE")))
                game.ReplayPause();
            if (Action(x + 171, buttons, 120, 37, (pad ? "RB" : "TAB") + "    " + rate)) player.NextRate();
            if (Action(x + 300, buttons, 176, 37, (pad ? "Y" : "C") + (game.HighReplay ? "    HIGH CHASE" : "    CHASE")))
                game.ReplayCamera();
            if (Action(x + 485, buttons, 128, 37, player.Loop ? "LOOP ON" : "LOOP OFF")) player.Loop = !player.Loop;
            if (Action(x + 622, buttons, 214, 37, "RESUME DRIVE", true)) game.EndReplay();

            string hint = pad ? "D-pad left/right to seek  ·  LB or B to return" : "Left/right to seek  ·  F9 or Esc to return";
            Text(x + 22, y + 129, 425, 21, hint, 15, Steel, compact);
            Text(x + 416, y + 129, 420, 21, "Traffic and pedestrians hidden  ·  Audio paused", 15,
                Steel, compact, TextAnchor.MiddleRight);
        }

        void Scrub(PragueGame game, Rect line)
        {
            Event e = Event.current;
            if (e.type == EventType.MouseDown) replayDragging = e.button == 0 && line.Contains(e.mousePosition);
            if (!replayDragging) return;
            if (e.type != EventType.MouseDown && e.type != EventType.MouseDrag && e.type != EventType.MouseUp) return;
            if (e.type == EventType.MouseUp) replayDragging = false;
            game.ScrubReplay(Mathf.Clamp01((e.mousePosition.x - line.x) / line.width) * game.Replay.Length,
                replayDragging);
            e.Use();
        }
    }
}
