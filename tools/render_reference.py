#!/usr/bin/env python3
"""Re-render the static PowerPoint pictures that the web viewer shows with
"Show PowerPoint source image", for whole decks or chosen slides.

Usage: python3 tools/render_reference.py --converter <soffice.py> lecture-01-introduction [lecture-02-sql:205,207 ...]
Each argument is a deck json name, optionally with a comma list of slide numbers.
Pictures no other web deck uses are deleted from assets/reviewed-media.
"""
import argparse
import hashlib
import io
import json
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
MEDIA = ROOT / "assets" / "reviewed-media"


def render(pptx, converter, width=1440):
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["python3", converter, "--headless", "--convert-to", 'pdf:impress_pdf_Export:{"ExportHiddenSlides":{"type":"boolean","value":"true"}}', "--outdir", tmp, str(pptx)],
                       check=True, capture_output=True)
        pdf = Path(tmp) / (pptx.stem + ".pdf")
        subprocess.run(["pdftoppm", "-png", "-scale-to-x", str(width), "-scale-to-y", "-1", str(pdf), tmp + "/s"], check=True)
        out = []
        for png in sorted(Path(tmp).glob("s-*.png")):
            im = Image.open(png).convert("RGB")
            buf = io.BytesIO()
            im.save(buf, "WEBP", quality=82)
            out.append((buf.getvalue(), im.size))
        return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--converter", required=True)
    ap.add_argument("decks", nargs="+")
    a = ap.parse_args()
    replaced = set()
    for arg in a.decks:
        name, _, nums = arg.partition(":")
        path = ROOT / "content" / "decks-json" / (name + ".json")
        deck = json.loads(path.read_text(encoding="utf-8"))
        pics = render(ROOT / "decks" / deck["source_file"], a.converter)
        if len(pics) != len(deck["slides"]):
            raise SystemExit("{}: {} slides but {} pictures".format(name, len(deck["slides"]), len(pics)))
        wanted = {int(n) for n in nums.split(",")} if nums else None
        for slide, (data, (w, h)) in zip(deck["slides"], pics):
            if wanted and slide["number"] not in wanted:
                continue
            digest = hashlib.sha256(data).hexdigest()
            (MEDIA / (digest + ".webp")).write_bytes(data)
            ref = slide.setdefault("presentation", {}).get("reference") or {}
            if ref.get("sha256"):
                replaced.add(ref["sha256"])
            ref.update({"media_src": "../../../assets/reviewed-media/%s.webp" % digest, "width": w, "height": h,
                        "sha256": digest, "kind": "libreoffice-static", "source_slide_number": slide["number"]})
            slide["presentation"]["reference"] = ref
        path.write_text(json.dumps(deck, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(name, "rendered", len(pics), "slides;", "updated", len(wanted) if wanted else len(pics))
    used = set()
    for f in (ROOT / "content").rglob("*.json"):
        text = f.read_text(encoding="utf-8")
        used.update(h for h in replaced if h in text)
    removed = 0
    for h in replaced - used:
        for ext in (".webp", ".png"):
            p = MEDIA / (h + ext)
            if p.exists():
                p.unlink()
                removed += 1
    print("deleted", removed, "unused pictures")


if __name__ == "__main__":
    main()
