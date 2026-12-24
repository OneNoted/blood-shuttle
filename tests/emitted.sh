#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
shuttle=$(pwd)/build/shuttle
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
members=""

emit() {
    name=$1 grammar=$2 more=""
    shift 2
    mkdir -p "$work/$name/src"
    "$shuttle" emit "$grammar" --name "$name" "$@" > "$work/$name/src/$name.blood"
    if grep -q "^pub fn main" "$work/$name/src/$name.blood"; then more=", entry: \"$name.main\""; fi
    case " $* " in *" --runtime "*) more="$more, deps: [Dep { name: \"shared\", source: .Path { path: \"../shared\" } }]" ;; esac
    echo "Package { name: \"$name\"$more }" > "$work/$name/package.blood"
    members="$members${members:+, }\"$name\""
}

same() {
    name=$1 expected=$2
    shift 2
    "$work/bin/$name" "$@" > "$work/found" || true
    eval "$shuttle $expected" > "$work/expected" || true
    cmp "$work/expected" "$work/found"
}

emit json examples/json.shuttle --form program --with repair
emit ferry examples/ferry.shuttle --form program
emit pulse examples/pulse.shuttle --form program
emit grammars examples/shuttle.shuttle --form program
emit observations examples/observations.shuttle --form program
emit cards examples/postcard/postcard.shuttle --form program
emit notes examples/jsonc/jsonc.shuttle --form program --with format --style examples/jsonc/jsonc.layout.json
emit sheets examples/worksheet/worksheet.shuttle --form server --style examples/worksheet/worksheet.layout.json
emit readings examples/readings/attachment.shuttle --form program --with forest

mkdir -p "$work/shared"
cp -r engine/runtime "$work/shared/src"
rm "$work/shared/src/"*_tests.blood
echo 'Package { name: "shared" }' > "$work/shared/package.blood"
members="$members, \"shared\""
emit shared_json examples/json.shuttle --form program --with repair --runtime runtime
emit shared_notes examples/jsonc/jsonc.shuttle --form program --style examples/jsonc/jsonc.layout.json --runtime runtime
emit shared_sheets examples/worksheet/worksheet.shuttle --form server --style examples/worksheet/worksheet.layout.json --runtime runtime
emit shared_readings examples/readings/attachment.shuttle --form program --with forest --runtime runtime

{
    for word in fn match self Self None Error Tree Symbol Case; do echo "%token $word \"<$word>\";"; done
    printf '%s\n' 's: fn @fn | match @match | self @self | Self @Self | None @None | Error @Error | Tree @Tree | Symbol @Symbol | Case @Case'
    printf '%s\n' ' | "$" | "\"" | "\\";'
} > "$work/words.shuttle"
emit words "$work/words.shuttle" --form program

for features in "" complete repair document select format server forest complete,repair,document,select,format,server; do
    emit "library_$(echo "$features" | tr , _)" examples/operators.shuttle ${features:+--with "$features"}
done
echo "Workspace { members: [$members] }" > "$work/workspace.blood"

(
    cd "$work"
    blood check
    blood lint
    mkdir bin
    for name in json ferry pulse grammars observations cards notes sheets readings shared_json shared_notes words; do blood build "$name.main" -o "bin/$name"; done
)
same json "parse examples/json.shuttle examples/manifest.json" examples/manifest.json
same json "parse examples/json.shuttle examples/manifest.json --show json" examples/manifest.json --show json
same json "tokens examples/json.shuttle examples/manifest.json" examples/manifest.json --show tokens
same shared_json "parse examples/json.shuttle examples/manifest.json" examples/manifest.json
same ferry "parse examples/ferry.shuttle examples/strait.ferry" examples/strait.ferry
same pulse "parse examples/pulse.shuttle examples/dawn.pulse" examples/dawn.pulse
same grammars "parse examples/shuttle.shuttle examples/operators.shuttle" examples/operators.shuttle
same observations "parse examples/observations.shuttle examples/estuary.obs" examples/estuary.obs
same cards "parse examples/postcard/postcard.shuttle examples/postcard/greeting.card" examples/postcard/greeting.card
same notes "layout examples/jsonc/jsonc.shuttle examples/jsonc/night.jsonc examples/jsonc/jsonc.layout.json" examples/jsonc/night.jsonc --show formatted
same shared_notes "layout examples/jsonc/jsonc.shuttle examples/jsonc/night.jsonc examples/jsonc/jsonc.layout.json" examples/jsonc/night.jsonc --show formatted
for word in '<Self>' '<Error>' '$' '"' '\'; do
    printf '%s' "$word" > "$work/word"
    same words "parse $work/words.shuttle $work/word" "$work/word"
done
printf '[1, 2' > "$work/broken.json"
same json "repair examples/json.shuttle $work/broken.json 2> $work/changes" "$work/broken.json" --show repaired
echo "ok: generated parsers check, lint, build and agree with shuttle"
