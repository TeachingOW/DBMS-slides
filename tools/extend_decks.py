#!/usr/bin/env python3
"""Add the new sections in tools/deck_additions.py (APPEND) to the end of existing decks.

Each new slide uses the overview style of build_overview_decks.py, on the deck's own
background. Decks narrower than 16:9 (09 Triggers) get the shapes narrowed and the
text a little smaller. The footer numbers ("N / total") of every slide are renumbered,
and the web deck in content/decks-json gets the new slides (extracted with the course
converter) and the new totals. Key slides marked in the spec are added to
content/key-slides.json.

Usage (from the repository root):
    python3 tools/extend_decks.py --converter <DBMS-teaching-materials>/scripts
Then run tools/enrich_json.py and tools/render_reference.py for the changed decks.
Running it twice is refused: the section's first title is already in the deck.
"""
import argparse
import json
import sys
from pathlib import Path

from pptx import Presentation

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_overview_decks as ov  # noqa: E402
from deck_additions import APPEND  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
JSON_NAMES = {"07_Recursive_SQL": "lecture-07-recursive-sql", "08_Stored_Programs": "lecture-08-stored-programs",
              "09_Triggers": "lecture-09-triggers"}
NUMBER_SHAPE = "DBMS-F26 number"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"


def shape_text(shape):
    # Read the text without python-pptx's text_frame, which adds an empty text body to shapes that have none.
    body = shape.element.find("{http://schemas.openxmlformats.org/presentationml/2006/main}txBody")
    if body is None:
        return None
    return "\n".join("".join(t.text or "" for t in p.iter(A + "t")) for p in body.iter(A + "p"))


def blank_layout(prs):
    return min(prs.slide_layouts, key=lambda layout: len(layout.placeholders))


def narrow(slide, ratio, font_ratio):
    for shape in slide.shapes:
        if shape.name == "KeySlideMarker":
            continue
        shape.left = int(shape.left * ratio)
        shape.width = int(shape.width * ratio)
        for el in shape.element.iter(A + "rPr", A + "defRPr", A + "endParaRPr"):
            if el.get("sz"):
                el.set("sz", str(max(800, int(int(el.get("sz")) * font_ratio))))


def renumber(prs):
    total = len(prs.slides)
    for i, slide in enumerate(prs.slides, 1):
        for shape in slide.shapes:
            if shape.name == NUMBER_SHAPE and shape_text(shape) is not None:
                runs = [r for p in shape.text_frame.paragraphs for r in p.runs]
                if runs:
                    runs[0].text = "%d / %d" % (i, total)
                    for r in runs[1:]:
                        r.text = ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--converter", required=True)
    a = ap.parse_args()
    sys.path.insert(0, a.converter)
    import pptx_to_json  # noqa: E402

    template = Presentation(ov.TEMPLATE)
    templates = ov.template_slides(template)
    keys_path = ROOT / "content" / "key-slides.json"
    keys = json.loads(keys_path.read_text(encoding="utf-8"))
    for stem, (topic, specs) in APPEND.items():
        path = ROOT / "decks" / (stem + ".pptx")
        prs = Presentation(path)
        if any(s.shapes.title is not None and s.shapes.title.text == specs[0]["title"] for s in prs.slides) or \
           any(shape_text(sh) == specs[0]["title"] for s in prs.slides for sh in s.shapes):
            raise SystemExit("%s already has the section %r" % (stem, specs[0]["title"]))
        W, H = prs.slide_width, prs.slide_height
        old = len(prs.slides)
        total = old + len(specs)
        layout = blank_layout(prs)
        for k, s in enumerate(specs, 1):
            slide = ov.add_slide(prs, templates, layout, s, topic, old + k, total, W, H, background=False,
                                 title_chars=int(18 * W / template.slide_width / 0.85))
            # Keep the title clear of decoration the deck's own titles avoid (deck 08 has an arrow at the left).
            deck_title = next((ph for l in prs.slide_layouts if l.name == "Title and Content"
                               for ph in l.placeholders if ph.placeholder_format.type == 1), None)
            for shape in list(slide.shapes):
                if shape.name == "Title" and deck_title is not None and deck_title.left > shape.left + 500000:
                    right = shape.left + shape.width
                    shape.left = deck_title.left
                    shape.width = right - deck_title.left
                if shape.name == "Slide number":  # these decks show the number in the footer only
                    shape.element.getparent().remove(shape.element)
            if W != template.slide_width:
                narrow(slide, W / template.slide_width, 0.85)
        renumber(prs)
        prs.save(path)

        jpath = ROOT / "content" / "decks-json" / (JSON_NAMES[stem] + ".json")
        deck = json.loads(jpath.read_text(encoding="utf-8"))
        fresh = pptx_to_json.extract(path, include_speaker_notes=True)
        if len(deck["slides"]) != old or len(fresh["slides"]) != total:
            raise SystemExit("%s: slide counts do not match" % stem)
        for slide in fresh["slides"][old:]:
            slide["review"] = {"status": "authored", "scope": "Added 2026-12-25 (tools/extend_decks.py)."}
            slide["website_links"] = []
            deck["slides"].append(slide)
        for i, slide in enumerate(deck["slides"], 1):
            for block in slide["content"]:
                if block.get("name") == NUMBER_SHAPE:
                    text = "%d / %d" % (i, total)
                    block["paragraphs"] = [text]
                    for p in block.get("rich_paragraphs") or []:
                        p["text"] = text
                        if p.get("runs"):
                            p["runs"][0]["text"] = text
                            for r in p["runs"][1:]:
                                r["text"] = ""
        jpath.write_text(json.dumps(deck, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        entry = keys["decks"].setdefault("content/decks-json/%s.json" % JSON_NAMES[stem], {"pptx": "decks/%s.pptx" % stem, "slides": []})
        for k, s in enumerate(specs, 1):
            if s.get("key"):
                entry["slides"].append({"number": old + k, "title": s["title"]})
        print("%s: %d -> %d slides" % (stem, old, total))
    keys_path.write_text(json.dumps(keys, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
