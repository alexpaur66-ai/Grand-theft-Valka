# Shop metal: brushed aluminium and painted steel (tasks 320–322)

## In the game

Zlatý Anděl uses two solid finishes for its shop fittings. The aluminium profiles cover mullions, transoms, sliding door frames, and matching service and entrance rails. The painted steel covers the dark kick plates below the glazing. The mesh uses the existing solid shader, vertex colours and white base texture. The bronze, glazing, signs, soffit lights and interior materials retain their original batches. [Anděl mesh generator](../../Architecture/andel.mjs)

| Finish | Metallic | Smoothness | Vertex colour |
| --- | --- | --- | --- |
| Satin aluminium | 0.82 | 0.655 | `e2e6e4` |
| Painted steel | 0 | 0.595 | `2b3134` |

The aluminium values are visual estimates chosen using the game's city reflection atlas. For the close afternoon view, the 95th-percentile rise in display luminance among changed pixels fell from 74 levels with the study's flat aluminium to 52 with the satin finish. The 25.9 m driver view keeps broad reflections, and Moonlight keeps the shop displays and PEKÁRNA lettering distinct. The six matched Vulkan pairs covered afternoon, blue hour and moonlight. Changed pixels stayed below clipping when the original pixels were below clipping. [Matched walking and driver views](andel-metal.jpg)

The rebake adds two static batches and about 2.5 kB to `Andel.bytes`. It keeps all 46,826 triangles and both existing texture atlases. The aluminium uses the shader's existing isotropic roughness and reflection filtering. [Baked-material checks](../../Architecture/test_andel_bays.py)

## Original material study

The earlier Anděl shopfront mullions, transoms, door frames and kick plates shared the untextured `Bronze and steel` material at smoothness 0.56 and metalness 0.24, with vertex colours `a7acaa` for aluminium and `2b3134` for the kick plates. The Radlická shell in PR #224 uses a 60 mm mullion on a 1.5 m module in `8e9497` (`RadlickaCorner/corner.py` `SPEC`). The study built two original tiles for brushed aluminium and painted steel and compared them with a texture-free finish in numpy.

**Result in one line.** A parameters-only change (no texture, 0 bytes) gets most of the way: brushed aluminium as metallic 1, smoothness 0.785, vertex colour `f5f6f6`; painted steel as metallic 0, smoothness 0.595, colour unchanged. The tiles add the horizontal highlight streaks that a flat surface cannot show, and they are stable at distance only with mips and a narrow, anisotropy-aware roughness widening. Isotropic Toksvig makes them 50 % too bright.

```sh
python3 -I unity/Tools/MaterialStudy/ShopMetal/shopmetal.py            # rewrite results.json (about 20 s)
python3 -I unity/Tools/MaterialStudy/ShopMetal/shopmetal.py --check    # exit 1 if results.json is stale
python3 -I unity/Tools/MaterialStudy/ShopMetal/shopmetal.py --export /tmp/shopmetal   # two RGBA PNGs, outside git
python3 -I -B -m unittest discover -s unity/Tools/MaterialStudy/ShopMetal -p 'test_*.py'
```

Needs numpy (and Pillow only for `--export`). No network, no Unity, nothing installed. It writes only `results.json`.

## 320 · Sources

Read on 2026-12-17 at the pinned commit (`git clone --depth 1 --filter=blob:none --no-checkout`, then `git show <file>`). Nothing was built, installed or run. The full table, with dependencies and security notes kept separate from licences, is [`repos.csv`](repos.csv).

