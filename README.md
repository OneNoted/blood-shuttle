# Shuttle

Generate standalone Blood parsers from a grammar. Build deterministic scanners, inspect LR conflicts and recover exact source spans from a parse tree.

| Goal | Start here |
| --- | --- |
| Try a language | [Offline explorer](#open-the-offline-explorer) · [Dimensional worksheet](#calculate-with-dimensions) · [JSONC migrations](#edit-commented-json) |
| Write a grammar | [Scanner](#first-scanner) · [Productions](#parse-a-file) · [EBNF](#ebnf-and-lists) · [Lexer modes](#nested-lexical-modes) |
| Debug it | [Conflicts](#resolve-conflicts) · [Ambiguity](#explore-ambiguity-before-resolving-conflicts) · [Coverage](#measure-and-extend-a-corpus) |
| Ship a parser | [Blood](#generate-a-blood-parser) · [Typed callbacks](#build-a-typed-consumer) · [WebAssembly](#parse-in-webassembly) · [Generalized parsing](#ship-a-standalone-generalized-parser) |
| Build editor tools | [Grammar server](#use-shuttle-in-an-editor) · [Input server](docs/servers.md) · [Source edits](#select-and-rewrite-syntax) · [Formatting](#format-inputs-with-the-grammar) |

## Build

Shuttle needs only the `blood` compiler. The tasks in [mise.toml](mise.toml) are shortcuts for longer commands.

```sh
blood build shuttle.main -o build/shuttle
build/shuttle --help
blood test
```

## Open the offline explorer

```sh
mise run explorer
```

Open **build/shuttle.html** directly in a modern browser. Edit the input, choose an example, click a token or tree node and play the parser trace. Use **States** to inspect LR decisions and **Grammar** to view source and sample coverage. The page runs locally with embedded WebAssembly and seven grammars.

To try a different language, choose **Open grammar** and pick a `.shuttle` file. The page compiles it.

The optional `mise run browser` check needs Node 20 or newer and Chromium. Set `CHROMIUM` to an alternate executable path if needed. The test saves desktop and mobile captures under `build/`.

## First scanner

Shuttle builds deterministic Unicode tokenizers. Try a short rehearsal cue.

```sh
build/shuttle check examples/pulse.shuttle
build/shuttle tokens examples/pulse.shuttle -t 'at 00:01 say "Stand by";'
build/shuttle tokens examples/pulse.shuttle examples/dawn.pulse --show all
```

The example starts with these declarations.

```text
%skip WS /[ \t\r\n]+/;
%skip COMMENT /#[^\n]*/;
%token AT "at";
%token FADE "fade";
```

Each declaration ends in a semicolon. Use ASCII identifiers and put each token’s literal or pattern on one line. A hash starts a comment outside a quoted literal or pattern. Token matches start at the current position. The longest prefix wins, with ties going to the first declaration. The keyword AT therefore wins for `at` while CHANNEL wins for `atlas`. A token must consume at least one character.

**tokens** prints each token with half-open UTF-8 byte offsets, its name and its text. It reads a file, `-` for standard input, or the text after `-t`. `--show all` includes skipped spans. Errors report one-based line and scalar column numbers and exit with status 2. File errors use status 1.

## Lexical patterns

- Use `|`, concatenation, parentheses, `*`, `+` and `?`. Dot matches one Unicode scalar except LF. Pattern whitespace is significant.
- Brackets group scalars and ranges. A leading caret negates the class. Escape a delimiter as `\/`, or use a quoted literal for operator text.
- The shorthand classes `\d`, `\s` and `\w` use ASCII definitions. Their uppercase forms are complements. Use `\x41` for two hex digits or `\u{1f342}` for a Unicode scalar.
- Backreferences, assertions and lazy repetition are unsupported. For a keyword pattern followed by a general identifier token, check the warnings from **check** to catch unreachable declarations.

## Limits and checks

A grammar can occupy 1 MiB with at most 512 token declarations. Thompson construction accepts at most 8,192 states and subset construction allows up to 4,096 DFA states. The scanner accepts 4 MiB and 262,144 output tokens, with a work limit for excessive unsuccessful lookahead. JSON token output is capped at 32 MiB.

The tests simulate the NFA directly to check the DFA transition tables.

## Parse a file

A grammar can contain productions and a `%start` directive. The first production is the default start. Refer to a token or production by name, or quote the literal spelling. Shuttle reuses explicit literal tokens. Other literals become implicit tokens with priority over the general scanner rules. Use `%empty` to mark an empty alternative. Label an alternative with `@name` to distinguish its reductions from others in the same production.

```text
%skip WS /\s+/;
%token N /\d+/;
%start sum;
sum: sum "+" atom @add | atom;
atom: N @number | "(" sum ")" @group;
```

```sh
build/shuttle parse examples/pulse.shuttle examples/dawn.pulse
build/shuttle parse examples/pulse.shuttle examples/dawn.pulse --show json
build/shuttle parse examples/arithmetic.shuttle -t '1 + 2 * 3;'
build/shuttle sets examples/arithmetic.shuttle
build/shuttle states examples/ambiguous.shuttle
```

- **parse** prints an outline with skipped text omitted. `--show json` produces a JSON document with a root index and a postorder array named `nodes`, and `--show quiet` only checks the input. A terminal has rule zero and carries the matched text. Reductions have a production number starting at one and an optional label. All child indices precede the parent. Empty productions point to the lookahead or EOF. A nonempty span starts at the first consumed token and ends immediately after the last.
- **check** validates grammar references and productivity, warns about unreachable productions, builds the selected LR table and fails on conflicts. **sets** returns nullable, FIRST and FOLLOW facts. **states** lists dotted productions, actions and unresolved alternatives. In reports `$` denotes EOF and a viable prefix describes the path to the conflicted state in grammar symbols.
- A parser accepts up to 2,048 alternatives with at most 256 symbols each, 4,096 states, 131,072 LR items and 524,288 tree nodes. Reports and tables also have work and output limits. Scanning precedes parsing, so a lexical error later in a file can appear before a syntax error.

## Choose a parser

SLR remains the default. Write `%parser lalr;` for direct LALR lookahead propagation or `%parser lr1;` to keep distinct canonical LR(1) contexts. `%parser slr;` selects the default explicitly. Start with **compare** to see how the strategies differ for your grammar.

```sh
build/shuttle compare examples/assign.shuttle
build/shuttle parse examples/assign.shuttle -t '**slot = *temp'
build/shuttle states examples/split.shuttle
build/shuttle states examples/split.shuttle --json
```

**compare** prints one row per strategy. Conflicts count unresolved state/token pairs. A shift with multiple competing reductions counts once as shift/reduce. **states** `--json` prints the selected automaton even when conflicts prevent execution.

With GNU Bison 3.8 and Python installed, `mise run bison` checks twenty LR tables against the XML output from Bison. This optional comparison includes ambiguous grammars. See [0.3.0](docs/releases/v0.3.0.md) for worked examples.

## Generate a Blood parser

The generated source is one Blood file without dependencies. The grammar file is unnecessary at runtime.

```sh
mkdir -p build/route/src
echo 'Package { name: "route", entry: "route.main" }' > build/route/package.blood
build/shuttle emit examples/json.shuttle --name route --form program > build/route/src/route.blood
cd build/route
blood run route.main -- ../../examples/manifest.json
```

`--form library` is the default and leaves out `main`. Use a different `--name` for each parser in a package. `--with` adds `complete`, `repair`, `document`, `select`, `format` or `server`. [calculator](examples/calculator) is a small program around a generated library, and `mise run emitted` checks, lints and builds every form.

```blood
fn value(tree: syntax.Tree, id: u64) -> f64 {
    match syntax.Case.of(tree, id) {
        .Add(a, _, b) => value(tree, a) + value(tree, b)
        .Number(token) => std.num.parse_f64(tree.text(token)) ?? 0.0
        _ => 0.0
    }
}
```

`parse(source)?` returns a `Tree`. `Case.of(tree, id)` turns a node into one variant for each label of the grammar, with the numbers of its children. A failure is an `Error` with `at` and `reason`; `error.report(path, source)` shows the line with a caret. `LANGUAGE` holds the scanner and the table for everything else, such as `LANGUAGE.tokenize(source)?`.

## Resolve conflicts

```sh
build/shuttle conflicts examples/ambiguous.shuttle
build/shuttle states examples/operators.shuttle
build/shuttle parse examples/operators.shuttle -t '2**-3**2'
```

**conflicts** shows for each conflict the symbols before it and a shortest text that reaches it.

Use precedence declarations from weakest to strongest. Put tokens at the same level on one line, as in `%left Plus Minus;`. A production takes the level of its rightmost terminal, even if unranked. Override it with `%prec Unary` before the optional label. A name declared solely as an override marker creates no token. Quote literals already used by the grammar or declared as tokens.

The higher level wins in a shift/reduce pair. A tie uses `%left` to reduce, `%right` to shift or `%nonassoc` to reject. `%precedence` assigns a level and leaves ties unresolved. Unranked pairs and groups of three or more choices remain conflicts. **states** explains these decisions. In **compare**, `rejected` counts the deliberately disabled subset of `resolved` cells.

## EBNF and lists

```text
service: "route" Code ("daily" | "weekdays" | "weekends") "{" departure+ "}" @route;
departure: Time Name ("connect" "[" %list1(Code, ",", trailing) "]")?
           ("bike" | "cafe" | "ramp")* ";" @stop;
```

- Parentheses group alternatives. Use `?` for optional, `*` for zero or more, `+` for one or more. A postfix operand must consume input. Groups may have labels on individual alternatives.
- `%list(item, separator)` accepts zero or more entries. `%list1` requires one or more. A third argument `trailing` allows one final separator after an item. Use symbols or groups for both operands. Neither may be nullable.
- **expand** prints an equivalent plain grammar, giving private helpers and implicit literals usable names. Precedence follows the last terminal in the expanded production. Use explicit `%prec` when you need the outer rule to inherit a particular level.
- Trees never show helpers or anonymous groups. They keep labels on groups, named productions and punctuation.
- Each helper counts against the 512 nonterminal and 2,048 alternative limits. Groups and list syntax nest up to 32 levels.

```sh
build/shuttle expand examples/ferry.shuttle
build/shuttle parse examples/ferry.shuttle examples/strait.ferry
```

[Shuttle 0.6.0](docs/releases/v0.6.0.md) walks through the schedule example.

## Build the grammar reader

Shuttle reads its own language with a parser that it wrote from [shuttle.shuttle](examples/shuttle.shuttle). `sh generate.sh` writes [parser.blood](engine/notation/parser.blood) and the parsers of the examples again. A test fails when a checked-in parser differs from its grammar.

```sh
build/shuttle parse examples/shuttle.shuttle examples/pulse.shuttle
sh generate.sh
```

## Push tokens and suggest completions

```sh
build/shuttle complete examples/pulse.shuttle -t 'at 12:00 '
```

**complete** expects a prefix ending at a token boundary and prints what can follow, with a text that scans in this place.

In generated libraries, start with `Session {}` and call `session.feed(LANGUAGE, source, token)?` for each visible token of `LANGUAGE.tokenize(source)?`. `LANGUAGE.expected(session.states)?` returns the allowed terminals including zero for the end of input. `session.finish(LANGUAGE, source)?` returns the tree. A refused token leaves the session as it was.

## Repair syntax

```sh
build/shuttle repair examples/json.shuttle -t '{"é": [1 2]}'
build/shuttle repair examples/pulse.shuttle -t 'at 12:00 say "Go"'
```

**repair** prints the corrected text to standard output and says on standard error what it inserted, replaced or removed. It looks for the fewest token edits, at most three unless `--edits` says otherwise, and up to four. A correction is a syntactic suggestion. Check its meaning before using it. A library with `--with repair` offers `LANGUAGE.repair(source, 3)?`.

## Compose and inspect scanners

```text
%fragment Pair /[0-9]{2}/;
%fragment Hour /[01][0-9]|2[0-3]/;
%token Time /{Hour}:[0-5][0-9]/;
%token Year /{Pair}{2}/;
```

A `%fragment` names a pattern or quoted literal. Use `{Name}` as a single regex atom outside brackets. Forward references work. Fragment names are separate from token names and do not produce tokens. Recursive expansion is an error. Individual fragments can match empty strings if every complete token consumes input.

Counts `{m}`, `{m,n}` and `{m,}` repeat the preceding atom or group. Use unsigned decimal counts up to 1,024. Escape braces to match them literally. Up to 256 named fragments fit in a grammar, with 64 combined nesting levels for groups and references. Copies still count toward NFA limits.

```sh
build/shuttle scanner examples/observations.shuttle
build/shuttle tokens examples/observations.shuttle examples/estuary.obs --show trace
```

**scanner** lists the tokens with an example of each and the states with their transitions. `--show trace` lists the states the scanner went through for each token.

## Nested lexical modes

A token can change which declarations participate in the next match. Try [postcard.shuttle](examples/postcard/postcard.shuttle), which recognizes nested templates, escapes and nested comments.

```sh
build/shuttle parse examples/postcard/postcard.shuttle examples/postcard/greeting.card
build/shuttle scanner examples/postcard/postcard.shuttle
```

```text
%token Left "{" %push Code;
%token Text /[^{]+/;
%mode Code;
%token Id /[a-z]+/;
%token Right "}" %pop;
page: (Text | Left Id Right)*;
```

The scanner begins in **INITIAL**. Each `%mode Name;` selects a section until the next mode declaration. You can reopen any section, including INITIAL. After committing a match, `%push Name` saves the current mode, `%pop` restores it and `%switch Name` replaces it in place. These actions also apply to skipped tokens. A complete file must finish in INITIAL at the original stack depth.

Use distinct token names across sections. Refer to a non-INITIAL token by name in a production. Quoted grammar literals bind in INITIAL, even when another section is active. Regex fragments are global. The compiler allows 32 modes and runtime nesting of 64 frames including the root. See [0.11.0](docs/releases/v0.11.0.md) for mode analysis and completion behavior.

## Build a typed consumer

[Postcard](examples/postcard) is a template language on top of a generated parser.

```sh
blood run postcard.main -- examples/postcard/greeting.card traveler.name=Sam desk=B departure=08:30 port=Skagen route=North
```

Fields take literal `name=value` bindings, including dotted names. The last occurrence wins. `{{cabin ?? "see desk {{desk}}"}}` selects the fallback only for an absent field. Quoted strings support escaped double quotes, backslashes and opening braces. The filters are `trim`, `upper`, `lower` and `json`. Missing fields in unused fallback strings are harmless. Invalid filters always fail because all subtrees are evaluated. Filters have a 4 MiB result limit and the example budgets 16 MiB across substitutions, joined text and transformations.

## Measure and extend a corpus

```sh
build/shuttle coverage examples/ferry.shuttle examples/strait.ferry
build/shuttle samples examples/ferry.shuttle
build/shuttle samples examples/ferry.shuttle examples/strait.ferry --suite
```

**coverage** counts the tokens, rules, states and actions that a set of files uses, and names what they miss. **samples** prints a shortest text for every rule that the given files do not use. `--suite` prints a small set of texts that covers the same rules.

## Edit a live document

A library with `--with document` keeps a text and its tree through edits and reads again only what changed.

```blood
let document = syntax.Document.open(syntax.LANGUAGE, "12+;")
let _ = document.edit(syntax.LANGUAGE, syntax.Edit { start: 3, end: 3, text: "5" })?
let tree = document.tree(syntax.LANGUAGE)?
```

## Parse in WebAssembly

```sh
mise run wasm
```

The library has no imports. Use [web/runtime.mjs](web/runtime.mjs) in Node or in a browser.

```js
import {readFileSync} from "node:fs"
import {Shuttle} from "./web/runtime.mjs"

const shuttle = new Shuttle(readFileSync("build/shuttle.wasm"))
const grammar = shuttle.describe(readFileSync("examples/operators.shuttle","utf8"))
const result = shuttle.parse(grammar,"24/(3+5)")
console.log(result.tree, result.steps, result.expected)
```

See the [exports](docs/wasm.md).

## Navigate grammar source

```sh
build/shuttle rename examples/operators.shuttle token N Number > build/renamed.shuttle
build/shuttle check build/renamed.shuttle
```

**rename** writes the full rewritten grammar to stdout. Use a separate output file. Kinds are `token`, `skip`, `production`, `precedence`, `fragment`, `mode` and `label`. The first four share the `symbol` namespace. Only identifier occurrences change. A renamed label also renames its variant in the generated `Case`.

## Use Shuttle in an editor

`build/shuttle serve` is a language server for `*.shuttle` files over standard input and output. A minimal Neovim 0.11+ setup follows.

```lua
vim.filetype.add({ extension = { shuttle = 'shuttle' } })
vim.lsp.config('shuttle', {
  cmd = { '/absolute/path/to/blood-shuttle/build/shuttle', 'serve' },
  filetypes = { 'shuttle' },
  root_markers = { '.git' },
  workspace_required = false,
})
vim.lsp.enable('shuttle')
```

Open `examples/operators.shuttle`, hover on N, follow a reference and rename N to Number. The declaration and its use update together. Enter an unresolved symbol and the editor reports its location.

The server accepts incremental UTF-16 changes. It indexes up to eight 64 KiB buffers per process. Diagnostics cover grammar syntax and missing names. Run `build/shuttle check GRAMMAR` for the full parser analysis.

```sh
mise run neovim
```

This test needs Neovim 0.11 or newer and leaves the examples as they are.

## Format and complete grammars

```sh
build/shuttle format examples/operators.shuttle
```

The command prints a formatted grammar to stdout. Redirect to a different file to keep the input intact.

The language server offers formatting, code folding, semantic highlighting and grammar completion. For example, enter `%parser l` to see the LR choices. In a partially written rule, type `%li` for the separated list forms. Identifier suggestions use visible declarations and distinguish modes, tokens, productions and callbacks. See [0.19.0](docs/releases/v0.19.0.md) for examples and limits.

## Compare and compact scanners

```sh
build/shuttle diff-lexer examples/operators.shuttle examples/arithmetic.shuttle
```

**diff-lexer** compares token names, skip flags and mode actions at every possible match length, from every mode, and prints a shortest text that the two grammars split differently. Emitted parsers always contain the smallest scanner.

## Explore ambiguity before resolving conflicts

```sh
build/shuttle ambiguity examples/readings/attachment.shuttle examples/readings/platform.txt
build/shuttle readings examples/readings/attachment.shuttle examples/readings/platform.txt
build/shuttle readings examples/readings/attachment.shuttle examples/readings/platform.txt --rank 4
```

The example sentence has five syntactic readings. These commands use the same scanner and grammar with an independent Earley parser. They accept conflicting productions and ignore LR precedence choices. **ambiguity** counts the readings and shows where they part. **readings** prints them as trees, and `--rank` prints a single one by its number.

## Rank competing parses

```sh
build/shuttle readings examples/readings/attachment.shuttle examples/readings/platform.txt --costs examples/readings/attach-to-verb.json
build/shuttle readings examples/readings/attachment.shuttle examples/readings/platform.txt --costs examples/readings/attach-to-noun.json --limit 1
```

**readings** prints the cheapest trees first. Each label can carry a nonnegative integer cost, charged once per occurrence. Unlisted labels cost zero. Smaller trees win ties.

## Ship a standalone generalized parser

```sh
build/shuttle emit examples/readings/attachment.shuttle --name sentence --with forest > build/sentence.blood
blood run readings.main -- examples/readings/platform.txt examples/readings/attach-to-noun.json
```

The parser needs no table and accepts conflicting productions. Its `read(source, penalties, limit)?` returns the cheapest readings. [readings](examples/readings) is a program around it.

## Calculate with dimensions

```sh
blood run worksheet.main -- examples/worksheet/crossing.sheet
blood run worksheet.main -- --expr "24 [V] * 7 [Ah] as [Wh]"
blood run worksheet.main -- --json examples/worksheet/crossing.sheet
```

The [worksheet](examples/worksheet) is a complete language built with a generated LALR parser. The sample [ferry crossing](examples/worksheet/crossing.sheet) combines distances, speed and electrical energy. The one-line expression above returns 168 Wh. See the [worksheet guide](docs/worksheet.md) for units, functions and a standalone build.

## Select and rewrite syntax

```sh
build/shuttle select examples/json.shuttle examples/manifest.json '@entry/@number/Number'
build/shuttle select examples/json.shuttle examples/manifest.json '@entry/@number/Number' --replace 7
```

A library with `--with select` offers `Syntax.select` and `Syntax.rewrite`. Use a slash for a direct child and two for a descendant. A single leading slash anchors the root. Match names, `@labels`, `*`, `:leaf` or `:branch`. Append a zero-based child ordinal like `*[2]` to filter by position. `--replace` prints the file with every match replaced and refuses a result that does not parse.

## Edit commented JSON

```sh
blood run jsonc.main -- paths examples/jsonc/board.jsonc
blood run jsonc.main -- get examples/jsonc/board.jsonc /defaults~1v1/banner
blood run jsonc.main -- patch examples/jsonc/board.jsonc examples/jsonc/weekend.patch.json
```

This [program](examples/jsonc) uses the [JSONC grammar](examples/jsonc/jsonc.shuttle) and keeps comments. Files stay untouched. Successful commands write to stdout.

## Compare and merge JSONC configurations

```sh
blood run jsonc.main -- merge examples/jsonc/board.jsonc examples/jsonc/night.jsonc > build/night.jsonc
blood run jsonc.main -- diff examples/jsonc/board.jsonc build/night.jsonc --guard > build/plan.json
blood run jsonc.main -- patch examples/jsonc/board.jsonc build/plan.json
blood run jsonc.main -- strict build/night.jsonc
blood run jsonc.main -- find build/night.jsonc 225e-3
```

`--guard` adds a test of the source to the plan. Array alignment keeps common values and leaves their comments intact.

## Format inputs with the grammar

```sh
build/shuttle layout examples/jsonc/jsonc.shuttle examples/jsonc/board.jsonc examples/jsonc/jsonc.layout.json
build/shuttle layout examples/worksheet/worksheet.shuttle examples/worksheet/crossing.sheet examples/worksheet/worksheet.layout.json
```

[Formatting policies](docs/releases/v0.28.0.md) choose which labeled groups can wrap and which skipped tokens end lines. `emit --style` builds the policy into a generated parser. Use `--check` for a nonzero exit on unformatted files.

## Generate an editor service

```sh
build/shuttle serve examples/jsonc/jsonc.shuttle --style examples/jsonc/jsonc.layout.json
mise run neovim
```

The [editor guide](docs/servers.md) walks through a standalone JSONC language server and building another for the worksheet grammar. Use `serve GRAMMAR --style STYLE.json` during development, then `emit --form server --style STYLE.json` for a server of its own. The generated service supports diagnostics, completion, hover, selection expansion, folding, policy-driven formatting and verified quick fixes. The final example requires Neovim 0.11 or later.
