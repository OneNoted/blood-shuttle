# Changelog

## 0.30.0

Shuttle now builds with Blood itself, and it has a [page](https://onenoted.github.io/blood-shuttle/) where you can type a grammar and see it read.

- **New:** the page. It draws the tree under the line you type, plays the parser step by step, shows every reading if the rules are ambiguous, and gives you the finished parser. The explorer opens your grammar files directly and saves their parsers.
- **New:** generated parsers have one enum case for each label of the grammar, with its children, instead of text labels and callbacks. The tables are constants, so there is nothing to load. The JSON parser went from 2,897 lines to about 730.
- **New:** `emit --with` adds completion, repair, live documents, selection, formatting, a language server or all readings of a text. A parser contains only what you ask for.
- **New:** the WebAssembly library reads grammars, writes parsers, repairs text and lists readings. It is the same engine as the command line.
- **Changed:** 22 commands with options and `--help` replace more than 60 words. `-` reads standard input, and commands that take one text also take it as `-t TEXT`.
  - `tokens` was lex, scan, all and scan-trace. `parse` was tree, parse, flat, parse-text and validate. `states --json` was automaton. `conflicts` includes examples.
  - `complete -t` was suggest, `repair -t` was repair-text. `coverage` and `samples --suite` were corpus and misses.
  - `readings` and `ambiguity` were derive, best, forest and chart. `select --replace` was rewrite, `layout --check` was layout-check.
  - `emit --form program` was emit-cli, `--form server` was emit-server, `--with forest` was emit-general. `serve` was lsp.
- **Changed:** most commands print text. JSON comes from `parse --show json` and `states --json`. Wrong options end with exit code 2.
  - `rename` calls a rule a rule and no longer a production.
- **Changed:** the examples are ordinary packages that you can build and copy.
- **Changed:** higher limits. Texts can have 64 MiB, and a language server takes 64 documents of 1 MiB.
- **Fixed:** the language servers take positions behind the end of a line as the end of that line, as the protocol says, and stay fast in files with very long lines.
- **Fixed:** a style with a misspelt field is refused, and a misspelt directive is named where it stands.
- **Gone:** replay, hooks, emit-fold, emit-hooks, bootstrap, outline, bindings, lookup, concrete, cursor, layout-edits, chart, trace, compact, web and explore. Typed cases, `serve`, the page and the library do their work.

## Earlier versions

The long notes are in [docs/releases](https://github.com/OneNoted/blood-shuttle/tree/v0.29.0/docs/releases) of version 0.29.0.

- 0.29.0: a language server for any grammar without conflicts
- 0.28.0: formatting by a style for a grammar
- 0.27.0: compare and merge JSON files with comments
- 0.26.0: edit JSON files and keep their comments
- 0.25.0: find and replace by syntax
- 0.24.0: a worksheet language that calculates with units
- 0.23.0: generated parsers that keep all readings
- 0.22.0: prefer readings by cost
- 0.21.0: all readings of an ambiguous text
- 0.20.0: smaller scanners, and a comparison of two scanners
- 0.19.0: formatting and completion for grammar files
- 0.18.0: a language server for grammar files
- 0.17.0: rename tokens, rules, labels, fragments and modes
- 0.16.0: the explorer in one offline page
- 0.15.0: parsing in WebAssembly
- 0.14.0: documents that read only what an edit changed
- 0.13.0: coverage of a grammar, and texts for what is missing
- 0.12.0: typed callbacks for generated parsers
- 0.11.0: scanner modes for strings, templates and nested comments
- 0.10.0: named pieces of patterns, and a trace of the scanner
- 0.9.0: repair of syntax errors
- 0.8.0: what can come next, and parsing token by token
- 0.7.0: Shuttle reads its own language with its own parser
- 0.6.0: groups, repeats and lists in rules
- 0.5.0: operator precedence, and texts that reach a conflict
- 0.4.0: standalone parsers in Blood
- 0.3.0: LALR and LR(1) tables
- 0.2.0: rules, SLR tables and syntax trees
- 0.1.0: scanners from token patterns
