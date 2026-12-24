# Shuttle in a web page

The [site](https://onenoted.github.io/blood-shuttle/) runs on two files that you can use too: [shuttle.wasm](https://onenoted.github.io/blood-shuttle/shuttle.wasm), which is the whole engine and imports nothing, and [runtime.mjs](../web/runtime.mjs), which makes it convenient. Build the first with `mise run wasm`.

```js
import {readFileSync} from "node:fs"
import {Shuttle} from "./web/runtime.mjs"

const shuttle = new Shuttle(readFileSync("build/shuttle.wasm"))
const grammar = shuttle.describe(readFileSync("examples/operators.shuttle", "utf8"))
const {accepted, tree, steps, error, expected} = shuttle.parse(grammar, "24/(3+5)")
```

| Method | Answer |
| --- | --- |
| `describe(source)` | The grammar: `symbols`, `rules`, `states`, `examples`, `conflicts`. Or `error` with `at` and `message` |
| `parse(grammar, text)` | `tree` if the text is correct, else `error` and what was `expected`. Always `tokens`, `steps` and `nodes`. It stops after 65,536 steps |
| `readings(grammar, text)` | All trees of a grammar with conflicts: how many (`count`, null for infinitely many) and the 12 smallest in `trees` |
| `repair(source, text)` | A corrected `text`, or null, and the `changes` |
| `emit(source)` | The parser as Blood code |

`describe` first and look at `conflicts`: `parse`, `repair` and `emit` need a grammar without any. In a page, pass `await (await fetch("shuttle.wasm")).arrayBuffer()` to the constructor. A content security policy has to allow `'wasm-unsafe-eval'`.

[site/page.js](../site/page.js) and the [explorer](../web/explorer.mjs) are two uses. `mise run explorer` packs the explorer into one file, `build/shuttle.html`, that works without a network.

## The module itself

This part is for other hosts than JavaScript.

Text goes in as UTF-8 bytes and comes back as JSON. Every slice crosses the boundary as two i32 values, an address and a number of elements. The last slice of each function is the output buffer. The function returns the number of bytes the answer needs. If that is more than the buffer holds, nothing was written, so call again with a larger one.

Call `__wasm_call_ctors()` once. Allocate buffers with `blood_alloc(byteSize, 16)` and return them with `blood_free(address, byteSize)`. Allocate before creating typed array views, since growing memory invalidates old views.

| Export | Input | Answer |
| --- | --- | --- |
| shuttle_describe | grammar | Symbols, rules, states, sets, examples and conflicts of a grammar |
| shuttle_trace | grammar, input | Tokens, parser steps, tree nodes, what can follow, and the error if there is one |
| shuttle_readings | grammar, input | Number of readings and the nodes of the 12 smallest |
| shuttle_repair | grammar, input | Corrected text and the changes, with places in bytes |
| shuttle_emit | grammar | A standalone Blood parser as a JSON string |
| shuttle_arrange | parents (u32), widths (u32), one gap (i32) | Positions for drawing a tree |

A grammar that cannot be used gives `{"error": {"at": BYTE, "message": TEXT}}`. Each of its `conflicts` has a `text` and, if one was found, the shortest `input` that reaches it.

* The arrays `symbols`, `rules` and `states` are indexed by number. Symbol 0 is the end of input and rule 0 the start rule that Shuttle adds. Operations are `shift`, `reduce`, `accept` and `goto`.
* `shuttle_trace` lists the nodes children first. `parent` is null for a root. `expected` holds the symbols that can follow after the input or at the error, and `state` the state in which the parser stopped.
* `shuttle_arrange` takes the parent of every node, children first and with a single root at the end. A width of 0 hides a node and gives its children to the next shown one above. Each box has its left edge `x`, its `level` below the root, the width `span` of its whole subtree and its shown `parent`.
