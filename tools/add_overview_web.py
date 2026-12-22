#!/usr/bin/env python3
"""Add web slides for decks/16_Cloud_Databases.pptx and decks/17_ETL.pptx.

Run from the repository root after tools/build_overview_decks.py:
    python3 tools/add_overview_web.py --converter <DBMS-teaching-materials>/scripts \\
        --renders <folder with 16_Cloud_Databases.pdf and 17_ETL.pdf>

It extracts each deck to content/decks-json with the course converter
(pptx_to_json.extract), adds a static picture of every slide from the PDF
render, creates the lecture page and its route, lists the lecture in the
library and adds its key slides. Running it again replaces what it made.
"""

import argparse
import copy
import hashlib
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
DECKS = [
    {"pptx": "16_Cloud_Databases.pptx", "json": "lecture-16-cloud-databases", "page": "16_Cloud_Databases",
     "name": "Cloud Databases (overview)", "list_name": "Cloud Databases",
     "summary": "Managed services, backups, replicas, failover, storage and compute, cost. Depth in CS 6030."},
    {"pptx": "17_ETL.pptx", "json": "lecture-17-etl", "page": "17_ETL",
     "name": "ETL and Data Pipelines (overview)", "list_name": "ETL and Data Pipelines",
     "summary": "Incremental extracts, staging, cleaning, idempotent loads and quality checks in MySQL. Depth in CS 6030."},
]
TEMPLATE_PAGE = "14_MongoDB"


def renders(pdf, width=1440):
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["pdftoppm", "-png", "-scale-to-x", str(width), "-scale-to-y", "-1", str(pdf), tmp + "/s"],
                       check=True)
        for png in sorted(Path(tmp).glob("s-*.png")):
            im = Image.open(png).convert("RGB")
            buf = io.BytesIO()
            im.save(buf, "WEBP", quality=82)
            yield buf.getvalue(), im.size


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--converter", required=True)
    ap.add_argument("--renders", required=True)
    a = ap.parse_args()
    sys.path.insert(0, a.converter)
    import pptx_to_json  # noqa: E402

    site = json.loads((ROOT / "content/site.json").read_text(encoding="utf-8"))
    routes = site["routes"]
    keys = json.loads((ROOT / "content/key-slides.json").read_text(encoding="utf-8"))
    lib_path = ROOT / "content/pages/lectures/library/index.json"
    lib = json.loads(lib_path.read_text(encoding="utf-8"))
    items = lib["nodes"][1]["children"][9]["children"]
    template_item = next(x for x in items if isinstance(x, dict) and x["children"][1]["children"] == ["MongoDB (full lecture)"])
    # drop entries this script made before
    names = {d["list_name"] for d in DECKS}
    items[:] = [x for x in items if not (isinstance(x, dict) and x["children"][1]["children"][0] in names)]
    insert_at = next(i for i, x in enumerate(items) if x is template_item) + 1
    media = ROOT / "assets" / "reviewed-media"

    for d in DECKS:
        pptx = ROOT / "decks" / d["pptx"]
        deck = pptx_to_json.extract(pptx, include_speaker_notes=True)
        pics = list(renders(Path(a.renders) / (pptx.stem + ".pdf")))
        if len(pics) != len(deck["slides"]):
            raise SystemExit("%s: %d slides but %d pictures" % (d["pptx"], len(deck["slides"]), len(pics)))
        sha = hashlib.sha256(pptx.read_bytes()).hexdigest()
        deck["authored"] = True
        deck["pipeline"] = {"deck": d["json"], "source_sha256": sha, "built_by": "tools/build_overview_decks.py"}
        for slide, (data, (w, h)) in zip(deck["slides"], pics):
            digest = hashlib.sha256(data).hexdigest()
            (media / (digest + ".webp")).write_bytes(data)
            slide["presentation"] = {"reference": {"media_src": "../../../assets/reviewed-media/%s.webp" % digest,
                                                   "width": w, "height": h, "sha256": digest}}
            slide["review"] = {"status": "authored", "scope": "New overview deck; static picture rendered with LibreOffice."}
            slide["website_links"] = []
        out = ROOT / "content/decks-json" / (d["json"] + ".json")
        out.write_text(json.dumps(deck, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        # lecture page, copied from the MongoDB page
        page_dir = ROOT / "content/pages/lectures/library" / d["page"]
        page_dir.mkdir(parents=True, exist_ok=True)
        text = (ROOT / "content/pages/lectures/library" / TEMPLATE_PAGE / "index.json").read_text(encoding="utf-8")
        text = text.replace("14 MongoDB Full (reviewed source) · DBMS-F26", "%s · DBMS-F26" % d["pptx"][:-5].replace("_", " "))
        text = text.replace("MongoDB (full lecture)", d["name"]).replace("14_MongoDB_Full.pptx", d["pptx"])
        (page_dir / "index.json").write_text(text, encoding="utf-8")
        shell = ROOT / "lectures/library" / d["page"]
        shell.mkdir(parents=True, exist_ok=True)
        (shell / "index.html").write_text((ROOT / "lectures/library" / TEMPLATE_PAGE / "index.html").read_text(encoding="utf-8"),
                                          encoding="utf-8")
        route = copy.deepcopy(routes["lectures/library/%s/index.html" % TEMPLATE_PAGE])
        route["document"] = "content/pages/lectures/library/%s/index.json" % d["page"]
        route["deck"] = "content/decks-json/%s.json" % d["json"]
        routes["lectures/library/%s/index.html" % d["page"]] = route

        # library list entry
        item = copy.deepcopy(template_item)
        item["children"][1]["children"] = [d["list_name"]]
        item["children"][3]["children"] = [d["summary"]]
        links = item["children"][5]["children"]
        links[0]["attrs"]["href"] = "%s/index.html" % d["page"]
        links[2]["attrs"]["href"] = "../../decks/%s" % d["pptx"]
        links[4]["children"] = ["%d slides" % len(deck["slides"])]
        items[insert_at:insert_at] = [item, "\n    "]
        insert_at += 2

        # key slides: the slides that carry the PowerPoint label
        from pptx import Presentation
        prs = Presentation(pptx)
        marked = [n for n, s in enumerate(prs.slides, 1) if any(sh.name == "KeySlideMarker" for sh in s.shapes)]
        titles = {s["number"]: s["title"] for s in deck["slides"]}
        keys["decks"]["content/decks-json/%s.json" % d["json"]] = {
            "pptx": "decks/" + d["pptx"], "slides": [{"number": n, "title": titles[n]} for n in marked]}
        print("%s: %d slides, %d key slides" % (d["json"], len(deck["slides"]), len(marked)))

    (ROOT / "content/site.json").write_text(json.dumps(site, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (ROOT / "content/key-slides.json").write_text(json.dumps(keys, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    lib_path.write_text(json.dumps(lib, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
