#!/usr/bin/env sh
# Recreates the ignored local tools: the Python environment, the Kokoro voice
# model, the Natural Earth map layers, the space imagery and Blender. Safe to
# run again; it skips files that are already there. Needs uv and curl on the
# PATH.
set -eu
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  uv venv --python 3.12 .venv
fi
if [ -x .venv/Scripts/python.exe ]; then PY=.venv/Scripts/python.exe; else PY=.venv/bin/python; fi
# --system-certs: some networks re-sign HTTPS, which uv's built-in roots reject
uv pip install --system-certs --python "$PY" -r requirements.txt

fetch() {
  # $1 = destination, $2 = address
  if [ ! -s "$1" ]; then
    mkdir -p "$(dirname "$1")"
    curl -sSL --fail -o "$1.part" "$2"
    mv "$1.part" "$1"
  fi
}

KOKORO=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
fetch models/kokoro-v1.0.onnx "$KOKORO/kokoro-v1.0.onnx"
fetch models/voices-v1.0.bin "$KOKORO/voices-v1.0.bin"

NE=https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson
for layer in admin_0_countries admin_1_states_provinces graticules_10 rivers_lake_centerlines; do
  fetch "data/ne_50m_$layer.geojson" "$NE/ne_50m_$layer.geojson"
done

# Planet maps and the Milky Way for the space account (CC BY 4.0 and NASA).
"$PY" -m tiktok.imagery --fetch

# Blender (GPL; renders belong to their maker) for the 3D cutaways. Portable
# build, checked against the release's published SHA-256.
BLENDER=blender-5.3.1-windows-x64
if [ ! -x "tools/$BLENDER/blender.exe" ]; then
  fetch "tools/$BLENDER.zip" "https://download.blender.org/release/Blender5.3/$BLENDER.zip"
  echo "7545c1e6e505297e8ba63d2cd6939daeba6c90c91946a8f6b7ef741e334b8005  tools/$BLENDER.zip" | sha256sum -c -
  unzip -q -o "tools/$BLENDER.zip" -d tools
  rm "tools/$BLENDER.zip"
fi

if [ ! -f private-words.txt ]; then
  echo "# One word or phrase per line that must never appear in a video or caption." > private-words.txt
  echo "Created private-words.txt: add your own name and email to it."
fi
echo "Setup done."
