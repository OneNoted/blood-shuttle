from pathlib import Path
import json
import random
import tempfile

from generated import package,run
from oracle import shuttle


def verify_tree(root,source,path):
    raw = path.read_bytes()
    view = json.loads(run(root,"concrete",path))
    assert view==json.loads(shuttle("concrete",source,path))
    doc = view["document"]
    assert doc["source"].encode()==raw
    nodes = doc["tree"]["nodes"]
    links = doc["links"]
    pieces = doc["pieces"]
    reconstructed = b"".join(raw[item["token"]["start"]:item["token"]["end"]] for item in pieces)
    assert reconstructed==raw
    for i,(node,link) in enumerate(zip(nodes,links)):
        if link["parent"] is not None:
            parent = link["parent"]
            assert nodes[parent]["children"][link["ordinal"]]==i
            assert link["depth"]==links[parent]["depth"]+1
        if link["first"]==link["last"]:
            assert node["start"]==node["end"]
            continue
        assert node["start"]==pieces[link["first"]]["token"]["start"]
        assert node["end"]==pieces[link["last"]-1]["token"]["end"]
    return nodes,pieces


def cursors(root,path,nodes,pieces):
    raw = path.read_bytes()
    positions = [0,len(raw)]
    rng = random.Random(1701)
    positions += rng.sample([i for i,c in enumerate(raw) if c&192!=128],12)
    for pos in positions:
        result = json.loads(run(root,"cursor",path,str(pos)))
        item = next((i for i,t in enumerate(pieces) if t["token"]["start"]<=pos<t["token"]["end"]),None)
        assert result["piece"]==item
        assert result["leaf"]==(pieces[item]["node"] if item is not None else None)
        route = result["path"]
        assert route[-1]==len(nodes)-1
        for a,b in zip(route,route[1:]):
            assert a in nodes[b]["children"]
        if result["leaf"] is not None:
            assert result["leaf"]==route[0]
    return len(positions)


def replace(root,source,path):
    query = "@object//@entry/@number/Number"
    hits = json.loads(run(root,"select",path,query))
    assert hits==json.loads(shuttle("select",source,path,query))
    assert [item["expected"] for item in hits]==["2","4","15","-3.1e-4"]
    text = path.read_text()
    expected = text.replace('"minutes": 2','"minutes": 20').replace('"minutes": 4','"minutes": 40').replace('"minutes": 15','"minutes": 150')
    changes = [dict(hit,replacement=hit["expected"]+"0") for hit in reversed(hits[:-1])]
    edits = root/"edits.json"
    edits.write_text(json.dumps(changes))
    assert run(root,"rewrite",path,edits)==expected==shuttle("rewrite",source,path,edits)
    changes[0]["expected"] = "16"
    edits.write_text(json.dumps(changes))
    assert "stale edit" in run(root,"rewrite",path,edits,expected=2)
    changes[0]["expected"] = "15"
    changes[0]["replacement"] = "empty"
    edits.write_text(json.dumps(changes))
    assert "invalid rewrite" in run(root,"rewrite",path,edits,expected=2)


def main(root):
    package(root,"parser")
    count = tokens = points = 0
    for grammar,file in [("json","manifest.json"),("ferry","strait.ferry"),("shuttle","shuttle.shuttle"),("worksheet","crossing.sheet")]:
        source = Path("examples",grammar+".shuttle")
        data = Path("examples",file).resolve()
        (root/"src/library.blood").write_text(shuttle("emit-cli","--compact",source))
        run(root)
        nodes,pieces = verify_tree(root,source,data)
        points += cursors(root,data,nodes,pieces)
        count += len(nodes)
        tokens += len(pieces)
        if grammar=="json":
            replace(root,source,data)
    print(f"Checked {count} concrete nodes, {tokens} token spans and {points} cursors in four standalone parsers")
    print("Selected nested numbers and changed three values without altering surrounding bytes. Stale and invalid batches rejected.")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d:
        main(Path(d))
