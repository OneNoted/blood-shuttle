const ui = Object.fromEntries([...document.querySelectorAll("[id]")].map(e=>[e.id,e]))
const resources = JSON.parse(ui.data.textContent)
const engine = new Shuttle(Uint8Array.from(atob(resources.wasm),c=>c.charCodeAt(0)))
const library = resources.languages
const $ = (tag,text="",className="") => {
    const node = document.createElement(tag)
    node.textContent = text
    node.className = className
    return node
}
const control = (label,handler,cls="plain") => {
    const node = $("button",label,cls)
    node.onclick = handler
    return node
}
const shorten = (s,max=32) => s.length>max ? s.slice(0,max-1)+"…" : s
const choice = (title,index) => new Option(title,String(index))
const utf = new TextEncoder()
const decode = new TextDecoder("utf-8",{ignoreBOM:true})
const names = {shift:"Shift",reduce:"Reduce",accept:"Accept",error:"Error",start:"Start"}
let entry, bundle, g, result, raw, timer, pending, selected, focusedOffset
let tab = "tree", cursor = 0, pageState = 0, zoom = 0

function failure(error) {
    ui.alert.querySelector("p").textContent = error.message
    ui.alert.showModal()
}

function symbolName(id) {
    return id===0 ? "End of input" : shorten(g.symbols[id] || "?",55)
}

function production(id,dot) {
    const rule = g.rules[id]
    const symbols = rule.body.map(symbolName)
    if (dot!==undefined) symbols.splice(dot,0,"•")
    return symbolName(rule.head)+" → "+(symbols.join(" ") || "ε")
}

function locateRange(start,end) {
    const before = decode.decode(raw.subarray(0,start))
    const after = decode.decode(raw.subarray(0,end))
    ui.input.focus({preventScroll:true})
    ui.input.setSelectionRange(before.length,after.length)
    ui.input.scrollTop = Math.max(0,(before.split("\n").length-2)*25)
}

function goSource(offset) {
    focusedOffset = offset
    view("source")
}

function selectNode(id,node) {
    selected = id
    locateRange(node.start,node.end)
    for (const cell of ui.diagram.querySelectorAll(".node")) cell.classList.toggle("chosen",+cell.dataset.id===id)
    const range = node.start+"–"+node.end
    const description = node.rule ? production(node.rule) : node.symbol+" = "+JSON.stringify(node.text)
    ui.details.replaceChildren($("span",range),$("code",description))
    const offset = node.rule ? g.rules[node.rule].at : g.token_offsets[result.steps[id].lookahead]
    ui.details.append(control("Show rule",()=>goSource(offset)))
    markToken(node.start)
}

function markToken(start) {
    for (const t of ui.tokens.children) t.classList.toggle("selected",+t.dataset.byte===start)
}

function tokenTable() {
    ui.tokens.replaceChildren()
    const tokens = result.tokens.filter(t=>ui.trivia.checked || !t.skipped)
    ui.count.textContent = tokens.length
    for (const t of tokens.slice(0,600)) {
        const row = control("",()=>{
            const id = result.steps.findIndex(s=>s.operation==="shift" && s.start===t.start)
            if (id!==-1) {
                seek(result.steps.length)
                view("tree")
                selectNode(id,{...t,rule:0,symbol:symbolName(t.symbol)})
                ui.diagram.querySelector(".chosen")?.scrollIntoView({block:"nearest",inline:"nearest"})
            } else {
                locateRange(t.start,t.end)
                markToken(t.start)
            }
        },"token"+(t.skipped?" skip":""))
        row.dataset.byte=t.start
        row.title = g.modes[t.mode]+" · "+symbolName(t.symbol)
        row.append($("span",shorten(t.skipped?JSON.stringify(t.text):t.text,50)),
                   $("span",symbolName(t.symbol),"kind"),$("span",t.start+"–"+t.end))
        ui.tokens.append(row)
    }
    if (!tokens.length) ui.tokens.append($("p","No matched tokens","message"))
    if (tokens.length>600) ui.tokens.append($("p","Showing the first 600 tokens","message"))
}

