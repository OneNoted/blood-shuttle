import json
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from oracle import shuttle


GRAMMARS = [
    "e: e PLUS e | e TIMES e | NUM;",
    "sum: sum ADD product | product; product: product MUL base | base; base: LP sum RP | NUM;",
    "s: lhs EQ rhs | rhs; lhs: STAR rhs | ID; rhs: lhs;",
    "s: A x D | B x E | A y E | B y D; x: C; y: C;",
    "s: a s b | %empty; a: X | Y; b: Z | %empty;",
    "s: L forms R; forms: forms expr | %empty; expr: s | ATOM;",
    "lines: lines stmt END | %empty; stmt: IF test THEN stmt ELSE stmt | IF test THEN stmt | RETURN; test: A | B;",
    "s: prefix body suffix; prefix: A prefix | %empty; body: middle | C body; middle: L body R | %empty; suffix: suffix B | %empty;",
    "s: x x; x: A x | B;",
    "s: a | b | c; a: X; b: X; c: X;",
]


def reference(root, mode, tokens, rules):
    source = root/"grammar.y"
    kind = "canonical-lr" if mode=="lr1" else "lalr"
    source.write_text(f"%define lr.type {kind}\n%define lr.default-reduction accepting\n"
                      f"%token {' '.join(tokens)}\n%%\n{rules}\n")
    subprocess.run(["bison","--xml=ref.xml","--report=itemsets","-o","ref.c",source],
                   cwd=root,check=True,capture_output=True,timeout=5)
    return ET.parse(root/"ref.xml").findall("automaton/state")


def verify(states, data):
    symbols = data["symbols"]
    found = {0:0}
    queue = [0]
    output = data["states"]
    assert len(states)==len(output)+1
    for i in queue:
        row = output[i]
        state = states[found[i]]
        expected = {(int(x.get("rule-number")),int(x.get("dot"))) for x in state.findall("itemset/item")}
        assert {(x["rule"],x["dot"]) for x in row["items"]}==expected
        actions = row["actions"]+[a for c in row["conflicts"] for a in c["choices"]]
        moves = {(symbols[a["symbol"]],a["operation"]):a["target"] for a in actions}
        reduces = {(symbols[a["symbol"]],a["target"]) for a in actions if a["operation"]=="reduce"}
        expected = {(r.get("symbol").replace("$end","$"),int(r.get("rule"))) for r in state.findall("actions/reductions/reduction")}
        assert reduces==expected,(i,reduces,expected)
        transitions = state.findall("actions/transitions/transition")
        assert len(actions)==len(transitions)+len(expected)
        for t in transitions:
            symbol = t.get("symbol")
            target = int(t.get("state"))
            if symbol=="$end":
                assert moves["$","accept"]==0
                assert states[target].find("actions/reductions/reduction").get("rule")=="accept"
                continue
            j = moves[symbol,t.get("type")]
            if j in found:
                assert found[j]==target
            else:
                found[j] = target
                queue.append(j)
    assert len(set(found.values()))==len(output)


def main():
    count = 0
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        source = root/"grammar.shuttle"
        for rules in GRAMMARS:
            tokens = sorted(set(re.findall(r"\b[A-Z]+\b",rules)))
            declarations = "".join(f'%token {t} "{t}";\n' for t in tokens)
            for mode in ["lalr","lr1"]:
                source.write_text(f"%parser {mode};\n"+declarations+rules)
                table = json.loads(shuttle("automaton",source))
                assert table["version"]==1 and table["algorithm"]==mode
                verify(reference(root,mode,tokens,rules),table)
                count += len(table["states"])
    print(f"{count} states across {2*len(GRAMMARS)} automata match Bison items, transitions and reductions")
    assert "LALR" in shuttle("check","examples/assign.shuttle")
    assert "LR(1)" in shuttle("check","examples/split.shuttle")
    assert "deref" in shuttle("parse-text","examples/assign.shuttle","**slot = *temp")


if __name__=="__main__":
    main()
