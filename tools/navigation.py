from pathlib import Path
import json
import re
import tempfile

from oracle import shuttle


def point(data,i):
    rows = re.split(r"\r\n|\r|\n",data[:i].decode())
    return dict(line=len(rows)-1,character=len(rows[-1].encode("utf-16-le"))//2)


def coordinates(path):
    data = path.read_bytes()
    entries = json.loads(shuttle("bindings",path))
    sites = 0
    for binding in entries:
        spot = binding["sites"][-1]
        record = json.loads(shuttle("lookup",path,str(spot["start"])))
        assert record["name"]==binding["name"] and record["kind"]==binding["kind"]
        assert record["selected"]+1==len(binding["sites"])
        for site in record["sites"]:
            first,last = site["start"],site["end"]
            assert site["range"]==dict(start=point(data,first),end=point(data,last))
            if site["editable"]:
                assert data[first:last].decode()==binding["name"]
            sites += 1
    assert json.loads(shuttle("lookup",path,str(len(data)))) is None
    return sites


def transform(root,name,fixture,edits):
    path = Path("examples",name+".shuttle")
    before = path.read_bytes()
    original = json.loads(shuttle("parse",path,Path("examples",fixture)))
    current = root/"current.shuttle"
    current.write_bytes(before)
    count = 0
    for kind,old,new in edits:
        entries = json.loads(shuttle("bindings",current))
        entry = next(item for item in entries if item["name"]==old and item["kind"]==kind)
        data = current.read_bytes()
        for item in reversed(entry["sites"]):
            if item["editable"]:
                data = data[:item["start"]]+new.encode()+data[item["end"]:]
                count += 1
        updated = shuttle("rename",current,kind,old,new)
        assert updated.encode()==data
        current.write_bytes(data)
    fresh = json.loads(shuttle("parse",current,Path("examples",fixture)))
    for tree in [original,fresh]:
        for node in tree["nodes"]:
            del node["symbol"],node["label"]
    assert original==fresh
    for kind,old,new in reversed(edits):
        current.write_text(shuttle("rename",current,kind,new,old))
    assert current.read_bytes()==before
    return count


def verify(root):
    source = root/"unicode.shuttle"
    source.write_bytes((
        '# 🍇 Fruit\r\n%fragment Fruit /[🍎🍐]/; %token Fruit /{Fruit}+/;\r\n'
        '%token Close "}"; %token Open "{" %push Fruit;\r\n'
        '%mode Fruit; %token End "}" %pop;\r\n'
        'page: Fruit @Fruit | "{" End | "}" | "🦦" missing;\r\n'
    ).encode())
    checked = coordinates(source)
    assert "already used" in shuttle("rename",source,"token","Fruit","missing",expected=2)
    assert "built-in" in shuttle("rename",source,"mode","Fruit","INITIAL",expected=2)
    edits = transform(root,"postcard","greeting.card",[
        ("mode","String","Inner"),("production","expression","pipe"),("label","constant","quoted"),("token","Field","Path")])
    edits += transform(root,"shuttle","shuttle.shuttle",[
        ("fragment","Identifier","Word"),("production","alternative","branch"),
        ("token","Name","Identifier"),("label","lexical","lexeme")])
    print(f"Checked {checked} UTF-16 ranges, {edits} linked edits, tree structure and byte-exact inverse renames")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d:
        verify(Path(d))
