import {Shuttle} from "./runtime.mjs"
import {weave} from "./loom.js"
import {examples} from "./examples.js"

const ui = Object.fromEntries([...document.querySelectorAll("[id]")].map(element => [element.id, element]))
const encoder = new TextEncoder()
const sizes = [112, 98, 86, 78, 71, 64, 57, 49, 42, 36, 31, 26, 22, 18, 16]
const margin = 28
const mostNodes = 8000
const shades = ["violet", "teal", "white"]
const colors = [
    [/#.*/y, "comment"], [/%\w+/y, "directive"], [/"(?:[^"\\]|\\.)*"/y, "literal"], [/\/(?:[^/\\]|\\.)*\//y, "pattern"],
    [/@\s*\w+/y, "label"], [/\w+(?=\s*:)/y, "head"], [/\w+|\s+|./y, ""]
]
const pen = document.createElement("canvas").getContext("2d")
const calm = matchMedia("(prefers-reduced-motion: reduce)")

let engine, grammar, result, readings, spent, example, compiled, size = 80
let cursor = 0, reading = 0, chosen = null, stale = false, timer, writing

function make(tag, text = "", className = "") {
    const element = document.createElement(tag)
    element.textContent = text
    element.className = className
    return element
}

function button(text, act, className = "") {
    const element = make("button", text, className)
    element.type = "button"
    element.onclick = act
    return element
}

function measure(text, font) {
    pen.font = font
    return pen.measureText(text).width
}

const letters = text => measure(text, `500 ${size}px "Spline Sans Mono"`)

function fit() {
    const room = ui.loom.clientWidth
    const wide = measure(ui.line.value + "0", '500 100px "Spline Sans Mono"') / 100
    size = sizes.find(size => wide * size + 2 * margin <= room) ?? sizes.at(-1)
    ui.beam.style.setProperty("--size", size + "px")
    ui.beam.style.setProperty("--caret", margin + letters(ui.line.value) + "px")
    ui.beam.style.width = Math.max(room, wide * size + 2 * margin) + "px"
}

function indexes(text) {
    const starts = [0]
    let bytes = 0, at = 0
    for (const letter of text) {
        bytes += encoder.encode(letter).length
        at += letter.length
        starts[bytes] = at
    }
    return byte => starts[byte] ?? text.length
}

function draw(fresh = false) {
    const line = ui.line.value
    const index = indexes(line)
    const nodes = readings ? readings.trees?.[reading] ?? [] : result.nodes
    const count = readings ? nodes.length : Math.min(cursor, nodes.length)
    if (count > mostNodes) {
        ui.weave.style.height = ""
        return ui.weave.replaceChildren(make("p", `${count.toLocaleString("en")} nodes are too many to draw here.`))
    }
    const plan = weave({
        nodes, visible: grammar.visible, count, room: +getComputedStyle(ui.weave).getPropertyValue("--room"),
        place: byte => margin + letters(line.slice(0, index(byte))),
        measure: text => measure(text, '600 14px "Spline Sans Mono"')
    })
    const threads = plan.threads.map(thread => {
        const element = make("i", "", "thread " + (thread.level ? shades[thread.level % 3] : ""))
        element.classList.toggle("loose", thread.loose)
        element.classList.toggle("fresh", fresh && thread.id === count - 1)
        Object.assign(element.style, {left: thread.x + "px", top: thread.from + "px", height: thread.to - thread.from + "px"})
        return element
    })
    const ribbons = plan.ribbons.map((piece, i, {length}) => {
        const element = button("", () => choose(piece), "ribbon " + shades[piece.level % 3])
        element.classList.toggle("fresh", fresh && piece.id === count - 1)
        Object.assign(element.style, {left: piece.left + "px", top: piece.top + "px", width: piece.right - piece.left + "px", height: plan.height + "px"})
        element.append(make("span", piece.fits || piece.squeezes ? piece.label : "", piece.squeezes ? "small" : ""))
        element.setAttribute("aria-label", `${piece.label} reads ${line.slice(index(piece.start), index(piece.end)) || "nothing"}`)
        element.dataset.id = piece.id
        element.tabIndex = i === length - 1 ? 0 : -1
        element.onfocus = () => element.matches(":focus-visible") && point(piece)
        element.onblur = () => point(chosen)
        element.onpointerenter = event => event.pointerType === "mouse" && point(piece)
        element.onpointerleave = () => point(chosen)
        return element
    })
    ui.weave.style.height = plan.floor + 12 + "px"
    ui.weave.replaceChildren(...threads, ...ribbons)
    point(chosen)
}

function choose(piece) {
    chosen = chosen?.id === piece.id ? null : piece
    point(chosen)
}

function point(piece) {
    for (const ribbon of ui.weave.querySelectorAll(".ribbon")) ribbon.classList.toggle("chosen", +ribbon.dataset.id === piece?.id)
    const fault = !readings && cursor === result?.steps.length ? result?.error : readings?.error
    const line = ui.line.value + " "
    const index = indexes(line)
    const from = index(piece ? piece.start : fault?.at ?? 0)
    const token = result?.tokens.find(token => token.start === fault?.at)
    const to = piece ? index(piece.end) : token ? index(token.end) : from + String.fromCodePoint(line.codePointAt(from) ?? 32).length
    const left = letters(line.slice(0, from))
    ui.span.className = piece ? "on" : fault ? "wrong" : ""
    ui.span.style.left = margin + left + "px"
    ui.span.style.width = letters(line.slice(0, to)) - left + "px"
    light(piece?.rule)
}

function light(rule) {
    const lines = text => text.split("\n").length - 1
    let from = -1, to = -1
    if (rule && ui.grammar.value === compiled) {
        const index = indexes(compiled)
        const {at} = grammar.rules[rule]
        const next = Math.min(...grammar.rules.filter((other, id) => other.at > at && grammar.visible[id]).map(other => other.at))
        const text = compiled.slice(index(at), Number.isFinite(next) ? index(next) : undefined)
        from = lines(compiled.slice(0, index(at)))
        to = from + lines(text.replace(/(;\s*\w+\s*:)?[\s;|]*$/, ""))
    }
    for (const [i, line] of [...ui.tint.children].entries()) line.classList.toggle("lit", i >= from && i <= to)
}

function tint() {
    const rows = ui.grammar.value.split("\n").map(line => {
        const row = make("span")
        for (let at = 0; at < line.length;) {
            for (const [pattern, name] of colors) {
                pattern.lastIndex = at
                const text = pattern.exec(line)?.[0]
                if (!text) continue
                row.append(name ? make("b", text, name) : text)
                at += text.length
                break
            }
        }
        row.append("\n")
        return row
    })
    ui.tint.replaceChildren(...rows)
    ui.grammar.style.height = ui.tint.offsetHeight + "px"
}

function seek(step, fresh = false) {
    cursor = Math.max(0, Math.min(result.steps.length, step))
    chosen = null
    ui.step.value = cursor
    const action = result.steps[cursor - 1]
    const token = action && result.tokens[action.token]?.text
    const rule = action && grammar.rules[action.rule]
    const text = {
        shift: `shift ${token}`, accept: "accept", reduce: `reduce ${rule?.label || grammar.symbols[rule?.head]}`
    }[action?.operation] ?? "start"
    ui.action.textContent = `${cursor} of ${result.steps.length}, ${text}`
    draw(fresh)
}

function pause() {
    clearInterval(timer)
    timer = null
    ui.play.textContent = "Play the steps"
}

function play(pace) {
    pause()
    if (cursor === result.steps.length) seek(0)
    ui.play.textContent = "Pause"
    timer = setInterval(() => {
        seek(cursor + 1, true)
        if (cursor === result.steps.length) pause()
    }, pace)
}

function insert(text) {
    ui.line.value = text
    read()
    ui.line.focus({preventScroll: true})
}

function list(names) {
    const some = names.slice(0, 7).join(", ")
    return names.length > 7 ? some + " and more" : some
}

function judge() {
    ui.verdict.className = "verdict"
    ui.steps.hidden = Boolean(readings)
    if (stale) return ui.verdict.replaceChildren("This is the tree for the last rules that worked.")
    if (readings?.error || result?.error) {
        const [problem] = (readings?.error ?? result.error).message.split(", expected ")
        ui.verdict.classList.add("bad")
        ui.verdict.replaceChildren(make("strong", problem[0].toUpperCase() + problem.slice(1) + "."))
        if (!result) return
        if (result.expected.length) ui.verdict.append(` Here it could read ${list(result.expected.map(id => id ? grammar.symbols[id] : "the end"))}. `)
        const {text} = engine.repair(grammar.source, ui.line.value)
        if (text) ui.verdict.append(button(`Repair to ${text}`, () => insert(text)))
        return
    }
    if (readings) {
        const {count, exact, trees} = readings
        const many = count === null ? "in endlessly many ways" : count === 1 ? "in one way" : `in ${exact ? "" : "more than "}${count.toLocaleString("en")} ways`
        ui.verdict.replaceChildren(make("strong", `These rules can read this line ${many}.`), " ")
        if (trees.length > 1) {
            const next = button("", () => {
                reading = (reading + 1) % trees.length
                chosen = null
                draw()
                name()
            })
            const which = make("span")
            const name = () => {
                which.textContent = `This is number ${reading + 1}. `
                next.textContent = `Show number ${(reading + 1) % trees.length + 1}`
            }
            name()
            ui.verdict.append(which, next)
        } else ui.verdict.append("Other lines have more.")
        return
    }
    const tokens = result.tokens.filter(token => !token.skipped).length
    ui.verdict.replaceChildren(make("strong", `Read as one ${grammar.symbols[grammar.start]}.`),
        ` ${tokens} token${tokens === 1 ? "" : "s"}, ${result.steps.length} steps, ${grammar.states.length} states. Rules and line took ${spent} ms.`)
}

function warn() {
    const conflict = grammar.conflicts[0]
    if (!conflict) return ui.fault.replaceChildren()
    const count = grammar.conflicts.length
    const [title, prefix] = conflict.text.split("\n")
    const next = title.split(" on ")[1]
    ui.fault.replaceChildren(make("strong", `${count} conflict${count === 1 ? "" : "s"}.`),
        ` After ${prefix.replace("  viable prefix: ", "")}, ${next === "$" ? "the end of the line" : "the next " + next} could ${title.startsWith("shift") ? "go on or end the rule" : "end two rules"}.`)
    if (conflict.input) ui.fault.append(" Shortest text that gets there: ", make("code", conflict.input))
}

function read() {
    pause()
    chosen = null
    reading = 0
    const begin = performance.now()
    if (ui.grammar.value !== compiled) {
        const next = engine.describe(ui.grammar.value)
        stale = Boolean(next.error)
        if (stale) {
            const line = ui.grammar.value.slice(0, indexes(ui.grammar.value)(next.error.at)).split("\n").length
            ui.fault.replaceChildren(make("strong", `Line ${line}:`), ` ${next.error.message}`)
        } else {
            grammar = next
            compiled = ui.grammar.value
            warn()
            clearTimeout(writing)
            writing = setTimeout(write, 200)
        }
    } else if (stale) {
        stale = false
        warn()
    }
    ui.loom.classList.toggle("stale", stale)
    readings = grammar.conflicts.length ? engine.readings(grammar, ui.line.value) : null
    result = readings ? null : engine.parse(grammar, ui.line.value)
    spent = Math.max(.1, performance.now() - begin).toFixed(1)
    fit()
    judge()
    ui.explore.href = "explorer/" + address()
    ui.explore.hidden = Boolean(readings)
    if (readings) return draw()
    ui.step.max = result.steps.length
    seek(result.steps.length)
}

function write() {
    const parser = grammar.conflicts.length ? null : engine.emit(grammar.source)
    ui.parser.textContent = parser ?? "These rules have conflicts.\nSettle them, and the parser is here."
    ui.lines.hidden = !parser
    ui.lines.textContent = parser ? ` of ${parser.trimEnd().split("\n").length} lines` : ""
    ui.copy.disabled = ui.save.disabled = !parser
    ui.parser.parentElement.scrollTop = parser ? parser.slice(0, parser.indexOf("pub enum Case")).split("\n").length * 21 - 42 : 0
}

const address = () => "#" + new URLSearchParams({grammar: ui.grammar.value, line: ui.line.value})

function load(next) {
    ui.grammar.value = next.grammar
    ui.line.value = next.line
    tint()
    read()
}

function pick(next) {
    example = next
    for (const [i, tab] of [...ui.examples.children].entries()) tab.setAttribute("aria-pressed", examples[i] === example)
    const tries = example.tries.map(change => button(change.title, () => load({...example, ...change})))
    ui.tries.replaceChildren(...tries)
    load(example)
}

async function copy(element, text) {
    const before = element.textContent
    try {
        await navigator.clipboard.writeText(text)
        element.textContent = "Copied"
    } catch {
        element.textContent = "The browser refused"
    }
    setTimeout(() => { element.textContent = before }, 1600)
}

function connect() {
    ui.examples.append(...examples.map(item => button(item.title, () => pick(item))))
    ui.line.oninput = read
    ui.line.onfocus = () => ui.beam.classList.add("touched")
    ui.weave.onkeydown = event => {
        const step = {ArrowLeft: -1, ArrowUp: -1, ArrowRight: 1, ArrowDown: 1}[event.key]
        const ribbons = [...ui.weave.querySelectorAll(".ribbon")]
        const next = step && ribbons[ribbons.indexOf(event.target) + step]
        if (!next) return
        event.preventDefault()
        event.target.tabIndex = -1
        next.tabIndex = 0
        next.focus()
    }
    ui.grammar.oninput = () => { tint(); read() }
    ui.step.oninput = () => { pause(); seek(+ui.step.value) }
    ui.play.onclick = () => timer ? pause() : play(340)
    ui.again.onclick = () => load(example)
    ui.link.onclick = () => copy(ui.link, location.href.split("#")[0] + address())
    ui.copy.onclick = () => copy(ui.copy, ui.parser.textContent)
    ui.save.onclick = () => {
        const link = make("a")
        link.href = URL.createObjectURL(new Blob([ui.parser.textContent], {type: "text/plain"}))
        link.download = "parser.blood"
        link.click()
        setTimeout(() => URL.revokeObjectURL(link.href), 1000)
    }
    let wide = ui.loom.clientWidth
    new ResizeObserver(() => {
        if (ui.loom.clientWidth === wide) return
        wide = ui.loom.clientWidth
        fit()
        draw()
    }).observe(ui.loom)
}

function share() {
    const shared = new URLSearchParams(location.hash.slice(1))
    if (shared.has("grammar")) load({grammar: shared.get("grammar"), line: shared.get("line") ?? ""})
    return shared.has("grammar")
}

async function start() {
    const fonts = ["500", "600"].map(weight => document.fonts.load(`${weight} 80px "Spline Sans Mono"`))
    const [bytes] = await Promise.all([fetch("shuttle.wasm").then(reply => reply.arrayBuffer()), ...fonts])
    engine = new Shuttle(bytes)
    connect()
    pick(examples[0])
    addEventListener("hashchange", share)
    if (!share() && !calm.matches) play(80)
}

start().catch(error => {
    ui.verdict.className = "verdict bad"
    ui.verdict.textContent = `The parser did not load: ${error.message}`
})
