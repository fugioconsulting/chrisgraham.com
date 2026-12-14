#!/usr/bin/env python3
"""Build docs/lobbying/contracts.json (the data feed), docs/lobbying/contracts.csv (the download) and
docs/lobbying/index.html (the page) from data/lobbying/. Stdlib only. Run: python3 scripts/lobbying/build.py"""
import csv, json, os, html, re, datetime, statistics, shutil
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
D = os.path.join(ROOT, "data", "lobbying")
OUT = os.path.join(ROOT, "docs", "lobbying")
os.makedirs(OUT, exist_ok=True)
H = lambda s: html.escape(str(s if s is not None else ""))
TODAY = datetime.date.fromisoformat(os.environ.get("LOBBYING_TODAY") or datetime.date.today().isoformat())

rows = list(csv.DictReader(open(os.path.join(D, "contracts.csv"), encoding="utf-8")))
photos = {p["slug"]: p for p in csv.DictReader(open(os.path.join(D, "photo_sources.csv"), encoding="utf-8"))} if os.path.exists(os.path.join(D, "photo_sources.csv")) else {}
live = [r for r in rows if not r.get("excluded")]


def num(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"\b[a-z]\.\s*|,?\s*(iii|jr\.?|ii)\b", "", name.lower())).strip("-")


NFIRM = lambda s: re.sub(r"\b(llc|inc|ltd|co|company|group|the|advisors?|partners?|consulting|strategies|lpa|llp|pllc)\b|[^a-z]", "", (s or "").lower())
FIRM_NAME = {}
for r in live:
    FIRM_NAME.setdefault(NFIRM(r["firm"]), r["firm"].replace(", LLC", " LLC").strip())
people = lambda r: [x.strip() for x in (r.get("lobbyists") or "").split(";") if x.strip()]


def cancel30(r):
    d = num(r.get("termination_notice_days"))
    if d is None:
        return ""
    return "yes" if d <= 30 and r.get("termination_who") in ("either", "client only", "") else "no"


def money(x, cents=False):
    x = num(x)
    return "" if x is None else f"${x:,.0f}"


def pct(a, b):
    return f"{round(100 * a / b)}%" if b else "n/a"


# ---------- stats ----------
def stats(rs):
    terms = [num(r["term_months"]) for r in rs if num(r.get("term_months"))]
    notice = [r for r in rs if num(r.get("termination_notice_days")) is not None]
    act = [r for r in rs if r["status_today"] == "active"]
    opn = [r for r in rs if r["status_today"] == "open-ended"]
    mon = sum(num(r["monthly_equivalent"]) or 0 for r in act)
    return {
        "contracts": len(rs),
        "bodies": len({r["body"].lower() for r in rs}),
        "firms": len({NFIRM(r["firm"]) for r in rs}),
        "lobbyists": len({slug(p) for r in rs for p in people(r)}),
        "active": len(act), "open_ended": len(opn),
        "active_monthly": mon, "active_annual": mon * 12,
        "open_ended_monthly": sum(num(r["monthly_equivalent"]) or 0 for r in opn),
        "with_term": len(terms),
        "over_30_days": pct(sum(t > 1 for t in terms), len(terms)),
        "under_year": pct(sum(1 < t < 11 for t in terms), len(terms)),
        "one_year": pct(sum(11 <= t <= 13 for t in terms), len(terms)),
        "two_year": pct(sum(13 < t <= 25 for t in terms), len(terms)),
        "three_year": pct(sum(25 < t <= 37 for t in terms), len(terms)),
        "three_plus": pct(sum(t > 37 for t in terms), len(terms)),
        "median_term": statistics.median(terms) if terms else None,
        "with_notice": len(notice),
        "cancel_30": pct(sum(cancel30(r) == "yes" for r in notice), len(notice)),
        "median_monthly": statistics.median([num(r["monthly_equivalent"]) for r in rs if num(r.get("monthly_equivalent"))] or [0]),
    }


