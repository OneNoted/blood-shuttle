#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
shuttle=$(pwd)/build/shuttle
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
members=""

emit() {
    name=$1 grammar=$2
    shift 2
    mkdir -p "$work/$name/src"
    "$shuttle" emit "examples/$grammar.shuttle" --name "$name" "$@" > "$work/$name/src/$name.blood"
    if grep -q "^pub fn main" "$work/$name/src/$name.blood"; then entry=", entry: \"$name.main\""; else entry=""; fi
    echo "Package { name: \"$name\"$entry }" > "$work/$name/package.blood"
    members="$members${members:+, }\"$name\""
}

same() {
    name=$1 expected=$2
    shift 2
    "$work/bin/$name" "$@" > "$work/found" || true
    eval "$shuttle $expected" > "$work/expected" || true
    cmp "$work/expected" "$work/found"
}

emit json json --form program --with repair
emit ferry ferry --form program
emit pulse pulse --form program
emit grammars shuttle --form program
emit observations observations --form program
emit cards postcard/postcard --form program
emit notes jsonc/jsonc --form program --with format --style examples/jsonc/jsonc.layout.json
emit sheets worksheet/worksheet --form server --style examples/worksheet/worksheet.layout.json
emit readings readings/attachment --form program --with forest
for features in "" complete repair document select format server forest complete,repair,document,select,format,server; do
    emit "library_$(echo "$features" | tr , _)" operators ${features:+--with "$features"}
done
echo "Workspace { members: [$members] }" > "$work/workspace.blood"

(
    cd "$work"
    blood check
    blood lint
    mkdir bin
    for name in json ferry pulse grammars observations cards notes sheets readings; do blood build "$name.main" -o "bin/$name"; done
)
same json "parse examples/json.shuttle examples/manifest.json" examples/manifest.json
same json "parse examples/json.shuttle examples/manifest.json --show json" examples/manifest.json --show json
same ferry "parse examples/ferry.shuttle examples/strait.ferry" examples/strait.ferry
same pulse "parse examples/pulse.shuttle examples/dawn.pulse" examples/dawn.pulse
same grammars "parse examples/shuttle.shuttle examples/operators.shuttle" examples/operators.shuttle
same observations "parse examples/observations.shuttle examples/estuary.obs" examples/estuary.obs
same cards "parse examples/postcard/postcard.shuttle examples/postcard/greeting.card" examples/postcard/greeting.card
same notes "layout examples/jsonc/jsonc.shuttle examples/jsonc/night.jsonc examples/jsonc/jsonc.layout.json" examples/jsonc/night.jsonc --show formatted
printf '[1, 2' > "$work/broken.json"
same json "repair examples/json.shuttle $work/broken.json 2> $work/changes" "$work/broken.json" --show repaired
echo "ok: generated parsers check, lint, build and agree with shuttle"
