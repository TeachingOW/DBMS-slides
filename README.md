# CS 4550 DBMS slides

One place for every CS 4550 lecture deck. The 16 PowerPoint decks published on the fall 2026 student site (TeachingOW/DBMS-F26, `lectures/` and `lectures/library/`) are imported here unchanged in the first commit, so every later fix shows up as a diff against them. The plan these decks serve is [SCHEDULE.md in DBMS-teaching-materials](https://github.com/TeachingOW/DBMS-teaching-materials/blob/main/SCHEDULE.md); its meeting numbers are used below.

Goals:

1. Fix the existing decks (audit below).
2. Keep the SQL deck whole and teach it in at most three meetings (done: three PowerPoint sections).
3. Add two new lectures: cloud databases and ETL.
4. Publish student versions through the pipeline in DBMS-teaching-materials (`docs/deck-pipeline.md`), which turns a reviewed deck into the JSON slides on the student site. This repository holds only the decks; no solutions or exams.

## Decks

| Deck | Meetings | Slides | Slides without a title | Shapes off the slide | MySQL / PostgreSQL mentions |
|---|---|---|---|---|---|
| 01_Introduction.pptx | 1 | 30 | 1 | 0 | 3 / 0 |
| 02_SQL.pptx | 2-4 | 217 | 6 | 5 | 3 / 0 |
| 03_ER_Modeling.pptx | 5-6 | 268 | 75 | 4 | 0 / 0 |
| 04_Relational_Algebra.pptx | 7-8 | 98 | 28 | 0 | 2 / 0 |
| 05_Normalization.pptx | 9-10 | 195 | 4 | 10 | 0 / 0 |
| 06_Window_Functions.pptx | 11 | 150 | 88 | 1 | 101 / 87 |
| 07_Recursive_SQL.pptx | 12 | 15 | 1 | 0 | 1 / 0 |
| 08_Stored_Programs.pptx | 15, 25 | 59 | 8 | 2 | 23 / 0 |
| 09_Triggers.pptx | 16, 26 | 40 | 4 | 0 | 4 / 0 |
| 10_Storage_and_Indexes.pptx | 17-18 | 107 | 1 | 0 | 0 / 0 |
| 11_Join_Algorithms.pptx | 19 | 89 | 7 | 0 | 2 / 0 |
| 12_Query_Optimization.pptx | 20, 29 | 49 | 2 | 0 | 2 / 0 |
| 13_Transactions.pptx | 21-24 | 183 | 25 | 3 | 5 / 0 |
| 14_MongoDB.pptx | 27 (short version) | 18 | 18 | 0 | 0 / 0 |
| 14_MongoDB_Full.pptx | 27-28 | 53 | 12 | 0 | 0 / 0 |
| 15_Review.pptx | 13, 30 | 107 | 16 | 1 | 2 / 0 |
Counts are from an automated pass over the PowerPoint files on 2026-12-21 (python-pptx). Repeated titles are common because many slides build a diagram step by step, so they are not counted as problems.

## Audit: what to fix

| Deck | Problem | Fix |
|---|---|---|
| 02 SQL | 217 slides for what is now three meetings | Done: no slides cut; the deck has three sections, one per meeting. Session 1 = slides 1–53 (tables, types, keys, constraints, single-table queries); session 2 = 54–143 (foreign keys, joins, set operators, nested and correlated queries); session 3 = 144–217 (aggregation, GROUP BY and HAVING, NULLs, outer joins, practice). Slide 205 is hidden, as before |
| 02 SQL | Links to old lab pages that no longer exist (`Lab2_3`, `Lab2_4`, `inclass/Lab2` on the DBMS-SQL-Labs site) and an old SQL Fiddle link | Point to the current lab pages, or drop |
| 03 ER Modeling | 268 slides, 75 without a title, 4 shapes off the slide; the site also carries six variant ER and design decks (`er-v26*`, `db-design*`) | Merge into one deck for two meetings; titles on every slide |
| 05 Normalization | 195 slides, 10 shapes off the slide | Fix layout; trim to two meetings |
| 06 Window Functions | Mixes MySQL and PostgreSQL syntax (101 and 87 mentions); 88 slides without a title; links to MySQL 8.0 docs | MySQL 8.4 only, as the course now uses MySQL; titles; update links |
| 07 Recursive SQL | Only 15 slides; links to `inclass/Lab4`, which no longer exists | Add worked hierarchy and graph examples; fix the link |
| 08 Stored Programs | Links to MySQL 8.0 docs and mysqltutorial.org | Update to MySQL 8.4 docs |
| 13 Transactions | 183 slides across four meetings; loads `inclass/users.sql` from DBMS-SQL-Labs, which no longer exists at that path (it is now `sql/users.sql`) | Fix the data link; split by meeting |
| 14 MongoDB | Two versions (18 and 53 slides); the short one has no slide titles | Keep one deck |
| 01 Introduction | The site has three introduction decks (`intro`, `lecture1`, `lecture-01-introduction`); `intro` says Spring 2026 | Keep one; no term dates |
| All | Several decks still show the PostgreSQL syntax used by the fall 2026 labs | Change graded examples to MySQL 8.4 |

## New lectures

| Deck | Status | Outline |
|---|---|---|
| 16 Cloud Databases | To write | Managed relational databases (Amazon RDS and Aurora, Cloud SQL, Azure SQL), separation of storage and compute, serverless and autoscaling, read replicas and failover, cloud data warehouses (BigQuery, Snowflake, Redshift), cost and lock-in, and a short MySQL-on-the-cloud demo |
| 17 ETL | To write | Extract, transform, load versus ELT, batch versus change data capture, staging tables, data quality checks, idempotent loads and upserts in MySQL, scheduling, and a small pipeline loading CSV into MySQL with Python |

ETL and cloud warehouses also appear in CS 6030 Data Warehousing; these decks stay at the introductory level and point there for depth.
