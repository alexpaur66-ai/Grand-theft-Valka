using UnityEngine;
using Transfer = PragueDrive.TramVisit.Transfer;

namespace PragueDrive
{
    public sealed partial class PragueGame
    {
        readonly TramVisit visit = new TramVisit();
        PlatformDisplays platformDisplays;
        TramStopRequest stopRequest;
        TramCabinTrack cabinTrack, returnCabinTrack;
        StreetTram PassengerTram => vehicles?.PassengerTram;
        StreetTram PlatformTram => TramVisit.AtStop(walk) ? vehicles.Tram
            : TramVisit.AtStop(walk, returning: true) ? vehicles.ReturnTram : null;
        internal bool OnTram => PassengerTram != null;
        bool InTransit => OnTram || visit.Busy;
        internal float RideProgress => PassengerTram?.RideFraction ?? 0;
        internal bool AskedToStop => stopRequest.Requested;
        internal string PassengerView => visit.View;
        internal bool AtTerminus => PassengerTram?.StopType == TramStop.FarEnd;
        internal string TramDestination => Destination(PassengerTram);
        static string Destination(StreetTram tram) =>
            tram?.IsReturn == true ? TramVisit.ReturnDestination : TramVisit.Destination;

        Vector3 PassengerEye
        {
            get
            {
                var eye = visit.Eye;
                return PassengerTram.Saloon.TransformPoint(new Vector3(eye.X, eye.Y, eye.Z));
            }
        }

        void FollowPassenger()
        {
            var body = PassengerTram.Saloon;
            lens.transform.SetPositionAndRotation(PassengerEye, body.rotation * Quaternion.Euler(visit.Pitch, visit.Yaw, 0));
            lens.fieldOfView = visit.Eye.Y > 2 ? 59 : 57;
        }

        TramCabinInput PassengerSound
        {
            get
            {
                var tram = PassengerTram;
                if (tram == null) return default;
                var track = tram.IsReturn ? returnCabinTrack : cabinTrack;
                return new TramCabinInput(tram.Speed, tram.Station, track.Turn(tram.Station),
                    tram.Doors, stopRequest.Chimes, visit.Eye.Z);
            }
        }

        const string WaitForSpace = "Platform occupied    /    Try again when clear";
        const string ClearTheRails = "Move the car clear of the tram line first";
        const string StepBack = "Step back onto the platform";
        string TramHint
        {
            get
            {
                if (visit.Busy) return "";
                var tram = PassengerTram;
                if (tram != null)
                {
                    if (AtTerminus) return Notice == WaitForSpace ? WaitForSpace : tram.SafeAlighting
                        ? TramDestination + "     /     " + InteractKey + "    Step off the tram"
                        : TramDestination + "     /     Doors opening";
                    string view = PadReady ? "RB / C    Change seat" : "C    Change seat";
                    string photoKey = PhotoKey + "    Photo";
                    if (stopRequest.Requested || tram.StopType == TramStop.Andel)
                        return view + "      /      " + photoKey;
                    return InteractKey + "    Request stop      /      " + view + "      /      " + photoKey;
                }
                tram = PlatformTram;
                if (tram == null) return "For Anděl, use the platform across the street";
                if (Notice == ClearTheRails || Notice == StepBack) return Notice;
                string destination = Destination(tram);
                if (tram.SafeBoarding) return InteractKey + "    Board the tram to " + destination;
                if (tram.Waiting) return "Tram to " + destination + "    /    Wait for the doors";
                return InteractKey + "    Wait for the tram to " + destination;
            }
        }

        void TramInput(bool interact, bool changeView)
        {
            if (visit.Busy) return;
            var tram = PassengerTram;
            if (tram != null)
            {
                if (interact)
                {
                    if (AtTerminus && tram.SafeAlighting) visit.Begin(Transfer.Leave);
                    else if (tram.StopType == TramStop.None) stopRequest.Press(tram.Doors);
                }
                else if (changeView) visit.Begin(Transfer.View);
                return;
            }
            if (!interact) return;
            tram = PlatformTram;
            if (tram == null) return;
            var result = visit.Call(walk, tram, Car);
            if (result == TramWait.CarBlocks) Show(ClearTheRails);
            else if (result == TramWait.WalkerBlocks) Show(StepBack);
            else
            {
                CloseGt();
                walkingDrag = false;
                messageLeft = 0;
            }
        }

        void AdvanceTram(float dt)
        {
            var tram = PassengerTram ?? visit.Selected;
            if (tram == null) return;
            var action = visit.Advance(dt, walk, tram, Car);
            if (action == Transfer.None)
            {
                if (visit.Cover == 1 && OnTram && AtTerminus) Show(WaitForSpace);
                return;
            }

            walkingDrag = false;
            messageLeft = 0;
            if (action == Transfer.Board || action == Transfer.Leave)
            {
                CancelWalkBack();
                stopRequest.Clear();
                if (action == Transfer.Board && Pin.Name == (tram.IsReturn ? TramVisit.ReturnStop : TramVisit.Stop))
                    ClearDestination();
                if (action == Transfer.Leave) Show(tram.IsReturn
                    ? "Anděl     /     M then Home for the parked car"
                    : "Nádražní     /     Return tram across the street");
            }
        }

        void DrawTransfer()
        {
            var old = GUI.color;
            GUI.color = new Color(0, 0, 0, visit.Cover);
            GUI.DrawTexture(new Rect(0, 0, Screen.width, Screen.height), Texture2D.whiteTexture);
            GUI.color = old;
        }
    }

    sealed partial class DrivePanel
    {
        static readonly string[] TramKeys = {
            "MOUSE", "Drag to look around",
            "ARROWS", "Look left or right",
            "C", "Right, left or aisle view",
            "E", "Request a stop or step off",
            "U", "Photo through the window",
            "TAB    V", "Hide instruments or mute",
            "K    Y", "Lens or time of day",
            "F3", "Rain on or off",
            "X    R", "Recover or restart at Anděl",
            "1  –  6", "Drive from a different start",
            "P    M    ESC", "Open or close the map"
        };

        void TramCard(PragueGame game, float x, float y)
        {
            Box(x, y, 215, 73, Ink, 6);
            string leg = game.AtTerminus ? "ARRIVED" : game.AskedToStop ? "STOP REQUESTED" : "NEXT STOP";
            Text(x + 11, y + 5, 126, 20, leg, 14, game.AskedToStop ? Gold : Mint, compact);
            Text(x + 11, y + 22, 120, 31, game.TramDestination, 23, Cream, compact);
            Text(x + 119, y + 28, 85, 20, game.PassengerView, 14, Steel, compact, TextAnchor.MiddleRight);
            float run = 187 * game.RideProgress;
            Box(x + 14, y + 58, 187, 3, Slate);
            Box(x + 14, y + 58, run, 3, Mint);
            Box(x + 11 + run, y + 55, 7, 9, Gold, 2);
        }
    }
}
