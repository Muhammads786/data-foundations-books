# Data Foundations: code labs

[![notebooks](https://github.com/Muhammads786/data-foundations-books/actions/workflows/notebooks.yml/badge.svg)](https://github.com/Muhammads786/data-foundations-books/actions/workflows/notebooks.yml)

Runnable notebooks for the **Data Foundations** book series by Muhammad Salah-ud-Din, published by Alghani Innotech. The series builds the foundation people need for a data career: what data really is, how it moves through its lifecycle, and how to tell whether a number can be trusted. Every book uses the same fictional company, *Southern Bless Traders* (SBT), and the same lab: a PostgreSQL database and PySpark, filled from a seeded generator so your numbers match the book.

Each chapter of each book has one notebook. More volumes of the series join this repository as they are published. Open it in Google Colab with the badge, or run it locally.

**Run the cells of a notebook in order, top to bottom.** Later cells use variables and random numbers from earlier ones. Every output printed in the books came from running this code; timings vary by machine.

## Books

{{BOOKS}}
## How the notebooks work

- **Cell 1 (Lab setup) is not printed in the book.** It builds the lab for that chapter: it starts a private PostgreSQL database, generates the SCT dataset (version 1.1.0, seed 2026, small) and loads it, then quietly replays the code of the earlier chapters, so the database is in the state the chapter starts from. Volumes 2, 3 and 4 first replay all of Volume 1, and Volume 4B also replays Volume 4A. In Colab the cell also installs the pinned packages, Java 17 and PostgreSQL. It takes a few minutes, longer for late chapters.
- **Every other code cell is exactly the code printed in the book**, under the heading it is printed under. SQL cells start with `%%sql`, which runs them in PostgreSQL and prints the first 15 rows, as the book does.
- **Saved outputs match the book.** The notebooks are saved executed, and every output was compared with the book's verified lab run. Lines that report a timing vary by machine.
- **Network use.** This is the one difference from a fully offline notebook: the setup cell needs the internet to install packages (pip, and apt in Colab), to fetch this repository in Colab, and Spark downloads the PostgreSQL JDBC driver (42.7.4) from Maven Central. All data is generated inside the notebook; nothing else is downloaded.
- **Volume 2 (Data Engineering) runs its labs through the author's Part runners.** Its lab files are in `data-engineering/labs/part1` to `part4`, exactly as released with the book (check them with `sha256sum -c SHA256SUMS` inside each Part folder). Its setup cell also creates the restricted learner role and the `lab` and `session` objects the book uses, and replays the earlier Volume 2 chapters with their checks. The next cell is the chapter's cell from the book's Part notebook (`lab.run(N)`, which runs the lab file and the author's checks and prints `PASS`). Printed SQL listings run with `psql` as the learner role, like `lab.query`, and print every result. The book's own Part notebooks need the foundation archives listed in its Appendix A; these chapter notebooks do not.
- **Volume 3 (Data Analytics & BI) runs as its practice role.** Its setup cell also loads the book's add-on (`data-analytics-bi/addons/df3`, DF3-ADDON 1.0.1: the store monthly targets in `bi_ref`), creates the practice role `df3_lab` that the book's code runs as, and for Chapters 14, 15, 17 and 19 runs the owner setup files from `data-analytics-bi/labs/` (the book prints them as owner-only steps; the notebooks show them as notes). The chapter labs the book points to (`ch11.py` to `ch22.sql`, and `ch21-view-regression.sql`, an owner-only test that plants faults and rolls them back) are in that folder too. Chapter 15 switches to the restricted `df3_store_s002` login in a marked cell, where the book uses a fresh Python kernel.
- **Volumes 4A and 4B** show each figure that the book's code saves, in a marked cell that is not printed in the book. Chapter 19 of Volume 4B and its answers generate the large dataset (about 25 times the small one), so their setup takes longer and needs about 4 GB of free disk. Volume 4B's win-back test comes from `data-science-applied/addons/df4` (DF4-ADDON 1.0.0). The notebooks of these two volumes were saved from one run in book order, so their setup cells have no saved output.
- `kit/` holds the lab kit the books describe (generator, loader, raw schema, `sct_lab` helpers, data dictionary) and `kit/dflab`, the setup code. All SCT people, companies and data are fictional.
- `kit/notebooks/Lab_00_Setup.ipynb` is Lab 0, the setup notebook the books refer to. It builds one lab that you keep and work through from chapter to chapter: [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/kit/notebooks/Lab_00_Setup.ipynb)

## Running in Google Colab

Click a badge, then *Runtime → Run all* (or run the cells one by one from the top). Use a CPU runtime. If the setup cell says it restarted the runtime to load pinned packages, run the notebook again from the top.

## Running locally

You need Python 3.12, Java 17 and the PostgreSQL server programs (14 or later; `initdb` and `pg_ctl` on the `PATH` or under `/usr/lib/postgresql`). The notebooks start their own private database on 127.0.0.1; they never touch an existing one.

```sh
git clone https://github.com/Muhammads786/data-foundations-books.git
cd data-foundations-books
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
jupyter notebook
```

To check a whole book in one go, in one lab, and compare every result with the saved one:

```sh
python tools/run_notebooks.py --check --chain data-science-applied
```

The same command without `--chain` takes the path of one notebook, for example `data-science-applied/ch09.ipynb`.

## Tested versions

Python 3.12 · Java 17 · PostgreSQL 16 · PySpark 4.0.1 · pytest 9.2.0 · pandas 2.2.3 · NumPy 2.2.6 · PyArrow 19.0.1 · psycopg2-binary 2.9.10 · Matplotlib 3.10.1 · scikit-learn 1.10.0 · SciPy 1.18.1 · statsmodels 0.15.0 · joblib 1.6.0 · PostgreSQL JDBC 42.7.4. The exact pins are in [`requirements.txt`](requirements.txt). The GitHub Actions workflow runs every notebook in a clean environment on every push and pull request.

## Releases

When a book edition is final, the repository is tagged `{book-folder}-v{edition}` (for example `data-information-analytics-v1.0`) on the commit that matches the published book, and the book's copyright page names that tag. After a tag, notebooks change only with a new tag and a matching book revision.

## Licence

- **Code** (the code cells of the notebooks, `kit/`, `tools/`, Volume 2's lab files in `data-engineering/labs/`, and Volume 3's lab files and add-on in `data-analytics-bi/labs/` `data-analytics-bi/addons/`, and `data-science-applied/addons/`): [MIT License](LICENSE), © 2026 Muhammad Salah-ud-Din. You may use, copy, change and share it.
- **Book text** (the headings and text in the notebooks' Markdown cells, and the books themselves): © 2026 Muhammad Salah-ud-Din, all rights reserved.

Southern Bless Traders and all its people, stores and data are fictional.
