# Present-day light check

[PresentLook.cs](../../../Assets/PragueDrive/Atmosphere/PresentLook.cs) makes present-day light the default for the street camera: thinner haze, sun shadows to 260 m, ambient occlusion, +10 saturation, no film grain or vignette. The surfaces keep their own tone curve. **F4** switches to the original light. The player option `--prague-look-original` starts in the original light, and Smoke passes it with `-OriginalLook`.

The compiled check needs the .NET 8 SDK. It compiles the real `PresentLook.cs` and `PragueAtmosphere.cs` against small stand-ins (`Check/RenderingStub.cs` plus the Morning check's `UnityStub.cs`). The stand-ins copy the member names and signatures of the Unity 6000.3 / URP 17.3 sources. The check drives the switch as `PragueGame` does, then verifies:

- haze, saturation, shadow and ambient occlusion values in both looks, and after a preset change;
- that the look leaves colour grading in LDR, adds no URP tone mapping and leaves bloom alone. Build 3 on the PC switched grading to HDR at run time; the build had stripped the HDR grading variants, so the colour table was read wrongly and the frame came out blown and black;
- the restore of the pipeline asset on exit, with the SSAO feature left active so a build keeps its shader variants.

From the repository root:

```sh
dotnet run -c Release --project unity/Tools/Atmosphere/PresentLook/Check
dotnet run -c Release --project unity/Tools/Atmosphere/PresentLook/Check -- --prague-look-original
```

Each run prints `ok present start` or `ok original start` and exits with 0. Any failure is listed and exits with 1.

This check does not run Unity. It cannot show how the look renders, what it costs per frame, or whether the shader compiles. Those need the Windows build and Smoke.
