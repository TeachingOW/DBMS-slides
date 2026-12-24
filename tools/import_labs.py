#!/usr/bin/env python3
"""Copy the DBMS labs into this repository so they publish on its Pages site with the slides.

Sources (local clones, passed as arguments):
  --f26 <DBMS-F26 clone>          labs/** and docs/** pages (JSON pages drawn by runtime/site.js)
  --sql-labs <DBMS-SQL-Labs clone> the older SQL lab site (plain HTML) and its .sql files

Result:
  labs/...             the DBMS-F26 lab pages, at the same paths as on DBMS-F26
  docs/...             the two DBMS-F26 help pages that the labs link to
  labs/index.html      a page that lists every lab
  sql-labs/...         the DBMS-SQL-Labs site
Then it points the decks (PowerPoint and web JSON) at the new addresses.

Answer keys stay out of this public repository: every collapsible "Solution" / "answers"
block is replaced by a short note, and solution files (*_sol*) and old backups are not copied.

Usage: python3 tools/import_labs.py --f26 ../dbms-f26 --sql-labs ../DBMS-SQL-Labs
"""
import argparse
import json
import re
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://teachingow.github.io/DBMS-slides/"
REWRITES = [
    ("https://raw.githubusercontent.com/TeachingOW/DBMS-SQL-Labs/refs/heads/main/", SITE + "sql-labs/"),
    ("https://raw.githubusercontent.com/TeachingOW/DBMS-SQL-Labs/main/", SITE + "sql-labs/"),
    ("https://teachingow.github.io/DBMS-SQL-Labs/", SITE + "sql-labs/"),
    ("https://teachingow.github.io/DBMS-F26/labs/", SITE + "labs/"),
]
SOLUTION = re.compile(r"solution|answer|suggested core choices", re.I)
HIDDEN_NOTE = "The solution is not published here; your instructor shares it after the lab."
SQL_LABS_SKIP = {"labs/archive", "reports", "templates", "scripts", ".git", ".github"}
F26_PAGE_LINKS = {  # site pages of DBMS-F26 that are not copied
    "../../index.html": "../index.html", "../../materials.html": "../index.html",
    "../../course-map.html": "../index.html", "../../course-plan.html": "../index.html",
    "../../mongodb.html": "../../lectures/library/14_MongoDB/index.html",
}


def text_of(node):
    return node if isinstance(node, str) else "".join(text_of(c) for c in node.get("children", []))


def strip_json_solutions(node, removed):
    """Replace <details> blocks whose summary names a solution or answers."""
    if not isinstance(node, dict):
        return node
    if node.get("tag") == "details":
        summary = next((c for c in node.get("children", []) if isinstance(c, dict) and c.get("tag") == "summary"), None)
        if summary is not None and SOLUTION.search(text_of(summary)):
            removed.append(text_of(summary).strip())
            return {"tag": "p", "attrs": {"class": "solution-note"}, "children": [HIDDEN_NOTE]}
    children, skip_next = [], False
    kids = node.get("children", [])
    for i, child in enumerate(kids):
        if skip_next:
            if isinstance(child, str) and not child.strip():
                continue
            skip_next = False
            if isinstance(child, dict) and child.get("tag") == "details":
                continue
        # A stray <summary>Solution</summary> placed just before its <details>.
        if isinstance(child, dict) and child.get("tag") == "summary" and SOLUTION.search(text_of(child)):
            removed.append(text_of(child).strip())
            children.append({"tag": "p", "attrs": {"class": "solution-note"}, "children": [HIDDEN_NOTE]})
            skip_next = True
            continue
        children.append(strip_json_solutions(child, removed))
    node["children"] = children
    for key in ("href", "src"):
        value = (node.get("attrs") or {}).get(key)
        if value in F26_PAGE_LINKS:
            node["attrs"][key] = F26_PAGE_LINKS[value]
    return node


DETAILS = re.compile(r"<details\b[^>]*>\s*<summary\b[^>]*>(.*?)</summary>.*?</details>", re.S | re.I)


