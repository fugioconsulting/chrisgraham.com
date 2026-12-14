import json,re,urllib.parse
from gate import fetch,text
M=json.load(open('pete_match.json'))
people=[(o['name'],o['firms']) for o in M]
starts=['https://www.cjrgroup.net/our-team','https://www.govstrategies.com/our-team/','https://www.wyncroftstrategies.com/meetourfounder','https://northcoaststrategy.com','https://www.byersminton.com/our-team/','https://www.thecredocompany.com','https://www.wyncroftstrategies.com/about','https://www.dsdadvisorsllc.com/about','https://hickspartners.com/','https://www.sgigroup.net','https://www.sundaycreekhorizons.com/team','https://www.sundaycreekhorizons.com/about','https://lnegroup.com/team','https://siekmanandsiekman.com/meet-the-team/','https://bowershinman.com/our-team/','https://www.statehouseimpact.com/about-us','https://montrosegroupllc.com/team/','https://www.dwlaw.com/our-people/terrence-n-odonnell','https://www.shumaker.com/our-people/','https://www.keglerbrown.com/people','https://www.vorys.com/niehaus','https://www.dinsmore.com/dsd-advisors-llc/people','https://www.hcesc.org','https://cypresspartners.us','https://www.thejuntocompany.com','https://juntocompany.com']
lasts={n:[w for w in re.sub(r"[^A-Za-z' ]",' ',n).split() if w.upper() not in('III','II','JR','SR')][-1].lower() for n,_ in people}
pages={}
def add(u,depth):
    if u in pages or len(pages)>250: return
    raw=fetch(u)
    if raw.startswith('FETCHFAIL'): pages[u]=None; return
    t=text(raw); pages[u]=t
    if depth==0: return
    for href,lab in re.findall(r'<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>',raw,re.S|re.I):
        full=urllib.parse.urljoin(u,href); l=(href+' '+lab).lower()
        if urllib.parse.urlparse(full).netloc!=urllib.parse.urlparse(u).netloc: continue
        if any(ln in l for ln in lasts.values()) or re.search(r'read full bio|copy-of|/team/|/people/|bio',l):
            add(full,depth-1)
for s in starts: add(s,2)
hits={}
for n,ln in lasts.items():
    for u,t in pages.items():
        if t and ln in t and len(t)>200:
            hits.setdefault(n,[]).append((u,t.count(ln)))
json.dump({u:t for u,t in pages.items() if t},open('firm/pages.json','w'))
for n in lasts: print(n,'|',sorted(hits.get(n,[]),key=lambda x:-x[1])[:3])
print(len(pages),'pages',sum(1 for v in pages.values() if v is None),'failed')