S = stats(live)
by_type, by_firm = defaultdict(list), defaultdict(list)
for r in live:
    by_type[r["body_type"]].append(r)
    by_firm[NFIRM(r["firm"])].append(r)

built = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
for r in rows:
    r["cancel_30_days"] = cancel30(r)
json.dump({"as_of": built, "today": TODAY.isoformat(), "stats": S, "contracts": rows,
           "photos": list(photos.values())}, open(os.path.join(OUT, "contracts.json"), "w"), indent=1)
shutil.copy(os.path.join(D, "contracts.csv"), os.path.join(OUT, "contracts.csv"))

# ---------- page ----------
LABEL = {"signed_date": "Signed", "start": "Starts", "end": "Ends", "renewal": "Renewal", "monthly_fee": "Monthly fee",
         "annual_value": "Yearly value", "fee_basis": "Fee basis", "not_to_exceed": "Not to exceed", "hourly_rate": "Hourly rate",
         "termination_notice_days": "Notice to cancel (days)", "termination_who": "Who may cancel",
         "termination_for_convenience": "Cancel without cause", "expenses": "Expenses", "reporting_cadence": "Reporting",
         "deliverables": "Services", "privilege_claim": "Privilege claim", "conflict_of_interest_clause": "Conflict-of-interest clause",
         "assignment_subcontract": "Assignment limits", "indemnification": "Indemnification", "insurance": "Insurance",
         "governing_law": "Governing law", "signer_body": "Signed for the body", "signer_firm": "Signed for the firm"}
YN = {"y": "yes", "n": "no"}


def nowrap_last(s):
    """Titles never leave one word alone on a line: the last two words are joined."""
    w = H(s).rsplit(" ", 1)
    return "&nbsp;".join(w) if len(w) == 2 else H(s)


def fmt(f, v):
    if v in ("", None):
        return ""
    if f in ("monthly_fee", "annual_value", "not_to_exceed", "hourly_rate"):
        return money(v)
    if f == "termination_notice_days":
        return f"{int(num(v))}"
    return YN.get(v, v)


def nice(d):
    """2026-01-01 -> Jan 1, 2026; 2026-04 -> Apr 2026."""
    try:
        if len(d or "") == 7:
            return datetime.date.fromisoformat(d + "-01").strftime("%b %Y")
        return datetime.date.fromisoformat(d).strftime("%b %-d, %Y")
    except (TypeError, ValueError):
        return H(d)


