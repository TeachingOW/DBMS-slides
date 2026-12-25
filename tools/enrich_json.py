#!/usr/bin/env python3
"""Add the formatting that PowerPoint inherits to the web slides (content/decks-json).

The web viewer (lectures/library/viewer.js) draws each slide from its JSON. The JSON
only holds what is written on the slide itself, so anything a slide inherits from its
layout, master, theme, shape style or table style was lost: bullets, default font
sizes and fonts, connector colours and arrowheads, table cell fills and text sizes.

This tool reads each lecture deck in decks/ and adds, without changing anything else:
- rich_paragraphs[i].resolved: bullet, margins, spacing, alignment, size, colour, font
- block.resolved_box: anchor, insets, wrap, autofit (with PowerPoint's own font scale)
- block.resolved_shape: line colour/width/dash/arrowheads and fill from the shape style
- table blocks: block.cells, one entry per cell with fill, borders, margins and paragraphs

Run it after any tool that rewrites the JSON (sync_json.py, remove_activity.py):
    python3 tools/enrich_json.py            # every lecture deck
    python3 tools/enrich_json.py lecture-02-sql
"""

import copy
import json
import posixpath
import sys
import zipfile
from pathlib import Path

from lxml import etree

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
    "lecture-16-cloud-databases": "16_Cloud_Databases.pptx", "lecture-17-etl": "17_ETL.pptx",
}
NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
}
A = "{%s}" % NS["a"]
COLOR_TAGS = ("srgbClr", "schemeClr", "sysClr", "prstClr", "scrgbClr", "hslClr")
MOD_TAGS = ("lumMod", "lumOff", "alpha", "shade", "tint")
MEDIUM_STYLE_2_ACCENT_1 = "{5C22544A-7EE6-4342-B048-85BDC9FD1C3A}"


def local(el):
    return etree.QName(el).localname


def x(el, path):
    return el.xpath(path, namespaces=NS) if el is not None else []


def first(el, path):
    found = x(el, path)
    return found[0] if found else None


class Package:
    def __init__(self, path):
        self.zip = zipfile.ZipFile(path)
        self.cache = {}

    def xml(self, part):
        if part not in self.cache:
            self.cache[part] = etree.fromstring(self.zip.read(part)) if part in self.zip.namelist() else None
        return self.cache[part]

    def rels(self, part):
        folder, name = posixpath.split(part)
        rel_part = posixpath.join(folder, "_rels", name + ".rels")
        root = self.xml(rel_part)
        out = {}
        for rel in x(root, "rel:Relationship"):
            target = rel.get("Target")
            if rel.get("TargetMode") == "External":
                continue
            out[rel.get("Id")] = (rel.get("Type").rsplit("/", 1)[-1], posixpath.normpath(posixpath.join(folder, target)))
        return out

    def rel_of_type(self, part, kind):
        for rel_kind, target in self.rels(part).values():
            if rel_kind == kind:
                return target
        return None


# ---------- colours -------------------------------------------------------------

def color_of(el, ph_color=None):
    """Return a JSON colour dict for the first colour child of el (or el itself)."""
    if el is None:
        return None
    node = el if local(el) in COLOR_TAGS else next((c for c in el if local(c) in COLOR_TAGS), None)
    if node is None:
        return None
    tag = local(node)
    if tag == "schemeClr" and node.get("val") == "phClr":
        if ph_color is None:
            return None
        out = copy.deepcopy(ph_color)
    elif tag == "sysClr":
        out = {"type": "srgbClr", "value": node.get("lastClr") or ("000000" if node.get("val") == "windowText" else "FFFFFF")}
    elif tag in ("srgbClr", "schemeClr", "prstClr"):
        out = {"type": tag, "value": node.get("val")}
    else:
        return None
    for mod in node:
        if local(mod) in MOD_TAGS and mod.get("val") is not None:
            out[local(mod)] = int(mod.get("val"))
    return out


