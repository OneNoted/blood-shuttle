# Edit JSON files with comments

[examples/jsonc](../examples/jsonc) is a program around a generated parser. It changes JSON files that people write by hand, with comments and trailing commas, and keeps everything it isn't told to change. Results go to standard output.

```sh
mkdir -p build
blood build jsonc.main -o build/jsonc
build/jsonc paths examples/jsonc/board.jsonc
build/jsonc get examples/jsonc/board.jsonc /defaults~1v1/banner
build/jsonc add examples/jsonc/board.jsonc /display/brightness 0.5
build/jsonc add examples/jsonc/board.jsonc /display/lines/- '"M4"'
build/jsonc remove examples/jsonc/board.jsonc /schedule
```

A place is a JSON pointer. A `/` inside a key is written `~1`, a `~` is `~0`, and `-` is the end of an array.

## Patches and overlays

```sh
build/jsonc patch examples/jsonc/board.jsonc examples/jsonc/weekend.patch.json
build/jsonc merge examples/jsonc/board.jsonc examples/jsonc/night.jsonc > build/night.jsonc
build/jsonc diff examples/jsonc/board.jsonc build/night.jsonc --guard > build/plan.json
build/jsonc patch examples/jsonc/board.jsonc build/plan.json
```

`patch` applies a JSON Patch (RFC 6902) as a whole or not at all. `merge` lays one file over another (RFC 7386), where `null` deletes a key. `diff` writes the patch that turns one file into the other. With `--guard` it begins with a test that the file is still the one you compared.

## Find and export

```sh
build/jsonc find build/night.jsonc 225e-3
build/jsonc strict build/night.jsonc
```

`find` compares values, so `225e-3` finds `0.225`. Numbers are compared digit by digit and never rounded. `strict` prints JSON without comments and trailing commas for programs that need it.
