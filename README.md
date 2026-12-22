# Shuttle

Build deterministic scanners and SLR parsers, inspect conflicts and recover exact source spans from a parse tree.

## Build

Install [mise](https://mise.jdx.dev/) and review [mise.toml](mise.toml). Mise builds the pinned [Transfusion](https://github.com/AfkaraLP/transfusion) interpreter once and shares it between projects.

```sh
mise trust
mise install
mise run test
mise run run -- --help
```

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
- **check** validates grammar references and productivity, warns about unreachable productions, builds the SLR table and fails on conflicts. **sets** returns nullable, FIRST and FOLLOW facts. **states** lists dotted productions, actions and unresolved alternatives. In reports `$` denotes EOF and a viable prefix describes the path to the conflicted state in grammar symbols.
- A parser accepts up to 2,048 alternatives with at most 256 symbols each, 4,096 states, 131,072 LR items and 524,288 tree nodes. Reports and tables also have work and output limits. Scanning precedes parsing, so a lexical error later in a file can appear before a syntax error.
- **mise run parse** compares arithmetic trees with Python’s AST and checks syntax failures and conflicts. See [the release notes](docs/releases/v0.2.0.md) for a walkthrough.
