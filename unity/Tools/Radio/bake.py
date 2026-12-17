"""Bake the Valka Radio clips or audit the checked-in clips.

Tracks 1-4 come from the album masters (--masters). Track 5, Night on the
Valley, comes from the radio cut rendered by Valley/valley.py (--valley).
Each option encodes and replaces only its own tracks.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[2]
RADIO = ROOT / "Assets/PragueDrive/Resources/Radio"
# Track stem, stereo frames, SHA-256 of the album's interleaved s16le PCM.
SONGS = (
    ("01-blue-hour-on-kampa", 3900000, "dbb393f27a41f00dd69eb21453779edb31dbed995bc64e717073936667881ab5"),
    ("02-last-tram-home", 3473333, "3a44cec1fe94f68ad1816246bc26be908d0f2eb828b882cf5fd6f65126430b99"),
    ("03-silver-on-the-vltava", 5952000, "bdcc88655bd12218223e69afc955ccc2cfa329d8b1ca3bce25f49c423c25afd0"),
    ("04-radlice-redline", 4704000, "cfeb61220e1b2cc79be13ff7a68712b67e858f891a3bef6b37f35862aefd6826"),
)
# Not on the album: rendered from source by Valley/valley.py (radio cut).
VALLEY = ("05-night-on-the-valley", 5376000, "4dff5d354afa8b5debc54ae4669ca30474ac9d695ce18cbfab8a9be092fc539d")
TRACKS = SONGS + (VALLEY,)
IMPORTER = """AudioImporter:
  externalObjects: {}
  serializedVersion: 8
  defaultSettings:
    serializedVersion: 2
    loadType: 2
    sampleRateSetting: 0
    sampleRateOverride: 44100
    compressionFormat: 1
    quality: 0.85
    conversionMode: 0
    preloadAudioData: 0
  platformSettingOverrides: {}
  forceToMono: 0
  normalize: 1
  loadInBackground: 0
  ambisonic: 0
  3D: 1
"""


def metadata(asset, importer):
    path = asset.with_name(asset.name + ".meta")
    if path.exists():
        return  # Preserve Unity's GUIDs and any editor reserialization.
    seed = "PragueDrive/" + asset.relative_to(ROOT).as_posix()
    guid = hashlib.sha256(seed.encode()).hexdigest()[:32]
    with path.open("x", encoding="utf-8", newline="\n") as out:
        out.write(f"fileFormatVersion: 2\nguid: {guid}\n" + importer)
        out.write("  userData:\n  assetBundleName:\n  assetBundleVariant:\n")


def ffmpeg(args, data=None):
    return subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-nostats", "-xerror", *args],
                          input=data, capture_output=True, check=True)


def encode(source, name, frames, digest, path):
    if source.suffix.lower() == ".wav":
        recording = source.read_bytes()
        codec = "pcm_s16le"
    elif source.is_dir():
        recording = (source / (name + ".wav")).read_bytes()
        codec = "pcm_s16le"
    else:
        with zipfile.ZipFile(source) as album:
            recording = album.read("Valka Radio/" + name + ".flac")
        codec = "flac"
    info = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "a",
                                    "-show_entries", "stream=codec_name,channels,sample_rate,sample_fmt",
                                    "-of", "json", "pipe:0"], input=recording)
    stream, = json.loads(info)["streams"]
    if stream != dict(codec_name=codec, channels=2, sample_rate="48000", sample_fmt="s16"):
        raise ValueError(f"{name} requires a 48 kHz, stereo, 16-bit lossless master")
    # Only PCM crosses the boundary. Drop cover pictures and all original tags.
    pcm = ffmpeg(["-i", "pipe:0", "-map", "0:a:0", "-f", "s16le", "-"], recording).stdout
    if len(pcm) != frames * 4:
        raise ValueError(f"Unexpected master length for {name}")
    actual = hashlib.sha256(pcm).hexdigest()
    if actual != digest:
        if source.suffix.lower() == ".zip":
            raise ValueError(f"Album master mismatch for {name}: {actual}")
        print(f"Fresh WAV differs from reference PCM for {name}: {actual}")
    ffmpeg(["-f", "s16le", "-ar", "48000", "-ac", "2", "-i", "pipe:0",
            "-bitexact", "-map_metadata", "-1", "-c:a", "libvorbis", "-q:a", "8", str(path)], pcm)


def audit(path, frames):
    info = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries",
        "stream=codec_name,channels,sample_rate,time_base,duration_ts:format_tags:stream_tags",
        "-of", "json", str(path)]))
    stream, = info["streams"]
    tags = stream.pop("tags", {})
    if info.get("format", {}).get("tags") or any(k != "encoder" or "libvorbis" not in v for k, v in tags.items()):
        raise ValueError(f"Unexpected metadata in {path.name}")
    if stream != dict(codec_name="vorbis", channels=2, sample_rate="48000",
                      time_base="1/48000", duration_ts=frames):
        raise ValueError(f"Unexpected import format for {path.name}: {stream}")

    decoded = ffmpeg(["-i", str(path), "-af", "ebur128=peak=true", "-f", "s16le", "pipe:1"])
    summary = decoded.stderr.decode(errors="replace").split("Summary:")[-1]
    level, peak = [float(re.search(k + r":\s*(-?[\d.]+)", summary)[1]) for k in ("I", "Peak")]
    pcm = decoded.stdout
    edges = struct.unpack("<hhhh", pcm[:4] + pcm[-4:])
    if len(pcm) != frames * 4 or max(map(abs, edges)) > 64 or abs(level + 17.9) > .5 or peak > -1:
        raise ValueError(f"Check decoded duration, endpoints or levels for {path.name}")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    print(f"{path.name}  {frames} frames  {level:.1f} LUFS  {peak:.1f} dBTP  SHA-256 {digest}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--masters", type=Path, help="WAV masters directory or Valka-Radio-FLAC.zip (tracks 1-4)")
    parser.add_argument("--valley", type=Path, help="radio-cut WAV from Valley/valley.py --wav (track 5)")
    args = parser.parse_args()
    jobs = []
    if args.masters:
        jobs += [(args.masters, song) for song in SONGS]
    if args.valley:
        jobs.append((args.valley, VALLEY))
    if not jobs:
        for name, frames, _ in TRACKS:
            audit(RADIO / (name + ".ogg"), frames)
        return
    with tempfile.TemporaryDirectory() as work:
        for source, (name, frames, digest) in jobs:
            path = Path(work) / (name + ".ogg")
            encode(source, name, frames, digest, path)
            audit(path, frames)
        RADIO.mkdir(exist_ok=True, parents=True)
        metadata(RADIO, "folderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n")
        for path in sorted(Path(work).glob("*.ogg")):
            asset = RADIO / path.name
            shutil.copyfile(path, asset)
            metadata(asset, IMPORTER)


if __name__ == "__main__":
    main()
