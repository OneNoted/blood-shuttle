from pathlib import Path
import json
import random
import tempfile

from generated import package,run
from lsp import Client,message,point,span
from oracle import shuttle


def offset(text,position):
    lines = text.splitlines(keepends=True)
    prefix = "".join(lines[:position["line"]])
    current = text[len(prefix):]
    token = current.encode("utf-16-le")[:2*position["character"]].decode("utf-16-le")
    assert "\r" not in token and "\n" not in token
    return len(prefix)+len(token)


def apply(text,edits):
    previous = len(text)
    result = text
    for edit in reversed(edits):
        region = edit["range"]
        start,end = [offset(text,region[key]) for key in ["start","end"]]
        assert start<=end<=previous
        result = result[:start]+edit["newText"]+result[end:]
        previous = start
    return result


def verify(client):
    caps = {"workspace":{"workspaceEdit":{"documentChanges":True}}}
    features = client.ask("initialize",{"capabilities":caps})["capabilities"]
    assert features["documentFormattingProvider"] and features["selectionRangeProvider"]
    assert features["codeActionProvider"]["codeActionKinds"]==["quickfix"]
    uri = 'untitled:display/"南"'
    doc = {"uri":uri}
    params = {"textDocument":doc}
    version = 1

    def change(*changes):
        nonlocal version
        version += 1
        updates = [dict(text=c) if isinstance(c,str) else c for c in changes]
        client.send(message("textDocument/didChange",dict(textDocument=dict(doc,version=version),contentChanges=updates)))

    def ask(name,**more):
        return client.ask("textDocument/"+name,dict(params,**more))

    source = '{\r\n"🌱": [1,2],\r\n"busy": true\r\n}'
    client.send(message("initialized",{})+message("textDocument/didOpen",dict(textDocument=dict(doc,text=source,version=1))))
    assert not client.diagnostics(uri,version)
    here = point(1,7)
    hover = ask("hover",position=here)
    assert hover["range"]==span(1,7,8)
    assert "@number" in hover["contents"]["value"]
    selected, = ask("selectionRange",positions=[here])
    assert selected["range"]==hover["range"]
    assert selected["parent"]["range"]==span(1,6,11)
    assert ask("foldingRange")==[{"startLine":0,"endLine":2}]
    edits = ask("formatting",options={"tabSize":2,"insertSpaces":True})
    formatted = apply(source,edits)
    assert formatted=='{"🌱": [1, 2], "busy": true}\r\n'
    change(*[dict(range=item["range"],text=item["newText"]) for item in reversed(edits)])
    assert not client.diagnostics(uri,version)
    assert ask("formatting")==[]
    change({"range":span(0,3,3),"text":"bad"})
    assert client.read()["method"]=="window/logMessage"
    assert client.ask("textDocument/hover",dict(params,position=point(0,2)),error=True)["code"]==-32602
    change("[tr")
    assert client.diagnostics(uri,version)
    candidate, = ask("completion",position=point(0,3))["items"]
    incomplete = apply("[tr",[candidate["textEdit"]])
    assert incomplete=="[true"
    change(incomplete)
    issue, = client.diagnostics(uri,version)
    actions = ask("codeAction",range=issue["range"],context={"diagnostics":[issue],"only":["quickfix"]})
    action, = actions
    document, = action["edit"]["documentChanges"]
    assert document["textDocument"]==dict(doc,version=version)
    fixed = apply(incomplete,document["edits"])
    assert json.loads(fixed)==[True]
    change(fixed)
    assert not client.diagnostics(uri,version)
    rng = random.Random(3863)
    current = "[0]"
    for i in range(40):
        value = rng.randrange(10000)
        if i==0:
            change(current)
            assert not client.diagnostics(uri,version)
        change({"range":span(0,1,len(current)-1),"text":str(value)})
        current = f"[{value}]"
        assert not client.diagnostics(uri,version)
        assert ask("hover",position=point(0,1))["range"]==span(0,1,len(current)-1)
    client.send(message("textDocument/didClose",params))
    assert not client.diagnostics(uri,None)
    assert client.ask("shutdown") is None
    client.send(message("exit"))
    assert not client.process.wait(4)
    return fixed,formatted,version


def session(command,cwd=None):
    client = Client(command,cwd)
    try:
        return verify(client)
    finally:
        client.close()


if __name__=="__main__":
    grammar = "examples/jsonc.shuttle"
    style = Path("examples/jsonc.layout.json").resolve()
    reference = session(["transfusion","run","--","serve",grammar,style])
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        package(root,"station")
        (root/"src/service.blood").write_text(shuttle("emit-server","--compact","--namespace","station",grammar))
        run(root)
        assert "Language Server" in run(root,"--help")
        assert "unknown group" in run(root,Path("examples/worksheet.layout.json").resolve(),expected=2)
        assert session(["transfusion","run","--",style],root)==reference
    print(f"Source and isolated generated servers agree through version {reference[-1]}")
    print("Verified UTF-16 formatting, hover, folds, selections, live diagnostics, literal completion and versioned repair")
