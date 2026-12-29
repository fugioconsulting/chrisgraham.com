#!/usr/bin/env python3
"""Find new Ohio grooming-charge stories and queue them, then apply the judge's verdicts. Stdlib only, no paid API.
  python3 scripts/grooming/crawl.py               sweep the news feeds (GitHub Actions, daily at 5am ET)
  python3 scripts/grooming/crawl.py --counties 90 only the county searches, that many days back (the sweep runs 14)
  python3 scripts/grooming/crawl.py --follow      only the per-person follow-up (the sweep runs it too)
  python3 scripts/grooming/crawl.py --apply FILE  apply the verdicts the Claude scheduled task on Chris's Mac wrote (JUDGE.md)
A story about someone already listed is queued too, marked "follow", because it may carry a plea, verdict or sentence. (Until
2026-12-28 those were thrown away unread, which is how Imler's guilty plea was missed.) The sweep also searches every person whose
case is still open, by name, about every two days; follow.json records when each was last checked. --apply appends a candidate to
cases.csv only when the judge said promote AND the code checks pass: a named person, an Ohio county, a reputable source, a
verbatim quote naming the person and the grooming count, and not already listed. Rejects and coverage go to seen.json; anything
unsure stays queued and is judged again next morning. No person reviews cases."""
import csv, json, os, re, subprocess, sys, hashlib, html, datetime, urllib.request, urllib.parse, urllib.error, ssl, time
import xml.etree.ElementTree as ET
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
D = os.path.join(ROOT, "data", "grooming")
UA = "Mozilla/5.0 (compatible; chrisgraham.com grooming tracker; +https://chrisgraham.com/grooming)"
NOW = datetime.datetime.now(datetime.timezone.utc)
CTX = ssl.create_default_context()

QUERIES = [
    '"charged with grooming" Ohio',
    '"grooming" indicted Ohio',
    '"grooming" "grand jury" Ohio',
    '"grooming" arrested Ohio county',
    '"2907.071"',
    '"counts of grooming" Ohio',
    '"grooming charge" Ohio',
]
FEEDS = []
for q in QUERIES:
    e = urllib.parse.quote(q)
    FEEDS.append(("bing", f"https://www.bing.com/news/search?q={e}&format=rss"))
    FEEDS.append(("google", f"https://news.google.com/rss/search?q={e}&hl=en-US&gl=US&ceid=US:en"))

COUNTIES = """adams allen ashland ashtabula athens auglaize belmont brown butler carroll champaign clark clermont clinton
columbiana coshocton crawford cuyahoga darke defiance delaware erie fairfield fayette franklin fulton gallia geauga greene
guernsey hamilton hancock hardin harrison henry highland hocking holmes huron jackson jefferson knox lake lawrence licking
logan lorain lucas madison mahoning marion medina meigs mercer miami monroe montgomery morgan morrow muskingum noble ottawa
paulding perry pickaway pike portage preble putnam richland ross sandusky scioto seneca shelby stark summit trumbull
tuscarawas union van wert vinton warren washington wayne williams wood wyandot""".split()
CITIES = ["columbus","cleveland","cincinnati","toledo","akron","dayton","youngstown","lorain","elyria","bowling green",
          "mansfield","marysville","westerville","parma","kettering","cuyahoga falls","beavercreek","strongsville","findlay",
          "huber heights","grove city","reynoldsburg","upper arlington","gahanna","westlake","north olmsted","fairborn","massillon",
          "north royalton","garfield heights","zanesville","chillicothe","sandusky","portsmouth","steubenville","xenia","wooster",
          "piqua","tiffin","fremont","bucyrus","celina","deshler","marietta","mcconnelsville","pomeroy","gallipolis","circleville",
          "new lexington","austintown","boardman","canfield","brookfield","cortland","willoughby","wickliffe","oberlin","vermilion",
          "norwalk","port clinton","perrysburg","maumee","sylvania","fostoria","upper sandusky","wapakoneta","minster","germantown",
          "miamisburg","centerville","springboro","new philadelphia","coshocton","bellefontaine","ashtabula","painesville","chardon",
          "van wert","paulding","kenton","wauseon","lima","eaton","batavia","whitewater township","claridon","jackson township"]
