#!/usr/bin/env python3
"""Hosted notebook replay evidence. Does not claim managed Colab or book-output parity."""
import argparse
import csv
import difflib
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

VOLUMES = ("data-information-analytics", "data-engineering",
           "data-analytics-bi", "data-science",
           "data-science-foundations", "data-science-applied",
           "agile-data-delivery")


def now():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def version(cmd):
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return (result.stdout + result.stderr).strip()
    except Exception as exc:
        return str(exc)


def plan(volume, out):
    paths = sorted(Path(volume).glob("ch*.ipynb"), key=lambda p: p.name)
    if not paths:
        raise ValueError(f"No notebooks found in {volume}")
    if any(not re.fullmatch(r"ch[0-9]+\.ipynb", p.name) for p in paths):
        raise ValueError("Unexpected chapter notebook filename")
    for extra in ("answers.ipynb", "appendix-a.ipynb"):
        if (Path(volume) / extra).exists():
            paths.append(Path(volume) / extra)
    jobs = [{"id": p.stem, "notebook": p.as_posix(),
             "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in paths]
    write_json(out, {"volume": volume, "sha": os.getenv("GITHUB_SHA") or
                     version(["git", "rev-parse", "HEAD"]), "notebooks": jobs})
    print("matrix=" + json.dumps({"include": jobs}, separators=(",", ":")))


def cell_text(nb):
    lines = []
    for i, cell in enumerate(nb.cells):
        if cell.cell_type != "code":
            continue
        lines.append(f"===== cell {i} =====")
        for output in cell.get("outputs", []):
            if output.output_type == "stream":
                lines.append(output.text)
            elif output.output_type in ("display_data", "execute_result"):
                lines.append(output.get("data", {}).get("text/plain", "[non-text output; see executed notebook]"))
            elif output.output_type == "error":
                lines.extend(output.get("traceback", []) or [f"{output.ename}: {output.evalue}"])
    return "\n".join(lines) + "\n"


def run(notebook, out):
    import nbformat
    from nbclient import NotebookClient
    out.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    pg = sorted(Path("/usr/lib/postgresql").glob("*/bin/postgres"))
    row = {"notebook": notebook.as_posix(), "sha": os.getenv("GITHUB_SHA") or
           version(["git", "rev-parse", "HEAD"]), "started_utc": now(),
           "python": platform.python_version(), "java": version(["java", "-version"]),
           "postgresql": version([str(pg[-1]), "--version"]) if pg else version(["postgres", "--version"]),
           "sha256": hashlib.sha256(notebook.read_bytes()).hexdigest(),
           "status": "ERROR", "error": "", "output_comparison": "NOT_CHECKED"}
    nb = None
    try:
        nb = nbformat.read(notebook, as_version=4)
        nbformat.validate(nb)
        baseline = cell_text(nb)
        baseline_has_output = any(c.get("outputs") for c in nb.cells if c.cell_type == "code")
        for cell in nb.cells:
            if cell.cell_type == "code":
                cell.outputs = []
                cell.execution_count = None
        NotebookClient(nb, timeout=5400, kernel_name="python3",
                       allow_errors=False,
                       resources={"metadata": {"path": str(notebook.parent.resolve())}}).execute()
        code = [c for c in nb.cells if c.cell_type == "code" and c.source.strip()]
        missing = [i for i, c in enumerate(nb.cells) if c.cell_type == "code"
                   and c.source.strip() and c.get("execution_count") is None]
        row["code_cells"] = len(code)
        row["unexecuted_cells"] = missing
        if not code or missing:
            row.update(status="INCOMPLETE", error=f"No code or unexecuted cells: {missing}")
        elif any(o.output_type == "error" for c in code for o in c.get("outputs", [])):
            row.update(status="ERROR", error="Cell error in executed output")
        else:
            row["status"] = "EXECUTED"
        actual = cell_text(nb)
        # Saved output can contain timestamps, timings and display differences; a
        # difference is advisory, not a fabricated assertion or ignored failure.
        if baseline_has_output:
            row["output_comparison"] = "TEXT_IDENTICAL" if baseline == actual else "TEXT_DIFFERS"
            (out / "saved-output.diff").write_text("".join(difflib.unified_diff(
                baseline.splitlines(keepends=True), actual.splitlines(keepends=True),
                "saved", "replay")), encoding="utf-8")
        else:
            row["output_comparison"] = "NO_SAVED_OUTPUT"
    except Exception:
        row["error"] = traceback.format_exc()
    finally:
        if nb is not None:
            nbformat.write(nb, out / "executed.ipynb")
            (out / "cells.log").write_text(cell_text(nb), encoding="utf-8")
        row.update(finished_utc=now(), seconds=round(time.monotonic()-started, 2))
        write_json(out / "result.json", row)
        print(json.dumps(row, indent=2))
    return 0 if row["status"] == "EXECUTED" else 1


def collect(plan_file, artifacts, out):
    out.mkdir(parents=True, exist_ok=True)
    rows, logs = [], []
    expected = json.loads(plan_file.read_text(encoding="utf-8"))
    for entry in expected["notebooks"]:
        result_dir = artifacts / ("chapter-" + entry["id"])
        result = result_dir / "result.json"
        try:
            row = json.loads(result.read_text(encoding="utf-8"))
            if (row.get("notebook") != entry["notebook"] or row.get("sha256") != entry["sha256"]
                    or row.get("sha") != expected["sha"]):
                raise ValueError("Wrong notebook identity or commit in evidence")
            if row.get("status") == "EXECUTED" and not all(
                (result_dir / f).is_file() for f in ("executed.ipynb", "cells.log")
            ):
                raise ValueError("Executed notebook or cell log missing")
        except Exception as exc:
            row = dict(entry, status="MISSING_OR_INVALID", output_comparison="NOT_CHECKED", error=str(exc))
        rows.append(row)
        logs.append(f"===== {entry['notebook']} / {row['status']} =====")
        for name in ("setup.log", "runner.log", "cells.log"):
            file = result_dir / name
            if file.is_file():
                logs.append(f"--- {name} ---\n" + file.read_text(encoding="utf-8", errors="replace"))
        if row.get("error"):
            logs.append(row["error"])
    totals = {state: sum(r["status"] == state for r in rows) for state in
              ("EXECUTED", "ERROR", "INCOMPLETE", "MISSING_OR_INVALID")}
    summary = {"volume": expected["volume"], "sha": expected["sha"],
               "expected": len(rows), "totals": totals, "results": rows,
               "environment": "GitHub Actions hosted; not managed Colab",
               "scope": "Execution and notebook assertions; saved text comparison advisory only."}
    write_json(out / "summary.json", summary)
    fields = ["notebook", "status", "output_comparison", "seconds", "error", "started_utc", "finished_utc", "sha256"]
    with (out / "summary.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    text = (f"{expected['volume']} | {expected['sha']}\n"
            f"Expected: {len(rows)} | " + " | ".join(f"{k}: {v}" for k,v in totals.items()) + "\n"
            + "\n".join(f"{r['notebook']}: {r['status']} / {r.get('output_comparison')}" for r in rows)
            + "\nHosted GitHub Actions only; text differences require review.\n")
    (out / "summary.txt").write_text(text, encoding="utf-8")
    (out / "combined.log").write_text("\n".join(logs), encoding="utf-8")
    print(text)
    return 0 if totals["EXECUTED"] == len(rows) and rows else 1


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="mode", required=True)
    p = sub.add_parser("plan"); p.add_argument("volume", choices=VOLUMES); p.add_argument("out", type=Path)
    p = sub.add_parser("run"); p.add_argument("notebook", type=Path); p.add_argument("out", type=Path)
    p = sub.add_parser("collect"); p.add_argument("plan", type=Path); p.add_argument("artifacts", type=Path); p.add_argument("out", type=Path)
    args = parser.parse_args()
    if args.mode == "plan":
        plan(args.volume, args.out)
        return 0
    if args.mode == "run":
        return run(args.notebook, args.out)
    return collect(args.plan, args.artifacts, args.out)


if __name__ == "__main__":
    sys.exit(main())
