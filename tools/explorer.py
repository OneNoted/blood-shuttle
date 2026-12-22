from base64 import b64encode
from pathlib import Path
import json

from oracle import shuttle


def language(name,title,*examples):
    data = shuttle("explore",f"examples/{name}.shuttle")
    return dict(title=title,bundle=json.loads(data),examples=[dict(title=label,text=text) for label,text in examples])


def example(name):
    return Path("examples",name).read_text().rstrip()


def languages():
    return [
        language("operators","Operators",("Precedence","8 + 4 * (7 - 2)"),("Powers","2 ** 3 ** 4"),
                 ("Nonassociative","1 < 2 < 3"),("Missing operand","3 * (6 + )")),
        language("json","JSON",("Object",'{"dock": 2, "eta": null}'),("Nested",example("manifest.json")),
                 ("Trailing comma",'["north", "south", ]')),
        language("postcard","Postcard",("Template",'Hi {{name ?? "guest"}}!'),("Nested modes",example("greeting.card")),
                 ("Open string",'{{x ?? "hello')),
        language("ferry","Ferry schedule",("Departure",'route R1 daily {\n  08:15 "Dock";\n}'),
                 ("Timetable",example("strait.ferry"))),
        language("pulse","Stage cues",("Single cue",'at 00:01 say "Ready";'),("Dawn",example("dawn.pulse"))),
        language("assign","Assignment",("Pointer","*ptr = value"),("Nested pointers","**a = *b")),
        language("shuttle","Shuttle",("Production",'s: "tick"* @clock;'),("Grammar reader",example("shuttle.shuttle")))
    ]


def main():
    directory = Path("web")
    wasm = b64encode(Path("build/shuttle.wasm").read_bytes()).decode()
    data = json.dumps(dict(wasm=wasm,languages=languages()),ensure_ascii=True,separators=(",",":"))
    script = (directory/"runtime.mjs").read_text()+"\n"+(directory/"explorer.mjs").read_text()
    assert "</script" not in script.lower()
    html = (directory/"explorer.html").read_text()
    html = html.replace("%%CSS%%",(directory/"explorer.css").read_text())
    html = html.replace("%%JS%%",script).replace("%%DATA%%",data.replace("<",r"\u003c"))
    output = Path("build/shuttle.html")
    output.write_text(html)
    print(f"Open {output} directly in a browser ({output.stat().st_size:,} bytes)")


if __name__=="__main__":
    main()