CHARGE_WORDS = re.compile(r"\b(charg|indict|arrest|plead|guilty|sentenc|count|convict|bond|jail)", re.I)
COUNTY_SET = {c for c in COUNTIES if c not in ("van", "wert")} | {"van wert"}
GROOM = re.compile(r"\bgroom", re.I)
# Pet grooming: animal or grooming-shop words and no child words. "Pet groomer charged with grooming a 14-year-old" stays in.
PET = re.compile(r"\b(dogs?|cats?|pets?|puppy|puppies|kittens?|animals?|salon|groomers?|kennel|humane)\b", re.I)
CHILD = re.compile(r"\b(child|children|minor|minors|girl|girls|boy|boys|teen|teens|student|juvenile|\d{1,2}-year-old)\b", re.I)
# What the judge's quote must say: grooming as the object of a charge, plea or conviction, or the statute number. "Groomed" never counts.
EVIDENCE_FORMAL = re.compile(r"\b(charged with|charges? of|counts? of|indicted (on|for)|plead(ed|s)? (guilty|no contest) to|convicted of|found guilty of|sentenced (on|for))\b[^.;]{0,120}\bgrooming\b"
                             r"|\bgrooming,? an? (first|second|third|fourth|fifth)[- ]degree (felony|misdemeanor)|\b2907\.071", re.I)
ELSEWHERE = re.compile(r"\b(kentucky|ky\.|indiana|ind\.|illinois|ill\.|michigan|mich\.|pennsylvania|pa\.|west virginia|w\.va\.|krs|federal|u\.s\. (district|attorney))", re.I)
BROWSER_UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
FORMAL = re.compile(r"(charged with|counts? of|charge of|indicted (on|for)|plead(ed|s)? guilty to|convicted of|found guilty of)[^.]{0,140}\bgrooming\b|\bgrooming\b[^.]{0,80}\b(charge|count|indictment|felony|misdemeanor)|2907\.071", re.I)
# Ohio gate: the word Ohio, or an Ohio county name followed by "county" paired with the word Ohio elsewhere, or a known Ohio city.
OHIO = re.compile(r"\bohio\b|\b(" + "|".join(re.escape(c) for c in CITIES) + r")\b", re.I)
OHIO_COUNTY = re.compile(r"\b(" + "|".join(COUNTIES) + r")\s+(county|co\.)", re.I)
OHIO_OUTLETS = ("wcpo","fox19","wlwt","local12","wkrc","wxix","nbc4i","10tv","abc6","myfox28","wbns","wsyx","dispatch.com","cleveland.com",
  "fox8","wkyc","news5cleveland","wews","wkbn","wfmj","wtol","13abc","wtvg","wdtn","whio","dayton247now","daytondailynews","journal-news",
  "sent-trib","bgindependentmedia","richlandsource","mansfieldnewsjournal","geaugamapleleaf","clermontsun","hcpros.org","clermontprosecutor",
  "tiffinohio","northwestsignal","dailyadvocate","record-courier","cantonrep","the-daily-record","timesreporter","newarkadvocate",
  "lancastereaglegazette","chillicothegazette","marionstar","the-news-herald","morningjournal","chroniclet","news-herald","vindy","tribtoday",
  "limaohio","crescent-news","thecourier","advertiser-tribune","sanduskyregister","norwalkreflector","star-beacon","zanesvilletimesrecorder",
  "marysvillematters","delgazette","thisweeknews","ohiocapitaljournal","statenews","wosu","ideastream","wyso","wcbe","wvxu")

# Never promote from these: social posts, forums, mugshot and people-search sites, press-release mills.
UNREPUTABLE = ("facebook.com", "instagram.com", "tiktok.com", "x.com", "twitter.com", "reddit.com", "youtube.com", "nextdoor.com",
  "mugshot", "bustednewspaper", "arrests.org", "jailbase", "recentlybooked", "headtopics", "newsbreak.com", "einpresswire", "prnewswire",
  "medium.com", "substack.com", "blogspot", "wordpress.com", "news.google.com")

def get(url, timeout=20, ua=UA):
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
        return r.read()

