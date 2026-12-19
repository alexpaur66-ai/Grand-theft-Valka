using UnityEngine;

namespace PragueDrive
{
    /// <summary>
    /// Drives packet 5 without touching PragueGame.cs: started by
    /// PragueGame.TakeParked.cs after the scene loads, it ticks the feature
    /// once a frame and draws its prompt where the dashboard draws hints.
    /// </summary>
    public sealed class TakeParkedRunner : MonoBehaviour
    {
        static readonly Color Dim = new Color32(9, 19, 27, 202);
        static readonly Color Cream = new Color32(255, 249, 232, 255);
        static readonly Color Gold = new Color32(255, 175, 71, 255);
        PragueGame game;
        GUIStyle type;

        void Update()
        {
            if (!game) game = FindFirstObjectByType<PragueGame>();
            if (game) game.StepTakeParked(Time.deltaTime);
        }

        void OnDestroy()
        {
            if (game) game.DisposeTakeParked();
        }

        void OnGUI()
        {
            if (!game || Event.current.type != EventType.Repaint) return;
            string hint = game.TakeParkedHint;
            if (hint.Length == 0) return;
            float scale = Mathf.Min(Screen.width / 1220f, Screen.height / 730f);
            if (scale <= 0) return;
            var previous = GUI.matrix;
            GUI.matrix = Matrix4x4.Scale(new Vector3(scale, scale, 1));
            try
            {
                float width = Screen.width / scale;
                var box = new Rect(width / 2 - 245, 28, 490, 40);
                GUI.DrawTexture(box, Texture2D.whiteTexture, ScaleMode.StretchToFill, true, 0, Dim, 0, 6);
                float progress = game.TakeParkedProgress;
                if (progress > 0)
                    GUI.DrawTexture(new Rect(box.x + 8, box.yMax - 6, (box.width - 16) * progress, 3),
                        Texture2D.whiteTexture, ScaleMode.StretchToFill, true, 0, Gold, 0, 1);
                type ??= new GUIStyle
                {
                    clipping = TextClipping.Clip, richText = false, fontSize = 16,
                    alignment = TextAnchor.MiddleCenter, font = Resources.Load<Font>("Hud/Barlow-Medium")
                };
                type.normal.textColor = Cream;
                GUI.Label(new Rect(box.x, box.y - 1, box.width, box.height), hint, type);
            }
            finally { GUI.matrix = previous; }
        }
    }
}
