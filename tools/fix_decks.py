#!/usr/bin/env python3
"""Apply the audit fixes to the PowerPoint decks in decks/ without removing slides.

1. Titles: every slide gets a real slide title (a title placeholder), so the
   outline, screen readers and the web viewer can name it.
   - If the slide shows a heading in a plain text box, that box becomes the
     title placeholder, with its look written out explicitly so nothing moves.
   - Otherwise (diagram build-up slides, pictures) a hidden title is added,
     named after the previous slide's title plus "(continued)", or, for a key
     slide, the title it has in content/key-slides.json. Hidden titles
     do not show in the slide show.
2. Shapes that stick out past the slide edge by more than 1% are brought back
   onto the slide: text shapes are made narrower or shorter (or moved, if
   their text wraps), tables and groups are moved. Titles, diagram lines,
   braces and ovals are left alone. Slide-number boxes placed entirely off
   the slide are removed.
3. Broken or outdated links are replaced, and MySQL 8.0 documentation links
   point to MySQL 8.4.
4. Window functions deck: PostgreSQL-only syntax is rewritten for MySQL 8.4,
   and the stale "N / 85" page numbers from the source deck are removed.

Run from the repository root: python3 tools/fix_decks.py [--report report.json]
It changes the files in decks/ in place and prints what it did.
"""

import argparse
import copy
import json
import re
import sys
from pathlib import Path

from lxml import etree
from pptx import Presentation

NS = {
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}
P, A = "{%s}" % NS["p"], "{%s}" % NS["a"]
ROOT = Path(__file__).resolve().parent.parent
LABS = "https://teachingow.github.io/DBMS-SQL-Labs/labs/"

# Exact link replacements (hyperlink targets and visible text).
LINKS = {
    "https://teachingow.github.io/DBMS-SQL-Labs/Lab2_3": LABS + "aggregation/aggregation-grouping.html",
    "https://teachingow.github.io/DBMS-SQL-Labs/Lab2_4": LABS + "aggregation/aggregation-grouping.html",
    "https://teachingow.github.io/DBMS-SQL-Labs/inclass/Lab2": LABS + "set-nested/set-nested-queries.html",
    "https://teachingow.github.io/DBMS-SQL-Labs/inclass/Lab4": LABS + "window-recursive/window-recursive.html",
    "http://sqlfiddle.com/#!17/96ef0/9": LABS + "set-nested/set-nested-queries.html",
    "https://tinyurl.com/sqlsetop": LABS + "set-nested/set-nested-queries.html",
    "https://raw.githubusercontent.com/TeachingOW/DBMS-SQL-Labs/refs/heads/main/inclass/users.sql":
        "https://raw.githubusercontent.com/TeachingOW/DBMS-SQL-Labs/refs/heads/main/sql/users.sql",
}
MYSQL_80 = "dev.mysql.com/doc/refman/8.0/"
MYSQL_84 = "dev.mysql.com/doc/refman/8.4/"
DEAD_RELATIVE = re.compile(r"^(Lecture_\d+_\d+|Activity[-\w]*)\.ipynb$")

# Window functions deck: (slide, old text, new text). Matched within one paragraph.
WINDOW_TEXT = [
    (14, "{ RANGE | ROWS | ROWS }", "{ RANGE | ROWS }"),
    (27, "groups with values plus/minus offset of the current peer’s value, while GROUPS mode is plus/minus offset groups.",
         "groups with values plus/minus offset of the current peer’s value. MySQL has no GROUPS mode."),
    (46, "https://www.", "https://"),
    (46, "postgresql.org/docs/current/functions-window.html", "dev.mysql.com/doc/refman/8.4/en/window-function-descriptions.html"),
    (59, "SELECT x, (PERCENT_RANK() OVER w)::numeric(10, 2),", "SELECT x, ROUND(PERCENT_RANK() OVER w, 2),"),
    (59, "(CUME_DIST() OVER w)::numeric(10, 2), NTILE(3) OVER w", "ROUND(CUME_DIST() OVER w, 2), NTILE(3) OVER w"),
    (63, "id SERIAL,", "id INT AUTO_INCREMENT PRIMARY KEY,"),
    (82, "RANGE/GROUPS vs ROW", "RANGE vs ROWS"),
    (109, "MySQL (8.0) tries merging, otherwise reuse", "MySQL 8.4 tries merging, otherwise reuse"),
]
WINDOW_CURLY_QUOTES = [63]          # code slides where ’ must be a straight quote
WINDOW_DELETE_TEXT = [(50, "dutch postgresql")]   # leftover text from the PDF source
FOOTER_OLD = "MySQL 8.0+"
FOOTER_NEW = "MySQL 8.4"


