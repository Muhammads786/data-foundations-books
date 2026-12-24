# Data Foundations: code labs

[![notebooks](https://github.com/Muhammads786/data-foundations-books/actions/workflows/notebooks.yml/badge.svg)](https://github.com/Muhammads786/data-foundations-books/actions/workflows/notebooks.yml)

Runnable notebooks for the **Data Foundations** book series by Muhammad Salah-ud-Din, published by Alghani Innotech. The series builds the foundation people need for a data career: what data really is, how it moves through its lifecycle, and how to tell whether a number can be trusted. Every book uses the same fictional company, *Southern Bless Traders* (SBT), and the same lab: a PostgreSQL database and PySpark, filled from a seeded generator so your numbers match the book.

Each chapter of each book has one notebook. More volumes of the series join this repository as they are published. Open it in Google Colab with the badge, or run it locally.

**Run the cells of a notebook in order, top to bottom.** Later cells use variables and random numbers from earlier ones. Every output printed in the books came from running this code; timings vary by machine.

## Books

### Volume 1: Data & Information Analytics

The foundation volume: what data really is, its lifecycle, modelling, data quality, governance and analytics, with every lab solved in PostgreSQL SQL and PySpark. Code as printed in review edition v0.2.1. 31 notebooks in [`data-information-analytics/`](data-information-analytics/).

| Chapter | Notebook | Colab |
|---|---|---|
| 1 · Why Foundations Matter | [ch01.ipynb](data-information-analytics/ch01.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch01.ipynb) |
| 2 · Data, Information, and Knowledge | [ch02.ipynb](data-information-analytics/ch02.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch02.ipynb) |
| 3 · Forms and Types of Data | [ch03.ipynb](data-information-analytics/ch03.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch03.ipynb) |
| 4 · Entities, Records, and Keys | [ch04.ipynb](data-information-analytics/ch04.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch04.ipynb) |
| 5 · Metadata: Data About Data | [ch05.ipynb](data-information-analytics/ch05.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch05.ipynb) |
| 6 · Time in Data | [ch06.ipynb](data-information-analytics/ch06.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch06.ipynb) |
| 7 · Where Data Comes From | [ch07.ipynb](data-information-analytics/ch07.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch07.ipynb) |
| 8 · Capture and Ingestion | [ch08.ipynb](data-information-analytics/ch08.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch08.ipynb) |
| 9 · Storage | [ch09.ipynb](data-information-analytics/ch09.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch09.ipynb) |
| 10 · Processing and Transformation | [ch10.ipynb](data-information-analytics/ch10.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch10.ipynb) |
| 11 · Serving and Consumption | [ch11.ipynb](data-information-analytics/ch11.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch11.ipynb) |
| 12 · Retention, Archival, and Deletion | [ch12.ipynb](data-information-analytics/ch12.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch12.ipynb) |
| 13 · The Relational Model and Normalisation | [ch13.ipynb](data-information-analytics/ch13.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch13.ipynb) |
| 14 · SQL Thinking: Working in Sets | [ch14.ipynb](data-information-analytics/ch14.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch14.ipynb) |
| 15 · Advanced Querying: CTEs and Window Functions | [ch15.ipynb](data-information-analytics/ch15.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch15.ipynb) |
| 16 · Dimensional Modelling | [ch16.ipynb](data-information-analytics/ch16.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch16.ipynb) |
| 17 · History and Change | [ch17.ipynb](data-information-analytics/ch17.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch17.ipynb) |
| 18 · Data Quality Dimensions | [ch18.ipynb](data-information-analytics/ch18.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch18.ipynb) |
| 19 · Profiling | [ch19.ipynb](data-information-analytics/ch19.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch19.ipynb) |
| 20 · Common Data Problems and Fixes | [ch20.ipynb](data-information-analytics/ch20.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch20.ipynb) |
| 21 · Data Quality Rules and Monitoring | [ch21.ipynb](data-information-analytics/ch21.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch21.ipynb) |
| 22 · Governance Basics | [ch22.ipynb](data-information-analytics/ch22.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch22.ipynb) |
| 23 · The Analytics Spectrum | [ch23.ipynb](data-information-analytics/ch23.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch23.ipynb) |
| 24 · Metrics and KPIs | [ch24.ipynb](data-information-analytics/ch24.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch24.ipynb) |
| 25 · Descriptive Statistics for Data People | [ch25.ipynb](data-information-analytics/ch25.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch25.ipynb) |
| 26 · Aggregation Traps | [ch26.ipynb](data-information-analytics/ch26.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch26.ipynb) |
| 27 · Core Analysis Patterns | [ch27.ipynb](data-information-analytics/ch27.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch27.ipynb) |
| 28 · Visualisation and Storytelling | [ch28.ipynb](data-information-analytics/ch28.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch28.ipynb) |
| 29 · The Analytics Workflow | [ch29.ipynb](data-information-analytics/ch29.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch29.ipynb) |
| 30 · Capstone Project | [ch30.ipynb](data-information-analytics/ch30.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch30.ipynb) |
| 31 · Choosing Your Path | [ch31.ipynb](data-information-analytics/ch31.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-information-analytics/ch31.ipynb) |

### Volume 2: Data Engineering

Pipelines you can trust: freshness and completeness, safe and repeatable loads, incremental pulls and change data, files, clocks and changing shapes, bounded repairs, orchestration, tests, monitoring, Spark performance, streams and a capstone delivery. Starts from the end state of Volume 1. Code as printed in review edition v0.9, with the v0.2 lab files. 22 notebooks in [`data-engineering/`](data-engineering/).

| Chapter | Notebook | Colab |
|---|---|---|
| 1 · Your first shift: can we trust yesterday’s orders? | [ch01.ipynb](data-engineering/ch01.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-engineering/ch01.ipynb) |
| 2 · Build the whole pipeline in one sitting | [ch02.ipynb](data-engineering/ch02.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-engineering/ch02.ipynb) |
| 3 · Account for everything you pulled | [ch03.ipynb](data-engineering/ch03.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-engineering/ch03.ipynb) |
| 4 · Make a write safe to repeat | [ch04.ipynb](data-engineering/ch04.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-engineering/ch04.ipynb) |
| 5 · Decide which copy of an order counts | [ch05.ipynb](data-engineering/ch05.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-engineering/ch05.ipynb) |
| 6 · Pick up where yesterday’s pull stopped | [ch06.ipynb](data-engineering/ch06.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-engineering/ch06.ipynb) |
| 7 · Replay inserts, updates, and deletes | [ch07.ipynb](data-engineering/ch07.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-engineering/ch07.ipynb) |
| 8 · Keep the original when you load a file | [ch08.ipynb](data-engineering/ch08.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-engineering/ch08.ipynb) |
| 9 · Put mixed clocks on one timeline | [ch09.ipynb](data-engineering/ch09.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-engineering/ch09.ipynb) |
| 10 · Keep loading when the input changes shape | [ch10.ipynb](data-engineering/ch10.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-engineering/ch10.ipynb) |
| 11 · Repair a date range without touching the rest | [ch11.ipynb](data-engineering/ch11.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-engineering/ch11.ipynb) |
| 12 · Hand a trustworthy order feed to the warehouse | [ch12.ipynb](data-engineering/ch12.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-engineering/ch12.ipynb) |
| 13 · Check what the source promised | [ch13.ipynb](data-engineering/ch13.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-engineering/ch13.ipynb) |
| 14 · Run the steps in the right order | [ch14.ipynb](data-engineering/ch14.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-engineering/ch14.ipynb) |
| 15 · Catch bad data that looks right | [ch15.ipynb](data-engineering/ch15.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-engineering/ch15.ipynb) |
| 16 · Know what failed before the business calls | [ch16.ipynb](data-engineering/ch16.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-engineering/ch16.ipynb) |
| 17 · Find what slows a large batch | [ch17.ipynb](data-engineering/ch17.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-engineering/ch17.ipynb) |
| 18 · Lay out files for the queries people run | [ch18.ipynb](data-engineering/ch18.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-engineering/ch18.ipynb) |
| 19 · Replay a stream using files | [ch19.ipynb](data-engineering/ch19.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-engineering/ch19.ipynb) |
| 20 · Alert on a freezer problem without crying wolf | [ch20.ipynb](data-engineering/ch20.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-engineering/ch20.ipynb) |
| 21 · Restore a failed delivery and keep the evidence | [ch21.ipynb](data-engineering/ch21.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-engineering/ch21.ipynb) |
| 22 · Deliver SCT orders complete and on time | [ch22.ipynb](data-engineering/ch22.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-engineering/ch22.ipynb) |

### Volume 3: Data Analytics & BI

From numbers to decisions: KPIs and their definitions, trends and seasonality, comparisons, diagnostic bridges, anomaly triage, forecasting baselines, the BI semantic model on the `dw` star and self-service governance with row-level security. Starts from the end state of Volume 1. Code as printed in the Chapters 1–15 working checkpoint of 23 Dec 2026. 15 notebooks in [`data-analytics-bi/`](data-analytics-bi/).

| Chapter | Notebook | Colab |
|---|---|---|
| 1 · The Analyst's Job: From Vague Request to Question Card | [ch01.ipynb](data-analytics-bi/ch01.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-analytics-bi/ch01.ipynb) |
| 2 · Metrics in Practice: Trees, Guardrails, and the July 2025 Break | [ch02.ipynb](data-analytics-bi/ch02.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-analytics-bi/ch02.ipynb) |
| 3 · Gross vs Net Revenue: Returns, Cancellations, and Timing | [ch03.ipynb](data-analytics-bi/ch03.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-analytics-bi/ch03.ipynb) |
| 4 · Budgets, Targets, and Variance Analysis | [ch04.ipynb](data-analytics-bi/ch04.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-analytics-bi/ch04.ipynb) |
| 5 · Time Intelligence: Australian Financial Years, Holidays, and Clocks | [ch05.ipynb](data-analytics-bi/ch05.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-analytics-bi/ch05.ipynb) |
| 6 · Ranking, Top-N, and Pareto Concentration | [ch06.ipynb](data-analytics-bi/ch06.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-analytics-bi/ch06.ipynb) |
| 7 · Cohorts, Retention, and Lifecycle Analysis | [ch07.ipynb](data-analytics-bi/ch07.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-analytics-bi/ch07.ipynb) |
| 8 · Funnels and Session Journeys from `web_events` | [ch08.ipynb](data-analytics-bi/ch08.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-analytics-bi/ch08.ipynb) |
| 9 · Basket Analysis and Product Affinity | [ch09.ipynb](data-analytics-bi/ch09.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-analytics-bi/ch09.ipynb) |
| 10 · Segmentation and Cross-Channel Comparison | [ch10.ipynb](data-analytics-bi/ch10.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-analytics-bi/ch10.ipynb) |
| 11 · Diagnostic Analysis: Why Did the KPI Move? | [ch11.ipynb](data-analytics-bi/ch11.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-analytics-bi/ch11.ipynb) |
| 12 · Root-Cause Investigation: From Anomaly to Evidence | [ch12.ipynb](data-analytics-bi/ch12.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-analytics-bi/ch12.ipynb) |
| 13 · Simple Forecasting Baselines for Planning | [ch13.ipynb](data-analytics-bi/ch13.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-analytics-bi/ch13.ipynb) |
| 14 · The BI Semantic Model on the `dw` Star | [ch14.ipynb](data-analytics-bi/ch14.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-analytics-bi/ch14.ipynb) |
| 15 · Self-Service Governance: Row-Level Security, Certified Datasets, and Excel | [ch15.ipynb](data-analytics-bi/ch15.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-analytics-bi/ch15.ipynb) |

### Volume 4: Data Science

Data science as four lenses (domain, data, statistics, code) on the same company: honest prediction, forecasting, anomalies, text, experiments and causal questions, and production. Starts from the end state of Volume 1. Code as printed in Chapters 1–12 v0.9 and Chapters 13–24 draft r3. 24 notebooks in [`data-science/`](data-science/).

| Chapter | Notebook | Colab |
|---|---|---|
| 1 · From the Classroom to SBT: Why Data Science Starts with Data and Analytics | [ch01.ipynb](data-science/ch01.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-science/ch01.ipynb) |
| 2 · The Domain Lens: From a Decision to a Data Science Question | [ch02.ipynb](data-science/ch02.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-science/ch02.ipynb) |
| 3 · The Data Lens: You Already Own Half of Data Science | [ch03.ipynb](data-science/ch03.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-science/ch03.ipynb) |
| 4 · The Statistics Lens Without the Formulas | [ch04.ipynb](data-science/ch04.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-science/ch04.ipynb) |
| 5 · The Code Lens: Reproducible Data Science | [ch05.ipynb](data-science/ch05.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-science/ch05.ipynb) |
| 6 · Point-in-Time Feature Tables | [ch06.ipynb](data-science/ch06.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-science/ch06.ipynb) |
| 7 · Leakage: The Bug That Makes Models Look Brilliant | [ch07.ipynb](data-science/ch07.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-science/ch07.ipynb) |
| 8 · Splits and Baselines Before Models | [ch08.ipynb](data-science/ch08.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-science/ch08.ipynb) |
| 9 · Your First Model: Logistic Regression as Weighted Evidence | [ch09.ipynb](data-science/ch09.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-science/ch09.ipynb) |
| 10 · Evaluating a Classifier the Way the Business Pays for It | [ch10.ipynb](data-science/ch10.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-science/ch10.ipynb) |
| 11 · Trees, Boosting, and When Complexity Pays | [ch11.ipynb](data-science/ch11.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-science/ch11.ipynb) |
| 12 · Regression: Predicting How Much | [ch12.ipynb](data-science/ch12.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-science/ch12.ipynb) |
| 13 · Forecasting Demand: Beyond the Planning Baseline | [ch13.ipynb](data-science/ch13.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-science/ch13.ipynb) |
| 14 · Forecasting with Features, Intervals, and Hierarchy | [ch14.ipynb](data-science/ch14.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-science/ch14.ipynb) |
| 15 · Anomaly Detection: Data Fault or Real Incident? | [ch15.ipynb](data-science/ch15.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-science/ch15.ipynb) |
| 16 · Text Basics with Customer Reviews | [ch16.ipynb](data-science/ch16.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-science/ch16.ipynb) |
| 17 · Prediction Is Not Causation | [ch17.ipynb](data-science/ch17.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-science/ch17.ipynb) |
| 18 · Designing an A/B Test | [ch18.ipynb](data-science/ch18.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-science/ch18.ipynb) |
| 19 · Analysing an Experiment | [ch19.ipynb](data-science/ch19.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-science/ch19.ipynb) |
| 20 · When You Cannot Randomise: Difference-in-Differences Done Properly | [ch20.ipynb](data-science/ch20.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-science/ch20.ipynb) |
| 21 · Interpretability, Fairness, and Privacy | [ch21.ipynb](data-science/ch21.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-science/ch21.ipynb) |
| 22 · Scale: The Same Pipeline on the Large Dataset | [ch22.ipynb](data-science/ch22.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-science/ch22.ipynb) |
| 23 · Deployment and Monitoring | [ch23.ipynb](data-science/ch23.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-science/ch23.ipynb) |
| 24 · Capstone: The Win-Back Programme, from Question to Monitoring | [ch24.ipynb](data-science/ch24.ipynb) | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Muhammads786/data-foundations-books/blob/main/data-science/ch24.ipynb) |

## How the notebooks work

- **Cell 1 (Lab setup) is not printed in the book.** It builds the lab for that chapter: it starts a private PostgreSQL database, generates the SCT dataset (version 1.1.0, seed 2026, small) and loads it, then quietly replays the code of the earlier chapters, so the database is in the state the chapter starts from. Volumes 2, 3 and 4 first replay all of Volume 1. In Colab the cell also installs the pinned packages, Java 17 and PostgreSQL. It takes a few minutes, longer for late chapters.
- **Every other code cell is exactly the code printed in the book**, under the heading it is printed under. SQL cells start with `%%sql`, which runs them in PostgreSQL and prints the first 15 rows, as the book does.
- **Saved outputs match the book.** The notebooks are saved executed, and every output was compared with the book's verified lab run. Lines that report a timing vary by machine.
- **Network use.** This is the one difference from a fully offline notebook: the setup cell needs the internet to install packages (pip, and apt in Colab), to fetch this repository in Colab, and Spark downloads the PostgreSQL JDBC driver (42.7.4) from Maven Central. All data is generated inside the notebook; nothing else is downloaded.
- **Volume 2 (Data Engineering) runs its labs through the author's Part runners.** Its lab files are in `data-engineering/labs/part1` to `part4`, exactly as released with the book (check them with `sha256sum -c SHA256SUMS` inside each Part folder). Its setup cell also creates the restricted learner role and the `lab` and `session` objects the book uses, and replays the earlier Volume 2 chapters with their checks. The next cell is the chapter's cell from the book's Part notebook (`lab.run(N)`, which runs the lab file and the author's checks and prints `PASS`). Printed SQL listings run with `psql` as the learner role, like `lab.query`, and print every result. The book's own Part notebooks need the foundation archives listed in its Appendix A; these chapter notebooks do not.
- **Volume 3 (Data Analytics & BI) runs as its practice role.** Its setup cell also loads the book's add-on (`data-analytics-bi/addons/df3`, DF3-ADDON 1.0.1: the store monthly targets in `bi_ref`), creates the practice role `df3_lab` that the book's code runs as, and for Chapters 14 and 15 runs the owner setup files from `data-analytics-bi/labs/`. The chapter labs the book points to (`ch11.py` to `ch15.sql`) are in that folder too. Chapter 15 switches to the restricted `df3_store_s002` login in a marked cell, where the book uses a fresh Python kernel.
- `kit/` holds the lab kit the books describe (generator, loader, raw schema, `sct_lab` helpers, data dictionary) and `kit/dflab`, the setup code. All SCT people, companies and data are fictional.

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

