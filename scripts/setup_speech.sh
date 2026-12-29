#!/bin/sh
# Install local speech separately from the application and never load .env.
set -eu
cd "$(dirname "$0")/.."
umask 077
dir=.local/speech
mkdir -p "$dir"
.venv/bin/python -m venv "$dir/venv"
"$dir/venv/bin/python" -m pip install --only-binary=:all: -r backend/requirements-speech.txt
"$dir/venv/bin/python" -m pip check
model="$dir/ggml-small.bin"
checksum=1be3a9b2063867b937e64e2ec7483364a79917e157fa98c5d94b5c1fffea987b
verify_model() {
    printf '%s  %s\n' "$checksum" "$1" | shasum -a 256 -c -
}
if [ ! -f "$model" ]; then
    tmp=$(mktemp "$dir/download.XXXXXXXX")
    trap 'rm -f "$tmp"' EXIT
    curl --proto '=https' --proto-redir '=https' --fail --silent --show-error --location \
        --max-time 300 --output "$tmp" \
        https://huggingface.co/ggerganov/whisper.cpp/resolve/5359861c739e955e79d9a303bcbc70fb988958b1/ggml-small.bin
    verify_model "$tmp"
    mv "$tmp" "$model"
else
    verify_model "$model"
fi
