#!/usr/bin/env python3
"""Write README.md from each book folder's chapters.json (run after build_notebooks.py)."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "Muhammads786/data-foundations-books"
COLAB = f"https://colab.research.google.com/github/{REPO}/blob/main"
BADGE = "https://colab.research.google.com/assets/colab-badge.svg"

BOOKS = [
    (
        "data-information-analytics",
        "Volume 1: Data & Information Analytics",
        "The foundation volume: what data really is, its lifecycle, modelling, data quality, "
        "governance and analytics, with every lab solved in PostgreSQL SQL and PySpark. "
        "Code as printed in review edition v0.2.1.",
    ),
    (
        "data-engineering",
        "Volume 2: Data Engineering",
        "Pipelines you can trust: freshness and completeness, safe and repeatable loads, "
        "incremental pulls and change data, files, clocks and changing shapes, bounded "
        "repairs, orchestration, tests, monitoring, Spark performance, streams and a "
        "capstone delivery. Starts from the end state of Volume 1. Code as printed in "
        "review edition v0.9, with the v0.2 lab files.",
    ),
    (
        "data-analytics-bi",
        "Volume 3: Data Analytics & BI",
        "From numbers to decisions: KPIs and their definitions, trends and seasonality, "
        "comparisons, diagnostic bridges, anomaly triage, forecasting baselines, the BI "
        "semantic model on the `dw` star and self-service governance with row-level "
        "security. Starts from the end state of Volume 1. Code as printed in the "
        "Chapters 1–15 working checkpoint of 23 Dec 2026.",
    ),
    (
        "data-science",
        "Volume 4: Data Science",
        "Data science as four lenses (domain, data, statistics, code) on the same company: "
        "honest prediction, forecasting, anomalies, text, experiments and causal questions, "
        "and production. Starts from the end state of Volume 1. Code as printed in Chapters "
        "1–12 v0.9 and Chapters 13–24 draft r3. **This is the earlier single-book version. "
        "Volume 4 is now two books, 4A and 4B below; use those with the current editions.**",
    ),
    (
        "data-science-foundations",
        "Volume 4A: Data Science: Foundations and Craft",
        "The four fields that data science stands on, with almost no models: the business "
        "question and the cost of being wrong, meeting a new dataset, applied statistics, "
        "and code that others can rerun. Starts from the end state of Volume 1. Code as "
        "printed in review edition 3.3.",
    ),
    (
        "data-science-applied",
        "Volume 4B: Data Science: Applied",
        "Models a business can trust: point-in-time features, leakage, baselines, "
        "classification, tuning, regression, segments, forecasts, anomalies, text, "
        "experiments and causal questions, then scale, release and monitoring. Starts from "
        "the end state of Volume 4A. Code as printed in review edition 1.4. "
        "`answers.ipynb` holds the code of the worked answers.",
    ),
    (
        "agile-data-delivery",
        "Volume 8: Agile Data Delivery",
        "Running projects and daily operations with one data team: a project lane, a run "
        "lane, and the SQL to measure both. SQL only, on a small simulated work log, so it "
        "needs PostgreSQL and nothing else, and no other volume. The files that the book "
        "names (the work log, the chapter SQL and the templates) are in the same folder: its "
        "[README](agile-data-delivery/README.md) says how to load them. Code as printed in "
        "review editions v0.4 and v0.5.",
    ),
]


def table(folder):
    rows = json.loads((ROOT / folder / "chapters.json").read_text(encoding="utf-8"))
    out = ["| Chapter | Notebook | Colab |", "|---|---|---|"]
    for r in rows:
        nb = r["notebook"]
        n = "" if not nb.startswith("ch") else f"{int(nb[2:4])} · "
        out.append(
            f"| {n}{r['title']} | [{nb}]({folder}/{nb}) | "
            f"[![Open In Colab]({BADGE})]({COLAB}/{folder}/{nb}) |"
        )
    return len(rows), "\n".join(out)


def main():
    parts = []
    for folder, title, blurb in BOOKS:
        n, t = table(folder)
        parts.append(
            f"### {title}\n\n{blurb} {n} notebooks in [`{folder}/`]({folder}/).\n\n{t}\n"
        )
    books = "\n".join(parts)
    text = (ROOT / "tools" / "README.template.md").read_text(encoding="utf-8")
    (ROOT / "README.md").write_text(
        text.replace("{{BOOKS}}", books.rstrip() + "\n"), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