function status() {
    const issue = result.error
    const ok = result.accepted
    ui.save.disabled = !ok
    ui.status.className = ok?"":"bad"
    ui.hints.replaceChildren()
    if (ok) {
        ui.status.replaceChildren($("strong","✓"),$("b","Accepted"),$("span",result.tree.nodes.length+" nodes · "+result.bytes+" bytes"))
        return
    }
    const before = decode.decode(raw.subarray(0,issue.at)).split("\n")
    const where = "Line "+before.length+", column "+(Array.from(before.at(-1)).length+1)
    const label = issue.status===13?"Unexpected "+symbolName(issue.symbol):
        issue.status===12?"Unclosed "+g.modes[issue.mode]+" mode":issue.message
    ui.status.replaceChildren($("strong","!"),$("b",label),control(where,()=>{
        const token = result.tokens.find(t=>t.start===issue.at)
        locateRange(issue.at,token?.end ?? issue.at)
    }))
    if (result.expected.length) {
        ui.hints.append("Expected ")
        for (const id of result.expected.slice(0,14)) {
            const insert = g.spellings[id]
            const button = control(symbolName(id),()=>{
                locateRange(issue.at,issue.at)
                ui.input.setRangeText(insert,ui.input.selectionStart,ui.input.selectionStart,"end")
                analyze()
            })
            button.disabled=!insert
            button.title=insert?"Try inserting "+JSON.stringify(insert):"No sample text"
            ui.hints.append(button)
        }
    }
}

function analyze() {
    pause()
    clearTimeout(pending)
    pending=null
    const source=ui.input.value
    raw = utf.encode(source.length>32768 ? source.slice(0,32769) : source)
    selected = -1
    ui.lines.textContent=Array.from({length:raw.length>32768?1:source.split("\n").length},(_,i)=>i+1).join("\n")
    ui.lines.scrollTop=ui.input.scrollTop
    try {
        result = raw.length>32768 ? {tokens:[],steps:[],expected:[],accepted:false,error:{at:0,message:"Input exceeds 32 KiB"}} : engine.parse(ui.input.value)
        status()
        tokenTable()
        ui.timeline.max = result.steps.length
        zoom = 0
        seek(result.steps.length)
    } catch (e) {
        failure(e)
    }
}

function fitCanvas(w,h) {
    const margin=20
    const fit=Math.min(1.16,(ui.viewport.clientWidth-margin*2)/w,(ui.viewport.clientHeight-margin*2)/h)
    const scale=zoom || Math.max(.40,fit)
    ui.fit.textContent=Math.round(scale*100)+"%"
    ui.fit.dataset.scale=scale
    ui.canvas.style.width=Math.ceil(w*scale+margin*2)+"px"
    ui.canvas.style.height=Math.ceil(h*scale+margin*2)+"px"
    ui.diagram.style.transform="translate("+margin+"px,"+margin+"px) scale("+scale+")"
    if (!zoom) {
        ui.viewport.scrollLeft=(ui.canvas.offsetWidth-ui.viewport.clientWidth)/2
        ui.viewport.scrollTop=0
    }
}

