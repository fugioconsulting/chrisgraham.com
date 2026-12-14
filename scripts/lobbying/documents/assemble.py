#!/usr/bin/env python3
"""Step 5: write data/lobbying/documents.csv from the inventory, the two-lane classification, the tiebreak lane,
and the visual signature check. Code gates: fee quote must be found word for word in the file's text; dates must parse;
firm names are folded onto the tracker's spelling."""
import csv, json, os, re, shutil, difflib
from collections import Counter
from pathlib import Path
REPO = Path(__file__).resolve().parents[3]
WORK = Path(os.environ.get("WORK", "/tmp/lobbydocs"))
TYPES = ["signed contract", "proposal not signed", "amendment", "renewal", "invoice", "correspondence", "other"]
AGREEMENTS = TYPES[:4]
SENSITIVE = re.compile(r"(form\s*w-?9|request for taxpayer|taxpayer identification number|social security number|routing\s*(number|no|#)|\baba\b|account\s*(number|no\.?|#)\s*[:#]?\s*\d|wire\s+(transfer\s+)?instructions|direct deposit|ach\s+(form|authorization|enrollment)|to\s+the\s+order\s+of|pay\s+exactly|void after|check\s+(no\.?|number|#)\s*:?\s*\d)", re.I)
DESK = re.compile(r"(ohiorecords\d|publicrecords\.?party|records requester)", re.I)
INVOICE = re.compile(r"(invoice\s*(no|number|#)\.?\s*:?\s*[A-Z]*\d|remittance advice|total amount due|amount due)", re.I)
PDF_CAP = int(os.environ.get("PDF_CAP_MB", "12")) * 1_000_000

def js(s):
    if not s: return {}
    s = s.strip()
    s = s[s.find("{"): s.rfind("}") + 1]
    try: return json.loads(s)
    except Exception: return {}

def norm(s): return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9$.,]+", " ", (s or "").lower())).strip()

inv = {r["doc_id"]: r for r in map(json.loads, open(WORK / "inventory.jsonl"))}
cls = {r["id"]: r for r in map(json.loads, open(WORK / "cls_all.jsonl"))}
tie = {r["id"]: js(r.get("output")) for tf in sorted(WORK.glob("tie*.jsonl")) for r in map(json.loads, open(tf))}
vis = {}
for vf in sorted(WORK.glob("visual_v*.jsonl")) + sorted(WORK.glob("visual_c2_*.jsonl")):  # second, stricter image pass wins
    for l in open(vf):
        try: r = json.loads(l); vis[r["id"]] = r
        except Exception: pass
tracker = list(csv.DictReader(open(REPO / "data/lobbying/contracts.csv")))
body_of = {}
pair = {}
for t in tracker:
    body_of.setdefault(t["request"], t["body"])
    pair.setdefault(t["request"], []).append((t["firm"], t["lobbyists"]))
firms = sorted({t["firm"] for t in tracker if t["firm"]})

def fold_firm(f, rid):
    if not f: return ""
    cands = [p[0] for p in pair.get(rid, [])] + firms
    nf = norm(f).replace(" llc", "").replace(" ltd", "")
    for c in cands:
        nc = norm(c).replace(" llc", "").replace(" ltd", "")
        if nf == nc or (len(nf) > 4 and (nf in nc or nc in nf)) or difflib.SequenceMatcher(None, nf, nc).ratio() > 0.86:
            return c
    return f.strip()

def vote(vals):
    vals = [v for v in vals if v]
    if not vals: return "unclear", 0
    v, n = Counter(vals).most_common(1)[0]
    return (v if n >= 2 else "unclear"), n