def strip_html_solutions(html, removed):
    def swap(match):
        if SOLUTION.search(re.sub(r"<[^>]+>", "", match.group(1))):
            removed.append(re.sub(r"<[^>]+>", "", match.group(1)).strip())
            return f'<p class="solution-note"><em>{HIDDEN_NOTE}</em></p>'
        return match.group(0)
    html = DETAILS.sub(swap, html)
    # A stray <summary>Solution</summary> placed just before its <details>.
    stray = re.compile(r"<summary\b[^>]*>([^<]*)</summary>\s*<details\b[^>]*>.*?</details>", re.S | re.I)
    return stray.sub(lambda m: swap(m) if SOLUTION.search(m.group(1)) else m.group(0), html)


def import_f26(src):
    site = json.loads((src / "content" / "site.json").read_text(encoding="utf-8"))
    ours_path = ROOT / "content" / "site.json"
    ours = json.loads(ours_path.read_text(encoding="utf-8"))
    report = {"pages": 0, "solutions": []}
    needed = set()
    for route, config in site["routes"].items():
        if not (route.startswith("labs/") or route.startswith("docs/")):
            continue
        page = json.loads((src / config["document"]).read_text(encoding="utf-8"))
        removed = []
        page["nodes"] = strip_json_solutions({"tag": "root", "children": page.get("nodes", [])}, removed)["children"]
        page["title"] = page.get("title", "").replace("DBMS Fall 2026", "DBMS labs")
        target = ROOT / config["document"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(page, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        shell = ROOT / route
        shell.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src / route, shell)
        ours["routes"][route] = config
        needed.update(p for p in config.get("styles", []) + config.get("scripts", []) + config.get("data", []) if not p.startswith("http"))
        report["pages"] += 1
        if removed:
            report["solutions"].append((route, len(removed)))
    for path in sorted(needed):
        if not (ROOT / path).exists():
            (ROOT / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src / path, ROOT / path)
    # Files that lab pages link to (setup scripts, the booking app); no keys among them.
    for path in (src / "labs").rglob("*"):
        if path.is_file() and path.suffix in (".sql", ".py", ".txt", ".csv") and "_sol" not in path.name:
            target = ROOT / path.relative_to(src)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
    ours_path.write_text(json.dumps(ours, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def import_sql_labs(src):
    out = ROOT / "sql-labs"
    if out.exists():
        shutil.rmtree(out)
    report = {"files": 0, "solutions": [], "skipped": []}
    for path in sorted(src.rglob("*")):
        rel = path.relative_to(src).as_posix()
        if not path.is_file() or any(rel == s or rel.startswith(s + "/") for s in SQL_LABS_SKIP):
            continue
        if "_sol" in path.name.lower() or "solution" in path.name.lower():
            report["skipped"].append(rel)
            continue
        target = out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix == ".html":
            removed = []
            html = strip_html_solutions(path.read_text(encoding="utf-8", errors="replace"), removed)
            for old, new in REWRITES:
                html = html.replace(old, new)
            target.write_text(html, encoding="utf-8")
            if removed:
                report["solutions"].append((rel, len(removed)))
        else:
            shutil.copyfile(path, target)
        report["files"] += 1
    return report


def labs_index():
    """content/pages/labs/index.json: one list of every lab page."""
    site = json.loads((ROOT / "content" / "site.json").read_text(encoding="utf-8"))
    groups = {"semester": "Semester labs (one per meeting group)", "": "Practice labs"}
    items = {"semester": [], "": []}
    for route, config in sorted(site["routes"].items()):
        if not route.startswith("labs/") or route == "labs/index.html":
            continue
        page = json.loads((ROOT / config["document"]).read_text(encoding="utf-8"))
        heading = None

        def find(node):
            nonlocal heading
            if heading is None and isinstance(node, dict):
                if node.get("tag") in ("h1", "h2"):
                    heading = re.sub(r"^[^\w]+", "", text_of(node)).strip()
                for child in node.get("children", []):
                    find(child)
        for node in page["nodes"]:
            find(node)
        group = "semester" if route.startswith("labs/semester/") else ""
        items[group].append((heading or route, route[len("labs/"):]))
    sql_labs = [("SQL labs site (older labs and their .sql files)", "../sql-labs/labs.html"),
                ("SQL practice exercises", "../sql-labs/exercises/PRACTICE_EXERCISES.html")]
    nodes = [{"tag": "main", "attrs": {"class": "catalog"}, "children": [
        {"tag": "nav", "attrs": {"aria-label": "Course navigation"}, "children": [
            {"tag": "a", "attrs": {"href": "../lectures/library/index.html"}, "children": ["All lectures"]}, " ",
            {"tag": "strong", "children": ["Labs"]}]},
        {"tag": "h1", "children": ["Database labs"]},
        {"tag": "p", "children": ["Labs for CS 4550 Database Management Systems. Setup scripts are linked from each lab."]},
    ]}]
    main = nodes[0]["children"]
    for key in ("semester", ""):
        main.append({"tag": "h2", "children": [groups[key]]})
        main.append({"tag": "ul", "children": [{"tag": "li", "children": [{"tag": "a", "attrs": {"href": href}, "children": [title]}]} for title, href in items[key]]})
    main.append({"tag": "h2", "children": ["SQL labs"]})
    main.append({"tag": "ul", "children": [{"tag": "li", "children": [{"tag": "a", "attrs": {"href": href}, "children": [title]}]} for title, href in sql_labs]})
    page = {"schemaVersion": 1, "title": "Database labs", "bodyAttributes": {}, "nodes": nodes}
    (ROOT / "content" / "pages" / "labs").mkdir(parents=True, exist_ok=True)
    (ROOT / "content" / "pages" / "labs" / "index.json").write_text(json.dumps(page, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    shell = (ROOT / "labs" / "semester" / "design.html").read_text(encoding="utf-8").replace("../../runtime/site.js", "../runtime/site.js").replace("DBMS Fall 2026", "Database labs")
    (ROOT / "labs" / "index.html").write_text(shell, encoding="utf-8")
    site["routes"]["labs/index.html"] = {"document": "content/pages/labs/index.json", "styles": ["lectures/library/library.css"], "data": [], "scripts": []}
    (ROOT / "content" / "site.json").write_text(json.dumps(site, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def rewrite_links():
    """Point the PowerPoint decks, the web decks and the pages at the copied labs."""
    counts = {}
    for path in list((ROOT / "content").rglob("*.json")) + [ROOT / "README.md"]:
        text = path.read_text(encoding="utf-8")
        new = text
        for old, repl in REWRITES:
            new = new.replace(old, repl)
        if new != text:
            path.write_text(new, encoding="utf-8")
            counts[str(path.relative_to(ROOT))] = sum(text.count(o) for o, _ in REWRITES)
    for deck in sorted((ROOT / "decks").glob("*.pptx")):
        with zipfile.ZipFile(deck) as zin:
            parts = {name: zin.read(name) for name in zin.namelist()}
            infos = {i.filename: i for i in zin.infolist()}
        hits = 0
        for name, data in parts.items():
            if name.endswith(".rels") or name.endswith(".xml"):
                text = data.decode("utf-8")
                new = text
                for old, repl in REWRITES:
                    new = new.replace(old, repl)
                if new != text:
                    hits += sum(text.count(o) for o, _ in REWRITES)
                    parts[name] = new.encode("utf-8")
        if hits:
            tmp = deck.with_suffix(".tmp")
            with zipfile.ZipFile(tmp, "w") as zout:
                for name, data in parts.items():
                    zout.writestr(infos[name], data)
            tmp.replace(deck)
            counts[str(deck.relative_to(ROOT))] = hits
    return counts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--f26", type=Path, required=True)
    parser.add_argument("--sql-labs", type=Path, required=True)
    args = parser.parse_args()
    print("DBMS-F26:", import_f26(args.f26))
    print("DBMS-SQL-Labs:", import_sql_labs(args.sql_labs))
    labs_index()
    print("links rewritten:", rewrite_links())


if __name__ == "__main__":
    main()
