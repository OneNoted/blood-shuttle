# Give a language its own editor service

Shuttle supports two different editor workflows. While authoring the grammar itself, use [the grammar service](../README.md#use-shuttle-in-an-editor) for declarations, references and renames. To edit documents in the language you defined, give the service your grammar.

## Try it on station boards

```sh
mkdir -p build/station/src
echo 'Package { name: "station", entry: "station.main" }' > build/station/package.blood
build/shuttle emit examples/jsonc/jsonc.shuttle --name station --form server --style examples/jsonc/jsonc.layout.json > build/station/src/station.blood
(cd build/station && blood build station.main -o station)
```

This writes a package with one source file, which contains the scanner, the parsing table, the formatting style and the server, and builds it. The program runs on its own.

With Neovim 0.11 or later, start from this example. Put the absolute path to the program in `station`. The example uses its own extension to avoid conflicting with JSON services.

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

Open an empty `platform.board` and paste the contents of [board.jsonc](../examples/jsonc/board.jsonc). Try the following.

1. Hover on `0.750` to see its terminal, production labels and enclosing object. Bracketed numbers in hover text are half-open UTF-8 byte ranges.
2. Run `:lua vim.lsp.buf.format()`. The inline policy for short groups keeps the three metro lines on one line.
3. Remove the last closing brace. Once diagnostics arrive, move to the reported error range and run `:lua vim.lsp.buf.code_action()`. Check the suggested correction before applying it.
4. Save once the document is valid again. Formatting and code actions only send edits to the client.

## Build a different service

During development, point your editor at the command below with this repository as its working directory. Reconnect after changing the grammar or formatting policy. Passes over a grammar happen once at startup.

```sh
build/shuttle serve examples/worksheet/worksheet.shuttle --style examples/worksheet/worksheet.layout.json
```

The process waits for framed LSP messages. It does not read a text document from stdin. To ship that service, emit it with `--form server` as above. Leave out `--style` for a server without formatting. The server never loads document contents from their URIs. The client must send each open document.

## Protocol behavior

Both service forms use UTF-16 LSP coordinates with incremental changes. A batch applies in transmitted order against intermediate text. If a batch fails after identifying a new revision, queries for that document pause until the client sends a newer full replacement or closes and reopens it. Older revisions are ignored. A parse error is an ordinary document state. Such documents keep diagnostics and can receive completions and repairs.

Hover shows the active syntax path. Folding keeps a closing line visible. A selection request accepts up to 64 positions and returns at most 64 nested spans per position. Completion uses the viable prefix before the cursor, including partial literal recovery where possible. Each proposed insertion was rescanned against the prefix. The unedited suffix may still require changes.

Clients advertising versioned workspace edits can request quick fixes. The server considers one correction within two token edits and verifies the candidate by parsing. It never automatically applies it. Lexical errors, unrelated selections and inputs over 8192 bytes or 512 tape entries receive no quick fixes. The editor must support versioned document changes for this feature.

The service handles up to eight documents of 64 KiB each, 128 changes and 1 MiB cumulative text processing per notification, and 4 MiB per inbound protocol frame. Its parser must be deterministic. The service works on syntax and gives no project-wide type or name analysis for the input language.