def ph_type(sp):
    ph = sp.find(".//" + P + "nvPr/" + P + "ph")
    if ph is None:
        return None
    return ph.get("type", "body")


def shape_text(sp):
    return "\n".join("".join(t.text or "" for t in para.iter(A + "t"))
                     for para in sp.iter(A + "p")).strip()


def excluded(sp):
    name = sp.find(".//" + P + "cNvPr").get("name", "")
    return name.startswith("DBMS-F26") or name in ("KeySlideMarker", "Title (hidden)") or \
        ph_type(sp) in ("sldNum", "ftr", "dt")


def max_font_pt(sp):
    sizes = [int(r.get("sz")) / 100 for r in sp.iter(A + "rPr") if r.get("sz")]
    return max(sizes) if sizes else 0


def is_plain_box(sp):
    """A rectangle or text box with no fill: something that reads as a heading, not a diagram shape."""
    geom = sp.find(P + "spPr/" + A + "prstGeom")
    if geom is not None and geom.get("prst") != "rect":
        return False
    sppr = sp.find(P + "spPr")
    if sppr is not None and (sppr.find(A + "solidFill") is not None or sppr.find(A + "gradFill") is not None
                             or sppr.find(A + "blipFill") is not None):
        return False
    return True


def clean(text):
    return re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f]", " ", text)).strip()


def title_of(slide):
    t = slide.shapes.title
    return clean(t.text_frame.text) if t is not None and t.has_text_frame else ""


def heading_candidate(slide, H):
    best = None
    for shape in slide.shapes:
        sp = shape.element
        if sp.tag != P + "sp" or excluded(sp) or shape.top is None:
            continue
        if ph_type(sp) in ("title", "ctrTitle"):
            continue
        text = shape_text(sp)
        if not text or len(text) > 150 or text.count("\n") > 1:
            continue
        if shape.top / H > 0.2 or not is_plain_box(sp):
            continue
        name = shape.name.lower()
        size = max_font_pt(sp)
        if size < 20 and "title" not in name:
            continue
        if ph_type(sp) not in (None,) and "title" not in name:
            continue
        key = (-size, shape.top)
        if best is None or key < best[0]:
            best = (key, shape)
    return best[1] if best else None


