from pathlib import Path

from generated import package,run
from oracle import shuttle


if __name__=="__main__":
    root = Path("build/station")
    root.mkdir(exist_ok=True,parents=True)
    package(root,"station")
    (root/"src/main.blood").write_text(shuttle("emit-server","--namespace","station","--compact","examples/jsonc.shuttle"))
    (root/"style.json").write_bytes(Path("examples/jsonc.layout.json").read_bytes())
    run(root)
    print("Station JSONC server built in build/station. Run transfusion run -- style.json there.")
