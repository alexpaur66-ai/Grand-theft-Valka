"""Populate missing .meta files and validate portable Unity asset references.

Unity owns existing GUIDs and may reserialize importer settings on a newer
editor. Never overwrite an existing .meta, in particular after a move.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "Assets"
ART = ASSETS / "PragueDrive/Resources"
REPEAT = {
    "Smichov/" + key for key in ("Asphalt", "Footway", "Setts", "Mosaic", "TactilePaving", "Granite",
        "Paint", "Rail", "Verge", "LeafBark", "LeafCanopy", "RoofTile", "FacadeLime", "ContactDetail")
} | {"Architecture/" + key for key in ("AndelGlass", "Finishes", "Walnut", "DistanceWalls")}
CUTOUT = {"Smichov/LeafCanopy", "Smichov/Paint", "Smichov/Ironwork", "Hud/Pointer"}
VALLEY = "Smichov/ValleyAtlas"
ROAD_DETAIL = "Smichov/ContactDetail"
BEDSIDE_SHADOW = "Flats/CityBedsideShadow"
LINEAR = {"Shaders/StreetMask", VALLEY, ROAD_DETAIL, BEDSIDE_SHADOW}
UNMIPPED = {VALLEY, BEDSIDE_SHADOW}
MASKS = {"Smichov/Asphalt", "Smichov/Footway", "Smichov/Setts", "Smichov/Mosaic", "Smichov/TactilePaving",
         "Smichov/FacadeBays"}
ENDING = """  userData:
  assetBundleName:
  assetBundleVariant:
"""


def texture(path):
    name = path.relative_to(ART).with_suffix("").as_posix()
    wrap = int(name not in REPEAT)
    leaves = int(name == "Smichov/LeafCanopy")
    return f"""TextureImporter:
  internalIDToNameTable: []
  externalObjects: {{}}
  serializedVersion: 13
  mipmaps:
    mipMapMode: 0
    enableMipMap: {int(name not in UNMIPPED)}
    sRGBTexture: {int(name not in LINEAR)}
    linearTexture: 0
    fadeOut: 0
    borderMipMap: 0
    mipMapsPreserveCoverage: {leaves}
    alphaTestReferenceValue: {0.47 if leaves else 0.5}
    mipMapFadeDistanceStart: 1
    mipMapFadeDistanceEnd: 3
  isReadable: 0
  streamingMipmaps: 0
  streamingMipmapsPriority: 0
  vTOnly: 0
  grayScaleToAlpha: 0
  generateCubemap: 6
  textureFormat: 1
  maxTextureSize: 4096
  textureSettings:
    serializedVersion: 2
    filterMode: {1 if name in UNMIPPED else 2}
    aniso: {1 if name in UNMIPPED else 8 if name in REPEAT else 4}
    mipBias: 0
    wrapU: {wrap}
    wrapV: {wrap}
    wrapW: {wrap}
  nPOTScale: 0
  lightmap: 0
  compressionQuality: 50
  spriteMode: 0
  alphaUsage: 1
  alphaIsTransparency: {int(name in CUTOUT)}
  textureType: 0
  textureShape: 1
  singleChannelComponent: 0
  ignorePngGamma: 0
  applyGammaDecoding: 0
  platformSettings:
  - serializedVersion: 4
    buildTarget: DefaultTexturePlatform
    maxTextureSize: 4096
    resizeAlgorithm: 0
    textureFormat: -1
    textureCompression: 0
    compressionQuality: 50
    crunchedCompression: 0
    allowsAlphaSplitting: 0
    overridden: 0
"""


def template(path):
    if path.is_dir():
        return "folderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n"
    if path.suffix in (".bytes", ".csv", ".txt", ".json"):
        return "TextScriptImporter:\n  externalObjects: {}\n"
    if path.suffix in (".jpg", ".png"):
        return texture(path)
    if path.suffix == ".hlsl":
        return "ShaderIncludeImporter:\n  externalObjects: {}\n"
    if path.suffix == ".cs":
        return """MonoImporter:
  externalObjects: {}
  serializedVersion: 2
  defaultReferences: []
  executionOrder: 0
  icon: {instanceID: 0}
"""
    if path.suffix == ".ttf":
        family = "Barlow Condensed" if "Condensed" in path.stem else "Barlow"
        return f"""TrueTypeFontImporter:
  externalObjects: {{}}
  serializedVersion: 4
  fontSize: 16
  forceTextureCase: -2
  characterSpacing: 0
  characterPadding: 1
  includeFontData: 1
  fontNames:
  - {family}
  fallbackFontReferences: []
  customCharacters:
  fontRenderingMode: 0
  ascentCalculationMode: 1
  useLegacyBoundsCalculation: 0
  shouldRoundAdvanceValue: 1
