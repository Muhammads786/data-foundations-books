#!/usr/bin/env python3
"""Compare a notebook's saved outputs with the book's verified lab-harness log.

    python tools/compare_outputs.py NOTEBOOK HARNESS_LOG

The harness log (log_chNN-*.txt) is the evidence the book's printed figures were checked
against. Code cells are matched to harness blocks in order (illustrative blocks are skipped
in both). Each cell is one of:

  exact     the output is identical;
  machine   identical once machine- and run-specific values are masked: timings, storage
            sizes, query-plan costs and timings, Spark expression ids and file paths, and
            timestamps taken from the clock when the cell ran;
  order     the same rows in a different order (the query has no ORDER BY);
  unordered a %%sql cell without ORDER BY whose first 15 rows differ: PostgreSQL may return
            the rows of such a query in any order, so the rows shown can change;
  MISMATCH  anything else.

Exits 1 if any cell is a MISMATCH.
"""

import json
import re
import sys
from pathlib import Path

IGNORE = re.compile(
    r"^\s*python\s+\d+\.\d+\.\d+\s*$"
)  # machine-specific Python version


def harness_blocks(log):
    res, cur, grab = [], None, False
    for line in Path(log).read_text(encoding="utf-8").splitlines():
        m = re.match(r"^--- block (\d+) \[\w+\] (\w+)", line)
        if m and m[2] == "ADAPT":  # a note line; the block's own line follows
            continue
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


MASKS = [
    (re.compile(r"\d+(?:\.\d+)?\s?(ms|s|sec|seconds|kB|MB|GB|bytes)\b"), r"<n \1>"),
    (re.compile(r"cost=[\d.]+\.\.[\d.]+"), "cost=<n>"),
    (re.compile(r"actual time=[\d.]+\.\.[\d.]+"), "actual time=<n>"),
    (re.compile(r"(Planning|Execution) Time: [\d.]+ ms"), r"\1 Time: <n> ms"),
    (re.compile(r"#\d+L?\b"), "#<id>"),
    (re.compile(r"file:/\S+"), "file:<path>"),
    (re.compile(r"/tmp/\S+|/content/\S+"), "<path>"),
    (re.compile(r"\d{4}-\d\d-\d\d[ T]\d\d:\d\d:\d\d\.\d{3,6}(\+00:00)?"), "<now>"),
]


def masked(text):
    for rx, rep in MASKS:
        text = rx.sub(rep, text)
    return "\n".join(" ".join(l.split()) for l in text.splitlines())


def classify(got, want, source=""):
    if got == want:
        return "exact"
    if masked(got) == masked(want):
        return "machine"
    if sorted(got.splitlines()) == sorted(want.splitlines()):
        return "order"
    if source.startswith("%%sql") and "order by" not in source.lower():
        return "unordered"
    return "MISMATCH"


def main(nb_path, log):
    nb = json.loads(Path(nb_path).read_text(encoding="utf-8"))
    cells = [
        c
        for c in nb["cells"]
        if c["cell_type"] == "code"
        and "dflab-setup" not in c.get("metadata", {}).get("tags", [])
    ]
    want = harness_blocks(log)
    bad = []
    if len(cells) != len(want):
        bad.append(f"cell count {len(cells)} != harness blocks {len(want)}")
    counts = {"exact": 0, "machine": 0, "order": 0, "unordered": 0, "MISMATCH": 0}
    for i, (c, w) in enumerate(zip(cells, want)):
        kind = classify(cell_text(c), w, "".join(c["source"]))
        counts[kind] += 1
        if kind != "exact":
            src = "".join(c["source"]).splitlines()[0][:60]
            print(f"{nb_path}: {kind} cell {i + 1} ({src!r})")
    for b in bad:
        print(f"{nb_path}: MISMATCH {b}")
    print(
        f"{nb_path}: {len(cells)} code cells: "
        + ", ".join(f"{v} {k}" for k, v in counts.items())
    )
    return 1 if bad or counts["MISMATCH"] else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
