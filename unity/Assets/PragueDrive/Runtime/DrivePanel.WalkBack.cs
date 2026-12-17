using UnityEngine;

namespace PragueDrive
{
    sealed partial class DrivePanel
    {
        bool PickParkedCar(PragueGame game, float x, float y)
        {
            if (!game.WalkBackAvailable ||
                !view.WorldToScreen(game.Car.X, game.Car.Z, out float px, out float py) ||
                px < 0 || px >= ViewW || py < 0 || py >= ViewH) return false;
            px = Mathf.Clamp(px, 11, ViewW - 11);
            py = Mathf.Clamp(py, 11, ViewH - 11);
            if (Mathf.Abs(x - px) > 11 || Mathf.Abs(y - py) > 11) return false;
            game.RequestWalkBack();
            return true;
        }

        static string WalkBackStatus(WalkBackGuide guide)
        {
            if (guide.Planning) return "Finding a walking route…";
            if (guide.WaitForSignal) return "Wait for the green walker.";
            if (guide.Blocked) return "Wait for space ahead.";
            if (guide.Distant)
                return guide.Far.Result switch
                {
                    DistrictRouteResult.Staged => "Follow the mint line.",
                    DistrictRouteResult.Partial => "Follow to the next stage.",
                    DistrictRouteResult.NoDoor => "Doors blocked. See green P.",
                    _ => "No route. See green P."
                };
            return guide.Route.Result switch
            {
                FootRouteResult.Found => "Follow the mint line.",
                _ => "No route. See green P."
            };
        }

        void WalkBackCard(WalkBackGuide guide, float x, float y)
        {
            if (Event.current.type != EventType.Repaint) return;
            Box(x, y, 215, 57, Ink, 6);
            Box(x, y + 6, 3, 45, guide.Waiting ? Gold : Mint, 1);
            Text(x + 12, y + 2, 191, 24, "WALK BACK TO CAR", 17, Mint, compact);
            Text(x + 12, y + 26, 191, 24, WalkBackStatus(guide), 15, Cream, compact);
            if (guide.Planning) Box(x + 12, y + 50, 190 * guide.Progress, 2, Mint);
        }

        void WalkBackDirectory(WalkBackGuide guide, float x, float y)
        {
            Text(x, y + 506, 322, 29, "WALK BACK TO CAR", 23, Cream, compact);
            Text(x, y + 539, 322, 27, WalkBackStatus(guide), 17, guide.Waiting ? Gold : Mint, compact);
            if (guide.Planning) Box(x, y + 574, 322 * guide.Progress, 3, Mint);
            else if (guide.Distant && guide.Far.Result == DistrictRouteResult.Partial)
                Text(x, y + 568, 322, 26, "The route extends as you walk.", 16, Steel);
            else if (guide.Count > 0)
                Text(x, y + 568, 322, 26, "Use a clear car door when you arrive.", 16, Steel);
        }

        static void WalkBackPath(PragueGame game, Rect area, float west, float north, float scale)
        {
            var route = game.ReturnWalk;
            if (route == null || route.Count < 2 || Event.current.type != EventType.Repaint) return;
            int first = Mathf.Max(1, route.Next);
            var original = GUI.matrix;
            try
            {
                for (int i = first; i < route.Count; ++i)
                {
                    var a = route[i - 1];
                    var b = route[i];
                    if (i == first)
                    {
                        var leg = b - a;
                        var delta = new System.Numerics.Vector2(game.PlayerX, game.PlayerZ) - a;
                        float progress = System.Numerics.Vector2.Dot(leg, delta) / Mathf.Max(.000001f, leg.LengthSquared());
                        a += leg * Mathf.Clamp01(progress);
                    }
                    float x = (a.X - west) * scale, y = (north - a.Y) * scale;
                    float u = (b.X - west) * scale, v = (north - b.Y) * scale;
                    if (!MapStroke.Clip(area.width, area.height, ref x, ref y, ref u, ref v)) continue;
                    float dx = u - x, dy = v - y;
                    var p = new Vector2(area.x + x, area.y + y);
                    GUI.matrix = original;
                    GUIUtility.RotateAroundPivot(Mathf.Atan2(dy, dx) * Mathf.Rad2Deg, p);
                    Box(p.x - .5f, p.y - 1.25f, Mathf.Sqrt(dx * dx + dy * dy) + 1, 2.5f, Mint);
                }
            }
            finally { GUI.matrix = original; }
        }
    }
}
