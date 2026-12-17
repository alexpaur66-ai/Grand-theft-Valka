using UnityEngine;

namespace PragueDrive
{
    // Full-screen reading view of the Anděl desk contact sheet, in the same
    // style as PrintInspection. Draws only; FlatView owns the state.
    sealed partial class DrivePanel
    {
        static readonly Color DeskPaper = new Color(.925f, .902f, .839f, 1);
        static readonly Color DeskSlot = new Color(.16f, .15f, .14f, 1);

        void ContactSheet(CityContactSheet<Texture2D> sheet, Texture2D proof, bool pad)
        {
            if (Event.current.type != EventType.Repaint) return;
            float aspect = CityDeskLayout.SheetWidth / CityDeskLayout.SheetDepth;
            float h = height * .74f, w = h * aspect;
            if (w > width * .8f) { w = width * .8f; h = w / aspect; }
            var page = new Rect((width - w) * .5f, (height - h - 24) * .5f, w, h);
            Box(0, 0, width, height, Dim);
            Box(page.x - 15, page.y - 15, w + 30, h + 66, Ink, 6);
            if (sheet.Proof && proof) GUI.DrawTexture(page, proof, ScaleMode.StretchToFill, false);
            else
            {
                Box(page.x, page.y, w, h, DeskPaper);
                for (int i = 0; i < CityContactSheet<Texture2D>.Capacity; i++)
                {
                    var s = CityDeskLayout.Slots[i];
                    float u = .5f - (s.X - CityDeskLayout.SheetX) / CityDeskLayout.SheetWidth;
                    float v = .5f + (s.Z - CityDeskLayout.SheetZ) / CityDeskLayout.SheetDepth;
                    float sw = CityDeskLayout.Slot / CityDeskLayout.SheetWidth * w;
                    float sh = CityDeskLayout.Slot / CityDeskLayout.SheetDepth * h;
                    Box(page.x + u * w - sw * .5f - 3, page.y + v * h - sh * .5f - 3, sw + 6, sh + 6, DeskSlot);
                    if (sheet[i] is Texture2D print && print)
                    {
                        var r = sheet.Rect01(i);
                        GUI.DrawTexture(new Rect(page.x + r.X * w, page.y + r.Y * h, r.W * w, r.H * h),
                                        print, ScaleMode.StretchToFill, false);
                    }
                }
            }
            Text(page.x, page.yMax + 8, w, 30, CityContactSheet<Texture2D>.Prompt(true, pad), 18, Cream, regular,
                 TextAnchor.MiddleCenter);
        }
    }
}
