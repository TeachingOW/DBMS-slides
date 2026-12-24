#!/usr/bin/env python3
"""Point the Stanford CS145 activity slides and lines at this course's own labs.

The decks came from Stanford CS145, whose activities were Jupyter notebooks that this course
does not have. Where the course has a matching activity, the slide or line is kept and now
names and links that activity:
- the lab pages copied from DBMS-F26 into this site (labs/..., see tools/import_labs.py), and
- in the speaker notes, the MySQL in-class exercise for the same topic in the private
  DBMS-teaching-materials repository (inclass/meetings/...).
Activities with no match are removed by tools/remove_activity.py (run that first).

Usage (from the repository root):
    python3 tools/remove_activity.py && python3 tools/link_activities.py
    python3 tools/enrich_json.py && python3 tools/render_reference.py ...   # refresh the web slides
Slide numbers below are the numbers after remove_activity.py.
"""
import json
import sys
from pathlib import Path

from pptx import Presentation
from pptx.util import Emu, Pt

ROOT = Path(__file__).resolve().parent.parent
F26 = "https://teachingow.github.io/DBMS-slides/labs/"  # copied from DBMS-F26 by tools/import_labs.py
LABS = {
    "foundations": (F26 + "foundations/foundations-lab.html", "Lab 1: Database Creation and Basic SQL Operations"),
    "reasoning": (F26 + "semester/query-reasoning.html", "Query reasoning and relational algebra workbook"),
    "design": (F26 + "semester/design.html", "ER design, dependencies, and decomposition studio"),
    "performance": (F26 + "semester/performance.html", "Storage, indexes, joins, and optimizer laboratory"),
}
INCLASS = "In-class exercise (MySQL), DBMS-teaching-materials: inclass/meetings/{}.md"

# deck json -> pptx, [(slide, old line, new line, lab, in-class file)]
LINES = {
    "lecture-01-introduction": ("01_Introduction.pptx", [(9, "ACTIVITY: Jupyter + SQL", "LAB: Database creation and basic SQL", "foundations", "02-sql-1-tables-constraints")]),
    "lecture-02-sql": ("02_SQL.pptx", [(n, "See bonus activity on website!", "Practice: joins and multiplicity (query reasoning lab)", "reasoning", "03-sql-2-joins-sets-nested") for n in (205, 207, 209)]),
    "lecture-04-relational-algebra": ("04_Relational_Algebra.pptx", [(3, "ACTIVITY: From SQL to RA & Back", "LAB: From SQL to relational algebra and back", "reasoning", "07-relational-algebra")]),
    "lecture-05-normalization": ("05_Normalization.pptx", [
        (5, "We’ll play with it in the activities!", "We’ll practice it in the design lab", "design", "09-functional-dependencies"),
        (50, "ACTIVITY: Compute the closures", "LAB: Compute closures (design lab)", "design", "09-functional-dependencies"),
        (111, "ACTIVITY:  The key or a key?", "LAB: The key or a key? (design lab)", "design", "09-functional-dependencies")]),
    "lecture-10-storage-and-indexes": ("10_Storage_and_Indexes.pptx", [(19, "ACTIVITY: Creating indexes", "LAB: Index experiment", "performance", "18-btree-index-design")]),
    "lecture-12-query-optimization": ("12_Query_Optimization.pptx", [
        (5, "ACTIVITY: RA Plan Optimization", "LAB: Rewriting RA plans (equivalence workshop)", "reasoning", "08-algebra-equivalence-workshop"),
        (26, "ACTIVITY", "LAB: Optimizer investigation", "performance", "20-query-optimization")]),
    "lecture-15-review": ("15_Review.pptx", [(49, "Also see Lecture-5.ipynb!!!", "Practice: keys and closures in the design lab", "design", "09-functional-dependencies")]),
}
# deck json -> pptx, [(slide, old title, new title or None, lab, part of the lab page, in-class file)]
SLIDES = {
    "lecture-01-introduction": ("01_Introduction.pptx", [(19, "Activity-1-2.ipynb", "Lab: Database creation and basic SQL", "foundations", "Create a database, tables and first queries", "02-sql-1-tables-constraints")]),
    "lecture-03-er-modeling": ("03_ER_Modeling.pptx", [(n, "ACTIVITY: E/R Diagrams", None, "design", "Campus Events case (ER design)", "05-er-modeling") for n in (78, 79, 95, 96, 172, 173, 180, 181)]),
    "lecture-10-storage-and-indexes": ("10_Storage_and_Indexes.pptx", [(32, "Activity-13.ipynb", "Lab: Index experiment", "performance", "Index experiment", "18-btree-index-design")]),
    "lecture-12-query-optimization": ("12_Query_Optimization.pptx", [
        (24, "Activity-17-1.ipynb", "Lab: Rewriting RA plans", "reasoning", "Equivalence workshop", "08-algebra-equivalence-workshop"),
        (46, "Activity-17-2.ipynb", "Lab: Optimizer investigation", "performance", "Optimizer investigation", "20-query-optimization")]),
}
BOX_NAME = "Course lab link"


def para_text(p):
    return "".join(r.text for r in p.runs)


def add_note(slide, text):
    frame = slide.notes_slide.notes_text_frame
    if text in frame.text:
        return
    if frame.text.strip():
        frame.add_paragraph().text = text
    else:
        frame.text = text


def set_runs(paragraph, text, url=None):
    runs = paragraph.runs
    runs[0].text = text
    for run in runs[1:]:
        run._r.getparent().remove(run._r)
    if url:
        runs[0].hyperlink.address = url


def json_run_style(run):
    return dict((run or {}).get("style") or {})


