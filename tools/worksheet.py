from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from generated import package
from oracle import shuttle


def build(root):
    package(root,"worksheet")
    source = shuttle("emit-fold","--namespace","worksheet","--compact","examples/worksheet.shuttle")
    (root/"src/parser.blood").write_text(source)
    for path in Path("src").glob("measure_*.blood"):
        if not path.name.endswith("_tests.blood"):
            shutil.copyfile(path,root/path)
    shutil.copyfile("examples/worksheet.blood.in",root/"src/main.blood")
    shutil.copyfile("examples/crossing.sheet",root/"crossing.sheet")


def main(args):
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        build(root)
        i = 1 if args[:1]==["--json"] else 0
        if len(args)>i and args[i]!="--expr":
            args[i]=str(Path(args[i]).resolve())
        return subprocess.run(["transfusion","run","--",*args],cwd=root).returncode


if __name__=="__main__":
    sys.exit(main(sys.argv[1:]))
