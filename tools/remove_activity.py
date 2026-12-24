#!/usr/bin/env python3
"""Remove the Stanford CS145 activity slides and activity lines (Jupyter notebooks that
this course does not use), from the PowerPoint decks and the web slides together.

Usage (from the repository root): python3 tools/remove_activity.py
Then rerun tools/render_reference.py for the decks it lists, to refresh the
static pictures. Slide numbers in the footers and in content/key-slides.json are
renumbered.
"""
import copy
import json
import re
import sys
from pathlib import Path

from lxml import etree
from pptx import Presentation

ROOT = Path(__file__).resolve().parent.parent
NS = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main",
      "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
      "p14": "http://schemas.microsoft.com/office/powerpoint/2010/main"}

# deck json name -> (pptx, slide numbers to remove)
REMOVE_SLIDES = {
    "lecture-01-introduction": ("01_Introduction.pptx", [19]),            # Activity-1-2.ipynb
    "lecture-03-er-modeling": ("03_ER_Modeling.pptx", [78, 79, 95, 96, 172, 173, 180, 181]),  # ACTIVITY title slides
    "lecture-10-storage-and-indexes": ("10_Storage_and_Indexes.pptx", [32, 33]),  # Activity-13.ipynb, project 2 trigger-activity hint
    "lecture-12-query-optimization": ("12_Query_Optimization.pptx", [24, 46]),    # Activity-17-1/2.ipynb
}
# deck json name -> (pptx, [(slide number, exact line text)]) lines to delete; a text box left empty is removed
REMOVE_LINES = {
    "lecture-01-introduction": ("01_Introduction.pptx", [(9, "ACTIVITY: Jupyter + SQL")]),
    "lecture-02-sql": ("02_SQL.pptx", [(205, "See bonus activity on website!"), (207, "See bonus activity on website!"), (209, "See bonus activity on website!")]),
    "lecture-04-relational-algebra": ("04_Relational_Algebra.pptx", [(3, "ACTIVITY: From SQL to RA & Back")]),
    "lecture-05-normalization": ("05_Normalization.pptx", [(5, "We have a notebook implementing all algorithms!"), (5, "We’ll play with it in the activities!"),
                                                            (50, "ACTIVITY: Compute the closures"), (111, "ACTIVITY:  The key or a key?")]),
    "lecture-10-storage-and-indexes": ("10_Storage_and_Indexes.pptx", [(19, "ACTIVITY: Creating indexes"), (106, "See notebook for more fun! (Learn about sequential flooding)")]),
    "lecture-12-query-optimization": ("12_Query_Optimization.pptx", [(5, "ACTIVITY: RA Plan Optimization"), (26, "ACTIVITY")]),
    "lecture-15-review": ("15_Review.pptx", [(49, "Also see Lecture-5.ipynb!!!")]),
}
# exercise slides that stay: retitle their "(continued)" titles
RETITLE = {"lecture-03-er-modeling": ("ACTIVITY: E/R Diagrams (continued)", "E/R exercise: players, teams and games")}
NUMBER_SHAPE = "DBMS-F26 number"


def para_text(p):
    return "".join(t.text or "" for t in p.iter("{%s}t" % NS["a"]))


def prune_shape_lines(shape_el, line):
    """Delete paragraphs whose text is exactly `line`. Returns (removed count, now empty)."""
    removed = 0
    for txBody in shape_el.iter("{%s}txBody" % NS["p"]):
        for p in list(txBody.findall("a:p", NS)):
            if para_text(p).strip() == line.strip():
                txBody.remove(p)
                removed += 1
        if not txBody.findall("a:p", NS):
            txBody.append(etree.SubElement(txBody, "{%s}p" % NS["a"]))
    left = "".join(para_text(p) for txBody in shape_el.iter("{%s}txBody" % NS["p"]) for p in txBody.findall("a:p", NS)).strip()
    return removed, not left


def fix_pptx(pptx_name, lines, drop):
    path = ROOT / "decks" / pptx_name
    prs = Presentation(str(path))
    slides = list(prs.slides)
    log = []
    for number, line in lines:
        slide = slides[number - 1]
        hit = 0
        for shape in list(slide.shapes):
            if not shape.has_text_frame:
                continue
            removed, empty = prune_shape_lines(shape._element, line)
            if removed:
                hit += removed
                is_placeholder = shape.is_placeholder
                if empty and not is_placeholder:
                    shape._element.getparent().remove(shape._element)
                    log.append("slide {}: removed text box {!r}".format(number, line))
                else:
                    log.append("slide {}: removed line {!r}".format(number, line))
        if not hit:
            raise SystemExit("{} slide {}: line not found: {!r}".format(pptx_name, number, line))
    # slide removal
    sldIdLst = prs.slides._sldIdLst
    ids = list(sldIdLst)
    removed_ids = set()
    for number in sorted(drop, reverse=True):
        el = ids[number - 1]
        removed_ids.add(el.get("id"))
        prs.part.drop_rel(el.rId)
        sldIdLst.remove(el)
        log.append("removed slide {} ({})".format(number, slides[number - 1].shapes.title.text if slides[number - 1].shapes.title else ""))
    # sections (PowerPoint 2010 extension) must not list removed slides
    for sec in prs.part._element.iter("{%s}sldId" % NS["p14"]):
        if sec.get("id") in removed_ids:
            sec.getparent().remove(sec)
    # renumber the footer numbers "N / total"
    total = len(prs.slides)
    for i, slide in enumerate(prs.slides, 1):
        for shape in slide.shapes:
            if shape.name == NUMBER_SHAPE and shape.has_text_frame:
                runs = [r for p in shape.text_frame.paragraphs for r in p.runs]
                if runs:
                    runs[0].text = "{} / {}".format(i, total)
                    for r in runs[1:]:
                        r.text = ""
    prs.save(str(path))
    return log, total


