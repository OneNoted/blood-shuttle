from collections import defaultdict,deque
from itertools import combinations,product
from pathlib import Path
import json
import re
import tempfile

from generated import package,run
from oracle import shuttle


def transition(state,point):
    for edge in state["edges"]:
        if edge["low"]<=point<=edge["high"]:
            return edge["target"]
    return -1


def distinguish(rows,roots,alphabet):
    steps = [[transition(row,c) for c in alphabet] for row in rows]
    pending = deque()
    prior = defaultdict(set)
    for pair in combinations(range(len(rows)),2):
        i,j = pair
        if i<roots or rows[i]["accept"]!=rows[j]["accept"]:
            pending.append(pair)
            continue
        for a,b in zip(steps[i],steps[j]):
            if a==b:
                continue
            if a<0 or b<0:
                pending.append(pair)
                break
            prior[min(a,b),max(a,b)].add(pair)
    marked = set()
    while pending:
        pair = pending.popleft()
        if pair not in marked:
            marked.add(pair)
            pending.extend(prior[pair])
    return marked


def check(path):
    raw = json.loads(shuttle("scanner",path))
    report = json.loads(shuttle("compact",path))
    rows = raw["states"]
    small = report["quotient"]["dfa"]["states"]
    ids = report["quotient"]["partition"]["classes"]
    assert set(ids)==set(range(len(small)))
    alphabet = {0,0x10ffff}
    for row in rows+small:
        for edge in row["edges"]:
            alphabet.update([edge["low"],edge["high"]+1])
    alphabet.discard(0x110000)
    marked = distinguish(rows,len(raw["modes"]),alphabet)
    for i,j in combinations(range(len(rows)),2):
        assert ((i,j) in marked)==(ids[i]!=ids[j]),(path,i,j)
    for i,row in enumerate(rows):
        target = small[ids[i]]
        assert target["accept"]==row["accept"]
        for code in alphabet:
            j = transition(row,code)
            assert (-1 if j<0 else ids[j])==transition(target,code)
    return len(rows),len(small),len(rows)*(len(rows)-1)//2


def compare(root):
    rules = ["a+","a(a*)","a[ab]","a+b","a+b|🍐b","a+b|🍐b+","[ab]+","[ab]*a","b(aa|ba)"]
    cases = ["".join(w) for size in range(1,6) for w in product("ab🍐",repeat=size)]
    def test(pattern,text):
        return "Head" if re.fullmatch(pattern,text) else "Rest" if re.fullmatch("a+b",text) else None

    def grammar(side,pattern):
        path = root/f"{side}.shuttle"
        path.write_text(f"%token Head /{pattern}/; %token Rest /a+b/;")
        return path

    count = 0
    for a,b in combinations(rules,2):
        witness = next((w for w in cases if test(a,w)!=test(b,w)),None)
        report = json.loads(shuttle("diff-lexer",grammar("a",a),grammar("b",b)))
        assert report["equivalent"]==(witness is None)
        if witness:
            sample = report["input"]
            assert len(sample)==len(witness)
            for name,pattern in [("left",a),("right",b)]:
                assert (report[name] or {}).get("token")==test(pattern,sample)
        count += 1
    return count


def generated(root):
    package(root,"parser")
    saved = 0
    for name,file in [("postcard","greeting.card"),("json","manifest.json"),("shuttle","shuttle.shuttle")]:
        grammar = Path("examples",name+".shuttle")
        sample = Path("examples",file).resolve()
        source = shuttle("emit-cli","--compact",grammar)
        saved += len(shuttle("emit-cli",grammar))-len(source)
        (root/"src/main.blood").write_text(source)
        run(root)
        assert run(root,"parse",sample)==shuttle("parse",grammar,sample)
    return saved


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        totals = [check(path) for path in sorted(Path("examples").glob("*.shuttle"))]
        before,after,pairs = map(sum,zip(*totals))
        print(f"Checked {pairs} state pairs by table filling, {before} states reduced to {after}")
        print(f"Verified shortest counterexample lengths or agreement for {compare(root)} pairs of patterns")
        print(f"Saved {generated(root)} bytes across three standalone parsers with identical parse output")
