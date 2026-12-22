import ast
import json
from pathlib import Path
import random
import tempfile

from oracle import shuttle


def expression(rng, depth):
    if not depth or rng.randrange(5)==0:
        return str(rng.randint(1,100))
    child = expression(rng,depth-1)
    if rng.randrange(4)==0:
        return "-"+child if rng.randrange(2) else f"({child})"
    return child+" "+rng.choice("+-*/")+" "+expression(rng,depth-1)


def python_tree(node):
    if isinstance(node,ast.Constant):
        return node.value
    if isinstance(node,ast.UnaryOp):
        assert isinstance(node.op,ast.USub)
        return ("neg",python_tree(node.operand))
    assert isinstance(node,ast.BinOp)
    return (type(node.op).__name__.lower().replace("mult","mul"),python_tree(node.left),python_tree(node.right))


def project(tree,data):
    results = []
    expressions = []
    assert tree["root"]==len(tree["nodes"])-1
    for i,node in enumerate(tree["nodes"]):
        label = node["label"]
        assert all(child<i for child in node["children"])
        children = [results[n] for n in node["children"]]
        text = node["text"]
        result = None
        if not node["rule"]:
            assert data[node["start"]:node["end"]].decode()==text
            result = text
        elif label=="line":
            expressions.append(children[1])
        elif label=="number":
            result = int(children[0])
        elif label=="neg":
            result = ("neg",children[1])
        elif label=="group":
            result = children[1]
        elif label in {"add","sub","mul","div"}:
            result = (label,children[0],children[2])
        elif not label:
            result = children[0]
        else:
            assert label=="start"
        results.append(result)
    return expressions


def main():
    rng = random.Random(22681)
    inputs = [expression(rng,6) for _ in range(120)]
    grammar = "examples/arithmetic.shuttle"
    with tempfile.TemporaryDirectory() as d:
        path = Path(d)/"input"
        path.write_text(";\n".join(inputs)+";")
        tree = json.loads(shuttle("parse",grammar,path))
        actual = project(tree,path.read_bytes())
        assert actual==[python_tree(ast.parse(s,mode="eval").body) for s in inputs]
    print(f"{len(inputs)} expressions match Python AST, {len(tree['nodes'])} postorder nodes")
    sample = shuttle("tree","examples/pulse.shuttle","examples/dawn.pulse")
    assert sample.count("@fade")==2 and "@say" in sample
    assert "unexpected" in shuttle("parse-text",grammar,"1 + * 2;",expected=2)
    assert "end of input" in shuttle("parse-text",grammar,"(3 + 5",expected=2)
    bad = "examples/ambiguous.shuttle"
    assert "shift/reduce" in shuttle("check",bad,expected=2)
    assert "4 conflicts" in shuttle("states",bad)
    assert "viable prefix" in shuttle("parse-text",bad,"x+x",expected=2)


if __name__=="__main__":
    main()
