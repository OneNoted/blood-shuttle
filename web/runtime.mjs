const messages = [
    "ok", "invalid image header", "invalid symbol table", "invalid scanner image",
    "invalid parser image", "input exceeds 256 KiB", "output buffer exhausted",
    "no token starts here", "invalid UTF-8", "scanner lookahead budget exceeded",
    "cannot pop the root lexer mode", "lexer mode nesting exceeds 64 frames",
    "unclosed lexer mode", "unexpected token", "invalid parser transition",
    "parser work budget exceeded"
]
const encoder = new TextEncoder()
const decoder = new TextDecoder("utf-8",{ignoreBOM:true,fatal:true})
const operations = ["","shift","reduce","accept"]

function metadata(bundle,a) {
    if (bundle.version !== 1 || typeof bundle.source !== "string") throw Error("Unsupported grammar bundle")
    const strings = (list,n) => Array.isArray(list) && list.length === n && list.every(x => typeof x === "string")
    if (!strings(bundle.symbols,a[1]) || !strings(bundle.modes,a[3]) || !strings(bundle.spellings,a[2])) {
        throw Error("Inconsistent symbol names")
    }
    const offset = n => Number.isInteger(n) && n >= 0 && n <= size
    const size = encoder.encode(bundle.source).length
    if (size > 1048576 || !Array.isArray(bundle.token_offsets) || bundle.token_offsets.length !== a[2] ||
        !bundle.token_offsets.every(offset)) throw Error("Inconsistent source offsets")
    if (!Array.isArray(bundle.rules) || bundle.rules.length !== a[4]) throw Error("Inconsistent rule count")
    for (const [i,r] of bundle.rules.entries()) {
        const at = a[9]+i*2
        if (!offset(r?.at) || r.head !== a[at] || typeof r.label !== "string" ||
            !Array.isArray(r.body) || r.body.length !== a[at+1] ||
            !r.body.every(n => Number.isInteger(n) && n > 0 && n < a[1] && n !== a[2])) {
            throw Error("Inconsistent production metadata")
        }
    }
}

function treeFromTrace(grammar,tokens,steps) {
    const stack = []
    const nodes = []
    for (const step of steps) {
        if (step.operation === "accept") break
        const rule = step.rule
        const reduction = grammar.rules[rule]
        const children = rule ? stack.splice(stack.length-reduction.body.length) : []
        const symbol = grammar.symbols[rule ? reduction.head : step.lookahead]
        const text = rule ? "" : tokens[step.slot].text
        let {start,end} = step
        if (rule) {
            end = start
            for (const child of children) {
                const n = nodes[child]
                if (n.start === n.end) continue
                if (start === end) start = n.start
                end = n.end
            }
        }
        stack.push(nodes.length)
        nodes.push({symbol,rule,label:reduction.label,start,end,text,children})
    }
    if (stack.length !== 1) throw Error("Inconsistent accepted stack")
    return {root:stack[0],nodes}
}

export class Shuttle {
    constructor(module) {
        const wasm = module instanceof WebAssembly.Module ? module : new WebAssembly.Module(module)
        const w = this.w = new WebAssembly.Instance(wasm).exports
        const allocate = (size,width=4) => [w.blood_alloc(size*width,4),size]
        this.image = allocate(1048576)
        this.input = allocate(262144,1)
        this.tape = allocate(4+65536*5)
        this.log = allocate(4+131072*7)
        this.choices = allocate(515)
        this.bytes = new Uint8Array(w.memory.buffer,...this.input)
        this.matches = new Uint32Array(w.memory.buffer,...this.tape)
        this.events = new Uint32Array(w.memory.buffer,...this.log)
        this.options = new Uint32Array(w.memory.buffer,...this.choices)
    }

    load(bundle) {
        const words = bundle?.image
        if (!Array.isArray(words) || words.length > 1048576 ||
            !words.every(n => Number.isInteger(n) && n >= 0 && n <= 0xffffffff)) throw Error("Expected an unsigned parser image")
        const data = new Uint32Array(this.w.memory.buffer,this.image[0],words.length)
        this.grammar = null
        data.set(words)
        const status = this.w.verify(this.image[0],data.length)
        if (status) throw Error(messages[status])
        metadata(bundle,data)
        this.image[1] = data.length
        this.grammar = bundle
        return this
    }

    parse(text,{predict=true}={}) {
        if (!this.grammar) throw Error("Load a grammar first")
        if (typeof text !== "string" || text.length > this.bytes.length) throw Error(messages[5])
        const {read,written} = encoder.encodeInto(text,this.bytes)
        if (read !== text.length) throw Error(messages[5])
        const status = this.w.scan(...this.image,this.input[0],written,...this.tape)
        const tape = this.matches
        const result = {accepted:false,tokens:[],steps:[],expected:[],tree:null,error:null,bytes:written}
        for (let i=0;i<tape[0];i++) {
            const j = 4+5*i
            const symbol = tape[j], start = tape[j+1], end = tape[j+2]
            const text = decoder.decode(this.bytes.subarray(start,end))
            result.tokens.push({symbol,start,end,mode:tape[j+3],skipped:!!tape[j+4],text})
        }
        if (status) {
            result.error = {status,at:tape[1],mode:tape[2],message:messages[status]}
            return result
        }
        if (predict) {
            const code = this.w.predict(...this.image,...this.tape,...this.log,...this.choices)
            if (code === 0 || code === 13) result.expected = Array.from(this.options.subarray(2,2+this.options[0]))
            else result.predictionError = messages[code]
        }
        const code = this.w.parse(...this.image,...this.tape,...this.log)
        const log = this.events
        const eof = {symbol:0,start:written,end:written}
        for (let i=0;i<log[0];i++) {
            const j = 4+7*i
            const slot = log[j+4]
            const token = result.tokens[slot] ?? eof
            result.steps.push({operation:operations[log[j]],state:log[j+1],target:log[j+2],rule:log[j+3],
                slot,depth:log[j+5],below:log[j+6],lookahead:token.symbol,start:token.start,end:token.end})
        }
        if (code) {
            const token = result.tokens[log[1]] ?? eof
            result.error = {status:code,at:token.start,symbol:token.symbol,state:log[2],message:messages[code]}
        } else {
            result.accepted = true
            result.tree = treeFromTrace(this.grammar,result.tokens,result.steps)
        }
        return result
    }
}