def explicit_look(sp, defaults):
    """Write out the text box defaults so the shape looks the same as a title placeholder."""
    own = sp.find(P + "txBody/" + A + "lstStyle/" + A + "lvl1pPr")
    own_r = own.find(A + "defRPr") if own is not None else None
    body = sp.find(P + "txBody/" + A + "bodyPr")
    if body.get("wrap") == "none":
        # title placeholders may wrap where a text box did not; give the text room
        xfrm = sp.find(P + "spPr/" + A + "xfrm")
        if xfrm is not None:
            off, ext = xfrm.find(A + "off"), xfrm.find(A + "ext")
            cx = int(ext.get("cx"))
            algns = {pp.get("algn") for pp in sp.iter(A + "pPr")} | ({own.get("algn")} if own is not None else set())
            x = int(off.get("x"))
            W = SLIDE_W[0]
            if "ctr" in algns:
                grow = min(int(cx * 0.15), x, max(W - x - cx, 0))   # same on both sides
                off.set("x", str(x - grow))
                ext.set("cx", str(cx + 2 * grow))
            elif "r" in algns:
                grow = min(int(cx * 0.3), x)
                off.set("x", str(x - grow))
                ext.set("cx", str(cx + grow))
            else:
                ext.set("cx", str(cx + min(int(cx * 0.3), max(W - x - cx, 0))))
    for attr, val in (("anchor", "t"), ("lIns", "91440"), ("tIns", "45720"), ("rIns", "91440"),
                      ("bIns", "45720"), ("wrap", "square"), ("rtlCol", "0")):
        if body.get(attr) is None:
            body.set(attr, val)
    if not any(body.find(A + t) is not None for t in ("noAutofit", "normAutofit", "spAutoFit")):
        etree.SubElement(body, A + "noAutofit")
    def_ppr = defaults
    def_rpr = def_ppr.find(A + "defRPr") if def_ppr is not None else None
    for para in sp.iter(A + "p"):
        ppr = para.find(A + "pPr")
        if ppr is None:
            ppr = etree.Element(A + "pPr")
            para.insert(0, ppr)
        for attr, val in (("algn", def_ppr.get("algn", "l") if def_ppr is not None else "l"),
                          ("marL", "0"), ("indent", "0")):
            if ppr.get(attr) is None and (own is None or own.get(attr) is None):
                ppr.set(attr, val)
        order = ["lnSpc", "spcBef", "spcAft", "buClrTx", "buClr", "buSzTx", "buSzPct", "buSzPts",
                 "buFontTx", "buFont", "buNone", "buAutoNum", "buChar", "buBlip", "tabLst", "defRPr", "extLst"]

        def ensure(tag, make):
            if ppr.find(A + tag) is not None or (own is not None and own.find(A + tag) is not None):
                return
            el = make()
            idx = order.index(tag)
            pos = 0
            for i, child in enumerate(ppr):
                local = etree.QName(child).localname
                if local in order and order.index(local) < idx:
                    pos = i + 1
            ppr.insert(pos, el)

        def pct(tag, val):
            def make():
                el = etree.Element(A + tag)
                etree.SubElement(el, A + "spcPct", val=val)
                return el
            return make

        def pts(tag):
            def make():
                el = etree.Element(A + tag)
                etree.SubElement(el, A + "spcPts", val="0")
                return el
            return make
        ensure("lnSpc", pct("lnSpc", "100000"))
        ensure("spcBef", pts("spcBef"))
        ensure("spcAft", pts("spcAft"))
        if not any(ppr.find(A + b) is not None or (own is not None and own.find(A + b) is not None)
                   for b in ("buNone", "buAutoNum", "buChar", "buBlip")):
            ensure("buNone", lambda: etree.Element(A + "buNone"))
        for run in list(para.findall(A + "r")) + list(para.findall(A + "fld")) + list(para.findall(A + "endParaRPr")):
            rpr = run if run.tag == A + "endParaRPr" else run.find(A + "rPr")
            if rpr is None:
                rpr = etree.Element(A + "rPr")
                run.insert(0, rpr)
            if def_rpr is not None:
                def owned(attr):
                    return own_r is not None and own_r.get(attr) is not None
                for attr in ("sz", "b", "i", "kern"):
                    if rpr.get(attr) is None and def_rpr.get(attr) is not None and not owned(attr):
                        rpr.set(attr, def_rpr.get(attr))
                for attr in ("b", "i"):
                    if rpr.get(attr) is None and not owned(attr):
                        rpr.set(attr, "0")
                rorder = ["ln", "noFill", "solidFill", "gradFill", "blipFill", "pattFill", "grpFill",
                          "effectLst", "effectDag", "highlight", "uLnTx", "uLn", "uFillTx", "uFill",
                          "latin", "ea", "cs", "sym", "hlinkClick", "hlinkMouseOver", "rtl", "extLst"]
                fills = ("noFill", "solidFill", "gradFill", "blipFill", "pattFill", "grpFill")
                has_fill = any(rpr.find(A + f) is not None or (own_r is not None and own_r.find(A + f) is not None)
                               for f in fills)
                for child in def_rpr:
                    local = etree.QName(child).localname
                    if local == "solidFill" and has_fill:
                        continue
                    if local not in rorder or rpr.find(A + local) is not None or \
                            (own_r is not None and own_r.find(A + local) is not None):
                        continue
                    idx = rorder.index(local)
                    pos = 0
                    for i, c in enumerate(rpr):
                        l2 = etree.QName(c).localname
                        if l2 in rorder and rorder.index(l2) < idx:
                            pos = i + 1
                    rpr.insert(pos, copy.deepcopy(child))


