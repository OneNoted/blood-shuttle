import {spawn} from "node:child_process"
import {createServer} from "node:http"
import {mkdtempSync,readFileSync,writeFileSync,rmSync} from "node:fs"
import {pathToFileURL} from "node:url"
import {tmpdir} from "node:os"
import {join,resolve} from "node:path"
import {once} from "node:events"
import assert from "node:assert/strict"

const profile=mkdtempSync(join(tmpdir(),"shuttle-"))
const browser=spawn(process.env.CHROMIUM || "chromium",[
    "--headless","--disable-extensions","--disable-gpu","--disable-background-networking","--disable-sync","--disable-default-apps",
    "--disable-component-update","--disable-breakpad","--no-first-run","--no-default-browser-check",
    "--metrics-recording-only","--renderer-process-limit=1","--remote-debugging-pipe","--user-data-dir="+profile,
    "about:blank"
],{stdio:["ignore","ignore","pipe","pipe","pipe"]})
const kinds={html:"text/html",js:"text/javascript",mjs:"text/javascript",css:"text/css",svg:"image/svg+xml",wasm:"application/wasm"}
const site=createServer((request,reply)=>{
    const {pathname}=new URL(request.url,"http://site")
    const file="build/site"+pathname+(pathname.endsWith("/")?"index.html":"")
    reply.setHeader("content-type",kinds[file.split(".").pop()]??"application/octet-stream")
    reply.end(readFileSync(file))
}).listen(0,"127.0.0.1")
await once(site,"listening")
const home=`http://127.0.0.1:${site.address().port}/`
const calls=new Map()
const errors=[]
let sequence=0,sessionId,buffer="",stderr=""
const sleep=ms=>new Promise(r=>setTimeout(r,ms))
browser.stderr.on("data",chunk=>{ stderr=(stderr+chunk).slice(-2000) })
browser.stdio[4].setEncoding("utf8")
browser.stdio[4].on("data",chunk=>{
    buffer+=chunk
    const frames=buffer.split("\0")
    buffer=frames.pop()
    for (const frame of frames) {
        const message=JSON.parse(frame)
        if (message.method==="Runtime.exceptionThrown") errors.push(message.params.exceptionDetails.exception?.description)
        if (message.method==="Network.requestWillBeSent" && !["file:",home].some(start=>message.params.request.url.startsWith(start))) {
            errors.push("Unexpected request "+message.params.request.url)
        }
        const pending=calls.get(message.id)
        if (!pending) continue
        calls.delete(message.id)
        clearTimeout(pending.timer)
        if (message.error) pending.reject(Error(message.error.message))
        else pending.resolve(message.result)
    }
})

function send(method,params={}) {
    return new Promise((resolve,reject)=>{
        const id=++sequence
        const timer=setTimeout(()=>reject(Error("Timed out in "+method+" "+stderr)),6000)
        calls.set(id,{resolve,reject,timer})
        browser.stdio[3].write(JSON.stringify({id,method,params,sessionId})+"\0")
    })
}

async function evaluate(expression) {
    const {result,exceptionDetails}=await send("Runtime.evaluate",{expression,returnByValue:true,awaitPromise:true})
    if (exceptionDetails) throw Error(exceptionDetails.exception?.description)
    return result.value
}

async function resize(width,height) {
    await send("Emulation.setDeviceMetricsOverride",{width,height,deviceScaleFactor:1,mobile:false})
    await sleep(100)
}

async function capture(name) {
    const {data}=await send("Page.captureScreenshot",{format:"png"})
    writeFileSync("build/"+name+".png",Buffer.from(data,"base64"))
}

async function interact() {
    await evaluate(`globalThis.pick = s=>document.querySelector(s)
        globalThis.count = s=>document.querySelectorAll(s).length
        globalThis.change = (id,index)=>{
            pick(id).selectedIndex=index
            pick(id).dispatchEvent(new Event("change"))
        }
        globalThis.edit = text=>{
            pick("#input").value=text
            pick("#input").dispatchEvent(new Event("input"))
        }
        globalThis.click = s=>pick(s).click()`)
    assert.equal(await evaluate('count(".node")'),17)
    assert.equal(await evaluate('count(".leaf")'),9)
    assert.equal(await evaluate('click(".node.root"); pick("#input").selectionEnd'),15)
    assert.match(await evaluate('click("#details button"); pick("#source mark").textContent'),/@add/)
    assert.equal(await evaluate('click("[data-tab=trace]"); count("#trace button.row")'),18)
    assert.equal(await evaluate('click("#trace button"); pick("#timeline").value'),"1")
    assert.equal(await evaluate('click("[data-tab=tree]"); count(".node")'),1)
    await evaluate('click("#next"); click("#jump")')
    assert.match(await evaluate('pick("#states").textContent'),/Decisions.*Items/)
    await evaluate('click("[data-tab=tree]"); edit("4 * (2 + 3")')
    await sleep(220)
    assert.equal(await evaluate('pick("#status").classList.contains("bad")'),true)
    assert.equal(await evaluate('Array.from(document.querySelectorAll("#hints button")).find(b=>b.textContent==="Close").click(); pick("#status b").textContent'),"Accepted")
    await evaluate('edit("2<3<4")')
    await sleep(200)
    assert.equal(await evaluate('click("#status button"); pick("#input").selectionStart'),3)
    const totals = await evaluate(`(()=>{
        const totals=[]
        for (let i=0;i<pick("#grammar").options.length;i++) {
            change("#grammar",i)
            const record=[pick("#grammar").value]
            for (let j=0;j<Math.min(5,pick("#example").options.length);j++) {
                change("#example",j)
                record.push(pick("#status b").textContent)
                if (pick("#alert").open) throw Error(pick("#alert p").textContent)
                click("#home")
                click("#next")
                click("#end")
            }
            totals.push(record)
        }
        return totals
    })()`)
    assert.equal(totals.length,7)
    for (const language of totals) assert.equal(language[1],"Accepted")
    assert.equal(await evaluate('change("#grammar",2); click("#trivia"); count(".token.skip")>0'),true)
    assert.equal(await evaluate('click("#helpers"); count(".node")>0'),true)
    await evaluate('change("#grammar",0); click("#helpers"); click("#trivia"); click("#play")')
    await sleep(800)
    assert.equal(await evaluate('click("#play"); +pick("#timeline").value>=1'),true)
    await evaluate('click("#end")')
    assert.equal(await evaluate('document.body.scrollWidth <= innerWidth'),true)
}

