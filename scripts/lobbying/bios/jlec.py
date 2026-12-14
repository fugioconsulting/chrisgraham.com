import json,csv,io,os,urllib.request,re,time
M=json.load(open('pete_match.json'))
U='https://www2.jlec-olig.state.oh.us/olac/Reports/ActivityByDate/ActiveAgentDetails?Date='
def date_for(ym): return '2009-01-01' if ym=='2009-01' else ym+'-15'
def get(d):
    p=f'snap_{d}.raw'
    if not os.path.exists(p) or os.path.getsize(p)<1000:
        for i in range(3):
            try:
                r=urllib.request.urlopen(urllib.request.Request(U+d,headers={'User-Agent':'Mozilla/5.0'}),timeout=120).read()
                open(p,'wb').write(r);break
            except Exception as e: print('retry',d,e);time.sleep(5)
    return list(csv.DictReader(io.StringIO(open(p,encoding='utf-8',errors='replace').read())))
res={}
for o in M:
    for j in o['jlec']:
        ids=set(j['ids'])
        out={}
        for tag,d in (('first',date_for(j['first'])),('last','2026-11-15')):
            rows=[r for r in get(d) if r['Agent ID'] in ids]
            out[tag]=dict(date=d,url=U+d,n=len(rows),names=sorted({r['Agent F Name']+' '+r['Agent L Name'] for r in rows}),city_state=sorted({r['City']+', '+r['State'] for r in rows}),addr=sorted({r['Address 1'] for r in rows})[:2],emps=sorted({r['Employer Name'] for r in rows})[:40])
        res[o['name']]=dict(key=j['key'],ids=j['ids'],**out)
        print(o['name'],out['first']['date'],out['first']['n'],out['first']['names'],'| last',out['last']['n'],out['last']['city_state'][:2],out['last']['addr'][:1])
json.dump(res,open('jlec_verify.json','w'),indent=1)