"""
    raise ValueError(f"Use the Unity editor to create or restore the metadata for {path}")


def verify(write):
    guids, keys, files, errors = {}, {}, {}, []
    created = 0
    for path in sorted(ASSETS.rglob("*")):
        rel = path.relative_to(ASSETS)
        if any(p.startswith(".") or p.endswith("~") for p in rel.parts):
            continue
        if path.suffix == ".meta":
            if not path.with_suffix("").exists():
                errors.append(f"Orphan {rel}")
            continue
        meta = path.with_name(path.name + ".meta")
        if write and not meta.exists():
            seed = "PragueDrive/Assets/" + rel.as_posix()
            guid = hashlib.sha256(seed.encode("utf-8")).hexdigest()[:32]
            metadata = f"fileFormatVersion: 2\nguid: {guid}\n" + template(path) + ENDING
            with meta.open("x", encoding="utf-8", newline="\n") as out:
                out.write(metadata)
            created += 1
        if not meta.exists():
            errors.append(f"Missing metadata for {rel}")
            continue
        data = meta.read_text(encoding="utf-8")
        match = re.search(r"^guid: ([0-9a-f]{32})$", data, re.MULTILINE)
        if not match or match[1] == "0" * 32:
            errors.append(f"Invalid GUID for {rel}")
            continue
        guid = match[1]
        if guid in guids:
            errors.append(f"{rel} reuses {guids[guid]}'s GUID")
        guids[guid], files[path] = rel, guid
        if path.is_file() and ART in path.parents:
            key = path.relative_to(ART).with_suffix("").as_posix()
            if key.casefold() in keys:
                errors.append(f"Ambiguous Resources key {key}")
            keys[key.casefold()] = path
            if path.suffix in (".jpg", ".png"):
                expected = {"sRGBTexture": int(key not in LINEAR), "wrapU": int(key not in REPEAT),
                            "wrapV": int(key not in REPEAT), "nPOTScale": 0, "enableMipMap": int(key not in UNMIPPED)}
                if key in UNMIPPED:
                    expected.update(alphaUsage=1, alphaIsTransparency=0, filterMode=1, aniso=1,
                                    textureCompression=0, maxTextureSize=4096)
                if key == ROAD_DETAIL:
                    expected.update(mipMapMode=0, filterMode=2, textureCompression=0)
                if key in MASKS:
                    expected.update(alphaUsage=1, alphaIsTransparency=0)
                if key == "Smichov/LeafCanopy":
                    expected["mipMapsPreserveCoverage"] = 1
                for prop, value in expected.items():
                    if not re.search(rf"^ +{prop}: {value}$", data, re.MULTILINE):
                        errors.append(f"Expected {prop} = {value} on {rel}")

    # This sky input is loaded directly by PragueGame, outside the mesh catalog.
    # A missing asset and .meta pair would otherwise leave nothing to inspect.
    atlas = keys.get(VALLEY.casefold())
    if atlas is None or atlas.relative_to(ART).as_posix() != VALLEY + ".png":
        errors.append(f"Missing resource or incorrect case for {VALLEY}.png")
    else:
        # Header only. The offline bake check compares all four channels.
        with atlas.open("rb") as source:
            header = source.read(26)
        if header != b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR" + struct.pack(">IIBB", 4096, 512, 8, 6):
            errors.append(f"Expected a 4096 by 512 RGBA8 PNG at {VALLEY}.png")

    settings = ROOT / "ProjectSettings"
    refs = {
        settings / "EditorBuildSettings.asset": [ASSETS / "Scenes/Prague.unity"],
        settings / "GraphicsSettings.asset": [ASSETS / "Settings/PragueURP.asset",
            ART / "Shaders/PragueSurface.shader", ART / "Shaders/PragueSky.shader"],
        ASSETS / "Settings/PragueURP.asset": [ASSETS / "Settings/PragueRenderer.asset"]
    }
    for source, targets in refs.items():
        text = source.read_text(encoding="utf-8")
        for target in targets:
            if target not in files or "guid: " + files[target] not in text:
                errors.append(f"Broken reference in {source.name} to {target.name}")
    manifest = json.loads((ROOT / "Packages/manifest.json").read_text(encoding="utf-8"))
    if "com.unity.render-pipelines.universal" not in manifest["dependencies"]:
        errors.append("Missing URP in manifest")
    # PragueSmokeChecks is a player-only class: any use outside PragueSmokeRun.cs breaks the editor compile.
    # Use the plain "--prague-smoke" string instead.
    for source in sorted(ASSETS.rglob("*.cs")):
        if source.name == "PragueSmokeRun.cs":
            continue
        for number, line in enumerate(source.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if "PragueSmokeChecks." in line:
                errors.append(f"{source.relative_to(ROOT).as_posix()}:{number} uses PragueSmokeChecks outside PragueSmokeRun.cs; use the plain \"--prague-smoke\" string")
    if errors:
        raise SystemExit("\n".join(errors))
    print(f"Unity assets: {len(guids)} unique GUIDs ({created} added), {len(keys)} resource keys, "
          "scene and renderer references intact.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Supply missing .meta files")
    verify(parser.parse_args().write)
