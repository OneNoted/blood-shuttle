from pathlib import Path
import json
import random
import subprocess
import tempfile

from oracle import shuttle


def package(root, entry):
    (root/"src").mkdir(exist_ok=True)
    (root/"package.blood").write_text(f'''Package {{
    name: "standalone"
    version: "0.1.0"
    src: "src"
    entry: "{entry}.main"
}}
''')


def run(root, *args, expected=0):
    command = ["transfusion","run","--",*args] if args else ["transfusion","check"]
    proc = subprocess.run(command,cwd=root,capture_output=True,timeout=10)
    assert proc.returncode==expected,(args,proc.stderr.decode())
    return (proc.stderr if expected else proc.stdout).decode()


def project(tree):
    values = []
    for node in tree["nodes"]:
        label = node["label"]
        children = [values[i] for i in node["children"]]
        if node["rule"]==0:
            value = node["text"]
        elif label in {"string","number","true","false","null"}:
            value = json.loads(children[0])
        elif label=="entry":
            value = (json.loads(children[0]),children[2])
        elif label in {"first_member","first_element"}:
            value = [children[0]]
        elif label in {"next_member","next_element"}:
            value = children[0]
            value.append(children[2])
        elif label=="empty_object":
            value = {}
        elif label=="empty_array":
            value = []
        elif label=="array":
            value = children[1]
        elif label=="object":
            value = dict(children[1])
        else:
            raise AssertionError(node)
        values.append(value)
    return values[tree["root"]]


def generated_cli(root):
    package(root,"parser")
    source = "examples/json.shuttle"
    code = shuttle("emit-cli",source)
    assert code==shuttle("emit-cli",source)
    (root/"src/parser.blood").write_text(code)
    run(root)
    path = Path("examples/manifest.json").resolve()
    for mode in ["lex","all","parse","tree","validate"]:
        assert run(root,mode,path)==shuttle(mode,source,path)
    rng = random.Random(436)
    rows = []
    for i in range(125):
        text = "".join(rng.choices('a/b"\x00\\🍂汉字\n\t',k=i%17))
        rows.append({text:[i,None,False,rng.uniform(-1e9,1e9),{},[],{"s":text}]})
    sample = root/"sample.json"
    for escape in [True,False]:
        sample.write_text(json.dumps(rows,ensure_ascii=escape))
        assert project(json.loads(run(root,"parse",sample)))==json.loads(sample.read_text())
    for bad in ["","[1,]","01",'"\\q"','"\\uFF0"',"[2 1]",'{"a":}',"1e+","truefalse",'"a\nb"',"[}","[null"]:
        sample.write_text(bad)
        try:
            json.loads(bad)
        except json.JSONDecodeError:
            pass
        else:
            raise AssertionError(bad)
        assert run(root,"parse",sample,expected=2)==shuttle("parse",source,sample,expected=2)
    assert "usage" in run(root,"--help")
    assert "usage" in run(root,"bad",sample,expected=2)
    run(root,"validate",root/"missing",expected=1)
    print("Standalone parser matches all five modes, 250 JSON records and 12 invalid documents")


def library(root):
    package(root,"consumer")
    (root/"src/parser.blood").write_text(shuttle("emit","examples/pulse.shuttle"))
    (root/"src/consumer.blood").write_text(r'''namespace consumer

fn summarize(p: parser.Parser, input: str) -> str fails { parser.Problem } {
    let tree = parser.parse(p,input)?
    let messages: Vec<str> = []
    for node in tree.nodes {
        if p.grammar.rules[node.rule].label == "say" {
            let text = tree.nodes[node.children[3]]
            messages.push(input[text.start..text.end])
        }
    }
    std.json.encode(messages)
}

pub fn main() -> u8 {
    provide { std.sys.SystemStdio } {
        try {
            let p = parser.load()?
            std.sys.Stdio.println(summarize(p,"at 00:01 say \"Ready?\";")?)
            std.sys.Stdio.println(summarize(p,"at 00:02 fade spot to 90% in 1s; at 00:03 say \"Go!\";")?)
            0u8
        } catch { parser.Problem { at, why } => {
            std.sys.Stdio.eprintln("$at $why")
            2u8
        } }
    }
}
''')
    run(root)
    assert [json.loads(row) for row in run(root,"demo").splitlines()]==[['"Ready?"'],['"Go!"']]
    print("Standalone library checks and extracts announcement labels in two independent parses")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d:
        generated_cli(Path(d))
    with tempfile.TemporaryDirectory() as d:
        library(Path(d))
    assert "conflict" in shuttle("emit","examples/ambiguous.shuttle",expected=2)
