# Language servers

Shuttle has two servers for editors. One is for people who write grammars. The other is for people who write in the language that a grammar describes, and you can ship it as a program of its own. Both speak the Language Server Protocol over standard input and output, never open a file themselves and never write one.

## For your own language

While you work on the grammar, start the server from it:

```text
shuttle serve examples/worksheet/worksheet.shuttle --style examples/worksheet/worksheet.layout.json
```

When the language is done, write a server that doesn't need Shuttle or the grammar. This one is for JSON with comments:

```sh
mkdir -p build/station/src
echo 'Package { name: "station", entry: "station.main" }' > build/station/package.blood
shuttle emit examples/jsonc/jsonc.shuttle --name station --form server --style examples/jsonc/jsonc.layout.json > build/station/src/station.blood
(cd build/station && blood build station.main -o station)
```

It offers

- error messages with a place while you type,
- completion with the tokens that can follow,
- hover text that names the rules around the cursor,
- larger and larger selections along the tree, and folding,
- quick fixes that [repair](files.md#repair) an error with one or two tokens,
- formatting, if you gave it a [style](files.md#format).

A setup for Neovim 0.11 or later, with the path to your program:

```lua
local station = '/absolute/path/to/build/station/station'
vim.filetype.add({ extension = { board = 'station' } })
vim.lsp.config('station', {
  cmd = { station },
  filetypes = { 'station' },
  workspace_required = false,
})
vim.lsp.enable('station')
```

Open an empty `platform.board`, paste [board.jsonc](../examples/jsonc/board.jsonc) and try it: hover over `0.750`, run `:lua vim.lsp.buf.format()`, or delete the last brace and run `:lua vim.lsp.buf.code_action()` where the error is.

## For grammars

`shuttle serve` without a grammar is the server for `.shuttle` files. It knows more, since it knows what the names mean: go to definition, references, rename, symbols, colors, formatting, completion of names and directives, undefined names, and conflicts.

```lua
vim.filetype.add({ extension = { shuttle = 'shuttle' } })
vim.lsp.config('shuttle', {
  cmd = { 'shuttle', 'serve' },
  filetypes = { 'shuttle' },
  root_markers = { '.git' },
  workspace_required = false,
})
vim.lsp.enable('shuttle')
```

Open [operators.shuttle](../examples/operators.shuttle), put the cursor on `N` and rename it.

`mise run neovim` uses both servers from a real Neovim: it renames, formats and repairs.

## Limits

- 64 open documents of up to 1 MiB each. Quick fixes stop at 64 KiB.
- The grammar must have no conflicts. Readings of ambiguous grammars are not available here.
- A quick fix needs an editor that supports versioned document changes.
- For your own language the server knows syntax only. It has no idea what the names mean.
- If a change from the editor makes no sense, the server waits for the full text before it answers questions about that document again.
