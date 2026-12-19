using System;
using System.Collections;
using UnityEngine;

namespace PragueDrive
{
    /// <summary>Borrow the street camera while PragueGame suspends the simulation.</summary>
    sealed class PhotoMode
    {
        readonly MonoBehaviour host;
        readonly Camera lens;
        readonly DistrictGround ground;
        readonly PhotoCamera orbit;
        readonly Action<Texture2D> printed;
        readonly PhotoWalk guide;
        // Asked once per framed photo of a listed view: title and light in,
        // what the shop would pay out (-1 when the photo job is off).
        readonly Func<string, string, int> quoted;
        PhotoWalk.Stop mark;
        System.Numerics.Vector3 Eye => new System.Numerics.Vector3(origin.x, origin.y, origin.z);
        bool Framed => mark != null && mark.Framed(Eye, yaw, pitch, focal, lens.aspect);
        readonly Font font = Resources.Load<Font>("Hud/BarlowCondensed-SemiBold");
        readonly GUIStyle type = new GUIStyle { clipping = TextClipping.Clip, richText = false };
        static readonly Color Ink = new Color32(13, 24, 31, 232);
        static readonly Color Cream = new Color32(255, 249, 232, 255);
        static readonly Color Gold = new Color32(255, 175, 71, 255);
        static readonly Color Mint = new Color32(116, 235, 202, 255);

        Vector3 origin, mouse;
        Quaternion rotation;
        float fov, yaw, pitch, focal, roll;
        VehicleBody body;
        bool active, onFoot, riding, hidden, dragging, blocked, padControls;
        PhotoView view;
        int pending = -1, credited = -1;
        string notice;
        float noticeUntil;

        public PhotoMode(MonoBehaviour host, Camera lens, DistrictGround ground, SightLine sight, Action<Texture2D> printed, PhotoWalk guide,
            Func<string, string, int> quoted = null)
        {
            this.printed = printed;
            this.quoted = quoted;
            this.guide = guide;
            this.host = host;
            this.lens = lens;
            this.ground = ground;
            orbit = new PhotoCamera(ground, sight);
        }

        public void Begin(in RidePose pose, bool onFoot, PhotoWalk.Stop mark, bool onTram = false)
        {
            if (active) return;
            this.onFoot = onFoot;
            body = pose.Body;
            riding = onTram;
            this.mark = onFoot ? mark : null;
            origin = lens.transform.position;
            rotation = lens.transform.rotation;
            fov = lens.fieldOfView;
            active = true;
            hidden = dragging = padControls = false;
            notice = null;
            if (!onFoot) orbit.Begin((float)pose.X, pose.BodyHeight, (float)pose.Z, pose.Yaw);
            Compose(new PhotoControls { Reset = true });
        }

        public void End()
        {
            if (!active) return;
            active = false;
            pending = credited = -1;
            orbit.End();
            if (!lens) return;
            lens.transform.SetPositionAndRotation(origin, rotation);
            lens.fieldOfView = fov;
        }

        public void Tick(float zoom, float roll, in WalkPadFrame pad = default, bool controllerReady = false)
        {
            if (!active || !Application.isFocused) return;
            padControls = controllerReady;
            if (Input.GetKeyDown(KeyCode.Tab)) hidden = !hidden;
            bool drag = Input.GetMouseButton(0) || Input.GetMouseButton(1);
            Vector3 now = Input.mousePosition;
            Vector3 delta = drag && dragging ? (now - mouse) * (1400f / Mathf.Max(Screen.width, 320)) : Vector3.zero;
            mouse = now;
            dragging = drag;
            float dt = Mathf.Min(.1f, Time.unscaledDeltaTime);
            float wheel = Input.mouseScrollDelta.y;
            // Orbit adds horizontal movement, walking subtracts it. Both subtract vertical movement.
            float yawScale = (onFoot ? -1 : 1) / PhotoCamera.DegreesPerPixel;
            Compose(Input.GetKeyDown(KeyCode.R) || pad.Has(WalkCommand.ResetPhoto)
                ? new PhotoControls { Reset = true } : new PhotoControls
            {
                DeltaTime = dt,
                MouseX = -delta.x + pad.Yaw * yawScale,
                MouseY = delta.y - pad.Pitch / PhotoCamera.DegreesPerPixel,
                RadiusChange = -wheel * .55f,
                FocalChange = dt * 40 * Mathf.Clamp(zoom + pad.Zoom, -1, 1) + (onFoot ? wheel * 4 : 0),
                RollChange = dt * 30 * Mathf.Clamp(roll + pad.Roll, -1, 1)
            });
            if (mark != null && (Input.GetKeyDown(KeyCode.F) || pad.Has(WalkCommand.FramePhoto)))
            {
                (yaw, pitch, focal) = mark.Compose(Eye, lens.aspect);
                roll = 0;
                Compose(default);
            }
            if ((Input.GetKeyDown(KeyCode.Space) || pad.Has(WalkCommand.Shutter)) && pending < 0)
            {
                if (!DesktopPlayer) Show("Saving requires a desktop build");
                else if (blocked) Show("No clear view here");
                else if (!PhotoAlbum.Fits(Screen.width, Screen.height)) Show("Resize the window to save a photo");
                else
                {
                    pending = Time.frameCount;
                    host.StartCoroutine(Expose(pending, DateTime.UtcNow));
                }
            }
        }

