#!/usr/bin/env python3
"""Build the two overview lectures, 16 Cloud Databases and 17 ETL, in the course slide style.

The decks reuse the look of decks/14_MongoDB.pptx (title, lead line, points,
a code example and a takeaway line). They are short overviews for CS 4550; the
full treatment is in CS 6030 Data Warehousing, which each deck points to.

Run from the repository root:  python3 tools/build_overview_decks.py
Writes decks/16_Cloud_Databases.pptx and decks/17_ETL.pptx.
"""

import copy
import re
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Pt

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "decks" / "14_MongoDB.pptx"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"

DW = "CS 6030 Data Warehousing"

CLOUD = {
    "file": "16_Cloud_Databases.pptx",
    "topic": "Cloud Databases · Overview",
    "slides": [
        {"kind": "title", "title": "Cloud Databases",
         "lead": "What a provider runs for you, what stays yours, and how design changes.",
         "points": ["Managed relational databases and the shared-responsibility split",
                    "Backups, read replicas, failover and storage that scales on its own",
                    "Cost, scaling writes, and choosing a service"],
         "takeaway": "An overview. Cloud data warehouses are covered in depth in " + DW + ", sessions 1 and 8.",
         "notes": "One meeting, about 45 minutes. Connects to recovery (meeting 24), transactions (21-23) and distribution (28)."},
        {"kind": "points", "title": "From your own server to a managed service",
         "lead": "The SQL you know works the same. What changes is who installs, patches, backs up and repairs the server.",
         "points": ["Your own server or a cloud virtual machine: you install MySQL and run everything yourself.",
                    "Managed database service: Amazon RDS, Google Cloud SQL or Azure Database for MySQL runs MySQL for you.",
                    "Cloud-native services such as Amazon Aurora or Google Cloud Spanner redesign storage and replication for the cloud."],
         "takeaway": "Most courses and many companies start with a managed MySQL or PostgreSQL service.",
         "key": False},
        {"kind": "code", "title": "Shared responsibility",
         "lead": "The provider runs the machine and the DBMS. You still own everything about your data.",
         "points": ["Provider: hardware, operating system, DBMS patches, backups, failover.",
                    "You: schema, indexes, queries, users, privileges and network access.",
                    "You also choose how long backups are kept, and you test restores."],
         "label": "Same client, a server elsewhere",
         "code": ["mysql -h <instance endpoint> \\", "  -u app_user -p \\", "  --ssl-mode=REQUIRED course_db"],
         "takeaway": "Least privilege (meeting 24) matters more when the server is reachable over a network.",
         "key": True},
        {"kind": "code", "title": "Backups and point-in-time recovery",
         "lead": "A managed service takes a daily snapshot and keeps the binary log, so it can restore to any second within the retention period.",
         "points": ["A snapshot is a full copy of the database files.",
                    "Replaying the binary log after a snapshot reaches a chosen moment.",
                    "A restore creates a new instance; the old one is left as it was."],
         "label": "The log MySQL keeps for recovery",
         "code": ["SHOW BINARY LOGS;", "SELECT @@binlog_format,", "       @@binlog_expire_logs_seconds;"],
         "takeaway": "This is the redo idea from write-ahead logging (meeting 21), run by the provider.",
         "key": False},
        {"kind": "code", "title": "Read replicas",
         "lead": "The primary takes every write. Replicas apply its binary log and answer read-only queries.",
         "points": ["Replication is usually asynchronous, so a replica can lag behind.",
                    "A read right after a write may not see it on a replica.",
                    "Replicas spread out reads; they do not add write capacity."],
         "label": "How far behind is this replica?",
         "code": ["SHOW REPLICA STATUS\\G", "-- Seconds_Behind_Source: 0"],
         "takeaway": "Send reads that must see the latest write to the primary.",
         "key": True},
        {"kind": "code", "title": "High availability and failover",
         "lead": "A standby copy in another data center takes over when the primary fails. The service moves the endpoint to it.",
         "points": ["Failover takes seconds to a couple of minutes, and open connections drop.",
                    "The application must reconnect and run the transaction again.",
                    "Atomic transactions make a retry safe: unfinished work was rolled back."],
         "label": "Retry after a dropped connection",
         "code": ["for attempt in range(3):", "    try:", "        place_order(conn)", "        conn.commit()",
                  "        break", "    except mysql.connector.OperationalError:",
                  "        conn.reconnect(attempts=3, delay=2)"],
         "takeaway": "Design transactions so running them twice gives the same result.",
         "key": True},
        {"kind": "points", "title": "Separating storage and compute",
         "lead": "Cloud-native databases ship the log to a shared storage layer instead of writing pages to a local disk.",
         "points": ["Amazon Aurora keeps six copies of the data across three availability zones; a write needs four of them.",
                    "Database servers can be added or resized without copying the data.",
                    "Replicas read the same storage, so they lag far less than log-shipping replicas."],
         "takeaway": "\"The log is the database\": write-ahead logging (meeting 21) becomes the storage protocol.",
         "key": True},
        {"kind": "points", "title": "Scaling writes",
         "lead": "Replicas help reads. More writes need a bigger server or splitting the data.",
         "points": ["Vertical scaling: move to a larger instance. Simple, and it has a ceiling.",
                    "Sharding: split rows across servers by a key, for example with Vitess for MySQL.",
                    "Distributed SQL (Spanner, CockroachDB, TiDB) runs transactions across nodes for you."],
         "takeaway": "Pick the shard key from the main queries; joins and transactions across shards are slow.",
         "key": False},
        {"kind": "points", "title": "Serverless and autoscaling",
         "lead": "Some services add or remove capacity with the load, and can pause when nobody is using them.",
         "points": ["Good for development databases and workloads that come in bursts.",
                    "The first query after a pause can be slow while capacity comes back.",
                    "Many short-lived app servers can exhaust connections; a connection pool or proxy helps."],
         "takeaway": "Autoscaling changes the bill, not the need for good indexes and queries.",
         "key": False},
        {"kind": "code", "title": "What it costs",
         "lead": "You pay for server hours, storage, input and output, backups and data sent out of the cloud.",
         "points": ["A forgotten development instance costs money every hour.",
                    "A missing index means more reads on every run, and reads can be billed.",
                    "Moving data out of a provider has its own fee."],
         "label": "Queries that read the most rows",
         "code": ["SELECT DIGEST_TEXT, COUNT_STAR,", "       SUM_ROWS_EXAMINED",
                  "FROM performance_schema", "     .events_statements_summary_by_digest",
                  "ORDER BY SUM_ROWS_EXAMINED DESC", "LIMIT 5;"],
         "takeaway": "Query optimization (meetings 18 to 20) is also cost control.",
         "key": False},
        {"kind": "points", "title": "Operational database or warehouse?",
         "lead": "A cloud warehouse is a different kind of database, built for scanning history rather than running the application.",
         "points": ["Operational (RDS, Aurora, Cloud SQL): many small transactions, rows stored together.",
                    "Warehouse (BigQuery, Snowflake, Redshift): large scans and aggregates, columns stored together.",
                    "Data moves from the first to the second through ETL, the next lecture."],
         "takeaway": "Columnar storage and warehouse design are covered in " + DW + ", sessions 1 and 8.",
         "key": True},
        {"kind": "points", "title": "Choosing a service",
         "lead": "Start from the data and the queries, then weigh how much the provider should run for you.",
         "points": ["Data model and query shape: relational, document, key-value or analytical.",
                    "Consistency and availability needs, and how much read and write traffic to expect.",
                    "Where the data may live, cost, and how hard it would be to move to another provider."],
         "takeaway": "A MySQL-compatible service keeps your SQL, tools and skills portable.",
         "key": False},
        {"kind": "points", "title": "Summary",
         "lead": "A managed database changes who operates the server, not how you design and query it.",
         "points": ["Backups, replicas and failover come built in; you still test restores and retry transactions.",
                    "Replicas lag; storage and compute can scale apart; sharding is for write volume.",
                    "Cost follows your queries and the resources you leave running."],
         "takeaway": "Next: ETL, moving data from the operational database into a form built for analysis.",
         "key": False},
    ],
}

