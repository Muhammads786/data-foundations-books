#!/usr/bin/env python3
"""Build one chapter notebook per chapter from a book's Markdown manuscript.

    python tools/build_notebooks.py BOOK MANUSCRIPT_DIR

BOOK is a folder of this repo (see kit/dflab/__init__.py: BOOKS). Every top-level
```sql and ```python block of a chapter becomes one code cell, in book order, under the
nearest heading printed above it. SQL cells start with the %%sql magic. Blocks that the
book prints as illustrations only (not runnable) become Markdown, marked as such.

Run this only when a book revision changes its lab code; then execute the notebooks
(tools/run_notebooks.py) and commit them with their outputs. After that the notebooks are
the source of truth for the book's code.
"""

import json
import re
import sys
from pathlib import Path

REPO_URL = "github.com/Muhammads786/data-foundations-books"
COLAB = "https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main"
BADGE = "https://colab.research.google.com/assets/colab-badge.svg"
YEAR = 2026
AUTHOR = "Muhammad Salah-ud-Din"

BOOK_TITLES = {
    "data-information-analytics": "Data Foundations, Volume 1: Data & Information Analytics",
    "data-analytics-bi": "Data Foundations, Volume 3: Data Analytics & BI",
    "data-science": "Data Foundations, Volume 4: Data Science",
    "data-science-foundations": (
        "Data Foundations, Volume 4A: Data Science: Foundations and Craft"
    ),
    "data-science-applied": "Data Foundations, Volume 4B: Data Science: Applied",
}
CREDIT = (
    "Southern Bless Traders (SBT) and all its people, stores and data are fictional; "
    "the lab kit keeps the short technical name SCT."
)

# Books whose code saves its figures to files; the notebooks show them as well.
SHOW_FIGURES = {"data-science-foundations", "data-science-applied"}
FIGURE = re.compile(r"\.savefig\(\"(figures/[^\"]+\.png)\"")
ID_PREFIX = {"data-science-foundations": "ds4a", "data-science-applied": "ds4b"}

BLOCK = re.compile(r"^```(sql|python)[ \t]*\r?\n(.*?)^```[ \t]*$", re.M | re.S)
HEADING = re.compile(r"^(#{2,4}) +(.+?)\s*$", re.M)


def illustrative(chapter, idx, lang, code):
    """Printed examples that are not meant to run (same list as the book's lab harness)."""
    s = code.strip()
    if chapter.startswith("ch03-") and s.startswith(">>>"):
        return "a printed Python session, shown for reading"
    if chapter.startswith("ch14-") and "for customer_id in all_customer_ids" in s:
        return "an illustrative row-at-a-time example"
    if chapter.startswith("ch14-") and s.startswith("(orders"):
        return "an illustrative Spark translation, shown before `orders` exists"
    if lang == "sql" and s.startswith("row_number() OVER"):
        return "an inline window clause, not a statement"
    if s.startswith("function(...)"):
        return "pseudo-code"
    if chapter.startswith("ch11-diagnostic") and s.startswith(
        "from pyspark.sql import functions as F\n\ndecember = orders"
    ):
        return "a shortened example of the Spark code in the lab below; `orders` is not defined"
    if chapter.startswith("ch15-self-service") and "Practice database owner only" in s:
        return (
            "the practice database owner's step; the setup cell runs this same file "
            "(`labs/ch15-setup.sql`) as the owner before the chapter starts"
        )
    return None


def deferred(chapter, code):
    """Queries printed before the listing that builds what they read (run after it)."""
    s = code.strip()
    return chapter.startswith("ch13-forecast") and s.startswith(
        "SELECT month_start,\n       count(*) AS eligible_store_rows"
    )


def login_cell(chapter, lang, code):
    """Volume 3 Chapter 15: the book runs this block in a fresh kernel as the S002 reader."""
    if chapter.startswith("ch15-self-service") and "restricted S002 reader" in code:
        return "df3_store_s002"
    return None


def clean_headings(text):
    """Drop Pandoc attributes from headings and print them without em dashes."""

    def fix(h):
        title = re.sub(r"\s*\{[.#][^}]*\}$", "", h[2])
        return f"{h[1]} {title.replace(' — ', ': ')}"

    parts = re.split(r"(^```.*?^```[ \t]*$)", text, flags=re.M | re.S)
    return "".join(
        p if p.startswith("```") else re.sub(r"^(#{1,4}) +(.+?)[ \t]*$", fix, p, flags=re.M)
        for p in parts
    )


def figure_cell(path):
    return f"""# Not printed in the book: show the figure that the cell above saved.
from IPython.display import Image

Image("{path}", width=720)"""


def md(text):
    return {"cell_type": "markdown", "metadata": {}, "source": text.strip("\n")}


def code(text, tags=None):
    meta = {"tags": tags} if tags else {}
    return {
        "cell_type": "code",
        "metadata": meta,
        "execution_count": None,
        "outputs": [],
        "source": text.rstrip("\n"),
    }


