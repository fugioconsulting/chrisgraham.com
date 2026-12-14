#!/usr/bin/env python3
"""Step 2: turn inventory.jsonl into classifier items: page 1 text, the likeliest signature page, and the desk's registry for the request."""
import csv, json, os, re
from pathlib import Path
DATA = Path(os.environ.get("FOI_DATA", Path.home() / "code/foi-mail-standby/data"))
WORK = Path(os.environ.get("WORK", "/tmp/lobbydocs"))
CUES = re.compile(r"(signature|signed|\bby:|in witness|accepted|agreed|docusign|/s/|authorized|approved|countersign|executed)", re.I)

reg = {}
for r in csv.DictReader(open(DATA / "contracts.csv")):
    reg.setdefault(r["request"], []).append(f"{r['firm']} ({r['lobbyists']}) {r['kind']} files: {r['source_file']}")

def split_pages(t):
    ps = t.split("\f")
    if len(ps) == 1:
        ps = re.split(r"\n?\[page \d+\]\n", t)
    return [p for p in ps] or [""]

def sig_page(ps):
    if len(ps) <= 1:
        return 1
    best, score = len(ps), -1
    for i, p in enumerate(ps, 1):
        s = len(CUES.findall(p)) + (0.5 if i > len(ps) / 2 else 0)
        if s >= score and s > 0:
            best, score = i, s
    return best

inv = [json.loads(l) for l in open(WORK / "inventory.jsonl")]
same = {}
for r in inv:
    same.setdefault(r["request_id"], []).append(r["file_name"])
with open(WORK / "items.jsonl", "w") as f:
    for i, r in enumerate(inv, 1):
        r["doc_id"] = f"DOC-{i:04d}"
        t = (WORK / "text" / f"{r['sha1']}.txt").read_text(errors="ignore")
        ps = split_pages(t)
        sp = sig_page(ps)
        r["sig_page"] = sp
        item = {"id": r["doc_id"], "request_id": r["request_id"], "agency_asked": r["agency"], "file_name": r["file_name"],
                "pages": r["pages"], "page1": ps[0][:3500].strip() or "(no text could be read)",
                "sig_page_no": sp, "sig_page": (ps[sp - 1][-2500:].strip() if sp != 1 else "(same as page 1)"),
                "registry": "; ".join(reg.get(r["request_id"], [])) or "none",
                "other_files_in_reply": ", ".join(n for n in same[r["request_id"]] if n != r["file_name"])[:600]}
        f.write(json.dumps(item) + "\n")
with open(WORK / "inventory.jsonl", "w") as f:
    for r in inv:
        f.write(json.dumps(r) + "\n")
print(len(inv), "items")