function treeView() {
    const layer = ui.diagram
    layer.replaceChildren()
    ui.details.replaceChildren()
    if (!cursor || cursor>1800) {
        const hint=cursor>1800?"More than 1,800 actions. Inspect the trace or step back to a smaller tree.":result.error?"Check the input error to start parsing.":"Play the trace to build the tree."
        layer.append($("div",hint,"message"))
        layer.style.width="300px"
        fitCanvas(300,100)
        return
    }
    const {roots,nodes,parents} = engine.forest(cursor)
    const synthetic = roots.length!==1
    if (synthetic) {
        nodes.push({label:"Stack",symbol:roots.length+" roots",rule:0})
        parents.push(nodes.length)
    }
    const root=nodes.length-1
    const labels = nodes.map((node,id)=>{
        const top = node.label || (node.rule ? node.symbol : node.text)
        const bottom = node.label || !node.rule ? node.symbol : "rule "+node.rule
        return [shorten(top,17),shorten(bottom,17)]
    })
    const widths = nodes.map((node,i)=>{
        if (!ui.helpers.checked && i!==root && g.visible?.[node.rule]===false) return 0
        const [title,subtitle] = labels[i]
        return Math.max(50,Math.round(title.length*8.6+22),Math.round(subtitle.length*7+18))
    })
    const layout = engine.layout(parents,widths,14)
    const height=layout.depth*84+46
    const w=layout.width
    const ns="http://www.w3.org/2000/svg"
    const svg=document.createElementNS(ns,"svg")
    svg.setAttribute("width",w)
    svg.setAttribute("height",height)
    const path=document.createElementNS(ns,"path")
    const lines=[]
    const buttons=document.createDocumentFragment()
    for (const [i,position] of layout.nodes.entries()) {
        if (!widths[i]) continue
        const node=nodes[i], [a,b]=labels[i]
        const x=position.x, y=84*position.level
        if (position.parent!==nodes.length) {
            const p=layout.nodes[position.parent]
            const x1=p.x+widths[position.parent]/2
            const x2=x+widths[i]/2
            const y1=p.level*84+46
            const middle=(y1+y)/2
            lines.push("M"+x1+" "+y1+" C"+x1+" "+middle+" "+x2+" "+middle+" "+x2+" "+y)
        }
        const fake=synthetic && i===root
        const cls=fake?"stack":i===root?"root":node.rule?"branch":"leaf"
        const button=control("",()=>selectNode(i,node),"node "+cls+(i===selected?" chosen":""))
        button.dataset.id=i
        button.append($("span",a),$("small",b))
        Object.assign(button.style,{left:x+"px",top:y+"px",width:widths[i]+"px"})
        if (fake) { button.onclick=null; button.disabled=true }
        else button.title=(node.rule?production(node.rule):node.text)+" · bytes "+node.start+"–"+node.end
        buttons.append(button)
    }
    path.setAttribute("d",lines.join(" "))
    path.setAttribute("fill","none")
    path.setAttribute("stroke","#a3aac9")
    path.setAttribute("stroke-width","1.7")
    svg.append(path)
    layer.style.width=w+"px"
    layer.append(svg,buttons)
    fitCanvas(w,height)
    ui.details.append($("span",layout.count+" displayed · Select a node to locate its input and rule"))
    if (selected>=0 && nodes[selected] && selected<parents.length-Number(synthetic)) {
        const node=nodes[selected]
        ui.details.replaceChildren($("code",node.rule?production(node.rule):node.symbol+" = "+JSON.stringify(node.text)),
            control("Show rule",()=>goSource(node.rule?g.rules[node.rule].at:g.token_offsets[result.steps[selected].lookahead])))
    }
}
function describe(step) {
    if (step.operation==="reduce") return production(step.rule)
    if (step.operation==="shift") return symbolName(step.lookahead)+"  "+JSON.stringify(shorten(result.tokens[step.slot].text))
    return "Complete "+symbolName(g.image[7])
}

function traceView() {
    ui.trace.replaceChildren()
    const first = Math.max(0,cursor-151)
    const end = Math.min(result.steps.length,first+300)
    if (first) ui.trace.append(control("Earlier steps",()=>seek(first)))
    if (!end) ui.trace.append($("p","No committed parser actions","message"))
    for (let i=first;i<end;i++) {
        const step=result.steps[i]
        const row=control("",()=>seek(i+1),"row"+(i+1===cursor?" selected":""))
        row.append($("span",i+1),$("b",names[step.operation]),$("code",describe(step)),
                   $("span",step.state+" → "+step.target,"muted"))
        ui.trace.append(row)
    }
    if (end<result.steps.length) ui.trace.append(control("Later steps",()=>seek(end+1)))
    const active=ui.trace.querySelector(".selected")
    if (active) ui.trace.scrollTop=active.offsetTop-ui.trace.clientHeight/2
}

