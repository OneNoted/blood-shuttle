from pathlib import Path
import json
import random
import tempfile

from generated import package,run
from oracle import shuttle


def check(root,source,style):
    original = source.read_bytes()
    text = run(root,"layout",source,style)
    edits = json.loads(run(root,"layout-edits",source,style))
    end = len(original)
    result = original
    for change in reversed(edits):
        i,j = change["start"],change["end"]
        assert 0<=i<=j<=end
        assert original[i:j].strip()==b"" and not change["text"].strip()
        result = result[:i]+change["text"].encode()+result[j:]
        end = i
    assert result==text.encode()
    assert source.read_bytes()==original
    after = root/"after"
    after.write_bytes(result)
    assert run(root,"layout",after,style)==text
    assert not run(root,"layout-check",after,style)
    if edits:
        assert "needs formatting" in run(root,"layout-check",source,style,expected=1)
    return text,len(edits)


def json_cases(root):
    grammar = "examples/jsonc.shuttle"
    (root/"src/main.blood").write_text(shuttle("emit-cli","--compact",grammar))
    run(root)
    style = root/"style"
    policy = json.loads(Path("examples/jsonc.layout.json").read_text())
    source = root/"source"
    rng = random.Random(971)
    changes = 0
    for width in [8,12,24,48,100,256]:
        values = [{"名":[rng.random(),None,"☀"],"id":i,"active":i%2==0} for i in range(24)]
        original = json.dumps(values,ensure_ascii=False,separators=(",",":"))
        source.write_text(original)
        policy.update(width=width,indent=rng.randrange(1,6))
        style.write_text(json.dumps(policy))
        text,count = check(root,source,style)
        assert json.loads(text)==values
        assert text==shuttle("layout",grammar,source,style)
        changes += count
    raw = '[1, // a\r\n{"name":"//$","k":/* 👀 */null},]'
    source.write_bytes(raw.encode())
    text,count = check(root,source,style)
    assert text.count("/* 👀 */")==1 and text.count("// a")==1 and text.count('"//$"')==1
    assert "\n" not in text.replace("\r\n","")
    policy["lines"] = []
    style.write_text(json.dumps(policy))
    assert "layout changed" in run(root,"layout",source,style,expected=2)
    print(f"Independently replayed {changes+count} whitespace edits at six widths and on commented CRLF input")


def worksheet(root):
    grammar = "examples/worksheet.shuttle"
    (root/"src/main.blood").write_text(shuttle("emit-cli",grammar))
    run(root)
    style = Path("examples/worksheet.layout.json").resolve()
    source = Path("examples/crossing.sheet").resolve()
    text,count = check(root,source,style)
    assert text==shuttle("layout",grammar,source,style)
    after = root/"after"
    assert run(root,"validate",after)=="ok\n"
    assert text.count("\n")==source.read_text().count(";")
    bad = Path("examples/jsonc.layout.json").resolve()
    assert "unknown group" in run(root,"layout",source,bad,expected=2)
    print(f"Worksheet parser formatted {text.count(';')} statements in {count} edits. Incompatible policies rejected.")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        package(root,"parser")
        json_cases(root)
        worksheet(root)