ETL = {
    "file": "17_ETL.pptx",
    "topic": "ETL · Overview",
    "slides": [
        {"kind": "title", "title": "ETL and Data Pipelines",
         "lead": "Move data into a form built for analysis, safely and repeatably.",
         "points": ["Extract, transform and load, and the ELT variant",
                    "Staging tables, cleaning, duplicates and idempotent loads in MySQL",
                    "Data quality checks and a small pipeline in Python"],
         "takeaway": "An overview. Dimensional models, ELT tools, change data capture and orchestration are covered in "
                     + DW + ", sessions 5, 6 and 9.",
         "notes": "One meeting, about 45 minutes. Uses window functions (meeting 11), anti-joins (meetings 3-4) and transactions (21)."},
        {"kind": "points", "title": "Why move data at all?",
         "lead": "The operational database is tuned for the application. Analysis needs history, other sources and long scans.",
         "points": ["Reports that scan years of orders slow down the application they share a server with.",
                    "Analysis often combines several sources: other databases, CSV exports, web APIs.",
                    "Analysts want a simpler, query-friendly shape than the normalized schema."],
         "takeaway": "Keep the operational schema normalized; build a separate copy for analysis.",
         "key": False},
        {"kind": "points", "title": "ETL and ELT",
         "lead": "Both extract and load. They differ in where the transformation runs.",
         "points": ["ETL: a script or tool cleans and reshapes the data, then loads the result.",
                    "ELT: load the raw data first, then transform it with SQL inside the target database.",
                    "ELT is common with cloud warehouses, which have compute to spare; dbt is a popular tool for it."],
         "takeaway": "This lecture uses SQL in MySQL for the transform step, which is the ELT style.",
         "key": False},
        {"kind": "code", "title": "Extract: full or incremental",
         "lead": "A full extract copies everything each time. An incremental extract copies only what changed since the last run.",
         "points": ["Remember the last updated_at value loaded (the watermark) and start from it.",
                    "Save the new watermark only after the load succeeds.",
                    "Deleted rows never appear here; catching them needs soft deletes or CDC."],
         "label": "Rows changed since the last run",
         "code": ["SELECT order_id, customer_id,", "       total, updated_at", "FROM orders",
                  "WHERE updated_at > @last_watermark", "ORDER BY updated_at;"],
         "takeaway": "Change data capture reads the binary log instead, so it also sees deletes.",
         "key": True},
        {"kind": "code", "title": "Staging tables",
         "lead": "Load the raw file as text into a staging table first. Check and convert it there, not in the target table.",
         "points": ["Text columns accept bad values, so one broken row does not stop the load.",
                    "LOAD DATA LOCAL needs local_infile turned on for both the server and the client.",
                    "Empty the staging table at the start of every run."],
         "label": "Load a CSV file as text",
         "code": ["CREATE TABLE stg_orders (", "  order_id VARCHAR(20),", "  customer_email VARCHAR(255),",
                  "  total VARCHAR(20),", "  ordered_at VARCHAR(30));", "",
                  "LOAD DATA LOCAL INFILE 'orders.csv'", "INTO TABLE stg_orders",
                  "FIELDS TERMINATED BY ','", "ENCLOSED BY '\"' IGNORE 1 LINES;"],
         "takeaway": "Staging keeps raw input separate from trusted data.",
         "key": False},
        {"kind": "code", "title": "Transform with SQL",
         "lead": "Cleaning means trimming, fixing case, converting types and parsing dates, and leaving out rows that cannot be fixed.",
         "points": ["Normalize text the same way every time (TRIM, LOWER).",
                    "In strict mode a value that does not convert stops the INSERT; filter first.",
                    "Count the rows you skip, so nothing disappears silently."],
         "label": "From staging text to typed rows",
         "code": ["INSERT INTO clean_orders", "SELECT CAST(order_id AS UNSIGNED),",
                  "       LOWER(TRIM(customer_email)),", "       CAST(total AS DECIMAL(10,2)),",
                  "       STR_TO_DATE(ordered_at,", "         '%Y-%m-%d %H:%i:%s')",
                  "FROM stg_orders", "WHERE order_id REGEXP '^[0-9]+$';"],
         "takeaway": "Every rule here is one you could explain to the person who owns the data.",
         "key": True},
        {"kind": "code", "title": "Remove duplicates",
         "lead": "Exports often repeat a row, for example an order sent again after it changed. Keep one version per key.",
         "points": ["Number the copies of each key with ROW_NUMBER (meeting 11).",
                    "Order by the timestamp so number 1 is the newest version.",
                    "Keep row 1 and drop the rest."],
         "label": "Newest version of each order",
         "code": ["WITH ranked AS (", "  SELECT c.*, ROW_NUMBER() OVER (", "    PARTITION BY order_id",
                  "    ORDER BY ordered_at DESC) AS rn", "  FROM clean_orders AS c)",
                  "SELECT * FROM ranked WHERE rn = 1;"],
         "takeaway": "Decide which copy wins before you load, not after.",
         "key": False},
        {"kind": "code", "title": "Load so a rerun is safe",
         "lead": "A run that fails halfway will be run again. Loading the same batch twice must not create duplicate rows.",
         "points": ["The target needs a primary key or unique key on the business key.",
                    "Run the whole load in one transaction, so a failure loads nothing (meeting 21).",
                    "Record each batch, with its row counts, in a log table."],
         "label": "Insert new rows, update existing ones",
         "code": ["INSERT INTO orders_fact", "  (order_id, email, total, ordered_at)",
                  "SELECT order_id, email, total, ordered_at", "FROM clean_orders AS c",
                  "ON DUPLICATE KEY UPDATE", "  email = c.email,", "  total = c.total,",
                  "  ordered_at = c.ordered_at;"],
         "takeaway": "Idempotent loads turn \"run it again\" into the recovery plan.",
         "key": True},
        {"kind": "code", "title": "Data quality checks",
         "lead": "Check the data before anyone uses it, and stop the run when a check fails.",
         "points": ["Rows in and rows out match, after counting the rows you skipped.",
                    "Keys are not NULL, and totals agree with the source system.",
                    "Every reference exists: an anti-join (meetings 3 and 4) finds those that do not."],
         "label": "Orders whose customer is missing",
         "code": ["SELECT COUNT(*) AS orphan_orders", "FROM orders_fact AS f", "LEFT JOIN customers AS c",
                  "  ON c.email = f.email", "WHERE c.email IS NULL;"],
         "takeaway": "Save each check's result with the batch, so you can see when quality changed.",
         "key": True},
        {"kind": "code", "title": "A small pipeline in Python",
         "lead": "The steps above run as one program with MySQL Connector/Python.",
         "points": ["STAGE_SQL uses %s placeholders, so values are bound, never pasted into SQL.",
                    "One commit at the end of the transform and load.",
                    "A separate etl user with only the privileges the pipeline needs."],
         "label": "Load, transform, check, commit",
         "code": ["conn = mysql.connector.connect(", "    user=\"etl\", database=\"shop\")",
                  "cur = conn.cursor()", "rows = read_csv(\"orders.csv\")", "cur.executemany(STAGE_SQL, rows)",
                  "for sql in TRANSFORM_AND_LOAD:", "    cur.execute(sql)", "run_quality_checks(cur)",
                  "conn.commit()"],
         "takeaway": "If a quality check fails, roll back: nothing from the batch is loaded.",
         "key": False},
        {"kind": "points", "title": "Scheduling and change data capture",
         "lead": "Pipelines run on a schedule or continuously, with retries and alerts.",
         "points": ["A scheduler (cron) or an orchestrator (Apache Airflow) runs the steps in order and retries failures.",
                    "Change data capture (for example Debezium) reads the MySQL binary log and streams every insert, update and delete.",
                    "Streaming pipelines deliver changes within seconds instead of once a night."],
         "takeaway": "Orchestration, change data capture and streaming are covered in " + DW + ", sessions 9 and 14.",
         "key": False},
        {"kind": "points", "title": "Where this goes next",
         "lead": "ETL feeds a warehouse whose design is a subject of its own.",
         "points": ["Dimensional models: fact and dimension tables (" + DW + ", sessions 4 and 5).",
                    "Slowly changing dimensions keep the history of a changing customer or product (session 5).",
                    "ELT with dbt, and lakehouse table formats such as Apache Iceberg (sessions 6 and 13)."],
         "takeaway": "This course stops at a clean, checked, repeatable load into MySQL.",
         "key": False},
        {"kind": "points", "title": "Summary",
         "lead": "A good pipeline is repeatable, checked and safe to run again.",
         "points": ["Extract incrementally with a watermark; stage raw data as text.",
                    "Transform with SQL, remove duplicates with ROW_NUMBER, and load with an upsert in one transaction.",
                    "Check quality, log every batch, and stop the run when a check fails."],
         "takeaway": "Next: term project demonstrations and the final review.",
         "key": False},
    ],
}