        void Compose(in PhotoControls c)
        {
            if (onFoot)
            {
                // The walking rig already has a valid eye point. Pivot in place.
                if (c.Reset)
                {
                    yaw = rotation.eulerAngles.y;
                    pitch = Mathf.DeltaAngle(0, rotation.eulerAngles.x);
                    roll = 0;
                    focal = 12 / Mathf.Tan(.5f * fov * Mathf.Deg2Rad);
                }
                yaw = Mathf.Repeat(yaw - c.MouseX * PhotoCamera.DegreesPerPixel, 360);
                pitch = Mathf.Clamp(pitch - c.MouseY * PhotoCamera.DegreesPerPixel, -85, 85);
                roll = Mathf.Clamp(roll + c.RollChange, -PhotoCamera.MaxRoll, PhotoCamera.MaxRoll);
                focal = Mathf.Clamp(focal + c.FocalChange, PhotoCamera.MinFocal, PhotoCamera.MaxFocal);
                lens.transform.SetPositionAndRotation(origin, Quaternion.Euler(pitch, yaw, -roll));
                lens.fieldOfView = PhotoCamera.FieldOfViewFor(focal);
                blocked = !ground.Contains(origin.x, origin.z);
                return;
            }

            view = orbit.Step(c);
            blocked = view.Enclosed || !ground.Contains(view.X, view.Z);
            if (blocked) return;
            var eye = new Vector3(view.X, view.Y, view.Z);
            var aim = new Vector3(view.TargetX, view.TargetY, view.TargetZ);
            var up = new Vector3(view.UpX, view.UpY, view.UpZ);
            lens.transform.SetPositionAndRotation(eye, Quaternion.LookRotation(aim - eye, up));
            lens.fieldOfView = view.FieldOfView;
            focal = view.FocalLength;
            roll = view.Roll;
        }

        static bool DesktopPlayer =>
            !Application.isEditor && (Application.platform == RuntimePlatform.WindowsPlayer ||
                                      Application.platform == RuntimePlatform.OSXPlayer ||
                                      Application.platform == RuntimePlatform.LinuxPlayer);

        void Show(string text)
        {
            notice = text;
            noticeUntil = Time.unscaledTime + 3;
        }

        IEnumerator Expose(int frame, DateTime utc)
        {
            // Capture just this rendered game frame, after the credit replaces the controls.
            yield return new WaitForEndOfFrame();
            if (pending != frame) yield break;
            pending = -1;
            if (!active || !host.isActiveAndEnabled || !Application.isFocused) yield break;
            if (frame != Time.frameCount || credited != frame || !PhotoAlbum.Fits(Screen.width, Screen.height))
            {
                Show("Frame changed. Try again");
                yield break;
            }

            Texture2D shot = null;
            try
            {
                shot = ScreenCapture.CaptureScreenshotAsTexture();
                if (!shot || shot.width != Screen.width || shot.height != Screen.height)
                    Show("Frame unavailable. Try again");
                else
                {
                    byte[] png = shot.EncodeToPNG();
                    string name = PhotoAlbum.Save(Application.persistentDataPath, utc, png);
                    Show("Saved   /   " + PhotoAlbum.Folder + "   /   " + name);
                    bool framed = Framed;
                    bool newView = framed && guide.Add(mark);
                    if (newView)
                    {
                        Show($"{mark.Title}    /    {guide.Total} of {guide.Stops.Length} views saved");
                        try { PlayerPrefs.SetInt(PhotoWalk.Key, guide.Saved); }
                        catch (PlayerPrefsException) { Show("Saved PNG    /    Photo progress is temporary"); }
                    }
                    int offer = framed && quoted != null ? quoted(mark.Title, mark.Light) : -1;
                    if (offer >= 0)
                        Show(newView ? notice + $"    /    Fotografie pays {Wallet.Format(offer)}"
                            : $"{mark.Title}    /    Fotografie pays {Wallet.Format(offer)}");
                    string hunted = PhotoHuntHook.Taken(lens);
                    if (hunted != null) Show(hunted);
                    try { printed(shot); }
                    catch (Exception) { Show("Saved the PNG    /    Frame preview unavailable"); }
                }
            }
            catch (Exception)
            {
                Show("Could not save PNG. Check free space and folder permissions");
            }
            finally
            {
                if (shot) UnityEngine.Object.Destroy(shot);
            }
        }

