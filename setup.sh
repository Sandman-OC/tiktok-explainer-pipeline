#!/usr/bin/env sh
# Recreates the ignored local tools: the Python environment, the Kokoro voice
# model and the Natural Earth map layers. Safe to run again; it skips files
# that are already there. Needs uv and curl on the PATH.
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

if [ ! -f private-words.txt ]; then
  echo "# One word or phrase per line that must never appear in a video or caption." > private-words.txt
  echo "Created private-words.txt: add your own name and email to it."
fi
echo "Setup done."
