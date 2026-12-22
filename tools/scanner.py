from pathlib import Path
import json
import random
import re
import tempfile

from generated import package,run
from oracle import oracle,shuttle


def replay(report,trace,text):
    states = report["states"]
    raw = text.encode()
    total = 0
    assert trace["complete"] and trace["at"]==len(raw)
    for attempt in trace["attempts"]:
        state = 0
        pos = attempt["start"]
        best = (0,pos)
        for visit in attempt["visits"]:
            total += 1
            ch = raw[pos:].decode()[0]
            assert visit["code"]==ord(ch) and visit["at"]==pos
            targets = [e["target"] for e in states[state]["edges"] if e["low"]<=ord(ch)<=e["high"]]
            assert len(targets)<=1
            state = targets[0] if targets else 0
            assert state==visit["state"] and states[state]["accept"]==visit["accept"]
            if not state:
                break
            pos += len(ch.encode())
            if visit["accept"]:
                best = (visit["accept"],pos)
        assert best==(attempt["symbol"],attempt["end"])
        assert pos-best[1]==attempt["rewind"]
    return total


def main(root):
    source = "examples/observations.shuttle"
    data = Path("examples/estuary.obs")
    scanner = json.loads(shuttle("scanner",source))
    assert {state["sample"] for state in scanner["states"] if len(state["contenders"])>1}=={"RAIN","SNOW"}
    assert all(not t["shadowed"] for t in scanner["tokens"])
    patterns = [
        ("Space",r"[ \t\r\n]+"),
        ("Stamp",r"\d{4}-\d\d-\d\dT(?:[01]\d|2[0-3]):[0-5]\dZ"),
        ("Site",r"[A-Z]{2}\d{2}"),("Reading",r"[+-]?\d{1,2}(?:\.\d)?°C"),
        ("Rain","RAIN"),("Snow","SNOW"),("Code","[A-Z]{2,6}"),("End",";")
    ]
    rules = [(name,re.compile(pattern,re.ASCII)) for name,pattern in patterns]
    for state in scanner["states"]:
        expected = [i for i,(_,pattern) in enumerate(rules,1) if pattern.fullmatch(state["sample"])]
        assert state["contenders"]==expected
    rng = random.Random(801)
    rows = []
    for _ in range(120):
        h,m = rng.randrange(24),rng.randrange(60)
        site = rng.choice(["AR","LT","BX"])+str(rng.randrange(100)).zfill(2)
        condition = rng.choice(["RAIN","SNOW","RAINY","MIST","FOG",""])
        value = rng.uniform(-45,40)
        rows.append(f"2026-03-19T{h:02}:{m:02}Z {site} {value:+.1f}°C {condition};")
    path = root/"test.obs"
    corpus = data.read_text()+"\n".join(rows)
    path.write_text(corpus)
    expected = oracle(corpus,rules)
    assert json.loads(shuttle("all",source,path))==expected
    trace = json.loads(shuttle("scan-trace",source,path))
    visits = replay(scanner,trace,corpus)
    package(root,"parser")
    (root/"src/parser.blood").write_text(shuttle("emit-cli",source))
    run(root)
    assert json.loads(run(root,"scan-trace",path))==trace
    assert run(root,"validate",path).strip()=="ok"
    print(f"{len(expected)} tokens, {visits} scanner steps and {len(scanner['states'])} contender sets verified")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d:
        main(Path(d))