function openState(id) {
    pageState=id
    view("states")
}

function stateView() {
    ui.states.replaceChildren()
    if (!bundle.states) {
        ui.states.append($("p","Use an explore bundle for item sets and transitions.","message"))
        return
    }
    const row=bundle.states[pageState]
    const selector=$("select")
    selector.setAttribute("aria-label","Inspect state")
    for (let i=0;i<bundle.states.length;i++) selector.append(choice("State "+i,i))
    selector.value=pageState
    selector.onchange=()=>openState(+selector.value)
    ui.states.append(selector,$("span",g.algorithm.toUpperCase()+" · "+bundle.states.length+" states","muted"))
    if (pageState) {
        const origin=$("p","Reached from ","item")
        origin.append(control("State "+row.parent,()=>openState(row.parent))," on "+symbolName(row.via))
        ui.states.append(origin)
    }
    ui.states.append($("h3","Decisions"))
    for (const action of row.actions) {
        const line=$("div",symbolName(action.symbol)+"  ·  "+action.operation+" ","item")
        if (action.operation==="reduce") line.append(control(production(action.target),()=>goSource(g.rules[action.target].at)))
        else if (action.operation!=="accept") line.append(control("State "+action.target,()=>openState(action.target)))
        ui.states.append(line)
    }
    ui.states.append($("h3","Items"))
    for (const item of row.items.slice(0,200)) {
        const line=$("div",production(item.rule,item.dot),"item")
        if (item.lookahead.length) line.append($("span","  ["+item.lookahead.slice(0,32).map(symbolName).join(", ")+"]","muted"))
        ui.states.append(line)
    }
    if (row.items.length>200) ui.states.append($("p","Showing the first 200 items.","muted"))
    ui.states.scrollTop=0
}

function sourceView() {
    const bytes=utf.encode(g.source)
    const target=bundle.definitions?.find(x=>x.start<=focusedOffset && x.end>focusedOffset)
    const pre=$("pre")
    if (target) {
        pre.append(decode.decode(bytes.subarray(0,target.start)),
            $("mark",decode.decode(bytes.subarray(target.start,target.end))),
            decode.decode(bytes.subarray(target.end)))
    } else pre.textContent=g.source
    ui.source.replaceChildren(pre)
    if (bundle.starters?.examples.length) {
        const samples=bundle.starters
        ui.source.append($("h3","Try a production"))
        const reach=samples.covered+" of "+(g.rules.length-1)+" rules covered"
        ui.source.append($("p",reach+(samples.limited?" · partial sample set":""),"muted"))
        for (const [i,sample] of samples.examples.entries()) {
            ui.source.append(control(shorten(sample.title,42),()=>{
                ui.example.value=entry.examples.length+i
                applyExample(sample)
                view("tree")
            }))
        }
    }
    if (bundle.relations?.length) {
        ui.source.append($("h3","Nonterminals"))
        for (const r of bundle.relations.slice(0,100)) {
            const row=$("div",symbolName(r.symbol)+(r.nullable?" · nullable":""),"item")
            const format=list=>list.slice(0,30).map(symbolName).join(", ")+(list.length>30?" …":"")
            row.append($("div","First  "+format(r.first),"muted"),$("div","Follow  "+format(r.follow),"muted"))
            ui.source.append(row)
        }
    }
    ui.source.scrollTop=Math.max(0,(pre.querySelector("mark")?.offsetTop || 0)-80)
}

function render() {
    if (tab==="tree") treeView()
    if (tab==="trace") traceView()
    if (tab==="states") stateView()
    if (tab==="source") sourceView()
}