async function upload() {
    const open=async text=>{
        await evaluate(`(async()=>{
            const transfer = new DataTransfer()
            transfer.items.add(new File([${JSON.stringify(text)}],"sample.shuttle",{type:"text/plain"}))
            const input=pick("#file")
            input.files=transfer.files
            await input.onchange()
            return pick("#grammar").value
        })()`)
    }
    await open('s: "tick" ("!" | "?");')
    assert.equal(await evaluate('pick("#status b").textContent'),"Accepted")
    assert.equal(await evaluate('pick("#example").options.length'),2)
    await evaluate('edit("tick?")')
    await sleep(220)
    assert.equal(await evaluate('pick("#status b").textContent'),"Accepted")
    await open("bad")
    assert.equal(await evaluate('pick("#alert").open'),true)
    await evaluate('pick("#alert").close();edit("x".repeat(33000))')
    await sleep(220)
    assert.match(await evaluate('pick("#status b").textContent'),/32 KiB/)
}

async function landing() {
    await resize(1280,820)
    await send("Page.navigate",{url:home})
    for (let i=0;i<80 && !await evaluate('document.querySelector("#verdict strong")!==null');i++) await sleep(50)
    await evaluate(`globalThis.pick = s=>document.querySelector(s)
        globalThis.press = (s,text)=>Array.from(document.querySelectorAll(s)).find(b=>b.textContent.startsWith(text)).click()
        globalThis.say = ()=>pick("#verdict").textContent
        globalThis.ribbons = ()=>document.querySelectorAll(".ribbon").length`)
    const type=async text=>{
        await evaluate('pick("#line").select(); pick("#line").focus()')
        await send("Input.insertText",{text})
    }
    await type("1 + + 2")
    assert.match(await evaluate("say()"),/^Unexpected "\+"/)
    assert.equal(await evaluate('press("#verdict button","Repair"); pick("#line").value'),"1 + 0 + 2")
    assert.equal(await evaluate("ribbons()"),5)
    assert.match(await evaluate('press("#tries button","Delete"); say()'),/in 2 ways/)
    assert.match(await evaluate('press("#verdict button","Show"); say()'),/number 2/)
    assert.equal(await evaluate('pick("#explore").hidden'),true)
    for (const name of ["JSON","Knitting","Dangling else","Arithmetic"]) {
        assert.equal(await evaluate(`press("#examples button","${name}"); ribbons()>3 && !pick("#verdict").classList.contains("bad")`),true)
    }
    for (const text of ["1+".repeat(200),"1+".repeat(20000)+"1","\u{1F600}",""]) {
        await type(text)
        assert.equal(await evaluate("document.documentElement.scrollWidth<=innerWidth"),true)
    }
    await sleep(300)
    assert.match(await evaluate('pick("#parser").textContent'),/pub enum Case/)
    await evaluate(`location.hash=new URLSearchParams({grammar:'s: "a" s | "b";',line:"aab"})`)
    await sleep(100)
    assert.match(await evaluate("say()"),/^Read as one s\./)
}

async function test() {
    const {targetId}=await send("Target.createTarget",{url:"about:blank"})
    sessionId=(await send("Target.attachToTarget",{targetId,flatten:true})).sessionId
    await send("Page.enable")
    await send("Runtime.enable")
    await send("Network.enable")
    await resize(1280,820)
    await send("Page.navigate",{url:pathToFileURL(resolve("build/shuttle.html")).href})
    for (let i=0;i<80;i++) {
        if (await evaluate('document.querySelector("#status b")!==null')) break
        await sleep(50)
    }
    assert.deepEqual(errors,[])
    assert.equal(await evaluate('document.querySelector("#status b")?.textContent'),"Accepted")
    await capture("desktop")
    await interact()
    await resize(390,844)
    await capture("mobile")
    assert.equal(await evaluate('document.body.scrollWidth <= innerWidth'),true)
    assert.equal(await evaluate('click("#showTokens");pick("#tokens").clientHeight>0'),true)
    await upload()
    await landing()
    assert.deepEqual(errors,[])
    console.log("Checked the explorer with seven grammars in two sizes, and the page with repairs, readings, long lines and links")
}

try {
    await test()
} finally {
    const closed=once(browser,"close")
    browser.kill()
    await closed
    site.close()
    rmSync(profile,{recursive:true,force:true,maxRetries:3})
}