def prune_json_block(block, line):
    paras = block.get("paragraphs") or []
    rich = block.get("rich_paragraphs") or []
    keep_p = [p for p in paras if p.strip() != line.strip()]
    keep_r = [p for p in rich if (p.get("text") or "").strip() != line.strip()]
    removed = len(paras) - len(keep_p)
    if removed:
        block["paragraphs"] = keep_p
        block["rich_paragraphs"] = keep_r
    return removed, not any(p.strip() for p in keep_p)


def fix_json(name, lines, drop, retitle):
    path = ROOT / "content" / "decks-json" / (name + ".json")
    deck = json.loads(path.read_text(encoding="utf-8"))
    slides = deck["slides"]
    for number, line in lines:
        slide = slides[number - 1]
        hit = 0
        for block in list(slide["content"]):
            removed, empty = prune_json_block(block, line) if block.get("paragraphs") is not None else (0, False)
            if removed:
                hit += removed
                if empty and not block.get("placeholder") and block.get("placeholder_idx") is None:
                    slide["content"].remove(block)
        if not hit:
            raise SystemExit("{} slide {}: line not found: {!r}".format(name, number, line))
    if retitle:
        old, new = retitle
        for slide in slides:
            if slide.get("title") == old:
                slide["title"] = new
                for block in slide["content"]:
                    block["paragraphs"] = [new if p == old else p for p in block.get("paragraphs") or []]
                    for p in block.get("rich_paragraphs") or []:
                        if p.get("text") == old:
                            p["text"] = new
                            if p.get("runs"):
                                p["runs"][0]["text"] = new
                                for r in p["runs"][1:]:
                                    r["text"] = ""
    old_numbers = {}
    kept = [s for s in slides if s["number"] not in set(drop)]
    total = len(kept)
    for i, slide in enumerate(kept, 1):
        old_numbers[slide["number"]] = i
        slide["number"] = i
        slide["source_part"] = "ppt/slides/slide{}.xml".format(i)
        for block in slide["content"]:
            if block.get("name") == NUMBER_SHAPE or block.get("placeholder") == "sldNum":
                text = "{} / {}".format(i, total) if block.get("name") == NUMBER_SHAPE else str(i)
                block["paragraphs"] = [text]
                for p in block.get("rich_paragraphs") or []:
                    p["text"] = text
                    if p.get("runs"):
                        p["runs"][0]["text"] = text
                        for r in p["runs"][1:]:
                            r["text"] = ""
    deck["slides"] = kept
    path.write_text(json.dumps(deck, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return old_numbers, total


def main():
    names = sorted(set(REMOVE_SLIDES) | set(REMOVE_LINES))
    keys_path = ROOT / "content" / "key-slides.json"
    keys = json.loads(keys_path.read_text(encoding="utf-8"))
    for name in names:
        pptx = (REMOVE_SLIDES.get(name) or REMOVE_LINES.get(name))[0]
        drop = REMOVE_SLIDES.get(name, (None, []))[1]
        lines = REMOVE_LINES.get(name, (None, []))[1]
        log, total = fix_pptx(pptx, lines, drop)
        if name in RETITLE:
            prs = Presentation(str(ROOT / "decks" / pptx))
            old, new = RETITLE[name]
            for slide in prs.slides:
                for shape in slide.shapes:
                    if shape.has_text_frame and shape.text_frame.text == old:
                        runs = [r for p in shape.text_frame.paragraphs for r in p.runs]
                        runs[0].text = new
                        for r in runs[1:]:
                            r.text = ""
            prs.save(str(ROOT / "decks" / pptx))
        old_numbers, jtotal = fix_json(name, lines, drop, RETITLE.get(name))
        if jtotal != total:
            raise SystemExit("{}: PowerPoint has {} slides, web deck {}".format(name, total, jtotal))
        entry = keys["decks"].get("content/decks-json/{}.json".format(name))
        if entry:
            lost = [s for s in entry["slides"] if s["number"] not in old_numbers]
            entry["slides"] = [dict(s, number=old_numbers[s["number"]]) for s in entry["slides"] if s["number"] in old_numbers]
            if lost:
                log.append("key slides dropped: {}".format(lost))
        print("{} ({} slides now)".format(pptx, total))
        for line in log:
            print("  " + line)
    keys_path.write_text(json.dumps(keys, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
