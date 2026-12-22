from pathlib import Path
import json
import random
import tempfile

from generated import package,run
from oracle import shuttle


def normalize(root, path):
    expanded = root/"plain.shuttle"
    text = shuttle("expand",path)
    expanded.write_text(text)
    assert shuttle("expand",expanded)==text
    original = json.loads(shuttle("automaton",path))
    plain = json.loads(shuttle("automaton",expanded))
    for key in ["algorithm","start","terminals","states","resolutions"]:
        assert original[key]==plain[key],(path,key)
    for rule,other in zip(original["rules"],plain["rules"],strict=True):
        assert all(rule[k]==other[k] for k in ["head","body","label","rank"]),path
    return len(plain["states"])


def schedule(root,rng):
    source = "examples/ferry.shuttle"
    package(root,"parser")
    (root/"src/parser.blood").write_text(shuttle("emit-cli",source))
    run(root)
    lines = []
    expected = []
    for i in range(25):
        days = rng.choice(["daily","weekdays","weekends"])
        lines.append(f"route F{i} {days} {{")
        stops = []
        for j in range(rng.randint(1,8)):
            time = f"{rng.randrange(24):02}:{rng.randrange(60):02}"
            name = rng.choice(["Söder","Île du Parc","埠頭","Old Harbour"])
            links = [f"T{k}" for k in rng.sample(range(20),rng.randint(0,6))]
            flags = rng.sample(["bike","cafe","ramp"],rng.randint(0,3))
            connect = ""
            if links:
                tail = rng.choice(["",","])
                connect = " connect ["+", ".join(links)+tail+"]"
            lines.append(f'  {time} "{name}"{connect} {" ".join(flags)};')
            stops.append((time,name,links,flags))
        lines.append("}")
        expected.append((f"F{i}",days,stops))
    path = root/"input.ferry"
    path.write_text("\n".join(lines))
    tree = json.loads(run(root,"flat",path))
    assert tree==json.loads(shuttle("flat",source,path))
    results = []
    for n in tree["nodes"]:
        assert not n["symbol"].startswith("$")
        values = [results[i] for i in n["children"]]
        if n["label"]=="stop":
            links = []
            remaining = values[2:-1]
            if remaining and remaining[0]=="connect":
                end = remaining.index("]")
                links = remaining[2:end:2]
                remaining = remaining[end+1:]
            result = (values[0],json.loads(values[1]),links,remaining)
        elif n["label"]=="route":
            result = (values[1],values[2],values[4:-1])
        elif n["label"]=="schedule":
            result = values
        else:
            assert n["rule"]==0
            result = n["text"]
        results.append(result)
    assert results[-1]==expected
    for bad in ["","route F1 daily {}","route F1 daily { 24:10 \"A\"; }",
                "route F1 weekdays { 12:00 \"A\" connect []; }",
                "route F1 weekends { 12:00 \"A\" connect [T, ,]; }"]:
        path.write_text(bad)
        run(root,"flat",path,expected=2)
    print(f"Standalone flat trees reproduce 25 routes and {sum(len(s) for _,_,s in expected)} departures")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        files = sorted(Path("examples").glob("*.shuttle"))
        count = sum(normalize(root,path) for path in files)
        print(f"{len(files)} expanded grammars are fixed points with {count} matching LR states")
        schedule(root,random.Random(3281))
