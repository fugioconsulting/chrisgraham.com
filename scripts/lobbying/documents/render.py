#!/usr/bin/env python3
"""Step 3: page-1 JPEG (1000px wide) for every file into docs/lobbying/img/docs/<doc_id>.jpg, and a signature-page
JPEG into $WORK/sig/<doc_id>.jpg for the visual check. PDFs by pdftoppm, pictures by sips, Office files by Quick Look."""
import json, os, subprocess, sys, tempfile, shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
REPO = Path(__file__).resolve().parents[3]
WORK = Path(os.environ.get("WORK", "/tmp/lobbydocs"))
OUT = REPO / "docs/lobbying/img/docs"
SIG = WORK / "sig"
OUT.mkdir(parents=True, exist_ok=True); SIG.mkdir(parents=True, exist_ok=True)
IMG = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff", ".webp", ".heic")

def run(cmd):
    return subprocess.run(cmd, capture_output=True, timeout=180).returncode

def pdf_page(src, page, dest, width):
    with tempfile.TemporaryDirectory() as d:
        run(["pdftoppm", "-f", str(page), "-l", str(page), "-scale-to-x", str(width), "-scale-to-y", "-1",
             "-jpeg", "-jpegopt", "quality=72", "-singlefile", src, f"{d}/p"])
        if Path(f"{d}/p.jpg").exists():
            shutil.move(f"{d}/p.jpg", dest); return True
    return False

def other(src, dest, width):
    ext = Path(src).suffix.lower()
    with tempfile.TemporaryDirectory() as d:
        if ext in IMG:
            tmp = src
        else:
            try:
                subprocess.run(["qlmanage", "-t", "-s", str(width), "-o", d, src], capture_output=True, timeout=60)
            except subprocess.TimeoutExpired:
                subprocess.run(["pkill", "-f", "qlmanage -t"]); return False
            pngs = list(Path(d).glob("*.png"))
            if not pngs: return False
            tmp = str(pngs[0])
        run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "72", "--resampleWidth", str(width), tmp, "--out", str(dest)])
    return Path(dest).exists()

def one(r):
    src, did = r["path"], r["doc_id"]
    p1 = OUT / f"{did}.jpg"; sg = SIG / f"{did}.jpg"
    ok = p1.exists()
    if src.lower().endswith(".pdf"):
        if not ok: ok = pdf_page(src, 1, p1, 1000)
        if not sg.exists() and r.get("sig_page", 1) != 1: pdf_page(src, r["sig_page"], sg, 1000)
    elif not ok:
        ok = other(src, p1, 1000)
    return did, ok

inv = [json.loads(l) for l in open(WORK / "inventory.jsonl")]
only = set(sys.argv[1:])
todo = [r for r in inv if not only or r["doc_id"] in only]
todo.sort(key=lambda r: not r["path"].lower().endswith(".pdf"))
with ThreadPoolExecutor(6) as ex:
    res = list(ex.map(one, todo))
bad = [d for d, ok in res if not ok]
print(len(res), "rendered;", len(bad), "without an image:", bad[:20])
