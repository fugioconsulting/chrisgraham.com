#!/usr/bin/env python3
"""Step 4: for the visual check, put page 1 and the signature page side by side in one image per document
($WORK/pair/<doc_id>.jpg) and write batch files for the image readers."""
import json, os, sys
from pathlib import Path
from PIL import Image
REPO = Path(__file__).resolve().parents[3]
WORK = Path(os.environ.get("WORK", "/tmp/lobbydocs"))
(WORK / "pair").mkdir(exist_ok=True)
ids = [l.strip() for l in open(sys.argv[1]) if l.strip()]
size = int(os.environ.get("BATCH", "30"))
out = []
for did in ids:
    a = REPO / "docs/lobbying/img/docs" / f"{did}.jpg"
    b = WORK / "sig" / f"{did}.jpg"
    if not a.exists(): continue
    paths = [a, b, WORK / "prev" / f"{did}.jpg", WORK / "last" / f"{did}.jpg"]
    ims = [Image.open(p).convert("RGB") for p in paths if p.exists()]
    W0, H0 = 1000, 1300
    ims = [i.resize((W0, int(i.height * W0 / i.width))).crop((0, 0, W0, H0)) for i in ims]
    cols = 2 if len(ims) > 1 else 1
    rows = (len(ims) + 1) // 2
    canvas = Image.new("RGB", (cols * W0 + 30 * (cols - 1), rows * H0 + 30 * (rows - 1)), "gray")
    for k, i in enumerate(ims):
        canvas.paste(i, ((k % 2) * (W0 + 30), (k // 2) * (H0 + 30)))
    canvas.thumbnail((1600, 2000))
    p = WORK / "pair" / f"{did}.jpg"; canvas.save(p, quality=70)
    out.append(did)
for n in range(0, len(out), size):
    (WORK / f"{os.environ.get('PREFIX', 'v')}_{n // size:02d}.txt").write_text("\n".join(out[n:n + size]) + "\n")
print(len(out), "pairs in", (len(out) + size - 1) // size, "batches")
