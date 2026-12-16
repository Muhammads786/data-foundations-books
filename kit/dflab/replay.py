"""Replay the code cells of chapter notebooks, in order, to rebuild a chapter's start state.

    python -m dflab.replay data-analytics/ch01.ipynb data-analytics/ch02.ipynb ...

Each chapter runs in a fresh namespace, as in the book's lab harness: ``%%sql`` cells run in
PostgreSQL, Python cells run with ``display = print``. The setup cell is skipped. Any error
stops the replay with a non-zero exit code.
"""

import ast
import json
import sys
import time
from pathlib import Path

from dflab.sqlmagic import run_sql


def run_python(code, label, ns):
    tree = ast.parse(code, filename=label)
    last = tree.body[-1] if tree.body else None
    if isinstance(last, ast.Expr):
        tree.body.pop()
    exec(compile(tree, label, "exec"), ns)
    if isinstance(last, ast.Expr):
        result = eval(compile(ast.Expression(last.value), label, "eval"), ns)
        if result is not None:
            print(result.to_string() if hasattr(result, "to_string") else result)


def code_cells(path):
    nb = json.loads(Path(path).read_text(encoding="utf-8"))
    for i, cell in enumerate(nb["cells"]):
        if cell["cell_type"] != "code":
            continue
        tags = cell.get("metadata", {}).get("tags", [])
        if "dflab-setup" in tags:
            continue
        yield i, "".join(cell["source"])


def main(paths):
    for path in paths:
        t0 = time.time()
        ns = {"display": print, "__name__": "__main__"}
        n = 0
        for i, src in code_cells(path):
            print(f"--- {path} cell {i}", flush=True)
            if src.startswith("%%sql"):
                run_sql(src.split("\n", 1)[1] if "\n" in src else "")
            else:
                run_python(src, f"{path}#{i}", ns)
            n += 1
        spark = ns.get("spark")
        print(
            f"=== {Path(path).name}: {n} cells in {time.time() - t0:.0f} s", flush=True
        )
        if spark is not None and hasattr(spark, "stop"):
            pass  # one Spark session per process, shared like the harness
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
