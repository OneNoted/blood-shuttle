# Shuttle browser ABI, version 1

Most callers should use [the JavaScript adapter](../web/runtime.mjs). This document covers the lower-level module for other hosts. Build it with `mise run wasm` and export one grammar with `mise run run -- web GRAMMAR`.

Each slice crosses the boundary as two i32 values, an address in bytes and an element count. Allocate disjoint buffers with `blood_alloc(byteSize, 4)`. Allocate before creating typed array views since memory growth can invalidate old views. Call `blood_free(address, byteSize)` with the original size when releasing memory or discard the instance. Use little-endian unsigned 32-bit words except for raw UTF-8 input bytes. Slice pointers and lengths must designate valid host-owned memory.

## Functions

| Export | Slices | Effect |
| --- | --- | --- |
| verify | image | Check the numeric sections |
| scan | image, input bytes, tape | Fill all visible and skipped spans |
| parse | image, tape, log | Commit a complete parse or return the first syntax error |
| predict | image, tape, log, choices | Stop before EOF or at the first syntax error and try lookaheads |

A host should pass the same image throughout the sequence. Use scan results only when scanning succeeded. The prediction call overwrites the log, so either save an earlier log or predict before parsing.

## Image

The web command emits an image property plus names and other metadata. The first twelve words are magic 1397249329, symbol count, terminal count, mode count, rule count, DFA state count, parser state count, start symbol, and the token, rule, scanner and LR offsets. All internal offsets count words from the start of this image.

* Each token occupies four words for source mode, skip flag, action (0 stay, 1 push, 2 pop, 3 switch), and target mode. ID zero is EOF.
* Each rule stores head symbol and child count. ID zero is the augmented start production.
* Each DFA state stores its winning token, interval offset and interval count. Intervals store inclusive low and high scalar values followed by a destination. Mode IDs double as DFA start states.
* Each LR state stores its action offset and count. An action stores symbol, kind and target. Kinds 1 through 4 denote shift, reduce, accept and goto. A reduction targets a production. The other transitions target states.

## Outputs

* Tape requires up to 327,684 words. The four-word header contains match count, end or error byte offset, mode and scanner work. Each record contains symbol, start byte, exclusive end byte, mode and skip flag.
* Log requires up to 917,508 words. The header contains committed event count, tape slot, state before processing that lookahead and work. A slot equal to the match count indicates EOF. Each event stores kind, previous state, next state, rule ID, tape slot, resulting depth and link to the previous stack element. Links are one-based event indices with zero representing an empty stack. An accept record leaves the stack unchanged.
* Choices requires up to 515 words. The first two contain the count and probe work. The remainder holds candidate symbol IDs in ascending order, including zero when EOF would accept. These are parser lookaheads before lexical filtering. A syntax error status still supplies predictions for the failed prefix.

Read only the committed records. A failed trial can leave temporary words after them.

## Status values

Zero means success. Codes 1 through 4 indicate invalid header, symbols, scanner or LR rows. Code 5 indicates too much input and 6 insufficient output capacity. Scanner errors use 7 for unmatched input, 8 for malformed UTF-8, 9 for excessive work, 10 for root pop, 11 for mode depth and 12 for unclosed modes. Parser errors use 13 for syntax, 14 for inconsistent transitions or token tapes, and 15 for excessive work. A budget failure can also occur during prediction.

## Forest and layout exports

Version 0.16 adds two optional operations. Both return zero on success. A malformed tree or geometry request uses code 16.

* **forest** takes image, tape, log, a scalar committed step count and a writable node slice. The first two output words hold node and root counts. Each five-word record stores parent, start byte, exclusive end byte, symbol and rule. A parent equal to the node count indicates a root. An accept action creates no additional node.
* **layout** takes postorder parents, widths, a scalar gap and a writable geometry slice. A width of zero hides a non-root helper and projects its visible children. Widths are at most 512 and gaps at most 128. Use one root, adding a virtual parent to a forest when necessary. Output begins with total width, deepest visible level and visible count. Each six-word record contains projected parent, first child, next sibling, subtree width, left coordinate and level. The node count stands for an absent link.

The adapter exposes `engine.forest(count)` for the latest parsed input and `engine.layout(parents,widths,gap)` for up to 8,192 nodes. The explorer applies a smaller display cap to bound DOM work.
