# Shuttle

Build a scanner from lexical declarations and inspect exact source spans from the command line.

## Build

Install [mise](https://mise.jdx.dev/) and review [mise.toml](mise.toml). Mise builds the pinned [Transfusion](https://github.com/AfkaraLP/transfusion) interpreter once and shares it between projects.

```sh
mise trust
mise install
mise run test
mise run run -- --help
```

## First scanner

Shuttle 0.1 builds deterministic Unicode tokenizers. Try a short rehearsal cue.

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
