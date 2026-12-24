const encoder = new TextEncoder()
const decoder = new TextDecoder("utf-8",{ignoreBOM:true})

export class Shuttle {
    constructor(bytes) {
        const module = bytes instanceof WebAssembly.Module ? bytes : new WebAssembly.Module(bytes)
        this.exports = new WebAssembly.Instance(module).exports
        this.exports.__wasm_call_ctors?.()
        this.reserve(1<<20)
    }

    allocate(size) {
        const at = this.exports.blood_alloc(size,16)>>>0
        if (!at) throw Error("Out of memory")
        return at
    }

    reserve(size) {
        if (this.output) this.exports.blood_free(this.output,this.capacity)
        this.output = this.allocate(size)
        this.capacity = size
    }

    call(name,slices,...scalars) {
        const held = slices.map(view=>{
            const size = Math.max(view.byteLength,1)
            const at = this.allocate(size)
            new Uint8Array(this.exports.memory.buffer,at,view.byteLength).set(new Uint8Array(view.buffer,view.byteOffset,view.byteLength))
            return [at,view.length,size]
        })
        const run = ()=>this.exports[name](...held.flatMap(([at,length])=>[at,length]),...scalars,this.output,this.capacity)>>>0
        try {
            let size = run()
            if (size>this.capacity) {
                this.reserve(2*size)
                size = run()
            }
            return JSON.parse(decoder.decode(new Uint8Array(this.exports.memory.buffer,this.output,size)))
        } finally {
            for (const [at,,size] of held) this.exports.blood_free(at,size)
        }
    }

    describe(source) {
        const grammar = this.call("shuttle_describe",[encoder.encode(source)])
        return grammar.error ? grammar : {...grammar,source}
    }

    emit(source) { return this.call("shuttle_emit",[encoder.encode(source)]) }

    repair(source,text) { return this.call("shuttle_repair",[encoder.encode(source),encoder.encode(text)]) }

    readings(grammar,text) {
        const bytes = encoder.encode(text)
        const found = this.call("shuttle_readings",[encoder.encode(grammar.source),bytes])
        return found.error ? found : {...found,trees:found.trees.map(nodes=>this.name(grammar,bytes,nodes))}
    }

    name(grammar,bytes,nodes) {
        return nodes.map(node=>({
            ...node,symbol:grammar.symbols[node.symbol],label:grammar.rules[node.rule].label,children:[],
            text:node.rule ? "" : decoder.decode(bytes.subarray(node.start,node.end))
        }))
    }

    parse(grammar,text) {
        const bytes = encoder.encode(text)
        const trace = this.call("shuttle_trace",[encoder.encode(grammar.source),bytes])
        const end = {symbol:0,start:bytes.length,end:bytes.length}
        const tokens = trace.tokens.map(token=>({...token,text:decoder.decode(bytes.subarray(token.start,token.end))}))
        const steps = trace.steps.map(step=>{
            const token = tokens[step.token] ?? end
            return {...step,lookahead:token.symbol,start:token.start,end:token.end}
        })
        const nodes = this.name(grammar,bytes,trace.nodes)
        for (const [id,node] of nodes.entries()) if (node.parent!==null) nodes[node.parent].children.push(id)
        const error = trace.error && {...trace.error,state:trace.state}
        const tree = error ? null : {root:nodes.length-1,nodes:nodes.map(({parent,...node})=>node)}
        return {accepted:!error,tokens,steps,nodes,expected:trace.expected,error,tree,bytes:bytes.length}
    }

    forest(result,count) {
        const nodes = result.nodes.slice(0,count)
        const inside = node=>node.parent!==null && node.parent<nodes.length
        return {
            nodes:nodes.map(node=>({...node})),
            roots:[...nodes.keys()].filter(id=>!inside(nodes[id])),
            parents:nodes.map(node=>inside(node) ? node.parent : nodes.length)
        }
    }

    arrange(parents,widths,gap) {
        const plan = this.call("shuttle_arrange",[Uint32Array.from(parents),Uint32Array.from(widths)],gap)
        if (plan.error) throw Error(plan.error.message)
        return plan
    }
}
