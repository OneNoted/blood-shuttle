from fractions import Fraction as F
import json
import math
from pathlib import Path
import random
import tempfile

from generated import run
from worksheet import build


def verify_rows(root,path,expected):
    output = json.loads(run(root,"--json",path))
    assert len(output)==len(expected)
    data = path.read_bytes()
    for item,(key,wanted) in zip(output,expected.items()):
        assert item["name"]==key
        raw = data[item["start"]:item["end"]].decode()
        assert raw.startswith("show "+key+" =") and raw.endswith(";")
        assert math.isclose(item["value"],float(wanted),rel_tol=3e-13,abs_tol=1e-14),(raw,item,wanted)


def crossing(root):
    duration = F(9,2)/8
    energy = (12+F(35,100))*duration
    usable = 4*48*120*F(3,4)/1000
    expected = dict(duration=duration*60,perTrip=energy,usable=usable,trips=usable/energy,
                    charging=energy*60/(11*F(9,10)),intensity=energy*1000/(F(9,2)*F(1852,1000)),
                    rmsLoad=math.sqrt((12**2+9.6**2)/2))
    verify_rows(root,root/"crossing.sheet",expected)
    assert "6.946875  kWh" in run(root,"crossing.sheet")


def samples(root):
    rng = random.Random(901)
    lengths = {"mm":F(1,1000),"m":1,"km":1000,"ft":F("0.3048"),"mi":F("1609.344"),"nmi":1852}
    times = {"s":1,"min":60,"h":3600,"day":86400}
    masses = {"kg":1,"g":F(1,1000),"lb":F("0.45359237")}
    energies = {"J":1,"kJ":1000,"Wh":3600,"kWh":3600000}
    expected = {}
    lines = []
    for i in range(120):
        length,time,mass,energy = [rng.choice(list(t)) for t in (lengths,times,masses,energies)]
        a,b,c = [rng.randrange(1,1000) for _ in range(3)]
        speed = F(a)*lengths[length]/(b*times[time])
        key = f"kinetic{i}"
        expected[key] = F(1,2)*c*masses[mass]*speed**2/energies[energy]
        lines.append(f"show {key} = 0.5 * {c} [{mass}] * ({a} [{length}] / {b} [{time}])^2 as [{energy}];")
    path = root/"kinetic.sheet"
    path.write_text("\n".join(lines))
    verify_rows(root,path,expected)
    print(f"Checked {len(lines)} dimensional expressions against rational arithmetic and exact conversion ratios")


def edge_cases(root):
    values = {"-2^2":-4,"1 [L] as [cm^3]":1000,"sum(3 [s], 1 [min]) as [s]":63,
              "hypot(30 [mm], 4 [cm]) as [mm]":50,".5 [m] * 4E-2 [m] as [cm^2]":200,
              "1 [N] / 1 [m^2] as [Pa]":1,"20 [V] / 4 [ohm] as [A]":5,"1 [MHz] * 2 [us]":2}
    for expr,expected in values.items():
        row, = json.loads(run(root,"--json","--expr",expr))
        assert math.isclose(row["value"],expected),expr
    errors = {"1 [m] + 1 [s]":"incompatible","10 [m] as [s]":"incompatible","1 [mmol] / 0":"division",
              "never_defined":"undefined","sqrt(3 [m])":"even dimensions","1 [metres]":"unknown unit",
              "3^0.5":"integer power","1e9999":"numeric range","1 [s":"expected","abs(1,2)":"one argument"}
    for expr,part in errors.items():
        failure = run(root,"--expr",expr,expected=1)
        assert part in failure and "^" in failure,(expr,failure)
    print(f"Checked {len(values)} direct expressions, {len(errors)} source diagnostics and seven ferry worksheet rows")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        build(root)
        run(root)
        crossing(root)
        samples(root)
        edge_cases(root)