def set_text(shape, text_or_lines, size=None):
    """Replace the text of a template box, keeping its own style (lstStyle)."""
    lines = text_or_lines if isinstance(text_or_lines, list) else [text_or_lines]
    body = shape.element.find(P + "txBody")
    paras = body.findall(A + "p")
    first = paras[0]
    for p in paras:
        body.remove(p)
    for line in lines:
        p = copy.deepcopy(first)
        for child in list(p):
            if child.tag in (A + "r", A + "br", A + "fld"):
                p.remove(child)
        end = p.find(A + "endParaRPr")
        r = etree.Element(A + "r")
        rpr = etree.SubElement(r, A + "rPr", lang="en-US", dirty="0")
        if size:
            rpr.set("sz", str(size))
        etree.SubElement(r, A + "t").text = line
        if end is not None:
            end.addprevious(r)
        else:
            p.append(r)
        body.append(p)


def strip_links(sp):
    for h in list(sp.iter(A + "hlinkClick")):
        h.getparent().remove(h)


def key_marker(slide, W, H):
    w, h = int(W * 0.13), int(H * 0.055)
    sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, W - w - int(W * 0.012), int(H * 0.012), w, h)
    sh.name = "KeySlideMarker"
    sh.fill.solid()
    sh.fill.fore_color.rgb = RGBColor(0xF5, 0xC5, 0x18)
    sh.line.fill.background()
    tf = sh.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    para = tf.paragraphs[0]
    para.alignment = PP_ALIGN.CENTER
    run = para.add_run()
    run.text = "★ Key slide"
    run.font.bold = True
    run.font.size = Pt(max(9, round(H / 12700 / 40)))
    run.font.color.rgb = RGBColor(0x1D, 0x1D, 0x1D)


