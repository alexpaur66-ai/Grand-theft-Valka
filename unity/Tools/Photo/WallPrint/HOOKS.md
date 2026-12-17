# Wall print integration hooks

Paste-ready for the integrator; nothing is applied. Assumes main `fdf18c1` plus PR #213 (`agent/212-print-shop`, head `7316190`) with its HOOKS.md applied. If #213 changes, re-check the three names it relies on: `PrintShopDesk<Texture2D>.Use()`, `.Hung`, `.SampleHung`, and the shop `sample` texture (480 × 320).

## 1. Files

```sh
cp unity/Tools/Photo/WallPrint/Runtime/WallPrintRack.cs unity/Assets/PragueDrive/Flats/
# Only if the album path is wanted later:
# cp unity/Tools/Photo/WallPrint/Runtime/WallPrintFiles.cs unity/Assets/PragueDrive/Photo/
python3 unity/Tools/metadata.py
```

No pack, plan or shader changes: the slots are the existing `print` mounts.

## 2. FlatView.cs

```csharp
readonly WallPrintRack<Texture2D> rack;

// constructor, after desk
rack = new WallPrintRack<Texture2D>(ReleaseUnused);

// slot id for a home
string SlotOf(Home room) => room == hill ? "hill.sofa" : "city.hall";

// In the print-shop branch of Use(), after desk.Use() returns on a confirm:
if (desk.State == PrintShopDesk<Texture2D>.Mode.Browsing)
{
    if (desk.Hung) rack.Offer(desk.Hung, desk.Hung.width, desk.Hung.height, PrintOrigin.ShopPrint);
    else if (desk.SampleHung && sample) rack.Offer(sample, sample.width, sample.height, PrintOrigin.ShopSample);
}

// Prompt() at the frame in Hill or City, replacing the latest-photo line
if (visit.Near("print"))
    return rack.Choosing ? "" /* HUD keeps the Begin/Next line */
         : rack.Offered > 0 ? "E    Hang a print from the Anděl shop"
         : rack.Hung(SlotOf(home)) ? "E    Take the print down" : "Order a print at the Anděl shop";

// Use() at the frame, replacing FramePhoto()
if (visit.Near("print"))
{
    string id = SlotOf(home);
    string said = rack.Choosing ? rack.Confirm()
                : rack.Offered == 0 ? rack.TakeDown(id) : rack.Begin(id);
    ShowFrame(home, rack.Choosing ? rack.Candidate : rack.Hung(id), id);
    return said;
}

// T while choosing at a frame (same key the shop uses for Next)
if (rack.Choosing) { string said = rack.Next(); ShowFrame(home, rack.Candidate, SlotOf(home)); return said; }

// Step(dt): walking away from the frame cancels and restores the wall
if (rack.Choosing && home != null && !visit.Near("print"))
{ rack.Cancel(); ShowFrame(home, rack.Hung(SlotOf(home)), SlotOf(home)); }
// Exit(): same cancel before visit.Reset()

void ShowFrame(Home room, Texture2D print, string id)
{
    if (!room.Frame) return;
    room.Frame.enabled = print;          // disabled = the baked linocut shows
    if (!print) return;
    var fit = WallPrintRack<Texture2D>.Fit(WallPrintRack<Texture2D>.Slots[WallPrintRack<Texture2D>.SlotIndex(id)],
                                           print.width, print.height);
    var props = new MaterialPropertyBlock();
    props.SetTexture(BaseMap, print);
    props.SetVector(Mount, new Vector4(fit.TileU, fit.TileV, fit.OffsetU, fit.OffsetV));
    room.Frame.SetPropertyBlock(props);
}

// ReleaseUnused(paper): also keep anything the desk or rack still uses,
// and never destroy the shared sample until Dispose
if (paper && paper != latest && paper != sample && !desk.Holds(paper) && !rack.Holds(paper)
    && paper != hill.Print && paper != city.Print) Object.Destroy(paper);

// Dispose(): rack.Clear() before desk.Clear(); both route through ReleaseUnused.
```

`home.Print` can be dropped once the rack owns what hangs (`rack.Hung(id)`), or kept in sync for existing callers.

## 3. Player check (not run)

1. Take two photos, one landscape at 16:9 and, if the window allows, a near-square one. Print both at the shop.
2. In the garden flat press E at the frame, T through both prints and the linocut, E to hang. Hang the other in the Anděl hall frame.
3. Walk away mid-choice: the previous picture returns. Revisit both flats, check orientation, centring, mount paper either side and no stretching.
4. Leave the game: no files appear or disappear in `Screenshots`.
