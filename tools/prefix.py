from pathlib import Path
import json
import tempfile

from generated import package,run
from oracle import shuttle


def replay(log, table, tokens):
    rows = [{a["symbol"]:a for a in row["actions"]} for row in table["states"]]
    stack = [0]
    position = 0
    assert log["symbols"]==table["symbols"]
    for step in log["steps"]:
        assert step["state"]==stack[-1]
        symbol = step["lookahead"]
        if position<len(tokens):
            token = tokens[position]
            assert (log["symbols"][symbol],step["start"],step["end"])==(token["tag"],token["start"],token["end"])
        else:
            assert symbol==0
        action = rows[stack[-1]][symbol]
        op = step["operation"]
        assert op==action["operation"]
        if op=="shift":
            position += 1
            stack.append(action["target"])
        elif op=="reduce":
            assert step["rule"]==action["target"]
            rule = table["rules"][step["rule"]]
            if rule["body"]:
                del stack[-len(rule["body"]):]
            goto = rows[stack[-1]][rule["head"]]
            assert goto["operation"]=="goto"
            stack.append(goto["target"])
        else:
            assert op=="accept" and len(stack)==2
        assert step["target"]==stack[-1] and step["depth"]==len(stack)-1
    assert position==len(tokens) and log["accepted"]
    return len(log["steps"])


def exercise(root):
    package(root,"parser")
    source = root/"finite.shuttle"
    source.write_text('''%parser lalr;
s: "a" pair "p" | "b" pair "q" | "c" pair "r" | %empty;
pair: "x" second;
second: "y" | %empty;
''')
    (root/"src/parser.blood").write_text(shuttle("emit-cli",source))
    run(root)
    words = {""}
    for left,right in zip("abc","pqr"):
        for middle in ["x","xy"]:
            words.add(left+middle+right)
    prefixes = sorted({word[:i] for word in words for i in range(len(word)+1)})
    path = root/"sample"
    for text in prefixes:
        path.write_text(text)
        result = json.loads(run(root,"complete",path))
        expected = {w[len(text)] for w in words if w.startswith(text) and len(w)>len(text)}
        assert result["may_end"]==(text in words)
        assert not result["limited"] and all(c["verified"] for c in result["candidates"])
        assert {c["insert"] for c in result["candidates"]}==expected
    path.write_text("axyq")
    log = json.loads(run(root,"trace",path))
    assert not log["accepted"] and log["at"]==3 and log["steps"][-1]["operation"]=="error"
    assert 'expected "p"' in log["why"] and 'expected "p",' not in log["why"]
    print(f"Generated parser completions match every one of {len(prefixes)} finite-language prefixes")


def external_tokens(root):
    package(root,"client")
    (root/"src/parser.blood").write_text(shuttle("emit","examples/assign.shuttle"))
    (root/"src/client.blood").write_text('''namespace client

pub fn main() -> u8 {
    provide { std.sys.SystemStdio } {
        try {
            let p = parser.load()?
            let input = "alpha = *beta"
            let s = parser.begin(p)
            let tokens = parser.tokenize(p.lexer,input,false)?
            for token in tokens {
                let allowed = parser.expected(s)?
                std.sys.Stdio.println(std.json.encode(allowed))
                parser.feed(mut s,input,token)?
            }
            let t = parser.finish(mut s,input)?
            std.sys.Stdio.println(parser.tree_json(p.grammar,t,input)?)
            0u8
        } catch { parser.Problem { at, why } => {
            std.sys.Stdio.eprintln("$at $why")
            2u8
        } }
    }
}
''')
    run(root)
    rows = [json.loads(row) for row in run(root,"push").splitlines()]
    assert rows[-1]==json.loads(shuttle("parse-text","examples/assign.shuttle","alpha = *beta"))
    assert rows[:-1]==[[2,4],[0,3],[2,4],[2,4]]
    print("External Blood consumer pushes tokens and obtains the same tree as batch parsing")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d:
        exercise(Path(d))
    with tempfile.TemporaryDirectory() as d:
        external_tokens(Path(d))
    total = 0
    for grammar,example in [("ferry","strait.ferry"),("json","manifest.json"),("pulse","dawn.pulse"),("shuttle","shuttle.shuttle")]:
        g = "examples/"+grammar+".shuttle"
        path = "examples/"+example
        total += replay(json.loads(shuttle("trace",g,path)),json.loads(shuttle("automaton",g)),json.loads(shuttle("lex",g,path)))
    print(f"Replayed {total} LR actions against exported tables and token spans")
