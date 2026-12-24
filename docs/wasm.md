# Shuttle in WebAssembly

Most callers should use [the JavaScript adapter](../web/runtime.mjs). This document covers the module itself for other hosts. Build it with `mise run wasm`. It has no imports.

Text goes in as UTF-8 bytes and comes back as JSON. Every slice crosses the boundary as two i32 values, an address and a number of elements. The last slice of each function is the output buffer. The function returns the number of bytes the answer needs. If that is more than the buffer holds, nothing was written, so call again with a larger one.

Call `__wasm_call_ctors()` once. Allocate buffers with `blood_alloc(byteSize, 16)` and return them with `blood_free(address, byteSize)`. Allocate before creating typed array views, since growing memory invalidates old views.

| Export | Input | Answer |
| --- | --- | --- |
| shuttle_describe | grammar | Symbols, rules, states, sets, examples and conflicts of a grammar |
| shuttle_trace | grammar, input | Tokens, parser steps, tree nodes, what can follow, and the error if there is one |
| shuttle_emit | grammar | A standalone Blood parser as a JSON string |
| shuttle_arrange | parents (u32), widths (u32), one gap (i32) | Positions for drawing a tree |

A grammar that cannot be used gives `{"error": {"at": BYTE, "message": TEXT}}`.

* The arrays `symbols`, `rules` and `states` are indexed by number. Symbol 0 is the end of input and rule 0 the start rule that Shuttle adds. Operations are `shift`, `reduce`, `accept` and `goto`.
* `shuttle_trace` lists the nodes children first. `parent` is null for a root. `expected` holds the symbols that can follow after the input or at the error, and `state` the state in which the parser stopped.
* `shuttle_arrange` takes the parent of every node, children first and with a single root at the end. A width of 0 hides a node and gives its children to the next shown one above. Each box has its left edge `x`, its `level` below the root, the width `span` of its whole subtree and its shown `parent`.