def fill_of(sppr, ph_color=None):
    """'none', a colour dict, or None when spPr says nothing about the fill."""
    if sppr is None:
        return None
    for child in sppr:
        tag = local(child)
        if tag == "noFill":
            return "none"
        if tag == "solidFill":
            return color_of(child, ph_color)
        if tag == "gradFill":
            stops = x(child, "a:gsLst/a:gs")
            if stops:
                mid = stops[len(stops) // 2]
                return color_of(mid, ph_color)
        if tag == "pattFill":
            return color_of(first(child, "a:fgClr"), ph_color)
        if tag == "blipFill":
            return "none"
    return None


# ---------- theme ----------------------------------------------------------------

class Theme:
    def __init__(self, root):
        self.root = root
        self.major = (first(root, ".//a:majorFont/a:latin") if root is not None else None)
        self.minor = (first(root, ".//a:minorFont/a:latin") if root is not None else None)
        self.major = self.major.get("typeface") if self.major is not None else "Calibri Light"
        self.minor = self.minor.get("typeface") if self.minor is not None else "Calibri"
        self.lines = x(root, ".//a:fmtScheme/a:lnStyleLst/a:ln")
        self.fills = x(root, ".//a:fmtScheme/a:fillStyleLst/*")

    def font(self, typeface):
        if not typeface:
            return None
        if typeface.startswith("+mj"):
            return self.major
        if typeface.startswith("+mn"):
            return self.minor
        return typeface

    def line_style(self, idx, color):
        idx = int(idx or 0)
        if idx <= 0 or idx > len(self.lines):
            return None
        ln = self.lines[idx - 1]
        out = {"width_emu": int(ln.get("w") or 9525)}
        fill = fill_of(ln, color)
        out["color"] = None if fill == "none" else fill
        dash = first(ln, "a:prstDash")
        if dash is not None:
            out["dash"] = dash.get("val")
        return out

    def fill_style(self, idx, color):
        idx = int(idx or 0)
        if idx >= 1000:
            idx -= 1000
        if idx <= 0 or idx > len(self.fills):
            return None
        node = self.fills[idx - 1]
        if local(node) == "noFill":
            return "none"
        if local(node) == "solidFill":
            return color_of(node, color) or color
        return color


# ---------- paragraph properties --------------------------------------------------

def ppr_props(ppr, theme):
    """Properties set by one a:pPr / a:lvlNpPr element."""
    if ppr is None:
        return {}
    out = {}
    for key in ("marL", "indent"):
        if ppr.get(key) is not None:
            out[key] = int(ppr.get(key))
    if ppr.get("algn"):
        out["algn"] = ppr.get("algn")
    for key in ("lnSpc", "spcBef", "spcAft"):
        node = first(ppr, "a:" + key)
        if node is not None:
            pct, pts = first(node, "a:spcPct"), first(node, "a:spcPts")
            if pct is not None:
                out[key] = {"spcPct": int(pct.get("val"))}
            elif pts is not None:
                out[key] = {"spcPts": int(pts.get("val"))}
    for child in ppr:
        tag = local(child)
        if tag == "buNone":
            out["bullet"] = {"type": "none"}
        elif tag == "buChar":
            out["bullet"] = {"type": "char", "char": child.get("char", "•")}
        elif tag == "buAutoNum":
            out["bullet"] = {"type": "number", "scheme": child.get("type", "arabicPeriod"), "start_at": int(child.get("startAt") or 1)}
        elif tag == "buBlip":
            out["bullet"] = {"type": "char", "char": "•"}
        elif tag == "buFont":
            out["bu_font"] = theme.font(child.get("typeface"))
        elif tag == "buFontTx":
            out["bu_font"] = None
        elif tag == "buClr":
            out["bu_color"] = color_of(child)
        elif tag == "buClrTx":
            out["bu_color"] = None
        elif tag == "buSzPct":
            out["bu_size_pct"] = int(child.get("val"))
        elif tag == "buSzTx":
            out["bu_size_pct"] = None
    out.update(rpr_props(first(ppr, "a:defRPr"), theme))
    return out


def rpr_props(rpr, theme):
    if rpr is None:
        return {}
    out = {}
    if rpr.get("sz"):
        out["sz"] = int(rpr.get("sz"))
    for key, name in (("b", "bold"), ("i", "italic")):
        if rpr.get(key) is not None:
            out[name] = rpr.get(key) in ("1", "true")
    fill = first(rpr, "a:solidFill")
    if fill is not None and color_of(fill):
        out["color"] = color_of(fill)
    latin = first(rpr, "a:latin")
    if latin is not None and latin.get("typeface"):
        out["font"] = theme.font(latin.get("typeface"))
    return out


def merge(*layers):
    out = {}
    for layer in layers:
        for key, value in (layer or {}).items():
            out[key] = value
    return out


def lvl(lst, level):
    return first(lst, "a:lvl%dpPr" % (level + 1)) if lst is not None else None


# ---------- placeholders ------------------------------------------------------------

def ph_info(el):
    ph = first(el, "./*[1]/p:nvPr/p:ph")
    if ph is None:
        return None
    return {"type": ph.get("type") or "obj", "idx": ph.get("idx")}


def find_placeholder(tree, info, by_type_only=False):
    if tree is None or info is None:
        return None
    candidates = []
    for el in x(tree, ".//p:cSld/p:spTree//*[p:nvSpPr or p:nvPicPr or p:nvGraphicFramePr]"):
        other = ph_info(el)
        if other:
            candidates.append((el, other))
    if not by_type_only and info.get("idx") is not None:
        for el, other in candidates:
            if other.get("idx") == info["idx"]:
                return el
    group = {"title": "title", "ctrTitle": "title", "body": "body", "obj": "body", "subTitle": "body"}
    for el, other in candidates:
        if other["type"] == info["type"]:
            return el
    wanted = group.get(info["type"])
    for el, other in candidates:
        if wanted and group.get(other["type"]) == wanted:
            return el
    return None


def master_style(master, info):
    if info is None:
        return None
    styles = first(master, "p:txStyles")
    if info["type"] in ("title", "ctrTitle"):
        return first(styles, "p:titleStyle")
    if info["type"] in ("body", "obj", "subTitle", "tbl", "chart", "dgm", "media", "clipArt", "pic"):
        return first(styles, "p:bodyStyle")
    return first(styles, "p:otherStyle")


def bodypr_props(bodypr):
    if bodypr is None:
        return {}
    out = {}
    for key in ("anchor", "lIns", "rIns", "tIns", "bIns", "wrap", "vert", "anchorCtr"):
        if bodypr.get(key) is not None:
            value = bodypr.get(key)
            out[key] = int(value) if key.endswith("Ins") else value
    for child in bodypr:
        tag = local(child)
        if tag == "normAutofit":
            out["auto_fit"] = "normAutofit"
            out["font_scale"] = int(child.get("fontScale") or 100000)
            out["line_reduction"] = int(child.get("lnSpcReduction") or 0)
        elif tag in ("spAutoFit", "noAutofit"):
            out["auto_fit"] = tag
            out.pop("font_scale", None)
            out.pop("line_reduction", None)
    return out


# ---------- shapes ----------------------------------------------------------------------

def shape_style(el, theme, sppr):
    """Line, fill and text colour of a shape, after its p:style references."""
    style = first(el, "p:style")
    out = {}
    ln = first(sppr, "a:ln")
    line = {}
    from_style = None
    if style is not None:
        ref = first(style, "a:lnRef")
        if ref is not None:
            from_style = theme.line_style(ref.get("idx"), color_of(ref))
    if from_style:
        line.update({k: v for k, v in from_style.items() if v is not None})
        if from_style.get("color") is None:
            line["color"] = None
    if ln is not None:
        if ln.get("w") is not None:
            line["width_emu"] = int(ln.get("w"))
        explicit = fill_of(ln)
        if explicit == "none":
            line["color"] = "none"
        elif explicit:
            line["color"] = explicit
        dash = first(ln, "a:prstDash")
        if dash is not None:
            line["dash"] = dash.get("val")
        for end in ("headEnd", "tailEnd"):
            node = first(ln, "a:" + end)
            if node is not None and node.get("type") not in (None, "none"):
                line[end] = {"type": node.get("type"), "w": node.get("w") or "med", "len": node.get("len") or "med"}
    if line:
        out["line"] = line
    explicit_fill = fill_of(sppr)
    if explicit_fill is None and style is not None:
        ref = first(style, "a:fillRef")
        if ref is not None:
            explicit_fill = theme.fill_style(ref.get("idx"), color_of(ref))
    if explicit_fill is not None:
        out["fill"] = explicit_fill
    if style is not None:
        font_ref = first(style, "a:fontRef")
        if font_ref is not None and color_of(font_ref):
            out["font_color"] = color_of(font_ref)
    return out


# ---------- tables ----------------------------------------------------------------------

def table_style(pkg, pres_part, style_id):
    part = pkg.rel_of_type(pres_part, "tableStyles")
    root = pkg.xml(part) if part else None
    for node in x(root, "a:tblStyle"):
        if node.get("styleId") == style_id:
            return node
    return None


def tc_style_props(region, theme):
    """Fill, borders and text of one table style region (firstRow, band1H, ...)."""
    if region is None:
        return {}
    out = {}
    tx = first(region, "a:tcTxStyle")
    if tx is not None:
        if tx.get("b") is not None:
            out["bold"] = tx.get("b") == "on"
        if tx.get("i") is not None:
            out["italic"] = tx.get("i") == "on"
        col = color_of(tx) or color_of(first(tx, "a:fontRef"))
        if col:
            out["color"] = col
    tc = first(region, "a:tcStyle")
    if tc is not None:
        fill = first(tc, "a:fill")
        if fill is not None:
            value = fill_of(fill)
            if value is not None:
                out["fill"] = value
        ref = first(tc, "a:fillRef")
        if ref is not None:
            out["fill"] = theme.fill_style(ref.get("idx"), color_of(ref)) or "none"
        borders = {}
        for side in ("left", "right", "top", "bottom", "insideH", "insideV"):
            node = first(tc, "a:tcBdr/a:" + side)
            if node is None:
                continue
            ln = first(node, "a:ln")
            if ln is not None:
                col = fill_of(ln)
                borders[side] = "none" if col in (None, "none") else {"color": col, "width_emu": int(ln.get("w") or 12700)}
            ref = first(node, "a:lnRef")
            if ref is not None:
                style = theme.line_style(ref.get("idx"), color_of(ref))
                borders[side] = style if style and style.get("color") else "none"
        if borders:
            out["borders"] = borders
    return out


def builtin_medium_2():
    accent = {"type": "schemeClr", "value": "accent1"}
    white = {"type": "schemeClr", "value": "lt1"}
    border = {"color": white, "width_emu": 12700}
    whole = {"fill": dict(accent, tint=20000), "borders": {s: border for s in ("left", "right", "top", "bottom", "insideH", "insideV")}, "color": {"type": "schemeClr", "value": "dk1"}}
    return {"wholeTbl": whole, "band1H": {"fill": dict(accent, tint=40000)}, "band1V": {"fill": dict(accent, tint=40000)},
            "firstRow": {"fill": accent, "bold": True, "color": white, "borders": {"bottom": {"color": white, "width_emu": 38100}}},
            "lastRow": {"fill": accent, "bold": True, "color": white}, "firstCol": {"fill": accent, "bold": True, "color": white},
            "lastCol": {"fill": accent, "bold": True, "color": white}}


def table_cells(pkg, pres_part, frame, theme, default_text):
    tbl = first(frame, ".//a:tbl")
    if tbl is None:
        return None, None
    tblpr = first(tbl, "a:tblPr")
    flags = {k: (tblpr.get(k) in ("1", "true")) if tblpr is not None else False for k in ("firstRow", "lastRow", "firstCol", "lastCol", "bandRow", "bandCol")}
    style_id = first(tblpr, "a:tableStyleId")
    style_id = style_id.text if style_id is not None else None
    node = table_style(pkg, pres_part, style_id) if style_id else None
    if node is not None:
        regions = {local(r): tc_style_props(r, theme) for r in node}
    elif style_id in (None, MEDIUM_STYLE_2_ACCENT_1) and style_id is not None:
        regions = builtin_medium_2()
    else:
        regions = {}
    rows = x(tbl, "a:tr")
    widths = [int(g.get("w")) for g in x(tbl, "a:tblGrid/a:gridCol")]
    heights = [int(r.get("h")) for r in rows]
    n_rows, n_cols = len(rows), len(widths)
    cells = []
    for r, row in enumerate(rows):
        out_row = []
        for c, tc in enumerate(x(row, "a:tc")):
            order = ["wholeTbl"]
            if flags["bandRow"]:
                body_r = r - (1 if flags["firstRow"] else 0)
                if not (flags["firstRow"] and r == 0) and not (flags["lastRow"] and r == n_rows - 1):
                    order.append("band1H" if body_r % 2 == 0 else "band2H")
            if flags["bandCol"]:
                body_c = c - (1 if flags["firstCol"] else 0)
                order.append("band1V" if body_c % 2 == 0 else "band2V")
            if flags["firstCol"] and c == 0:
                order.append("firstCol")
            if flags["lastCol"] and c == n_cols - 1:
                order.append("lastCol")
            if flags["lastRow"] and r == n_rows - 1:
                order.append("lastRow")
            if flags["firstRow"] and r == 0:
                order.append("firstRow")
            look = {}
            borders = {}
            for name in order:
                region = regions.get(name) or {}
                for key in ("fill", "bold", "italic", "color"):
                    if key in region:
                        look[key] = region[key]
                for side, value in (region.get("borders") or {}).items():
                    borders[side] = value
            # Inside borders become the shared edges of inner cells.
            edge = {"left": "left" if c == 0 else "insideV", "right": "right" if c == n_cols - 1 else "insideV",
                    "top": "top" if r == 0 else "insideH", "bottom": "bottom" if r == n_rows - 1 else "insideH"}
            cell_borders = {side: borders.get(source) or borders.get(side) for side, source in edge.items()}
            tcpr = first(tc, "a:tcPr")
            if tcpr is not None:
                explicit = fill_of(tcpr)
                if explicit is not None:
                    look["fill"] = explicit
                for side, tag in (("left", "lnL"), ("right", "lnR"), ("top", "lnT"), ("bottom", "lnB")):
                    ln = first(tcpr, "a:" + tag)
                    if ln is not None:
                        col = fill_of(ln)
                        if col == "none":
                            cell_borders[side] = "none"
                        elif col:
                            cell_borders[side] = {"color": col, "width_emu": int(ln.get("w") or 12700)}
            margins = {k: int(tcpr.get(k)) if tcpr is not None and tcpr.get(k) else d
                       for k, d in (("marL", 91440), ("marR", 91440), ("marT", 45720), ("marB", 45720))}
            text_layer = {k: look[k] for k in ("bold", "italic", "color") if k in look}
            paragraphs = []
            body = first(tc, "a:txBody")
            lst = first(body, "a:lstStyle")
            for p in x(body, "a:p"):
                ppr = first(p, "a:pPr")
                level = int(ppr.get("lvl") or 0) if ppr is not None else 0
                props = merge(default_text(level), text_layer, ppr_props(lvl(lst, level), theme), ppr_props(ppr, theme))
                runs = []
                for run in p:
                    if local(run) in ("r", "fld"):
                        t = first(run, "a:t")
                        runs.append({"text": t.text or "" if t is not None else "", "style": rpr_props(first(run, "a:rPr"), theme),
                                     "underline": (first(run, "a:rPr") is not None and first(run, "a:rPr").get("u") not in (None, "none"))})
                    elif local(run) == "br":
                        runs.append({"text": "\n", "style": {}})
                end = first(p, "a:endParaRPr")
                if not runs and end is not None and end.get("sz"):
                    props["sz"] = int(end.get("sz"))
                paragraphs.append({"runs": runs, "resolved": props})
            cell = {"paragraphs": paragraphs, "fill": look.get("fill"), "borders": cell_borders, "margins": margins,
                    "anchor": (tcpr.get("anchor") if tcpr is not None else None) or "t"}
            for key in ("gridSpan", "rowSpan"):
                if tc.get(key):
                    cell[key] = int(tc.get(key))
            for key in ("hMerge", "vMerge"):
                if tc.get(key) in ("1", "true"):
                    cell[key] = True
            out_row.append(cell)
        cells.append(out_row)
    return cells, {"column_widths_emu": widths, "row_heights_emu": heights}


# ---------- slides --------------------------------------------------------------------------

def enrich_deck(name, pptx):
    jpath = ROOT / "content" / "decks-json" / f"{name}.json"
    deck = json.loads(jpath.read_text(encoding="utf-8"))
    pkg = Package(pptx)
    pres_part = "ppt/presentation.xml"
    pres = pkg.xml(pres_part)
    default_style = first(pres, "p:defaultTextStyle")
    theme_cache = {}
    changed = {"paragraphs": 0, "shapes": 0, "tables": 0, "mismatch": 0}

    def theme_for(master_part):
        if master_part not in theme_cache:
            theme_cache[master_part] = Theme(pkg.xml(pkg.rel_of_type(master_part, "theme")))
        return theme_cache[master_part]

    rels = pkg.rels(pres_part)
    order = [rels[s.get("{%s}id" % NS["r"])][1] for s in x(pres, "p:sldIdLst/p:sldId")]
    if len(order) != len(deck["slides"]):
        raise SystemExit(f"{name}: {len(order)} slides in the PowerPoint, {len(deck['slides'])} in the JSON")
    fonts = None
    for slide, part in zip(deck["slides"], order):
        if slide.get("source_part") != part:
            changed["source_part"] = changed.get("source_part", 0) + 1
            slide["source_part"] = part
        authored = (slide.get("review") or {}).get("status") == "authored"
        root = pkg.xml(part) if part else None
        if root is None:
            continue
        layout_part = pkg.rel_of_type(part, "slideLayout")
        master_part = pkg.rel_of_type(layout_part, "slideMaster")
        layout, master = pkg.xml(layout_part), pkg.xml(master_part)
        theme = theme_for(master_part)
        fonts = fonts or {"major": theme.major, "minor": theme.minor}
        by_id = {}
        for el in x(root, ".//p:cSld/p:spTree//*[p:nvSpPr or p:nvCxnSpPr or p:nvPicPr or p:nvGraphicFramePr or p:nvGrpSpPr]"):
            c_nv = first(el, "./*[1]/p:cNvPr")
            if c_nv is not None:
                by_id.setdefault(c_nv.get("id"), el)  # mc:Choice before mc:Fallback

        def default_text(level, info=None, lp=None, mp=None):
            layers = [ppr_props(lvl(first(default_style, "."), level), theme)]
            if info is not None:
                layers.append(ppr_props(lvl(master_style(master, info), level), theme))
            for holder in (mp, lp):
                if holder is not None:
                    layers.append(ppr_props(lvl(first(holder, "p:txBody/a:lstStyle"), level), theme))
            return merge(*layers)

        def visit(block):
            el = by_id.get(str(block.get("shape_id")))
            for child in block.get("children") or []:
                visit(child)
            if el is None:
                return
            sppr = first(el, "p:spPr")
            info = ph_info(el)
            lp = find_placeholder(layout, info) if info else None
            mp = find_placeholder(master, info, by_type_only=True) if info else None
            if local(el) in ("sp", "cxnSp"):
                look = shape_style(el, theme, sppr)
                if look:
                    block["resolved_shape"] = look
                    changed["shapes"] += 1
            if local(el) == "graphicFrame":
                cells, grid = table_cells(pkg, pres_part, el, theme, lambda level: default_text(level))
                if cells:
                    block["cells"] = cells
                    block.update(grid)
                    changed["tables"] += 1
                return
            body = first(el, "p:txBody")
            if body is None:
                return
            box = merge(bodypr_props(first(mp, "p:txBody/a:bodyPr")), bodypr_props(first(lp, "p:txBody/a:bodyPr")), bodypr_props(first(body, "a:bodyPr")))
            if box:
                block["resolved_box"] = box
            paragraphs = x(body, "a:p")
            rich = block.get("rich_paragraphs") or []
            pairs = list(zip(paragraphs, rich))
            if len(rich) != len(paragraphs):
                # Line breaks and edits can split or join paragraphs: pair them by text, in order.
                changed["mismatch"] += 1
                pairs, start = [], 0
                texts = ["".join(t for t in p.itertext()).strip() for p in paragraphs]
                for target in rich:
                    want = (target.get("text") or "").strip()
                    for k in range(start, len(paragraphs)):
                        if texts[k] == want or (want and texts[k].replace("\v", "") == want.replace("\v", "")):
                            pairs.append((paragraphs[k], target))
                            start = k + 1
                            break
            lst = first(body, "a:lstStyle")
            font_color = (block.get("resolved_shape") or {}).get("font_color")
            for p, target in pairs:
                ppr = first(p, "a:pPr")
                level = int(ppr.get("lvl") or 0) if ppr is not None else 0
                layers = [default_text(level, info if info else None, lp, mp)]
                if font_color and not info:
                    layers.append({"color": font_color})
                layers += [ppr_props(lvl(lst, level), theme), ppr_props(ppr, theme)]
                props = merge(*layers)
                end = first(p, "a:endParaRPr")
                if not x(p, "a:r|a:fld") and end is not None and end.get("sz"):
                    props["sz"] = int(end.get("sz"))
                props.setdefault("bullet", {"type": "none"})
                props.setdefault("sz", 1800)
                target["resolved"] = props
                fonts_in_runs = [rpr_props(first(r, "a:rPr"), theme).get("font") for r in x(p, "a:r|a:fld")]
                runs = target.get("runs") or []
                if authored and len(runs) == len(fonts_in_runs):
                    # Slides written by tools/build_overview_decks.py style their text in each shape's own list
                    # style, which `resolved` already holds. The converter fills run styles from the master's
                    # title style instead (the shapes are title placeholders), so keep only what the run sets itself.
                    for run, r in zip(runs, x(p, "a:r|a:fld")):
                        rpr, style = first(r, "a:rPr"), run.get("style") or {}
                        own = set()
                        if rpr is not None:
                            own |= {"sz"} if rpr.get("sz") else set()
                            own |= {"b", "bold"} if rpr.get("b") is not None else set()
                            own |= {"i", "italic"} if rpr.get("i") is not None else set()
                            own |= {"color"} if first(rpr, "a:solidFill") is not None else set()
                            own |= {"font", "font_resolved"} if first(rpr, "a:latin") is not None else set()
                        for key in ("sz", "b", "bold", "i", "italic", "color", "font", "font_resolved"):
                            if key not in own:
                                style.pop(key, None)
                if len(runs) == len(fonts_in_runs):
                    for run, font in zip(runs, fonts_in_runs):
                        if font:
                            run.setdefault("style", {})["font_resolved"] = font
                changed["paragraphs"] += 1

        for block in slide.get("content") or []:
            visit(block)
    if fonts:
        deck["theme_fonts"] = fonts
    jpath.write_text(json.dumps(deck, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return changed


def main(argv):
    names = argv[1:] or list(DECKS)
    for name in names:
        pptx = ROOT / "decks" / DECKS[name]
        print(name, enrich_deck(name, pptx))


if __name__ == "__main__":
    main(sys.argv)
