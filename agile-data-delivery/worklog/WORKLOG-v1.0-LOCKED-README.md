# SBT work log v1.0 (LOCKED)

**Status: locked on 26 December 2026.** Simulated data, seed 2026. Volume 8 chapters use this version and no other. Any change needs a new version number and a fresh check of every figure in the book.

The `worklog` schema supports Data Foundations Series, Volume 8: Agile Data Delivery. Southern Bless Traders (SBT), its people and every figure are fictional. Use it to practise measurement: lateness, blockers, flow, and hours by lane. It doesn't prove that one way of working beats another.

## Files

| File | What it does |
| --- | --- |
| worklog_v1.0_schema.sql | Builds the empty tables |
| worklog_v1.0_seed.sql | Loads the data |
| worklog_v1.0_verify.sql | Runs nine checks and prints the counts |
| worklog_v1.0_generate.py | Rebuilds the seed file |

## Load it

Use a practice database on PostgreSQL 14 or later. The schema file drops and rebuilds the `worklog` schema, and touches nothing else.

```
createdb sbt_worklog
psql -X -d sbt_worklog -f worklog_v1.0_schema.sql
psql -X -d sbt_worklog -f worklog_v1.0_seed.sql
psql -X -d sbt_worklog -f worklog_v1.0_verify.sql
```

To rebuild the seed file, run `python3 worklog_v1.0_generate.py`. It needs Python 3.9 or later, the standard library, and the system time zone data. The result should have this SHA-256:

`73e73c5073a653d8ba21346997cb9a29fe7a31dcfbf04161af1e68dbc1fa55a8`

## What you should see

| Table | Rows |
| --- | ---: |
| Team members | 8 |
| Sprints | 24 |
| Tickets | 640 |
| Status events | 2,766 |
| Blockers | 187 |
| Time entries | 3,069 |
| Incidents | 36 |

Hours: project 5,085.50 (68.5%) and run 2,337.00 (31.5%), 7,422.50 in total. All nine checks should show 0 failures.

## Set the clock before you count

Times are stored with a time zone. SBT works on Sydney time, but a Google Colab session usually runs on UTC. Convert inside the query, so the answer is the same in either session:

```
WHERE opened_at >= TIMESTAMP '2025-01-01' AT TIME ZONE 'Australia/Sydney'
  AND opened_at <  TIMESTAMP '2025-04-01' AT TIME ZONE 'Australia/Sydney'
```

Without the conversion, a UTC session counts 21 upstream blockers for January to March instead of 18.

## What was planted and what came out of the simulation

- **Planted for teaching:** the people, sprint dates, goals, leave, and the four anchor events. So are the release blockers in Sprints 2, 3, 5, 7, 13, 17 and 22. Those seven releases finish late because the script makes them late. It isn't a discovery about sprints.
- **Tuned:** the average effort for each type of card was adjusted so the year would land near 70% project and 30% run. The 68.5% and 31.5% split is therefore a design choice, not a finding or a benchmark.
- **Simulated:** other start and finish dates, sprint completion, and individual time entries.

## Anchor events

| sbt_event_ref | When | What happens | Also in SBT's Volume 1 data? |
| --- | --- | --- | --- |
| checkout_release | Released Saturday 8 February, found Monday 10 February 2025 | A checkout update moves the discount to a new field, and the trading report loses it | **No. It exists only in this work log** |
| web_field_rename | 1 April 2025 | A field in the web events is renamed, and Sprint 7 cards stop | Yes |
| order_total_change | 1 July 2025 | The order total starts to include delivery | Yes |
| freezer_failure | 31 October 2025, 16:15 Sydney time | A freezer fails during month-end close | Yes |

## Reading the columns

- **Stores:** tickets name only real SBT stores: Adelaide, Brisbane City, Melbourne, Parramatta, Perth, and Online.
- **sprint_id** is the sprint a ticket was first committed to. It doesn't change when work carries over.
- **product_goal** holds one goal for each sprint. In Scrum Guide terms that is closer to a Sprint Goal. The column name stays, and Chapter 4 explains it.
- **Release tickets** mark the first usable slice of a goal. Other tickets for the same goal can finish later.
- **Sprints:** 24 two-week sprints run from 6 January to 7 December 2025. Run-lane work continues to the end of December.

## What changed from draft 1

Store names only. Draft 1 used Geelong, Fremantle and Hobart, which aren't SBT stores, on 56 tickets. The hours, dates, counts and blockers are identical. The verify file now also lists the store names, and the files refer to each other by their delivered names.
