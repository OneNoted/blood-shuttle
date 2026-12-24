# Repair, search and format files

With a grammar, Shuttle can work on any file in that language. All commands print the result and leave your file alone.

Where a command reads a file, `-` means standard input, and `-t TEXT` gives the text itself (`select` and `layout` take files only). Exit codes are 0 for success, 1 for a missing file or one that needs formatting, and 2 for a wrong grammar, a wrong input or a wrong option.

## Look at it

```sh
shuttle tokens examples/pulse.shuttle examples/dawn.pulse
shuttle parse examples/pulse.shuttle examples/dawn.pulse
shuttle parse examples/pulse.shuttle examples/dawn.pulse --show json
shuttle complete examples/pulse.shuttle -t 'at 12:00 '
```

`parse --show quiet` prints nothing and only checks. In JSON, `nodes` has the children before their parents. Rule 0 marks a token. Places are byte offsets, and the end is not included.

## Repair

```sh
shuttle repair examples/json.shuttle -t '{"dock": [1 2]}'
```

```text
<text>:1:12: insert ","
{"dock": [1, 2]}
```

The text goes to standard output and what changed to standard error. Shuttle looks for the fewest tokens to insert, replace or remove, up to three, or as many as `--edits` allows, up to four. It parses the result before it prints it. The result is correct syntax, not necessarily what you meant.

## Find and replace

A path goes from node to node, like a folder path: `/` for a child, `//` for anything below. A step is a rule or token name, a `@label`, `*`, `:leaf` or `:branch`. `*[2]` is the third child. A `/` at the front means the root.

```sh
shuttle select examples/json.shuttle examples/manifest.json '@entry/@number/Number'
shuttle select examples/json.shuttle examples/manifest.json '@entry/@number/Number' --replace 7
```

`--replace` prints the file with each match replaced. Everything else, comments and spaces included, stays as it was. If the result does not parse, you get an error and no output.

## Format

A style says which labeled rules may break over several lines. Everything else follows from the grammar.

```sh
shuttle layout examples/jsonc/jsonc.shuttle examples/jsonc/board.jsonc examples/jsonc/jsonc.layout.json
shuttle layout examples/jsonc/jsonc.shuttle examples/jsonc/night.jsonc examples/jsonc/jsonc.layout.json --check || echo "needs formatting"
```

| Field | Meaning |
| --- | --- |
| `width`, `indent` | Longest line (8 to 512) and spaces per level (1 to 8) |
| `groups` | Rules that break when they don't fit: the `label`, which child opens the group, and the `separator` after which lines break |
| `rows` | Labels of rules that end a line, such as statements |
| `lines` | Skipped tokens that end a line, such as line comments |
| `prefixes` | Labels whose first token stays close to the next, such as a minus sign |
| `left`, `right` | Tokens without a space before or after them |

[jsonc.layout.json](../examples/jsonc/jsonc.layout.json) and [worksheet.layout.json](../examples/worksheet/worksheet.layout.json) are complete styles. The formatter scans its own output and refuses a style that would join two words or lose a comment. With `emit --style` the style becomes part of a generated parser.
