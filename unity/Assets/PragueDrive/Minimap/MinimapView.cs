using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace PragueDrive
{
    /// <summary>
    /// Draws the corner minimap: a top-down orthographic camera into a small RenderTexture, then the street names,
    /// markers and the player's arrow over it. The camera renders at 20 Hz, not every frame, and everything drawn on
    /// top uses the pose it rendered with, so the picture and its labels never slide against each other.
    /// Keys: <c>.</c> cycles heading-up, north-up, off. <c>,</c> cycles the zoom.
    /// </summary>
    public sealed class MinimapView : MonoBehaviour
    {
        /// <summary>Half the map's width in metres at each zoom step.</summary>
        public static readonly float[] ZoomHalfExtents = { 45f, 70f, 110f };
        public const int Resolution = 256;
        public const float RefreshSeconds = 1f / 20f;
        const float CameraHeight = 150f, CameraRange = 400f;
        const int MaxLabels = 8;
        const float BaseSize = 220f, Frame = 5f;

        static readonly Color Ink = new Color32(13, 24, 31, 244);
        static readonly Color Cream = new Color32(255, 249, 232, 255);
        static readonly Color Gold = new Color32(255, 175, 71, 255);
        static readonly Color Dim = new Color32(13, 24, 31, 170);

        PragueGame game;
        Camera lens;
        RenderTexture target;
        MinimapLabels streets;
        Texture2D pointer;
        Font font;
        GUIStyle style, goldStyle;
        readonly GUIContent content = new GUIContent();
        readonly Dictionary<string, float> widths = new Dictionary<string, float>();
        readonly List<MinimapLabels.Label> labels = new List<MinimapLabels.Label>(MaxLabels);
        readonly float[] labelX = new float[MaxLabels], labelY = new float[MaxLabels];
        readonly float[] labelW = new float[MaxLabels], labelH = new float[MaxLabels];
        readonly bool[] labelOk = new bool[MaxLabels];

        int zoom = 1;
        bool userOn = true, drawn, fogWas, haveFrame;
        float nextRender;
        float frameX, frameZ, frameYaw, frameHalf, framePlayerYaw;
        int styleSize;
        string zoomText = "";

        void Awake()
        {
            font = Resources.Load<Font>("Hud/BarlowCondensed-SemiBold");
            pointer = Resources.Load<Texture2D>("Hud/Pointer");
            var table = Resources.Load<TextAsset>("Names/Streets");
            if (!font || !pointer || !table)
            {
                Debug.LogWarning("Minimap: missing HUD font, pointer or street names; minimap off.");
                enabled = false;
                return;
            }
            streets = new MinimapLabels(table.text);

            target = new RenderTexture(Resolution, Resolution, 16, RenderTextureFormat.ARGB32)
            {
                name = "Minimap", filterMode = FilterMode.Bilinear, antiAliasing = 1, useMipMap = false
            };
            var mount = new GameObject("Minimap camera");
            mount.transform.SetParent(transform, false);
            lens = mount.AddComponent<Camera>();
            lens.orthographic = true;
            lens.nearClipPlane = 1f;
            lens.farClipPlane = CameraRange;
            lens.clearFlags = CameraClearFlags.SolidColor;
            lens.backgroundColor = new Color(.05f, .09f, .12f, 1f);
            lens.allowHDR = false;
            lens.allowMSAA = false;
            lens.useOcclusionCulling = false;
            lens.depth = -50;
            lens.targetTexture = target;
            lens.enabled = false;
            var data = lens.GetUniversalAdditionalCameraData();
            data.renderPostProcessing = false;
            data.renderShadows = false;
            data.antialiasing = AntialiasingMode.None;
            data.requiresDepthOption = CameraOverrideOption.Off;
            data.requiresColorOption = CameraOverrideOption.Off;
        }

        void OnEnable()
        {
            RenderPipelineManager.beginCameraRendering += BeginRender;
            RenderPipelineManager.endCameraRendering += EndRender;
        }

        void OnDisable()
        {
            RenderPipelineManager.beginCameraRendering -= BeginRender;
            RenderPipelineManager.endCameraRendering -= EndRender;
            if (lens) lens.enabled = false;
        }

        void OnDestroy()
        {
            if (target) { target.Release(); Destroy(target); }
        }

        // Fog is a global setting; the map camera reads the flat colours, so fog is off for it alone.
        void BeginRender(ScriptableRenderContext context, Camera camera)
        {
            if (camera != lens) return;
            fogWas = RenderSettings.fog;
            RenderSettings.fog = false;
        }

        void EndRender(ScriptableRenderContext context, Camera camera)
        {
            if (camera == lens) RenderSettings.fog = fogWas;
        }

        void Update()
        {
            if (!game) { game = FindFirstObjectByType<PragueGame>(); return; }
            if (!game.MinimapAvailable) return;
            if (Input.GetKeyDown(KeyCode.Period)) CycleView();
            if (Input.GetKeyDown(KeyCode.Comma)) CycleZoom();
        }

        void CycleView()
        {
            if (!userOn) { userOn = true; Minimap.HeadingUp = true; game.MinimapNotice("Minimap   /   Heading up"); }
            else if (Minimap.HeadingUp) { Minimap.HeadingUp = false; game.MinimapNotice("Minimap   /   North up"); }
            else { userOn = false; game.MinimapNotice("Minimap   /   Off"); }
            haveFrame = false;
        }

        void CycleZoom()
        {
            if (!userOn) return;
            zoom = (zoom + 1) % ZoomHalfExtents.Length;
            haveFrame = false;
            game.MinimapNotice("Minimap   /   " + (int)(ZoomHalfExtents[zoom] * 2) + " m across");
        }

        void LateUpdate()
        {
            drawn = lens && game && Minimap.Enabled && userOn && game.MinimapAvailable;
            if (!lens) return;
            if (!drawn) { lens.enabled = false; haveFrame = false; return; }
            if (haveFrame && Time.unscaledTime < nextRender) { lens.enabled = false; return; }

            nextRender = Time.unscaledTime + RefreshSeconds;
            frameX = game.PlayerX;
            frameZ = game.PlayerZ;
            framePlayerYaw = game.PlayerYaw;
            frameYaw = MinimapMath.ViewYaw(Minimap.HeadingUp, framePlayerYaw);
            frameHalf = ZoomHalfExtents[zoom];
            lens.cullingMask = Minimap.CullingMask;
            lens.orthographicSize = frameHalf;
            lens.transform.SetPositionAndRotation(
                new Vector3(frameX, game.MinimapGroundHeight + CameraHeight, frameZ),
                Quaternion.Euler(90f, frameYaw, 0f));
            lens.enabled = true;
            haveFrame = true;
            streets.Collect(frameX, frameZ, frameYaw, frameHalf, MaxLabels, labels);
            zoomText = (int)(frameHalf * 2) + " m";
        }

        void OnGUI()
        {
            if (!drawn || !haveFrame || Event.current.type != EventType.Repaint) return;
            float scale = Mathf.Clamp(Screen.height / 1080f, .75f, 1.6f);
            float size = Mathf.Round(BaseSize * scale), frame = Mathf.Round(Frame * scale);
            float margin = Mathf.Round(24 * scale);
            var outer = new Rect(Screen.width - margin - size - 2 * frame, margin, size + 2 * frame, size + 2 * frame);
            Fill(outer, Ink);
            Fill(new Rect(outer.x + frame, outer.y, 30 * scale, Mathf.Max(2, 3 * scale)), Gold);
            var inner = new Rect(outer.x + frame, outer.y + frame, size, size);
            GUI.DrawTexture(inner, target, ScaleMode.StretchToFill, false);

            GUI.BeginGroup(inner);
            EnsureStyle(Mathf.RoundToInt(13 * scale));
            DrawLabels(size, scale);
            DrawMarkers(size, scale);
            DrawCompass(size, scale);
            DrawArrow(size, scale);
            GUI.EndGroup();

            float zw = Mathf.Round(46 * scale), zh = Mathf.Round(17 * scale);
            var tag = new Rect(inner.xMax - zw, inner.yMax - zh, zw, zh);
            Fill(tag, Dim);
            GUI.Label(tag, zoomText, goldStyle);
        }

        void EnsureStyle(int fontSize)
        {
            if (style != null && styleSize == fontSize) return;
            styleSize = fontSize;
            widths.Clear();
            style = new GUIStyle(GUI.skin.label)
            {
                font = font, fontSize = fontSize, alignment = TextAnchor.MiddleCenter, clipping = TextClipping.Overflow,
                wordWrap = false, padding = new RectOffset(0, 0, 0, 0), margin = new RectOffset(0, 0, 0, 0)
            };
            style.normal.textColor = Cream;
            goldStyle = new GUIStyle(style);
            goldStyle.normal.textColor = Gold;
        }

        float Width(string text)
        {
            if (widths.TryGetValue(text, out float w)) return w;
            content.text = text;
            w = style.CalcSize(content).x;
            widths[text] = w;
            return w;
        }

        void DrawLabels(float size, float scale)
        {
            int n = Mathf.Min(labels.Count, MaxLabels);
            float padX = 4 * scale, height = styleSize + 3 * scale;
            for (int i = 0; i < n; i++)
            {
                MinimapMath.MapToPixel(labels[i].MapX, labels[i].MapY, frameHalf, size, out labelX[i], out labelY[i]);
                labelW[i] = Width(labels[i].Name) + 2 * padX;
                labelH[i] = height;
            }
            MinimapMath.AcceptLabels(labelX, labelY, labelW, labelH, n, size, 3 * scale, 16 * scale, labelOk);
            for (int i = 0; i < n; i++)
            {
                if (!labelOk[i]) continue;
                var box = new Rect(labelX[i] - labelW[i] * .5f, labelY[i] - labelH[i] * .5f, labelW[i], labelH[i]);
                Fill(box, Dim);
                GUI.Label(box, labels[i].Name, style);
            }
        }

        void DrawMarkers(float size, float scale)
        {
            var markers = Minimap.Markers;
            for (int i = 0; i < markers.Count; i++)
            {
                var m = markers[i];
                MinimapMath.WorldToMap(m.X, m.Z, frameX, frameZ, frameYaw, out float mx, out float my);
                float inset = 7 * scale;
                bool edge = MinimapMath.ClampToEdge(mx, my, frameHalf, inset * 2 * frameHalf / size, out mx, out my);
                MinimapMath.MapToPixel(mx, my, frameHalf, size, out float px, out float py);
                float s = (edge ? 8 : 11) * scale;
                Fill(new Rect(px - s * .5f - 2, py - s * .5f - 2, s + 4, s + 4), Ink);
                var colour = new Color(m.R, m.G, m.B, edge ? m.A * .85f : m.A);
                Fill(new Rect(px - s * .5f, py - s * .5f, s, s), colour);
            }
        }

        // A small N on the edge, in the direction of north.
        void DrawCompass(float size, float scale)
        {
            if (Minimap.HeadingUp)
            {
                MinimapMath.WorldToMap(frameX, frameZ + 1000f, frameX, frameZ, frameYaw, out float mx, out float my);
                MinimapMath.ClampToEdge(mx, my, frameHalf, 11 * scale * 2 * frameHalf / size, out mx, out my);
                MinimapMath.MapToPixel(mx, my, frameHalf, size, out float px, out float py);
                var disc = new Rect(px - 9 * scale, py - 9 * scale, 18 * scale, 18 * scale);
                Fill(disc, Dim);
                GUI.Label(disc, "N", goldStyle);
            }
        }

        void DrawArrow(float size, float scale)
        {
            float half = 13 * scale;
            var at = new Vector2(size * .5f, size * .5f);
            Matrix4x4 original = GUI.matrix;
            // The map already turns with the player when heading-up, so the arrow only turns on a north-up map.
            GUIUtility.RotateAroundPivot(Minimap.HeadingUp ? 0f : framePlayerYaw, at);
            GUI.DrawTexture(new Rect(at.x - half, at.y - half, half * 2, half * 2), pointer);
            GUI.matrix = original;
        }

        static void Fill(Rect rect, Color colour)
        {
            Color was = GUI.color;
            GUI.color = colour;
            GUI.DrawTexture(rect, Texture2D.whiteTexture);
            GUI.color = was;
        }
    }
}
