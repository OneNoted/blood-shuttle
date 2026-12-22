from pathlib import Path
import json
import random
import tempfile

from generated import package,run
from oracle import shuttle
from postcard import build


DRIVER = '''namespace parser

pub fn main() -> u8 {
    provide { std.sys.SystemStdio, std.sys.SystemEnv, std.sys.SystemFs } {
        try {
            let input = std.sys.Fs.read_text(std.sys.Env.arg(0) ?? "")?
            let context = Context {}
            let result = evaluate(load()?,input,mut context)?
            std.sys.Stdio.println(std.json.encode(context))
            std.sys.Stdio.print(result.text)
            0u8
        } catch { _ => 1u8 }
    }
}
'''


def verify_stubs(root):
    package(root,"parser")
    (root/"src/main.blood").write_text(DRIVER)
    samples = {"postcard":"greeting.card","json":"manifest.json","ferry":"strait.ferry","shuttle":"shuttle.shuttle"}
    total = 0
    for name,file in samples.items():
        grammar = Path("examples")/(name+".shuttle")
        sample = Path("examples",file).resolve()
        for mode in ["emit-fold","emit-hooks"]:
            (root/"src"/(mode+".blood")).write_text(shuttle(mode,grammar))
        run(root)
        context,result = run(root,sample).split("\n",1)
        hooks = json.loads(shuttle("hooks",grammar))
        bounds = {r["rule"]:r for hook in hooks for r in hook["reductions"]}
        tokens = json.loads(shuttle("lex",grammar,sample))
        events = json.loads(shuttle("events",grammar,sample))
        tree = json.loads(shuttle("flat",grammar,sample))
        stack = []
        for i,event in enumerate(events):
            node = tree["nodes"][i]
            assert stack[event["base"]:]==node["children"]
            assert event["width"]==len(node["children"])
            for key in ["rule","label","text","start","end"]:
                assert event[key]==node[key]
            if event["rule"]:
                width = bounds[event["rule"]]
                assert event["width"]>=width["minimum"]
                assert width["maximum"] is None or event["width"]<=width["maximum"]
            stack[event["base"]:] = [i]
        assert stack==[tree["root"]]
        assert json.loads(context)==dict(tokens=len(tokens),reductions=len(events)-len(tokens))
        assert result=="".join(t["text"] for t in tokens)
        total += len(events)
    print(f"Verified {total} postorder events, stack positions, hook shapes and typed stub calls in {len(samples)} parsers")


def verify_card(root):
    build(root)
    run(root)
    sample = Path("examples/greeting.card").resolve()
    assert run(root,sample,"port=Egå","departure=7:45","desk=G","route=Copenhagen")==(
        "Welcome, guest!\nYour ferry leaves EGÅ at 7:45.\nCabin see desk G • Copenhagen\n")
    assert run(root,sample,"port=Egå","departure=7:45","salutation=","cabin=3","route=R").startswith("!\n")
    rng = random.Random(18349)
    values = {"port":"  Århus ","cabin":"7=B","user.name":"πλατεία","route":'A"\\B',"day":"Straße","empty":""}
    filters = {"trim":str.strip,"upper":str.upper,"lower":str.lower,"json":lambda s:json.dumps(s,ensure_ascii=False)}
    parts = []
    expected = []
    for _ in range(120):
        key = rng.choice([*values,"absent"])
        expr = key+' ?? "Guest {{user.name}}"'
        result = values.get(key,"Guest "+values["user.name"])
        for _ in range(rng.randrange(5)):
            f = rng.choice(list(filters))
            expr += " | "+f
            result = filters[f](result)
        parts.append("{{ "+expr+" }}")
        expected.append(result)
    card = root/"test.card"
    card.write_text("\n".join(parts))
    actual = run(root,card,*(f"{k}={v}" for k,v in values.items()))
    assert actual=="\n".join(expected)
    card.write_text('a\n🌅 {{alias ?? "Hi {{name}}"}}')
    assert "missing field 'name'" in run(root,card,expected=2)
    assert run(root,card,"alias=M")=="a\n🌅 M"
    card.write_text('🌅 {{name | nope}}')
    error = run(root,card,"name=X",expected=2)
    assert ":1:12:" in error and "unknown filter 'nope'" in error,error
    print("120 Unicode, JSON and fallback filter chains match Python. Missing fields and unknown filter locations checked.")


def incompatible(root):
    package(root,"parser")
    source = root/"grammar"
    source.write_text('s: "a" "b" @pair;')
    for mode in ["emit-fold","emit-hooks"]:
        (root/"src"/(mode+".blood")).write_text(shuttle(mode,source))
    source.write_text('s: "a" @pair;')
    library = shuttle("emit",source)
    loader = library[library.index("fn parser_data()"):library.index("pub fn load()")].replace("parser_data","changed_data")
    (root/"src/main.blood").write_text("namespace parser\n"+loader+'''
pub fn main() -> u8 {
    provide { std.sys.SystemStdio } {
        let context = Context {}
        try {
            let _ = evaluate(unpack(changed_data())?,"a",mut context)?
            1u8
        } catch { Problem { at, why } => {
            std.sys.Stdio.println(why)
            if context.tokens == 1 && context.reductions == 0 { 0u8 } else { 2u8 }
        } }
    }
}
''')
    assert "incompatible reduction" in run(root,"go")
    print("A parser with a changed callback width was rejected before the mismatched handler ran")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d:
        verify_stubs(Path(d))
    with tempfile.TemporaryDirectory() as d:
        verify_card(Path(d))
    with tempfile.TemporaryDirectory() as d:
        incompatible(Path(d))
