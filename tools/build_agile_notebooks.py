#!/usr/bin/env python3
"""Build the Volume 8 notebooks from the toolkit's SQL files.

Each notebook holds one toolkit file, one query to a cell, in the file's order. The SQL is
copied unchanged; only psql's own \\echo and \\pset lines are left out, because the headings
and the %%sql magic do their work. Run it, then tools/run_notebooks.py to fill the outputs.
"""

import json
import re
from pathlib import Path

import nbformat
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

ROOT = Path(__file__).resolve().parents[1]
BOOK = ROOT / "agile-data-delivery"
REPO = "Muhammads786/data-foundations-books"
COLAB = f"https://colab.research.google.com/github/{REPO}/blob/main/agile-data-delivery"
BADGE = "https://colab.research.google.com/assets/colab-badge.svg"

TITLES = [
    "Your first Monday: why did the data team miss another release?",
    "Map the full data lifecycle from source to deletion",
    "Translate software Agile into data reality",
    "Separate the project lane from the run lane before you plan a single hour",
    "Choose what to build: Product Goal, roadmap, and cost of delay",
    "Turn an agreed business question into a testable data story",
    "Write a Definition of Done that protects production",
    "Size uncertain data work and forecast from past throughput",
    "Run lean Scrum events that data teams will not dread",
    "Plan a data sprint around dependencies, not wishful thinking",
    "Deliver a data migration or platform upgrade in working increments",
    "Place governance, security, and quality gates inside the sprint",
    "Review working data with stakeholders and reset expectations cleanly",
    "Design a Kanban board that makes invisible operational work visible",
    "Set WIP limits and classes of service when urgent asks collide",
    "Measure flow with the four Kanban metrics and forecast with SLEs",
    "Handle a live data incident from detection to post-incident review",
    "Turn recurring operational fires into permanent backlog fixes",
    "Retire a report, feed, or table safely without breaking downstream trust",
    "Calculate your project and run capacity split from real work logs",
    "Hold the capacity line when an executive says no to every trade-off",
    "Know when not to scale, and how to coordinate when you must",
    "Run SBT’s quarterly data delivery plan from intake to sign-off (Capstone)",
]

INTRO = """# Data Foundations, Volume 8: Agile Data Delivery
## {heading}

[![Open In Colab]({badge})]({colab}/{nb})

The SQL lab for this {unit}. Run the cells in order, top to bottom.

The first code cell is not in the book: it starts a private PostgreSQL database and loads the simulated SBT work log, version 1.0, seed 2026. In Colab it takes a minute or two. Every other SQL cell is one query from the toolkit file `{sql}`, unchanged. The book prints the most important ones, with their results. You can run the same file with `psql` on your own machine: Appendix A shows how.

The work log is simulated. It teaches the method of measuring, and its figures aren't benchmarks.

Text © 2026 Muhammad Salah-ud-Din, all rights reserved; code MIT License. Southern Bless Traders (SBT) and all its people, stores and data are fictional."""

SETUP = '''# Lab setup for this notebook (not printed in the book). Run it first.
# In Colab it installs PostgreSQL, then loads the SBT work log.
import os, subprocess, sys

REPO = "https://github.com/Muhammads786/data-foundations-books"
KIT = "../kit"
if not os.path.isdir(KIT):  # Colab: fetch the toolkit from the book's code repository
    KIT = "/content/data-foundations-books/kit"
    if not os.path.isdir(KIT):
        clone = ["git", "clone", "-q", "--depth", "1", REPO, os.path.dirname(KIT)]
        subprocess.run(clone, check=True)
sys.path.insert(0, os.path.abspath(KIT))
from dflab.df8 import setup_worklog

setup_worklog()'''


def queries(text):
    """(heading, sql) for every \\echo '== ...' block of a toolkit file."""
    parts = re.split(r"^\\echo '== (.*)'\n", text, flags=re.M)[1:]
    return [(h.replace("''", "'"), b.strip()) for h, b in zip(parts[::2], parts[1::2])]


def notebook(nb_name, heading, unit, sql_file, template):
    cells = [
        new_markdown_cell(
            INTRO.format(
                heading=heading, unit=unit, badge=BADGE, colab=COLAB, nb=nb_name, sql=sql_file.relative_to(BOOK)
            )
        ),
        new_markdown_cell("### Lab setup"),
        new_code_cell(SETUP, metadata={"tags": ["dflab-setup"]}),
    ]
    for head, sql in queries(sql_file.read_text(encoding="utf-8")):
        cells.append(new_markdown_cell(f"### {head}"))
        cells.append(new_code_cell("%%sql\n" + sql))
    if template:
        cells.append(
            new_markdown_cell(
                f"### The template: `templates/{template.name}`\n\nCopy it, and fill it in for your own team."
            )
        )
        cells.append(new_code_cell(f'print(open("templates/{template.name}", encoding="utf-8").read())'))
    cells.append(
        new_markdown_cell(
            "### Your turn\n\nWrite your own queries for the exercises here. "
            "The worked answers are in the free companion, *Answers to the Exercises*."
        )
    )
    cells.append(
        new_code_cell("%%sql\nSELECT lane, count(*) AS tickets\nFROM worklog.wl_tickets\nGROUP BY lane\nORDER BY lane;")
    )
    for i, c in enumerate(cells):
        c["id"] = f"cell-{i:02d}"
    nb = new_notebook(cells=cells)
    nb.metadata = {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python"},
    }
    nbformat.validate(nb)
    nbformat.write(nb, BOOK / nb_name)


def main():
    rows = []
    for n, title in enumerate(TITLES, 1):
        sql = next(BOOK.glob(f"sql/ch{n:02d}/df8_p?_ch{n:02d}.sql"))
        template = next(p for p in sorted(BOOK.glob(f"templates/ch{n:02d}_*")))
        name = f"ch{n:02d}.ipynb"
        notebook(name, f"Chapter {n}: {title}", "chapter", sql, template)
        rows.append({"notebook": name, "title": title})
    name = "appendix-a.ipynb"
    notebook(
        name, "Appendix A: PostgreSQL work-log and board setup", "appendix",
        BOOK / "sql" / "app-a" / "df8_app_a_board.sql", None,
    )
    rows.append({"notebook": name, "title": "Appendix A · PostgreSQL work-log and board setup"})
    (BOOK / "chapters.json").write_text(
        json.dumps(rows, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