## Tested versions

Python 3.12 · Java 17 · PostgreSQL 16 · PySpark 4.0.1 · pytest 9.2.0 · pandas 2.2.3 · NumPy 2.2.6 · PyArrow 19.0.1 · psycopg2-binary 2.9.10 · Matplotlib 3.10.1 · scikit-learn 1.10.0 · SciPy 1.18.1 · statsmodels 0.15.0 · joblib 1.6.0 · PostgreSQL JDBC 42.7.4. The exact pins are in [`requirements.txt`](requirements.txt). The GitHub Actions workflow runs every notebook in a clean environment on every push and pull request.

## Releases

When a book edition is final, the repository is tagged `{book-folder}-v{edition}` (for example `data-information-analytics-v1.0`) on the commit that matches the published book, and the book's copyright page names that tag. After a tag, notebooks change only with a new tag and a matching book revision.

## Licence

- **Code** (the code cells of the notebooks, `kit/`, `tools/`, Volume 2's lab files in `data-engineering/labs/`, and Volume 3's lab files and add-on in `data-analytics-bi/labs/` and `data-analytics-bi/addons/`): [MIT License](LICENSE), © 2026 Muhammad Salah-ud-Din. You may use, copy, change and share it.
- **Book text** (the headings and text in the notebooks' Markdown cells, and the books themselves): © 2026 Muhammad Salah-ud-Din, all rights reserved.

Southern Bless Traders and all its people, stores and data are fictional.
