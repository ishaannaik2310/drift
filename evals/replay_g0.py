"""Replay the original qualification against the verified pre-expansion sources."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from drift.local_cpu import sha_file


FROZEN = Path(".drift/lexical-before")
HISTORICAL = Path("evals/receipts/qualification/repeat")
DATA = Path("evals/dev.jsonl")
CONFIG = Path("evals/qualification.json")


def check(path, expected):
    if sha_file(path) != expected:
        raise ValueError(f"baseline digest mismatch: {path.name}")


def replay(destination):
    historical = json.loads((HISTORICAL / "run.json").read_bytes())
    inventory = json.loads((FROZEN / "inventory.json").read_bytes())
    check(DATA, historical["dataset_sha256"])
    check(CONFIG, historical["config_sha256"])
    check(FROZEN / "manifest.json", historical["manifest_sha256"])
    inputs = {"evals/dev.jsonl": DATA, "evals/qualification.json": CONFIG,
              "fixtures/django/manifest.json": FROZEN / "manifest.json"}
    for name in ("corpus.py", "index.py", "query.py", "qualification.py",
                 "generation.py", "local_cpu.py", "winmetrics.py", "__init__.py"):
        key = f"drift/{name}"
        source = FROZEN / name if name in {"corpus.py", "index.py", "query.py", "qualification.py"} else Path(key)
        if name == "local_cpu.py":
            # The original binary adapter is captured before schema and receipt-path support was added.
            source = FROZEN / "local_cpu.py"
        check(source, inventory[key])
        inputs[key] = source
    for item in json.loads((FROZEN / "manifest.json").read_bytes())["files"]:
        source = Path("fixtures/django") / item["release"] / item["path"]
        check(source, item["sha256"])
        inputs[source.as_posix()] = source
    destination.mkdir(parents=True, exist_ok=True)
    if any(destination.iterdir()):
        raise FileExistsError(destination)
    with TemporaryDirectory(dir=".drift") as tmp:
        root = Path(tmp).resolve()
        for name, source in inputs.items():
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        assets = Path(".drift/artifacts").resolve()
        for source in assets.rglob("*"):
            if source.is_file():
                target = root / ".drift/artifacts" / source.relative_to(assets)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
        code = ("from pathlib import Path; from drift.qualification import qualify; import json; "
                "print(json.dumps(qualify(Path('evals/dev.jsonl'), Path('evals/qualification.json'))))")
        run = subprocess.run([sys.executable, "-c", code], cwd=root, capture_output=True, text=True, check=True)
        output = root / json.loads(run.stdout)["receipt"]
        for name in ("outputs.jsonl", "memory.json", "run.json"):
            shutil.copyfile(output / name, destination / name)
        shutil.copyfile(root / ".drift/qualification-runtime.log", destination / "runtime.log")
    print(f"G0 raw receipt: {destination}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    replay(parser.parse_args().output)