def template_slides(prs):
    originals = list(prs.slides)
    return {"title": originals[0], "code": originals[1], "points": originals[12]}


def add_slide(prs, templates, layout, s, topic, n, total, W, H, background=True, title_chars=18):
    """Add one slide in the overview style to prs, from a template slide of 14_MongoDB.pptx."""
    src = templates[s["kind"]]
    slide = prs.slides.add_slide(layout)
    if background:
        bg = src.element.find(P + "cSld/" + P + "bg")
        if bg is not None:
            slide.element.find(P + "cSld").insert(0, copy.deepcopy(bg))
    fill_slide(slide, src, s, topic, n, total, W, H, title_chars)
    return slide


def fill_slide(slide, src, s, topic, n, total, W, H, title_chars=18):
    tree = slide.shapes._spTree
    for child in list(tree)[2:]:
        tree.remove(child)
    for el in list(src.shapes._spTree)[2:]:
        name = el.find(".//" + P + "cNvPr").get("name", "") if el.find(".//" + P + "cNvPr") is not None else ""
        if name == "KeySlideMarker":
            continue
        c = copy.deepcopy(el)
        strip_links(c)
        tree.append(c)
    shapes = {sh.name: sh for sh in slide.shapes}
    # The title slide's 63 pt title fits about 18 characters on one line; shrink longer ones.
    title_size = 6300 if s["kind"] != "title" or len(s["title"]) <= title_chars else max(3200, int(6300 * title_chars / len(s["title"])))
    set_text(shapes["Title"], s["title"], size=title_size if s["kind"] == "title" else None)
    set_text(shapes["Lead"], s["lead"])
    set_text(shapes["Result or takeaway"], s["takeaway"])
    set_text(shapes["DBMS-F26 topic"], topic)
    set_text(shapes["DBMS-F26 number"], "%d / %d" % (n, total))
    if "Slide number" in shapes:
        set_text(shapes["Slide number"], str(n))
    # points: the template has three; drop or add rows as needed
    pts = s["points"]
    step = shapes["Point 2"].top - shapes["Point 1"].top
    for i in range(len(pts), 3):
        for nm in ("Point %d" % (i + 1), "Bullet %d" % (i + 1)):
            tree.remove(shapes[nm].element)
    for i in range(3, len(pts)):
        for nm in ("Point", "Bullet"):
            el = copy.deepcopy(shapes["%s 3" % nm].element)
            el.find(".//" + P + "cNvPr").set("name", "%s %d" % (nm, i + 1))
            tree.append(el)
    shapes = {sh.name: sh for sh in slide.shapes}
    for i, text in enumerate(pts):
        pt = shapes["Point %d" % (i + 1)]
        bu = shapes["Bullet %d" % (i + 1)]
        pt.top = shapes["Point 1"].top + step * i
        bu.top = shapes["Bullet 1"].top + step * i
        set_text(pt, text)
    if s["kind"] == "code":
        set_text(shapes["Example label"], s["label"])
        longest = max(len(line) for line in s["code"])
        size = 1575 if longest <= 42 else max(1150, int(1575 * 42 / longest))
        set_text(shapes["Runnable example"], s["code"], size=size)
        line_h = H * (size / 1575) * 0.034
        box = shapes["Runnable example"]
        box.height = int(H * 0.06 + line_h * len(s["code"]))
        limit = shapes["Result or takeaway"].top - int(H * 0.02) - box.top
        if box.height > limit:
            box.height = limit
    if s.get("notes"):
        slide.notes_slide.notes_text_frame.text = s["notes"]
    if s.get("key"):
        key_marker(slide, W, H)


