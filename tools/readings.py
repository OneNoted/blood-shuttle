from pathlib import Path
import subprocess
import sys
import tempfile

from generated import package
from oracle import shuttle


def build(root):
    package(root,"words.syntax")
    source = shuttle("emit-general-fold","--namespace","words.syntax","--compact","examples/attachment.shuttle")
    output = shuttle("emit","--compact","--namespace","report.json","examples/json.shuttle")
    (root/"src/english.blood").write_text(source)
    (root/"src/json.blood").write_text(output)
    (root/"src/main.blood").write_text(Path("examples/readings.blood.in").read_text())
    (root/"sentence.txt").write_bytes(Path("examples/platform.txt").read_bytes())
    (root/"preferences.json").write_bytes(Path("examples/attach-to-verb.json").read_bytes())


def main(args):
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        build(root)
        paths = [str(Path(item).resolve()) for item in args]
        return subprocess.run(["transfusion","run","--",*paths],cwd=root).returncode


if __name__=="__main__":
    sys.exit(main(sys.argv[1:]))
