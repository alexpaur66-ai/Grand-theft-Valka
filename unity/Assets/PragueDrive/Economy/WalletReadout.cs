using UnityEngine;

namespace PragueDrive
{
    // Small corner readout of Wallet.Session and its last five changes. Starts
    // itself, skips Smoke/batch runs, and can be switched off with Visible.
    // Not compiled in the cloud checks (needs UnityEngine).
    internal sealed class WalletReadout : MonoBehaviour
    {
        const float Flash = 3f;
        public bool Visible = true;
        float shownAt = -100f;
        int seen;
        GUIStyle style;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void Start()
        {
            if (Application.isBatchMode) return;
            new GameObject("WalletReadout").AddComponent<WalletReadout>();
        }

        void Awake() => DontDestroyOnLoad(gameObject);

        void OnGUI()
        {
            var wallet = Wallet.Session;
            if (!Visible) return;
            if (wallet.Changes != seen) { seen = wallet.Changes; shownAt = Time.unscaledTime; }
            if (style == null) style = new GUIStyle(GUI.skin.label) { fontSize = 14, alignment = TextAnchor.UpperRight };
            bool recent = Time.unscaledTime - shownAt < Flash;
            int lines = recent ? wallet.Ledger.Count : 0;
            var box = new Rect(Screen.width - 260, 8, 250, 24 + 20 * lines);
            GUI.color = new Color(1, 1, 1, recent ? 1f : 0.6f);
            GUI.Label(new Rect(box.x, box.y, box.width, 22), wallet.Text, style);
            for (int i = 0; i < lines; i++)
                GUI.Label(new Rect(box.x, box.y + 22 + 20 * i, box.width, 20), wallet.Ledger[i].Text, style);
            GUI.color = Color.white;
        }
    }
}
