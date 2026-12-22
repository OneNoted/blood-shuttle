from pathlib import Path
import random
import re
import tempfile

from lsp import Client, message, point
from oracle import shuttle


TOKEN = re.compile(r'#[^\r\n]*|"(?:[^"\\]|\\.)*"|/(?:[^/\\]|\\.)*/|%?[a-zA-Z_]\w*|[^\s]')
DOCUMENT = {"uri":"untitled:example"}
PARAMS = {"textDocument":DOCUMENT}


def tokens(text):
    return [match[0].rstrip() for match in TOKEN.finditer(text)]


def scramble(text,rng):
    parts = []
    for i,token in enumerate(tokens(text)):
        if i%11==4:
            parts.append(f"# item {i} 🍋\r\n")
        parts.append(token)
        parts.append("\r\n" if token.startswith("#") else rng.choice([" ","\t","  ","\r\n","\r\n\r\n"]))
    return "".join(parts)


def index(text,position):
    base = sum(len(line) for line in text.splitlines(keepends=True)[:position["line"]])
    return base+len(text[base:].encode("utf-16-le")[:2*position["character"]].decode("utf-16-le"))


def highlighting(text,raw,legend):
    lines = text.splitlines()
    line = col = 0
    last = -1
    count = 0
    assert len(raw)%5 == 0
    reconstructed = []
    for i in range(0,len(raw),5):
        delta,offset,length,kind,flags = raw[i:i+5]
        if delta:
            line += delta
            col = last = 0
        col += offset
        assert col>=last and length
        encoded = lines[line].encode("utf-16-le")
        last = col+length
        value = encoded[col*2:last*2].decode("utf-16-le")
        assert value and legend[kind]
        if value.startswith("#"):
            assert legend[kind]=="comment"
        if value.startswith("%"):
            assert legend[kind]=="keyword"
        if flags:
            assert re.fullmatch(r"[A-Za-z_]\w*",value)
        count += 1
        reconstructed.append(value)
    assert "".join(reconstructed)=="".join(tokens(text))
    return count


def verify(client,path):
    packet = client.ask("initialize",{"capabilities":{}})
    legend = packet["capabilities"]["semanticTokensProvider"]["legend"]["tokenTypes"]
    client.send(message("initialized",{}))
    rng = random.Random(211)
    total = 0
    examples = sorted(Path("examples").glob("*.shuttle"))
    for source in examples:
        original = scramble(source.read_text(),rng)
        path.write_bytes(original.encode())
        updated = shuttle("format",path)
        assert tokens(original)==tokens(updated)
        assert "\n" not in updated.replace("\r\n","")
        path.write_bytes(updated.encode())
        assert shuttle("format",path)==updated
        item = dict(DOCUMENT,text=original,version=1,languageId="shuttle")
        client.send(message("textDocument/didOpen",dict(textDocument=item)))
        client.diagnostics(DOCUMENT["uri"],1)
        options = dict(tabSize=4,insertSpaces=True)
        edit, = client.ask("textDocument/formatting",dict(PARAMS,options=options))
        assert original[:index(original,edit["range"]["start"])]+edit["newText"]+original[index(original,edit["range"]["end"]):]==updated
        changes = [dict(text=updated)]
        client.send(message("textDocument/didChange",dict(textDocument=dict(DOCUMENT,version=2),contentChanges=changes)))
        client.diagnostics(DOCUMENT["uri"],2)
        assert client.ask("textDocument/formatting",dict(PARAMS,options=options))==[]
        folds = client.ask("textDocument/foldingRange",PARAMS)
        assert all(r["startLine"]<r["endLine"]<len(updated.splitlines()) for r in folds)
        raw = client.ask("textDocument/semanticTokens/full",PARAMS)
        total += highlighting(updated,raw["data"],legend)
        client.send(message("textDocument/didClose",PARAMS))
        client.diagnostics(DOCUMENT["uri"],None)
    text = "%token Word /[a-z]+/;\nexpr: Wo"
    item = dict(DOCUMENT,text=text,version=1,languageId="shuttle")
    client.send(message("textDocument/didOpen",dict(textDocument=item)))
    assert client.diagnostics(DOCUMENT["uri"],1)
    result = client.ask("textDocument/completion",dict(PARAMS,position=point(1,8)))
    hint, = result["items"]
    edit = hint["textEdit"]
    assert edit["newText"]=="Word" and edit["range"]["start"]==point(1,6)
    client.ask("shutdown")
    client.send(message("exit"))
    assert client.process.wait(8)==0
    print(f"Checked {len(examples)} shuffled grammars, {total} highlighted ranges, idempotent edits, folds and incomplete word replacement")


if __name__=="__main__":
    session = Client()
    try:
        with tempfile.TemporaryDirectory() as root:
            verify(session,Path(root)/"input.shuttle")
    finally:
        session.close()
