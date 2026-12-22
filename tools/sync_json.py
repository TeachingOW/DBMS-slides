#!/usr/bin/env python3
"""Carry the PowerPoint fixes from tools/fix_decks.py into the web slides (content/decks-json).

Usage (from the repository root, after fix_decks.py has run with --report):
    python3 tools/sync_json.py tools/fix-report.json

For each lecture deck it:
- sets the title of each slide that fix_decks.py gave a title,
- applies the same text and link replacements,
- removes the text items that fix_decks.py removed,
- updates the position of shapes that were moved back onto the slide,
- refreshes the titles in content/key-slides.json.
The static picture of each slide (assets/reviewed-media) is not regenerated.
"""

import json
import re
import sys
from pathlib import Path

from pptx import Presentation

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fix_decks as fx  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DECKS = {
    "lecture-01-introduction": "01_Introduction.pptx", "lecture-02-sql": "02_SQL.pptx",
    "lecture-03-er-modeling": "03_ER_Modeling.pptx", "lecture-04-relational-algebra": "04_Relational_Algebra.pptx",
    "lecture-05-normalization": "05_Normalization.pptx", "lecture-06-window-functions": "06_Window_Functions.pptx",
    "lecture-07-recursive-sql": "07_Recursive_SQL.pptx", "lecture-08-stored-programs": "08_Stored_Programs.pptx",
    "lecture-09-triggers": "09_Triggers.pptx", "lecture-10-storage-and-indexes": "10_Storage_and_Indexes.pptx",
    "lecture-11-join-algorithms": "11_Join_Algorithms.pptx", "lecture-12-query-optimization": "12_Query_Optimization.pptx",
    "lecture-13-transactions": "13_Transactions.pptx", "lecture-14-mongodb-full": "14_MongoDB_Full.pptx",
    "lecture-14-mongodb": "14_MongoDB.pptx", "lecture-15-review": "15_Review.pptx",
}


def replace_strings(node, old, new):
    """Replace old with new in every string; fix rich paragraphs whose runs split the match."""
    count = 0
    if isinstance(node, dict):
        runs = node.get("runs")
        if isinstance(node.get("text"), str) and isinstance(runs, list) and old in node["text"]:
            joined = "".join(r.get("text", "") for r in runs)
            if old in joined and not any(old in r.get("text", "") for r in runs):
                runs[0]["text"] = joined.replace(old, new)
                for r in runs[1:]:
                    r["text"] = ""
        for k, v in node.items():
            if isinstance(v, str):
                if old in v:
                    node[k] = v.replace(old, new)
                    count += 1
            else:
                count += replace_strings(v, old, new)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            if isinstance(v, str):
                if old in v:
                    node[i] = v.replace(old, new)
                    count += 1
            else:
                count += replace_strings(v, old, new)
    return count


def edits_for(deck_name, slide_no):
    edits = list(fx.LINKS.items())
    edits.append(("https://" + fx.MYSQL_80, "https://" + fx.MYSQL_84))
    edits.append(("http://" + fx.MYSQL_80, "https://" + fx.MYSQL_84))
    edits.append((fx.MYSQL_80, fx.MYSQL_84))
    if deck_name.startswith("06_"):
        edits += [(old, new) for n, old, new in fx.WINDOW_TEXT if n == slide_no]
        edits.append((fx.FOOTER_OLD, fx.FOOTER_NEW))
        if slide_no in fx.WINDOW_CURLY_QUOTES:
            edits.append(("’", "'"))
    return edits


def item_text(item):
    return "\n".join(p for p in item.get("paragraphs", []) if isinstance(p, str)).strip()


def main(argv):
    report = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    titles_by_json = {}
    for js, pptx_name in DECKS.items():
        jpath = ROOT / "content" / "decks-json" / (js + ".json")
        deck = json.loads(jpath.read_text(encoding="utf-8"))
        prs = Presentation(ROOT / "decks" / pptx_name)
        W, H = prs.slide_width, prs.slide_height
        slides = list(prs.slides)
        log = report.get(pptx_name, {})
        moved = {(n, name) for n, name in log.get("moved", [])}
        retitled = {n for k in ("titles_from_heading", "titles_hidden", "titles_filled") for n, _ in log.get(k, [])}
        removed_text = {(n, t) for n, t in log.get("removed", [])}
        changes = 0
        titles = {}
        for s in deck["slides"]:
            n = s["number"]
            if n > len(slides):
                continue
            if n not in retitled:   # keep the web title of slides whose PowerPoint title did not change
                title = None
            else:
                title = fx.title_of(slides[n - 1])
                titles[n] = title
            if title and s.get("title") != title:
                s["title"] = title
                changes += 1
            for old, new in edits_for(pptx_name, n):
                changes += replace_strings(s, old, new)
            content = s.get("content", [])
            keep = []
            for item in content:
                t = item_text(item)
                if (n, t) in removed_text or (pptx_name.startswith("06_") and n <= 85 and re.fullmatch(r"\d+ / 85", t)):
                    changes += 1
                    continue
                keep.append(item)
            s["content"] = keep
            for item in s["content"]:
                if (n, item.get("name")) in moved:
                    for shape in slides[n - 1].shapes:
                        if shape.name == item.get("name") and item.get("bounds_emu"):
                            b = item["bounds_emu"]
                            b["x"], b["y"], b["width"], b["height"] = shape.left, shape.top, shape.width, shape.height
                            changes += 1
        jpath.write_text(json.dumps(deck, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        titles_by_json["content/decks-json/%s.json" % js] = titles
        print("%s: %d changes" % (js, changes))

    kpath = ROOT / "content" / "key-slides.json"
    keys = json.loads(kpath.read_text(encoding="utf-8"))
    for deck_path, entry in keys["decks"].items():
        titles = titles_by_json.get(deck_path, {})
        for sl in entry["slides"]:
            if titles.get(sl["number"]):
                sl["title"] = titles[sl["number"]]
    kpath.write_text(json.dumps(keys, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
