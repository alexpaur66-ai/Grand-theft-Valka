# City clips (Resources/Ambience)

Kept here, not beside the clips, because Unity needs a .meta for every file under Assets and `metadata.py` cannot make one for a .md file.

All recorded clips come from BigSoundBank (Joseph Sardin and Axeline T.), licence read on each page on 2026-12-19:
"CC0 (public domain): Free and royalty-free". No credit is required; the credit line below is given anyway.
Files were downloaded as OGG, then mono-mixed and re-encoded with ffmpeg (libvorbis). The Paris trams are not Prague trams.

| File | Source page | Edit | Size |
| --- | --- | --- | --- |
| tram-pass-2.ogg | https://bigsoundbank.com/tram-passing-2-s3372.html ("Tram passing #2", 14 s) | mono, q3 | 107 KB |
| tram-pass-4.ogg | https://bigsoundbank.com/tram-passing-4-s3374.html ("Tram Passing #4", 14 s) | mono, q3 | 111 KB |
| tram-interior-1.ogg | https://bigsoundbank.com/tram-interior-1-s3525.html ("Tram Interior #1", 2:23) | mono, q2 | 1,106 KB |
| glass-clink-1..4.ogg | https://bigsoundbank.com/tintement-de-verre-vide-toast-s0471.html ("clinking of empty glass (Toast)", 58 s; glass tapped with a knife, not a bottle) | four 1.4 s cuts at 10.30, 28.55, 33.0 and 36.95 s, mono, q4 | 12 + 13 + 12 + 14 KB |

Total added to the build: 1,373,721 bytes (about 1.31 MiB).

Credit line (optional, for unity/Notices/CREDITS.txt, which this PR does not touch):
"Tram and glass sounds: Joseph Sardin and Axeline T., BigSoundBank.com, CC0."

Not recorded: the tram bell, the sparrows and the rain on a roof are synthesised in `Sound/CityClips.cs`.
No CC0 source was found for them (research sound-2), so every level is a design value, not matched to a recording.
Freesound clips were left out because they need a login to download.
