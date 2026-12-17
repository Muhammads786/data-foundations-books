#!/usr/bin/env python3
"""Build the Volume 2 (Data Engineering) chapter notebooks from the book's PDF.

    python tools/build_de_notebooks.py MANUSCRIPT.pdf LEARNER_NOTEBOOK_DIR

Volume 2 is written in a layout tool, so its printed code is read from the PDF: every
block set in the book's code font (LiberationMono 8.4 pt), in reading order, under the
nearest section heading. LEARNER_NOTEBOOK_DIR holds the author's four Part notebooks
(DF2-P{1..4}-LEARNER-v0.2.ipynb); their chapter cells (``lab.run(N)`` and friends) open
each chapter notebook, because the printed listings read the tables those cells build.

Printed SQL becomes a ``%%sql`` cell (run with psql as the learner role, like
``lab.query``). Diagrams, shell commands, an optional Airflow example and excerpts of
the lab's own Spark scripts become Markdown, marked as not run. Needs PyMuPDF
(``pip install pymupdf``) at build time only. After a build, execute the notebooks
(tools/run_notebooks.py) and commit them with their outputs; the notebooks are then the
source of truth for the book's code.
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_notebooks import (
    BADGE,
    COLAB,
    AUTHOR,
    YEAR,
    CREDIT,
    code,
    md,
    setup_cell,
)  # noqa: E402

BOOK = "data-engineering"
TITLE = "Data Foundations, Volume 2: Data Engineering"
PARTS = {1: range(1, 6), 2: range(6, 13), 3: range(13, 19), 4: range(19, 23)}
PART_NAMES = {1: "Part I", 2: "Part II", 3: "Part III", 4: "Part IV"}


def extract(pdf):
    """Chapter titles and printed code blocks, in reading order."""
    import pymupdf

    doc = pymupdf.open(pdf)
    titles, blocks = {}, []
    cur = chapter = h2 = h3 = None
    last = None
    for pno, page in enumerate(doc, 1):
        lines = []
        for b in page.get_text("dict")["blocks"]:
            for ln in b.get("lines", []):
                spans = [s for s in ln["spans"] if s["text"].strip()]
                if spans:
                    lines.append((round(ln["bbox"][1]), ln["bbox"][0], ln, spans))
        lines.sort(key=lambda t: (t[0], t[1]))
        title_parts = []
        for y, x, ln, spans in lines:
            font, size = spans[0]["font"], round(spans[0]["size"], 1)
            text = "".join(s["text"] for s in ln["spans"])
            if font == "Helvetica" and text.strip().isdigit():
                continue  # page number
            if size == 8.4 and all("Mono" in s["font"] for s in spans):
                if cur is None:
                    cur = dict(
                        chapter=chapter, heading=h3 or h2, x0=x, page=pno, lines=[]
                    )
                    blocks.append(cur)
                elif pno == cur["page"] and y - last > 8:
                    cur["lines"].append("")  # a blank line inside the listing
                cur["lines"].append(
                    " " * max(0, round((x - cur["x0"]) / 5.04)) + text.rstrip()
                )
                cur["page"], last = pno, ln["bbox"][3]
                continue
            cur = None
            if "Bold" in font and size >= 19:
                title_parts.append(text.strip())
                joined = " ".join(title_parts)
                m = re.match(r"^(\d+)\.\s+(.*)$", joined)
                if m:
                    chapter, h2, h3 = int(m[1]), None, None
                    titles[chapter] = m[2]
                elif joined.startswith(("Appendix", "Index")):
                    chapter = None
            elif font == "LiberationSans-Bold" and size == 16.0:
                h2, h3 = text.strip(), None
            elif font == "LiberationSans-Bold" and size == 13.0:
                h3 = text.strip()
    return titles, [b for b in blocks if b["chapter"]]


# Printed queries whose rows come from a later chapter's grouped checks in the Part
# notebook (the lab's design): say so beside the query, without changing it.
NOTES = {
    (6, "SELECT attempt_no"): (
        "The held attempt and the repaired publish described here are run by the "
        "grouped Chapter 6–7 checks in the Chapter 7 lab cell "
        "(`labs/part2/tests/06-07-sql-gates.sql`). At the end of the Chapter 6 lab this "
        "query shows no attempts yet, and the three receipts published at release 3."
    ),
    (11, "SELECT from_day"): (
        "The three backfill attempts (omit 5 November, complete, repeat) are run by the "
        "grouped Chapter 11–12 checks in the Chapter 12 lab cell "
        "(`labs/part2/tests/11-12-sql-gates.sql`), which prints their results. At the end "
        "of the Chapter 11 lab this query and the next show no attempts and no staged "
        "rows yet."
    ),
}


def kind(chapter, body):
    """How a printed block goes into the notebook: ('sql'|'python'|'skip'|reason)."""
    first = body.lstrip().split(None, 1)[0].upper()
    if first in {"SELECT", "CALL", "CREATE", "WITH"}:
        return "sql"
    if body.startswith("from decimal import"):
        return "python"
    if body.strip() == f"lab.run({chapter})":
        return "skip"  # the same call opens the notebook
    if "spark.readStream" in body:
        return "an excerpt of labs/ch19_file_stream.py, which `lab.run(19)` runs"
    if ".join(" in body and "left_anti" in body:
        return "an excerpt of the Part I Spark comparison, which `session.spark()` runs"
    if "airflow" in body:
        return "an optional Airflow example for reading; Airflow is not part of the lab"
    if body.startswith(("export ", "python ", "DF2_DEMO")):
        runs = "`lab.large_profile()`" if chapter == 17 else f"`lab.run({chapter})`"
        return f"terminal commands; {runs} runs the same steps in this notebook"
    if re.match(r"^\d+ orders \|", body):
        return "the expected result of the query above, as the book prints it"
    return "a diagram"


def learner_cells(nb_dir):
    """Per chapter: the author's Part-notebook cells (markdown note, code)."""
    out, finish = {}, {}
    for part in PARTS:
        nb = json.loads((Path(nb_dir) / f"DF2-P{part}-LEARNER-v0.2.ipynb").read_text())
        cells = nb["cells"][2:]  # after the intro and the setup cell
        note = None
        for c in cells:
            src = "".join(c["source"]).strip()
            if c["cell_type"] == "markdown":
                note = src
                continue
            if src == "finish_lab()":
                continue
            m = re.search(r"lab\.run\((\d+)\)", src)
            if m:
                out[int(m[1])] = (note, src)
            elif "large_profile" in src:
                out["17-large"] = (note, src)
            else:  # end-of-part checks and the final PASS
                finish.setdefault(part, []).append((note, src))
            note = None
    return out, finish


