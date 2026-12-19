using UnityEngine;

namespace PragueDrive
{
    /// <summary>
    /// Started by Runtime/PragueGame.Scooter.cs after the scene loads. Runs
    /// after PragueGame.Update each frame (execution order 100), so the
    /// rider and the camera are placed after the game's own walking step and
    /// before any LateUpdate. Draws the unlock prompt where the dashboard
    /// draws hints, and a small ride panel while riding.
    /// </summary>
    [DefaultExecutionOrder(100)]
    public sealed class ScooterRunner : MonoBehaviour
    {
        static readonly Color Dim = new Color32(9, 19, 27, 202);
        static readonly Color Cream = new Color32(255, 249, 232, 255);
        PragueGame game;
        GUIStyle type;

        void Update()
        {
            if (!game) game = FindFirstObjectByType<PragueGame>();
            if (game) game.StepScooter(Time.deltaTime);
        }

        void OnDestroy()
        {
            if (game) game.DisposeScooters();
        }

        void OnGUI()
        {
            if (!game || Event.current.type != EventType.Repaint || game.HideHud) return;
            string hint = game.ScooterHint;
            string status = game.ScooterStatus;
            if (hint.Length == 0 && status.Length == 0) return;
            float scale = Mathf.Min(Screen.width / 1220f, Screen.height / 730f);
            if (scale <= 0) return;
            var previous = GUI.matrix;
            GUI.matrix = Matrix4x4.Scale(new Vector3(scale, scale, 1));
            try
            {
                type ??= new GUIStyle
                {
                    clipping = TextClipping.Clip, richText = false, fontSize = 16,
                    alignment = TextAnchor.MiddleCenter, font = Resources.Load<Font>("Hud/Barlow-Medium")
                };
                type.normal.textColor = Cream;
                float width = Screen.width / scale, height = Screen.height / scale;
                if (hint.Length > 0) Panel(new Rect(width / 2 - 260, 28, 520, 40), hint);
                if (status.Length > 0) Panel(new Rect(width / 2 - 170, height - 132, 340, 36), status);
            }
            finally { GUI.matrix = previous; }
        }

        void Panel(Rect box, string text)
        {
            GUI.DrawTexture(box, Texture2D.whiteTexture, ScaleMode.StretchToFill, true, 0, Dim, 0, 6);
            GUI.Label(new Rect(box.x, box.y - 1, box.width, box.height), text, type);
        }
    }
}
