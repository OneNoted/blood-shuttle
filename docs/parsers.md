# Generated parsers

`shuttle emit` writes a parser as one Blood file. It has no dependencies and doesn't need the grammar when it runs.

```sh
shuttle emit examples/json.shuttle --name route --form program > build/route.blood
```

`--name` is the namespace. Give each parser in a package its own. `--form` is `library` by default. `program` adds a `main` that reads a file and prints its tree, `server` one that [talks to editors](servers.md).

## A whole package

```sh
mkdir -p build/route/src
echo 'Package { name: "route", entry: "route.main" }' > build/route/package.blood
shuttle emit examples/json.shuttle --name route --form program > build/route/src/route.blood
(cd build/route && blood run route.main -- ../../examples/manifest.json)
```

## Use the tree

```blood
pub fn calculate(source: str) -> f64 fails { syntax.Error } {
    let tree = syntax.parse(source)?
    let values: Vec<f64> = []
    for id in 0..tree.nodes.len() {
        values.push(match syntax.Case.of(tree, id) {
            .Add(a, _, b) => values[a] + values[b]
            .Number(token) => std.num.parse_f64(tree.text(token)) ?? 0.0
            _ => 0.0
        })
    }
    values[tree.root()]
}
```

- `parse(source)?` gives a `Tree` or fails with an `Error`. `error.report(path, source)` is the message with the line and a caret below it.
- `Case.of(tree, id)` has one case for each label of the grammar, with the numbers of the children. Tokens are `.Token(symbol)`. `_` stands for children you don't need, such as the operator. An alternative with `*`, `+` or a list has any number of children: walk them with `tree.children(id)`.
- `tree.text(id)` is the text of a node, and `tree.nodes[id]` has its `start` and `end` in bytes.
- Children have smaller numbers than their parents, so one loop visits the tree from the leaves up. A recursive function reads well too, but a line with 60,000 plus signs is a tree of that depth and overflows the stack.

[examples/calculator](../examples/calculator) is a complete program with 38 lines around its parser.

If you pass a slice of a string, write `parse(line[..n].clone())`. Blood refuses the slice itself today.

## Add more

`--with` adds features, separated by commas. Without it, a parser scans, parses and prints trees, and that is all.

| Feature | What you get |
| --- | --- |
| `complete` | `LANGUAGE.complete(source)?` lists what can follow a text, with a text to insert |
| `repair` | `LANGUAGE.repair(source, 3)?` finds the fewest token edits that make a text parse |
| `document` | `Document` keeps a text and its tree and reads only what an edit changed |
| `select` | `LANGUAGE.syntax(source)?`, then `select` and `rewrite` by [path](files.md#find-and-replace) |
| `format` | `LANGUAGE.format(source, style)?` with a [style](files.md#format) |
| `server` | `LANGUAGE.serve(style)`, a language server on standard input and output |
| `forest` | All readings of an ambiguous text, see [conflicts](conflicts.md#keep-all-readings). Not together with the others |

```blood
let document = syntax.Document.open(syntax.LANGUAGE, "12+;")
let _ = document.edit(syntax.LANGUAGE, syntax.Edit { start: 3, end: 3, text: "5" })?
let tree = document.tree(syntax.LANGUAGE)?
```

You can also feed tokens one at a time. Take them from `LANGUAGE.tokenize(source)?`, start with `Session {}`, call `session.feed(LANGUAGE, source, token)?` for each, and end with `session.finish(LANGUAGE, source)?`. A refused token leaves the session as it was.

## Size and speed

The parser for JSON has about 730 lines. The language itself takes 170 of them, and the rest is the same for every parser. The tables are constants that the compiler lays out, so nothing is built when the program starts. A JSON file of 7 MB becomes a tree in about 0.4 seconds with `shuttle parse`. A text can have up to 64 MiB, a tree up to 16,777,216 nodes.

`mise run emitted` checks, lints, builds and runs parsers of every form and compares their output with that of Shuttle.
