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

Install [mise](https://mise.jdx.dev/) and review [mise.toml](mise.toml). Mise builds the pinned [Transfusion](https://github.com/AfkaraLP/transfusion) interpreter once and shares it between projects.

```sh
mise trust
mise install
mise run test
mise run run -- --help
```

## Open the offline explorer

```sh
mise run explorer
```

Open **build/shuttle.html** directly in a modern browser. Edit the input, choose an example, click a token or tree node and play the parser trace. Use **States** to inspect LR decisions and **Grammar** to view source and sample coverage. The page runs locally with embedded WebAssembly and seven grammars.

To try a different language, use `mise run run -- explore my.shuttle > my.json` and choose **Open bundle**. The browser edits input text. Recompile grammar source with the CLI after changing it. The [explorer guide](docs/releases/v0.16.0.md) covers suggestions and limits.

The optional `mise run browser` check needs Node 20 or newer and Chromium. Set `CHROMIUM` to an alternate executable path if needed. The test saves desktop and mobile captures under `build/`.

## First scanner

Shuttle builds deterministic Unicode tokenizers. Try a short rehearsal cue.

```sh
mise run demo
mise run run -- check examples/pulse.shuttle
mise run run -- scan examples/pulse.shuttle 'at 00:01 say "Stand by";'
mise run run -- all examples/pulse.shuttle examples/dawn.pulse
mise run oracle
```

The example starts with these declarations.

```text
%skip WS /[ \t\r\n]+/;
%skip COMMENT /#[^\n]*/;
%token AT "at";
%token FADE "fade";
```

Each declaration ends in a semicolon. Use ASCII identifiers and put each token’s literal or pattern on one line. A hash starts a comment outside a quoted literal or pattern. Token matches start at the current position. The longest prefix wins, with ties going to the first declaration. The keyword AT therefore wins for `at` while CHANNEL wins for `atlas`. A token must consume at least one character.

Use **lex** for a file and **scan** for a command-line string. Both return JSON objects with a tag, matched text and half-open UTF-8 byte offsets. **all** includes skipped spans for lossless processing. **words** inspects the grammar file itself. Errors report one-based line and scalar column numbers and exit with status 2. File errors use status 1.

## Lexical patterns

- Use `|`, concatenation, parentheses, `*`, `+` and `?`. Dot matches one Unicode scalar except LF. Pattern whitespace is significant.
- Brackets group scalars and ranges. A leading caret negates the class. Escape a delimiter as `\/`, or use a quoted literal for operator text.
- The shorthand classes `\d`, `\s` and `\w` use ASCII definitions. Their uppercase forms are complements. Use `\x41` for two hex digits or `\u{1f342}` for a Unicode scalar.
- Backreferences, assertions and lazy repetition are unsupported. For a keyword pattern followed by a general identifier token, check the warnings from **check** to catch unreachable declarations.

## Limits and checks

A grammar can occupy 1 MiB with at most 512 token declarations. Thompson construction accepts at most 8,192 states and subset construction allows up to 4,096 DFA states. The scanner accepts 4 MiB and 262,144 output tokens, with a work limit for excessive unsuccessful lookahead. JSON token output is capped at 32 MiB.

Run `mise run oracle` for an independent comparison with exhaustive prefix matching in Python. Native tests also simulate the NFA directly to check the DFA transition tables.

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
mise run run -- tree examples/pulse.shuttle examples/dawn.pulse
mise run run -- parse examples/pulse.shuttle examples/dawn.pulse
mise run run -- parse-text examples/arithmetic.shuttle '1 + 2 * 3;'
mise run run -- sets examples/arithmetic.shuttle
mise run run -- states examples/ambiguous.shuttle
mise run parse
```

- **tree** prints an outline with skipped text omitted. **parse** and **parse-text** produce a JSON document with a root index and a postorder array named `nodes`. A terminal has rule zero and carries the matched text. Reductions have a production number starting at one and an optional label. All child indices precede the parent. Empty productions point to the lookahead or EOF. A nonempty span starts at the first consumed token and ends immediately after the last.
- **check** validates grammar references and productivity, warns about unreachable productions, builds the selected LR table and fails on conflicts. **sets** returns nullable, FIRST and FOLLOW facts. **states** lists dotted productions, actions and unresolved alternatives. In reports `$` denotes EOF and a viable prefix describes the path to the conflicted state in grammar symbols.
- A parser accepts up to 2,048 alternatives with at most 256 symbols each, 4,096 states, 131,072 LR items and 524,288 tree nodes. Reports and tables also have work and output limits. Scanning precedes parsing, so a lexical error later in a file can appear before a syntax error.
- **mise run parse** compares arithmetic trees with Python’s AST and checks syntax failures and conflicts. See [the release notes](docs/releases/v0.2.0.md) for a walkthrough.

## Choose a parser

SLR remains the default. Write `%parser lalr;` for direct LALR lookahead propagation or `%parser lr1;` to keep distinct canonical LR(1) contexts. `%parser slr;` selects the default explicitly. Start with **compare** to see how the strategies differ for your grammar.

```sh
mise run run -- compare examples/assign.shuttle
mise run run -- parse-text examples/assign.shuttle '**slot = *temp'
mise run run -- states examples/split.shuttle
mise run run -- automaton examples/split.shuttle
```

**compare** returns one JSON object per strategy in a single array. Check `error` before using its counts. Conflicts count unresolved state/token pairs. A shift with multiple competing reductions counts once as shift/reduce. **automaton** exports the selected parser as versioned JSON even when conflicts prevent execution.

In version 1 the arrays `symbols`, `rules` and `states` are indexed by ID. Symbol zero is EOF. Symbols below `terminals` are terminals. Rule zero is the augmented start. State zero is initial. A dotted item records a rule ID, the number of symbols already recognized and its lookahead IDs (empty for SLR). Actions have a symbol and operation. The target represents a state for shift and goto, a rule for reduce and zero for accept. Unresolved cells appear separately as conflicts with competing choices.

With GNU Bison 3.8 installed, `mise run automata` checks twenty LR tables against the XML output from Bison. This optional comparison includes ambiguous grammars. See [0.3.0](docs/releases/v0.3.0.md) for worked examples.

## Generate a Blood parser

Run the emitter from this repository root so it can read the shared Blood runtime files. The generated source is self-contained and deterministic. The grammar file is unnecessary at runtime.

```sh
mkdir -p build/route/src
sed 's/shuttle.main/parser.main/' package.blood > build/route/package.blood
mise run run -- emit-cli examples/json.shuttle > build/route/src/parser.blood
mise exec -- sh -c 'cd build/route && transfusion check && transfusion run -- validate ../../examples/manifest.json'
mise run generated
```

The generated entry point `parser.main` accepts `lex`, `all`, `scan-trace`, `parse`, `tree`, `flat`, `trace`, `complete`, `repair` or `validate` followed by a filename. For library use, omit the CLI by running `mise run run -- emit examples/pulse.shuttle > build/pulse.blood`. Place that file under your own package’s source directory. Use a distinct `--namespace NAME` for each generated parser sharing a package.

```blood
namespace cues

pub fn announcements(p: parser.Parser, input: str) -> Vec<str> fails { parser.Problem } {
    let tree = parser.parse(p,input)?
    let messages: Vec<str> = []
    for node in tree.nodes {
        if p.grammar.rules[node.rule].label == "say" {
            let text = tree.nodes[node.children[3]]
            messages.push(input[text.start..text.end])
        }
    }
    messages
}
```

Initialize `let p = parser.load()?` once and pass it to the function above. The returned slices include the quotes. Use `parser.tokenize(p.lexer,input,true)?` to include trivia. A `parser.Problem` has fields `at` and `why`. `parser.diagnostic(path,input,problem)` formats a caret report. The generated code uses the same runtime as the CLI. [0.4.0](docs/releases/v0.4.0.md) describes the format and tests.

## Resolve conflicts

```sh
mise run run -- examples examples/ambiguous.shuttle
mise run run -- states examples/operators.shuttle
mise run run -- parse-text examples/operators.shuttle '2**-3**2'
mise run precedence
```

**examples** searches parser stacks breadth first. Each conflict includes a symbolic prefix, its lookahead, and an `input` when `verified` is true. That string reaches the conflict, including the lookahead, and can be an incomplete sentence. When `reached` is true but `verified` is false, no tested token spelling and gap combination worked. Search never guesses through another conflict. Check the top-level `limited` flag before interpreting a missing result.

Use precedence declarations from weakest to strongest. Put tokens at the same level on one line, as in `%left Plus Minus;`. A production takes the level of its rightmost terminal, even if unranked. Override it with `%prec Unary` before the optional label. A name declared solely as an override marker creates no token. Quote literals already used by the grammar or declared as tokens.

The higher level wins in a shift/reduce pair. A tie uses `%left` to reduce, `%right` to shift or `%nonassoc` to reject. `%precedence` assigns a level and leaves ties unresolved. Unranked pairs and groups of three or more choices remain conflicts. **states** explains these decisions. In **compare**, `rejected` counts the deliberately disabled subset of `resolved` cells. **automaton** exports a `resolutions` array. Use GNU Bison 3.8 for the optional [operator checks](docs/releases/v0.5.0.md).

## EBNF and lists

```text
service: "route" Code ("daily" | "weekdays" | "weekends") "{" departure+ "}" @route;
departure: Time Name ("connect" "[" %list1(Code, ",", trailing) "]")?
           ("bike" | "cafe" | "ramp")* ";" @stop;
```

- Parentheses group alternatives. Use `?` for optional, `*` for zero or more, `+` for one or more. A postfix operand must consume input. Groups may have labels on individual alternatives.
- `%list(item, separator)` accepts zero or more entries. `%list1` requires one or more. A third argument `trailing` allows one final separator after an item. Use symbols or groups for both operands. Neither may be nullable.
- **expand** prints an equivalent plain grammar, giving private helpers and implicit literals usable names. Precedence follows the last terminal in the expanded production. Use explicit `%prec` when you need the outer rule to inherit a particular level.
- **flat** splices helpers and anonymous groups out of JSON trees while keeping labels on groups, named productions and punctuation. This is also available as `parser.flatten(p.grammar,tree)` in generated libraries. The expanded file uses explicit productions, so use the original file for automatic flattening.
- Each helper counts against the 512 nonterminal and 2,048 alternative limits. Groups and list syntax nest up to 32 levels.

```sh
mise run run -- expand examples/ferry.shuttle
mise run run -- flat examples/ferry.shuttle examples/strait.ferry
mise run ebnf
```

[Shuttle 0.6.0](docs/releases/v0.6.0.md) walks through the schedule example.

## Build the grammar reader

Shuttle reads its own language using [shuttle.shuttle](examples/shuttle.shuttle). The compiled LALR reader lives in [embedded.blood](src/embedded.blood). Use **syntax** to inspect the flat grammar tree before semantic checks, and **outline** for declaration names, spans and labels on top-level alternatives.

```sh
mise run run -- syntax examples/pulse.shuttle
mise run run -- outline examples/ferry.shuttle
mise run run -- bootstrap-check examples/shuttle.shuttle
mise run bootstrap
```

The **bootstrap** command emits the embedded source. The mise task **bootstrap** verifies an isolated rebuild with the checked-in table removed. After changing the language grammar, regenerate to a temporary file before replacing the current reader.

```sh
mkdir -p build
mise run run -- bootstrap examples/shuttle.shuttle > build/reader.blood
diff -u src/embedded.blood build/reader.blood
```

To add syntax, update the seed reader, the language grammar and the tree bindings together. See [0.7.0](docs/releases/v0.7.0.md) for the bootstrap procedure.

## Push tokens and suggest completions

```sh
mise run run -- suggest examples/pulse.shuttle 'at 12:00 '
mise run run -- trace examples/pulse.shuttle examples/dawn.pulse
mise run prefix
```

**suggest** takes inline text. **complete** reads a file. Both expect a prefix ending at a token boundary. Check `may_end` for legal EOF and `verified` before using a candidate’s `insert` text. A sample alone describes a token in isolation. Verification stops after 1 MiB of cumulative rescanning and sets `limited`. A syntactically valid next token need not lead to an accepted document.

**trace** returns committed actions with input positions, state transitions and post-action stack depths. It reports syntactic rejection in JSON with `accepted: false`. Lexical and resource errors exit with status 2. Use **validate** for scripts that need failure status on rejected syntax.

In generated libraries, call `parser.begin(p)`, then `parser.feed(mut session,input,token)?` for each visible token from `parser.tokenize(p.lexer,input,false)?` or your own tokenizer. Use the same input or an append-only extension, visible terminal IDs, and monotone nonempty half-open UTF-8 byte ranges. Custom tokens are trusted for their kind. `parser.expected(session)?` returns the allowed terminal IDs including zero for EOF. Call `parser.finish(mut session,input)?` for the tree. A failed push or premature EOF leaves the session available for retry. A successful finish closes it.

[0.8.0](docs/releases/v0.8.0.md) covers lookahead correction and independent trace checks.

## Repair syntax

```sh
mise run run -- repair-text examples/json.shuttle '{"é": [1 2]}'
mise run run -- repair-text examples/pulse.shuttle 'at 12:00 say "Go"'
mise run repairs
```

**repair** reads a file. **repair-text** takes inline input. Both report JSON and leave the input untouched. The search looks for an accepted visible-token sequence within three insertions, replacements or deletions. The generated library’s `parser.repair(p,input,radius)?` accepts radii from zero to four.

| Field | Meaning |
| --- | --- |
| valid | The original input parsed successfully |
| at, why | Original syntax diagnostic or EOF and an empty message |
| anchor | Number of initial visible tokens fixed in place |
| limited | A search resource limit prevented completion |
| found, cost | Whether a solution exists and, if found, its token edit distance |
| verified | The candidate reproduced the target tokens and passed strict validation |
| candidate | Corrected text, meaningful only if verified |
| changes | Edits in original token and UTF-8 byte coordinates, applied in order |

Each change lists its operation, original token index, half-open byte range and token names before and after the edit. Use the replacement `text` only for verified proposals. Equal byte positions preserve array order. A candidate is a syntactic suggestion. Check its meaning before using it. See [0.9.0](docs/releases/v0.9.0.md) for the search bounds and verification rules.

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
mise run run -- scanner examples/observations.shuttle
mise run run -- scan-trace examples/observations.shuttle examples/estuary.obs
mise run scanner
```

**scanner** returns token metadata, winning spellings and DFA states with inclusive Unicode intervals, declaration IDs in priority order, and example paths. Sample exploration stops at prefixes of 256 bytes. **scan-trace** records each tested scalar, destination state and accepting token ID. Destination zero marks a failed transition. Rewind counts bytes of successful transitions after the last accepting position. The trace records skipped matches and stops after 65,536 visits. [0.10.0](docs/releases/v0.10.0.md) explains the independent comparison.

## Nested lexical modes

A token can change which declarations participate in the next match. Try [postcard.shuttle](examples/postcard.shuttle), which recognizes nested templates, escapes and nested comments.

```sh
mise run run -- flat examples/postcard.shuttle examples/greeting.card
mise run run -- scanner examples/postcard.shuttle
mise run modes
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

[Postcard](examples/postcard.blood.in) implements a template language using generated semantic callbacks. Run it in an isolated temporary package.

```sh
mise run postcard -- examples/greeting.card traveler.name=Sam desk=B departure=08:30 port=Skagen route=North
mise run semantics
```

Fields take literal `name=value` bindings, including dotted names. The last occurrence wins. `{{cabin ?? "see desk {{desk}}"}}` selects the fallback only for an absent field. Quoted strings support escaped double quotes, backslashes and opening braces. The filters are `trim`, `upper`, `lower` and `json`. Missing fields in unused fallback strings are harmless. Invalid filters always fail because all subtrees are evaluated. Filters have a 4 MiB result limit and the example budgets 16 MiB across substitutions, joined text and transformations.

To build your own application, generate the parser and initial stubs separately.

```sh
mkdir -p build
mise run run -- hooks examples/postcard.shuttle
mise run run -- events examples/postcard.shuttle examples/greeting.card
mise run run -- emit-fold examples/postcard.shuttle > build/library.blood
mise run run -- emit-hooks examples/postcard.shuttle > build/hooks.blood
```

Copy both files into a Blood package and edit the stubs. Keep a separate main function in namespace `parser` that calls `evaluate(load()?,input,mut context)?`. Handle `Problem { at, why }` with `diagnostic`. The initial `Context {}` counts tokens and reductions and the result's `text` concatenates visible tokens. Only regenerate the library after writing your own callbacks. Reconcile changes to labels and children with **hooks** before using a new grammar.

The generated parser delivers flat events in postorder. `on_token` receives the original spelling, and `on_label_NAME` or `on_rule` receives child values in source order. Use **events** to inspect stack behavior. For an event with `width` children, replace the last `width` values starting at `base` with the callback result. See [0.12.0](docs/releases/v0.12.0.md) for dispatch and error behavior.

## Measure and extend a corpus

```sh
mise run run -- coverage examples/ferry.shuttle examples/strait.ferry
mise run run -- corpus examples/ferry.shuttle examples/strait.ferry
mise run run -- misses examples/ferry.shuttle examples/strait.ferry
mise run run -- samples examples/ferry.shuttle
mise run coverage
```

**coverage** counts all scanner matches, raw reductions, state visits and LR actions in the order exported by **automaton**. Action counts include gotos. State visits count consultations with a terminal lookahead. Index zero is unused for tokens and rules. Collecting trivia counts toward the 262,144-token input limit.

**corpus** takes one or more files, up to 256 and 32 MiB combined. It rejects the first invalid member. Per-file gains count first hits in argument order. The `visible` count excludes reductions hidden by flattening. Coverage denominators include unreachable grammar components and table entries.

**samples** targets each raw production. **misses** targets only untested productions in a supplied corpus. The `first` and `end` indices bracket the intended occurrence in a shortest symbolic token derivation. Check `status` before using `text`. Only `verified` guarantees a real parse reducing the requested rule somewhere. `selection.targets` lists sample IDs for a compact suite. `selection.missing` lists rules still untested after adding it. See [0.13.0](docs/releases/v0.13.0.md) for costs, limits and failure categories.

## Edit a live document

```sh
mise run run -- replay examples/arithmetic.shuttle examples/edit.json
mise run run -- replay-trees examples/arithmetic.shuttle examples/edit.json
mise run editor
```

A transcript like [edit.json](examples/edit.json) has an `initial` string and a `patches` array. Each patch replaces the half-open UTF-8 byte interval `[start,end)` in the **current** text with `text`. Invalid UTF-8 boundaries or out-of-range edits fail. An intermediate syntax error is a valid document state. Check `revision.accepted` and `revision.error`. **replay** includes the final tree when accepted and **replay-trees** includes every accepted tree.

Generated libraries expose the same operations. A caller in the parser namespace can use the following inside a function that propagates `Problem`.

```blood
let doc = document(load()?,"12+;")?
let work = revise(mut doc,Patch { start: 3, end: 3, text: "5" })?
let tree = snapshot(doc)?
```

A document owns a copy of the parser and retains trivia, scanner lookahead and persistent stack links. Use the same grammar for its lifetime. Reuse counts describe saved scanner and parser actions. Each revision still walks metadata and rewrites the string, so editing is linear in document size. The [release notes](docs/releases/v0.14.0.md) describe checkpoint safety, budgets and comparisons with batch parsing.

## Parse in WebAssembly

```sh
mise run wasm
mise run run -- web examples/operators.shuttle > build/operators.json
mise run interop
```

The optional interoperability task needs Node 20 or newer. The runtime has no imports. Use [web/runtime.mjs](web/runtime.mjs) in Node or in a browser with the compiled Wasm bytes and JSON grammar bundle.

```js
import {readFileSync} from "node:fs"
import {Shuttle} from "./web/runtime.mjs"

const engine = new Shuttle(readFileSync("build/shuttle.wasm"))
engine.load(JSON.parse(readFileSync("build/operators.json","utf8")))
const result = engine.parse("24/(3+5)")
console.log(result.tree, result.steps, result.expected)
```

Reuse the instance for successive inputs. `load` validates the numeric image and metadata. The return value from `parse` includes visible and skipped tokens, committed parser actions, a postorder tree on success and a source-located error on failure. Expected terminals describe grammar viability after a complete prefix or at the first syntax error. Check `predictionError` when the prediction budget is exhausted. The browser runtime does not insert missing tokens. See the [numeric ABI](docs/wasm.md) and [release notes](docs/releases/v0.15.0.md).

## Navigate grammar source

```sh
mise run run -- bindings examples/operators.shuttle
mise run run -- lookup examples/operators.shuttle 40
mkdir -p build
mise run run -- rename examples/operators.shuttle token N Number > build/renamed.shuttle
mise run run -- check build/renamed.shuttle
mise run navigation
```

**lookup** takes a zero-based UTF-8 byte offset and reports one binding with its definition, uses and UTF-16 line ranges, or JSON null for a position outside any identifier. **bindings** lists all indexed names. Both work after syntax recognition even if symbols remain unresolved.

**rename** writes the full rewritten grammar to stdout. Use a separate output file. Kinds are `token`, `skip`, `production`, `precedence`, `fragment`, `mode` and `label`. The first four share the `symbol` namespace. Only identifier occurrences change. A callback label rename also changes the generated callback name. Update consumer code separately. See [0.17.0](docs/releases/v0.17.0.md) for binding and range details.

## Use Shuttle in an editor

Start the language server with `mise run lsp`. It reads and writes LSP over stdio. Configure your editor to launch `mise -C /absolute/path/to/blood-shuttle run lsp` for `*.shuttle` files. Run `mise install` in the checkout first. A minimal Neovim 0.11+ setup follows.

```lua
local shuttle = '/absolute/path/to/blood-shuttle'
vim.filetype.add({ extension = { shuttle = 'shuttle' } })
vim.lsp.config('shuttle', {
  cmd = { 'mise', '-C', shuttle, 'run', 'lsp' },
  filetypes = { 'shuttle' },
  root_markers = { '.git' },
  workspace_required = false,
})
vim.lsp.enable('shuttle')
```

Open `examples/operators.shuttle`, hover on N, follow a reference and rename N to Number. The declaration and its use update together. Enter an unresolved symbol and the editor reports its location.

The server accepts incremental UTF-16 changes. It indexes up to eight 64 KiB buffers per process. Diagnostics cover grammar syntax and missing names. Run `mise run run -- check GRAMMAR` for the full parser analysis. [Protocol limits](docs/releases/v0.18.0.md) and two integration tests are available.

```sh
mise run protocol
mise run neovim
```

The second test needs a recent Neovim with LSP support and runs headlessly without writing changes to the example.

## Format and complete grammars

```sh
mise run run -- format examples/operators.shuttle
mise run format
```

The first command prints a formatted grammar to stdout. The second runs the formatting and editor integration tests. Redirect to a different file to keep the input intact.

The language server offers formatting, code folding, semantic highlighting and grammar completion. For example, enter `%parser l` to see the LR choices. In a partially written rule, type `%li` for the separated list forms. Identifier suggestions use visible declarations and distinguish modes, tokens, productions and callbacks. See [0.19.0](docs/releases/v0.19.0.md) for examples and limits.

## Compare and compact scanners

```sh
mise run run -- compact examples/json.shuttle
mise run run -- diff-lexer examples/operators.shuttle examples/arithmetic.shuttle
mkdir -p build
mise run run -- emit-cli --compact examples/json.shuttle > build/compact.blood
mise run minimum
```

**diff-lexer** compares token names, skip flags and mode actions at every possible match length, from every named mode. If the mode sets agree but an output differs, the JSON result includes a shortest distinguishing string. A missing match on the full witness is null. A successful comparison exits zero even when the scanners differ. Check the `equivalent` field.

**compact** exports the verified state mapping. Add `--compact` before the grammar path in `emit`, `emit-cli`, `emit-fold`, `web` or `explore` to apply the optimization. [0.20.0](docs/releases/v0.20.0.md) describes the checks and cost limits.

## Explore ambiguity before resolving conflicts

```sh
mise run run -- chart examples/attachment.shuttle examples/platform.txt
mise run run -- ambiguity examples/attachment.shuttle examples/platform.txt
mise run run -- derive examples/attachment.shuttle examples/platform.txt 0
mise run run -- derive examples/attachment.shuttle examples/platform.txt 4
mise run run -- forest examples/attachment.shuttle examples/platform.txt
mise run forests
```

The example sentence has five syntactic readings. These commands use the same scanner and grammar with an independent Earley chart parser. They accept conflicting productions and ignore LR precedence choices. A **forest** is a graph, potentially cyclic, with shared symbol and dotted-prefix nodes. **derive** extracts ordinary parse trees directly by zero-based rank from finite forests. [0.21.0](docs/releases/v0.21.0.md) explains the graph, counts and limits.

## Rank competing parses

```sh
mise run run -- best examples/attachment.shuttle examples/platform.txt 5 examples/attach-to-verb.json
mise run run -- best examples/attachment.shuttle examples/platform.txt 5 examples/attach-to-noun.json
mise run weighted
```

**best** returns the lowest-cost trees first. Each callback label can carry a nonnegative integer penalty, charged once per occurrence. Unlisted labels cost zero. Smaller trees win ties. Read each answer's `charges` to see which rules contributed. With no profile the command returns the smallest trees, including finite readings of cyclic grammars. [0.22.0](docs/releases/v0.22.0.md) covers ranking and limits.

## Ship a standalone generalized parser

```sh
mkdir -p build
mise run run -- emit-general --compact examples/attachment.shuttle > build/reading.blood
mise run run -- emit-general-cli --namespace sentence examples/attachment.shuttle > build/sentence.blood
mise run readings
mise run readings -- examples/platform.txt examples/attach-to-noun.json
mise run general
```

The [worked consumer](examples/readings.blood.in) loads two generated libraries together. A typed callback for each attachment records whether it modifies a noun or a verb. A separate generated JSON parser checks the returned document. [0.23.0](docs/releases/v0.23.0.md) covers module naming, shared callback stubs, CLI options and verification.

## Calculate with dimensions

```sh
mise run worksheet
mise run worksheet -- --expr "24 [V] * 7 [Ah] as [Wh]"
mise run worksheet -- --json examples/crossing.sheet
mise run quantities
```

The [worksheet](examples/worksheet.shuttle) is a complete language built with a generated compact LALR parser. [Typed callbacks](examples/worksheet.blood.in) evaluate formulas and check units. The sample [ferry crossing](examples/crossing.sheet) combines distances, speed and electrical energy. The one-line expression above returns 168 Wh. See the [worksheet guide](docs/worksheet.md) for units, functions and a standalone build.

## Select and rewrite syntax

```sh
mise run run -- concrete examples/json.shuttle examples/manifest.json
mise run run -- cursor examples/json.shuttle examples/manifest.json 8
mise run run -- select examples/json.shuttle examples/manifest.json '@entry/@number/Number'
mise run concrete
```

Every deterministic library provides `concrete`, `syntax_cursor`, `select_nodes` and `rewrite`. Use a slash for a direct child and two for a descendant. A single leading slash anchors the root. Match names, `@labels`, `*`, `:leaf` or `:branch`. Append a zero-based child ordinal like `*[2]` to filter by position. Add a `replacement` string to each desired result and send the JSON array to `rewrite GRAMMAR INPUT EDITS.json` for validated output. See the [walkthrough](docs/releases/v0.25.0.md).

## Edit commented JSON

```sh
mise run config -- paths examples/board.jsonc
mise run config -- get examples/board.jsonc /defaults~1v1/banner
mise run config -- patch examples/board.jsonc examples/weekend.patch.json
mise run configuration
```

This [standalone consumer](examples/config.blood.in) uses the [JSONC grammar](examples/jsonc.shuttle) with concrete syntax and checked patches. Read the [migration example](docs/releases/v0.26.0.md) for pointer addressing, editing commands and transaction limits. Files stay untouched. Successful commands write to stdout.

## Compare and merge JSONC configurations

```sh
mise run config -- merge examples/board.jsonc examples/night.jsonc > night.jsonc
mise run config -- guard examples/board.jsonc night.jsonc > plan.json
mise run config -- patch examples/board.jsonc plan.json
mise run config -- strict night.jsonc ''
mise run config -- find night.jsonc 225e-3
mise run differences
```

See the [overlay guide](docs/releases/v0.27.0.md) for merge semantics and change planning. Choose `diff` to omit the initial test on the source. Array alignment keeps common values and leaves their comments intact.

## Format inputs with the grammar

```sh
mise run run -- layout examples/jsonc.shuttle examples/board.jsonc examples/jsonc.layout.json
mise run run -- layout-edits examples/worksheet.shuttle examples/crossing.sheet examples/worksheet.layout.json
mise run layout
```

[Formatting policies](docs/releases/v0.28.0.md) choose which labeled groups can wrap and which skipped tokens end lines. Generated parser CLIs have the same commands with the grammar argument omitted. Use `layout-check` in CI for a nonzero exit on unformatted files.

## Generate an editor service

```sh
mise run station
mise run target
mise run station-editor
```

The [editor guide](docs/servers.md) walks through a standalone JSONC language server and building another for the worksheet grammar. Use `serve GRAMMAR [STYLE.json]` with the CLI during development, then `emit-server` to embed the grammar. The generated service supports diagnostics, completion, hover, selection expansion, folding, policy-driven formatting and verified quick fixes. The final example requires Neovim 0.11 or later.
