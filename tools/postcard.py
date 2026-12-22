from pathlib import Path
import subprocess
import sys
import tempfile

from generated import package
from oracle import shuttle


def build(root):
    package(root,"parser")
    source = shuttle("emit-fold","examples/postcard.shuttle")
    (root/"src/library.blood").write_text(source)
    (root/"src/postcard.blood").write_text(Path("examples/postcard.blood.in").read_text())


def main(args):
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        build(root)
        if args:
            args[0] = str(Path(args[0]).resolve())
        return subprocess.run(["transfusion","run","--",*args],cwd=root).returncode


if __name__=="__main__":
    sys.exit(main(sys.argv[1:]))