def card(r):
    ppl = people(r)
    faces = "".join(
        f'<figure class="face"><img loading="lazy" src="img/people/{H(photos[slug(p)]["photo"])}" alt="{H(p)}" width="300" height="300">'
        f'<figcaption>{H(p)}</figcaption></figure>' for p in ppl if photos.get(slug(p), {}).get("status") == "found")
    page = f'<img class="page" loading="lazy" src="{H(r["page_image"])}" alt="First page of the {H(r["body"])} contract">' if r.get("page_image") else '<div class="page none">No page image</div>'
    rec = f'<a href="{H(r["record"])}">the record (PDF)</a>' if r.get("record") else "record held back"
    status = {"active": "Active", "expired": "Expired", "open-ended": "Open-ended"}.get(r["status_today"], "Status not stated")
    c30 = {"yes": "Yes", "no": "No"}.get(r["cancel_30_days"], "Not stated")
    term = f'<span class="nw">{nice(r["start"]) or "?"}</span> to <span class="nw">{nice(r["end"]) or "no end date"}</span>' if r.get("start") or r.get("end") else "Not stated"
    tm = f'{H(r["term_months"])} months' if r.get("term_months") else (H(r["renewal_span"]) if r.get("renewal_span") else "")
    clauses = []
    for f, lab in LABEL.items():
        v = fmt(f, r.get(f))
        q = r.get(f"q_{f}", "")
        if v:
            m = re.match(r"(.*) \[(.+) p\.(\d+)\]$", q)
            qt, src = (m.group(1), f'{m.group(2)}, page {m.group(3)}') if m else (q, "")
            if qt and not src:  # computed, or from the request registry: a note, not a quote
                clauses.append(f'<li><b>{H(lab)}:</b> {H(v)} <span class="src">({H(qt)})</span></li>')
            else:
                clauses.append(f'<li><b>{H(lab)}:</b> {H(v)}' + (f'<q>{H(qt)}</q><span class="src">{H(src)}</span>' if qt else "") + "</li>")
    blank = [LABEL[f] for f in LABEL if not fmt(f, r.get(f))]
    ex = f'<p class="excluded">Not counted in the totals: {H(r["excluded"])}.</p>' if r.get("excluded") else ""
    return f'''<article class="card{' muted' if r.get('excluded') else ''}" id="{H(r['id'])}" data-type="{H(r['body_type'])}" data-status="{H(r['status_today'])}">
<div class="visual">{('<div class="faces">' + faces + '</div>') if faces else ''}{page}</div>
<div class="facts">
<p class="kicker">{H(r["body_type"])} &middot; records request {H(r["request"])}</p>
<h3>{nowrap_last(r["body"])}</h3>
<p class="firm">{H(r["firm"])}{(" &middot; " + H(", ".join(ppl))) if ppl else ""}</p>
<dl class="grid">
<div><dt>Per month</dt><dd>{money(r["monthly_equivalent"]) or "Not stated"}</dd></div>
<div><dt>Per year</dt><dd>{money(r["annual_value"]) or (money(num(r["monthly_equivalent"]) * 12) if num(r.get("monthly_equivalent")) else "Not stated")}</dd></div>
<div><dt>Term</dt><dd>{term}{('<br><small>' + tm + '</small>') if tm else ''}</dd></div>
<div><dt>Today</dt><dd class="st-{H(r['status_today'] or 'none')}">{status}</dd></div>
<div><dt>Cancel on 30 days</dt><dd>{c30}{(' (' + H(fmt('termination_notice_days', r['termination_notice_days'])) + ' days)') if r.get('termination_notice_days') else ''}</dd></div>
<div><dt>Auto-renews</dt><dd>{ {"auto": "Yes", "option": "Option to renew", "none": "No"}.get(r.get("renewal"), "Not stated") }</dd></div>
</dl>
{ex}
<details><summary>Every clause, with its words from the record</summary><ul class="clauses">{''.join(clauses) or '<li>No clause could be confirmed from the record text.</li>'}</ul>
{('<p class="blank">Not stated or not confirmed: ' + H(', '.join(blank)) + '.</p>') if blank else ''}</details>
<p class="rec">Source: {rec} &middot; {H(r["source_file"])}</p>
</div>
</article>'''


def table_rows(groups, label):
    out = []
    for k, rs in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        s = stats(rs)
        out.append(f'<tr><td>{H(label(k, rs))}</td><td>{s["contracts"]}</td><td>{s["bodies"]}</td><td>{s["active"]}</td>'
                   f'<td>{money(s["active_monthly"])}</td><td>{money(s["median_monthly"]) if s["median_monthly"] else ""}</td>'
                   f'<td>{s["cancel_30"] if s["with_notice"] else ""}</td><td>{(str(round(s["median_term"])) + " mo") if s["median_term"] else ""}</td></tr>')
    return "".join(out)


THEAD = "<tr><th>{}</th><th>Contracts</th><th>Bodies</th><th>Active</th><th>Active per month</th><th>Median per month</th><th>Cancel on 30 days</th><th>Median term</th></tr>"
order = sorted(rows, key=lambda r: (bool(r.get("excluded")), {"active": 0, "open-ended": 1, "expired": 2}.get(r["status_today"], 3), -(num(r["monthly_equivalent"]) or 0)))
cards = "\n".join(card(r) for r in order)
SHEET_COLS = ["id", "body", "body_type", "firm", "lobbyists", "start", "end", "term_months", "status_today", "monthly_equivalent",
              "annual_value", "termination_notice_days", "cancel_30_days", "renewal", "expenses", "governing_law", "excluded"]
