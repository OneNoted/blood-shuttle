import ast
import json
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from automata import verify
from oracle import shuttle
from parse import python_tree


def bison(root, source, table):
    declarations, rules = source.split("expr:",1)
    declarations = [line.rstrip(";") for line in declarations.splitlines()
                    if line.startswith(("%left","%right","%nonassoc","%precedence"))]
    tokens = re.findall(r"%token (\w+)",source)
    rules = re.sub(r" @\w+","",rules)
    grammar = "\n".join(["%define lr.default-reduction accepting","%token "+" ".join(tokens),
                         *declarations,"%%","expr:"+rules])
    (root/"operators.y").write_text(grammar)
    subprocess.run(["bison","--xml=rules.xml","--report=solved,itemsets","-o","out.c","operators.y"],
                   cwd=root,check=True,timeout=10)
    states = ET.parse(root/"rules.xml").findall("automaton/state")
    verify(states,table)
    expected = []
    for state in states:
        for item in state.findall("solved-conflicts/resolution"):
            expected.append((int(item.get("rule")),item.get("symbol"),item.get("type").replace("error","reject")))
    actual = [(r["rule"],table["symbols"][r["symbol"]],r["operation"]) for r in table["resolutions"]]
    assert len(actual)==42 and sorted(actual)==sorted(expected)
    print(f"{len(actual)} precedence resolutions and all effective actions agree with Bison")


def project(tree):
    results = []
    for node in tree["nodes"]:
        label = node["label"]
        children = [results[i] for i in node["children"]]
        if node["rule"]==0:
            result = node["text"]
        elif label=="number":
            result = int(children[0])
        elif label=="group":
            result = children[1]
        elif label=="neg":
            result = ("neg",children[1])
        else:
            result = (label,children[0],children[2])
        results.append(result)
    return results[-1]


def witnesses():
    source = "examples/ambiguous.shuttle"
    data = json.loads(shuttle("examples",source))
    assert not data["limited"]
    assert {c["input"] for c in data["conflicts"] if c["verified"]}=={"x+x+","x+x*","x*x+","x*x*"}
    table = json.loads(shuttle("automaton",source))
    for conflict in data["conflicts"]:
        stack = [0]
        names = [word["tag"] for word in json.loads(shuttle("scan",source,conflict["input"]))]
        assert names==conflict["prefix"]+[conflict["lookahead"]]
        for name in names:
            while True:
                row = table["states"][stack[-1]]
                action = next((a for a in row["actions"] if table["symbols"][a["symbol"]]==name),None)
                if action is None:
                    assert stack[-1]==conflict["state"]
                    assert any(table["symbols"][c["symbol"]]==name for c in row["conflicts"])
                    break
                if action["operation"]=="shift":
                    stack.append(action["target"])
                    break
                rule = table["rules"][action["target"]]
                if rule["body"]:
                    del stack[-len(rule["body"]):]
                goto = next(a for a in table["states"][stack[-1]]["actions"] if a["symbol"]==rule["head"])
                stack.append(goto["target"])
        assert action is None
    print("All four example inputs independently replay to their reported conflict cells")


def main():
    source = "examples/operators.shuttle"
    with tempfile.TemporaryDirectory() as d:
        bison(Path(d),Path(source).read_text(),json.loads(shuttle("automaton",source)))
    for text in ["2**3**4","-2**2","(-2)**2","2**-3**2","1+2*3**4-1","1-2+3-4","5/2*3/4"]:
        assert project(json.loads(shuttle("parse-text",source,text)))==python_tree(ast.parse(text,mode="eval").body)
    assert "unexpected" in shuttle("parse-text",source,"1<2<3",expected=2)
    assert project(json.loads(shuttle("parse-text",source,"1<(2<3)")))==("lt",1,("lt",2,3))
    witnesses()


if __name__=="__main__":
    main()
