from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from generated import package
from oracle import shuttle


def build(root):
    package(root,"config")
    source = shuttle("emit","--namespace","shuttle","--compact","examples/jsonc.shuttle")
    (root/"src/parser.blood").write_text(source)
    for path in Path("src").glob("config_*.blood"):
        if not path.name.endswith("_tests.blood"):
            shutil.copyfile(path,root/path)
    shutil.copyfile("examples/config.blood.in",root/"src/main.blood")


def main(args):
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        build(root)
        if len(args)>1:
            args[1] = str(Path(args[1]).resolve())
        if len(args)>2 and args[0] in {"patch","diff","guard","merge"}:
            args[2] = str(Path(args[2]).resolve())
        return subprocess.run(["transfusion","run","--",*args],cwd=root).returncode


if __name__=="__main__":
    sys.exit(main(sys.argv[1:]))
