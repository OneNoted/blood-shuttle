#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
out=build/site
rm -rf "$out"
mkdir -p "$out/explorer"
blood build shuttle-wasm --target wasm32-unknown-unknown --emit cdylib --opt z -o "$out/shuttle.wasm"
blood build page.main -o build/page
build/page site "$out/explorer/index.html"
cp web/runtime.mjs site/*.html site/*.css site/*.js site/*.svg site/*.png site/*.webp site/*.woff2 site/sitemap.xml "$out"
chmod -R u=rwX,go=rX "$out"
