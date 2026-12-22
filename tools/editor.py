from pathlib import Path
import json
import random
import tempfile

from generated import package,run
from oracle import shuttle


BATCH = '''namespace parser

pub fn main() -> u8 {
    provide { std.sys.SystemStdio, std.sys.SystemFs, std.sys.SystemEnv } {
        try {
            let p = load()?
            let input = std.sys.Fs.read_text(std.sys.Env.arg(0) ?? "")?
            let cases = std.json.decode<Vec<str>>(input)?
            for text in cases {
                try { std.sys.Stdio.println(tree_json(p.grammar,parse(p,text)?,text)?) }
                catch { Problem { at, why } => { std.sys.Stdio.println(std.json.encode(Problem { at: at, why: why })) } }
            }
            0u8
        } catch { _ => 1u8 }
    }
}
'''


def mutate(initial,pieces,seed,n):
    rng = random.Random(seed)
    current = initial
    versions = [current]
    patches = []
    for i in range(n):
        pos = rng.randrange(len(current)+1)
        end = rng.randrange(pos,min(pos+4,len(current))+1)
        added = rng.choice(pieces)
        if i%7==6:
            pos,end,added = 0,len(current),initial
        elif i%7==3:
            pos = end = len(current)
        patches.append(dict(start=len(current[:pos].encode()),end=len(current[:end].encode()),text=added))
        current = current[:pos]+added+current[end:]
        versions.append(current)
    return dict(initial=initial,patches=patches),versions


def verify(root,grammar,text,pieces,seed):
    source,versions = mutate(text,pieces,seed,126)
    data = root/"operations.json"
    corpus = root/"versions.json"
    data.write_text(json.dumps(source,ensure_ascii=False))
    corpus.write_text(json.dumps(versions,ensure_ascii=False))
    report = shuttle("replay-trees",grammar,data)
    program = root/"src/library.blood"
    program.write_text(shuttle("emit-cli",grammar))
    assert run(root,"replay-trees",data)==report
    program.write_text(shuttle("emit",grammar)+BATCH[BATCH.index("pub fn main"):])
    expected = [json.loads(row) for row in run(root,corpus).splitlines()]
    history = json.loads(report)
    assert len(history)==len(expected)==len(versions)
    accepted = skipped = reused = 0
    for result,reference,text in zip(history,expected,versions):
        revision = result["revision"]
        work = revision["work"]
        lex = work["lex"]
        assert revision["bytes"]==len(text.encode())
        assert lex["prefix"]+lex["suffix"]+lex["rescanned"]==revision["matches"]
        assert work["reused_nodes"]+work["built"]==revision["nodes"]
        assert work["reused_shifts"]+work["shifted"]==revision["shifts"]
        assert revision["accepted"]==("root" in reference)
        if revision["accepted"]:
            assert result["tree"]==reference
            accepted += 1
        else:
            assert revision["error"]==reference and "tree" not in result
        skipped += lex["prefix"]+lex["suffix"]
        reused += work["reused_nodes"]
    assert skipped and reused
    return accepted,len(history)-accepted,skipped,reused


def stress(root):
    data = root/"tail.json"
    data.write_text(json.dumps(dict(initial="1+2;"*300,patches=[dict(start=1198,end=1199,text="3")])))
    replay = json.loads(shuttle("replay","examples/arithmetic.shuttle",data))
    latest = replay[-1]["revision"]
    work = latest["work"]
    assert latest["accepted"] and work["lex"]["rescanned"]==2
    assert work["shifted"]==0 and work["built"]==1
    print(f"Tail substitution reused {work['reused_nodes']} nodes and {work['reused_shifts']} shifted tokens")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        package(root,"parser")
        lookahead = root/"lookahead.shuttle"
        lookahead.write_text(r'%token Wide /a|ab+z/; %token B /b/; %token Other /./; seq: (Wide | B | Other)*;')
        tests = [
            (lookahead,"aabbb🐚zabbbbbazabbb",["a","b","z","🐚","💭b","bbz",""]),
            ("examples/postcard.shuttle",'Hello {{city ?? "at {{time}}"}} {# 🌧 #}',["{{","}}",'"','a.b','{#','#}','"?"','🦦',""]),
            ("examples/arithmetic.shuttle","10*5; 22+(25-3); 12;",["","1","-2",";","+3","  ","☂","(4)"]),
            ("examples/json.shuttle",'{"a": 12,"b":[true,"λ",null]}',["","true","null","1","🐚",'""',",","]","}"]),
        ]
        rows = [verify(root,*item,330+i) for i,item in enumerate(tests)]
        valid,bad,scans,nodes = map(sum,zip(*rows))
        print(f"Matched {valid} trees and {bad} diagnostics from batch parsing. Reused {scans} matches and {nodes} nodes.")
        stress(root)