def setup_cell(book, chapter):
    return f"""# Lab setup for this notebook (not printed in the book). Run it first.
# In Colab it installs the pinned packages, Java and PostgreSQL, then builds the lab.
import os, subprocess, sys

REPO = "https://{REPO_URL}"
KIT = "../kit"
if not os.path.isdir(KIT):  # Colab: fetch the lab kit from the book's code repository
    KIT = "/content/data-foundations-books/kit"
    if not os.path.isdir(KIT):
        clone = ["git", "clone", "-q", "--depth", "1", REPO, os.path.dirname(KIT)]
        subprocess.run(clone, check=True)
sys.path.insert(0, os.path.abspath(KIT))
from dflab import setup_lab

setup_lab("{book}", {chapter})"""


def build(book, src: Path, out: Path):
    answers = src.name.startswith("appx-answers")
    number = None if answers else int(re.match(r"^ch(\d+)", src.name)[1])
    text = clean_headings(src.read_text(encoding="utf-8"))
    title_line = text.splitlines()[0].lstrip("# ").strip()
    title = re.sub(r"^Chapter\s+\d+\s*[—:-]\s*", "", title_line)
    stem = "answers" if answers else f"ch{number:02d}"
    nb_name = f"{stem}.ipynb"
    url = f"{COLAB}/{book}/{nb_name}"
    if answers:
        heading = title
        intro = (
            "The code of the worked answers, for after you have tried the exercises "
            "yourself. Run the cells in order, top to bottom: later cells use variables "
            "from earlier ones."
        )
        starts = "all the chapters, so the database is in the state the book ends with"
    else:
        heading = f"Chapter {number}: {title}"
        intro = (
            "The code lab for this chapter. Run the cells in order, top to bottom: later "
            "cells use variables and random numbers from earlier ones."
        )
        starts = (
            "the earlier chapters, so the database is in the state this chapter starts from"
        )
    cells = [
        md(f"""# {BOOK_TITLES[book]}
## {heading}

[![Open In Colab]({BADGE})]({url})

{intro}

The first code cell is not in the book: it builds the lab (PostgreSQL, PySpark and the seed-2026 dataset) and replays {starts}. In Colab it takes a few minutes. Every other cell holds exactly the code printed in the book, and the outputs saved here are the ones the book reports. Timings vary by machine.

Text © {YEAR} {AUTHOR}, all rights reserved; code MIT License. {CREDIT}"""),
        md("### Lab setup"),
        code(setup_cell(book, '"answers"' if answers else number), ["dflab-setup"]),
    ]
    headings = [(h.start(), h[2]) for h in HEADING.finditer(text)]
    last_heading = None
    blocks = 0
    found = list(BLOCK.finditer(text))
    later = [b for b in found if deferred(src.name, b[2])]
    order = [b for b in found if b not in later] + later
    for i, b in enumerate(order):
        lang, body = b.groups()
        if b in later:
            cells.append(
                md(
                    "*Printed earlier in the chapter (before the listing that builds "
                    "the view it reads); it runs here, after that listing.*"
                )
            )
        above = [h for pos, h in headings if pos < b.start()]
        heading = above[-1] if above else title
        if heading != last_heading:
            cells.append(md(f"### {heading}"))
            last_heading = heading
        reason = illustrative(src.name, i, lang, body)
        if reason:
            cells.append(
                md(
                    f"*Illustrative only, not run: {reason}.*\n\n```{lang}\n{body.rstrip()}\n```"
                )
            )
            continue
        reader = login_cell(src.name, lang, body)
        if reader:
            cells.append(
                md(
                    f"*Not printed in the book:* the book runs the next cell in a fresh "
                    f"Python kernel logged in as `{reader}`. This cell switches the "
                    f"notebook's login to that role instead."
                )
            )
            cells.append(
                code(
                    f'from dflab.df3 import login\n\nlogin("{reader}")', ["dflab-setup"]
                )
            )
        cells.append(code(("%%sql\n" + body) if lang == "sql" else body))
        blocks += 1
        if book in SHOW_FIGURES:
            for path in FIGURE.findall(body):
                cells.append(code(figure_cell(path), ["dflab-setup"]))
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
    for j, c in enumerate(nb["cells"]):
        c["id"] = f"{ID_PREFIX.get(book, book[:4])}-{stem}-{j:03d}"
    (out / nb_name).write_text(
        json.dumps(nb, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return nb_name, title, blocks


def main(book, manuscript):
    out = Path(__file__).resolve().parents[1] / book
    out.mkdir(exist_ok=True)
    rows = []
    for src in sorted(Path(manuscript).glob("ch[0-9][0-9]-*.md")):
        if not BLOCK.search(src.read_text(encoding="utf-8")):
            continue  # front matter and chapters without lab code
        rows.append(build(book, src, out))
    for src in sorted(Path(manuscript).glob("appx-answers-*.md")):
        rows.append(build(book, src, out))
    for name, title, n in rows:
        print(f"{name}  {n:3d} code cells  {title}")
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
