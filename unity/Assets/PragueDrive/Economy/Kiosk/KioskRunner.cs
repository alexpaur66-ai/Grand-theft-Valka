using UnityEngine;

namespace PragueDrive
{
    /// <summary>Ticks the kiosk feature once a frame and draws its prompt (same strip as TakeParkedRunner).</summary>
    public sealed class KioskRunner : MonoBehaviour
    {
        static readonly Color Dim = new Color32(9, 19, 27, 202);
        static readonly Color Cream = new Color32(255, 249, 232, 255);
        PragueGame game;
        GUIStyle type;

        void Update()
        {
            if (!game) game = FindFirstObjectByType<PragueGame>();
            if (game) game.StepKiosk();
        }

        void OnGUI()
        {
            if (!game || Event.current.type != EventType.Repaint) return;
            string hint = game.KioskHint;
            if (hint.Length == 0) return;
            float scale = Mathf.Min(Screen.width / 1220f, Screen.height / 730f);
            if (scale <= 0) return;
            var previous = GUI.matrix;
            GUI.matrix = Matrix4x4.Scale(new Vector3(scale, scale, 1));
            try
            {
                float width = Screen.width / scale;
                var box = new Rect(width / 2 - 300, 28, 600, 40);
                GUI.DrawTexture(box, Texture2D.whiteTexture, ScaleMode.StretchToFill, true, 0, Dim, 0, 6);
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
