#!/bin/sh
set -eu
cd "$(dirname "$0")"
sh engine/bundle.sh
mkdir -p build
blood build shuttle.main -o build/shuttle
write() {
    build/shuttle emit "$1" --name "$2" $4 > build/parser.tmp
    mv build/parser.tmp "$3"
}
write examples/shuttle.shuttle notation engine/notation/parser.blood "--runtime runtime"
write examples/operators.shuttle calculator.syntax examples/calculator/syntax.blood ""
write examples/worksheet/worksheet.shuttle worksheet.syntax examples/worksheet/syntax.blood ""
write examples/jsonc/jsonc.shuttle jsonc.syntax examples/jsonc/syntax.blood "--with select"
write examples/postcard/postcard.shuttle postcard.syntax examples/postcard/syntax.blood ""
write examples/readings/attachment.shuttle readings.syntax examples/readings/syntax.blood "--with forest"
