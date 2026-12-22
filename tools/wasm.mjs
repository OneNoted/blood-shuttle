import assert from "node:assert/strict"
import {readFileSync,writeFileSync,mkdtempSync,rmSync} from "node:fs"
import {execFileSync} from "node:child_process"
import {tmpdir} from "node:os"
import {join} from "node:path"
import {Shuttle} from "../web/runtime.mjs"

const module = new WebAssembly.Module(readFileSync("build/shuttle.wasm"))
assert.deepEqual(WebAssembly.Module.imports(module),[])
const machine = new Shuttle(module)
const directory = mkdtempSync(join(tmpdir(),"shuttle-"))
const sample = join(directory,"input")
const read = file => readFileSync(file,"utf8")
const run = (...args) => JSON.parse(execFileSync("transfusion",["run","--",...args],{timeout:10000}))
let decisions = 0, matches = 0, cases = 0

function exercise(name,examples) {
    const source = "examples/"+name+".shuttle"
    const grammar = run("web",source)
    machine.load(grammar)
    for (const text of examples) {
        cases++
        writeFileSync(sample,text)
        const result = machine.parse(text)
        const trace = run("trace",source,sample)
        const scan = run("scan-trace",source,sample)
        assert.equal(result.accepted,trace.accepted)
        const core = ({slot,below,...step}) => step
        assert.deepEqual(result.steps.map(core),trace.steps.filter(x=>x.operation!=="error"))
        const spans = ({symbol,start,end,mode,skipped}) => ({symbol,start,end,mode,skipped})
        assert.deepEqual(result.tokens.map(spans),scan.attempts.map(spans))
        if (result.accepted) {
            assert.deepEqual(result.tree,run("parse",source,sample))
        } else {
            assert.equal(result.error.at,trace.at)
            assert.equal(result.error.state,trace.steps.at(-1).state)
        }
        if (grammar.modes.length===1) {
            const prefix = Buffer.from(text).subarray(0,trace.at).toString()
            const expected = run("suggest",source,prefix)
            const ids = expected.candidates.map(c=>c.symbol)
            if (expected.may_end) ids.unshift(0)
            assert.deepEqual(result.expected,ids)
        }
        const stack = []
        for (const [k,step] of result.steps.entries()) {
            if (step.operation==="reduce") stack.length -= grammar.rules[step.rule].body.length
            if (step.operation!=="accept") stack.push(k)
            if (k%9===0 || k===result.steps.length-1) {
                const f = machine.forest(k+1)
                assert.deepEqual(f.roots,stack)
                assert.equal(f.roots.length,step.depth)
            }
        }
        if (result.accepted) {
            const f = machine.forest(result.steps.length)
            const widths = f.nodes.map(n => grammar.visible[n.rule] ? 40+Math.min(400,n.symbol.length*8) : 0)
            const chart = machine.layout(f.parents,widths)
            const right = new Map()
            for (const [id,n] of chart.nodes.entries()) {
                if (!widths[id]) continue
                assert.ok(n.x+widths[id]<=chart.width)
                assert.ok(n.x>=(right.get(n.level) ?? 0))
                right.set(n.level,n.x+widths[id]+16)
                if (n.parent!==chart.nodes.length) assert.equal(chart.nodes[n.parent].level,n.level-1)
            }
        }
        decisions += result.steps.length
        matches += result.tokens.length
    }
    const compact = run("web","--compact",source)
    for (const text of examples) {
        machine.load(grammar)
        const original = machine.parse(text)
        machine.load(compact)
        assert.deepEqual(machine.parse(text),original)
    }
    return grammar
}

try {
    exercise("postcard",[read("examples/greeting.card"),"{{field ?? \"{{fallback}}\" | upper}}","{{a b}}"])
    assert.equal(machine.parse("{{unfinished").error.status,12)
    exercise("operators",["1+2*3**4","1<2<3","(1+2))"," 1 + ","","4/(2-1)"])
    assert.equal(machine.parse("α").error.status,7)
    assert.throws(()=>machine.parse("🚢".repeat(65537)),/256 KiB/)
    assert.equal(machine.parse("1+".repeat(32769)).error.status,6)
    exercise("json",[read("examples/manifest.json"),"{}",'["🍎",true,null,-23.5]',"[1,]"])
    exercise("shuttle",[read("examples/shuttle.shuttle"),"s: %empty;"])
    const bundle = exercise("ferry",[read("examples/strait.ferry")])
    for (const index of [0,1,2,3,4,5,6,7,8,9,10,11,12,bundle.image[10],bundle.image[11],bundle.image.length-1]) {
        const bad = structuredClone(bundle)
        bad.image[index] = 4294967295
        assert.throws(()=>machine.load(bad),/invalid/)
    }
    machine.load(bundle)
    assert.equal(machine.parse(read("examples/strait.ferry")).accepted,true)
    assert.throws(()=>machine.load({...bundle,rules:[]}),/rule count/)
    console.log("Compared",cases,"Wasm parses,",matches,"spans and",decisions,"committed actions with Blood")
} finally {
    rmSync(directory,{recursive:true,force:true})
}
