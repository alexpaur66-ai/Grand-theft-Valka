#!/usr/bin/env bash
# Install what the generator checks need in a cloud container, all under /tmp
# (like the dotnet install in /tmp/dn). Nothing is written to the repository.
#
#   scripts/setup-cloud-checks.sh [pmtiles|py|playwright|blender|fonts|all]...
#   source /tmp/cloud-checks/env.sh        # puts the venv, blender and data paths on PATH
#
# After sourcing env.sh, the Python checks run as:
#   python3 -I unity/Tools/Architecture/Horizon/lowrise.py "$PRAGUE_PMTILES" --check
# Pinned versions and SHA-256 values are copied from the repo's own docs (cited per line).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
W="${CLOUD_CHECKS_DIR:-/tmp/cloud-checks}"
mkdir -p "$W"
ENVF="$W/env.sh"; : >"$ENVF"
fetch() { # url dest sha256
  if [ -f "$2" ] && echo "$3  $2" | sha256sum -c --quiet 2>/dev/null; then return; fi
  curl -fsSL --retry 3 -o "$2.part" "$1"; mv "$2.part" "$2"
  echo "$3  $2" | sha256sum -c --quiet || { echo "SHA-256 mismatch: $2" >&2; rm -f "$2"; exit 1; }
}
want() { [ $# -eq 0 ] && return 0; local k="$1"; shift; for a in "$@"; do [ "$a" = all ] || [ "$a" = "$k" ] && return 0; done; return 1; }
[ $# -eq 0 ] && set -- all

if want py "$@" || want pmtiles "$@"; then
  # Versions: unity/Tools/Smichov/data/SURROUNDINGS.md (Python 3.12 there; newer works if wheels exist).
  python3 -m venv --system-site-packages "$W/venv"
  "$W/venv/bin/pip" install -q pmtiles==3.8.2 mapbox-vector-tile==2.3.0 shapely==2.2.0 pyclipper==1.4.0 pyproj scipy numpy pillow
  echo "export PATH=\"$W/venv/bin:\$PATH\"" >>"$ENVF"
fi

if want pmtiles "$@"; then
  # Source 1, prague.pmtiles (Protomaps daily build 2026-10-07, OSM, ODbL). Read by:
  #   Architecture/Horizon/{lowrise,water_profile,vltava,vysehrad,towers}.py, Architecture/FarBand/extract.py,
  #   Smichov/data/{roads,extract_surroundings}.py   (SHA-256 in Smichov/data/SURROUNDINGS.md)
  fetch https://raw.githubusercontent.com/karelmartinek-a11y/GUEST_WEB/40613577f543f878644d7070faae09d9fe1677f2/public/maps/prague.pmtiles \
    "$W/prague.pmtiles" e15e6b2ba1bda5ab7122a6b8b712c7732fc954c957f17d7d6bc8fe8bd031deae
  # Source 2, N50E014.hgt (SRTM, 2014 archived copy). Also read by vltava, vysehrad, towers (Smichov/data/ELEVATION.md).
  fetch https://raw.githubusercontent.com/swistak35/uwr_basics_of_graphics/20c68edd66dd7c74b63eb829588ca94b3538f60f/zadanie5mapa/zadanie5mapa/maps/n50e014.hgt \
    "$W/N50E014.hgt" d0f5378bae428b0772aa2fcabc3ac020bc142a69193c3245474d8e244f285444
  echo "export PRAGUE_PMTILES=$W/prague.pmtiles PRAGUE_HGT=$W/N50E014.hgt" >>"$ENVF"
  # FarBand/extract.py also needs the six BD3_Prah_*_shp.zip sheets (Budovy 3D, IPR Praha). They are not downloaded
  # here; point BD3_DIR at a folder holding them (project files: open-data/budovy3d).
  echo "export BD3_DIR=\${BD3_DIR:-/mnt/project-files/open-data/budovy3d}" >>"$ENVF"
fi

if want playwright "$@"; then
  # Architecture/bake.py (andel/glass sheets), Tram/Car bake.py, Plzenska/views.py. Chromium is preinstalled
  # at /opt/pw-browsers; the python package must match the pinned 1.62.0 (.github/workflows/prague-drive.yml).
  "$W/venv/bin/pip" install -q playwright==1.62.0 2>/dev/null || python3 -m pip install -q playwright==1.62.0
  echo "export PLAYWRIGHT_BROWSERS_PATH=\${PLAYWRIGHT_BROWSERS_PATH:-/opt/pw-browsers}" >>"$ENVF"
fi

if want fonts "$@"; then
  # Architecture README: Node deps via npm ci, plus DejaVu fonts (glass.mjs draws 'DejaVu Sans').
  (cd "$ROOT" && npm ci --no-audit --no-fund --silent)
  if ! fc-list 2>/dev/null | grep -qi "DejaVu Sans"; then
    (apt-get install -y -qq fonts-dejavu-core >/dev/null 2>&1 || sudo apt-get install -y -qq fonts-dejavu-core >/dev/null) || echo "warning: no DejaVu fonts" >&2
  fi
fi

if want blender "$@"; then
  # Blender 4.3.2 as named in unity/Tools/Flats/README.md. Read by Flats/light_bake.py (test_light_bake.py),
  # Flats/LampOcclusion/bedside_shadow.py. BLENDER env var is honoured by both.
  if [ ! -x "$W/blender/blender" ]; then
    curl -fsSL --retry 3 -o "$W/blender.tar.xz" https://download.blender.org/release/Blender4.3/blender-4.3.2-linux-x64.tar.xz
    mkdir -p "$W/blender" && tar -xJf "$W/blender.tar.xz" -C "$W/blender" --strip-components=1 && rm -f "$W/blender.tar.xz"
  fi
  echo "export BLENDER=$W/blender/blender" >>"$ENVF"
fi
echo "done. Run: source $ENVF"
