const messages = [
    "ok", "invalid image header", "invalid symbol table", "invalid scanner image",
    "invalid parser image", "input exceeds 256 KiB", "output buffer exhausted",
    "no token starts here", "invalid UTF-8", "scanner lookahead budget exceeded",
    "cannot pop the root lexer mode", "lexer mode nesting exceeds 64 frames",
    "unclosed lexer mode", "unexpected token", "invalid parser transition",
    "parser work budget exceeded", "invalid tree layout"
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
        this.parents = allocate(8192)
        this.widths = allocate(8192)
        this.positions = allocate(3+6*8192)
        this.forestData = allocate(2+5*131072)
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
        this.last = null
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
        this.last = null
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
        this.last = result
        if (code) {
            const token = result.tokens[log[1]] ?? eof
            result.error = {status:code,at:token.start,symbol:token.symbol,state:log[2],message:messages[code]}
        } else {
            result.accepted = true
            const {roots,nodes} = this.forest(result.steps.length)
            result.tree = {root:roots[0],nodes}
        }
        return result
    }

    forest(count) {
        if (!this.last || !Number.isInteger(count) || count < 0 || count > this.last.steps.length) {
            throw Error("Select an action from the current parse")
        }
        const status = this.w.forest(...this.image,...this.tape,...this.log,count,...this.forestData)
        if (status) throw Error(messages[status])
        const output = new Uint32Array(this.w.memory.buffer,...this.forestData)
        const roots = [], nodes = [], parents = []
        const n = output[0]
        for (let i=0;i<n;i++) {
            const j = 2+5*i
            const start = output[j+1], end = output[j+2], rule = output[j+4]
            const text = rule ? "" : decoder.decode(this.bytes.subarray(start,end))
            const symbol = this.grammar.symbols[output[j+3]]
            parents.push(output[j])
            nodes.push({start,end,rule,symbol,text,label:this.grammar.rules[rule].label,children:[]})
        }
        for (const [id,parent] of parents.entries()) {
            if (parent===n) roots.push(id)
            else nodes[parent].children.push(id)
        }
        return {roots,nodes,parents}
    }

    layout(parents,widths,gap=16) {
        const n = parents.length
        if (n>this.parents[1] || widths.length!==n || !Number.isInteger(gap) || gap<0 || gap>128) {
            throw Error("Expected up to 8192 nodes, one width per node and a gap in 0..128")
        }
        for (const [region,values] of [[this.parents,parents],[this.widths,widths]]) {
            new Uint32Array(this.w.memory.buffer,...region).set(values)
        }
        const status = this.w.layout(this.parents[0],n,this.widths[0],n,gap,...this.positions)
        if (status) throw Error(messages[status])
        const out = new Uint32Array(this.w.memory.buffer,...this.positions)
        const nodes = []
        for (let i=0;i<n;i++) {
            const j = 3+6*i
            nodes.push({parent:out[j],first:out[j+1],next:out[j+2],span:out[j+3],x:out[j+4],level:out[j+5]})
        }
        return {width:out[0],depth:out[1],count:out[2],nodes}
    }
}
