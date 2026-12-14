import json,os,sys
W=os.environ["WORK"]
A={"signed contract","proposal not signed","amendment","renewal"}
def js(s):
    try: s=s[s.find("{"):s.rfind("}")+1]; return json.loads(s)
    except Exception: return {}
done=set()
for f in os.listdir(W):
    if f.startswith("cand_") : done|=set(open(os.path.join(W,f)).read().split())
new=[]
import glob
for l in (x for fn in [f"{W}/cls_all.jsonl"] for x in open(fn)):
    r=json.loads(l); a,b=js(r.get("output")),js(r.get("second"))
    if (a.get("doc_type") in A or b.get("doc_type") in A) and r["id"] not in done: new.append(r["id"])
n=len([f for f in os.listdir(W) if f.startswith("cand_")])
open(f"{W}/cand_{n:02d}.txt","w").write("\n".join(new)+"\n"); print(len(new),f"cand_{n:02d}.txt")
