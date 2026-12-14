"""Join JLEC employers (raw rosters) + classifier output + FOI ledger + contracts.csv."""
import csv,json,re,sys,collections,difflib
W='/private/tmp/claude-501/s/409497005509/scratchpad/work'
REPO='/Users/h/fleet-work/jobs/macbook-280'
LEDGER='/Users/h/Code/foi-mail-standby/data/ledger.json'
E=json.load(open(W+'/emp.json'))
def loadb(f):
    d={}
    for l in open(f):
        r=json.loads(l)
        try: rows=json.loads(re.search(r'\{.*\}',r['output'],re.S).group(0))['rows']
        except Exception: continue
        for x in rows: x['_lane']=r.get('lane'); d[str(x.get('id'))]=x
    return d
F=loadb(W+'/bf.jsonl'); A={}
for k in range(3):
    try:
        for l in open(W+f'/h{k}.out.jsonl'):
            l=l.strip()
            if not l: continue
            x=json.loads(l); x['_lane']='haiku'; A[str(x['id'])]=x
    except FileNotFoundError: pass
cls={k:(F.get(k),A.get(k),bool(F.get(k) and A.get(k) and F[k].get('public')==A[k].get('public'))) for k in set(F)|set(A)}
over={}
try:
    for r in csv.DictReader(open(W+'/overrides.csv')): over[r['name']]=r
except FileNotFoundError: pass

STOP={'the','of','ohio','board','education','inc','city','village','county','township','district','school','schools','local','exempted','commissioners','commission','and','oh','public','state','university','college','community'}
def norm(s):
    s=s.lower().replace('&',' and ')
    s=re.sub(r"\(.*?\)",' ',s)
    s=re.sub(r"[^a-z0-9 ]",' ',s)
    s=re.sub(r'\bco\b','county',s); s=re.sub(r'\btwp\b','township',s); s=re.sub(r'\bsd\b','school district',s)
    s=re.sub(r'\b(the|of|ohio|oh|board of education|board of county commissioners|board of commissioners|county commissioners|commissioners|inc)\b',' ',s)
    return ' '.join(s.split())
def kind_words(s):
    s=s.lower()
    return {w for w in ['city','village','township','county','school','university','college','port','transit','library','district','career','service center'] if w in s}

L=json.load(open(LEDGER))['requests']
reqs=[r for r in L.values() if r['agency']!='TEST - Chris' and not r['agency'].upper().startswith('TEST')]
byn=collections.defaultdict(list)
for r in reqs: byn[norm(r['agency'])].append(r)

C=list(csv.DictReader(open(REPO+'/data/lobbying/contracts.csv')))
con=collections.defaultdict(list)   # request id -> contract rows (not excluded)
for c in C:
    if not c['excluded'].strip(): con[c['request']].append(c)
lob2firm=collections.defaultdict(set); conlob=set()
def pn(n):
    n=re.sub(r'\b[A-Z]\.\s*',' ',n); n=re.sub(r'\b(jr|sr|ii|iii|esq)\b\.?','',n,flags=re.I)
    t=[x for x in re.sub(r'[^a-z ]',' ',n.lower()).split() if len(x)>1]
    return (t[0],t[-1]) if len(t)>=2 else tuple(t)
for c in C:
    for n in re.split(r';|,| and ',c['lobbyists']):
        n=n.strip()
        if n: conlob.add(pn(n)); lob2firm[pn(n)].add(c['firm'].strip())


SYN={'co':'county','twp':'township','educational':'education','schools':'school','metro':'metropolitan','parks':'park','tid':'transportation improvement district','&':'and','st':'saint','univ':'university'}
STOPW={'the','of','ohio','oh','inc','board','commissioners','trustees','and'}
SAFE={'district','community','government','services','center','executive','office','administration','metropolitan','park','management','system','county'}
def canon(s):
    s=s.lower().replace('&',' and ')
    t=[]
    for w in re.findall(r'[a-z0-9]+',s):
        w=SYN.get(w,w)
        t+= w.split()
    return frozenset(w for w in t if w not in STOPW)
ALIAS=collections.defaultdict(list)
for r in reqs:
    ALIAS[canon(r['agency'])].append(r)
    m=re.match(r'^(.*?)\s*\(([^)]*)\)\s*$',r['agency'])
    if m and len(m.group(2).split())>=3: ALIAS[canon(m.group(2))].append(r)
