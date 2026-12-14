#!/usr/bin/env python3
"""Step 1: list every file the records desk filed for a lobbying request.
Reads the desk's data folder (FOI_DATA, default ~/code/foi-mail-standby/data), skips inline signature images,
unpacks zips, dedupes by content hash, and writes one JSON line per unique file to $WORK/inventory.jsonl
with page count and extracted text (pdftotext, OCR when no text layer)."""
import hashlib, json, os, subprocess, sys, zipfile
from pathlib import Path
DATA = Path(os.environ.get("FOI_DATA", Path.home() / "code/foi-mail-standby/data"))
WORK = Path(os.environ.get("WORK", "/tmp/lobbydocs"))
sys.path.insert(0, str(DATA.parent / "bin"))
WORK.mkdir(parents=True, exist_ok=True)
import foi_text  # the desk's own text extractor and logo filter
import shutil
if not (WORK / "cache").exists():
    shutil.copytree(foi_text.CACHE, WORK / "cache")
foi_text.CACHE = WORK / "cache"  # never write into the desk's folder

ledger = json.load(open(DATA / "ledger.json"))["requests"]
lob = {k: v for k, v in ledger.items() if "lobby" in v.get("subject", "").lower()}
unz = WORK / "unzipped"

def pages(p):
    if p.suffix.lower() != ".pdf":
        return 1 if p.suffix.lower() in foi_text.IMG else ""
    try:
        out = subprocess.run(["pdfinfo", str(p)], capture_output=True, text=True, timeout=60).stdout
        return int([l for l in out.splitlines() if l.startswith("Pages:")][0].split()[1])
    except Exception:
        return ""

rows, seen = [], {}
for rid, req in sorted(lob.items()):
    for m in req.get("messages", []):
        if m.get("dir") != "in" or not m.get("path"):
            continue
        folder = DATA / m["path"]
        for p in foi_text.attachments(folder):
            files = [p]
            if p.suffix.lower() == ".zip":
                dest = unz / rid / p.stem
                try:
                    with zipfile.ZipFile(p) as z:
                        z.extractall(dest)
                    files = [q for q in sorted(dest.rglob("*")) if q.is_file() and not q.name.startswith(".") and "__MACOSX" not in q.parts and not foi_text.is_logo(q)]
                except Exception as e:
                    print("zip fail", p, e)
                    continue
            for q in files:
                if q.suffix.lower() in (".eml", ".ics", ".vcf"):
                    continue
                h = hashlib.sha1(q.read_bytes()).hexdigest()
                if h in seen:
                    seen[h]["also"].append(f"{rid}/{q.name}")
                    continue
                r = {"sha1": h, "request_id": rid, "agency": req.get("agency", ""), "file_name": q.name,
                     "path": str(q), "received": m.get("at", "")[:10], "from_zip": p.name if q is not p else "",
                     "pages": pages(q), "also": []}
                seen[h] = r
                rows.append(r)
print(len(lob), "lobbying requests;", len(rows), "unique files")
from concurrent.futures import ThreadPoolExecutor
(WORK / "text").mkdir(exist_ok=True)
def text(r):
    t = foi_text.file_text(r["path"]) or ""
    r["chars"] = len(t)
    (WORK / "text" / f"{r['sha1']}.txt").write_text(t)
    return r
with ThreadPoolExecutor(int(os.environ.get("JOBS", "8"))) as ex:
    for i, _ in enumerate(ex.map(text, rows), 1):
        if i % 100 == 0:
            print(i, flush=True)
with open(WORK / "inventory.jsonl", "w") as f:
    for r in rows:
        f.write(json.dumps(r) + "\n")