def make_title(sp, defaults):
    explicit_look(sp, defaults)
    nv = sp.find(P + "nvSpPr")
    cnv = nv.find(P + "cNvSpPr")
    if cnv.get("txBox") is not None:
        del cnv.attrib["txBox"]
    nvpr = nv.find(P + "nvPr")
    for old in nvpr.findall(P + "ph"):
        nvpr.remove(old)
    nvpr.insert(0, etree.Element(P + "ph", type="title"))
    nv.find(P + "cNvPr").set("name", "Title")


def next_id(slide):
    ids = [int(e.get("id")) for e in slide.shapes._spTree.iter(P + "cNvPr") if e.get("id", "").isdigit()]
    return max(ids + [1]) + 1


def add_hidden_title(slide, text):
    tree = slide.shapes._spTree
    sp = etree.SubElement(tree, P + "sp")
    tree.remove(sp)
    nv = etree.SubElement(sp, P + "nvSpPr")
    etree.SubElement(nv, P + "cNvPr", id=str(next_id(slide)), name="Title (hidden)", hidden="1")
    c = etree.SubElement(nv, P + "cNvSpPr")
    etree.SubElement(c, A + "spLocks", noGrp="1")
    nvpr = etree.SubElement(nv, P + "nvPr")
    etree.SubElement(nvpr, P + "ph", type="title")
    sppr = etree.SubElement(sp, P + "spPr")
    park(sppr, slide)
    tx = etree.SubElement(sp, P + "txBody")
    etree.SubElement(tx, A + "bodyPr")
    etree.SubElement(tx, A + "lstStyle")
    para = etree.SubElement(tx, A + "p")
    run = etree.SubElement(para, A + "r")
    etree.SubElement(run, A + "rPr", lang="en-US", dirty="0")
    etree.SubElement(run, A + "t").text = text
    small_bottom(sp)
    # right after nvGrpSpPr and grpSpPr, so the title comes first in reading order
    tree.insert(2, sp)


def park(sppr, slide):
    """Place a hidden title just above the slide, where no viewer shows it."""
    prs_part = slide.part.package.presentation_part
    W = prs_part.presentation.slide_width
    H = prs_part.presentation.slide_height
    for old in sppr.findall(A + "xfrm"):
        sppr.remove(old)
    xfrm = etree.Element(A + "xfrm")
    etree.SubElement(xfrm, A + "off", x=str(int(W * 0.05)), y=str(-int(H * 0.55)))
    etree.SubElement(xfrm, A + "ext", cx=str(int(W * 0.9)), cy=str(int(H * 0.5)))
    sppr.insert(0, xfrm)


def small_bottom(sp):
    """Hidden titles: small text anchored at the bottom of a box above the slide, so long text grows upward."""
    body = sp.find(P + "txBody/" + A + "bodyPr")
    body.set("anchor", "b")
    body.set("wrap", "square")
    for child in list(body):
        body.remove(child)
    etree.SubElement(body, A + "noAutofit")
    for rpr in sp.iter(A + "rPr"):
        rpr.set("sz", "1000")


def fill_hidden(sp, text, slide):
    sp.find(".//" + P + "cNvPr").set("hidden", "1")
    sp.find(".//" + P + "cNvPr").set("name", "Title (hidden)")
    park(sp.find(P + "spPr"), slide)
    tx = sp.find(P + "txBody")
    for para in tx.findall(A + "p"):
        tx.remove(para)
    para = etree.SubElement(tx, A + "p")
    run = etree.SubElement(para, A + "r")
    etree.SubElement(run, A + "rPr", lang="en-US", dirty="0")
    etree.SubElement(run, A + "t").text = text
    small_bottom(sp)