def build(spec):
    prs = Presentation(TEMPLATE)
    W, H = prs.slide_width, prs.slide_height
    originals = list(prs.slides)
    templates = template_slides(prs)
    blank = templates["code"].slide_layout
    total = len(spec["slides"])
    for n, s in enumerate(spec["slides"], 1):
        add_slide(prs, templates, blank, s, spec["topic"], n, total, W, H)
    # drop the template's own slides
    ids = prs.slides._sldIdLst
    for sid in list(ids)[:len(originals)]:
        prs.part.drop_rel(sid.get(R + "id"))
        ids.remove(sid)
    prs.core_properties.title = spec["slides"][0]["title"]
    out = ROOT / "decks" / spec["file"]
    prs.save(out)
    return out


def with_additions(spec, additions):
    """Insert the slides of deck_additions.py after the slides they name."""
    slides = list(spec["slides"])
    for after, new in additions:
        at = next(i for i, x in enumerate(slides) if x["title"] == after) + 1
        slides[at:at] = new
    return dict(spec, slides=slides)


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from deck_additions import CLOUD_ADD, ETL_ADD
    CLOUD = with_additions(CLOUD, CLOUD_ADD)
    ETL = with_additions(ETL, ETL_ADD)
    for spec in (CLOUD, ETL):
        print("wrote", build(spec))