sheet = [{k: r.get(k, "") for k in SHEET_COLS + ["record"]} for r in order]
med = f'{round(S["median_term"])} months' if S["median_term"] else "n/a"
title = "Ohio Public Bodies' Lobbying Contracts"
desc = f'{S["contracts"]} lobbying contracts held by {S["bodies"]} Ohio public bodies, from public records, with every clause quoted.'

page = f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{H(title)}</title>
<meta name="description" content="{H(desc)}">
<meta property="og:title" content="{H(title)}">
<meta property="og:description" content="{H(desc)}">
<meta property="og:url" content="https://chrisgraham.com/lobbying/">
<link rel="icon" href="/favicon-32.png" sizes="32x32">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=EB+Garamond:ital,wght@0,400;0,600;1,400&family=Open+Sans:wght@400;600&display=swap" rel="stylesheet">
<style>
:root{{--white:#fff;--black:#000;--purple:#A686C8;--lavender:#EDE0F5;--slate:#4D5663;--line:#DCD0E8;--serif:"EB Garamond",Garamond,Georgia,serif;--sans:"Open Sans",-apple-system,"Segoe UI",Arial,sans-serif;--gutter:clamp(1rem,4vw,2.5rem)}}
*{{box-sizing:border-box}}
body{{margin:0;font-family:var(--sans);color:var(--black);background:#fbfaf7;line-height:1.5;color-scheme:only light}}
header,main,footer{{max-width:1180px;margin:0 auto;padding:0 var(--gutter)}}
h1,h2,h3{{font-family:var(--serif);font-weight:600;text-wrap:balance;line-height:1.15}}
h1{{font-size:clamp(2rem,5vw,3.2rem);margin:1.6rem 0 .4rem}}
h2{{font-size:clamp(1.5rem,3vw,2rem);margin:2.4rem 0 .6rem;border-top:2px solid var(--black);padding-top:.8rem}}
.lede{{font-family:var(--serif);font-size:1.2rem;color:var(--slate);max-width:52rem}}
.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:.6rem;margin:1.4rem 0}}
.stat{{background:var(--white);border:1px solid var(--line);border-radius:6px;padding:.7rem .8rem}}
.stat b{{display:block;font-family:var(--serif);font-size:1.7rem;line-height:1.1}}
.stat span{{font-size:.78rem;color:var(--slate)}}
.note{{font-size:.85rem;color:var(--slate)}}
table{{border-collapse:collapse;width:100%;font-size:.85rem;background:var(--white)}}
th,td{{border-bottom:1px solid var(--line);padding:.4rem .5rem;text-align:left;vertical-align:top}}
th{{background:var(--lavender);position:sticky;top:0;cursor:pointer;white-space:nowrap}}
.scroll{{overflow:auto;max-height:70vh;border:1px solid var(--line);border-radius:6px}}
.cards{{display:flex;gap:1rem;overflow-x:auto;scroll-snap-type:x mandatory;padding:.4rem .1rem 1rem}}
.card{{flex:0 0 min(360px,86vw);scroll-snap-align:start;background:var(--white);border:1px solid var(--line);border-radius:10px;overflow:hidden;display:flex;flex-direction:column;box-shadow:0 1px 3px rgba(0,0,0,.06)}}
.card.muted{{opacity:.6}}
.visual{{position:relative;background:#eee;height:300px;overflow:hidden}}
.visual .page{{width:100%;display:block}}
.visual .page.none{{height:100%;display:flex;align-items:center;justify-content:center;color:var(--slate)}}
.faces{{position:absolute;left:0;right:0;bottom:0;display:flex;gap:.4rem;padding:.5rem;background:linear-gradient(transparent,rgba(0,0,0,.65));flex-wrap:wrap}}
.face{{margin:0;width:74px;text-align:center;color:#fff;font-size:.62rem;line-height:1.2}}
.face img{{width:64px;height:64px;border-radius:50%;border:2px solid #fff;object-fit:cover;display:block;margin:0 auto 2px}}
.facts{{padding:.8rem 1rem 1rem}}
.kicker{{text-transform:uppercase;letter-spacing:.06em;font-size:.68rem;color:var(--slate);margin:0}}
.card h3{{font-size:1.35rem;margin:.2rem 0}}
.firm{{font-family:var(--serif);font-size:1.05rem;margin:0 0 .6rem}}
.grid{{display:grid;grid-template-columns:1fr 1fr;gap:.4rem .8rem;margin:0}}
.grid dt{{font-size:.68rem;color:var(--slate);text-transform:uppercase;letter-spacing:.04em}}
.grid dd{{margin:0;font-weight:600;font-size:.92rem}}
.st-active{{color:#1d6b33}} .st-expired{{color:var(--slate)}} .st-open-ended{{color:#8A4B0F}}
details{{margin-top:.7rem;font-size:.82rem}} summary{{cursor:pointer;color:#5b3d80;font-weight:600}}
.clauses{{padding-left:1rem;margin:.4rem 0}} .clauses li{{margin:.35rem 0}}
q{{display:block;font-family:var(--serif);font-style:italic;font-size:.95rem;color:#222;margin:.1rem 0}}
.src,.blank,.rec,.excluded{{font-size:.72rem;color:var(--slate)}} .rec a{{color:#5b3d80}}
.nw{{white-space:nowrap}}
#sheet td:nth-child(1),#sheet td:nth-child(6),#sheet td:nth-child(7){{white-space:nowrap}}
.controls{{display:flex;gap:.5rem;flex-wrap:wrap;margin:.6rem 0}}
.controls input,.controls select{{font:inherit;padding:.35rem .5rem;border:1px solid var(--line);border-radius:4px;background:#fff}}
.btn{{display:inline-block;background:var(--black);color:#fff;padding:.4rem .8rem;border-radius:4px;text-decoration:none;font-size:.85rem}}
footer{{padding-bottom:3rem;font-size:.8rem;color:var(--slate)}}
@media(max-width:600px){{.visual{{height:240px}} .stat b{{font-size:1.4rem}}}}
</style>
</head>
<body>
<header>
<h1>{nowrap_last(title)}</h1>
<p class="lede">Contracts that Ohio cities, counties, school districts, universities, port authorities, libraries and other public bodies signed with lobbying firms, as produced by those bodies under Ohio's Public Records Act. Each card shows what the contract itself says, with the words quoted and the page given. Blank means the record does not state it, or the text could not be read with confidence.</p>
</header>
<main>
<section class="stats" aria-label="Totals">
<div class="stat"><b>{S["contracts"]}</b><span>contracts</span></div>
<div class="stat"><b>{S["bodies"]}</b><span>public bodies</span></div>
<div class="stat"><b>{S["firms"]}</b><span>lobbying firms</span></div>
<div class="stat"><b>{S["lobbyists"]}</b><span>lobbyists named</span></div>
<div class="stat"><b>{money(S["active_monthly"] + S["open_ended_monthly"])}</b><span>a month under {S["active"] + S["open_ended"]} contracts in force today</span></div>
<div class="stat"><b>{money((S["active_monthly"] + S["open_ended_monthly"]) * 12)}</b><span>a year at that rate</span></div>
<div class="stat"><b>{S["over_30_days"]}</b><span>run longer than 30 days</span></div>
<div class="stat"><b>{S["under_year"]}</b><span>run 2 to 10 months</span></div>
<div class="stat"><b>{S["one_year"]}</b><span>run about 1 year</span></div>
<div class="stat"><b>{S["two_year"]}</b><span>run 14 months to 2 years</span></div>
<div class="stat"><b>{S["three_year"]}</b><span>run over 2 and up to 3 years</span></div>
<div class="stat"><b>{S["three_plus"]}</b><span>run over 3 years</span></div>
<div class="stat"><b>{med}</b><span>median term</span></div>
<div class="stat"><b>{S["cancel_30"]}</b><span>can be cancelled on 30 days' notice or less</span></div>
</section>
<p class="note">Term shares are of the {S["with_term"]} contracts whose start and end are known; the cancellation share is of the {S["with_notice"]} that state a notice period. "In force" counts {S["active"]} contracts whose stated term includes today ({TODAY.strftime("%B %-d, %Y")}), {money(S["active_monthly"])} a month, plus {S["open_ended"]} with no end date or that renew on their own, {money(S["open_ended_monthly"])} a month. Contracts billed by the year are shown per month at one twelfth. Built {H(built)}.</p>

<h2>{nowrap_last("The contracts, one card each")}</h2>
<p class="note">Scroll sideways. Active contracts first, largest first.</p>
<div class="cards">
{cards}
</div>

<h2>{nowrap_last("By type of public body")}</h2>
<div class="scroll"><table>{THEAD.format("Body type")}{table_rows(by_type, lambda k, rs: k)}</table></div>
<h2>{nowrap_last("By lobbying firm")}</h2>
<div class="scroll"><table>{THEAD.format("Firm")}{table_rows(by_firm, lambda k, rs: FIRM_NAME.get(k, rs[0]["firm"]))}</table></div>

<h2>{nowrap_last("Every contract, as a spreadsheet")}</h2>
<div class="controls"><input id="q" type="search" placeholder="Filter: body, firm, lobbyist" aria-label="Filter">
<select id="ft" aria-label="Body type"><option value="">All body types</option>{''.join(f'<option>{H(k)}</option>' for k in sorted(by_type))}</select>
<select id="fs" aria-label="Status"><option value="">Any status</option><option>active</option><option>open-ended</option><option>expired</option></select>
<a class="btn" href="contracts.csv" download>Download CSV</a> <a class="btn" href="contracts.json">JSON</a></div>
<div class="scroll"><table id="sheet"><thead><tr>{''.join(f'<th data-k="{c}">{H(c.replace("_", " "))}</th>' for c in SHEET_COLS)}</tr></thead><tbody></tbody></table></div>
</main>
<footer>
<p>Sources: each contract was produced by the public body named on it in answer to a public-records request (the request number is on each card). Figures come from the contract text; a figure is shown only when its words were found on the page cited. Where two records cover one agreement, it is counted once.</p>
</footer>
<script>
const rows={json.dumps(sheet)};
const cols={json.dumps(SHEET_COLS)};
let sortK=null,dir=1;
const num=v=>v!==""&&!isNaN(v);
function draw(){{
 const q=document.getElementById("q").value.toLowerCase(),t=document.getElementById("ft").value,s=document.getElementById("fs").value;
 const rs=rows.filter(r=>(!q||(r.body+" "+r.firm+" "+r.lobbyists).toLowerCase().includes(q))&&(!t||r.body_type===t)&&(!s||r.status_today===s))
  .sort((a,b)=>{{if(!sortK)return 0;const x=a[sortK],y=b[sortK];return (num(x)&&num(y)?x-y:String(x).localeCompare(String(y)))*dir}});
 document.querySelector("#sheet tbody").innerHTML=rs.map(r=>"<tr>"+cols.map(c=>{{let v=r[c]??"";if((c==="monthly_equivalent"||c==="annual_value")&&v!=="")v="$"+Math.round(v).toLocaleString();
  if(c==="id")v='<a href="#'+r.id+'">'+r.id+'</a>';else v=String(v).replace(/[<>&]/g,m=>({{"<":"&lt;",">":"&gt;","&":"&amp;"}})[m]);return "<td>"+v+"</td>"}}).join("")+"</tr>").join("");
}}
document.querySelectorAll("#sheet th").forEach(th=>th.onclick=()=>{{const k=th.dataset.k;dir=sortK===k?-dir:1;sortK=k;draw()}});
["q","ft","fs"].forEach(i=>document.getElementById(i).oninput=draw);
draw();
</script>
</body>
</html>
'''
open(os.path.join(OUT, "index.html"), "w", encoding="utf-8").write(page)
print(f"built {OUT}/index.html + contracts.json: {S['contracts']} contracts, {S['bodies']} bodies, active ${S['active_monthly']:,.0f}/mo")
