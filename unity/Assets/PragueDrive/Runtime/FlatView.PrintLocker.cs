using UnityEngine;
using Object = UnityEngine.Object;

namespace PragueDrive
{
    internal sealed partial class FlatView
    {
        const string LockerName = "Ženské domovy · Print locker";
        static readonly int LockerTint = Shader.PropertyToID("_BaseColor");
        readonly PrintLocker<Texture2D> locker;
        readonly MaterialPropertyBlock lockerBlock = new();
        GameObject lockerRoot;
        Transform lockerCover, lockerSheet;
        MeshRenderer lockerPaper, lockerPhoto, lockerStatus;
        Texture2D lockerShown;
        AudioSource lockerClick;
        AudioClip lockerClip;
        bool lockerPaused;
        float lockerOpening = -1;
        int lockerLight = -1;

        static bool LockerReach(WalkModel street) => street != null && street.Active &&
            PrintLocker<Texture2D>.InReach(street.X, street.Z, street.Yaw);

        internal string LockerPrompt(WalkModel street, bool pad) =>
            locker.Prompt(LockerReach(street), latest, latest && latest != locker.Waiting, pad);

        internal bool TryUseLocker(WalkModel street, bool replace, out string message)
        {
            message = "";
            if (!LockerReach(street)) return false;
            var old = locker.Waiting;
            message = locker.Use(true, replace, latest, latest ? latest.width : 0, latest ? latest.height : 0, OfferLockerPrint);
            ShowLocker();
            if (old != locker.Waiting && lockerClick && !lockerPaused && lockerClick.volume > 0)
                lockerClick.PlayOneShot(lockerClip);
            return true;
        }

        bool OfferLockerPrint(Texture2D paper, int width, int height) =>
            rack.Offer(paper, width, height, PrintOrigin.ShopPrint);

        internal void StepLocker(WalkModel street, float seconds)
        {
            locker.Step(LockerReach(street), seconds);
            ShowLocker();
        }

        void LoadLocker()
        {
            lockerRoot = art.Load("Flats/PrintLocker", parent, (part, renderer) =>
            {
                if (part == "cover") lockerCover = renderer.transform.parent;
                else if (part == "paper")
                {
                    lockerPaper = renderer;
                    lockerSheet = renderer.transform.parent;
                }
                else if (part == "image") lockerPhoto = renderer;
                else if (part == "status") lockerStatus = renderer;
            });
            lockerRoot.transform.localPosition = new Vector3(PrintLockerSite.PanelX, PrintLockerSite.BaseY, PrintLockerSite.PanelZ);
            lockerRoot.transform.localRotation = Quaternion.Euler(0, PrintLockerSite.Yaw, 0);

            var source = new GameObject("Print locker relay");
            source.transform.SetParent(lockerRoot.transform, false);
            source.transform.localPosition = new Vector3(0, .905f, 0);
            lockerClick = source.AddComponent<AudioSource>();
            lockerClick.playOnAwake = false;
            lockerClick.volume = 0;
            lockerClick.spatialBlend = 1;
            lockerClick.rolloffMode = AudioRolloffMode.Linear;
            lockerClick.minDistance = .55f;
            lockerClick.maxDistance = 7f;
            int rate = AudioSettings.outputSampleRate;
            if (rate < 8000 || rate > 384000) rate = 48000;
            var data = new float[PrintLocker<Texture2D>.ClickLength(rate)];
            PrintLocker<Texture2D>.RenderClick(data, rate);
            lockerClip = AudioClip.Create("Print locker click", data.Length, 1, rate, false);
            lockerClip.SetData(data, 0);
            ShowLocker();
        }

        internal void MixLocker(float volume, MixLevels levels, bool paused, bool outside)
        {
            if (!lockerClick) return;
            lockerClick.volume = outside && volume > 0 ? volume * Mathf.Sqrt(volume)
                * levels.Gain(MixBus.Master) * levels.Gain(MixBus.Ambience) : 0;
            if (!outside)
            {
                if (lockerPaused || lockerClick.isPlaying) lockerClick.Stop();
                lockerPaused = false;
            }
            else if (paused != lockerPaused)
            {
                if (paused) lockerClick.Pause();
                else lockerClick.UnPause();
                lockerPaused = paused;
            }
        }

        void ShowLocker()
        {
            var photo = locker.Waiting;
            if (lockerOpening != locker.Open || lockerShown != photo)
            {
                lockerOpening = locker.Open;
                if (lockerCover) lockerCover.localPosition = new Vector3(0, locker.CoverOffset, 0);
                float y = PrintLocker<Texture2D>.PaperStartY + PrintLocker<Texture2D>.PaperTravel * locker.PaperFraction;
                var at = new Vector3(0, y, 0);
                if (lockerSheet) lockerSheet.localPosition = at;
                bool visible = photo && locker.PaperFraction > 0;
                if (lockerPaper) lockerPaper.enabled = visible;
                if (lockerPhoto)
                {
                    var image = lockerPhoto.transform.parent;
                    image.localPosition = at;
                    lockerPhoto.enabled = visible;
                    if (lockerShown != photo)
                    {
                        if (photo)
                        {
                            float face = PrintLocker<Texture2D>.PhotoWidth / PrintLocker<Texture2D>.PhotoHeight;
                            float aspect = (float)photo.width / photo.height;
                            image.localScale = new Vector3(Mathf.Min(1, aspect / face), Mathf.Min(1, face / aspect), 1);
                            lockerBlock.Clear();
                            lockerBlock.SetTexture(BaseMap, photo);
                            lockerPhoto.SetPropertyBlock(lockerBlock);
                        }
                        else lockerPhoto.SetPropertyBlock(null);
                    }
                }
                lockerShown = photo;
            }
            int light = locker.Ready ? 2 : locker.Choosing || photo ? 1 : 0;
            if (lockerStatus && lockerLight != light)
            {
                lockerLight = light;
                lockerBlock.Clear();
                var color = light == 2 ? new Vector4(.64f, 1f, .52f, 1)
                    : light == 1 ? new Vector4(1f, .57f, .22f, 1) : new Vector4(.34f, .44f, .37f, 1);
                lockerBlock.SetVector(LockerTint, color);
                lockerStatus.SetPropertyBlock(lockerBlock);
            }
        }

        void DisposeLocker()
        {
            if (lockerClick) lockerClick.Stop();
            if (lockerRoot) Object.Destroy(lockerRoot);
            if (lockerClip) Object.Destroy(lockerClip);
            locker.Clear();
        }
    }
}
