from itertools import product
from pathlib import Path
import json
import tempfile

from generated import package,run
from oracle import shuttle


def distance(source,target):
    row = list(range(len(target)+1))
    for i,x in enumerate(source,1):
        next_row = [i]
        for j,y in enumerate(target,1):
            next_row.append(min(row[j]+1,next_row[-1]+1,row[j-1]+int(x!=y)))
        row = next_row
    return row[-1]


def apply(source,result):
    raw = source.encode()
    out = bytearray()
    position = 0
    assert len(result["changes"])==result["cost"]
    for change in result["changes"]:
        start,end = change["start"],change["end"]
        assert position<=start<=end<=len(raw)
        out.extend(raw[position:start])
        out.extend(change["text"].encode())
        position = end
    out.extend(raw[position:])
    assert out.decode()==result["candidate"]
    return out.decode()


def finite(root):
    package(root,"check_repairs")
    source = root/"finite.shuttle"
    words = ["","ab","cab","bac","ccc"]
    source.write_text("s: "+" | ".join(" ".join(json.dumps(c) for c in w) or "%empty" for w in words)+";")
    (root/"src/parser.blood").write_text(shuttle("emit",source))
    (root/"src/check.blood").write_text('''namespace check_repairs

pub fn main() -> u8 {
    provide { std.sys.SystemStdio, std.sys.SystemEnv } {
        try {
            let p = parser.load()?
            let corpus = std.sys.Env.arg(0) ?? ""
            for input in corpus.split(",") {
                std.sys.Stdio.println(std.json.encode(parser.repair(p,input,3)?))
            }
            0u8
        } catch { parser.Problem { at, why } => {
            std.sys.Stdio.eprintln("$at $why")
            2u8
        } }
    }
}
''')
    run(root)
    cases = ["".join(w) for n in range(6) for w in product("abc",repeat=n)]
    rows = run(root,",".join(cases)).splitlines()
    for case,row in zip(cases,rows,strict=True):
        result = json.loads(row)
        optimum = min(distance(case,w) for w in words)
        assert not result["limited"] and result["anchor"]==0
        assert result["valid"]==(case in words)
        assert result["found"]==(optimum<=3),(case,result)
        if result["found"]:
            assert result["verified"] and result["cost"]==optimum,(case,optimum,result)
            fixed = apply(case,result)
            assert fixed in words and distance(case,fixed)==optimum
    print(f"{len(cases)} complete token repair searches agree with independent edit distance")


def documents(root):
    package(root,"parser")
    source = "examples/json.shuttle"
    (root/"src/parser.blood").write_text(shuttle("emit-cli",source))
    run(root)
    path = root/"sample.json"
    samples = ['[1 2]', '{"é": [1 2]}', '{"a": 2,}', '{"a" 2}', '[[0', '[true, false,]', '{"data":["🐚",2}']
    for case in samples:
        path.write_text(case)
        row = run(root,"repair",path)
        assert path.read_text()==case
        assert row==shuttle("repair-text",source,case)
        report = json.loads(row)
        assert report["verified"] and not report["valid"],(case,report)
        fixed = apply(case,report)
        json.loads(fixed)
        path.write_text(fixed)
        assert run(root,"validate",path).strip()=="ok"
    print(f"Verified {len(samples)} standalone JSON proposals and exact byte edits against Python")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d:
        finite(Path(d))
    with tempfile.TemporaryDirectory() as d:
        documents(Path(d))
