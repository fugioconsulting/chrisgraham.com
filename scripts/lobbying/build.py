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
def _csv(name):
    f = os.path.join(D, name)
    return list(csv.DictReader(open(f, encoding="utf-8"))) if os.path.exists(f) else []
_slug0 = lambda name: re.sub(r"[^a-z0-9]+", "-", re.sub(r"\b[a-z]\.\s*|,?\s*(iii|jr\.?|ii)\b", "", name.lower())).strip("-")
BIOS = {_slug0(b["name"]): b for b in _csv("lobbyist_bios.csv")}
CONTACTS = {_slug0(c["name"]): c for c in _csv("lobbyist_contacts.csv")} if os.environ.get("LOBBYING_CONTACTS") == "1" else {}
NOCON = _csv("lobbyists_no_contracts.csv")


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
    return f'''<article class="card{' muted' if r.get('excluded') else ''}" id="{H(r['id'])}" data-type="{H(r['body_type'])}" data-status="{H(r['status_today'])}" data-q="{H((r['body'] + ' ' + r['firm'] + ' ' + r['lobbyists']).lower())}">
<div class="visual">{('<div class="faces">' + faces + '</div>') if faces else ''}<a class="pg" href="{H(r.get("record") or "#" + r["id"])}">{page}</a></div>
<div class="facts">
<p class="kicker">{H(r["body_type"])}</p>
<h3>{nowrap_last(r["body"])}</h3>
<p class="firm">{H(r["firm"])}{(" &middot; " + H(", ".join(ppl))) if ppl else ""}</p>
<dl class="kv">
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

# ---------- lobbyist cards: the grooming tracker's layout (face first, one card per person) ----------
PERSON = {}
for r in live:
    for pn in people(r):
        d = PERSON.setdefault(slug(pn), {"name": pn, "rows": []})
        if len(pn) > len(d["name"]):
            d["name"] = pn
        if r not in d["rows"]:
            d["rows"].append(r)
SILHOUETTE = '<svg viewBox="0 0 100 100" aria-hidden="true"><path d="M50 18c-9 0-16 8-16 18 0 8 4 15 10 18-14 3-24 12-24 24v6h60v-6c0-12-10-21-24-24 6-3 10-10 10-18 0-10-7-18-16-18z"/></svg>'


EXTRA = ["not_to_exceed", "hourly_rate", "reporting_cadence", "conflict_of_interest_clause", "assignment_subcontract", "indemnification", "insurance", "privilege_claim", "governing_law", "expenses"]


def months_between(a, b):
    try:
        x, y = datetime.date.fromisoformat(a), datetime.date.fromisoformat(b)
        return max(0, (y.year - x.year) * 12 + y.month - x.month)
    except (TypeError, ValueError):
        return None


def cvalue(r):
    t, m, a = num(r.get("term_months")), num(r.get("monthly_equivalent")), num(r.get("annual_value"))
    if t and a:
        return a * t / 12
    if t and m:
        return m * t
    return todate(r) or None  # no stated term: the value so far


def todate(r):
    m = num(r.get("monthly_equivalent"))
    if not m or not r.get("start"):
        return 0
    end = r.get("end") or TODAY.isoformat()
    n = months_between(r["start"], min(end, TODAY.isoformat()))
    return m * n if n else 0


def vsum(rs, f):
    return sum((f(x) or 0) for x in rs)


def contract_li(x):
    dot = {"active": "In force", "open-ended": "Open-ended"}.get(x["status_today"], "Expired")
    fee = (money(x["monthly_equivalent"]) + " a month") if num(x.get("monthly_equivalent")) else "fee not stated"
    terms = []
    span = (nice(x["start"]) if x.get("start") else "?") + " to " + (nice(x["end"]) if x.get("end") else "open")
    terms.append(("Dates", span))
    if x.get("term_months"):
        terms.append(("Term", x["term_months"] + " months"))
    terms.append(("Renewal", {"auto": "Auto-renews", "option": "Option to renew", "none": "Does not renew"}.get(x.get("renewal"), "Not stated")))
    c = cancel30(x)
    nd = x.get("termination_notice_days")
    terms.append(("Cancel", ("Yes, " + nd + " days notice" if nd else "Yes") if c == "yes" else ("No, " + nd + " days notice" if nd else "Not stated") if c == "no" else "Not stated"))
    if x.get("termination_who"):
        terms.append(("Who can cancel", x["termination_who"]))
    for f in EXTRA:
        v = fmt(f, x.get(f))
        if v:
            terms.append((LABEL.get(f, f.replace("_", " ").capitalize()), v if len(v) < 160 else v[:157] + "..."))
    dl = "".join(f"<div><dt>{H(k)}</dt><dd>{H(v)}</dd></div>" for k, v in terms)
    return (f'<li><details><summary>{H(x["body"])} <span class="dim"> &middot; {dot} &middot; {fee}</span></summary>'
            f'<dl class="terms">{dl}</dl><a href="#{H(x["id"])}" data-go="{H(x["id"])}">Open the full contract card</a></details></li>')


def go_to(rs):
    from collections import Counter
    def mode(vals):
        vals = [v for v in vals if v]
        if not vals:
            return None, 0
        v, n = Counter(vals).most_common(1)[0]
        return v, n
    known = [x for x in rs if cancel30(x)]
    c30 = sum(1 for x in known if cancel30(x) == "yes")
    t, tn = mode([x.get("term_months") for x in rs])
    ren, rn = mode([x.get("renewal") for x in rs])
    nd, nn = mode([x.get("termination_notice_days") for x in rs])
    who, wn = mode([x.get("termination_who") for x in rs])
    parts = []
    if t:
        parts.append(f"{t}-month term" + (f" ({tn} of {len(rs)})" if len(rs) > 1 else ""))
    if ren:
        parts.append({"auto": "auto-renews", "option": "option to renew", "none": "does not renew"}.get(ren, ren))
    if nd:
        parts.append(f"{nd} days notice to cancel" + (f", by {who}" if who else ""))
    return c30, len(known), "; ".join(parts)


def person_card(k, d):
    rs = d["rows"]
    ph = photos.get(k, {})
    bio = BIOS.get(k, {})
    force = [x for x in rs if x["status_today"] in ("active", "open-ended")]
    past = [x for x in rs if x not in force]
    st = "force" if force else "expired"
    mon = sum(num(x["monthly_equivalent"]) or 0 for x in force)
    firms = []
    for x in rs:
        fn = FIRM_NAME.get(NFIRM(x["firm"]), x["firm"])
        if fn not in firms:
            firms.append(fn)
    bodies = sorted({x["body"] for x in rs})
    ages = []
    for bname in bodies:
        rr = [x for x in rs if x["body"] == bname]
        st0 = min((x["start"] for x in rr if x.get("start")), default="")
        en0 = max((x["end"] for x in rr if x.get("end")), default="")
        live_b = any(x in force for x in rr)
        m = months_between(st0, TODAY.isoformat() if live_b or not en0 else min(en0, TODAY.isoformat())) if st0 else None
        if m is not None:
            ages.append(m)
    c30, c30n, usual = go_to(rs)
    avg = (sum(ages) / len(ages) / 12) if ages else None
    avg_s = (f"{avg:.1f} years" if avg >= 1 else f"{round(avg * 12)} months") if avg is not None else "Not stated"
    has_photo = ph.get("status") == "found" and ph.get("photo")
    if has_photo:
        pic = f'<img loading="lazy" src="img/people/{H(ph["photo"])}" alt="{H(d["name"])}" width="300" height="300">'
    else:
        top = sorted(rs, key=lambda x: ({"active": 0, "open-ended": 1}.get(x["status_today"], 2), -(num(x["monthly_equivalent"]) or 0)))[0]
        pic = f'<img class="pg" loading="lazy" src="img/pages/{H(top["id"])}.jpg" alt="First page of the contract with {H(top["body"])}" width="300" height="300"><span class="phnote">Their contract, no photo yet</span>'
    pill = "In force" if st == "force" else "Expired"
    yrs = bio.get("years_registered") or ""
    first = bio.get("first_year_registered") or ""
    reg = (f"{yrs} years" + (f" (since {first})" if first else "")) if yrs and yrs.lower() != "not found" else "Not found yet"
    prev = (bio.get("previous_roles") or "").strip()
    prev_s = prev if prev and prev.lower() != "not found" else ""
    ex = (bio.get("former_legislator") or "").lower() == "yes"
    badge = '<span class="ex">Former legislator</span>' if ex else ""
    stats_html = (f'<dl class="bstats"><div><dt>Clients</dt><dd>{len(bodies)}</dd></div><div><dt>Contracts</dt><dd>{len(rs)}</dd></div>'
                  f'<div><dt>Avg client age</dt><dd>{avg_s}</dd></div><div><dt>Registered</dt><dd>{H(reg)}</dd></div>'
                  f'<div><dt>In force</dt><dd>{money(mon) + " a month" if mon else ("No fee stated" if force else "None")}</dd></div>'
                  f'<div><dt>30-day cancel</dt><dd>{(str(c30) + " of " + str(c30n) + " contracts") if c30n else "Not stated"}</dd></div>'
                  f'<div><dt>Total contract value</dt><dd>{money(vsum(rs, cvalue)) if vsum(rs, cvalue) else "Not stated"}</dd></div></dl>')
    ct = CONTACTS.get(k, {})
    contact = ""
    if ct.get("phone") or ct.get("email"):
        digits = re.sub(r"[^0-9+]", "", ct.get("phone", ""))
        contact = '<p class="contact">' + (f'<a href="tel:{H(digits)}">{H(ct["phone"])}</a>' if ct.get("phone") else "") + (f'<a href="mailto:{H(ct["email"])}">{H(ct["email"])}</a>' if ct.get("email") else "") + "</p>"
    usualline = f'<p class="prev"><b>Their usual terms:</b> {H(usual)}</p>' if usual else ""
    prevline = f'<p class="prev"><b>Before:</b> {H(prev_s)}</p>' if prev_s else '<p class="prev dim">Before: not found yet</p>'
    fl = "".join(contract_li(x) for x in sorted(force, key=lambda x: -(num(x["monthly_equivalent"]) or 0)))
    pl = "".join(contract_li(x) for x in sorted(past, key=lambda x: x.get("end") or "", reverse=True))
    det = ""
    if fl:
        det += f'<details class="cl" open><summary>In force ({len(force)})</summary><ul>{fl}</ul></details>'
    if pl:
        det += f'<details class="cl"><summary>Past and expired ({len(past)})</summary><ul>{pl}</ul></details>'
    q = (d["name"] + " " + " ".join(firms) + " " + " ".join(bodies) + " " + prev_s).lower()
    return (f'<article class="pcard {st}" data-state="{st}" data-kind="lobbyist" data-photo="{1 if has_photo else 0}" data-ex="{1 if ex else 0}" data-mon="{mon:.0f}" data-q="{H(q)}">'
            f'<div class="pphoto">{pic}<span class="ppill">{pill}</span></div><div class="pmeta"><h3>{nowrap_last(d["name"])}</h3>{badge}'
            f'<p class="pfirm">{H(" · ".join(firms))}</p>{contact}{stats_html}{usualline}{prevline}{det}</div></article>')


def person_key(kv):
    k, d = kv
    return (photos.get(k, {}).get("status") != "found", not any(x["status_today"] in ("active", "open-ended") for x in d["rows"]),
            -sum(num(x["monthly_equivalent"]) or 0 for x in d["rows"] if x["status_today"] in ("active", "open-ended")), d["name"])


porder = sorted(PERSON.items(), key=person_key)
pcards = "\n".join(person_card(k, d) for k, d in porder if photos.get(k, {}).get("status") == "found")
pcards_nophoto = "\n".join(person_card(k, d) for k, d in porder if photos.get(k, {}).get("status") != "found")
n_people = len(porder)
n_photo = sum(1 for k, d in porder if photos.get(k, {}).get("status") == "found")
n_force_people = sum(1 for k, d in porder if any(x["status_today"] in ("active", "open-ended") for x in d["rows"]))


def nocon_card(x):
    ph = x.get("photo") or ""
    pic = f'<img loading="lazy" src="img/people/{H(ph)}" alt="{H(x["name"])}" width="300" height="300">' if ph else f'<div class="nophoto">{SILHOUETTE}<span>No photo yet</span></div>'
    return (f'<article class="pcard expired" data-state="none" data-kind="lobbyist" data-q="{H((x["name"] + " " + x.get("firm", "")).lower())}"><div class="pphoto">{pic}<span class="ppill">No contract yet</span></div>'
            f'<div class="pmeta"><h3>{H(x["name"])}</h3><p class="pfirm">{H(x.get("firm", ""))}</p>'
            f'<p class="prev">{H(x.get("notes", ""))}</p></div></article>')


nocon_cards = "\n".join(nocon_card(x) for x in NOCON) or '<p class="pnote">None added yet. Lobbyists we have not found a contract for will appear here.</p>'


# ---------- employers tab (public bodies) ----------
BODY = defaultdict(list)
for r in live:
    BODY[r["body"]].append(r)


def body_row(bname, rs):
    force = [x for x in rs if x["status_today"] in ("active", "open-ended")]
    mon = vsum(force, lambda x: num(x["monthly_equivalent"]))
    tv = vsum(rs, cvalue)
    firms = sorted({FIRM_NAME.get(NFIRM(x["firm"]), x["firm"]) for x in rs})
    ppl = sorted({pn for x in rs for pn in people(x)})
    items = "".join(contract_li(x).replace("</summary>", f' &middot; {H(FIRM_NAME.get(NFIRM(x["firm"]), x["firm"]))}</summary>', 1) for x in sorted(rs, key=lambda x: x.get("start") or "", reverse=True))
    typ = rs[0]["body_type"]
    st = "force" if force else "expired"
    q = (bname + " " + typ + " " + " ".join(firms) + " " + " ".join(ppl)).lower()
    return (f'<details class="erow {st}" data-state="{st}" data-kind="employer" data-type="{H(typ)}" data-q="{H(q)}"><summary><span class="en">{H(bname)}</span>'
            f'<span class="et">{H(typ)}</span><span class="ev">{len(rs)} contract{"s" if len(rs) != 1 else ""}</span>'
            f'<span class="ev">{(money(mon) + "/mo") if mon else "none in force"}</span><span class="ev">{money(tv) if tv else "n/a"} total</span></summary>'
            f'<p class="prev">{H(", ".join(firms))} &middot; {H(", ".join(ppl))}</p><ul class="eul">{items}</ul></details>')


erows = "\n".join(body_row(b, rs) for b, rs in sorted(BODY.items(), key=lambda kv: (-vsum(kv[1], cvalue), kv[0])))
JLEC = _csv("jlec_public_employers.csv")
have = {b.lower() for b in BODY}
enone = "".join(f'<details class="erow none" data-state="none" data-kind="employer" data-type="{H(j.get("body_type", ""))}" data-q="{H((j["employer_name"] + " " + j.get("lobbyists_registered_for_them", "") + " " + j.get("firm(s)", "")).lower())}"><summary><span class="en">{H(j["employer_name"])}</span><span class="et">{H(j.get("body_type", ""))}</span><span class="ev">No contract on file</span><span class="ev">{H(j.get("our_status", ""))}</span><span class="ev"></span></summary><p class="prev">Registered lobbyists: {H(j.get("lobbyists_registered_for_them", ""))}</p></details>' for j in JLEC if j.get("is_public_body") == "yes" and j["employer_name"].lower() not in have and j.get("our_status") != "contracts received")
etypes = sorted({r["body_type"] for r in live})
n_bodies = len(BODY)

# ---------- KPIs ----------
force_all = [x for x in live if x["status_today"] in ("active", "open-ended")]
mrr = vsum(force_all, lambda x: num(x["monthly_equivalent"]))
tv_all, todate_all = vsum(live, cvalue), vsum(live, todate)
exp90 = [x for x in live if x["status_today"] == "active" and x.get("end") and TODAY.isoformat() <= x["end"] <= (TODAY + datetime.timedelta(days=90)).isoformat()]
auto_n = sum(1 for x in live if x.get("renewal") == "auto")
largest = max(live, key=lambda x: cvalue(x) or 0)
by_person_mrr = sorted(((vsum([x for x in d["rows"] if x in force_all], lambda x: num(x["monthly_equivalent"])), d["name"]) for k, d in PERSON.items()), reverse=True)
top5 = sum(v for v, _ in by_person_mrr[:5])
by_firm_mrr = sorted(((vsum([x for x in rs if x in force_all], lambda x: num(x["monthly_equivalent"])), FIRM_NAME.get(k, rs[0]["firm"])) for k, rs in by_firm.items()), reverse=True)
kpi = [
    (money(tv_all), "total contract value across all contracts on file"),
    (money(todate_all), "estimated billed to date at the stated fees"),
    (money(mrr), "a month under contracts in force (run rate)"),
    (money(mrr * 12), "a year at that run rate"),
    (money(tv_all / len(live)) if live else "", "average contract value"),
    (money(mrr / len(force_all)) if force_all else "", "average monthly fee in force"),
    (f"{len(exp90)}", "in force contracts that end in the next 90 days" + (f", {money(vsum(exp90, lambda x: num(x['monthly_equivalent'])))} a month" if exp90 else "")),
    (pct(auto_n, len(live)), "renew on their own"),
    (f"{round(100 * top5 / mrr)}%" if mrr else "", "of the monthly run rate belongs to the top 5 lobbyists"),
    (f"{round(100 * by_firm_mrr[0][0] / mrr)}%" if mrr and by_firm_mrr else "", f"of the run rate is one firm: {by_firm_mrr[0][1]}" if by_firm_mrr else ""),
    (money(cvalue(largest)) if cvalue(largest) else "", f"largest contract: {largest['body']}"),
    (f"{len(live)} / {n_bodies}", "contracts / public bodies on file"),
]
kpi_html = "".join(f'<div class="stat"><b>{H(a)}</b><span>{H(b)}</span></div>' for a, b in kpi)


def ltv_table(items, label_head):
    out = "".join(f"<tr><td>{H(n)}</td><td>{c}</td><td>{money(v) if v else 'n/a'}</td><td>{money(m) if m else ''}</td></tr>" for n, c, v, m in items)
    return f'<div class="scroll"><table><tr><th>{label_head}</th><th>Contracts</th><th>Total contract value</th><th>In force per month</th></tr>{out}</table></div>'


top_clients = sorted(((b, len(rs), vsum(rs, cvalue), vsum([x for x in rs if x in force_all], lambda x: num(x["monthly_equivalent"]))) for b, rs in BODY.items()), key=lambda t: -t[2])[:15]
top_people = sorted(((d["name"], len(d["rows"]), vsum(d["rows"], cvalue), vsum([x for x in d["rows"] if x in force_all], lambda x: num(x["monthly_equivalent"]))) for d in PERSON.values()), key=lambda t: -t[2])[:15]
ltv_clients, ltv_people = ltv_table(top_clients, "Client (public body)"), ltv_table(top_people, "Lobbyist")

order = sorted(rows, key=lambda r: (bool(r.get("excluded")), {"active": 0, "open-ended": 1, "expired": 2}.get(r["status_today"], 3), -(num(r["monthly_equivalent"]) or 0)))
cards = "\n".join(card(r) for r in order)
SHEET_COLS = ["id", "body", "body_type", "firm", "lobbyists", "start", "end", "term_months", "status_today", "monthly_equivalent",
              "annual_value", "termination_notice_days", "cancel_30_days", "renewal", "expenses", "governing_law", "excluded"]
sheet = [{k: r.get(k, "") for k in SHEET_COLS + ["record"]} for r in order]
med = f'{round(S["median_term"])} months' if S["median_term"] else "n/a"
title = "Ohio Lobbying Tracker"
desc = f'{S["contracts"]} lobbying contracts held by {S["bodies"]} Ohio public bodies, from public records, with every clause quoted.'

inforce = S["active"] + S["open_ended"]
fm = money(S["active_monthly"] + S["open_ended_monthly"])
types = sorted(by_type, key=lambda k: -len(by_type[k]))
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
<link href="https://fonts.googleapis.com/css2?family=EB+Garamond:ital,wght@0,400;0,600;1,400&display=swap" rel="stylesheet">
<style>
:root{{--bg:#F3EEF9;--paper:#fff;--ink:#3D2459;--ink2:#6B4A8A;--rule:#C4A8E0;--accent:#7B3FAE;--ok:#1d6b33;--warn:#8A4B0F;--serif:"EB Garamond",Garamond,Georgia,serif}}
@media (prefers-color-scheme:dark){{:root{{--bg:#1c1622;--paper:#272031;--ink:#ede7f2;--ink2:#a294b3;--rule:#3d3349;--accent:#c9aee8;--ok:#7fd49a;--warn:#e8b36b}}}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--ink);font-family:var(--serif);font-size:19px;line-height:1.45}}
.wrap{{max-width:1240px;margin:0 auto;padding:0 18px 40px}}
header{{display:grid;grid-template-columns:1fr auto;gap:12px 28px;align-items:end;border-bottom:2px solid var(--ink);padding:26px 0 14px}}
.kicker{{text-transform:uppercase;letter-spacing:.14em;font-size:14px;color:var(--ink2);margin:0}}
h1{{font-size:clamp(34px,6vw,58px);line-height:1.02;margin:4px 0 0;font-weight:600;text-wrap:balance}}
.tag{{text-align:right;color:var(--ink2);font-size:17px}}
.tag .big{{display:block;color:var(--accent);font-size:clamp(34px,5vw,50px);line-height:1;font-weight:600}}
.stats{{display:flex;flex-wrap:wrap;gap:6px 26px;margin:14px 0 4px}}
.stats .row b{{font-size:30px;font-weight:600;color:var(--accent);margin-right:6px}} .stats .row{{font-size:17px;color:var(--ink2)}}
nav.tabs{{display:flex;gap:8px;margin:16px 0 12px;flex-wrap:wrap}}
nav.tabs button,.filters button{{font:inherit;font-size:17px;border:1px solid var(--rule);background:var(--paper);color:var(--ink);padding:7px 16px;border-radius:999px;cursor:pointer;white-space:nowrap}}
nav.tabs button[aria-selected=true],.filters button[aria-pressed=true]{{background:var(--ink);color:var(--bg);border-color:var(--ink)}}
.filters{{display:flex;gap:8px;margin:0 0 12px;flex-wrap:wrap}}
.filters button{{font-size:16px;padding:5px 13px}}
input[type=search]{{font:inherit;font-size:17px;padding:7px 14px;border:1px solid var(--rule);border-radius:999px;background:var(--paper);color:var(--ink);min-width:0;width:100%;max-width:340px;margin:0 0 12px}}
.count{{color:var(--ink2);font-size:16px;margin:0 0 10px}}
.cards{{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:18px}}
.card{{background:var(--paper);border:1px solid var(--rule);border-radius:10px;overflow:hidden;box-shadow:0 2px 10px rgba(61,36,89,.08);display:flex;flex-direction:column}}
.card.muted{{opacity:.6}} .card[hidden]{{display:none}}
.faces{{display:flex;gap:10px;padding:12px 14px 8px;overflow-x:auto}}
.face{{margin:0;flex:0 0 auto;width:78px;text-align:center;font-size:14px;line-height:1.15;color:var(--ink2)}}
.face img{{width:72px;height:72px;border-radius:50%;object-fit:cover;display:block;margin:0 auto 3px;border:2px solid var(--rule)}}
.pg{{display:block;background:#eee;max-height:340px;overflow:hidden;border-top:1px solid var(--rule);border-bottom:1px solid var(--rule)}}
.visual .page{{width:100%;display:block}}
.visual .page.none{{padding:60px 0;text-align:center;color:var(--ink2)}}
.facts{{padding:12px 16px 16px;order:1}} .card .visual{{order:2;border-top:1px solid var(--rule)}}
.facts .kicker{{font-size:13px}}
.card h3{{font-size:25px;line-height:1.1;margin:4px 0;font-weight:600}}
.firm{{font-size:18px;margin:0 0 10px;color:var(--ink2)}}
.kv{{display:grid;grid-template-columns:1fr 1fr;gap:8px 14px;margin:0}}
.kv dt{{font-size:13px;color:var(--ink2);text-transform:uppercase;letter-spacing:.06em}}
.kv dd{{margin:0;font-weight:600;font-size:19px}} .kv small{{font-weight:400;font-size:15px}}
.st-active{{color:var(--ok)}} .st-expired{{color:var(--ink2)}} .st-open-ended{{color:var(--warn)}}
details{{margin-top:12px;font-size:16px}} summary{{cursor:pointer;color:var(--accent);font-weight:600}}
.clauses{{padding-left:18px;margin:8px 0}} .clauses li{{margin:8px 0}}
q{{display:block;font-style:italic;font-size:17px;margin:2px 0}}
.src,.blank,.rec,.excluded{{font-size:14px;color:var(--ink2)}} .rec a{{color:var(--accent)}}
.nw{{white-space:nowrap}}
.statgrid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:12px;margin:6px 0 14px}}
.stat{{background:var(--paper);border:1px solid var(--rule);border-radius:10px;padding:12px 14px}}
.stat b{{display:block;font-size:34px;line-height:1.05;color:var(--accent);font-weight:600}} .stat span{{font-size:16px;color:var(--ink2)}}
.note{{font-size:16px;color:var(--ink2)}}
h2{{font-size:28px;margin:26px 0 8px;border-top:2px solid var(--ink);padding-top:10px}}
table{{border-collapse:collapse;width:100%;font-size:16px;background:var(--paper)}}
th,td{{border-bottom:1px solid var(--rule);padding:6px 9px;text-align:left;vertical-align:top}}
th{{background:var(--bg);position:sticky;top:0;cursor:pointer;white-space:nowrap}}
.scroll{{overflow:auto;max-height:70vh;border:1px solid var(--rule);border-radius:10px}}
#sheet td:nth-child(1),#sheet td:nth-child(6),#sheet td:nth-child(7){{white-space:nowrap}}
a{{color:var(--accent)}}
.btn{{display:inline-block;background:var(--ink);color:var(--bg);padding:7px 16px;border-radius:999px;text-decoration:none;font-size:16px;margin:0 6px 10px 0}}
.pgrid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:18px}}
.pcard{{background:var(--paper);border:1px solid var(--rule);display:flex;flex-direction:column;min-width:0}} .pcard[hidden]{{display:none}}
.pphoto{{position:relative;aspect-ratio:1/1;overflow:hidden;background:var(--bg);border-bottom:3px solid var(--accent)}} .pcard.expired .pphoto{{border-bottom-color:var(--ink2)}}
.pphoto img{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:center top;display:block}}
.nophoto{{position:absolute;inset:0;display:grid;place-items:center;background:var(--rule)}} .nophoto svg{{width:100%;height:100%;display:block;fill:var(--paper)}}
.nophoto span{{position:absolute;left:0;right:0;bottom:36px;text-align:center;font-size:14px;color:var(--ink2);letter-spacing:.04em}}
.ppill{{position:absolute;left:0;bottom:0;font-size:12px;letter-spacing:.06em;text-transform:uppercase;padding:3px 8px;color:#fff;background:var(--accent)}} .pcard.expired .ppill{{background:var(--ink2)}}
.pmeta{{padding:12px 13px 14px;display:flex;flex-direction:column;gap:5px;min-width:0}}
.pmeta h3{{font-size:21px;font-weight:600;margin:0;line-height:1.15;text-wrap:balance}}
.pfirm,.where,.status{{font-size:15.5px;line-height:1.3;margin:0;color:var(--ink2);overflow-wrap:anywhere}} .status{{color:var(--ink)}}
.clients{{list-style:none;margin:6px 0 0;padding:0;font-size:15.5px;line-height:1.3;display:flex;flex-direction:column;gap:5px}} .clients .dim{{color:var(--ink2)}} .clients ul{{list-style:none;padding:6px 0 0;margin:0;display:flex;flex-direction:column;gap:5px}}
.clients summary{{font-weight:400;font-size:15.5px}}
.bstats{{display:grid;grid-template-columns:1fr 1fr;gap:8px 10px;margin:6px 0 2px}} .bstats div{{min-width:0}} .bstats dt{{font-size:13px;color:var(--ink2);letter-spacing:.05em;text-transform:uppercase}} .bstats dd{{margin:0;font-size:17px;font-weight:600;overflow-wrap:anywhere}}
.prev{{font-size:15.5px;margin:4px 0;line-height:1.3}} .prev.dim{{color:var(--ink2)}} .ex{{align-self:flex-start;background:var(--ink);color:var(--bg);font-size:13px;letter-spacing:.06em;text-transform:uppercase;padding:2px 8px}}
.phnote{{position:absolute;left:0;right:0;top:0;background:rgba(61,36,89,.82);color:#fff;font-size:13px;text-align:center;padding:3px}} .pphoto img.pg{{object-position:center top;filter:saturate(.85)}}
details.cl{{margin-top:6px;border-top:1px solid var(--rule);padding-top:6px}} details.cl>summary{{font-size:16px;font-weight:600;cursor:pointer}} details.cl ul{{list-style:none;margin:6px 0 0;padding:0;display:flex;flex-direction:column;gap:8px;font-size:15.5px}}
details.cl li summary{{font-weight:400;cursor:pointer}} .terms{{margin:6px 0;display:grid;gap:5px}} .terms div{{display:grid;grid-template-columns:96px 1fr;gap:8px}} .terms dt{{color:var(--ink2);font-size:14px}} .terms dd{{margin:0;font-size:15px;overflow-wrap:anywhere}}
.psec{{font-size:19px;margin:22px 0 10px;font-weight:600}}
.filters[hidden]{{display:none}} .intro{{font-size:16px;color:var(--ink2);max-width:80ch;margin:0 0 6px;line-height:1.4}} .contact{{display:flex;flex-wrap:wrap;gap:4px 14px;margin:2px 0;font-size:16px}} .contact a{{font-weight:600}}
.erow{{border-top:1px solid var(--rule);padding:8px 0}} .erow summary{{display:grid;grid-template-columns:2.4fr 1fr .9fr .9fr 1.1fr;gap:10px;align-items:baseline;cursor:pointer;font-size:16px}}
.erow .en{{font-weight:600}} .erow .et,.erow .ev{{color:var(--ink2);font-size:15px}} .erow.expired .en{{color:var(--ink2)}} .erow[hidden]{{display:none}} .eul{{list-style:none;padding:6px 0 0 12px;margin:0;display:flex;flex-direction:column;gap:8px}}
@media (max-width:700px){{.erow summary{{grid-template-columns:1fr 1fr}} .erow .en{{grid-column:1/3}}}}
.pnote{{font-size:15px;color:var(--ink2);max-width:72ch;margin:14px 0 0}}
[role=tabpanel][hidden]{{display:none}}
footer{{padding:18px 0;font-size:15px;color:var(--ink2);border-top:1px solid var(--rule);margin-top:26px}}
@media (max-width:520px){{
 body{{font-size:17px}} .wrap{{padding:0 12px 32px}}
 header{{grid-template-columns:1fr}} .tag{{text-align:left}}
 .cards{{grid-template-columns:1fr;gap:12px}} .pgrid{{grid-template-columns:1fr;gap:12px}} .pmeta h3{{font-size:22px}}
 nav.tabs{{flex-wrap:nowrap;gap:6px}} nav.tabs button{{flex:1 1 0;padding:7px 4px;font-size:16px;text-align:center}}
 .filters{{flex-wrap:wrap}}
 .pg{{max-height:420px}} .card h3{{font-size:23px}}
}}
</style>
</head>
<body>
<div class="wrap">
<header>
<div><p class="kicker">Pete the Pigeon &middot; Ohio lobbying</p>
<h1>{nowrap_last(title)}</h1></div>
<div class="tag"><span class="big">{fm} a month</span>under {inforce} contracts in force today</div>
</header>
<p class="intro">In Ohio, lobbyists are not required to reveal their contracts, though in a number of other states every lobbying contract is public. Contracts and proposals between private lobbyists and public institutions are public records in Ohio. Pete the Pigeon has partnered with other advocates to build a custom data set, which includes this lobbyist tracker.</p>
<div class="stats">
<div class="row"><b>{S["contracts"]}</b>contracts</div>
<div class="row"><b>{S["bodies"]}</b>public bodies</div>
<div class="row"><b>{S["firms"]}</b>firms</div>
<div class="row"><b>{n_people}</b>lobbyists</div>
<div class="row"><b>{S["cancel_30"]}</b>cancel on 30 days</div>
</div>
<nav class="tabs" role="tablist">
<button role="tab" aria-selected="true" aria-controls="p-people" data-tab="people">Directory</button>
<button role="tab" aria-selected="false" aria-controls="p-cards" data-tab="cards">Contracts</button>
<button role="tab" aria-selected="false" aria-controls="p-stats" data-tab="stats">Stats</button>
<button role="tab" aria-selected="false" aria-controls="p-sheet" data-tab="sheet">Data</button>
</nav>

<section id="p-people" role="tabpanel">
<div class="filters" id="kind"><button aria-pressed="true" data-v="lobbyist">Lobbyists</button><button aria-pressed="false" data-v="employer">Employers</button></div>
<div class="filters" id="state"><button aria-pressed="true" data-v="">All</button><button aria-pressed="false" data-v="force">In force</button><button aria-pressed="false" data-v="expired">Expired</button><button aria-pressed="false" data-v="none">None</button></div>
<div class="filters" id="etype" hidden><button aria-pressed="true" data-v="">Any body type</button>{"".join(f'<button aria-pressed="false" data-v="{H(t)}">{H(t)}</button>' for t in etypes)}</div>
<input id="dq" type="search" placeholder="Search name, firm, public body" aria-label="Search">
<p class="count" id="dcount"></p>
<div id="lobwrap">
<div class="pgrid">
{pcards}
</div>
<h2 class="psec" id="nophotohead">With contracts on file, no photo yet</h2>
<div class="pgrid">
{pcards_nophoto}
</div>
<h2 class="psec" id="noconhead">No contract found yet</h2>
<div class="pgrid">
{nocon_cards}
</div>
</div>
<div id="empwrap" hidden>
{erows}
{enone}
</div>
<p class="pnote">Pick Lobbyists or Employers, then a contract state. In force and Expired use the contracts we hold. No contract means registered with JLEC, nothing on file yet. Photos come from firm pages or Pete the Pigeon's records, matched by name and employer; without one the card shows the first page of their contract, never a guessed face. Avg client age is how long each public body has been a client. Registered years and Before show Not found yet until proven. Tap a public body or contract for its terms.</p>
</section>

<section id="p-cards" role="tabpanel" hidden>
<input id="cq" type="search" placeholder="Search body, firm, lobbyist" aria-label="Search">
<div class="filters" id="fstatus">
<button aria-pressed="true" data-v="">All</button><button aria-pressed="false" data-v="active">In force</button><button aria-pressed="false" data-v="open-ended">Open-ended</button><button aria-pressed="false" data-v="expired">Expired</button>
</div>
<div class="filters" id="ftype">
<button aria-pressed="true" data-v="">Every body</button>{''.join(f'<button aria-pressed="false" data-v="{H(k)}">{H(k)}</button>' for k in types)}
</div>
<p class="count" id="count"></p>
<div class="cards">
{cards}
</div>
</section>

<section id="p-stats" role="tabpanel" hidden>
<h2>Key numbers</h2>
<div class="statgrid">{kpi_html}</div>
<h2>Lifetime value by client</h2>
{ltv_clients}
<h2>Total contract value by lobbyist</h2>
{ltv_people}
<p class="note">Total contract value is the stated fee over the stated term; where no term is stated it is the fee so far. A contract with more than one lobbyist counts in full for each of them. Billed to date is an estimate from the stated fee and dates, not an invoice.</p>
<h2>Terms</h2>
<div class="statgrid">
<div class="stat"><b>{fm}</b><span>a month under {inforce} contracts in force today</span></div>
<div class="stat"><b>{money((S["active_monthly"] + S["open_ended_monthly"]) * 12)}</b><span>a year at that rate</span></div>
<div class="stat"><b>{S["over_30_days"]}</b><span>run longer than 30 days</span></div>
<div class="stat"><b>{S["under_year"]}</b><span>run 2 to 10 months</span></div>
<div class="stat"><b>{S["one_year"]}</b><span>run about 1 year</span></div>
<div class="stat"><b>{S["two_year"]}</b><span>run 14 months to 2 years</span></div>
<div class="stat"><b>{S["three_year"]}</b><span>run over 2 and up to 3 years</span></div>
<div class="stat"><b>{S["three_plus"]}</b><span>run over 3 years</span></div>
<div class="stat"><b>{med}</b><span>median term</span></div>
<div class="stat"><b>{S["cancel_30"]}</b><span>can be cancelled on 30 days' notice or less</span></div>
</div>
<p class="note">Term shares are of the {S["with_term"]} contracts whose start and end are known; the cancellation share is of the {S["with_notice"]} that state a notice period. "In force" counts {S["active"]} contracts whose stated term includes today ({TODAY.strftime("%B %-d, %Y")}), {money(S["active_monthly"])} a month, plus {S["open_ended"]} with no end date or that renew on their own, {money(S["open_ended_monthly"])} a month. Contracts billed by the year are shown per month at one twelfth. Built {H(built)}.</p>
<h2>{nowrap_last("By type of public body")}</h2>
<div class="scroll"><table>{THEAD.format("Body type")}{table_rows(by_type, lambda k, rs: k)}</table></div>
<h2>{nowrap_last("By lobbying firm")}</h2>
<div class="scroll"><table>{THEAD.format("Firm")}{table_rows(by_firm, lambda k, rs: FIRM_NAME.get(k, rs[0]["firm"]))}</table></div>
</section>

<section id="p-sheet" role="tabpanel" hidden>
<input id="q" type="search" placeholder="Filter: body, firm, lobbyist" aria-label="Filter">
<div class="filters"><a class="btn" href="contracts.csv" download>Download CSV</a><a class="btn" href="contracts.json">JSON</a></div>
<div class="scroll"><table id="sheet"><thead><tr>{''.join(f'<th data-k="{c}">{H(c.replace("_", " "))}</th>' for c in SHEET_COLS)}</tr></thead><tbody></tbody></table></div>
</section>

<footer>Pete the Pigeon &middot; petethepigeon.com &middot; built from public records</footer>
</div>
<script>
const rows={json.dumps(sheet)};
const cols={json.dumps(SHEET_COLS)};
let sortK=null,dir=1;
const num=v=>v!==""&&!isNaN(v);
function draw(){{
 const q=document.getElementById("q").value.toLowerCase();
 const rs=rows.filter(r=>!q||(r.body+" "+r.firm+" "+r.lobbyists).toLowerCase().includes(q))
  .sort((a,b)=>{{if(!sortK)return 0;const x=a[sortK],y=b[sortK];return (num(x)&&num(y)?x-y:String(x).localeCompare(String(y)))*dir}});
 document.querySelector("#sheet tbody").innerHTML=rs.map(r=>"<tr>"+cols.map(c=>{{let v=r[c]??"";if((c==="monthly_equivalent"||c==="annual_value")&&v!=="")v="$"+Math.round(v).toLocaleString();
  if(c==="id")v='<a href="#'+r.id+'" data-go="'+r.id+'">'+r.id+'</a>';else v=String(v).replace(/[<>&]/g,m=>({{"<":"&lt;",">":"&gt;","&":"&amp;"}})[m]);return "<td>"+v+"</td>"}}).join("")+"</tr>").join("");
}}
document.querySelectorAll("#sheet th").forEach(th=>th.onclick=()=>{{const k=th.dataset.k;dir=sortK===k?-dir:1;sortK=k;draw()}});
document.getElementById("q").oninput=draw;draw();
function show(t){{document.querySelectorAll("nav.tabs button").forEach(b=>b.setAttribute("aria-selected",b.dataset.tab===t));
 document.querySelectorAll("[role=tabpanel]").forEach(p=>p.hidden=p.id!=="p-"+t)}}
document.querySelectorAll("nav.tabs button").forEach(b=>b.onclick=()=>show(b.dataset.tab));
let dk="lobbyist",ds="",dt="";
function dfilt(){{const q=document.getElementById("dq").value.toLowerCase();let n=0,tot=0;
 document.getElementById("lobwrap").hidden=dk!=="lobbyist";document.getElementById("empwrap").hidden=dk!=="employer";document.getElementById("etype").hidden=dk!=="employer";
 document.querySelectorAll("#p-people [data-kind]").forEach(c=>{{if(c.dataset.kind!==dk)return;tot++;const ok=(!ds||c.dataset.state===ds)&&(dk!=="employer"||!dt||c.dataset.type===dt)&&(!q||(c.dataset.q||"").includes(q));c.hidden=!ok;if(ok)n++}});
 const vis=sel=>[...document.querySelectorAll(sel)].some(c=>!c.hidden);
 const grids=document.querySelectorAll("#lobwrap .pgrid");
 document.getElementById("nophotohead").hidden=!vis("#lobwrap .pgrid:nth-of-type(2) .pcard");document.getElementById("noconhead").hidden=!vis("#lobwrap .pgrid:nth-of-type(3) .pcard");
 document.getElementById("dcount").textContent=n+" of "+tot+(dk==="lobbyist"?" lobbyists. Photos first, then in force, largest first.":" public bodies. Largest contract value first.")}}
const bind=(id,set)=>document.querySelectorAll("#"+id+" button").forEach(b=>b.onclick=()=>{{document.querySelectorAll("#"+id+" button").forEach(x=>x.setAttribute("aria-pressed",x===b));set(b.dataset.v);dfilt()}});
bind("kind",v=>dk=v);bind("state",v=>ds=v);bind("etype",v=>dt=v);document.getElementById("dq").oninput=dfilt;dfilt();
let st="",ty="";
function filt(){{const q=document.getElementById("cq").value.toLowerCase();let n=0;
 document.querySelectorAll(".card").forEach(c=>{{const ok=(!st||c.dataset.status===st)&&(!ty||c.dataset.type===ty)&&(!q||c.dataset.q.includes(q));c.hidden=!ok;if(ok)n++}});
 document.getElementById("count").textContent=n+" of "+document.querySelectorAll(".card").length+" records. In force first, largest first."}}
function pills(id,set){{document.querySelectorAll("#"+id+" button").forEach(b=>b.onclick=()=>{{document.querySelectorAll("#"+id+" button").forEach(x=>x.setAttribute("aria-pressed",x===b));set(b.dataset.v);filt()}})}}
pills("fstatus",v=>st=v);pills("ftype",v=>ty=v);document.getElementById("cq").oninput=filt;filt();
document.addEventListener("click",e=>{{const a=e.target.closest("[data-go]");if(a){{e.preventDefault();show("cards");st="";ty="";document.getElementById("cq").value="";filt();const c=document.getElementById(a.dataset.go);if(c)c.scrollIntoView()}}}});
</script>
</body>
</html>
'''
open(os.path.join(OUT, "index.html"), "w", encoding="utf-8").write(page)
print(f"built {OUT}/index.html + contracts.json: {S['contracts']} contracts, {S['bodies']} bodies, active ${S['active_monthly']:,.0f}/mo")