function view(name) {
    pause()
    tab=name
    for (const button of ui.tabs.children) {
        const active=button.dataset.tab===name
        button.setAttribute("aria-pressed",active)
        ui[button.dataset.tab].hidden=!active
    }
    render()
}

function seek(id) {
    cursor=Math.max(0,Math.min(result.steps.length,id))
    selected=-1
    const action=result.steps[cursor-1]
    const end=cursor===result.steps.length
    const failure=end && !result.accepted
    const type=failure?"error":action?.operation || "start"
    ui.operation.textContent=names[type]
    ui.operation.className=type
    ui.actionText.textContent=failure?result.error.message:action?describe(action):"Ready to read the first token"
    pageState=failure?(result.error.state??0):(action?.target??0)
    ui.jump.textContent="State "+pageState
    ui.timeline.value=cursor
    ui.step.value=cursor+" / "+result.steps.length
    ui.back.disabled=ui.home.disabled=!cursor
    ui.next.disabled=ui.end.disabled=end
    ui.play.disabled=!result.steps.length
    if (end) pause()
    if (!end) markToken(action?.start??-1)
    else markToken(-1)
    render()
}

function pause() {
    clearInterval(timer)
    timer=null
    ui.play.textContent="▶"
    ui.play.setAttribute("aria-label","Play trace")
}

function play() {
    if (timer) { pause(); return }
    if (cursor===result.steps.length) seek(0)
    ui.play.textContent="Ⅱ"
    ui.play.setAttribute("aria-label","Pause trace")
    timer=setInterval(()=>seek(cursor+1),650)
}

function setExample(i) {
    ui.example.value=i
    const sample=entry.examples[i] ?? bundle.starters.examples[i-entry.examples.length]
    applyExample(sample)
}

function applyExample(sample) {
    ui.input.value=sample.text
    ui.input.scrollTop=0
    ui.tokens.scrollTop=0
    focusedOffset=undefined
    analyze()
}

function switchLanguage(index) {
    const language=library[index]
    const candidate=language.bundle
    try { engine.load(candidate.grammar) }
    catch (error) { if (g) engine.load(g); throw error }
    entry=language
    bundle=candidate
    g=bundle.grammar
    ui.grammar.value=index
    ui.example.replaceChildren(...entry.examples.map((e,i)=>choice(e.title,i)))
    const starters=bundle.starters?.examples || []
    if (starters.length) {
        const group=$("optgroup")
        group.label="Verified productions"
        for (const [i,item] of starters.entries()) group.append(choice(shorten(item.title,42),entry.examples.length+i))
        ui.example.append(group)
    }
    setExample(0)
}

function openBundle(payload) {
    const image=payload?.grammar ?? payload
    if (!["slr","lr1","lalr"].includes(image?.algorithm)) throw Error("Unsupported parser strategy")
    if (payload?.image) return {grammar:payload}
    const {grammar,states,definitions,relations,starters}=payload
    if (starters!==undefined && (!Array.isArray(starters?.examples) || starters.examples.length>24 ||
        !Number.isInteger(starters.covered) || !starters.examples.every(item=>typeof item.title==="string" &&
        typeof item.text==="string" && item.text.length<=32768))) throw Error("Invalid starter examples")
    if (!grammar?.image || !Array.isArray(states) || states.length!==grammar.image[6] || states.length>4096 ||
        !Array.isArray(definitions) || !Array.isArray(relations)) throw Error("Expected an explore or web grammar bundle")
    const index=(id,n)=>Number.isInteger(id) && id>=0 && id<n
    const symbol=id=>index(id,grammar.symbols.length)
    const list=xs=>Array.isArray(xs) && xs.every(symbol)
    for (const row of states) {
        if (!index(row.parent,states.length) || !symbol(row.via) ||
            !row.actions.every(a=>symbol(a.symbol) && ["shift","accept","reduce","goto"].includes(a.operation) &&
            index(a.target,a.operation==="reduce"?grammar.rules.length:states.length)) ||
            !row.items.every(item=>index(item.rule,grammar.rules.length) && list(item.lookahead))) throw Error("Invalid inspector row")
    }
    if (!relations.every(r=>symbol(r.symbol) && list(r.first) && list(r.follow)) ||
        !definitions.every(d=>index(d.start,4194305) && index(d.end,4194305))) throw Error("Invalid grammar metadata")
    return payload
}

