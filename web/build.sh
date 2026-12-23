#!/bin/sh
# Compile le moteur et l'IA pour le navigateur. Il faut la cible wasm32-unknown-unknown (rustup target add ...).
set -e
cd "$(dirname "$0")/.."
RUSTC="${RUSTC:-rustc}" RUSTFLAGS="-C target-feature=+simd128" cargo build --release --lib --no-default-features \
  --target wasm32-unknown-unknown --target-dir target/web
python3 web/build.py