def strip_html(s):
    s = re.sub(r"<script.*?</script>|<style.*?</style>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()

def parse_feed(kind, raw):
    out = []
    try: root = ET.fromstring(raw)
    except ET.ParseError: return out
    for it in root.iter("item"):
        t = (it.findtext("title") or "").strip()
        link = (it.findtext("link") or "").strip()
        desc = strip_html(it.findtext("description") or "")
        pub = (it.findtext("pubDate") or "").strip()
        src = ""
        s = it.find("source")
        if s is not None: src = (s.text or "").strip() or s.get("url", "")
        if kind == "bing":
            m = re.search(r"[?&]url=([^&]+)", link)
            if m: link = urllib.parse.unquote(m.group(1))
            if not src:
                m2 = re.search(r"^(.*?) - ", t)
        if kind == "google" and " - " in t and not src:
            t, src = t.rsplit(" - ", 1)
        if not src:
            try: src = urllib.parse.urlparse(link).netloc.replace("www.", "")
            except Exception: pass
        out.append({"title": t, "url": link, "snippet": desc, "published_raw": pub, "source": src, "feed": kind})
    return out

def iso(pub):
    for fmt in ("%a, %d %b %Y %H:%M:%S %Z", "%a, %d %b %Y %H:%M:%S %z"):
        try: return datetime.datetime.strptime(pub, fmt).strftime("%Y-%m-%d")
        except Exception: pass
    return ""

def norm_title(t): return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()
def cid(url, title): return hashlib.sha1((url.rstrip("/") + "|" + norm_title(title)).encode()).hexdigest()[:12]

def norm_name(n): return re.sub(r"[^a-z ]+", "", re.sub(r"\b(jr|sr|ii|iii|iv)\b\.?", "", (n or "").lower())).split()

def flat(t): return " " + " ".join(re.sub(r"[^a-z0-9]+", " ", (t or "").lower()).split()) + " "

def same_person(name, county, row):
    """'same' when first and last name match a row; 'maybe' when only the last name matches in the same county; else None."""
    x, y = norm_name(name), norm_name(row["name"])
    if not x or not y or x[-1] != y[-1]: return None
    if x[0] == y[0]: return "same"
    return "maybe" if county and county.lower() == (row.get("county") or "").lower() else None

def page_has_name(name, text):
    """First name, up to two middle names or initials, last name; or a court record's "LAST, FIRST" order."""
    n, t = norm_name(name), " ".join(norm_name(re.sub(r"[\s,;:]+", " ", text or "")))   # a line break or comma is a word break, not nothing ("Kidd\nFiled" was read as "kiddfiled")
    f, l = re.escape(n[0]), re.escape(n[-1])
    return bool(re.search(rf"\b{f}\b(\s+\w+){{0,2}}\s+{l}\b|\b{l}\s+{f}\b", t))

def passes(v, text, url, cases, excluded, record=False):
    """The code half of the rules. The judge's 'promote' is necessary, never sufficient. text is the page the code itself fetched.
    Returns (ok, reason, route): route 'coverage' when the person or source is already listed, else 'hold' (stays queued)."""
    if v.get("verdict") != "promote": return False, "judge did not say promote", "hold"
    name = (v.get("name") or "").strip(); n = norm_name(name)
    if len(n) < 2: return False, "no full name", "hold"
    county = (v.get("county") or "").replace("County", "").strip()
    if county.lower() not in COUNTY_SET: return False, f"county not in Ohio: {county!r}", "hold"
    host = urllib.parse.urlparse(url).netloc.lower()
    if not host or any(b in host for b in UNREPUTABLE): return False, f"source not reputable: {host or url}", "hold"
    if not record and url.rstrip("/") in {r["source_url"].rstrip("/") for r in cases + excluded}:   # records share a court's search page
        return False, "source already used", "coverage"
    for r in cases:
        m = same_person(name, county, r)
        if m == "same": return False, f"already listed as {r['name']}", "coverage"
        if m == "maybe": return False, f"possible duplicate of {r['name']}; say coverage, or promote by hand after checking", "hold"
    for r in excluded:
        if same_person(name, county, r): return False, f"matches not-counted {r['name']}; excluded.csv decisions are not overridden here", "hold"
    ev = v.get("evidence") or ""
    if not (f" {n[0]} " in flat(ev) and f" {n[-1]} " in flat(ev)): return False, "quote must give first and last name", "hold"
    scope = v.get("record_scope_quote") or "" if record else ""   # e.g. the clerk's line saying the list is its 2907.071 cases
    if not (EVIDENCE_FORMAL.search(ev) or record and re.search(r"\bgrooming\b|2907\.?071", ev + " " + scope, re.I)):
        return False, "quote does not state a formal grooming count", "hold"
    if scope and flat(scope).strip() not in flat(text): return False, "record_scope_quote is not in the record", "hold"
    if ELSEWHERE.search(ev): return False, "quote mentions another state or a federal case", "hold"
    if len(text) < (40 if record else 1500): return False, "page not readable by code (blocked, scanned or too short); give a readable copy in alt_urls", "hold"
    if flat(ev).strip() not in flat(text): return False, "quote is not on the fetched page", "hold"
    if not page_has_name(name, text): return False, "full name not on the fetched page", "hold"
    if not record and not (re.search(r"\bohio\b", text, re.I) or f" {county.lower()} county " in flat(text)):
        return False, "page never says Ohio or the county", "hold"   # a records reply comes from the Ohio court itself
    if "groom" not in (v.get("charges") or "").lower(): return False, "charges do not list grooming", "hold"
    return True, "", ""

def promote(v, url, cases, cols, centroids):
    county = v["county"].replace("County", "").strip().title()
    lat, lon = centroids.get(county, ["", ""])
    thumb = v.get("thumb") or ""
    if thumb and not os.path.exists(os.path.join(ROOT, "docs", "grooming", "img", thumb)): thumb = ""
    row = {k: "" for k in cols}
    row.update(num=str(max([int(c["num"]) for c in cases] + [0]) + 1), name=v["name"].strip(), age=str(v.get("age") or ""),
               city=v.get("city") or "", county=county, charged=v.get("charged") or "", charges=v["charges"],
               companion=v.get("companion") if v.get("companion") in ("hands-on", "exploitation", "none", "unspecified") else "unspecified",
               status=v.get("status") or "Pending",
               resolved=v.get("resolved") if v.get("resolved") in ("convicted", "pleaded guilty", "plea on other counts", "dismissed") else "",
               source_url=url, thumb=thumb, aka=norm_name(v["name"])[-1], summary=v.get("summary") or "", lat=str(lat), lon=str(lon))
    cases.append(row)
    return row

def resolve_google(it):
    """Google News RSS links are opaque redirects. Find the same headline in Bing News, which gives the real URL."""
    q = urllib.parse.quote(f'"{it["title"]}"')
    try:
        for b in parse_feed("bing", get(f"https://www.bing.com/news/search?q={q}&format=rss")):
            if norm_title(b["title"]) == norm_title(it["title"]) and "news.google.com" not in b["url"]: return b["url"]
    except Exception: pass
    return None

def load():
    with open(os.path.join(D, "cases.csv"), encoding="utf-8") as f:
        rd = csv.DictReader(f); cols = rd.fieldnames; cases = list(rd)
    excluded = list(csv.DictReader(open(os.path.join(D, "excluded.csv"), encoding="utf-8")))
    def js(name, empty):   # a missing file is empty; a corrupt one stops the run rather than silently wiping the queue
        p = os.path.join(D, name)
        return json.load(open(p)) if os.path.exists(p) else empty
    cands, seen = js("candidates.json", []), js("seen.json", {})
    dismissed = {l.split("#")[0].strip() for l in open(os.path.join(D, "dismissed.txt")) if l.split("#")[0].strip()}
    return cols, cases, excluded, {c["id"]: c for c in cands}, seen, dismissed

def save(cols, cases, by_id, seen, cases_changed):
    if cases_changed:
        with open(os.path.join(D, "cases.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(cases)
    cands = sorted(by_id.values(), key=lambda c: (c.get("published") or c.get("found_at") or ""), reverse=True)[:200]
    json.dump(cands, open(os.path.join(D, "candidates.json"), "w"), indent=1)
    json.dump(seen, open(os.path.join(D, "seen.json"), "w"), indent=0)
    return cands

def settle(c, status, by_id, seen, note=""):
    if status == "new":
        c["status"] = "new"; by_id[c["id"]] = c; return
    by_id.pop(c["id"], None)
    seen[c["id"]] = {"url": c["url"], "title": c["title"], "first_seen": c.get("found_at") or NOW.isoformat(),
                     "reason": status + (f": {note}" if note else "")}

def listed_in(blob, people):
    """Who a headline is about, as (name, sure). Sure: first and last name, or a curated multi-word aka. Not sure: last name plus
    their town or county; that stays queued with the hint so the judge decides. A bare surname never matches."""
    b = flat(blob); maybe = None
    for c in people:
        n = norm_name(c["name"])
        if page_has_name(c["name"], blob) or any(" " in a.strip() and flat(a) in b for a in (c.get("aka") or "").split(";")):
            return c["name"], True
        places = [p for p in (c.get("city", ""), c.get("county", "")) if p]
        if not maybe and f" {n[-1]} " in b and any(flat(p) in b for p in places): maybe = c["name"]
    return maybe, False

def story_urls():
    p = os.path.join(D, "stories.csv")
    return {r["url"].rstrip("/") for r in csv.DictReader(open(p, encoding="utf-8"))} if os.path.exists(p) else set()

def add_story(name, url, date="", outlet=""):
    """One more news story on a listed person's card. The judge read it and says it is about them; the code only checks the host."""
    host = urllib.parse.urlparse(url).netloc.lower().replace("www.", "")
    if not host or any(b in host for b in UNREPUTABLE) or url.rstrip("/") in story_urls(): return False
    p = os.path.join(D, "stories.csv"); new = not os.path.exists(p)
    with open(p, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new: w.writerow(["name", "date", "url", "outlet"])
        w.writerow([name, date, url, outlet])
    return True

def still_open(c):
    """Cases whose ending we do not have yet: no outcome, or a plea with the sentence still to come."""
    return not c["resolved"] or c["resolved"] != "dismissed" and bool(re.search(r"sentencing|awaiting", c["status"], re.I)) and not re.search(r"\b(years?|months?|life)\b", c["status"], re.I)

PEOPLE_A_DAY, COUNTIES_A_DAY, PAUSE = 30, 22, 2   # every open case about every 2 days, every county every 4 days, 2 seconds apart

def follow(by_id, seen, dismissed, cases, known):
    """Search the news for every open case by the person's name. Headlines rarely name the person ("Former band director pleads
    guilty"), so any crime story the exact-name search returns is queued with the name as a hint; the judge decides if it is them."""
    p = os.path.join(D, "follow.json"); log = json.load(open(p)) if os.path.exists(p) else {}
    people = sorted((c for c in cases if still_open(c)), key=lambda c: log.get(c["name"], "")); total = len(people); people = people[:PEOPLE_A_DAY]; stop = []
    def ask(c):
        if stop: return c, None
        n = [w for w in re.sub(r"\b(Jr|Sr|II|III|IV)\b\.?", "", c["name"]).split() if w]
        q = urllib.parse.quote(f'"{n[0]} {n[-1]}" Ohio'); time.sleep(PAUSE)
        try: raw = get(f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en")
        except urllib.error.HTTPError as e:
            if e.code in (403, 429, 503): stop.append(e.code)   # the feed is pushing back: stop, never work around it
            return c, None
        except Exception: return c, None
        if b"<rss" not in raw[:2000]: stop.append("not RSS"); return c, None
        return c, parse_feed("google", raw)
    got = [ask(c) for c in people]   # one at a time: on 2026-12-28 about 140 quick searches earned a 429
    queued = checked = 0
    for c, items in got:
        if items is None: continue
        checked += 1
        since = (datetime.date.fromisoformat(log.get(c["name"], (NOW - datetime.timedelta(days=30)).strftime("%Y-%m-%d"))) - datetime.timedelta(days=3)).isoformat()
        log[c["name"]] = NOW.strftime("%Y-%m-%d")
        for it in sorted(items, key=lambda x: iso(x["published_raw"]), reverse=True):
            i, d = cid(it["url"], it["title"]), iso(it["published_raw"])
            if not d or d < since or i in seen or i in by_id or i in dismissed: continue
            if re.search(r"\b(obituar|funeral|echovita|legacy\.com|basketball|football|softball stats|roster)", it["title"] + " " + it["source"], re.I): continue
            if not (CHARGE_WORDS.search(it["title"]) or GROOM.search(it["title"]) or flat(c["name"].split()[-1]) in flat(it["title"])): continue
            url = it["url"]
            if url.rstrip("/") in known: continue
            by_id[i] = {"id": i, "title": it["title"], "url": url, "source": it["source"], "published": d, "found_at": NOW.strftime("%Y-%m-%d"),
                        "snippet": it["snippet"][:300], "formal_hint": None, "status": "new", "matches": c["name"], "follow": True}
            queued += 1; print(f"+ follow {c['name']}: {it['title']} [{it['source']}] {d}")
    log = {k: v for k, v in log.items() if k.startswith("county:") or k in {c["name"] for c in cases}}
    json.dump(log, open(p, "w"), indent=0, sort_keys=True)
    print(f"follow-up: {checked} of {total} open cases checked by name today, {queued} stories queued, oldest check {min([log.get(c['name'], 'never') for c in cases if still_open(c)] or ['none'])}" + (f"; STOPPED, feed answered {stop[0]}" if stop else ""))

def counties(by_id, seen, dismissed, cases, known, days):
    """Ask the news feed about each of the 88 counties by name. The seven statewide searches miss grand jury round-ups, whose
    headlines never say grooming ("Fulton County grand jury returns December indictments"); here the page itself is opened and the
    story is queued only when its text states a formal grooming count."""
    from concurrent.futures import ThreadPoolExecutor
    since = (NOW - datetime.timedelta(days=days)).strftime("%Y-%m-%d"); stop = []; done = []
    p = os.path.join(D, "follow.json"); log = json.load(open(p)) if os.path.exists(p) else {}
    names = sorted([c.title() for c in COUNTIES if c not in ("van", "wert")] + ["Van Wert"], key=lambda k: log.get("county:" + k, ""))[:COUNTIES_A_DAY]
    def ask(k):
        if stop: return []
        time.sleep(PAUSE)
        try: raw = get("https://news.google.com/rss/search?q=" + urllib.parse.quote(f'grooming "{k} County" Ohio (indicted OR "grand jury" OR charged OR arrested) when:{days}d') + "&hl=en-US&gl=US&ceid=US:en")
        except urllib.error.HTTPError as e:
            if e.code in (403, 429, 503): stop.append(e.code)
            return []
        except Exception: return []
        if b"<rss" not in raw[:2000]: stop.append("not RSS"); return []
        done.append(k); return parse_feed("google", raw)
    items = [it for k in names for it in ask(k)]
    log.update({"county:" + k: NOW.strftime("%Y-%m-%d") for k in done}); json.dump(log, open(p, "w"), indent=0, sort_keys=True)
    fresh = {}
    for it in items:
        i, d = cid(it["url"], it["title"]), iso(it["published_raw"])
        if not d or d < since or i in seen or i in by_id or i in dismissed or not CHARGE_WORDS.search(it["title"] + " grand jury" * ("grand jury" in it["title"].lower())): continue
        if PET.search(it["title"]) and not CHILD.search(it["title"]): continue
        fresh[i] = (it, d)
    def read(kv):
        i, (it, d) = kv; it = dict(it); url = resolve_google(it) or it["url"]; text = ""
        if "news.google.com" not in url:
            try: text = strip_html(get(url, ua=BROWSER_UA).decode("utf-8", "ignore"))
            except Exception: pass
        return i, it, d, url, text
    queued = 0
    with ThreadPoolExecutor(6) as ex: pages = list(ex.map(read, fresh.items()))
    for i, it, d, url, text in pages:
        if url.rstrip("/") in known: continue
        if len(text) >= 1500 and not (FORMAL.search(text) and re.search(r"\bohio\b", text, re.I)):   # read it: no grooming count
            seen[i] = {"url": url, "title": it["title"], "first_seen": NOW.isoformat(), "reason": "county search: page states no grooming count"}; continue
        if len(text) < 1500 and not GROOM.search(it["title"]): continue   # could not read it and the headline says nothing: ask again tomorrow
        who, sure = listed_in(it["title"] + " " + text[:6000], cases)
        by_id[i] = {"id": i, "title": it["title"], "url": url, "source": it["source"], "published": d, "found_at": NOW.strftime("%Y-%m-%d"),
                    "snippet": it["snippet"][:300], "formal_hint": len(text) >= 1500, "status": "new", "matches": who if sure else None, "follow": bool(sure)}
        queued += 1; print(f"+ county {it['title']} [{it['source']}] {d}" + (f" (names {who})" if sure else ""))
    print(f"county searches: {len(done)} of 88 counties asked today, {len(fresh)} unread stories, {queued} queued" + (f"; STOPPED, feed answered {stop[0]}" if stop else ""))

def sweep():
    cols, cases, excluded, by_id, seen, dismissed = load()
    known = {c["source_url"].rstrip("/") for c in cases} | {e["source_url"].rstrip("/") for e in excluded} | story_urls()

    def classify(c):
        if "news.google.com" in c["url"]:
            real = resolve_google(c)
            if real: c["url"] = real
        if c["url"].rstrip("/") in known: return "known", ""
        who, sure = listed_in(c["title"] + " " + c.get("snippet", ""), cases + excluded)
        c["matches"] = who
        c["follow"] = bool(sure and who in {r["name"] for r in cases})
        if sure and not c["follow"]: return "coverage", who   # on the not-counted list
        try: c["formal_hint"] = bool(FORMAL.search(strip_html(get(c["url"]).decode("utf-8", "ignore"))))
        except Exception: pass
        return "new", ""

    if "--follow" in sys.argv:
        follow(by_id, seen, dismissed, cases, known); save(cols, cases, by_id, seen, False); return
    if "--counties" in sys.argv:
        counties(by_id, seen, dismissed, cases, known, int(sys.argv[2]) if len(sys.argv) > 2 else 14); save(cols, cases, by_id, seen, False); return
    for c in list(by_id.values()):   # tidy the queue: dismissed ids, and stories that became known since
        if c["id"] in dismissed or c["url"].rstrip("/") in dismissed: by_id.pop(c["id"]); continue
        if c.get("follow"): continue   # a follow-up story waits for the judge, with its name hint
        st, note = classify(c); settle(c, st, by_id, seen, note)
    found, ok_feeds = 0, 0
    for kind, furl in FEEDS:
        try: raw = get(furl)
        except Exception as e:
            print(f"feed error {kind}: {e}", file=sys.stderr); continue
        if b"<rss" not in raw[:2000] and b"<feed" not in raw[:2000]:
            print(f"feed error {kind}: not RSS ({len(raw)} bytes)", file=sys.stderr); continue
        ok_feeds += 1; items = parse_feed(kind, raw)
        for it in items:
            if not it["url"] or not it["title"]: continue
            i = cid(it["url"], it["title"])
            if i in seen or i in by_id or i in dismissed: continue
            blob = it["title"] + " " + it["snippet"]
            reason = None
            pubd = iso(it["published_raw"])
            if pubd and pubd < "2025-04-01": reason = "before the law"
            elif not GROOM.search(blob): reason = "no groom word"
            elif PET.search(blob) and not CHILD.search(blob): reason = "pet grooming"
            elif not CHARGE_WORDS.search(blob): reason = "no charge word"
            elif not (OHIO.search(blob) or "ohio" in it["url"].lower()
                      or OHIO_COUNTY.search(blob) and any(o in it["url"].lower() or o in it["source"].lower() for o in OHIO_OUTLETS)
                      or any(o in it["url"].lower() for o in OHIO_OUTLETS)): reason = "not ohio"
            if reason:
                seen[i] = {"url": it["url"], "title": it["title"], "first_seen": NOW.isoformat(), "reason": reason}
                continue
            c = {"id": i, "title": it["title"], "url": it["url"], "source": it["source"], "published": pubd,
                 "found_at": NOW.strftime("%Y-%m-%d"), "snippet": it["snippet"][:300], "formal_hint": None, "status": "new", "matches": None}
            st, note = classify(c); settle(c, st, by_id, seen, note); found += 1
            print(f"+ {it['title']} [{it['source']}] -> {st}")
    follow(by_id, seen, dismissed, cases, known)
    counties(by_id, seen, dismissed, cases, known, 14)
    # Unjudged stories older than 90 days stop showing in the queue; they are logged, not promoted.
    for c in list(by_id.values()):
        if (c.get("published") or c.get("found_at") or "9999") < (NOW - datetime.timedelta(days=90)).strftime("%Y-%m-%d"):
            settle(c, "expired", by_id, seen, (c.get("judge") or {}).get("held") or (c.get("judge") or {}).get("reason") or "never settled")
    cands = save(cols, cases, by_id, seen, False)
    if not ok_feeds:   # don't stamp a sweep fresh when every feed failed; the judge checks this date
        print(f"sweep failed: 0/{len(FEEDS)} feeds returned RSS", file=sys.stderr); sys.exit(1)
    open(os.path.join(D, "last_sweep.txt"), "w").write(NOW.strftime("%Y-%m-%d %H:%M UTC"))
    print(f"sweep done: {ok_feeds}/{len(FEEDS)} feeds ok, {found} new stories, {len(cands)} queued for the judge, {len(seen)} seen")

def apply(path):
    """Apply the judge's verdicts (a JSON list, one object per candidate id; format in JUDGE.md)."""
    cols, cases, excluded, by_id, seen, dismissed = load()
    centroids = json.load(open(os.path.join(D, "county_centroids.json")))
    added = []
    for v in json.load(open(path)):
        c = by_id.get(v.get("id"))
        if not c and v.get("origin") and v.get("url") and v.get("name"):
            # a person found outside the news queue (an FOI records reply, a docket walk): same checks, it just has no queue item yet
            i = cid(v["url"], v["name"])
            if i in seen: print(f"  skip {v['name']}: already settled ({seen[i]['reason']})"); continue
            c = {"id": i, "title": f"{v['origin']}: {v['name']}", "url": v["url"], "source": v["origin"], "published": "",
                 "found_at": NOW.strftime("%Y-%m-%d"), "snippet": "", "status": "new", "matches": None}
            by_id[i] = c
        if not c: print(f"  skip {v.get('id')}: not in the queue"); continue
        verdict = v.get("verdict")
        c["judge"] = {"verdict": verdict, "reason": v.get("reason", ""), "on": NOW.strftime("%Y-%m-%d")}
        if verdict == "promote":
            url, text = v.get("url") or c["url"], ""
            rec = v.get("record_file")
            if rec:   # a clerk's or agency's own reply to the 2907.071 records request (FOI): its text is the page
                try: text = subprocess.run(["pdftotext", "-layout", rec, "-"], capture_output=True, text=True).stdout if rec.lower().endswith(".pdf") \
                            else open(rec, encoding="utf-8", errors="ignore").read()
                except Exception as e: print(f"  cannot read record {rec}: {e}", file=sys.stderr)
            for u in ([] if rec else [url]) + list(v.get("alt_urls") or []):   # the first copy the code itself can read that carries the quote
                if "news.google.com" in u: continue
                try: t = strip_html(get(u, ua=BROWSER_UA).decode("utf-8", "ignore"))
                except Exception as e: print(f"  fetch failed {u}: {e}", file=sys.stderr); continue
                if len(t) >= 1500 and flat(v.get("evidence")).strip() in flat(t): text = t; break
                if not text: text = t
            ok, why, route = passes(v, text, url, cases, excluded, record=bool(rec))
            if ok:
                c["url"] = url
                row = promote(v, url, cases, cols, centroids); added.append(row)
                settle(c, "promoted", by_id, seen, row["name"])
                print(f"  PROMOTED #{row['num']} {row['name']} ({row['county']}) <- {url}")
            elif route == "coverage":
                settle(c, "coverage", by_id, seen, why); print(f"  COVERAGE {v.get('name')}: {why}")
            else:
                c["judge"]["held"] = why; settle(c, "new", by_id, seen)
                print(f"  HELD {v.get('name')}: {why}")
        elif verdict in ("reject", "coverage"):
            who = v.get("matches") or ""
            if verdict == "coverage" and v.get("story") and who in {r["name"] for r in cases}:   # goes on the person's card
                u = v.get("url") or c["url"]
                if add_story(who, u, v.get("date") or c.get("published") or "", v.get("outlet") or ""): print(f"  STORY {who} <- {u}")
            settle(c, "rejected" if verdict == "reject" else "coverage", by_id, seen, v.get("matches") or v.get("reason", ""))
        else:
            settle(c, "new", by_id, seen)
    cands = save(cols, cases, by_id, seen, bool(added))
    print(f"applied: {len(added)} promoted to cases.csv, {len(cands)} still queued")
    return added

if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--apply": apply(sys.argv[2])
    else: sweep()
