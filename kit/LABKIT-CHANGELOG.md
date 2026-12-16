# Lab kit changelog

## v1.2 (2026-12-05) — tools only; dataset unchanged (1.1.0, seed 2026)

- `tools/verify_chapters.py`: the sandbox replacement for `read_pg` (psycopg2 + pandas instead of JDBC) turned SQL NULL in numeric columns into NaN, which Spark keeps as a value, so `isNull()` missed those rows. It now converts NaN back to null after `createDataFrame`, matching what JDBC delivers. Reader-facing helpers (`lab/sct_lab.py`) are unchanged.
- Generator, schema, loader, helpers, docs and the Lab 0 notebook are byte-identical to v1.1. Regenerating with `--size small --seed 2026` reproduces the v1.1 CSV and JSON files exactly (checked 2026-12-05).

## v1.1 (2026-12-03)

- First kit uploaded to the project Drive (see register).

## v1.3 release candidate (verification tooling only)

- Portable configurable verification harness; original seed/data/generator, loader, schema, helper and Lab 0 notebook unchanged.
- Verifies using actual PostgreSQL JDBC; historical proxy figures that differ remain documented for manuscript review.
- For clean Colab, use the companion series kit notebook and exact package pins rather than assuming Lab 0 has been revalidated on the current managed runtime.
