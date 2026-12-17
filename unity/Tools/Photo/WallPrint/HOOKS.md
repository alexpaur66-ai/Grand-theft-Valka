# Wall print integration

The production rack lives in `Assets/PragueDrive/Flats/WallPrintRack.cs`. The two flat frames use their existing `print` parts and baked linocuts, with the same material properties as the Fotografie wall. [Baked slot measurements](slots.json)

- `FlatView.PrintShop.UseShop` offers the existing reduced texture when the player confirms a counter order. Previewing a photo and inspecting the shop wall leave the home offers alone.
- `FlatView.WallPrint` routes the rack selection to the current home frame. The committed picture belongs to the rack, including the direct latest-photo action. The frame renderer is enabled for a photograph and disabled for the baked linocut.
- `PragueGame.Update` passes either Shift key on E, routes T to the active home chooser and handles Esc before opening the map. `FlatView.Step` cancels the preview after the player walks out of range. Leaving the room, opening the map or taking a photo restores the committed frame.
- `FlatView.ReleaseUnused` destroys a texture after the desk, rack, latest exposure and sample have all released it. On disposal the rack releases its handles first, the desk follows, and FlatView releases the latest exposure and sample.
- The rack can keep four offers and two hung photos. Across both systems the supported photo sizes guarantee at most ten reduced photo textures and one shared sample. The shop's committed photo is already among the offers, and the latest exposure is already among the desk's recent photos. A 960 × 720 RGBA32 mip chain costs about 3.69 MB before driver overhead.

The rack shares textures created through the normal in-game shutter and original shop sample. Its source and the production check have no album interface. The prototype files in this tool directory are outside the game's assets.

## Desktop player check

1. Order the sample with E twice at the Fotografie counter. Take two photos, return to the counter and order each one. Inspect the most recent print on the shop wall.
2. Go to the garden flat, approach the sofa frame and try Shift+E, T, then E. Do the same in the Anděl hall and choose a different print.
3. In each room preview another choice, first cancel with Esc and then cancel by walking away. Verify the previously hung texture returns. T should control the stereo again. Choose the original linocut in one flat and verify that the other keeps its print.
4. Use E at a home frame with the chooser closed. Revisit both flats and verify that the latest shot remains on the frame where you hung it, with the whole image centred.

The automated checks cover the rack, desk, frame fit, pack measurements and compilation with Unity's Windows and Editor references. The desktop check verifies the live input and rendering path.
