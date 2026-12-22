from pathlib import Path
import json
import os
import select
import subprocess
import time

COMMAND = ["transfusion","run","--","lsp"]


def frame(body):
    data = json.dumps(body,ensure_ascii=False,separators=(",",":")).encode()
    return f"Content-Length: {len(data)}\r\n\r\n".encode()+data


def message(method,params=None,key=None):
    value = {"jsonrpc":"2.0","method":method,"params":params}
    if key is not None:
        value["id"] = key
    return frame(value)


class Client:
    def __init__(self,command=COMMAND,cwd=None):
        self.process = subprocess.Popen(command,cwd=cwd,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        self.data = b""
        self.key = 100

    def send(self,data):
        self.process.stdin.write(data)
        self.process.stdin.flush()

    def read(self):
        stop = time.monotonic()+8

        def more():
            assert select.select([self.process.stdout],[],[],max(0,stop-time.monotonic()))[0], "no response"
            chunk = os.read(self.process.stdout.fileno(),65536)
            assert chunk, "lost server"
            self.data += chunk

        while b"\r\n\r\n" not in self.data:
            more()
        header,self.data = self.data.split(b"\r\n\r\n",1)
        assert header.startswith(b"Content-Length: ")
        size = int(header.split(b": ")[1])
        while len(self.data)<size:
            more()
        packet,self.data = self.data[:size],self.data[size:]
        result = json.loads(packet)
        assert result["jsonrpc"]=="2.0"
        return result

    def ask(self,method,params=None,error=False):
        self.key += 1
        self.send(message(method,params,self.key))
        packet = self.read()
        assert packet["id"] == self.key, packet
        assert ('error' in packet)==error,packet
        return packet["error" if error else "result"]

    def diagnostics(self,uri,version):
        packet = self.read()
        assert packet["method"]=="textDocument/publishDiagnostics", packet
        report = packet["params"]
        assert report["uri"]==uri and report.get("version")==version
        return report["diagnostics"]

    def close(self):
        if self.process.poll() is None:
            self.process.kill()
        self.process.wait()
        self.process.stdout.close()
        self.process.stdin.close()


def point(line,char):
    return {"line":line,"character":char}


def span(line,start,end):
    return {"start":point(line,start),"end":point(line,end)}


def verify(client):
    assert client.ask("bad",error=True)["code"] == -32002
    caps = {"workspace":{"workspaceEdit":{"documentChanges":True}}}
    data = message("initialize",{"capabilities":caps},"𐐷𐐹")
    offset = data.index("𐐷".encode())+2
    for part in [data[:5],data[5:offset],data[offset:]]:
        client.send(part)
        time.sleep(0.01)
    packet = client.read()
    assert packet["id"]=="𐐷𐐹"
    providers = packet["result"]["capabilities"]
    assert providers["textDocumentSync"]["change"]==2
    assert providers["positionEncoding"]=="utf-16"
    client.send(message("initialized",{})+b"Content-Length: 1\r\n\r\n{"+message("unknown"))
    assert client.read()["error"]["code"]==-32700
    uri = 'untitled:🖋/a"b.shuttle'
    document = {"uri":uri}
    text = '%token Fruit "🍉";\r\nstart: "🍉" | fruit;\r\n'
    opened = {**document,"version":1,"text":text,"languageId":"shuttle"}
    client.send(message("textDocument/didOpen",{"textDocument":opened}))
    problem, = client.diagnostics(uri,1)
    assert problem["message"]=="Undefined symbol 'fruit'" and problem["range"]==span(1,14,19)

    def revise(version,changes):
        params = dict(textDocument=dict(document,version=version),contentChanges=changes)
        client.send(message("textDocument/didChange",params))

    revise(2,[dict(range=span(1,14,15),text="F")])
    assert not client.diagnostics(uri,2)
    revise(1,[dict(text="bad")])
    pos = dict(textDocument=document,position=point(1,8))
    target, = client.ask("textDocument/definition",pos)
    assert target==dict(uri=uri,range=span(0,7,12)), target
    assert client.ask("textDocument/hover",pos)["contents"]["value"]==text.splitlines()[0]
    refs = client.ask("textDocument/references",dict(pos,context={"includeDeclaration":False}))
    assert [ref["range"] for ref in refs]==[span(1,7,11),span(1,14,19)]
    assert client.ask("textDocument/prepareRename",pos) is None
    pos["position"]=point(1,15)
    assert client.ask("textDocument/prepareRename",pos)["placeholder"]=="Fruit"
    change, = client.ask("textDocument/rename",dict(pos,newName="Melon"))["documentChanges"]
    assert change["textDocument"]==dict(document,version=2)
    revise(3,[dict(range=item["range"],text=item["newText"]) for item in reversed(change["edits"])])
    assert not client.diagnostics(uri,3)
    assert "Melon" in client.ask("textDocument/hover",pos)["contents"]["value"]
    assert "already used" in client.ask("textDocument/rename",dict(pos,newName="start"),True)["message"]
    revise(4,[dict(range=span(1,9,10),text="")])
    assert "surrogate" in client.read()["params"]["message"]
    assert "out of sync" in client.ask("textDocument/hover",pos,True)["message"]
    revise(5,[dict(text=Path("examples/shuttle.shuttle").read_text())])
    assert not client.diagnostics(uri,5)
    symbols = client.ask("textDocument/documentSymbol",dict(textDocument=document))
    assert any(item["name"]=="lexical" and item["containerName"]=="declaration" for item in symbols)
    client.send(message("textDocument/didClose",dict(textDocument=document)))
    assert not client.diagnostics(uri,None)
    assert client.ask("textDocument/hover",pos,True)["code"]==-32602
    assert client.ask("shutdown") is None
    client.send(message("exit"))
    assert client.process.wait(8)==0
    assert not client.data and not client.process.stdout.read()
    print(f"Verified framing, Unicode edits, diagnostics, references, rename and {len(symbols)} grammar symbols over stdio")


def abnormal():
    for payload,status in [(message("exit"),1),(b"Content-Length: 100\r\n\r\n{}",2),
                           (b"Content-Length: 4194305\r\n\r\n",2)]:
        result = subprocess.run(COMMAND,input=payload,capture_output=True,timeout=8)
        assert result.returncode==status and not result.stdout
        if status==2:
            assert b"editor stream" in result.stderr


if __name__=="__main__":
    session = Client()
    try:
        verify(session)
    finally:
        session.close()
    abnormal()
