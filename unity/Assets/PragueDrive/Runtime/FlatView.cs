using System;
using UnityEngine;
using Object = UnityEngine.Object;

namespace PragueDrive
{
    // One resident at a time. Exterior geometry and street simulation stay
    // in the same scene, so the view from each casement follows the player.
    internal sealed partial class FlatView : IDisposable
    {
        static readonly int Front = Shader.PropertyToID("_PragueRoomFront");
        static readonly int Lights = Shader.PropertyToID("_PragueRoomLight");
        static readonly int BaseMap = Shader.PropertyToID("_BaseMap");
        static readonly int Mount = Shader.PropertyToID("_BaseMap_ST");

        readonly MeshLibrary art;
        readonly Transform parent;
        readonly Camera lens;
        readonly float streetNear;
        readonly FlatVisit visit;
        readonly Home hill = new Home(), city = new Home();
        Home home;
        Texture2D latest;
        AudioLowPassFilter wall;
        float spin, angle;

        sealed class Home
        {
            public GameObject Root;
            public MeshRenderer Frame;
            public Texture2D Print;
        }

        internal CarRadio Stereo { get; private set; }
        internal FlatPlan Inside => visit.Inside;
        internal WalkModel Person => Inside?.Walker;
        internal WalkFloor Surface => Inside == null ? WalkFloor.Street :
            Inside.OnRug(Person.X, Person.Z) ? WalkFloor.Rug :
            Inside == visit.Hill ? WalkFloor.Oak : InShop ? WalkFloor.Terrazzo : WalkFloor.Parquet;

        internal FlatView(MeshLibrary art, Camera lens, Transform parent)
        {
            this.art = art;
            this.parent = parent;
            this.lens = lens;
            streetNear = lens.nearClipPlane;
            visit = new FlatVisit(Plan("Hill"), Plan("City"), Plan(FlatPlan.PrintShop));
            desk = new PrintShopDesk<Texture2D>(ReleaseUnused, ShowShopPrint);
            ClearWindow();
        }

        internal void RegisterMap(DistrictDirectory places)
        {
            places.SetFlatApproaches(visit.Hill.At(0, -.68f), visit.City.At(0, -.65f));
            places.SetPrintShopApproach(visit.Shop.At(0, -.644f));
        }

        static string Plan(string key)
        {
            var data = Resources.Load<TextAsset>("Flats/" + key + "Plan");
            if (!data) throw new InvalidOperationException("Missing apartment floor plan " + key);
            return data.text;
        }

        internal bool AtLanding(WalkModel street, DistrictDirectory.Spot door)
        {
            var place = Inside ?? visit.AtDoor(street);
            return place != null && place.AtDoor(door.X, place.ApproachY, door.Z);
        }

        internal string Prompt(WalkModel street)
        {
            if (Inside == null)
            {
                var place = visit.AtDoor(street);
                return place == null ? "" : place == visit.Shop ? "E    Enter Fotografie"
                    : place == visit.Hill ? "E    Enter the garden flat" : "E    Go upstairs to the photographer’s flat";
            }
            if (visit.CanLeave) return "E    Return to the street";
            if (InShop) return ShopPrompt();
            if (visit.Near("print"))
                return latest ? "E    Frame your latest photo" : "U    Take a photo for this frame";
            if (visit.Near("lamp"))
                return Inside.Lamp ? "E    Switch off the reading lamp" : "E    Switch on the reading lamp";
            if (visit.Near("music")) return Stereo && Stereo.Powered ? "E    Stop the music"
                : Inside == visit.Hill ? "E    Play a record" : "E    Turn on the radio";
            return "";
        }

        internal string Use(WalkModel street, DriveModel car, DriveSound sound)
        {
            if (Inside != null)
            {
                if (visit.CanLeave)
                {
                    Exit();
                    return "Back outside    /    F at the car to get in";
                }
                if (InShop) return UseShop();
                if (visit.Near("print")) return FramePhoto();
                if (visit.Near("lamp"))
                {
                    Inside.Lamp = !Inside.Lamp;
                    return Inside.Lamp ? "Reading lamp on" : "Reading lamp off";
                }
                if (visit.Near("music")) return Music(false);
                return "Walk close to a lamp, picture frame or the door";
            }

            var place = visit.AtDoor(street);
            if (place == null) return "";
            var room = place == visit.Shop ? shop : place == visit.Hill ? hill : city;
            if (!room.Root)
            {
                room.Root = art.Load("Flats/" + place.Key, parent, (part, renderer) =>
                {
                    if (part != "print") return;
                    room.Frame = renderer;
                    renderer.enabled = false;
                });
                room.Root.SetActive(false);
            }
            if (!visit.Enter(street, car)) return "";
            home = room;
            home.Root.SetActive(true);
            if (InShop) ShowShopPrint();
            lens.nearClipPlane = .045f;
            if (!wall) wall = sound.gameObject.AddComponent<AudioLowPassFilter>();
            wall.cutoffFrequency = 2150;
            wall.lowpassResonanceQ = 1;
            wall.enabled = true;
            return place.Title + "    /    L lights    ·    E interact";
        }

        internal string ChangeCeiling()
        {
            Inside.Ceiling = !Inside.Ceiling;
            return Inside.Ceiling ? "Ceiling lights on" : "Ceiling lights off";
        }

