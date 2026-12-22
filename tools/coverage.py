from collections import Counter
import json
from pathlib import Path
import tempfile

from generated import package,run
from oracle import shuttle


def replay(machine,tokens):
    states = [0]
    rows = [s["actions"] for s in machine["states"]]
    cells = [[0]*len(row) for row in rows]
    rules = [0]*len(machine["rules"])
    visits = [0]*len(rows)

    def use(symbol):
        row = rows[states[-1]]
        i = next(i for i,a in enumerate(row) if a["symbol"]==symbol)
        cells[states[-1]][i] += 1
        return row[i]["operation"],row[i]["target"]

    for token in [*tokens,0]:
        while True:
            visits[states[-1]] += 1
            op,id = use(token)
            if op=="accept":
                assert token==0
                return dict(rules=rules,states=visits,actions=cells)
            if op=="shift":
                states.append(id)
                break
            assert op=="reduce"
            rules[id] += 1
            reduction = machine["rules"][id]
            for _ in reduction["body"]:
                states.pop()
            op,dest = use(reduction["head"])
            assert op=="goto"
            states.append(dest)
    raise AssertionError("missing accept")


def verify(root,name,example):
    grammar = Path("examples",name+".shuttle")
    file = Path("examples",example).resolve()
    machine = json.loads(shuttle("automaton",grammar))
    (root/"src/library.blood").write_text(shuttle("emit-cli",grammar))
    report = json.loads(shuttle("coverage",grammar,file))
    assert json.loads(run(root,"coverage",file))==report
    visible = json.loads(run(root,"lex",file))
    correct = replay(machine,[machine["symbols"].index(t["tag"]) for t in visible])
    for key in correct:
        assert report[key]==correct[key]
    tokens = Counter(t["tag"] for t in json.loads(run(root,"all",file)))
    assert report["tokens"]==[tokens[s] for s in machine["symbols"][:machine["terminals"]]]
    missing = json.loads(shuttle("misses",grammar,file))
    all_rules = set(range(1,len(report["rules"])))
    gaps = {r for r in all_rules if not report["rules"][r]}
    assert {s["id"] for s in missing["samples"]}==gaps
    assert not missing["selection"]["missing"]
    candidates = {s["id"]:s for s in missing["samples"]}
    selected = missing["selection"]["targets"]
    files = [file,file]
    for id in selected:
        sample = candidates[id]
        assert sample["status"]=="verified"
        counts = replay(machine,sample["tokens"])
        assert [i for i,n in enumerate(counts["rules"]) if n]==sample["covers"]
        generated = root/f"case{id}"
        generated.write_text(sample["text"])
        files.append(generated)
        measured = json.loads(run(root,"coverage",generated))
        for key,value in counts.items():
            assert measured[key]==value
        others = {r for other in selected if other!=id for r in candidates[other]["covers"]}
        assert gaps-others
    total = json.loads(shuttle("corpus",grammar,*files))
    assert not any(total["files"][1]["gain"].values())
    assert total["covered"]["rules"]==len(all_rules) and not total["untested_rules"]
    assert total["counts"]["bytes"]==sum(f.stat().st_size for f in files)
    return sum(report["states"]),len(gaps),len(selected)


def exhaustive(root):
    source = root/"finite"
    source.write_text('''s: a b c | "[" a a "]" | "!" c;
a: "a" | "p" "(" b ")";
b: "b" | %empty;
c: "c" | "d" "d";''')
    machine = json.loads(shuttle("automaton",source))
    best = {}
    pending = [([machine["start"]],[])]
    complete = 0
    while pending:
        sentence,steps = pending.pop()
        index = next((i for i,s in enumerate(sentence) if s>=machine["terminals"]),None)
        if index is None:
            complete += 1
            for id in steps:
                path = (len(sentence),len(steps))
                best[id] = min(path,best.get(id,path))
            continue
        for id,r in enumerate(machine["rules"]):
            if r["head"]==sentence[index]:
                pending.append((sentence[:index]+r["body"]+sentence[index+1:],steps+[id]))
    samples = json.loads(shuttle("samples",source))["samples"]
    assert {s["id"]:(len(s["tokens"]),s["steps"]) for s in samples}==best
    print(f"Shortest contexts for {len(samples)} productions match exhaustive enumeration of {complete} derivations")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        package(root,"parser")
        exhaustive(root)
        examples = {"postcard":"greeting.card","json":"manifest.json","shuttle":"shuttle.shuttle","ferry":"strait.ferry"}
        counts = [verify(root,key,path) for key,path in examples.items()]
        actions,gaps,selected = map(sum,zip(*counts))
        print(f"Replayed {actions} parser decisions. {selected} new cases covered all {gaps} missed reductions.")
