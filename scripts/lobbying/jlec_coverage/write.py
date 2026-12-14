import json,csv,re,collections
W='/private/tmp/claude-501/s/409497005509/scratchpad/work'
OUT='/Users/h/fleet-work/jobs/macbook-280/data/lobbying'
R=json.load(open(W+'/joined.json'))
def btype(r):
    n=r['employer_name'].lower(); t=r['body_type'] or ''
    if r['is_public_body']!='yes': return t if r['is_public_body']=='unsure' else ''
    if 'library' in n: return 'other'
    if 'council of governments' in n or 'regional council' in n or 'planning commission' in n: return 'authority'
    if re.search(r'mental health|adamh|alcohol, drug',n): return 'county'
    return t
def clean(s): return s.replace('\u2014','-').replace('\u2013','-')
cols=['employer_name','body_type','registration_years','lobbyists_registered_for_them','firms','is_public_body','is_public_reason','in_our_foi_set','foi_request_ids','match_note','our_status','source_url']
keep=[r for r in R if r['is_public_body'] in ('yes','unsure')]
keep.sort(key=lambda r:(r['is_public_body']!='yes',btype(r),r['employer_name'].lower()))
with open(OUT+'/jlec_public_employers.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=cols); w.writeheader()
    for r in keep:
        r=dict(r); r['body_type']=btype(r)
        rs=r['is_public_reason']
        if rs.lower().startswith(r['employer_name'].lower()[:20]) and r['is_public_body']=='yes':
            r['is_public_reason']=(r['body_type'] or 'public body')+' named as a government unit'+rs[len(rs.split(' [')[0]):]
        w.writerow({k:clean(str(r.get(k,''))) for k in cols})
with open(OUT+'/jlec_employers_classified.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['employer_name','is_public_body','is_public_reason','registration_years'])
    for r in sorted(R,key=lambda r:r['employer_name'].lower()): w.writerow([clean(r['employer_name']),r['is_public_body'],clean(r['is_public_reason']),r['registration_years']])
# lobbyists with no contract
def pn(n):
    n=re.sub(r'\b[A-Z]\.\s*',' ',n); n=re.sub(r'\b(jr|sr|ii|iii|iv|esq)\b\.?','',n,flags=re.I)
    t=[x for x in re.sub(r'[^a-z ]',' ',n.lower()).split() if len(x)>1]
    return (t[0],t[-1]) if len(t)>=2 else tuple(t)
C=list(csv.DictReader(open(OUT+'/contracts.csv')))
conlob=set()
for c in C:
    for n in re.split(r';|,| and ',c['lobbyists']):
        if n.strip(): conlob.add(pn(n.strip()))
P={pn(r['name']):r for r in csv.DictReader(open(OUT+'/photo_sources.csv'))}
lob=collections.defaultdict(list)
for r in R:
    if r['is_public_body']!='yes': continue
    for n in r['lobbyists_registered_for_them'].split('; '):
        if n: lob[n].append(r['employer_name'])
rows=[]
for n,emps in sorted(lob.items(),key=lambda x:x[0].split()[-1].lower()):
    if pn(n) in conlob: continue
    p=P.get(pn(n),{})
    rows.append({'name':n,'firm':p.get('firm',''),'photo':p.get('photo',''),'notes':'registered for '+'; '.join(sorted(emps))+' in JLEC, no contract on file yet'})
with open(OUT+'/lobbyists_no_contracts.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=['name','firm','photo','notes']); w.writeheader(); w.writerows(rows)
# headline
pub=[r for r in R if r['is_public_body']=='yes']
def stats(rs):
    n=len(rs); foi=sum(r['in_our_foi_set']=='yes' for r in rs); con=sum(r['our_status']=='contracts received' for r in rs)
    return n,foi,con
by=collections.defaultdict(list)
for r in pub: by[btype(r)].append(r)
st=collections.Counter(r['our_status'] for r in pub if r['in_our_foi_set']=='yes')
json.dump({'all':stats(pub),'local':stats([r for r in pub if btype(r)!='state agency']),'by':{k:stats(v) for k,v in by.items()},'status':st,'lobbyists_total':len(lob),'lob_no_contract':len(rows),'unsure':sum(r['is_public_body']=='unsure' for r in R),'universe':len(R),'fuzzy':[r['employer_name'] for r in pub if r['in_our_foi_set']=='fuzzy']},open(W+'/stats.json','w'),indent=1)
print(open(W+'/stats.json').read())
