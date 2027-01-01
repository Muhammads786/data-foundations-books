# Volume 8: Agile Data Delivery toolkit

Toolkit v1.0 for *Agile Data Delivery: Running Projects and Daily Operations with One Data Team*, Data Foundations Series, Volume 8, by Muhammad Salah-ud-Din, published by Alghani Innotech. It matches review editions v0.4 and v0.5 of the book.

The labs use the simulated work log of Southern Bless Traders (SBT). SBT, its people, its stores and all of its data are fictional. Use the figures to practise. Don't quote them as benchmarks.

- [worklog/](worklog/): the locked SBT work log, version 1.0, with its schema, seed data, checks and generator.
- [sql/](sql/): every query for each chapter, in the book's order. These files hold the queries printed in the book and the other queries that the labs and exercises use.
- [templates/](templates/): one template for each chapter, ready to copy and fill in.
- `ch01.ipynb` to `ch23.ipynb`, and `appendix-a.ipynb`: the same queries as notebooks, with their results.

**The quickest way to start** is a notebook in Google Colab, where there's nothing to install on your own machine. The [series page](../README.md#volume-8-agile-data-delivery) has a button for each chapter. Run the setup cell first. It installs PostgreSQL in your session and loads the work log.

To use your own machine, follow the steps below.

The book text and the answers companion, *Answers to the Exercises*, are not included. All rights are reserved for both.

## Requirements

Use PostgreSQL 14 or later, with the psql command line tool. The scripts have been tested on 14, 16 and 17. Loading the supplied seed data needs nothing else. Rebuilding the seed data, which is optional, needs Python 3.9 or later.

Run every command below from this folder, in a shell such as bash.

## 1. Build the work log

Use an empty practice database. The schema file drops and rebuilds the worklog schema.

```sh
createdb sbt_worklog
psql -X -v ON_ERROR_STOP=1 -d sbt_worklog -f worklog/worklog_v1.0_schema.sql
psql -X -v ON_ERROR_STOP=1 -d sbt_worklog -f worklog/worklog_v1.0_seed.sql
psql -X -v ON_ERROR_STOP=1 -d sbt_worklog -f worklog/worklog_v1.0_verify.sql
```

Every value in the failures column must be 0. You should see 640 tickets and 3,069 time entries. If you load the seed data twice, you'll get a duplicate key error. To start again, run the schema file and then the seed file once.

To rebuild the seed data, run `python3 worklog/worklog_v1.0_generate.py`. It overwrites `worklog/worklog_v1.0_seed.sql` with the same simulated data.

## 2. Run the chapter SQL in order

```sh
psql -X -q -d sbt_worklog -f sql/app-a/df8_app_a_board.sql
psql -X -q -d sbt_worklog -f sql/ch01/df8_p1_ch01.sql
psql -X -q -d sbt_worklog -f sql/ch02/df8_p1_ch02.sql
```

To run every chapter from 1 to 23:

```sh
for f in sql/ch??/*.sql; do
  psql -X -q -d sbt_worklog -f "$f" || break
done
```

The chapter and appendix files only read data, so you can run any of them on its own or again. They stop at the first error. Each result starts with a line that names its query, such as `== Q1`. To save the results, add `> output.txt` to the end of a command.

## Time zones: UTC and Australia/Sydney

SBT works on Sydney time, and Sydney changes its clocks for daylight saving. A Google Colab session usually runs on UTC. The queries convert timestamps to Australia/Sydney themselves, so a UTC session and an Australia/Sydney session give the same results. If you write your own queries, convert timestamps in the same way.

For example, in bash:

```sh
PGTZ=UTC psql -X -q -d sbt_worklog -f sql/ch01/df8_p1_ch01.sql > utc.txt
PGTZ=Australia/Sydney psql -X -q -d sbt_worklog -f sql/ch01/df8_p1_ch01.sql > sydney.txt
diff utc.txt sydney.txt
```

Or, inside psql: `SET TimeZone = 'Australia/Sydney';` or `SET TimeZone = 'UTC';`

## Files by chapter

