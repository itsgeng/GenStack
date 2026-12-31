"""Replay the CSV ledger offline with synthetic thread IDs. Python 3.9+."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
CLI = HERE.parent / "genstack" / "scripts" / "genstack.py"
TARGET = ("Build a Python CLI that reads small UTF-8 CSV files from stdin and writes "
          "the header and first copy of each distinct data row to stdout in input order.")


def replay():
    with tempfile.TemporaryDirectory(prefix="genstack-demo-") as work:
        def run(actor, *args):
            return json.loads(subprocess.check_output(
                [sys.executable, "-B", str(CLI), *map(str, args)],
                cwd=work, stdin=subprocess.DEVNULL,
                env=dict(os.environ, CODEX_THREAD_ID=actor, PYTHONUTF8="1")))

        initial = run("demo-launcher", "init", work, "CsvDemo", TARGET)
        project = initial["project"]
        bound = run("demo-orchestrator", "bind", project, initial["version"])
        return run("demo-orchestrator", "apply", project, bound["version"], "--full", "--file", HERE / "events.json")


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