def replace_in_para(para, old, new):
    runs = para.findall(A + "r")
    text = "".join(r.findtext(A + "t") or "" for r in runs)
    if old not in text:
        return False
    text = text.replace(old, new)
    runs[0].find(A + "t").text = text
    for r in runs[1:]:
        para.remove(r)
    return True


def replace_text(slide, old, new):
    n = 0
    for para in slide.shapes._spTree.iter(A + "p"):
        if replace_in_para(para, old, new):
            n += 1
    return n


def fit_on_slide(shape, W, H):
    """Bring a shape back onto the slide.

    A text shape that hangs over the right or bottom edge is made narrower or
    shorter, so its text stays where it is (unless it wraps, in which case it
    is moved left instead). Tables and groups are moved. A shape above or left
    of the slide is moved in.
    """
    l, t, w, h = shape.left, shape.top, shape.width, shape.height
    tol_x, tol_y = int(W * 0.01), int(H * 0.01)
    sp = shape.element
    is_text = sp.tag == P + "sp"
    body = sp.find(P + "txBody/" + A + "bodyPr") if is_text else None
    no_wrap = body is not None and body.get("wrap") == "none"
    changed = False
    if l < -tol_x:
        shape.left = 0
        changed = True
    elif l + w > W + tol_x:
        if is_text and (no_wrap or w > W):
            shape.width = max(W - l, int(W * 0.1))
        else:
            shape.left = max(W - w, 0)
        changed = True
    if t < -tol_y:
        shape.top = 0
        changed = True
    elif t + h > H + tol_y:
        if is_text:
            shape.height = max(H - t, int(H * 0.05))
        else:
            shape.top = max(H - h, 0)
        changed = True
    return changed


_KEYS = {}


def key_titles(pptx_name):
    """Titles of key slides (content/key-slides.json), by slide number."""
    if not _KEYS:
        data = json.loads((ROOT / "content" / "key-slides.json").read_text(encoding="utf-8"))
        for entry in data["decks"].values():
            name = Path(entry["pptx"]).name
            _KEYS.setdefault(name, {}).update({s["number"]: s["title"] for s in entry["slides"]})
    return _KEYS.get(pptx_name, {})


SLIDE_W = [0]


