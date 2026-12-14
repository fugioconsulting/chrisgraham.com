#!/usr/bin/env python3
"""List files where the first image reading and the text vote disagree (type, or signed yes/no). Prints ids not yet listed."""
import json, os, glob, sys
from collections import Counter
W = os.environ["WORK"]
def js(s):
    try: s = s[s.find("{"): s.rfind("}") + 1]; return json.loads(s)
    except Exception: return {}
cls = {json.loads(l)["id"]: json.loads(l) for l in open(f"{W}/cls_all.jsonl")}
tie = {}
for f in glob.glob(f"{W}/tie*.jsonl"):
    for l in open(f): r = json.loads(l); tie[r["id"]] = js(r.get("output"))
def vote(vals):
    vals = [v for v in vals if v]
    if not vals: return None
    v, n = Counter(vals).most_common(1)[0]; return v if n >= 2 else "split"
vis = {}
for f in sorted(glob.glob(f"{W}/visual_v[01]_*.jsonl")):
    for l in open(f): r = json.loads(l); vis[r["id"]] = r
listed = set()
for f in glob.glob(f"{W}/conf_*.txt"): listed |= set(open(f).read().split())
out = []
for did, v in vis.items():
    c = cls[did]; a, b = js(c["output"]), js(c["second"])
    if not c.get("agree") and did not in tie: continue  # wait for the tiebreak
    t = tie.get(did, {})
    dt = vote([x.get("doc_type") for x in (a, b, t)]); sg = vote([x.get("signed") for x in (a, b, t)])
    if dt != v["doc_type"] or (sg in ("yes", "no") and v["signed"] in ("yes", "no") and sg != v["signed"]):
        if did not in listed: out.append(did)
n = len(glob.glob(f"{W}/conf_*.txt"))
if out: open(f"{W}/conf_{n:02d}.txt", "w").write("\n".join(out) + "\n")
print(len(out), "new conflicts", f"conf_{n:02d}.txt" if out else "")