def matchfoi(name):
    c=canon(name)
    if c in ALIAS: return ALIAS[c],'exact',''
    best=None
    for k,rs in ALIAS.items():
        if not k or not c: continue
        if c<=k or k<=c:
            d=(k-c)|(c-k)
            big=max(len(c),len(k))
            if d<=SAFE and ('county' not in d or min(len(c),len(k))>=3):
                return rs,'exact','matched ignoring: '+' '.join(sorted(d))
            if best is None: best=(rs,d)
    if best:
        return best[0],'fuzzy',"possible match to FOI request '"+best[0][0]['agency']+"' (differs by: "+' '.join(sorted(best[1]))+")"
    return [],'',''

FOIHAND=json.load(open(W+'/foihand.json'))
def status(rs):
    ids=[r['id'] for r in rs]
    if any(con.get(i) for i in ids): return 'contracts received'
    st={r['status'] for r in rs}
    if st & {'responded','fulfilled','denied','closed'}: return 'replied no contracts'
    return 'requested no reply'

rows=[];fuzzy=[]
for i,e in enumerate(E):
    name=e['name']; c=cls.get(str(i))
    a,b,agree=c if c else (None,None,None)
    rg=e.get('guess','') if not e.get('trade') else ''
    trade_word=re.search(r'\b(association|assn|coalition|league|alliance|federation|foundation|inc\.?|llc|company|corp|corporation|partners|group|society|institute|chamber|union|caucus|network|organization|guild|club|lp|ltd)\b',name,re.I)
    if name in over:
        pub=over[name]['is_public']; bt=over[name]['body_type']; why=over[name]['reason']+' [reviewed by hand]'
    elif b is None and trade_word and not e.get('guess') and (a is None or a.get('public')=='no'):
        pub='no'; bt=''; why=f'name marks a private or member organization ("{trade_word.group(0)}")'+(' [model agrees]' if a else ' [name rule]')
    elif a and b and a.get('public')==b.get('public'):
        pub=a['public']; bt=a.get('body_type','') or b.get('body_type','')
        why=(b.get('reason') or a.get('reason',''))+' [two models agree]'
    elif (a is None) != (b is None) and (a or b).get('public') in ('yes','no') and ((a or b)['public']=='yes')==bool(rg):
        v=a or b; pub=v['public']; bt=v.get('body_type',''); why=v.get('reason','')+' [one model, name pattern agrees]'
    else:
        pub='unsure'; bt=(b or a or {}).get('body_type','')
        why='NEEDS REVIEW: '+' vs '.join(f"{v.get('public')}({v.get('_lane')})" for v in (a,b) if v)+(f'; name pattern says {rg}' if rg else '')
    if bt=='none': bt=''
    years=sorted({d[:4] for d in e['dates']})
    agents=sorted(set(e['agents'].values()))
    firms=set()
    for n in agents: firms|=lob2firm.get(pn(n),set())
    hit,match,note=matchfoi(name)
    if name in FOIHAND:
        v,hw=FOIHAND[name]
        note=hw+' [resolved by hand]'
        if v=='yes': match='exact'
        elif v=='fuzzy': match='fuzzy'
        else: match=''; hit=[]
    infoi='yes' if match=='exact' else ('fuzzy' if match=='fuzzy' else 'no')
    st=status(hit) if match=='exact' else 'no request yet'
    rows.append(dict(employer_name=name,body_type=bt if pub=='yes' else (bt or ''),
        registration_years=';'.join(years),lobbyists_registered_for_them='; '.join(agents),
        firms='; '.join(sorted({re.sub(r',?\s+(llc|inc)\.?$','',f.strip(),flags=re.I):1 for f in firms if f.strip()})),is_public_body=pub,is_public_reason=why,
        in_our_foi_set=infoi,foi_request_ids=';'.join(r['id'] for r in hit) if match else '',
        match_note=note,our_status=st,
        source_url='https://www2.jlec-olig.state.oh.us/OLAC/Reports/ActivityByDate/ActiveAgentDetails?Date='+max(e['dates'])))
json.dump(rows,open(W+'/joined.json','w'))
print(collections.Counter(r['is_public_body'] for r in rows))
print(collections.Counter((r['in_our_foi_set'],r['our_status']) for r in rows if r['is_public_body']=='yes'))