def fix_deck(path, report):
    prs = Presentation(path)
    W, H = prs.slide_width, prs.slide_height
    SLIDE_W[0] = W
    defaults = prs.part._element.find(P + "defaultTextStyle/" + A + "lvl1pPr")
    deck = path.name
    is_window = deck.startswith("06_Window_Functions")
    log = report.setdefault(deck, {"titles_from_heading": [], "titles_hidden": [], "titles_filled": [],
                                   "moved": [], "links": [], "text": [], "removed": []})
    prev_title = ""
    topic = ""
    for n, slide in enumerate(prs.slides, 1):
        for shape in slide.shapes:
            if shape.name == "DBMS-F26 topic" and shape.has_text_frame:
                topic = shape.text_frame.text.strip()

        # --- text and links ---
        if is_window:
            for sn, old, new in WINDOW_TEXT:
                if sn == n and replace_text(slide, old, new):
                    log["text"].append([n, old, new])
            if n in WINDOW_CURLY_QUOTES:
                for t in slide.shapes._spTree.iter(A + "t"):
                    if t.text and "’" in t.text:
                        t.text = t.text.replace("’", "'")
                log["text"].append([n, "curly quotes in SQL", "straight quotes"])
            for sn, text in WINDOW_DELETE_TEXT:
                if sn == n:
                    for shape in list(slide.shapes):
                        if shape.has_text_frame and shape.text_frame.text.strip() == text:
                            shape.element.getparent().remove(shape.element)
                            log["removed"].append([n, text])
            if n <= 85:
                for shape in list(slide.shapes):
                    if shape.has_text_frame and re.fullmatch(r"\d+ / 85", shape.text_frame.text.strip()):
                        log["removed"].append([n, shape.text_frame.text.strip()])
                        shape.element.getparent().remove(shape.element)
            if replace_text(slide, FOOTER_OLD, FOOTER_NEW):
                pass
        for old, new in LINKS.items():
            if replace_text(slide, old, new):
                log["text"].append([n, old, new])
        if replace_text(slide, "https://" + MYSQL_80, "https://" + MYSQL_84) or \
                replace_text(slide, "http://" + MYSQL_80, "https://" + MYSQL_84):
            log["text"].append([n, MYSQL_80, MYSQL_84])
        for rel in list(slide.part.rels.values()):
            if not rel.reltype.endswith("/hyperlink"):
                continue
            target = rel._target if isinstance(rel._target, str) else None
            if target is None:
                continue
            new = LINKS.get(target)
            if new is None and MYSQL_80 in target:
                new = target.replace(MYSQL_80, MYSQL_84).replace("http://", "https://")
            if new:
                rel._target = new
                log["links"].append([n, target, new])
            elif DEAD_RELATIVE.match(target):
                for h in list(slide.shapes._spTree.iter(A + "hlinkClick")):
                    if h.get("{%s}id" % NS["r"]) == rel.rId:
                        h.getparent().remove(h)
                log["links"].append([n, target, "link removed (file does not exist)"])

        # --- off-slide shapes ---
        for shape in list(slide.shapes):
            sp = shape.element
            if shape.left is None or shape.width is None or excluded(sp):
                continue
            fully_off = (shape.left + shape.width <= 0 or shape.top + shape.height <= 0
                         or shape.left >= W or shape.top >= H)
            if fully_off and ph_type(sp) == "sldNum":
                sp.getparent().remove(sp)
                log["removed"].append([n, "slide number placeholder off the slide"])
                continue
            if ph_type(sp) in ("title", "ctrTitle"):
                continue   # titles that sit a little past the edge are part of the layout
            kind = sp.tag.split("}")[1]
            text_bearing = (kind in ("graphicFrame", "grpSp") or
                            (kind == "sp" and shape_text(sp) and is_plain_box(sp)))
            if not text_bearing:
                continue
            if fit_on_slide(shape, W, H):
                log["moved"].append([n, shape.name])
        # off-slide slide numbers are excluded() above; handle them here
        for shape in list(slide.shapes):
            sp = shape.element
            if ph_type(sp) == "sldNum" and shape.left is not None and (
                    shape.left >= W or shape.top >= H or shape.left + shape.width <= 0 or shape.top + shape.height <= 0):
                sp.getparent().remove(sp)
                log["removed"].append([n, "slide number placeholder off the slide"])

        # --- titles ---
        current = title_of(slide)
        if not current:
            title_ph = slide.shapes.title
            heading = heading_candidate(slide, H)
            if heading is not None:
                if title_ph is not None:
                    title_ph.element.getparent().remove(title_ph.element)
                text = clean(shape_text(heading.element))
                make_title(heading.element, defaults)
                log["titles_from_heading"].append([n, text])
                current = text
            else:
                key = key_titles(path.name).get(n)
                base = prev_title or topic or "Slide"
                already = re.search(r"(\(continued\)|\bcontinued|\(cont[’']d\.?\))\s*$", base, re.I)
                text = base if (already or not prev_title) else base + " (continued)"
                if key:
                    text = key   # a key slide keeps the title it is listed under
                if title_ph is not None:
                    fill_hidden(title_ph.element, text, slide)
                    log["titles_filled"].append([n, text])
                else:
                    add_hidden_title(slide, text)
                    log["titles_hidden"].append([n, text])
                current = text
        prev_title = current
    prs.save(path)
    return log


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", default=None)
    ap.add_argument("decks", nargs="*")
    a = ap.parse_args(argv)
    paths = [Path(d) for d in a.decks] or sorted((ROOT / "decks").glob("*.pptx"))
    report = {}
    for path in paths:
        log = fix_deck(path, report)
        print("{}: {} headings made titles, {} hidden titles, {} empty titles filled, {} shapes moved, "
              "{} links, {} text edits, {} removed".format(
                  path.name, len(log["titles_from_heading"]), len(log["titles_hidden"]),
                  len(log["titles_filled"]), len(log["moved"]), len(log["links"]),
                  len(log["text"]), len(log["removed"])))
    if a.report:
        Path(a.report).write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
