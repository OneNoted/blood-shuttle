from copy import deepcopy
from itertools import combinations
import json
from pathlib import Path
import random
import tempfile

from config import build
from generated import run


def same(a,b):
    if type(a) is not type(b):
        return False
    if isinstance(a,list):
        return len(a)==len(b) and all(map(same,a,b))
    if isinstance(a,dict):
        return a.keys()==b.keys() and all(same(v,b[k]) for k,v in a.items())
    return a==b


def merge(a,b):
    if not isinstance(b,dict):
        return deepcopy(b)
    result = deepcopy(a) if isinstance(a,dict) else {}
    for key,value in b.items():
        if value is None:
            result.pop(key,None)
        else:
            result[key] = merge(result.get(key),value)
    return result


def apply(a,steps):
    data = json.loads(json.dumps(a))
    for step in steps:
        op = step["op"]
        path = step["path"]
        if op=="test":
            assert not path and same(data,step["value"])
        elif not path:
            assert op=="replace"
            data = step["value"]
        else:
            assert path.startswith("/") and op in {"add","replace","remove"}
            parts = [key.replace("~1","/").replace("~0","~") for key in path[1:].split("/")]
            target = data
            for key in parts[:-1]:
                target = target[int(key) if isinstance(target,list) else key]
            k = parts[-1]
            if isinstance(target,list):
                k = int(k)
                if op=="add":
                    assert 0<=k<=len(target)
                    target.insert(k,step["value"])
                    continue
            if op=="remove":
                del target[k]
            else:
                if op=="replace":
                    assert isinstance(target,list) or k in target
                target[k] = step["value"]
    return data


def sample(rng,depth):
    if depth and rng.random()<0.64:
        if rng.random()<0.48:
            return [sample(rng,depth-1) for _ in range(rng.randrange(5))]
        keys = ["a","","🌧","/name","~0::/","x","y"]
        return {k:sample(rng,depth-1) for k in rng.sample(keys,rng.randrange(5))}
    return rng.choice(["x","雪",0,True,None,1,False,-5,9007199254740993])


def retained(a,b):
    for n in range(min(len(a),len(b)),-1,-1):
        if set(combinations(a,n)).intersection(combinations(b,n)):
            return n


def check(root,rng):
    left,right = root/"a.json",root/"b.json"
    commands = 0
    for i in range(32):
        a,b = sample(rng,3),sample(rng,3)
        if i<16:
            a = dict(entries=[a,1,5,a],style=1)
            b = dict(entries=[b,a["entries"][0],5,b],style=None)
        left.write_text(json.dumps(a,ensure_ascii=False))
        right.write_text(json.dumps(b))
        merged = json.loads(run(root,"merge",left,right))
        assert same(merged,merge(a,b)),(a,b,merged)
        plan = json.loads(run(root,"guard",left,right))
        assert plan[0]["op"]=="test" and same(apply(a,plan),b),(a,b,plan)
        commands += len(plan)
    for _ in range(32):
        a,b = [[rng.randrange(4) for _ in range(rng.randrange(9))] for _ in range(2)]
        left.write_text(json.dumps(a))
        right.write_text(json.dumps(b))
        plan = json.loads(run(root,"diff",left,right))
        assert same(apply(a,plan),b)
        kept = len(a)-sum(step["op"]!="add" for step in plan)
        assert kept==retained(a,b),(a,b,plan)
    print(f"Replayed {commands} guarded operations in Python and compared 32 merge overlays")
    print("32 array plans retain a longest common subsequence by exhaustive enumeration")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        build(root)
        check(root,random.Random(1923))
        board = Path("examples/board.jsonc").resolve()
        target = root/"night.jsonc"
        target.write_text(run(root,"merge",board,Path("examples/night.jsonc").resolve()))
        plan = json.loads(run(root,"diff",board,target))
        assert len(plan)==4
        assert same(apply(json.loads(run(root,"strict",board,"")),plan),json.loads(run(root,"strict",target,"")))
        assert json.loads(run(root,"find",board,"75e-2"))[0]["path"]=="/display/brightness"
        print("Strict JSON projections and decimal-equivalent search verified on the night migration")