        void Label(Rect rect, string text, int size, Color color, TextAnchor align = TextAnchor.MiddleLeft)
        {
            type.font = font;
            type.fontSize = size;
            type.normal.textColor = color;
            type.alignment = align;
            GUI.Label(rect, text, type);
        }

        static void Panel(Rect rect) =>
            GUI.DrawTexture(rect, Texture2D.whiteTexture, ScaleMode.StretchToFill, true, 0, Ink, 0, 5);

        public void Draw()
        {
            if (!active || Event.current.type != EventType.Repaint) return;
            int w = Screen.width, h = Screen.height;
            if (pending >= 0)
            {
                const string credit = "© OpenStreetMap contributors   /   openstreetmap.org/copyright";
                int size = Mathf.Clamp(Mathf.RoundToInt(h / 60f), 13, Mathf.Min(32, (w - 16) / 31));
                float width = Mathf.Min(w - 16, size * 31);
                var box = new Rect(w - 8 - width, h - 8 - size * 2.85f, width, size * 2.85f);
                Panel(box);
                Label(new Rect(box.x, box.y, width, size * 1.55f), credit, size, Cream, TextAnchor.MiddleCenter);
                Label(new Rect(box.x, box.y + size * 1.25f, width, size * 1.55f),
                    "Adapted terrain   /   ČÚZK, 2026   /   CC BY 4.0", size, Cream, TextAnchor.MiddleCenter);
                credited = Time.frameCount;
                return;
            }

            float scale = Mathf.Min(Mathf.Min(w / 1140f, h / 440f), 2f);
            if (scale <= 0) return;
            Matrix4x4 before = GUI.matrix;
            GUI.matrix = Matrix4x4.Scale(new Vector3(scale, scale, 1));
            float x = w / scale * .5f - 540, y = h / scale - 106;
            if (!hidden)
            {
                if (mark != null)
                {
                    string status = guide.Collected(mark) ? "SAVED" : "IN FRAME";
                    float top = 24;
                    Panel(new Rect(x + 210, top, 660, 52));
                    Label(new Rect(x + 230, top, 295, 52), mark.Title + "   /   " + mark.Light, 20, Cream);
                    Label(new Rect(x + 531, top, 225, 52), Framed ? status : padControls ? "Y / F    FRAME" : "F    FRAME",
                        20, Framed ? Mint : Gold, TextAnchor.MiddleCenter);
                    Label(new Rect(x + 756, top, 94, 52), $"{guide.Total} / {guide.Stops.Length}", 21, Mint, TextAnchor.MiddleRight);
                }
                Panel(new Rect(x, y, 1080, 80));
                Label(new Rect(x + 22, y + 6, 180, 32), riding ? "PHOTO   /   TRAM" : onFoot ? "PHOTO   /   ON FOOT" : body == VehicleBody.Saloon ? "PHOTO   /   SALOON" : body == VehicleBody.Crossover ? "PHOTO   /   CROSSOVER" : "PHOTO   /   VLTAVA GT", 22, Gold);
                string reach = onFoot ? "Eye level" : $"{view.FocusDistance:0.0} m" + (view.Constrained ? "   ·   Limited" : "");
                Label(new Rect(x + 232, y + 6, 510, 32),
                      blocked ? "No clear view" : $"{focal:0} mm     /     {roll:+0;-0;0}°     /     {reach}", 21, Cream);
                string save = padControls ? "A / SPACE    SAVE PNG" : "SPACE    SAVE PNG";
                Label(new Rect(x + 746, y + 6, 312, 32), DesktopPlayer ? save : "DESKTOP BUILD TO SAVE",
                    21, Mint, TextAnchor.MiddleRight);
                string drag = onFoot ? "DRAG   Look     /     WHEEL   Zoom" : "DRAG   Orbit     /     WHEEL   Distance";
                Label(new Rect(x + 22, y + 39, 1036, 32),
                      padControls ? "RIGHT STICK   Aim     /     LEFT STICK   Lens     /     LB RB   Roll     /     X   Reset     /     B or View   Back"
                          : drag + "     /     W S   Lens     /     Q E   Roll     /     R   Reset     /     TAB   Hide     /     U  ESC   Back",
                      19, Cream);
            }
            if (notice != null && Time.unscaledTime < noticeUntil)
            {
                var toast = new Rect(x + 220, hidden ? y + 32 : y - 55, 640, 44);
                Panel(toast);
                Label(toast, notice, 20, Cream, TextAnchor.MiddleCenter);
            }
            GUI.matrix = before;
        }
    }
}
