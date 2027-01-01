# Data Foundations: Run All (hosted evidence)

Select a workflow under Actions, choose the branch with the notebooks to test, and click **Run workflow**:

- [Volume 1 - Data & Information Analytics](https://github.com/Muhammads786/data-foundations-books/actions/workflows/df1-run-all.yml)
- [Volume 2 - Data Engineering](https://github.com/Muhammads786/data-foundations-books/actions/workflows/df2-run-all.yml)
- [Volume 3 - Data Analytics & BI](https://github.com/Muhammads786/data-foundations-books/actions/workflows/df3-run-all.yml)
- [Volume 4 - Data Science](https://github.com/Muhammads786/data-foundations-books/actions/workflows/df4-run-all.yml)
- [Volume 4A - Data Science: Foundations and Craft](https://github.com/Muhammads786/data-foundations-books/actions/workflows/df4a-run-all.yml)
- [Volume 4B - Data Science: Applied](https://github.com/Muhammads786/data-foundations-books/actions/workflows/df4b-run-all.yml)
- [Volume 8 - Agile Data Delivery](https://github.com/Muhammads786/data-foundations-books/actions/workflows/df8-run-all.yml)

Each manual workflow discovers all current chapter notebooks in its own volume, including future chapters, then runs one fresh Ubuntu 24.04 VM and clean Python kernel per notebook. At most four chapters run in parallel; a failed execution does not cancel other jobs. Python 3.12, Java 17 and the repository's pinned Python requirements match the existing CI. PostgreSQL server binaries and a SHA-256 checked JDBC driver are installed as in existing CI. The shared kit is from the exact checkout. The original automatic notebook checks remain unchanged.

At the end of each run, even if one or more jobs fail, open the run's **Artifacts** and download the volume's `*-consolidated-evidence` archive (14-day retention). It contains:

- `summary.txt`, `summary.csv` and `summary.json` with exact commit, expected notebook count, times, execution states and errors;
- `combined.log`, with all available setup, runner and cell outputs;
- `plan.json`, the expected chapter list plus source SHA-256s;
- per-chapter executed notebook, runtime/package metadata, setup log, cell log and saved-output text diff when available.

`EXECUTED` means a notebook completed all non-empty code cells without unhandled exceptions, including in-notebook assertions. `ERROR`, `INCOMPLETE` and `MISSING_OR_INVALID` fail the consolidated job and are not counted as passes. `TEXT_DIFFERS` highlights advisory differences from committed saved **text** output, including timing or formatting; it does not establish numerical parity. Inspect the diff, printed checks (including deliberately demonstrated failures or skipped checks) and outputs against the manuscript before signing off. `NO_SAVED_OUTPUT` is not an output-verification pass. No source notebooks are edited by the workflow.

This is hosted GitHub Actions evidence, not a managed Google Colab run or an external book rating. Repeat after a fix using the new commit. The scope is the notebooks presently in the selected repository branch only. If the initial planning job fails, inspect its job log; a cancelled run or infrastructure outage may prevent artifact upload.
