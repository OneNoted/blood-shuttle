#!/bin/sh
set -eu
cd "$(dirname "$0")"
parts="language error scan tree parse edit complete repair document syntax select style lines server assist forest rank"
{
    printf 'namespace emit\n\npub const RUNTIME: [Part; %s] = [\n' "$(echo "$parts" | wc -w | tr -d ' ')"
    for part in $parts; do
        printf '    Part { file: "%s", text: r##"' "$part"
        sed 1d "runtime/$part.blood"
        printf '"## }\n'
    done
    printf ']\n'
} > emit/bundle.blood