        internal string Music(bool next)
        {
            if (InShop) return "E    Use the counter to choose a print";
            if (next && (!Stereo || !Stereo.Powered)) return "T    Turn on the stereo";
            if (!Stereo)
            {
                var receiver = new GameObject("Apartment stereo");
                receiver.transform.SetParent(parent, false);
                Stereo = receiver.AddComponent<CarRadio>();
            }
            return next ? Stereo.Next() : Stereo.Toggle();
        }

        internal void Step(float dt)
        {
            if (InShop) UpdateShop();
            if (Inside != visit.Hill) return;
            float target = Stereo && Stereo.TrackNumber > 0 ? 1 : 0;
            spin = Mathf.MoveTowards(spin, target, dt * 2.4f);
            // 33 1/3 RPM. Pause and photo mode freeze the disc in place.
            angle = Mathf.Repeat(angle + spin * dt * Mathf.PI / .9f, 2 * Mathf.PI);
        }

        internal void Sync()
        {
            var p = Inside;
            if (p == null) return;
            float offset = -System.Numerics.Vector2.Dot(p.Door, p.Outward) - .055f;
            Shader.SetGlobalVector(Front, new Vector4(p.Outward.X, p.Outward.Y, offset, 1));
            Shader.SetGlobalVector(Lights, new Vector4(p.Ceiling ? 1 : 0, p.Lamp ? 1 : 0,
                                                       Stereo && Stereo.Powered ? 1 : 0, angle));
        }

        internal static void ClearWindow()
        {
            Shader.SetGlobalVector(Front, Vector4.zero);
            Shader.SetGlobalVector(Lights, Vector4.zero);
        }

        internal void Exit()
        {
            if (Inside == null) return;
            if (InShop) LeaveShop();
            ClearWindow();
            if (Stereo && Stereo.Powered) Stereo.Toggle();
            spin = 0;
            if (wall) wall.enabled = false;
            if (lens) lens.nearClipPlane = streetNear;
            if (home.Root) home.Root.SetActive(false);
            home = null;
            visit.Reset();
        }

        // Only a successful photo taken in this session can be placed in a
        // frame. There is no album scan or read of files from a previous run.
        internal void KeepPhoto(Texture2D shot)
        {
            // Keep a small immutable texture. A visit can outlive a display
            // mode switch, which would discard persistent render targets.
            float scale = Mathf.Min(1, 960f / shot.width, 720f / shot.height);
            int w = Mathf.Max(1, Mathf.RoundToInt(shot.width * scale));
            int h = Mathf.Max(1, Mathf.RoundToInt(shot.height * scale));
            var previous = RenderTexture.active;
            bool srgb = GL.sRGBWrite;
            var target = RenderTexture.GetTemporary(w, h, 0, RenderTextureFormat.ARGB32,
                                                     RenderTextureReadWrite.sRGB);
            Texture2D paper = null;
            try
            {
                GL.sRGBWrite = QualitySettings.activeColorSpace == ColorSpace.Linear;
                Graphics.Blit(shot, target);
                RenderTexture.active = target;
                paper = new Texture2D(w, h, TextureFormat.RGBA32, true, false)
                    { name = "Prague print", wrapMode = TextureWrapMode.Clamp };
                paper.ReadPixels(new Rect(0, 0, w, h), 0, 0, false);
                paper.Apply(true, true);
                var former = latest;
                latest = paper;
                paper = null;
                desk.Keep(latest);
                ReleaseUnused(former);
            }
            finally
            {
                RenderTexture.active = previous;
                GL.sRGBWrite = srgb;
                RenderTexture.ReleaseTemporary(target);
                if (paper) Object.Destroy(paper);
            }
        }

        string FramePhoto()
        {
            if (!latest) return "U    Take a photograph first";
            if (!home.Frame) return "Picture frame unavailable";

            MountPrint(home.Frame, latest);
            var previous = home.Print;
            home.Print = latest;
            ReleaseUnused(previous);
            return "Your photograph is on the wall for this drive";
        }

        static void MountPrint(MeshRenderer frame, Texture2D paper)
        {
            if (!paper)
            {
                frame.SetPropertyBlock(null);
                frame.enabled = false;
                return;
            }

            // Fit the whole exposure, including its credit, inside the mount.
            float aspect = (float)paper.width / paper.height;
            float u = Mathf.Max(1, 1.5f / aspect), v = Mathf.Max(1, aspect / 1.5f);
            var props = new MaterialPropertyBlock();
            props.SetTexture(BaseMap, paper);
            props.SetVector(Mount, new Vector4(u, v, (1-u)*.5f, (1-v)*.5f));
            frame.SetPropertyBlock(props);
            frame.enabled = true;
        }

        void ReleaseUnused(Texture2D paper)
        {
            if (paper && paper != latest && paper != hill.Print && paper != city.Print && !desk.Holds(paper))
                Object.Destroy(paper);
        }

        public void Dispose()
        {
            Exit();
            ClearWindow();
            desk.Clear();
            if (sample) Object.Destroy(sample);
            if (hill.Print && hill.Print != latest) Object.Destroy(hill.Print);
            if (city.Print && city.Print != latest && city.Print != hill.Print) Object.Destroy(city.Print);
            if (latest) Object.Destroy(latest);
        }
    }
}
