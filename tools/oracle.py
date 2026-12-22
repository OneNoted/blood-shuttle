import itertools
import json
from pathlib import Path
import random
import re
import subprocess
import tempfile


def shuttle(*args, expected=0):
    p = subprocess.run(["transfusion","run","--",*args],capture_output=True,timeout=20)
    assert p.returncode==expected,(args,p.returncode,p.stderr.decode())
    return (p.stderr if expected else p.stdout).decode()


def oracle(text, rules):
    pos = 0
    offset = 0
    result = []
    while pos < len(text):
        for end in range(min(len(text),pos+20),pos,-1):
            raw = text[pos:end]
            tag = next((name for name,pattern in rules if pattern.fullmatch(raw)),None)
            if tag is not None:
                size = len(raw.encode())
                result.append(dict(tag=tag,text=raw,start=offset,end=offset+size))
                pos = end
                offset += size
                break
        else:
            raise AssertionError(text[pos:pos+20])
    return result


def compare(root):
    rng = random.Random(163)
    patterns = [
        ("Space",r"\s+"),("Keyword","and"),("Choice","a|ab|aba"),
        ("Repeat",r"b(a?b)+"),("Name",r"[a-z_]\w*"),
        ("Number",r"\d+(\.\d+)?"),("Symbol",r"(<|>|!|=)=?"),
        ("Greek","[α-ω]+"),("Other","."),
    ]
    rules = [(name,re.compile(pattern,re.ASCII)) for name,pattern in patterns]
    grammar = root/"test.shuttle"
    grammar.write_text("\n".join(f"%{'skip' if tag=='Space' else 'token'} {tag} /{regex}/;" for tag,regex in patterns))
    alphabet = "abcαβω🍂🪩\t0_>!<.=8"
    inputs = ["".join(w) for w in itertools.product("ab0=β",repeat=4)]
    inputs += ["".join(rng.choices(alphabet,k=rng.randint(1,16))) for _ in range(500)]
    inputs += ["and","and2","aba","abba","3.45","4.0.2","é","aß1"]
    text = " \n".join(inputs)
    path = root/"input"
    path.write_text(text)
    expected = oracle(text,rules)
    assert json.loads(shuttle("all",grammar,path))==expected
    assert json.loads(shuttle("lex",grammar,path))==[v for v in expected if v["tag"]!="Space"]
    print(f"{len(expected)} tokens match exhaustive longest prefixes from Python re")


def main():
    with tempfile.TemporaryDirectory() as d:
        compare(Path(d))
    source = "examples/pulse.shuttle"
    cue = json.loads(shuttle("scan",source,'at 10:03 say "A → B";'))
    assert [v["tag"] for v in cue]==["AT","TIME","SAY","LABEL","END"]
    assert ":2:3:" in shuttle("scan",source,"at\n  !",expected=2)
    assert "13 declarations" in shuttle("check",source)


if __name__=="__main__":
    main()