LOW = set(open(WORK / "lowtext.txt").read().split()) if (WORK / "lowtext.txt").exists() else set()
OV = Path(__file__).with_name("overrides.csv")
EYE_TYPE = {o["doc_id"]: o["value"] for o in csv.DictReader(open(OV)) if o["field"] == "doc_type"} if OV.exists() else {}
rows, stats = [], Counter()
for did, r in inv.items():
    c = cls.get(did, {})
    a, b, t = js(c.get("output")), js(c.get("second")), tie.get(did, {})
    dt, n_dt = vote([x.get("doc_type") for x in (a, b, t) if x.get("doc_type") in TYPES + ["unclear"]])
    sg, n_sg = vote([x.get("signed") for x in (a, b, t) if x.get("signed") in ("yes", "no", "unclear")])
    notes = []
    v = vis.get(did)
    if v:  # what the eyes saw on the signature page wins over OCR text
        if v.get("doc_type") in TYPES: dt = v["doc_type"]
        if v.get("signed") in ("yes", "no"): sg = v["signed"]
        elif sg in ("yes", "no"): notes.append(f"signature area not on the checked pages; text readers agree: {sg}")
        else: sg = "unclear"
        if v.get("note"): notes.append("image check: " + v["note"])
    if dt == "proposal not signed" and sg == "yes":
        dt, sg = "unclear", "unclear"; notes.append("readers split: proposal or signed")
    if dt == "signed contract" and sg == "no":
        dt = "proposal not signed"
    text = (WORK / "text" / f"{r['sha1']}.txt").read_text(errors="ignore")
    ntext = norm(text)
    fee = ""
    for x in (a, b):
        q, m = x.get("fee_quote") or "", x.get("monthly_fee")
        if m and q and norm(q) in ntext and re.sub(r"\D", "", str(int(float(m)))) in re.sub(r"\D", "", q):
            fee = str(int(float(m))) if float(m) == int(float(m)) else str(m); break
    best = a if a else b
    if not fee and v and did in LOW and isinstance(v.get("monthly_fee"), (int, float)) and v["monthly_fee"] > 0:
        fee = str(int(v["monthly_fee"])) if float(v["monthly_fee"]).is_integer() else str(v["monthly_fee"]); notes.append("fee read from the page image")
    firm = fold_firm(best.get("firm") or b.get("firm") or "", r["request_id"])
    rel = bool(a.get("lobbying_related")) or bool(b.get("lobbying_related"))
    lowv = bool(v) and did in LOW  # thin text layer: the image reading is the only real read
    if v and v.get("firm") and (not firm or lowv):
        firm = fold_firm(v["firm"], r["request_id"])
    if lowv and firm in {t["firm"] for t in tracker}: rel = True
    first0 = text.split("\f")[0]
    if dt in ("other", "unclear") and not v and INVOICE.search(first0) and not SENSITIVE.search(first0):
        dt = "invoice"; notes.append("typed invoice by rule: page 1 carries an invoice number or amount due")
    if not v and dt in ("other", "unclear") and sg == "no" and re.search(r"purchase order", text.split("\f")[0], re.I):
        sg = "unclear"; notes.append("signature not checked on the image; purchase orders are often signed")
    if not firm and rel and dt in AGREEMENTS + ["invoice"] and len({p[0] for p in pair.get(r["request_id"], [])}) == 1:
        firm = pair[r["request_id"]][0][0]; notes.append("firm from the request's logged contract")
    # a doc_type checked by eye decides the PDF and lobbyist rules below too
    dt = EYE_TYPE.get(did, dt)
    lob = ""
    for f2, l2 in pair.get(r["request_id"], []):
        if firm and f2 == firm and l2: lob = l2; break
    if not lob and rel and dt in AGREEMENTS + ["correspondence"]:
        # names read off the document count as lobbyists only on agreements and
        # lobbying letters; on invoices, orders and forms they are staff or attendees
        names = [n.strip() for n in (best.get("lobbyists") or []) if isinstance(n, str) and n.strip()]
        lob = "; ".join(dict.fromkeys(names))
    date = best.get("date") or ""
    if v and re.fullmatch(r"(19|20)\d\d-\d\d-\d\d", str(v.get("date") or "")) and (not date or r["doc_id"] in LOW):
        date = v["date"]
    if not re.fullmatch(r"(19|20)\d\d-\d\d-\d\d", date): date = ""
    note = (v.get("note") or "").strip() if lowv else (best.get("note") or "").strip()
    if lowv: notes = [n for n in notes if not n.startswith("image check:")] + ["read from the page image: the file's text layer is thin"]
    if not rel: note = ("not about lobbying: " + note) if note else "not about lobbying"
    if r.get("from_zip"): notes.append(f"inside {r['from_zip']}")
    if r.get("also"): notes.append(f"same file also sent as {', '.join(r['also'][:3])}")
    img = f"docs/lobbying/img/docs/{did}.jpg"
    first = text.split("\f")[0]
    sensitive = bool(SENSITIVE.search(first))
    desk = bool(DESK.search(text))
    if sensitive:
        if (REPO / img).exists(): (REPO / img).unlink()
        img = ""; notes.append("tax, bank or check details on page 1, so no image or PDF published")
    elif desk:
        if (REPO / img).exists(): (REPO / img).unlink()
        img = ""; notes.append("names the records desk's request address, so no image or PDF published")
    elif not (REPO / img).exists():
        img = ""; notes.append("no page image could be made")
    pdf = ""
    dest = REPO / "docs/lobbying/records/docs" / f"{did}.pdf"
    if r["path"].lower().endswith(".pdf"):
        size = Path(r["path"]).stat().st_size
        if sensitive or desk:
            pass
        elif dt not in AGREEMENTS:
            notes.append("PDF kept by the records desk, not published (only agreements and proposals are)")
        elif size > PDF_CAP:
            notes.append(f"PDF not copied: {size // 1_000_000} MB")
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists(): shutil.copyfile(r["path"], dest)
            pdf = f"docs/lobbying/records/docs/{did}.pdf"
    else:
        notes.append(f"original is {Path(r['file_name']).suffix or 'an unnamed file'}, no PDF")
    if not pdf and dest.exists(): dest.unlink()
    full = "; ".join([note] + notes).replace("—", ",").replace("–", "-").replace("\n", " ")
    rows.append({"doc_id": did, "request_id": r["request_id"], "public_body": body_of.get(r["request_id"], r["agency"]),
                 "firm": firm, "lobbyists": lob, "doc_type": dt, "signed": sg, "date": date, "file_name": r["file_name"],
                 "pages": r["pages"], "first_page_image": img, "pdf_path": pdf, "monthly_fee_if_stated": fee, "note": full})
    stats[dt] += 1
if OV.exists():
    byid = {x["doc_id"]: x for x in rows}
    for o in csv.DictReader(open(OV)):
        x = byid.get(o["doc_id"])
        if not x: continue
        if o["field"] in x: x[o["field"]] = o["value"]
        if o.get("reason") and o["reason"] not in x["note"]: x["note"] += "; checked by eye: " + o["reason"]
    stats = Counter(x["doc_type"] for x in rows)
for x in rows:
    x["note"] = x["note"].replace("\u2014", ",").replace("\u2013", "-")
with open(REPO / "data/lobbying/documents.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
print(len(rows), "rows"); print(stats.most_common())
print("signed:", Counter((x["doc_type"], x["signed"]) for x in rows if x["doc_type"] in AGREEMENTS).most_common())
