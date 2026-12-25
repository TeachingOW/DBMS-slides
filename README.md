# CS 4550 DBMS slides

One place for every CS 4550 lecture deck. The 16 PowerPoint decks published on the fall 2026 student site (TeachingOW/DBMS-F26, `lectures/` and `lectures/library/`) are imported here unchanged in the first commit, so every later fix shows up as a diff against them. The plan these decks serve is [SCHEDULE.md in DBMS-teaching-materials](https://github.com/TeachingOW/DBMS-teaching-materials/blob/main/SCHEDULE.md); its meeting numbers are used below.

Goals:

1. Fix the existing decks (audit below).
2. Keep the SQL deck whole and teach it in at most three meetings (done: three PowerPoint sections).
3. Add two new lectures: cloud databases and ETL.
4. Mark the important slides without removing any (done: 242 key slides, see below).
5. Publish student versions through the pipeline in DBMS-teaching-materials (`docs/deck-pipeline.md`), which turns a reviewed deck into the JSON slides on the student site. This repository holds decks and their web slides only; no solutions or exams.

## Decks

| Deck | Meetings | Slides | Slides without a title | Shapes off the slide | MySQL / PostgreSQL mentions |
|---|---|---|---|---|---|
| 01_Introduction.pptx | 1 | 29 | 1 | 0 | 3 / 0 |
| 02_SQL.pptx | 2-4 | 217 | 6 | 5 | 3 / 0 |
| 03_ER_Modeling.pptx | 5-6 | 260 | 75 | 4 | 0 / 0 |
| 04_Relational_Algebra.pptx | 7-8 | 98 | 28 | 0 | 2 / 0 |
| 05_Normalization.pptx | 9-10 | 195 | 4 | 10 | 0 / 0 |
| 06_Window_Functions.pptx | 11 | 150 | 88 | 1 | 101 / 87 |
| 07_Recursive_SQL.pptx | 12 | 23 | 1 | 0 | 1 / 0 |
| 08_Stored_Programs.pptx | 15, 25 | 68 | 8 | 2 | 23 / 0 |
| 09_Triggers.pptx | 16, 26 | 49 | 4 | 0 | 4 / 0 |
| 10_Storage_and_Indexes.pptx | 17-18 | 105 | 1 | 0 | 0 / 0 |
| 11_Join_Algorithms.pptx | 19 | 89 | 7 | 0 | 2 / 0 |
| 12_Query_Optimization.pptx | 20 | 47 | 2 | 0 | 2 / 0 |
| 13_Transactions.pptx | 21-24 | 183 | 25 | 3 | 5 / 0 |
| 14_MongoDB.pptx | 27 (short version) | 18 | 18 | 0 | 0 / 0 |
| 14_MongoDB_Full.pptx | 27, 28 (replication and sharding) | 53 | 12 | 0 | 0 / 0 |
| 15_Review.pptx | 13, 30 | 107 | 16 | 1 | 2 / 0 |
| 16_Cloud_Databases.pptx | 28 | 20 | 0 | 0 | 7 / 1 |
| 17_ETL.pptx | 29 | 30 | 0 | 0 | 5 / 0 |
Counts are from an automated pass over the PowerPoint files on 2026-12-21 (python-pptx); slide counts updated 2026-12-24 (10 lost one slide) and 2026-12-25 (07, 08, 09, 16 and 17 gained slides, see "Filling each meeting"). Repeated titles are common because many slides build a diagram step by step, so they are not counted as problems.

## Web slides (JSON presentations)

The same JSON slide pages that DBMS-F26 serves are in this repository, so every deck can be shown in a browser as well as in PowerPoint.

| Folder | What it holds |
|---|---|
| `decks/` | The PowerPoint files, the only copy (the web pages link here for download) |
| `content/decks-json/` | 28 JSON decks (schema 1.3), one per web presentation |
| `content/pages/`, `content/site.json` | Page content and the route list, as in DBMS-F26 |
| `lectures/library/` | One page per lecture (01, 03 to 17), plus the index; SQL opens the reviewed deck below |
| `presentations/editable/`, `presentations/reviewed/` | The other F26 presentations, including `reviewed/lecture-02-sql` and `reviewed/lecture-14-mongodb` |
| `assets/` | Pictures used by the JSON slides |
| `runtime/` | The F26 page loader and viewers, plus `key-slides.js` and `key-slides.css` |

To view it, run `python3 -m http.server 8000` in the repository folder and open `http://localhost:8000/`, which goes to the lecture library. Opening the HTML files straight from disk does not work, because the pages load their JSON with `fetch`.

### Making it public

This repository holds no solutions, keys, grades or exams. The slides and JSON pages are the same ones already public on DBMS-F26; worked "Solution" slides are lecture examples, and the email addresses in the decks are made-up sample data or public college office addresses. A `.nojekyll` file is included so GitHub Pages serves every folder as is. Once the repository is public and Pages is on (Settings, Pages, deploy from the `main` branch, root folder), the slides will be at `https://teachingow.github.io/DBMS-slides/`, which is the address the Brightspace package in DBMS-teaching-materials links to.

## Key slides

Every slide is kept. The important ones, 232 across all decks, are marked so they stand out:

- In PowerPoint, each key slide has a gold "★ Key slide" label at the top right (a shape named `KeySlideMarker`, so it can be found or removed by script).
- In the web viewer, a key slide gets a gold outline and a "★ Key slide" badge, and a bar under the slide controls has "Next key slide" and a list of the deck's key slides.
- The list is `content/key-slides.json` (deck, PowerPoint file, slide number and title). To change which slides are key, edit that file; the PowerPoint labels are added from the same list.

## Audit: what to fix

Fixes in the "Done" rows were made by `tools/fix_decks.py` (PowerPoint) and `tools/sync_json.py` (web slides) on 2026-12-22. No slide was removed: every deck has the same number of slides as before. What each fix changed, slide by slide, is in `tools/fix-report.json`.

| Deck | Problem | Fix |
|---|---|---|
| 02 SQL | 217 slides for what is now three meetings | Done: no slides cut; the deck has three sections, one per meeting. Session 1 = slides 1–53 (tables, types, keys, constraints, single-table queries); session 2 = 54–143 (foreign keys, joins, set operators, nested and correlated queries); session 3 = 144–217 (aggregation, GROUP BY and HAVING, NULLs, outer joins, practice). Slide 205 is hidden, as before |
| All | 296 slides had no slide title, so the outline, screen readers and the web viewer could not name them | Done: every slide now has a title. 148 headings drawn as text boxes became real titles with the same look; the other 148 slides (diagram build-ups, pictures) got a hidden title, named after the slide before plus "(continued)", or the key-slide title. A hidden title is marked hidden and sits just above the slide, so it does not show |
| All | About 40 shapes hung past the slide edge | Done for text boxes, tables and groups (made narrower or shorter, or moved in). Left as they are: titles that sit at the edge by design, diagram lines and braces, and filled boxes in diagrams (23 shapes). Five slide-number boxes placed entirely off the Triggers slides were removed |
| 02 SQL | Links to old lab pages that no longer exist (`Lab2_3`, `Lab2_4`, `inclass/Lab2` on the DBMS-SQL-Labs site), an old SQL Fiddle link and a short link to it | Done: pointed to the current aggregation and set/nested query labs |
| 03 ER Modeling | 260 slides; the site also carries six variant ER and design decks (`er-v26*`, `db-design*`) | Titles and layout done. Open: merge into one deck for two meetings. Slide 117 still names `erd.sql`, but its link to a personal OneDrive folder was removed; the file is not in any TeachingOW repository, so it needs to be added here before the slide links to it again |
| 05 Normalization | 195 slides, shapes off the slide | Layout done. Open: trim to two meetings |
| 06 Window Functions | PostgreSQL syntax in a MySQL deck; 88 slides without a title; links to MySQL 8.0 docs | Done: `::numeric` casts became `ROUND(...)`, `SERIAL` became `INT AUTO_INCREMENT PRIMARY KEY`, curly quotes in the `emp` setup became straight quotes, the GROUPS frame mode (not in MySQL) is noted as missing, the PostgreSQL docs link points to MySQL 8.4, "MySQL 8.0+" reads "MySQL 8.4", and the stray "N / 85" page numbers from the source deck were removed. The query output is still in the psql table layout. The credit to Bruce Momjian's "Postgres Window Magic" stays, as its licence requires |
| 07 Recursive SQL | Only 15 slides; links to `inclass/Lab4`, which no longer exists | Done: link (window and recursive lab), and 8 slides of worked series, hierarchy, path and cycle examples added on 2026-12-25 |
| 08 Stored Programs | Links to MySQL 8.0 docs and mysqltutorial.org | MySQL docs done (8.4). The mysqltutorial.org link was not checked |
| 13 Transactions | 183 slides across four meetings; loads `inclass/users.sql`, now `sql/users.sql` | Data link done. Open: split by meeting |
| 01, 02, 03, 04, 05, 10, 12, 15 | Stanford CS145 activity slides and lines pointing to Jupyter notebooks that this course does not use | Done (2026-12-24). Where the course has a matching lab, the activity stays and now names and links it (`tools/link_activities.py`): 01 slides 9 and 19 (Lab 1: database creation and basic SQL); 02 slides 205, 207, 209 and 04 slide 3 (query reasoning lab); 03 slides 78, 79, 95, 96, 172, 173, 180, 181 (ER design studio); 05 slides 5, 50, 111 and 15 slide 49 (design lab, functional dependencies); 10 slides 19 and 32 and 12 slide 26 and 46 (storage, indexes and optimizer lab); 12 slides 5 and 24 (equivalence workshop). Speaker notes name the matching MySQL in-class exercise in DBMS-teaching-materials. With no match, removed (`tools/remove_activity.py`): 10 slide 33 (Stanford project 2 hint), the 05 slide 5 line about a notebook, and the 10 slide 106 line about a notebook; deck 10 renumbered |
| 14 MongoDB | Two versions (18 and 53 slides); the short one had no slide titles | Titles done. Open: keep one deck |
| 01 Introduction | The site has three introduction decks (`intro`, `lecture1`, `lecture-01-introduction`); `intro` says Spring 2026 | Open: keep one; no term dates |
| All | Several decks still show the PostgreSQL syntax used by the fall 2026 labs | Open outside the window deck: change graded examples to MySQL 8.4 |

The web viewer (`lectures/library/viewer.js`) lays slides out from the JSON like PowerPoint does: the deck's own slide size, stacking order, indents, spacing, text anchoring, theme colours and transparency, and common shapes, and it sizes the slide to the browser window. Formatting that slides inherit (bullets, default sizes and fonts, shape-style line colours and arrowheads, table styles and cell fills) is read from the PowerPoint files by `tools/enrich_json.py`; run it after any tool that rewrites the web decks. The static pictures behind "Show PowerPoint source image" were re-rendered with LibreOffice (`tools/render_reference.py`) for the slides changed on 2026-12-24, and for all of 07, 08, 09, 16 and 17 on 2026-12-25; on other slides changed earlier they may still show the old text.

## New lectures

| Deck | Status | What it covers |
|---|---|---|
| 16 Cloud Databases | Done (2026-12-22, extended 2026-12-25), 20 slides, overview | Managed MySQL services and the shared-responsibility split, backups and point-in-time recovery, read replicas and lag, failover and retrying transactions, storage and compute separation (Aurora), scaling writes, serverless, cost, operational database versus warehouse, choosing a service; added 2026-12-25: consistency choices, choosing a shard key, two-phase commit (XA), paying per byte scanned, security, watching performance, migrating with mysqldump or replication |
| 17 ETL and Data Pipelines | Done (2026-12-22, extended 2026-12-25), 30 slides, overview | Why move data, ETL versus ELT, incremental extracts with a watermark, staging tables and LOAD DATA, cleaning with SQL, removing duplicates with ROW_NUMBER, idempotent loads with ON DUPLICATE KEY UPDATE, quality checks, a small Connector/Python pipeline, scheduling and change data capture; added 2026-12-25: OLTP versus analytics, sources and formats, a pipeline in stages, a watermark table, extracting to a file, change data capture from the binary log, keeping rejects, surrogate key lookups, slowly changing dimension type 2, four ways to load, swapping a rebuilt table with RENAME TABLE, a batch log, freshness and volume checks, orchestration (Airflow), backfills and late data, common pitfalls, and a worked example on the course database |

Both decks are short overviews placed after MongoDB (meetings 28 and 29). The full treatment is in CS 6030 Data Warehousing: cloud warehouses in sessions 1 and 8; dimensional design and slowly changing dimensions in sessions 4 and 5; ELT with dbt in session 6; ETL, change data capture, orchestration and data quality in session 9; lakehouse in session 13; streaming in session 14. The decks say so on their first and last slides, and do not repeat that material.

They are built by `tools/build_overview_decks.py` in the style of the short MongoDB deck, and their web slides by `tools/add_overview_web.py` (it uses the course converter in DBMS-teaching-materials). The text is in `build_overview_decks.py` and, for the 2026-12-25 additions, `tools/deck_additions.py`; edit it there and run both again (then `tools/enrich_json.py`).

## Filling each meeting

On 2026-12-25 every deck was checked against the lecture time its meetings give it. The lecture time is the concept and worked-example parts of the in-class plans in DBMS-teaching-materials (`inclass/meetings/`), without the warm-up, exercise and debrief; a meeting is 100 minutes. A slide was counted as about 1.5 minutes, and a build-up or picture-only slide as about 0.5 minutes. No slide was removed.

| Deck | Lecture time | Before | Added | After (about) |
|---|---|---|---|---|
| 07 Recursive SQL | 30 min (meeting 12) | 15 slides, about 20 min | 8 slides: generating a series, a hierarchy with depth, carrying the path, stopping at cycles, MySQL's recursion limits, how the database runs it, summary | 32 min |
| 08 Stored Programs | 45 + 45 min (meetings 15, 25) | 59 slides, about 72 min; nothing for meeting 25's application work | 9 slides: calling the database from Python, connecting with a driver, parameters, transactions, stored procedures, error numbers, connection pools, ORMs, summary | 85 min |
| 09 Triggers | 30 + 30 min (meetings 16, 26) | 40 slides, about 47 min; nothing for meeting 26's security and failure testing | 9 slides: a threat model, SQL injection, least privilege with roles, triggers and procedures as guards, a test matrix, idempotent refunds, a race for the last slot, summary | 60 min |
| 16 Cloud Databases | shares meeting 28 with MongoDB replication | 13 slides, about 20 min | 7 slides (see New lectures) | 30 min |
| 17 ETL | 35 min + worked example (meeting 29) | 13 slides, about 20 min | 17 slides (see New lectures) | 45 min |

Every other deck already fills its time (01 is close: about 36 of 40 minutes). The 07, 08 and 09 additions are new sections at the end of each deck, made by `tools/extend_decks.py` from the text in `tools/deck_additions.py`; it renumbers the footers and adds the web slides. Every new SQL example was run on MySQL 8.0.46.

## Questions about a slide

Each web deck has an **Ask a question** button (also the Q or ? key, in the page and in full screen; Esc closes it). A student types a question about the slide on screen; the viewer sends it with that slide's number, title and text to a Q&A server and shows the answer. The server address is `server_url` in [`content/qa.json`](content/qa.json), empty for now, so the panel says the server is not configured; `?server=` in a deck's address overrides it for testing. A reference server with a stub mode and an optional Claude backend, and the protocol the C++ slides share, are in [`server/`](server/README.md).

## Full-screen mode

Each web deck has a "Full screen" button beside the slide controls; F also turns it on and off, and Esc leaves it. In full screen the slide fills the screen at its own shape, Space, Enter, Page Down and the right or down arrow go forward, Page Up, Backspace and the left or up arrow go back, and a click on the left third of the slide goes back, anywhere else forward. The slide number and an exit button show faintly in the top right corner, and clearly when the mouse moves there. Browsers that block the full-screen request get a full-window view instead.

## Labs

The DBMS labs publish here with the slides, so they stay online when the fall repositories are archived (`tools/import_labs.py`, 2026-12-24):
- `labs/`: the DBMS-F26 lab pages (11 semester labs and the practice labs) at the same paths as on DBMS-F26, with `labs/index.html` listing them, and the two help pages in `docs/`.
- `sql-labs/`: the DBMS-SQL-Labs site and its `.sql` files.
- Slide links to DBMS-F26 labs, DBMS-SQL-Labs pages and its raw `.sql` files now point here.
- Answer keys are not published: collapsible "Solution" and "answers" blocks became a short note (F26: 17 blocks in 5 labs; SQL labs: 21 blocks in 6 labs), and `sql/drivers_sol.sql`, the old lab backups, reports and build scripts were not copied.