| Chapter | SQL | Template |
| --- | --- | --- |
| 1. Your first Monday: why did the data team miss another release? | [sql/ch01/df8_p1_ch01.sql](sql/ch01/df8_p1_ch01.sql) | [ch01_intake_checklist.md](templates/ch01_intake_checklist.md) |
| 2. Map the full data lifecycle from source to deletion | [sql/ch02/df8_p1_ch02.sql](sql/ch02/df8_p1_ch02.sql) | [ch02_lifecycle_map.csv](templates/ch02_lifecycle_map.csv) |
| 3. Translate software Agile into data reality | [sql/ch03/df8_p1_ch03.sql](sql/ch03/df8_p1_ch03.sql) | [ch03_sdlc_data_map.md](templates/ch03_sdlc_data_map.md) |
| 4. Separate the project lane from the run lane before you plan a single hour | [sql/ch04/df8_p1_ch04.sql](sql/ch04/df8_p1_ch04.sql) | [ch04_two_lane_charter.md](templates/ch04_two_lane_charter.md) |
| 5. Choose what to build: Product Goal, roadmap, and cost of delay | [sql/ch05/df8_p2_ch05.sql](sql/ch05/df8_p2_ch05.sql) | [ch05_priority_and_roadmap_sheet.md](templates/ch05_priority_and_roadmap_sheet.md) |
| 6. Turn an agreed business question into a testable data story | [sql/ch06/df8_p2_ch06.sql](sql/ch06/df8_p2_ch06.sql) | [ch06_data_story_card.md](templates/ch06_data_story_card.md) |
| 7. Write a Definition of Done that protects production | [sql/ch07/df8_p2_ch07.sql](sql/ch07/df8_p2_ch07.sql) | [ch07_definition_of_done.md](templates/ch07_definition_of_done.md) |
| 8. Size uncertain data work and forecast from past throughput | [sql/ch08/df8_p2_ch08.sql](sql/ch08/df8_p2_ch08.sql) | [ch08_sizing_and_forecast_sheet.md](templates/ch08_sizing_and_forecast_sheet.md) |
| 9. Run lean Scrum events that data teams will not dread | [sql/ch09/df8_p2_ch09.sql](sql/ch09/df8_p2_ch09.sql) | [ch09_sprint_events_sheet.md](templates/ch09_sprint_events_sheet.md) |
| 10. Plan a data sprint around dependencies, not wishful thinking | [sql/ch10/df8_p3_ch10.sql](sql/ch10/df8_p3_ch10.sql) | [ch10_dependency_and_slice_plan.md](templates/ch10_dependency_and_slice_plan.md) |
| 11. Deliver a data migration or platform upgrade in working increments | [sql/ch11/df8_p3_ch11.sql](sql/ch11/df8_p3_ch11.sql) | [ch11_wave_plan_and_gate.md](templates/ch11_wave_plan_and_gate.md) |
| 12. Place governance, security, and quality gates inside the sprint | [sql/ch12/df8_p3_ch12.sql](sql/ch12/df8_p3_ch12.sql) | [ch12_release_gate_plan.md](templates/ch12_release_gate_plan.md) |
| 13. Review working data with stakeholders and reset expectations cleanly | [sql/ch13/df8_p3_ch13.sql](sql/ch13/df8_p3_ch13.sql) | [ch13_sprint_review_and_reset_sheet.md](templates/ch13_sprint_review_and_reset_sheet.md) |
| 14. Design a Kanban board that makes invisible operational work visible | [sql/ch14/df8_p4_ch14.sql](sql/ch14/df8_p4_ch14.sql) | [ch14_run_lane_board_design.md](templates/ch14_run_lane_board_design.md) |
| 15. Set WIP limits and classes of service when urgent asks collide | [sql/ch15/df8_p4_ch15.sql](sql/ch15/df8_p4_ch15.sql) | [ch15_classes_and_limits_card.md](templates/ch15_classes_and_limits_card.md) |
| 16. Measure flow with the four Kanban metrics and forecast with SLEs | [sql/ch16/df8_p4_ch16.sql](sql/ch16/df8_p4_ch16.sql) | [ch16_flow_and_sle_sheet.md](templates/ch16_flow_and_sle_sheet.md) |
| 17. Handle a live data incident from detection to post-incident review | [sql/ch17/df8_p4_ch17.sql](sql/ch17/df8_p4_ch17.sql) | [ch17_incident_one_pager.md](templates/ch17_incident_one_pager.md) |
| 18. Turn recurring operational fires into permanent backlog fixes | [sql/ch18/df8_p4_ch18.sql](sql/ch18/df8_p4_ch18.sql) | [ch18_repeat_fire_card.md](templates/ch18_repeat_fire_card.md) |
| 19. Retire a report, feed, or table safely without breaking downstream trust | [sql/ch19/df8_p4_ch19.sql](sql/ch19/df8_p4_ch19.sql) | [ch19_retirement_checklist.md](templates/ch19_retirement_checklist.md) |
| 20. Calculate your project and run capacity split from real work logs | [sql/ch20/df8_p5_ch20.sql](sql/ch20/df8_p5_ch20.sql) | [ch20_capacity_and_shield_sheet.md](templates/ch20_capacity_and_shield_sheet.md) |
| 21. Hold the capacity line when an executive says no to every trade-off | [sql/ch21/df8_p5_ch21.sql](sql/ch21/df8_p5_ch21.sql) | [ch21_trade_off_memo.md](templates/ch21_trade_off_memo.md) |
| 22. Know when not to scale, and how to coordinate when you must | [sql/ch22/df8_p5_ch22.sql](sql/ch22/df8_p5_ch22.sql) | [ch22_squad_contract.md](templates/ch22_squad_contract.md) |
| 23. Run SBT’s quarterly data delivery plan from intake to sign-off (Capstone) | [sql/ch23/df8_p5_ch23.sql](sql/ch23/df8_p5_ch23.sql) | [ch23_quarter_plan_and_sign_off.md](templates/ch23_quarter_plan_and_sign_off.md) |
| Appendix A | [sql/app-a/df8_app_a_board.sql](sql/app-a/df8_app_a_board.sql) | |

## Check the files

The list covers this file, the licence, the work log, the SQL and the templates. It doesn't cover the notebooks.

```sh
sha256sum -c SHA256SUMS
```

On macOS, use `shasum -a 256 -c SHA256SUMS`.

## Licence

- **Code** (the work log, the .sql files, the .py file and the code cells of the notebooks): [MIT License](LICENSE), © 2026 Muhammad Salah-ud-Din.
- **Templates** (the .md and .csv files in templates/): © 2026 Muhammad Salah-ud-Din, all rights reserved. You may copy them and fill them in for your own team's work.
- The book text, tables and figures, and the answers companion: © 2026 Muhammad Salah-ud-Din, all rights reserved.
