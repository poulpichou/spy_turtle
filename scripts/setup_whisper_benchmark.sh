#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
sudo apt-get update
sudo apt-get install -y git cmake build-essential curl python3
mkdir -p tools
if [ ! -d tools/whisper.cpp/.git ]; then
  if [ -e tools/whisper.cpp ]; then echo 'tools/whisper.cpp exists but is not a Git checkout; refusing to overwrite'; exit 1; fi
  git clone --depth 1 https://github.com/ggml-org/whisper.cpp.git tools/whisper.cpp
fi
cmake -S tools/whisper.cpp -B tools/whisper.cpp/build -DCMAKE_BUILD_TYPE=Release
cmake --build tools/whisper.cpp/build --config Release -j 3
for model in tiny base; do
  target="tools/whisper.cpp/models/ggml-${model}.bin"
  if [ ! -s "$target" ]; then
    echo "Downloading $model multilingual model..."
    bash tools/whisper.cpp/models/download-ggml-model.sh "$model"
  fi
done
echo 'Ready: python benchmark_whisper.py --language fr'
