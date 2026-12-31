# Volume 8 toolkit: Agile Data Delivery

The files that the book names. Run the commands from this folder.

| Files | What they are |
| --- | --- |
| `worklog_v1.0_schema.sql`, `_seed.sql`, `_verify.sql` | The simulated SBT work log, version 1.0 (locked), seed 2026 |
| `worklog_v1.0_generate.py` | Rebuilds the seed file. You don't need it for the labs. |
| `df8_app_a_board.sql` | Appendix A: the row counts, and a board from the log |
| `df8_p1_ch01.sql` to `df8_p5_ch23.sql` | Every query of each chapter, in the book's order |
| `ch01_…` to `ch23_…` | One template for each chapter |

## Load the work log

You need PostgreSQL 14 or later and an empty practice database. The schema file drops and rebuilds the `worklog` schema, and touches nothing else.

```sh
createdb sbt_worklog
psql -X -d sbt_worklog -f worklog_v1.0_schema.sql
psql -X -d sbt_worklog -f worklog_v1.0_seed.sql
psql -X -d sbt_worklog -f worklog_v1.0_verify.sql
psql -X -d sbt_worklog -f df8_app_a_board.sql
```

The verify file should show 0 failures in all nine checks. If you'd rather not install anything, open a chapter's notebook from the folder above in Google Colab.

## Licence

- **Code** (the `.sql` and `.py` files): [MIT License](../../LICENSE), © 2026 Muhammad Salah-ud-Din.
- **Templates** (the `ch…` files): © 2026 Muhammad Salah-ud-Din, all rights reserved. You may copy them and fill them in for your own team's work.

Southern Bless Traders and its people are fictional, and the work log is simulated. Don't quote its figures as benchmarks.
