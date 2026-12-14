import csv,gzip,json,re,sys
J='/Users/h/fleet-work/jobs/macbook-278/data/lobbying/contracts.csv'
D='/Users/h/fleet-work/repos/StatehouseAI/data/'
names={}
for r in csv.DictReader(open(J)):
    for n in (r['lobbyists'] or '').split(';'):
        n=n.strip()
        if n: names.setdefault(n,set()).add(r['firm'])
H=json.load(gzip.open(D+'lobbying_history.json.gz'))['agents']
F=json.load(gzip.open(D+'former_members.json.gz'))['members']
def norm(s): return re.sub(r'[^a-z ]','',s.lower().replace(',',' '))
def toks(n):
    t=[x for x in norm(n).split() if x not in('iii','ii','jr','sr') and len(x)>1]
    return t[0],t[-1]
def firmkey(f): return set(w for w in norm(f).split() if w not in('llc','the','and','group','ltd','pllc','inc','associates','company','co','advisors','partners','strategies'))
nick={'bill':'william','will':'william','jimmy':'james','dan':'daniel','dave':'david','doug':'douglas','tim':'timothy','steve':'steven','josh':'joshua','matt':'matthew','andrew':'andrew','kim':'kimberly','zack':'zachary','charles':'charles','terrence':'terrence','tom':'thomas','pam':'pamela','nate':'nathan','joe':'joseph','jay':'jay'}
out=[]
for n,firms in sorted(names.items()):
    f,l=toks(n)
    cands=[]
    for k,a in H.items():
        af=norm(a['f']).split(); al=norm(a['l']).split()
        if not al or al[-1]!=l and l not in al: continue
        fs=set(af)|{nick.get(x,x) for x in af}
        if f in fs or nick.get(f,f) in fs or (af and af[0][:3]==f[:3]):
            cands.append((k,a))
    best=[]
    fk=set().union(*[firmkey(x) for x in firms])
    for k,a in cands:
        emps=[e[0] for e in a['e']]
        hit=[e for e in emps if firmkey(e)&fk]
        first=min([e[1] for e in a['e'] if e[1]] or ['']); last=max([e[2] for e in a['e'] if e[2]] or [''])
        best.append(dict(key=k,full=a['n'],ids=a['ids'],first=first,last=last,firm_hit=hit[:3],n_emp=len(emps),emps=emps[:6]))
    fm=[]
    for m in F:
        ml=norm(m['last']).split(); mf=norm(m['first']).split()
        if ml and (ml[-1]==l) and mf and (mf[0]==f or nick.get(f,f)==nick.get(mf[0],mf[0]) or mf[0][:3]==f[:3]):
            fm.append(dict(name=m['name'],party=m['party'],chambers=m['chambers'],terms=m['terms'],current=m['current'],sources=m['sources']))
    out.append(dict(name=n,firms=sorted(firms),jlec=best,legis=fm))
json.dump(out,open('pete_match.json','w'),indent=1)
for o in out:
    j=o['jlec']; print(o['name'],'| jlec:',len(j),[ (x['full'],x['first'],x['last'],bool(x['firm_hit'])) for x in j],'| leg:',[(m['name'],m['party'][:1],[t['chamber']+' '+t['years'] for t in m['terms']]) for m in o['legis']])