def note_md(note):
    """The author's note without its heading or the finish_lab() advice."""
    if not note:
        return ""
    lines = [ln for ln in note.splitlines() if not ln.startswith("#")]
    text = "\n".join(lines).strip()
    text = re.sub(r"\s*Run `finish_lab\(\)`[^.]*\.", "", text)
    return text


def build(chapter, title, printed, learner, finish, out):
    part = next(p for p, r in PARTS.items() if chapter in r)
    name = f"ch{chapter:02d}.ipynb"
    cells = [
        md(f"""# {TITLE}
## Chapter {chapter}: {title}

[![Open In Colab]({BADGE})]({COLAB}/{BOOK}/{name})

The code lab for this chapter. Run the cells in order, top to bottom: later cells use variables and random numbers from earlier ones.

The first code cell is not in the book: it builds the lab (PostgreSQL, PySpark and the seed-2026 dataset), rebuilds the Volume 1 end state, creates the restricted learner role and replays the earlier Volume 2 chapters with their checks, so the database is in the state this chapter starts from. It also creates `lab` and `session`, as the book's {PART_NAMES[part]} notebook does. In Colab it takes several minutes. The next cell is the chapter's cell from that {PART_NAMES[part]} notebook; every other code cell holds exactly the code printed in the book. Timings vary by machine.

Text © {YEAR} {AUTHOR}, all rights reserved; code MIT License. {CREDIT}"""),
        md("### Lab setup"),
        code(setup_cell(BOOK, chapter), ["dflab-setup"]),
    ]
    note, src = learner[chapter]
    text = note_md(note)
    cells.append(
        md(f"### Run the Chapter {chapter} lab" + (f"\n\n{text}" if text else ""))
    )
    cells.append(code(src))
    n_code = 0
    last = None
    for b in printed:
        body = "\n".join(b["lines"]).strip("\n")
        k = kind(chapter, body)
        if k == "skip":
            continue
        if b["heading"] != last:
            cells.append(md(f"### {b['heading']}"))
            last = b["heading"]
        note = next(
            (
                t
                for (c, start), t in NOTES.items()
                if c == chapter and body.startswith(start)
            ),
            None,
        )
        if note:
            cells.append(md(f"*Note on this notebook:* {note}"))
        if k == "sql":
            cells.append(code("%%sql\n" + body))
            n_code += 1
        elif k == "python":
            cells.append(code(body))
            n_code += 1
        else:
            lang = (
                "python"
                if ("spark" in body or "airflow" in body)
                else ("sh" if k.startswith("terminal") else "text")
            )
            cells.append(
                md(f"*Illustrative only, not run: {k}.*\n\n```{lang}\n{body}\n```")
            )
    if chapter == 17:
        note, src = learner["17-large"]
        cells.append(md(f"### Optional: the large Spark profile\n\n{note_md(note)}"))
        cells.append(code(src))
    if chapter == PARTS[part][-1]:
        for note, src in finish.get(part, []):
            heading = (note or "").splitlines()[0].lstrip("# ").strip() or "Finish"
            text = note_md(note)
            cells.append(md(f"### {heading}" + (f"\n\n{text}" if text else "")))
            cells.append(code(src))
    nb = {
        "cells": cells,
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {"name": "python"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    for j, c in enumerate(cells):
        c["id"] = f"{BOOK[:4]}-ch{chapter:02d}-{j:03d}"
    (out / name).write_text(
        json.dumps(nb, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return name, title, n_code


def main(pdf, nb_dir):
    out = Path(__file__).resolve().parents[1] / BOOK
    titles, blocks = extract(pdf)
    learner, finish = learner_cells(nb_dir)
    rows = []
    for ch in range(1, 23):
        rows.append(
            build(
                ch,
                titles[ch],
                [b for b in blocks if b["chapter"] == ch],
                learner,
                finish,
                out,
            )
        )
    for name, title, n in rows:
        print(f"{name}  {n:3d} printed code cells  {title}")
    (out / "chapters.json").write_text(
        json.dumps(
            [{"notebook": n, "title": t, "code_cells": c} for n, t, c in rows],
            indent=1,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main(*sys.argv[1:3])
