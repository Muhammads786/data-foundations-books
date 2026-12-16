#!/usr/bin/env python3
"""Execute chapter notebooks in a clean kernel and save them with their outputs.

    python tools/run_notebooks.py data-science/ch05.ipynb [more.ipynb ...]

Each notebook runs in its own new kernel from its own folder (as in Colab and nbmake).
Exits non-zero if any cell raises an error.
"""
import sys
import time
from pathlib import Path

import nbformat
from nbclient import NotebookClient


def main(paths):
    failed = []
    for p in map(Path, paths):
        t0 = time.time()
        nb = nbformat.read(p, as_version=4)
        client = NotebookClient(nb, timeout=3600, kernel_name="python3",
                                resources={"metadata": {"path": str(p.parent.resolve())}})
        try:
            client.execute()
            status = "OK"
        except Exception as exc:  # keep the partial outputs for diagnosis
            status = f"ERROR {type(exc).__name__}"
            failed.append(str(p))
        nbformat.write(nb, p)
        print(f"{p}: {status} ({time.time() - t0:.0f} s)", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
