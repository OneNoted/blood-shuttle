from pathlib import Path
import json
import tempfile

from generated import package,run
from oracle import shuttle
from readings import build


def sample(root):
    build(root)
    run(root)
    for preference in ["noun","verb"]:
        profile = Path(f"examples/attach-to-{preference}.json").resolve()
        source = Path("examples/platform.txt").resolve()
        results = json.loads(run(root,source,profile))
        assert len({item["reading"] for item in results})==5
        for item in results:
            reading = item["reading"]
            assert reading.replace("[","").replace("]","")==source.read_text().strip()
            assert reading.count("[")==reading.count("]")==5
            assert sum(item["attachments"].values())==2
            assert item["cost"]==(2-item["attachments"][preference])*3
        assert results[0]["cost"]==0


def standalone(root):
    package(root,"lab.grammar")
    count = 0
    for name,file in [("attachment","platform.txt"),("json","manifest.json"),("postcard","greeting.card")]:
        grammar = Path("examples",name+".shuttle")
        data = Path("examples",file).resolve()
        code = shuttle("emit-general-cli","--compact","--namespace","lab.grammar",grammar)
        (root/"src/program.blood").write_text(code)
        run(root)
        assert "best INPUT" in run(root,"--help")
        for cmd,args in [("chart",[]),("forest",[]),("ambiguity",[]),("best",["3"]),("derive",["0"])]:
            actual = run(root,cmd,data,*args)
            expected = shuttle(cmd,grammar,data,*args)
            assert actual==expected,(name,cmd)
            count += 1
        assert "rank outside" in run(root,"derive",data,"99",expected=1)
        assert "usage:" in run(root,"parse",data,expected=2)
    return count


DRIVER = '''
namespace consume

pub fn main() -> u8 {
    provide { std.sys.SystemStdio } {
        try {
            let p = english.load()?
            let input = "I saw the guide with the telescope near the station"
            let forest = english.parse_forest(p,input)?
            let tree = english.derivation(forest,4)?
            let context = english.Context {}
            let result = english.evaluate_tree(p,input,tree,mut context)?
            std.sys.Stdio.println(result.text)
            let previous = context.clone()
            let bad = tree.clone()
            bad.nodes[0].end += 1
            let rejected = try { let _ = english.evaluate_tree(p,input,bad,mut context)?; false } catch { _ => true }
            if !rejected || previous != context { return 1u8 }
            0u8
        } catch { _ => 1u8 }
    }
}
'''


def hooks(root):
    package(root,"consume")
    for mode in ["emit-general-fold","emit-hooks"]:
        source = shuttle(mode,"--namespace","english","examples/attachment.shuttle")
        (root/"src"/(mode+".blood")).write_text(source)
    (root/"src/consume.blood").write_text(DRIVER)
    run(root)
    assert run(root,"check").strip()=="".join(Path("examples/platform.txt").read_text().split())


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        for child in ["sample","cli","hooks"]:
            (root/child).mkdir()
        sample(root/"sample")
        hooks(root/"hooks")
        print("Two named runtimes validated five attachment readings and rejected bad spans before semantic callbacks")
        print(f"Compared {standalone(root/'cli')} standalone outputs with source-based chart and forest commands")
