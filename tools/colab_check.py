#!/usr/bin/env python3
"""Run chosen chapter notebooks in a clean kernel and print a short pass/fail report.

Meant for a managed Google Colab check of this repository (or any clean machine):

    !git clone -q --depth 1 -b BRANCH https://github.com/Muhammads786/data-foundations-books
    %cd data-foundations-books
    !python tools/colab_check.py data-analytics-bi/ch01.ipynb data-analytics-bi/ch15.ipynb

Each notebook runs top to bottom in its own kernel, exactly as "Run all" would (its
setup cell installs what it needs). The report lists, per notebook, the result, the
time taken and every output line that reports a check, then the commit, the Python,
Java and PostgreSQL versions used and the start and end times (UTC). The executed
notebooks and a full text log of every output are saved in colab-check-results/ and
zipped as colab-check-results.zip, to keep as the run's evidence.
"""

import datetime
import platform
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import nbformat
from nbclient import NotebookClient

PASS = re.compile(
    r"PASS|FAIL|rows|orders|denied|round-trip|other stores|Connected as|Ready for"
)
OUT = Path("colab-check-results")


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S UTC"
    )


def run(path: Path):
    nb = nbformat.read(path, as_version=4)
    t0 = time.time()
    client = NotebookClient(
        nb,
        timeout=5400,
        kernel_name="python3",
        resources={"metadata": {"path": str(path.parent.resolve())}},
    )
    try:
        client.execute()
        status = "OK"
    except Exception as exc:
        status = f"FAILED ({type(exc).__name__})"
    secs = time.time() - t0
    OUT.mkdir(exist_ok=True)
    stem = f"{path.parent.name}-{path.stem}"
    nbformat.write(nb, OUT / f"{stem}.executed.ipynb")
    passes, errors, log = [], [], []
    for i, cell in enumerate(nb.cells):
        if cell.cell_type != "code":
            continue
        log.append(f"===== cell {i} =====\n{cell.source}\n----- output -----")
        for o in cell.get("outputs", []):
            if o.output_type == "stream":
                log.append(o.text)
                passes += [ln.strip() for ln in o.text.splitlines() if PASS.search(ln)]
            elif o.output_type in ("execute_result", "display_data"):
                log.append(o.get("data", {}).get("text/plain", ""))
            elif o.output_type == "error":
                errors.append(f"{o.ename}: {o.evalue}"[:300])
                log.append(f"ERROR {o.ename}: {o.evalue}")
    (OUT / f"{stem}.log").write_text("\n".join(log), encoding="utf-8")
    return status, secs, passes, errors


def version(cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True)
        lines = (r.stdout + r.stderr).strip().splitlines()
        return [ln for ln in lines if not ln.startswith("Picked up")][0]
    except (OSError, IndexError):
        return "not found"


def main(paths):
    sha = version(["git", "rev-parse", "HEAD"])
    print(f"Commit {sha}, started {now()}", flush=True)
    results = []
    for p in map(Path, paths):
        print(f"Running {p} ...", flush=True)
        status, secs, passes, errors = run(p)
        results.append(status == "OK")
        print(f"{p}: {status} in {secs:.0f} s (timings vary by machine)")
        for line in passes:
            print(f"    {line}")
        for line in errors:
            print(f"    ERROR {line}")
    pg = sorted(Path("/usr/lib/postgresql").glob("*/bin/postgres"))
    print(
        f"Python {platform.python_version()} | {version(['java', '-version'])} | "
        f"{version([str(pg[-1]), '--version']) if pg else 'PostgreSQL not found'}"
    )
    print(f"Commit {sha}, finished {now()}")
    shutil.make_archive("colab-check-results", "zip", OUT)
    print(f"Executed notebooks and full logs: {OUT}/ (zipped: colab-check-results.zip)")
    ok = all(results)
    print(
        f"COLAB CHECK {'PASSED' if ok else 'FAILED'}: {sum(results)}/{len(results)} notebooks"
    )
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
