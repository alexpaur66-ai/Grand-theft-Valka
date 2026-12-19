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
        static readonly int BedLamp = Shader.PropertyToID("_PragueRoomLamp");
        static readonly int BedZone = Shader.PropertyToID("_PragueRoomLampZone");

        readonly MeshLibrary art;
        readonly Transform parent;
        readonly Camera lens;
        readonly float streetNear;
        readonly FlatVisit visit;
        readonly CityLamp bedside;
        readonly GardenVent vent = new GardenVent();
        internal float RoomEnclosure => vent.Enclosure(Inside);
        readonly Home hill = new Home(), city = new Home();
        Home home;
        Texture2D latest;
        AudioLowPassFilter wall;
        float spin, angle;

        sealed class Home
        {
            public GameObject Root;
            public MeshRenderer Frame;
        }

        internal CarRadio Stereo { get; private set; }
        internal FlatPlan Inside => visit.Inside;
        internal WalkModel Person => Inside?.Walker;
        internal bool ChoosingPrint => ChoosingWallPrint || ChoosingShopPrint;
        internal WalkFloor Surface => Inside == null ? WalkFloor.Street :
            Inside.OnRug(Person.X, Person.Z) ? WalkFloor.Rug :
            Inside == visit.Hill ? WalkFloor.Oak : InShop ? WalkFloor.Terrazzo : WalkFloor.Parquet;

        internal FlatView(MeshLibrary art, Camera lens, Transform parent)
        {
            this.art = art;
            this.parent = parent;
            this.lens = lens;
            streetNear = lens.nearClipPlane;
            visit = new FlatVisit(Plan("Hill"), Plan("City"), Plan(FlatPlan.PrintShop), Plan(FlatPlan.Cafe));
            SetUpCafe();
            bedside = new CityLamp(visit.City);
            desk = new PrintShopDesk<Texture2D>(ReleaseUnused, ShowShopPrint);
            rack = new WallPrintRack<Texture2D>(ReleaseUnused);
            locker = new PrintLocker<Texture2D>(ReleaseUnused, t => t);
            LoadLocker();
            ClearWindow();
        }

        internal void RegisterMap(DistrictDirectory places)
        {
            places.SetFlatApproaches(visit.Hill.At(0, -.68f), visit.City.At(0, -.65f));
            places.SetPrintShopApproach(visit.Shop.At(0, -.644f));
            places.SetCafeApproach(visit.Cafe.At(0, -.644f));
            places.AddWalkStop(LockerName, "Locker", new System.Numerics.Vector2(PrintLockerSite.UseX, PrintLockerSite.UseZ), "Fototisk");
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

        internal string Prompt(WalkModel street, bool pad = false)
        {
            if (Inside == null)
            {
                var place = visit.AtDoor(street);
                return place == null ? "" : place == visit.Shop ? "E    Enter Fotografie"
                    : place == visit.Cafe ? "E    Enter the café"
                    : place == visit.Hill ? "E    Enter the garden flat" : "E    Go upstairs to the photographer’s flat";
            }
            if (ChoosingWallPrint) return pad ? rack.PadChoicePrompt : rack.ChoicePrompt;
            if (visit.CanLeave) return "E    Return to the street";
            if (InShop) return ShopPrompt();
            if (InCafe) return CafePrompt();
            if (vent.Owns(Inside)) return vent.Prompt;
            if (kettle.Owns(Inside)) return kettle.Prompt;
            if (bedside.Owns(Inside)) return bedside.Prompt;
            if (AtDesk) return DeskPrompt(pad);
            if (visit.Near("print")) return WallPrintPrompt(pad);
            if (visit.Near("lamp"))
                return Inside.Lamp ? "E    Switch off the reading lamp" : "E    Switch on the reading lamp";
            if (visit.Near("music")) return Stereo && Stereo.Powered ? "E    Stop the music"
                : Inside == visit.Hill ? "E    Play a record" : "E    Turn on the radio";
            return "";
        }

        internal string Use(WalkModel street, DriveModel car, DriveSound sound, bool chooseShopPrint)
        {
            if (Inside != null)
            {
                if (visit.CanLeave)
                {
                    string away = InCafe ? LeaveCafe() : "";
                    Exit();
                    return (away.Length > 0 ? away : "Back outside") + "    /    F at the car to get in";
                }
                if (InShop) return UseShop();
                if (InCafe) return UseCafe();
                if (vent.Owns(Inside)) return vent.Toggle();
                if (kettle.Owns(Inside)) return kettle.Toggle();
                if (bedside.Owns(Inside)) return bedside.Toggle();
                if (AtDesk) return ToggleDesk();
                if (visit.Near("print")) return UseHomeFrame(chooseShopPrint);
                if (visit.Near("lamp"))
                {
                    Inside.Lamp = !Inside.Lamp;
                    return Inside.Lamp ? "Reading lamp on" : "Reading lamp off";
                }
                if (visit.Near("music")) return Music(false);
                return Inside == visit.Hill ? "Try the window cord, kettle, reading lamp, record player or picture frame"
                    : "Walk close to a lamp, picture frame or the door";
            }

            var place = visit.AtDoor(street);
            if (place == null) return "";
            var room = place == visit.Shop ? shop : place == visit.Cafe ? cafeRoom : place == visit.Hill ? hill : city;
            if (!room.Root)
            {
                bool counter = place == visit.Cafe;
                room.Root = art.Load("Flats/" + place.Key, parent, (part, renderer) =>
                {
                    if (counter) KeepCafePart(part, renderer);
                    if (part != "print") return;
                    room.Frame = renderer;
                    renderer.enabled = false;
                });
                if (place == visit.City) art.Load("Flats/CityLamp", room.Root.transform, (part, renderer) => { });
                if (place == visit.Hill)
                {
                    LoadKettle(room.Root);
                    LoadVent(room.Root);
                }
                room.Root.SetActive(false);
            }
            if (!visit.Enter(street, car)) return "";
            home = room;
            home.Root.SetActive(true);
            if (InShop) ShowShopPrint();
            if (InCafe) ShowCafe();
            lens.nearClipPlane = .045f;
            if (!wall) wall = sound.gameObject.AddComponent<AudioLowPassFilter>();
            wall.cutoffFrequency = vent.WallCutoff(Inside);
            wall.lowpassResonanceQ = 1;
            wall.enabled = true;
            return place.Title + "    /    L lights    ·    E interact";
        }

        internal string UseControllerPrint()
        {
            if (Inside == null || visit.CanLeave) return "";
            if (InShop) return ShopTarget() == Counter && !inspecting ? UseShop() : "";
            return visit.Near("print") ? UseHomeFrame(true) : "";
        }

        internal string ChangeCeiling()
        {
            Inside.Ceiling = !Inside.Ceiling;
            return Inside.Ceiling ? "Ceiling lights on" : "Ceiling lights off";
        }

        internal string Music(bool next)
        {
            if (InShop) return "E    Use the counter to choose a print";
            if (InCafe) return "";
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
            StepDesk();
            if (InShop) UpdateShop();
            else if (InCafe) UpdateCafe(dt);
            else if (ChoosingWallPrint && rack.Step(visit.Near("print"))) RefreshHomeFrame();
            if (Inside != visit.Hill) return;
            var cue = vent.Step(dt);
            if (wall) wall.cutoffFrequency = vent.WallCutoff(Inside);
            ShowVent(cue);
            ShowKettle(kettle.Step(dt));
            float target = Stereo && Stereo.TrackNumber > 0 ? 1 : 0;
            spin = Mathf.MoveTowards(spin, target, dt * 2.4f);
            // 33 1/3 RPM. Pause and photo mode freeze the disc in place.
            angle = Mathf.Repeat(angle + spin * dt * Mathf.PI / .9f, 2 * Mathf.PI);
        }

        internal void Sync()
        {
            var p = Inside;
            if (p == null) return;
            var lamp = bedside.Light(p);
            var zone = bedside.ZonePlane;
            Shader.SetGlobalVector(BedLamp, new Vector4(lamp.X, lamp.Y, lamp.Z, lamp.W));
            Shader.SetGlobalVector(BedZone, new Vector4(zone.X, zone.Y, zone.Z, zone.W));
            float offset = -System.Numerics.Vector2.Dot(p.Door, p.Outward) - .055f;
            Shader.SetGlobalVector(Front, new Vector4(p.Outward.X, p.Outward.Y, offset, 1));
            Shader.SetGlobalVector(Lights, new Vector4(p.Ceiling ? 1 : 0, p.Lamp ? 1 : 0,
                                                       Stereo && Stereo.Powered ? 1 : 0, angle));
        }

        internal static void ClearWindow()
        {
            Shader.SetGlobalVector(Front, Vector4.zero);
            Shader.SetGlobalVector(Lights, Vector4.zero);
            Shader.SetGlobalVector(BedLamp, Vector4.zero);
            Shader.SetGlobalVector(BedZone, Vector4.zero);
        }

        internal void Exit()
        {
            if (Inside == null) return;
            if (InShop) LeaveShop();
            else if (InCafe) LeaveCafe();
            else CancelWallPrintChoice();
            sheet.Close();
            ClearWindow();
            if (Inside == visit.Hill)
            {
                vent.Settle();
                ShowVent(GardenVent.Cue.None);
                if (latch) latch.Stop();
                StopKettle();
                latchPaused = false;
            }
            if (Stereo && Stereo.Powered) Stereo.Toggle();
            spin = 0;
            if (wall) wall.enabled = false;
            if (lens) lens.nearClipPlane = streetNear;
            if (home.Root) home.Root.SetActive(false);
            home = null;
            visit.Reset();
        }

        internal bool CancelPrintChoice() => CancelShopChoice() || CancelWallPrintChoice() || locker.Cancel() ||
            InCafe && cafe.Cancel();

        internal bool ClosePrintInteraction()
        {
            bool inspected = CloseShopInspection() | sheet.Close();
            return CancelPrintChoice() || inspected;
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

        static void MountPrint(MeshRenderer frame, Texture2D paper)
        {
            if (!paper)
            {
                frame.SetPropertyBlock(null);
                frame.enabled = false;
                return;
            }

            // Fit the whole exposure, including its credit, inside the mount.
            var (u, v) = WallPrintFit.Tile(1.5f, paper.width, paper.height);
            var props = new MaterialPropertyBlock();
            props.SetTexture(BaseMap, paper);
            props.SetVector(Mount, new Vector4(u, v, (1-u)*.5f, (1-v)*.5f));
            frame.SetPropertyBlock(props);
            frame.enabled = true;
        }

        void ReleaseUnused(Texture2D paper)
        {
            if (paper && paper != latest && paper != sample && !desk.Holds(paper) && !rack.Holds(paper) && !locker.Holds(paper))
                Object.Destroy(paper);
        }

        public void Dispose()
        {
            Exit();
            ClearWindow();
            DisposeVent();
            DisposeKettle();
            sheet.Clear();
            rack.Clear();
            DisposeLocker();
            desk.Clear();
            if (sample) Object.Destroy(sample);
            if (latest) Object.Destroy(latest);
        }
    }
}
