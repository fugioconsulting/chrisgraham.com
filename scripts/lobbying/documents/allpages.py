#!/usr/bin/env python3
"""Eye check helper: every page of one document in a 3-column grid ($WORK/all/<id>.jpg)."""
import json, os, sys, subprocess, tempfile
from pathlib import Path
from PIL import Image
WORK = Path(os.environ["WORK"]); (WORK / "all").mkdir(exist_ok=True)
inv = {r["doc_id"]: r for r in map(json.loads, open(WORK / "inventory.jsonl"))}
for did in sys.argv[1:]:
    r = inv[did]
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(["pdftoppm", "-l", "12", "-scale-to-x", "620", "-scale-to-y", "-1", "-jpeg", r["path"], f"{d}/p"], capture_output=True)
        ims = [Image.open(p).convert("RGB") for p in sorted(Path(d).glob("p*.jpg"))]
        W0 = 620; H0 = max(i.height for i in ims)
        cols = 3; rows = (len(ims) + 2) // 3
        c = Image.new("RGB", (cols * W0 + 20, rows * H0 + 10 * rows), "gray")
        for k, i in enumerate(ims): c.paste(i, ((k % 3) * (W0 + 10), (k // 3) * (H0 + 10)))
        c.thumbnail((1900, 2400)); c.save(WORK / "all" / f"{did}.jpg", quality=70)
print("ok")
