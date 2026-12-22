from pathlib import Path
import json
import shutil
import tempfile

from generated import package,run
from oracle import shuttle


LANGUAGE = Path("examples/shuttle.shuttle")


def rebuild(root):
    package(root,"shuttle")
    for path in Path("src").glob("*.blood"):
        if path.name!="embedded.blood" and not path.name.endswith("_tests.blood"):
            shutil.copyfile(path,root/path)
    data = root/"src/embedded.blood"
    data.write_text('''namespace shuttle

fn embedded_reader() -> Parser fails { Problem } {
    fail Problem { at: 0, why: "reader unavailable" }
}
''')
    source = LANGUAGE.resolve()
    assert "reader unavailable" in run(root,"check",source,expected=2)
    restored = run(root,"bootstrap",source)
    assert restored==Path("src/embedded.blood").read_text()
    data.write_text(restored)
    run(root)
    assert run(root,"bootstrap",source)==restored
    assert run(root,"emit-cli",source)==shuttle("emit-cli",source)
    summary = json.loads(run(root,"bootstrap-check",source))
    assert summary["generations"]==2
    print(f"Seed-only rebuild reproduces {summary['bytes']} embedded bytes and the complete standalone reader")


def trees(root):
    package(root,"parser")
    (root/"src/parser.blood").write_text(shuttle("emit-cli",LANGUAGE))
    run(root)
    total = 0
    files = sorted(Path("examples").glob("*.shuttle"))
    for source in files:
        explicit = run(root,"flat",source.resolve())
        assert explicit==shuttle("syntax",source)
        nodes = json.loads(explicit)["nodes"]
        leaves = [(n["start"],n["end"]) for n in nodes if n["rule"]==0]
        words = json.loads(shuttle("words",source))
        assert leaves==[(w["start"],w["end"]) for w in words if w["tag"]!="eof"]
        total += len(leaves)
        data = source.read_bytes()
        outline = json.loads(shuttle("outline",source))
        for item in outline:
            assert data[item["name_start"]:item["name_end"]].decode()==item["name"]
            assert data[item["start"]:item["end"]].endswith(b";")
    print(f"Generated and embedded readers agree on {len(files)} grammar trees and {total} seed token spans")
    test = root/"mistake"
    for text in ['%start s', 's: "x" |;', 's: ()*;', 's: %list(x,);', 's: "x" @;', 's: "oops;']:
        test.write_text(text)
        assert run(root,"flat",test,expected=2)==shuttle("syntax",test,expected=2)
    test.write_text("s: unknown;")
    assert json.loads(shuttle("outline",test))[0]["name"]=="s"
    assert "undefined" in shuttle("check",test,expected=2)


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d:
        rebuild(Path(d))
    with tempfile.TemporaryDirectory() as d:
        trees(Path(d))
