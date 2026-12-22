from collections import Counter
from functools import cache
from pathlib import Path
import itertools
import json
import tempfile

from oracle import shuttle


def verify(report,weights):
    seen = set()
    sequence = []
    for answer in report["answers"]:
        tree = answer["tree"]
        signature = json.dumps(tree,sort_keys=True)
        assert signature not in seen
        seen.add(signature)
        nodes = tree["nodes"]
        counts = Counter()
        for i,node in enumerate(nodes):
            assert all(child<i for child in node["children"])
            if weights.get(node["label"],0):
                counts[node["rule"],node["label"]]+=1
        billed = {}
        amount = 0
        for line in answer["charges"]:
            key = line["rule"],line["label"]
            assert key not in billed
            billed[key]=line["occurrences"]
            assert line["cost"]==weights[line["label"]]
            assert line["subtotal"]==billed[key]*line["cost"]
            amount += line["subtotal"]
        assert counts==billed
        assert answer["size"]==len(nodes) and answer["cost"]==amount
        sequence.append((amount,len(nodes)))
    assert sequence==sorted(sequence)
    return sequence


@cache
def exhaustive(n):
    if n==1:
        return [(0,2),(4,3)]
    result = []
    for width in range(1,n):
        for (a,sa),(b,sb) in itertools.product(exhaustive(width),exhaustive(n-width)):
            result.append((a+b+2,sa+sb+1))
    return result


def query(root,grammar,text,k,weights):
    source = root/"test.shuttle"
    data = root/"text"
    costs = root/"weights.json"
    source.write_text(grammar)
    data.write_text(text)
    costs.write_text(json.dumps([{"label":name,"cost":value} for name,value in weights.items()]))
    result = json.loads(shuttle("best",source,data,str(k),costs))
    return verify(result,weights)


def finite(root):
    source = 's: s s @join | "x" @leaf | extended @long; extended: "x";'
    weights = {"join":2,"long":4}
    count = 0
    for n in range(1,8):
        limit = 128
        ranked = sorted(exhaustive(n))
        assert query(root,source,"x"*n,limit,weights)==ranked[:limit]
        count += len(ranked)
    return count


def infinite(root):
    source = "s: s s @join | s @wrap | %empty @unit;"
    shapes = {1:[0]}
    for size in range(2,20):
        costs = [n+3 for n in shapes[size-1]]
        for k in range(1,size-1):
            pairs = itertools.product(shapes[k],shapes[size-k-1])
            costs.extend(a+b+5 for a,b in pairs if a+b+5<20)
        shapes[size] = [c for c in costs if c<20]
    expected = sorted((cost,n) for n,values in shapes.items() for cost in values)
    assert len(expected)>128
    assert query(root,source,"",128,{"join":5,"wrap":3})==expected[:128]


def attachment():
    source = "examples/attachment.shuttle"
    data = "examples/platform.txt"
    for target,expected in [("noun",[0,0,3,3,6]),("verb",[0,3,3,6,6])]:
        path = Path("examples",f"attach-to-{target}.json")
        preferences = {entry["label"]:entry["cost"] for entry in json.loads(path.read_text())}
        result = json.loads(shuttle("best",source,data,"10",path))
        assert [cost for cost,size in verify(result,preferences)]==expected


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        print(f"Compared k-best results against {finite(root)} exhaustively scored finite trees")
        infinite(root)
        attachment()
        print("Verified 128 recursively weighted readings and two opposing attachment preferences")
