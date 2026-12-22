from pathlib import Path
import json
import random
import re
import tempfile

from generated import package,run
from oracle import shuttle


GRAMMAR = Path("examples/postcard.shuttle")
SCANNERS = {
    "INITIAL": r"(?P<BeginNote>\{#)|(?P<Open>\{\{)|(?P<Text>[^{]+|\{)",
    "Note": r"(?P<Nest>\{#)|(?P<EndNote>#\})|(?P<Remark>[^#{]+|[#\{])",
    "Code": r'(?P<Space>\s+)|(?P<Close>}})|(?P<Field>[a-zA-Z_]\w*(?:\.[a-zA-Z_]\w*)*)|(?P<Fallback>\?\?)|(?P<Pipe>\|)|(?P<Quote>")',
    "String": r'(?P<Unquote>")|(?P<Embed>\{\{)|(?P<Escape>\\["\\{])|(?P<Literal>[^"\\{]+|\{)',
}
PUSH = {"BeginNote":"Note","Nest":"Note","Open":"Code","Quote":"String","Embed":"Code"}
POP = {"Unquote","EndNote","Close"}


def scan(text):
    modes = ["INITIAL"]
    tokens = []
    history = []
    i = byte = 0
    while i < len(text):
        history.append(modes[-1])
        match = re.compile(SCANNERS[modes[-1]],re.ASCII).match(text,i)
        assert match,(i,text[i:i+10])
        tag = match.lastgroup
        word = match.group()
        end = byte+len(word.encode())
        tokens.append(dict(tag=tag,text=word,start=byte,end=end))
        if tag in POP:
            modes.pop()
        elif tag in PUSH:
            modes.append(PUSH[tag])
        byte = end
        i = match.end()
    assert modes==["INITIAL"]
    return tokens,history


def sample():
    rng = random.Random(2613)

    def placeholder(depth):
        expr = rng.choice(["x","item.name","_0","group.ID"])
        if depth:
            text = rng.choice(['🐚','\\"','\\\\','\\{','ab',''])
            expr += ' ?? "'+text+placeholder(depth-1)+'"'
        return "{{ "+expr+rng.choice([""," | upper"," | trim | lower"])+" }}"

    parts = [Path("examples/greeting.card").read_text()]
    for _ in range(50):
        depth = rng.randrange(1,9)
        parts.append("{#"*depth+" a # b { c "+"#}"*depth)
        parts.append(placeholder(rng.randrange(7))+" { × \n")
    return "".join(parts)


def verify(root):
    package(root,"parser")
    (root/"src/library.blood").write_text(shuttle("emit-cli",GRAMMAR))
    run(root)
    text = sample()
    expected,history = scan(text)
    card = root/"sample"
    card.write_text(text)
    assert json.loads(shuttle("all",GRAMMAR,card))==expected
    assert json.loads(run(root,"all",card))==expected
    trace = json.loads(run(root,"scan-trace",card))
    assert [trace["modes"][x["mode"]] for x in trace["attempts"]]==history
    assert run(root,"flat",card)==shuttle("flat",GRAMMAR,card)
    expanded = root/"expanded"
    expanded.write_text(shuttle("expand",GRAMMAR))
    assert json.loads(shuttle("all",expanded,card))==expected
    assert shuttle("validate",expanded,card).strip()=="ok"
    for prefix,mode in [('{{ a ?? "','String'),('{{','Code'),('{# {# #}','Note')]:
        card.write_text(prefix)
        assert f"unclosed lexer mode '{mode}'" in run(root,"validate",card,expected=2)
        preview = json.loads(run(root,"complete",card))
        assert not preview["may_end"] and preview["mode"]==mode
        assert run(root,"complete",card)==shuttle("complete",GRAMMAR,card)
    print(f"Checked {len(expected)} tokens and active modes across {len(text.encode())} bytes of nested templates")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d:
        verify(Path(d))
