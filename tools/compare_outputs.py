#!/usr/bin/env python3
"""Compare a notebook's saved outputs with the book's verified lab-harness log.

    python tools/compare_outputs.py NOTEBOOK HARNESS_LOG

The harness log (log_chNN-*.txt) is the evidence the book's printed figures were checked
against. Code cells are matched to harness blocks in order (illustrative blocks are skipped
in both). Prints one line per mismatching cell; exits 1 if any differ.
"""
import json
import re
import sys
from pathlib import Path

IGNORE = re.compile(r"^\s*python\s+\d+\.\d+\.\d+\s*$")  # machine-specific Python version


def harness_blocks(log):
    res, cur, grab = [], None, False
    for line in Path(log).read_text(encoding="utf-8").splitlines():
        m = re.match(r"^--- block (\d+) \[\w+\] (\w+)", line)
        if m:
            grab = False
            cur = None if m[2] == "SKIP" else []
            if cur is not None:
                res.append(cur)
            continue
        if line == ">>>" and cur is not None:
            grab = True
            continue
        if grab and cur is not None:
            cur.append(line)
    return [norm(b) for b in res]


def norm(lines):
    return "\n".join(l.rstrip() for l in lines if not IGNORE.match(l)).strip()


def cell_text(cell):
    parts = []
    for o in cell.get("outputs", []):
        if o["output_type"] == "stream" and o["name"] == "stdout":
            parts.append("".join(o["text"]))
        elif o["output_type"] in ("execute_result", "display_data"):
            t = o.get("data", {}).get("text/plain")
            if t and not o.get("data", {}).get("image/png"):
                parts.append("".join(t) + "\n")
        elif o["output_type"] == "error":
            parts.append(f"ERROR {o['ename']}: {o['evalue']}")
    return norm("".join(parts).splitlines())


def main(nb_path, log):
    nb = json.loads(Path(nb_path).read_text(encoding="utf-8"))
    cells = [c for c in nb["cells"] if c["cell_type"] == "code"
             and "dflab-setup" not in c.get("metadata", {}).get("tags", [])]
    want = harness_blocks(log)
    bad = []
    if len(cells) != len(want):
        bad.append(f"cell count {len(cells)} != harness blocks {len(want)}")
    for i, (c, w) in enumerate(zip(cells, want)):
        got = cell_text(c)
        if got != w:
            src = "".join(c["source"]).splitlines()[0][:60]
            bad.append(f"cell {i + 1} ({src!r})")
    for b in bad:
        print(f"{nb_path}: MISMATCH {b}")
    print(f"{nb_path}: {len(cells)} code cells, {len(bad)} mismatches")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