ui.grammar.onchange=()=>switchLanguage(+ui.grammar.value)
ui.example.onchange=()=>setExample(+ui.example.value)
ui.reset.onclick=()=>setExample(+ui.example.value)
ui.showTokens.onclick=()=>{
    const expanded=ui.tokenPanel.classList.toggle("expanded")
    ui.showTokens.setAttribute("aria-expanded",expanded)
}
ui.trivia.onchange=tokenTable
ui.input.onscroll=()=>{ ui.lines.scrollTop=ui.input.scrollTop }
ui.input.oninput=()=>{
    ui.save.disabled=true
    pause()
    clearTimeout(pending)
    pending=setTimeout(analyze,110)
}
ui.input.onblur=()=>{ if (pending) { clearTimeout(pending); pending=null; analyze() } }
ui.helpers.onchange=()=>{ selected=-1; treeView() }
ui.home.onclick=()=>{ pause(); seek(0) }
ui.next.onclick=()=>{ pause(); seek(cursor+1) }
ui.back.onclick=()=>{ pause(); seek(cursor-1) }
ui.end.onclick=()=>{ pause(); seek(result.steps.length) }
ui.play.onclick=play
ui.timeline.oninput=()=>{ pause(); seek(+ui.timeline.value) }
ui.jump.onclick=()=>openState(pageState)
ui.fit.onclick=()=>{ zoom=0; treeView() }
ui.smaller.onclick=()=>{ zoom=Math.max(.15,+ui.fit.dataset.scale/1.2); treeView() }
ui.larger.onclick=()=>{ zoom=Math.min(2,+ui.fit.dataset.scale*1.2); treeView() }
ui.viewport.onkeydown=e=>{
    if (e.key==="ArrowLeft") ui.back.click()
    else if (e.key==="ArrowRight") ui.next.click()
    else return
    e.preventDefault()
}
ui.save.onclick=()=>{
    const download=$("a")
    download.href=URL.createObjectURL(new Blob([JSON.stringify(result.tree,null,2)],{type:"application/json"}))
    download.download="tree.json"
    download.click()
    setTimeout(()=>URL.revokeObjectURL(download.href),1000)
}
ui.open.onclick=()=>ui.file.click()
ui.help.onclick=()=>ui.guide.showModal()
ui.file.onchange=async()=>{
    const file=ui.file.files[0]
    if (!file) return
    ui.file.value=""
    try {
        if (file.size>8388608) throw Error("Bundles must fit in 8 MiB")
        const candidate=openBundle(JSON.parse(await file.text()))
        const examples=candidate.starters?.examples.length ? [] : [{title:"Empty",text:""}]
        const item={title:shorten(file.name),examples,bundle:candidate}
        if (library.length>=24) throw Error("Reload to open more bundles")
        const index=library.length
        library.push(item)
        ui.grammar.append(choice(item.title,index))
        try { switchLanguage(index) }
        catch(e) { library.pop(); ui.grammar.lastChild.remove(); throw e }
    } catch (e) { failure(e) }
}
for (const b of ui.tabs.children) b.onclick=()=>view(b.dataset.tab)
for (const [i,item] of library.entries()) ui.grammar.append(choice(item.title,i))
switchLanguage(0)
new ResizeObserver(()=>{ if (tab==="tree" && result) treeView() }).observe(ui.viewport)
