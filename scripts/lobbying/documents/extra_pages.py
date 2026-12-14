#!/usr/bin/env python3
"""Step 4a: for documents going to the visual check, render the last page and the second-to-last page too
($WORK/last/<id>.jpg, $WORK/prev/<id>.jpg), so the signature block is on screen even when OCR missed it."""
import json, os, sys, subprocess, tempfile, shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
WORK = Path(os.environ["WORK"])
inv = {r["doc_id"]: r for r in map(json.loads, open(WORK / "inventory.jsonl"))}
ids = [l.strip() for l in open(sys.argv[1]) if l.strip()]
def page(src, n, dest):
    if dest.exists(): return
    dest.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(["pdftoppm", "-f", str(n), "-l", str(n), "-scale-to-x", "1000", "-scale-to-y", "-1", "-jpeg",
                        "-jpegopt", "quality=72", "-singlefile", src, f"{d}/p"], capture_output=True, timeout=180)
        if Path(f"{d}/p.jpg").exists(): shutil.move(f"{d}/p.jpg", dest)
def one(did):
    r = inv[did]; n = r.get("pages") or 1
    if not r["path"].lower().endswith(".pdf") or n < 2: return
    sp = r.get("sig_page", 1)
    if n != sp: page(r["path"], n, WORK / "last" / f"{did}.jpg")
    if n > 2 and n - 1 not in (sp, 1): page(r["path"], n - 1, WORK / "prev" / f"{did}.jpg")
with ThreadPoolExecutor(6) as ex: list(ex.map(one, ids))
print("ok", len(ids))
