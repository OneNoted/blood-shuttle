from functools import cache
from itertools import product
from math import comb
from pathlib import Path
import json
import tempfile

from oracle import shuttle


def read(*args):
    return json.loads(shuttle(*args))


def association(tree):
    values = []
    for i,node in enumerate(tree["nodes"]):
        assert all(j<i for j in node["children"])
        children = [values[j] for j in node["children"]]
        if node["rule"]==0:
            value = node["text"]
        elif len(children)==1:
            value = children[0]
        else:
            assert len(children)==3
            value = tuple(children)
        values.append(value)
    return values[tree["root"]]


@cache
def bracket(text):
    if text=="x":
        return {"x"}
    result = set()
    for i in range(1,len(text),2):
        result.update((left,text[i],right) for left,right in product(bracket(text[:i]),bracket(text[i+1:])))
    return result


def enumeration(root):
    path = root/"expr"
    grammar = "examples/ambiguous.shuttle"
    total = 0
    for text in ["x","x+x","x+x*x","x*x+x*x","x+x*x*x+x"]:
        path.write_text(text)
        expected = bracket(text)
        report = read("ambiguity",grammar,path)
        assert not report["infinite"] and report["count"]==len(expected)
        actual = {association(read("derive",grammar,path,str(i))) for i in range(len(expected))}
        assert expected==actual
        total += len(actual)
    assert "rank outside" in shuttle("derive",grammar,path,"14",expected=1)
    return total


def reachable(forest):
    nodes = forest["nodes"]
    queue = [forest["root"]]
    seen = set()
    while queue:
        i = queue.pop()
        if i in seen:
            continue
        seen.add(i)
        current = nodes[i]
        for choice in current["choices"]:
            offset = current["first"]
            for j in choice["children"]:
                child = nodes[j]
                assert child["first"]==offset
                offset = child["last"]
                queue.append(j)
            assert offset==current["last"]
    assert seen==set(range(len(nodes)))
    return len(seen)


def attachment():
    grammar = "examples/attachment.shuttle"
    case = "examples/platform.txt"
    report = read("ambiguity",grammar,case)
    assert report["count"]==5
    readings = []
    for i in range(report["count"]):
        tree = read("derive",grammar,case,str(i))
        links = [(n["label"],n["start"],n["end"]) for n in tree["nodes"] if n["label"].endswith("Attachment")]
        assert len(links)==2
        readings.append(tuple(links))
    assert len(set(readings))==5
    return reachable(read("forest",grammar,case))


def counts(root):
    data = root/"input"
    grammar = root/"ambiguous.shuttle"
    grammar.write_text('s: s s | "x";')
    for n in [7,11,19,32,34]:
        data.write_text("x"*n)
        expected = comb(2*(n-1),n-1)//n
        result = read("ambiguity",grammar,data)
        assert result["count"]==min(expected,2**53-1) and result["saturated"]==(expected>=2**53),result
        assert result["nodes"]<2*n*n
    grammar.write_text('s: a "x"; a: b | %empty; b: a | "y";')
    data.write_text("x")
    cycle = read("ambiguity",grammar,data)
    assert cycle["infinite"] and cycle["count"] is None
    assert reachable(read("forest",grammar,data))>0


def deterministic():
    cases = [("json","manifest.json"),("ferry","strait.ferry"),("postcard","greeting.card"),
             ("observations","estuary.obs"),("shuttle","shuttle.shuttle")]
    for language,file in cases:
        grammar = Path("examples",language+".shuttle")
        data = Path("examples",file)
        assert read("ambiguity",grammar,data)["count"]==1
        assert shuttle("derive",grammar,data,"0")==shuttle("parse",grammar,data)
    return len(cases)


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        print(f"Compared {enumeration(root)} concrete derivations with exhaustive binary bracketings")
        print(f"Five distinct attachment readings, {attachment()} reachable packed nodes")
        counts(root)
        print(f"Catalan counts through 34 terminals, productive cycles and {deterministic()} exact LR tree comparisons passed")
