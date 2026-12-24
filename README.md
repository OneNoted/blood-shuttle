# Shuttle

A parser generator that shows how your grammar reads. Write the rules of a language and get its parse trees, its conflicts explained, its syntax errors repaired, and a finished LALR, SLR or LR(1) parser in one file.

**[Try it in the browser](https://onenoted.github.io/blood-shuttle/)** | [Guides](#guides) | [Releases](https://github.com/OneNoted/blood-shuttle/releases/latest) | [![CI](https://github.com/OneNoted/blood-shuttle/actions/workflows/ci.yml/badge.svg)](https://github.com/OneNoted/blood-shuttle/actions/workflows/ci.yml)

[![The line 8 + 4 * (7 - 2) in large letters. Threads run from each letter to ribbons named number, subtract, group, multiply and add. Beside it is the grammar.](site/loom.webp)](https://onenoted.github.io/blood-shuttle/)

Each ribbon is a rule, and it lies under the text that it read. Swap the two `%left` lines in the browser and `8 + 4` comes first.

## What you can do

- **Find out why a grammar is ambiguous.** `shuttle conflicts` prints the shortest text that reaches each conflict, and the page shows both trees. See [conflicts](docs/conflicts.md).
- **Take a parser with you.** `shuttle emit` writes one Blood file without dependencies, with an enum case for each label of your grammar. See [generated parsers](docs/parsers.md).
- **Repair, search and format files** in any language you have a grammar for: `shuttle repair`, `select` and `layout`. See [files](docs/files.md).
- **Give your language an editor.** `shuttle emit --form server` writes a language server with completion, hover, folding and quick fixes. See [language servers](docs/servers.md).
- **Step through an LR parser** in the [explorer](https://onenoted.github.io/blood-shuttle/explorer/), with its stack, its states and every choice it had.
- **Use a grammar from JavaScript.** The engine is a WebAssembly file without imports. See [web pages](docs/wasm.md).

## Install

The browser version needs nothing. For the terminal, take a program from the [latest release](https://github.com/OneNoted/blood-shuttle/releases/latest): `shuttle-linux-x86_64.tar.gz`, `shuttle-linux-arm64.tar.gz` or `shuttle-macos-arm64.tar.gz`.

Or build it. You need Clang and [Blood](https://blood-lang.org), and nothing else:

```sh
curl -fsSLO https://github.com/anomalyco/blood/raw/HEAD/tools/install/install.sh && sh install.sh
export PATH="$HOME/.blood/bin:$PATH"
git clone https://github.com/OneNoted/blood-shuttle
cd blood-shuttle
mkdir -p build && blood build -o build/shuttle
export PATH="$PWD/build:$PATH"
```

## A first session

This is [operators.shuttle](examples/operators.shuttle) without its token list. Later lines bind tighter:

```text
%nonassoc Less;
%left Plus Minus;
%left Star Divide;
%precedence Unary;
%right Power;

expr: expr Less expr @lt
    | expr Plus expr @add
    | expr Minus expr @sub
    | expr Star expr @mul
    | expr Divide expr @div
    | expr Power expr @pow
    | Minus expr %prec Unary @neg
    | Open expr Close @group
    | N @number;
```

```console
$ shuttle parse examples/operators.shuttle -t "1 + 2 * 3"
expr @add  0..9
  expr @number  0..1
    N "1"  0..1
  Plus "+"  2..3
  expr @mul  4..9
    expr @number  4..5
      N "2"  4..5
    Star "*"  6..7
    expr @number  8..9
      N "3"  8..9
```

Write its parser, and build the [calculator](examples/calculator/main.blood) around it. The calculator has 38 lines:

```console
$ shuttle emit examples/operators.shuttle --name calculator.syntax > examples/calculator/syntax.blood
$ blood build calculator.main -o build/calculator
ok: built calculator.main -> build/calculator
$ calculator "2 ** 3 ** 2 - 4"
508.0
$ calculator "8 +* 2"
input:1:4: unexpected Star "*", expected N, Minus, Open
  8 +* 2
     ^
```

A mistake in a file is often one token. Shuttle finds the fewest that fix it:

```console
$ shuttle repair examples/json.shuttle -t '{"dock": [1 2]}'
<text>:1:12: insert ","
{"dock": [1, 2]}
```

## Guides

[Writing a grammar](docs/grammars.md), [conflicts and ambiguity](docs/conflicts.md), [generated parsers](docs/parsers.md), [files](docs/files.md), [language servers](docs/servers.md), [web pages](docs/wasm.md), [changes](CHANGELOG.md)

Languages made with Shuttle: [worksheets that calculate with units](docs/worksheet.md), [an editor for JSON with comments](docs/jsonc.md), [templates](docs/postcard.md), and [five readings of one English sentence](examples/readings).

## How it works

Shuttle is written in [Blood](https://blood-lang.org). Tokens become one automaton, rules an LR table. A generated parser holds both as constants that the compiler lays out, so nothing is built when it starts. The code that runs them, in `engine/runtime`, is the same code that Shuttle runs itself. It even reads your grammar with a parser it wrote from [shuttle.shuttle](examples/shuttle.shuttle).

| Folder | Contents |
| --- | --- |
| [engine/grammar](engine/grammar), [engine/lexer](engine/lexer), [engine/lr](engine/lr) | From a grammar to a scanner and a table |
| [engine/runtime](engine/runtime) | Scan, parse, repair, select and format. This part is copied into generated parsers |
| [engine/emit](engine/emit) | Write a parser as Blood code |
| [engine/study](engine/study) | Conflicts, coverage and samples |
| [cli](cli), [wasm](wasm), [web](web), [site](site) | Command line, WebAssembly library, explorer, page |

`mise run test` runs the tests, among them random grammars against a slow, simple definition. `mise run bison` compares 20 automata with GNU Bison, state by state.

## Limits

- Generated parsers are Blood code. For other languages there is only the WebAssembly library.
- Table parsers look one token ahead. `emit --with forest` has no such limit, but it is slower and stops at 4,096 tokens.
- Token patterns have no look-around, no back-references and no lazy repetition.
- Children in a generated enum are plain numbers of nodes, so the compiler can't tell two of them apart.
- Blood is pre-alpha, and so is this.

## Close relatives

[Spruce](https://github.com/OneNoted/blood-spruce) is a scripting language whose debugger runs backwards. [Quarry](https://github.com/OneNoted/blood-quarry) parses SQL and runs it on CSV files. [Hearth](https://github.com/OneNoted/blood-hearth) steps through WebAssembly the way the explorer steps through a parse. They all belong to a [collection of programs in Blood](https://github.com/OneNoted/blood-transfusions-boogaloo).