def fix_deck(name):
    pptx_name = (LINES.get(name) or SLIDES.get(name))[0]
    path = ROOT / "decks" / pptx_name
    prs = Presentation(str(path))
    slides = list(prs.slides)
    jpath = ROOT / "content" / "decks-json" / f"{name}.json"
    deck = json.loads(jpath.read_text(encoding="utf-8"))
    log = []

    def link_slide(jslide, url):
        links = jslide.setdefault("website_links", [])
        if url not in links:
            links.append(url)

    def json_notes(jslide, text):
        notes = jslide.get("speaker_notes") or ""
        if text not in notes:
            jslide["speaker_notes"] = (notes + "\n" + text).strip()

    for number, old, new, lab, inclass in LINES.get(name, (None, []))[1]:
        url, _ = LABS[lab]
        slide, jslide = slides[number - 1], deck["slides"][number - 1]
        hit = False
        for shape in slide.shapes:
            if not shape.has_text_frame:
                continue
            for index, paragraph in enumerate(shape.text_frame.paragraphs):
                if para_text(paragraph).strip() == old.strip() and paragraph.runs:
                    set_runs(paragraph, new, url)
                    block = next((b for b in jslide["content"] if str(b.get("shape_id")) == str(shape.shape_id)), None)
                    if block is None:
                        raise SystemExit(f"{name} slide {number}: shape {shape.shape_id} not in the web deck")
                    rich = block["rich_paragraphs"][index]
                    if (rich.get("text") or "").strip() != old.strip():
                        raise SystemExit(f"{name} slide {number}: web paragraph {index} is {rich.get('text')!r}")
                    style = json_run_style((rich.get("runs") or [None])[0])
                    style["hlink"] = url
                    rich["text"] = new
                    rich["runs"] = [{"text": new, "style": style}]
                    block["paragraphs"][index] = new
                    hit = True
        if not hit:
            raise SystemExit(f"{name} slide {number}: line not found: {old!r}")
        link_slide(jslide, url)
        add_note(slide, INCLASS.format(inclass))
        json_notes(jslide, INCLASS.format(inclass))
        log.append(f"slide {number}: {old!r} -> {new!r}")

    for number, old_title, new_title, lab, part, inclass in SLIDES.get(name, (None, []))[1]:
        url, lab_title = LABS[lab]
        slide, jslide = slides[number - 1], deck["slides"][number - 1]
        title = slide.shapes.title
        if title is None or title.text_frame.text.strip() != old_title:
            raise SystemExit(f"{name} slide {number}: title is not {old_title!r}")
        if any(shape.name == BOX_NAME for shape in slide.shapes):
            raise SystemExit(f"{name} slide {number}: already linked")
        if new_title:
            set_runs(title.text_frame.paragraphs[0], new_title)
            jslide["title"] = new_title
            block = next(b for b in jslide["content"] if str(b.get("shape_id")) == str(title.shape_id))
            block["paragraphs"] = [new_title]
            rich = block["rich_paragraphs"][0]
            rich["text"] = new_title
            rich["runs"] = [{"text": new_title, "style": json_run_style((rich.get("runs") or [None])[0])}]
        # Text box under the title with the lab and the part to do.
        width = prs.slide_width
        bottom = title.top + title.height
        top = min(bottom + Emu(150000), Emu(5200000))
        left, box_width, box_height = Emu(838200), Emu(width - 2 * 838200), Emu(1150000)
        box = slide.shapes.add_textbox(left, top, box_width, box_height)
        box.name = BOX_NAME
        frame = box.text_frame
        frame.word_wrap = True
        first = frame.paragraphs[0]
        lead = first.add_run()
        lead.text = "Course lab: "
        lead.font.size = Pt(24)
        link = first.add_run()
        link.text = lab_title
        link.font.size = Pt(24)
        link.hyperlink.address = url
        second = frame.add_paragraph()
        detail = second.add_run()
        detail.text = f"Do the part “{part}”."
        detail.font.size = Pt(20)
        order = max((b.get("source_order") or 0) for b in jslide["content"]) + 1
        jslide["content"].append({
            "kind": "text", "name": BOX_NAME, "placeholder": "", "placeholder_idx": None,
            "paragraphs": [f"Course lab: {lab_title}", f"Do the part “{part}”."],
            "rich_paragraphs": [
                {"text": f"Course lab: {lab_title}", "level": 0, "alignment": None, "runs": [
                    {"text": "Course lab: ", "style": {"sz": "2400"}},
                    {"text": lab_title, "style": {"sz": "2400", "hlink": url}}], "paragraph_format": {}, "bullet": {"type": "none", "source": "default"}},
                {"text": f"Do the part “{part}”.", "level": 0, "alignment": None, "runs": [
                    {"text": f"Do the part “{part}”.", "style": {"sz": "2000"}}], "paragraph_format": {}, "bullet": {"type": "none", "source": "default"}}],
            "render_list_hint": None, "object_type": "sp", "shape_id": str(box.shape_id),
            "bounds_emu": {"x": int(left), "y": int(top), "width": int(box_width), "height": int(box_height), "rotation_60000deg": 0, "flipH": False, "flipV": False},
            "text_box": {"wrap": "square", "auto_fit": None}, "geometry": {"type": "preset", "name": "rect", "adjustments": []},
            "fill": {"type": "none"}, "source_order": order,
        })
        link_slide(jslide, url)
        add_note(slide, INCLASS.format(inclass))
        json_notes(jslide, INCLASS.format(inclass))
        log.append(f"slide {number}: {old_title!r} -> {new_title or old_title!r}, linked {lab_title}")

    prs.save(str(path))
    jpath.write_text(json.dumps(deck, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(pptx_name)
    for line in log:
        print("  " + line)


def main(argv):
    for name in argv[1:] or sorted(set(LINES) | set(SLIDES)):
        fix_deck(name)


if __name__ == "__main__":
    main(sys.argv)
