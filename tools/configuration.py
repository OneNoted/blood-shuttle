from copy import deepcopy
from pathlib import Path
import json
import random
import subprocess
import tempfile

from config import build
from generated import run


def escape(text):
    return text.replace("~","~0").replace("/","~1")


def batch(root,rng,count):
    config = root/"data.json"
    program = root/"sequence.json"
    data = {"items":["initial",42,None,False],"meta":{}}
    config.write_text(json.dumps(data,ensure_ascii=False,indent=2))
    changes = []
    items = data["items"]
    fields = data["meta"]
    choices = ["🍎","/","~1",{"β":12},[False,0],None,3.1415,True]
    for i in range(count):
        raw = deepcopy(rng.choice(choices))
        op = rng.choice(["test","remove","move","replace","add","copy","field"])
        if not items:
            op = "add"
        if op=="field":
            key = rng.choice(["~","a/b","~0/","⚓","a b",""])
            fields[key] = raw
            changes.append(dict(op="add",path="/meta/"+escape(key),value=raw))
        elif op=="add":
            idx = rng.randrange(len(items)+1)
            part = "-" if idx==len(items) else str(idx)
            items.insert(idx,raw)
            changes.append(dict(op=op,path="/items/"+part,value=raw))
        else:
            idx = rng.randrange(len(items))
            path = f"/items/{idx}"
            if op=="test":
                changes.append(dict(op=op,path=path,value=deepcopy(items[idx])))
            elif op=="remove":
                changes.append(dict(op=op,path=path))
                items.pop(idx)
            elif op=="replace":
                changes.append(dict(op=op,path=path,value=raw))
                items[idx] = raw
            else:
                value = items.pop(idx) if op=="move" else deepcopy(items[idx])
                dst = rng.randrange(len(items)+1)
                changes.append({"op":op,"from":path,"path":f"/items/{dst}"})
                items.insert(dst,value)
    changes.append(dict(op="test",path="",value=data))
    program.write_text(json.dumps(changes))
    actual = run(root,"patch",config,program)
    assert json.loads(actual)==data
    assert json.loads(config.read_text())["items"]==["initial",42,None,False]
    program.write_text(json.dumps(changes+[dict(op="test",path="",value=None)]))
    result = subprocess.run(["transfusion","run","--","patch",config,program],cwd=root,capture_output=True,timeout=10)
    assert result.returncode==1 and not result.stdout
    assert f"operation {count+1}: test failed" in result.stderr.decode(),result.stderr
    return len(changes)


def exact(root):
    source = root/"comments.jsonc"
    raw = '/* top */ {\r\n  "a/b": [ 1.00, /* preserve */ "🍉", ],\r\n  "~key": true // keep\r\n}\r\n'
    source.write_bytes(raw.encode())
    assert run(root,"replace",source,"/a~1b/1",'"🌒"')==raw.replace("🍉","🌒")
    assert run(root,"get",source,"/~0key")=="true"
    for result in [run(root,"remove",source,"/a~1b/0"),run(root,"add",source,"/z","false")]:
        for comment in ["/* top */","/* preserve */","// keep"]:
            assert result.count(comment)==1
    pointers = json.loads(run(root,"paths",source))
    for item in pointers:
        fragment = raw.encode()[item["start"]:item["end"]].decode()
        assert run(root,"get",source,item["path"])==fragment
    assert "duplicate" in run(root,"add",source,"/a",r'{"b":0,"\u0062":1}',expected=1)
    assert "missing" in run(root,"replace",source,"/missing","0",expected=1)
    assert "root" in run(root,"remove",source,"",expected=1)


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        build(root)
        run(root)
        rng = random.Random(741)
        total = sum(batch(root,rng,50) for _ in range(8))
        exact(root)
        print(f"Compared {total} ordered patch operations against Python arrays and dictionaries")
        print("Eight failed transactions emitted no output. Exact CRLF, comment and UTF-8 pointer checks passed.")
