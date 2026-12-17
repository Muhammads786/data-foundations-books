# Data Foundations, Volume 2 · Part 4 labs v0.2

**Stream, recover and prove the release** · Chapters 19–22. Start with Appendix A of the book.

## Required inputs

Place these **four unchanged foundation ZIPs**, **all DF2 lab ZIPs up to and including Part 4**, and the matching **DF2-P4-LEARNER-v0.2.ipynb** in a folder. Use the external release SHA-256 list to verify every download before opening it. The notebook checks the input archives against pinned hashes before extraction.

- `DF-SERIES-KIT-v1.0.zip`: `b089a5cb9fbd2a3101769836fc9d01f52ef0e93c54bbedd5e85d5ddb1727a098`
- `DF1-B1-CH00-CH15-v0.1-AUTHOR-REVIEW.zip`: `7508dab10287ba9cf62e966f4cece0700d90269dab4386b30299dff141c5eda3`
- `DF1-B2-CH16-CH31-v0.1-AUTHOR-REVIEW.zip`: `c23890395c43bbd43a8a32054ef85e6108de23aed577ff077b930cd3716aae3f`
- `DF1-LABKIT-v1.3.zip`: `66ebe2edb6d8297f479530b5c1b6ab862503ddb95b3f816fe27f144998cfb263`

Earlier DF2 lab archives:

- `DF2-P1-LABS-v0.2.zip`: `afb55820f18adc577f3d673f83e3289b070b095c00c1b2efaa26845b71e855bf`
- `DF2-P2-LABS-v0.2.zip`: `b98fa72e05d6d117becce1b3e67f8a66a40af7c4dad80c3bc61a5bffae6718eb`
- `DF2-P3-LABS-v0.2.zip`: `f8d664458caa909f9cb694ee14b1755dee2e1a92f240711ee5cbd1cfe3b6e508`

This archive and its matching notebook are pinned in the external release SHA-256 list. A ZIP cannot include its own checksum. After extraction, verify the internal manifest from the archive root: `sha256sum -c SHA256SUMS`.

## Colab CPU

Upload the input ZIPs to the notebook's session storage; do not mount Drive. Run setup and then the chapters in order. Setup requires internet access for system packages, Python packages and the checksum-pinned PostgreSQL JDBC driver. It accepts Python 3.12 and 3.13, installs a Java 17 runtime and PostgreSQL, and prints the selected versions. Dependency versions are pinned in `requirements.txt`; PostgreSQL patch/major availability depends on the image and is reported rather than silently assumed.

## Local Linux (a separate route, no apt commands from the launcher)

Use a Python 3.12 or 3.13 virtual environment, PostgreSQL server and client binaries (including `initdb`, `pg_ctl`, `createdb` and `psql`), and a Java 17 or 21 JDK. The local author baseline uses PostgreSQL 16.2 and OpenJDK 21; Appendix A or the verification record distinguishes actual runs from supported setup. Use a non-root shell. Keep the workspace on a path without spaces; Spark's JDBC options require it.

```sh
python -m pip install -r requirements.txt
python -m pip check
python tests/run_learner.py ../DF2-P4-LEARNER-v0.2.ipynb \
  --inputs /path/to/inputs --pg-bin /path/to/postgresql/bin \
  --java-home /path/to/jdk --jdbc-jar /path/to/postgresql-42.7.4.jar \
  --inputs-verified
```

Fetch the JDBC driver from the Maven Central link in Appendix A or the notebook. Its SHA-256 is `188976721ead8e8627eb6d8389d500dccc0c9bebd885268a3047180274a6031e`. If `--inputs` is overridden, provide every ZIP in that directory. The local launcher executes the trusted matching notebook's Python cells in order and closes the database even on a failed check. The same setup can be used in a local Jupyter notebook by setting the four `DF2_LOCAL_*` environment values used in setup before starting Jupyter.

## Run, verify and reset

- `lab.run(ch)` runs the next chapter with its configured checks. It prints `PASS: Chapter NN lab completed` only after the chapter returns without error. Part I checks Chapters 1–2 together at Chapter 2, and Chapters 3–4 together at Chapter 4. Part II runs the 6–7 checks after Chapter 7 and the 9–12 checks after Chapter 12; Chapter 8 has its own comparison.
- `lab.check(ch)` reports whether a chapter completed in this session. It does not rerun SQL or Spark. `lab.query(sql)` uses the restricted learner role.
- The notebook ends with `PASS: Part 4 learner run completed.` Chapter 15's dropped-page control is expected to fail with `MISSING_KEY` and is checked separately. Part IV checks both rollback and whole-release parity.
- Use `finish_lab()` to stop only the disposable teaching database. Save the evidence first. If a lab fails or a second attempt is needed, a fresh setup creates a separate directory; replay prior cells in order. There is no in-place reset and no need to edit or delete shared files.

A release-licence grant is not included in this review archive. The series and foundation archive licences, where applicable, do not automatically establish the terms for newly authored Volume 2 lab code.