| Repository | Pinned commit | Code licence | Data / material licence | Decision |
| --- | --- | --- | --- | --- |
| [AntonPalmqvist/physically-based-api](https://github.com/AntonPalmqvist/physically-based-api/tree/bed520ab9800de4fc9800304f6557f85ce788e69) | `bed520a` 2026-11-09 | CC0-1.0 | CC0-1.0, each entry cites its references | **use the values**, credited |
| [GPUOpen-Tools/compressonator](https://github.com/GPUOpen-Tools/compressonator/tree/095a143ad8cfbf9ed5afa4ea63c735bfd0fd04dd) | `095a143` 2026-10-19 | MIT (AMD parts) | bundled parts under their own terms, including an ARM end-user licence agreement for the ASTC codec | reference only |
| [Theverat/NormalmapGenerator](https://github.com/Theverat/NormalmapGenerator/tree/a03b89279e0e035069b4609dce3d324f4c411e1b) | `a03b892` 2021-04-22 | GPL-3.0 | n/a | exclude |

- **Physically Based** is a data set, not a tool. From `deploy/v2/materials.json`: `Aluminum` colour (srgb-linear) 0.916 / 0.923 / 0.924, metalness 1; `Car Paint` IOR 1.5, metalness 0, which gives F0 0.04, the same as URP's `kDielectricSpec`. Nothing from it is copied into an asset; only the numbers are used, and they are credited here.
- **Compressonator** covers mips and BC7, which Unity's importer already does. Its tree has a prebuilt `runtime/ktx.dll` and a click-through ARM EULA for ASTC, so it should not enter the project.
- **NormalmapGenerator** derives height from photo brightness (same problem as NormalMap-Online in the parent study), is GPL-3.0 and has had no commit since 2021.
- The URP lighting terms copied in `shopmetal.py` (`DirectBRDFSpecular` generic branch, `EnvironmentBRDFSpecular`, `OneMinusReflectivityMetallic`) were read from `Packages/com.unity.render-pipelines.universal/ShaderLibrary/BRDF.hlsl` on Unity-Technologies/Graphics `master` (`09e812d`), not from the 17.3.0 package in `Packages/manifest.json`. A test checks the copy against the formula by hand.

## 321 · The two tiles

Both are 256 × 256, 0.5 mm per texel across, deterministic from seed 3201, written in numpy here.

| | Brushed aluminium | Painted steel |
| --- | --- | --- |
| Covers | 128 × 128 mm, wraps both ways; brushing along V = up the mullion | 128 mm across (wraps) × the whole 0.28 m plate (V 0 = plate bottom) |
| Relief | grooves: RMS slope 0.110 across, 0.012 along, plus long waviness | orange peel, RMS slope 0.018 |
| Smoothness | 0.80 ± 0.03, six rough scratch lines at 0.55 | 0.62, scuffs drop to 0.32 |
| Albedo | Physically Based aluminium × (1 ± 2.5 %) | `ink 2b3134` × up to 1.45 where scuffed |
| Weathering | scratches only | scuffs: 36.8 % of the bottom 6 cm, 1.3 % of the top half |

Every value in this table except the aluminium colour and the dielectric F0 is a design choice, not a measurement of a real Smíchov shopfront. The 60 mm mullion face spans 120 texels.

Layout if a texture is ever used: R albedo scale, G smoothness, B/A normal x/y, linear (not sRGB). Mip chain 349,524 bytes RGBA8 or 87,381 bytes BC7 per tile; both tiles 174,762 bytes as BC7. The fallback costs nothing.

## 322 · Measurements

Lighting is a numpy copy of what `PragueSurface.shader` does for a solid finish: URP GGX direct light with the shader's sun tint, `EnvironmentBRDF` with `env * (.27 + .74 * gloss)`, the weather-0 ambient fill, and the blue-hour additive ambient. Two stand-ins matter: the street reflection probe (`StreetReflection`) is replaced by the shader's own sky gradient at every gloss, and at blue hour that sky is scaled by 0.12 (my assumption). Numbers are relative linear luminance, not calibrated to the game's exposure.

**Scenes** (`results.json` `scenes`; azimuth from the facade normal):

| Scene | Mullion now | Fallback | Brushed tile mean (p99) | Kick plate now | Fallback | Tile mean |
| --- | --- | --- | --- | --- | --- | --- |
| Low sun 72° az / 14°, eye 25° across | 0.173 | 0.072 | 0.079 (0.201) | 0.0188 | 0.0214 | 0.0220 |
| Same sun, eye on the glint side (−70°) | 0.189 | 0.077 | 0.076 (0.117) | 0.0291 | 0.0295 | 0.0304 |
| High sun 55°, driver at −35° | 0.246 | 0.070 | 0.071 (0.097) | 0.0219 | 0.0268 | 0.0279 |
| Blue hour, no direct specular | 0.0044 | 0.0069 | 0.0071 (0.0085) | 0.0005 | 0.0006 | 0.0006 |

- **Today's mullions are lit like grey paint.** With metallic 0.24 they keep 73 % diffuse, so in sun they come out about three times brighter than brushed aluminium (mean log ratio +1.08 over 240 sun/eye pairs) and darker at blue hour. With the probe missing from this model, the metallic surfaces' absolute level is the least certain number here.
- **The kick plate barely changes**: same colour, smoothness 0.56 → 0.595, metallic 0.24 → 0. That flat fallback is within 25 % of the steel tile in all 240 pairs.
- **The flat aluminium fallback** (smoothness fitted over the 240 pairs) is within 25 % of the tile in 226 of 240. It misses at the mirror glint (flat peak 1.9× the brushed tile) and 35° either side of it (flat 37 % dimmer), which is exactly where the brushing smears the sun into a horizontal streak.

**Distant shimmer** (`results.json` `shimmer`, glint scene, 70° oblique view, 1080 rows at 60° vertical field of view). One row of 48 pixels is shaded with one sample each, at the mip a GPU would pick, for 16 sub-pixel camera shifts. Flicker is the std over shifts divided by the mean; bias is against a 64-sample reference.

| Distance | Texels / pixel | Mullion width px | No mips flicker | Box mips, naive | Isotropic Toksvig (k 1) bias | Fitted k 0.077: flicker / bias | Flat fallback bias |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 3 m | 18.8 | 6.4 | 0.102 | 0.012 / −1.4 % | +50.9 % | 0.012 / +2.6 % | +1.6 % |
| 8 m | 50.0 | 2.4 | 0.112 | 0.008 / −2.5 % | +50.8 % | 0.006 / +1.6 % | +1.4 % |
| 15 m | 93.8 | 1.3 | 0.114 | 0.001 / −2.8 % | +50.6 % | 0.001 / +1.3 % | +1.3 % |
| 30 m+ | ≥188 | ≤0.64 | 0.105–0.114 | 0 / −2.8 % | +50.6 % | 0 / +1.3–1.4 % | +1.3–1.4 % |

- Without mips the grooves flicker about 10 % frame to frame; box mips bring it to the reference noise level or below.
- Toksvig's isotropic widening treats the across-groove spread as if it were in every direction, and over-brightens by about half. A k of 0.077 (fitted here, so not an independent test) keeps bias under 3 %. Painted steel needs no widening.
- Seen head-on, a 60 mm mullion is under two pixels beyond about 30 m and under one beyond about 56 m (at the 70° view in the table, already from about 10 m and 20 m). Any shimmer there is geometric (thin bars against glass) and no material change removes it; a dimmer, metallic mullion only lowers its contrast.

## Study handoff

1. **Cheapest, recommended first:** split the shared `metal` material instead of changing it, since it also draws the bronze sign frame, awning brackets and rails. In `andel.mjs` add `const aluminium={name:'Brushed aluminium',smoothness:.785,metallic:1}` and `const paintedSteel={name:'Painted steel',smoothness:.595,metallic:0}`; set `alu` to `0xf5f6f6`; use `aluminium` in every `g.bar(metal,alu,…)` call and `paintedSteel` in the one `g.bar(metal,ink,…)` call. On main `435c489` those are lines 258–262 (door frames), 380–382 (mullions and transoms), 410 (service-bay rail) and 424–425 (recessed bay), and 374 (kick plate). Radlická (#224, not on main): use the same aluminium for `S['metal']` mullions. That is a re-bake of the Anděl pack, which is Astra's.
2. **Check in Unity before keeping metallic 1.** The look of a fully metallic mullion depends on what the street reflection probe returns, which this study does not model.
3. **Textured path, only if the streaks are wanted:** `PragueSurface.shader` has no normal map input for solid finishes, so it needs a new finish branch reading the RGBA layout above, mips on, and smoothness per mip widened with k ≈ 0.08 (an `AssetPostprocessor` that rewrites G per mip, or the shader using the filtered normal length). The bars also need UVs in metres / 0.128; today `g.bar` does not emit them for `metal`. Both are shared-file decisions.

## Limits

Luminance only; one texel row across the grooves for shimmer (V averaged), box mips rather than Unity's filter, no anisotropic filtering, no TAA; the sky gradient stands in for the probe; the blue-hour sky scale is an assumption; no Unity import, render or screenshot was made; tile parameters are design choices and the flat smoothness and k were fitted against these same tiles.
