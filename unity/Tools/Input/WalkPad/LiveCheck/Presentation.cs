using System;
using System.Runtime.CompilerServices;
using PragueDrive.LookBack;
using UnityEngine;

namespace PragueDrive
{
    // The replay partial owns capture, seeking and view dispatch. These
    // adapters expose the last command issued to each headless renderer.
    static class ReplayTramViews
    {
        sealed class Frame { internal StreetTramPose Pose; }
        static readonly ConditionalWeakTable<StreetTram, Frame> frames = new();

        internal static void PlaceReplay(this StreetTram tram, in StreetTramPose pose) =>
            frames.GetOrCreateValue(tram).Pose = pose;
        internal static void PlaceLive(this StreetTram tram) => frames.Remove(tram);
        internal static void SetReplayHidden(this StreetVehicles vehicles, bool hidden)
        {
            frames.Remove(vehicles.Tram);
            if (vehicles.ReturnTram != null) frames.Remove(vehicles.ReturnTram);
        }

        internal static StreetTramPose ReplayPose(this StreetTram tram) =>
            frames.TryGetValue(tram, out var frame) ? frame.Pose : default;
    }

    sealed class ReplayLens
    {
        internal Vector3 position;
        internal Quaternion rotation;
        internal void SetPositionAndRotation(Vector3 at, Quaternion angle) => (position, rotation) = (at, angle);
    }

    sealed class PragueAtmosphere
    {
        internal enum Look { Afternoon, Overcast, BlueHour, Night }
        internal Look Current { get; private set; }
        internal void Apply(Look look) => Current = look;
        internal void UpdateLights(Vector3 eye, in RidePose pose, bool headlights) {}
        internal float Coverage(float rain) => rain;
    }

    sealed class ReplaySky
    {
        public static implicit operator bool(ReplaySky sky) => sky != null;
        internal void SetFloat(int id, float value) {}
    }

    sealed class ReplayShelterLight { internal void Update(Vector3 eye) {} }
    sealed class ReplayShower
    {
        internal void Sync(object camera, DriveModel car, in RidePose pose, float clock, float rain, float replaySpeed) {}
    }

    // Map search dispatch runs without the atlas renderer.
    sealed partial class DrivePanel
    {
        bool exploring, searching;
        int selected, page;
        string query = "";
        const int Rows = 6;
        internal bool Mixing;
        internal bool Exploring => exploring;
        internal bool SearchActive => searching;
        internal void CloseExplorer() => exploring = searching = Mixing = false;
        void OpenExplorer(PragueGame game) => exploring = true;
        void Select(PragueGame game, int index) => searching = false;
        void Find(PragueGame game, string value) => query = value;
        internal bool MixKeys(PragueGame game) => false;
        internal void OpenMix(bool quick) => Mixing = true;
    }

    sealed class DistrictDirectory
    {
        internal System.Collections.Generic.IReadOnlyList<int> Results => Array.Empty<int>();
        internal void RetargetFlat(DrivePin pin, bool foot) {}
        internal void RetargetWalkStop(DrivePin pin) {}
    }

    // Composition records the real Tick commands while the fixture uses the
    // same desktop-only exposure guard as the editor.
    sealed partial class PhotoMode
    {
        bool active, hidden, dragging, onFoot, blocked, padControls;
        Vector3 mouse;
        PhotoWalk.Stop mark;
        System.Numerics.Vector3 Eye => default;
        readonly Lens lens = new();
        sealed class Lens { internal float aspect => 16f / 9; }
        float yaw, pitch, focal, roll;
        int pending = -1;
        internal string Notice;
        internal PhotoControls Controls;

        internal void Begin(RidePose pose, bool onFoot, PhotoWalk.Stop mark, bool riding)
        {
            this.mark = mark;
            this.onFoot = onFoot;
            active = true;
        }

        internal void End() => active = false;
        void Compose(in PhotoControls controls) => Controls = controls;
        readonly Host host = new();
        sealed class Host { internal void StartCoroutine(object routine) => throw new InvalidOperationException("Unexpected exposure"); }
        object Expose(int frame, DateTime utc) => throw new InvalidOperationException("Unexpected exposure");
        void Show(string text) => Notice = text;
    }
}
