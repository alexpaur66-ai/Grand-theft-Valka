# Smoke view audit

A local, read-only check of the six PNGs from one Windows Smoke run with `-CaptureViews` ([task 32](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7760244193)). Run it on the fresh `Prague Drive smoke <id>` folder that `scripts/windows/PragueDrive.ps1 -Action Smoke -CaptureViews` creates. Python 3 standard library only.

```powershell
py -3 -I unity/Tools/ViewAudit/view_audit.py 'C:\Path\To\Smoke Output\Prague Drive smoke <id>'
py -3 -I unity/Tools/ViewAudit/view_audit.py '<run folder>' --json --strict
```

Exit status is 0 without errors, 1 with errors (or warnings under `--strict`) and 2 for bad arguments. Each finding names the view, the check and short evidence. Output never contains paths, file names or pixel values, so it can be pasted into a report. Images never leave the computer. The audit opens files read-only, never writes and never uses the network.

## Checks

| Severity | Check |
| --- | --- |
| error | Not exactly one `prague-smoke-<32 hex>-result.json`, or files from more than one run ID in the folder |
| error | Report larger than 64 KB, not a JSON object, `status` not `pass`, or `width` / `height` missing |
| error | Any of `opening`, `driving`, `andel`, `rain-seat`, `hill-dusk`, `andel-night` missing, duplicated or with another run ID |
| error | A PNG that is a link or not a regular file, has no signature, does not end with `IEND`, has a chunk checksum mismatch, a truncated chunk, data after `IEND`, split `IDAT`, or image data that does not inflate to exactly the size the header implies |
| error | A capture whose size differs from the report's `width` × `height`, or captures that do not share one size |
| error | Two views with identical RGB pixels (alpha ignored, compared after decoding, so different encodings of the same image still match) |
| warning | Two views whose 64 × 36 block-mean luminance differs by less than 1.5 on a 0–255 scale |
| warning | A `prague-smoke-*.png` with an unexpected view name. It is not audited, and its name is not printed |

The six names and the report fields come from [PragueSmokeRun.cs](../../Assets/PragueDrive/Runtime/PragueSmokeRun.cs) and [Smoke.ps1](../../../scripts/windows/Smoke.ps1). `andel` and `opening` both show Anděl in afternoon light, so the near-identical rule is only a warning.

## Limits

- Inputs are bounded: at most 64 folder entries, a 96 MB PNG, 7680 px per side and 7680 × 4320 pixels. Decompression stops one byte past the expected size, so a compressed bomb fails without inflating.
- Only 8-bit RGB or RGBA without interlace is accepted. Unity's `EncodeToPNG` of a screen capture is expected to produce that. This is an assumption: no native Windows capture has been run yet.
- The checker says nothing about lighting, materials or artistic quality. The player already rejects blank frames and error pink while it runs. Judge the images by looking at them.
- Pure Python decoding takes about two seconds per 1920 × 1080 capture on a cloud container.
- A folder changed during the audit is not guarded against.

## Test

All test images are synthetic gradients built in the test.

```sh
cd unity/Tools/ViewAudit && python3 -I -B -m unittest
```
