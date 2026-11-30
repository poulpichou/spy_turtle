#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../tools/whisper.cpp"
if [[ ! -x build/bin/whisper-cli ]]; then echo 'whisper-cli missing; run scripts/setup_whisper_benchmark.sh first' >&2; exit 1; fi
bash models/download-ggml-model.sh small
printf 'Small multilingual model ready: %s\n' "$PWD/models/ggml-small.bin"
