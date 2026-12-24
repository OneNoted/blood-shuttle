import json
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

SHUTTLE = Path(sys.argv[1] if len(sys.argv) > 1 else "build/shuttle").resolve()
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


def bison(root, kind, tokens, rules):
    (root / "g.y").write_text(
        f"%define lr.type {kind}\n%define lr.default-reduction accepting\n%token {' '.join(tokens)}\n%%\n{rules}\n"
    )
    subprocess.run(["bison", "--xml=g.xml", "--report=itemsets", "-o", "g.c", "g.y"], cwd=root, check=True, capture_output=True)
    return ET.parse(root / "g.xml").findall("automaton/state")


def shuttle(root, strategy, tokens, rules):
    declarations = "".join(f'%token {token} "{token}";\n' for token in tokens)
    (root / "g.shuttle").write_text(f"%parser {strategy};\n{declarations}{rules}")
    return json.loads(subprocess.run([SHUTTLE, "states", "g.shuttle", "--json"], cwd=root, check=True, capture_output=True).stdout)


def compare(states, automaton):
    symbols = automaton["symbols"]
    pairs = {0: 0}
    queue = [0]
    assert len(states) == len(automaton["states"]) + 1
    for ours in queue:
        row, state = automaton["states"][ours], states[pairs[ours]]
        items = {(int(item.get("rule-number")), int(item.get("dot"))) for item in state.findall("itemset/item")}
        assert items == {(item["rule"], item["dot"]) for item in row["items"]}
        actions = row["actions"] + [choice for conflict in row["conflicts"] for choice in conflict["choices"]]
        reductions = {(r.get("symbol").replace("$end", "$"), int(r.get("rule"))) for r in state.findall("actions/reductions/reduction")}
        assert reductions == {(symbols[a["symbol"]], a["target"]) for a in actions if a["operation"] == "reduce"}
        moves = {(symbols[a["symbol"]], a["operation"]): a["target"] for a in actions}
        transitions = state.findall("actions/transitions/transition")
        assert len(actions) == len(transitions) + len(reductions)
        for transition in transitions:
            symbol, target = transition.get("symbol"), int(transition.get("state"))
            if symbol == "$end":
                assert moves["$", "accept"] == 0
                continue
            next_state = moves[symbol, transition.get("type")]
            if next_state not in pairs:
                pairs[next_state] = target
                queue.append(next_state)
            assert pairs[next_state] == target
    assert len(set(pairs.values())) == len(automaton["states"])
    return len(automaton["states"])


total = 0
with tempfile.TemporaryDirectory() as folder:
    for rules in GRAMMARS:
        tokens = sorted(set(re.findall(r"\b[A-Z]+\b", rules)))
        for strategy, kind in (("lalr", "lalr"), ("lr1", "canonical-lr")):
            total += compare(bison(Path(folder), kind, tokens, rules), shuttle(Path(folder), strategy, tokens, rules))
print(f"{total} states of {2 * len(GRAMMARS)} automata match GNU Bison")
