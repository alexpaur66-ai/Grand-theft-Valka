# Print shop integration hooks (tasks 248–250)

Paste-ready changes for the integrator. Nothing here is applied: the two flats, the shared pack, `Runtime/`, `Flats/FlatPlan.cs` and photo storage are unchanged by this PR. Line references are to main `9846207`.

## 1. Files

```sh
python3 -B unity/Tools/Flats/PrintShop/build_shop.py --bake --out unity/Assets/PragueDrive/Resources/Flats
cp unity/Tools/Flats/PrintShop/Runtime/PrintShopDesk.cs unity/Assets/PragueDrive/Flats/
python3 unity/Tools/metadata.py   # adds .meta for PrintShop.bytes, PrintShopPlan.csv, PrintShopDesk.cs
```

`--bake` needs Blender 4.3.2 for the light bake, like `Flats/build.py`. It writes only `PrintShop.bytes` (static room + hidden `print` mount) and `PrintShopPlan.csv`.

## 2. FlatPlan.cs (geometry and walking)

```csharp
// constructor guard
if (key != "Hill" && key != "City" && key != "PrintShop") throw new ArgumentException(nameof(key));
// names
internal string Name => Key == "Hill" ? "Na Konvářce" : "Anděl";
internal string Title => Key == "Hill" ? "The garden flat"
    : Key == "PrintShop" ? "The print shop" : "The photographer’s flat";
```

`FlatVisit`: add `internal readonly FlatPlan Shop;`, construct it with `new FlatPlan("PrintShop", shop)` and add `if (Shop.AtDoor(walker.X, walker.GroundY, walker.Z)) return Shop;` to `AtDoor`. `CanLeave` already uses the generic 1.19 m exit reach for anything but Hill.

## 3. FlatView.cs (state, prompts, outside view)

```csharp
readonly Home shop = new Home();
readonly PrintShopDesk<Texture2D> desk;
Texture2D sample;   // PrintShopSample, built once on first use

// constructor
visit = new FlatVisit(Plan("Hill"), Plan("City"), Plan("PrintShop"));
desk = new PrintShopDesk<Texture2D>(ReleaseUnused);

// Prompt(), inside, before the existing print/lamp/music lines
if (Inside == visit.Shop)
    return desk.Prompt(visit.Near("counter"), visit.Near("lamp"));
// Prompt(), outside: the door line
: place == visit.Shop ? "E    Enter the print shop"

// Use(), inside, before the existing print/lamp/music lines
if (Inside == visit.Shop)
{
    if (desk.State == PrintShopDesk<Texture2D>.Mode.Choosing || visit.Near("counter"))
    { string said = desk.Use(); ShowShopPrint(); return said; }
    if (visit.Near("lamp")) { string said = desk.ToggleLight(); Inside.Lamp = desk.LightTable; return said; }
    return "Walk close to the counter, light table or the door";
}
// Use(), outside: var room = place == visit.Hill ? hill : place == visit.Shop ? shop : city;

// Step(dt), first line: a walk-away ends the choice and restores the wall
if (Inside == visit.Shop && desk.State == PrintShopDesk<Texture2D>.Mode.Choosing)
{ desk.Step(visit.Near("counter")); ShowShopPrint(); }

// Exit(), before visit.Reset(): leaving cancels, the hung print stays for the drive
if (Inside == visit.Shop) { desk.Cancel(); ShowShopPrint(); }

// KeepPhoto(), after latest = paper:
desk.Keep(latest);

// T while choosing: in PragueGame line 831 call flats.ShopNext() first
internal bool ShopNext(out string said)
{
    said = Inside == visit.Shop ? desk.Next() : "";
    if (said.Length > 0) ShowShopPrint();
    return said.Length > 0;
}

void ShowShopPrint()
{
    if (!shop.Frame) return;
    Texture2D paper = desk.ShowingSample ? Sample() : desk.Showing;
    if (!paper) { shop.Frame.enabled = false; return; }
    float aspect = (float)paper.width / paper.height;
    float u = Mathf.Max(1, 1.5f / aspect), v = Mathf.Max(1, aspect / 1.5f);
    var props = new MaterialPropertyBlock();
    props.SetTexture(BaseMap, paper);
    props.SetVector(Mount, new Vector4(u, v, (1-u)*.5f, (1-v)*.5f));
    shop.Frame.SetPropertyBlock(props);
    shop.Frame.enabled = true;
}

Texture2D Sample()
{
    if (sample) return sample;
    sample = new Texture2D(PrintShopSample.Width, PrintShopSample.Height, TextureFormat.RGBA32, true, false)
        { name = "Print shop sample", wrapMode = TextureWrapMode.Clamp };
    sample.LoadRawTextureData(PrintShopSample.Pixels());
    sample.Apply(true, true);
    return sample;
}
```

`ReleaseUnused(paper)` must also keep `desk.Holds(paper)`: add `&& !desk.Holds(paper)` to its condition. `Dispose()` adds `desk.Clear();` before destroying `latest`, and `if (sample) Object.Destroy(sample);`.

The outside view needs no new code: `Sync()` already cuts the street wall plane from `Inside.Door` and `Inside.Outward`, and the shop's front wall sits on the same local frame as the flats. The shop windows and the 1.13 m door are cut at local x = ±0.565 (door, head 2.3 m) and x = ±(0.825…2.075) (windows, sill 0.45 m, head 2.55 m).

`Surface`: the shop floor is terrazzo, so `Inside == visit.Shop ? WalkFloor.Parquet` is the closest existing value; a tile footstep needs a new `WalkFloor` (not added here).

## 4. Still needed in runtime

- `RegisterMap`: add a shop approach, e.g. `visit.Shop.At(0, -.64f)`, if the map should list it (needs a third `SetFlatApproaches` argument).
- The exterior shopfront, display cases and routing are the integrator's.
- No save format change: the hung print and recent list live for one drive, like the flats' framed photo.
