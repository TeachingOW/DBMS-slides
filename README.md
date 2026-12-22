# CS 4550 DBMS slides

One place for every CS 4550 lecture deck. The 16 PowerPoint decks published on the fall 2026 student site (TeachingOW/DBMS-F26, `lectures/` and `lectures/library/`) are imported here unchanged in the first commit, so every later fix shows up as a diff against them. The plan these decks serve is [SCHEDULE.md in DBMS-teaching-materials](https://github.com/TeachingOW/DBMS-teaching-materials/blob/main/SCHEDULE.md); its meeting numbers are used below.

Goals:

1. Fix the existing decks (audit below).
2. Keep the SQL deck whole and teach it in at most three meetings (done: three PowerPoint sections).
3. Add two new lectures: cloud databases and ETL.
4. Mark the important slides without removing any (done: 223 key slides, see below).
5. Publish student versions through the pipeline in DBMS-teaching-materials (`docs/deck-pipeline.md`), which turns a reviewed deck into the JSON slides on the student site. This repository holds decks and their web slides only; no solutions or exams.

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

## Web slides (JSON presentations)

The same JSON slide pages that DBMS-F26 serves are in this repository, so every deck can be shown in a browser as well as in PowerPoint.

| Folder | What it holds |
|---|---|
| `decks/` | The PowerPoint files, the only copy (the web pages link here for download) |
| `content/decks-json/` | 26 JSON decks (schema 1.3), one per web presentation |
| `content/pages/`, `content/site.json` | Page content and the route list, as in DBMS-F26 |
| `lectures/library/` | One page per lecture (01, 03 to 15), plus the index; SQL opens the reviewed deck below |
| `presentations/editable/`, `presentations/reviewed/` | The other F26 presentations, including `reviewed/lecture-02-sql` and `reviewed/lecture-14-mongodb` |
| `assets/` | Pictures used by the JSON slides |
| `runtime/` | The F26 page loader and viewers, plus `key-slides.js` and `key-slides.css` |

To view it, run `python3 -m http.server 8000` in the repository folder and open `http://localhost:8000/`, which goes to the lecture library. Opening the HTML files straight from disk does not work, because the pages load their JSON with `fetch`.

### Making it public

This repository holds no solutions, keys, grades or exams. The slides and JSON pages are the same ones already public on DBMS-F26; worked "Solution" slides are lecture examples, and the email addresses in the decks are made-up sample data or public college office addresses. A `.nojekyll` file is included so GitHub Pages serves every folder as is. Once the repository is public and Pages is on (Settings, Pages, deploy from the `main` branch, root folder), the slides will be at `https://teachingow.github.io/DBMS-slides/`, which is the address the Brightspace package in DBMS-teaching-materials links to.

## Key slides

Every slide is kept. The important ones, 223 across all decks, are marked so they stand out:

- In PowerPoint, each key slide has a gold "★ Key slide" label at the top right (a shape named `KeySlideMarker`, so it can be found or removed by script).
- In the web viewer, a key slide gets a gold outline and a "★ Key slide" badge, and a bar under the slide controls has "Next key slide" and a list of the deck's key slides.
- The list is `content/key-slides.json` (deck, PowerPoint file, slide number and title). To change which slides are key, edit that file; the PowerPoint labels are added from the same list.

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
