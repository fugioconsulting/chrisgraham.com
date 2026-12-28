#!/usr/bin/env python3
"""No network. Run: python3 scripts/grooming/test_follow.py"""
import json, os, shutil, tempfile, email.utils, datetime
import crawl
T = tempfile.mkdtemp(); D = os.path.join(T, "g"); shutil.copytree(crawl.D, D); crawl.D = D; crawl.PAUSE = 0
json.dump([], open(D + "/candidates.json", "w")); open(D + "/follow.json", "w").write("{}")
pub = email.utils.format_datetime(datetime.datetime.now(datetime.timezone.utc)).replace("+0000", "GMT")
rss = lambda *t: ("<rss><channel>" + "".join(f"<item><title>{x} - WXYZ</title><link>https://news.google.com/rss/articles/{abs(hash(x))}</link><pubDate>{pub}</pubDate><source url='x'>WXYZ</source></item>" for x in t) + "</channel></rss>").encode()
asked = []
def fake(url, timeout=20, ua=None):
    asked.append(url)
    if "bing.com" in url: return b"<rss><channel></channel></rss>"
    return rss("Former band director pleads guilty", "Jane Doe Obituary", "Weather for Tuesday")
crawl.get = fake
cols, cases, exc, by_id, seen, dis = crawl.load()
crawl.follow(by_id, seen, dis, cases, set())
assert len(asked) == min(30, sum(map(crawl.still_open, cases)))
assert by_id and all(c["title"].startswith("Former band director") and c["matches"] and c["follow"] for c in by_id.values())
first = set(json.load(open(D + "/follow.json"))); asked.clear(); crawl.follow({}, {}, dis, cases, set())
assert len(set(json.load(open(D + "/follow.json"))) - first) > 0, "second day moves on to people not checked yet"
# a story naming a listed person waits for the judge instead of being thrown away unread
c = cases[0]; crawl.FEEDS = [("google", "x")]
crawl.get = lambda u, timeout=20, ua=None: rss(f"{c['name']} sentenced for grooming in Ohio") if u == "x" else b"<rss><channel></channel></rss>"
crawl.sweep(); q = json.load(open(D + "/candidates.json"))
assert any(x["matches"] == c["name"] and x["follow"] for x in q), q
# judge's coverage verdict with story=true puts it on the card, once, and never a social post
x = next(x for x in q if x["matches"] == c["name"]); f = T + "/v.json"
json.dump([{"id": x["id"], "verdict": "coverage", "matches": c["name"], "story": True, "url": "https://www.wxyz-news.com/a", "date": "2026-12-28", "outlet": "WXYZ"}], open(f, "w")); crawl.apply(f)
assert "https://www.wxyz-news.com/a" in crawl.story_urls() and not crawl.add_story(c["name"], "https://www.wxyz-news.com/a") and not crawl.add_story(c["name"], "https://facebook.com/x")
# a push-back stops the run at once
import urllib.error; n = []
def no(u, timeout=20, ua=None): n.append(u); raise urllib.error.HTTPError(u, 429, "slow down", {}, None)
crawl.get = no; crawl.follow({}, {}, dis, cases, set()); crawl.counties({}, {}, dis, cases, set(), 14); assert len(n) == 2, len(n)
shutil.rmtree(T); print("follow-up ok")
