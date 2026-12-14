"""Adversarial recount: does not import build.py. Reads raw rosters + final CSV + ledger + contracts.csv."""
import csv,glob,json,re,collections
J='/private/tmp/claude-501/s/409497005509/scratchpad/jlec'
REPO='/Users/h/fleet-work/jobs/macbook-280/data/lobbying'
raw=set()
for f in glob.glob(J+'/active_*.csv'):
    with open(f,encoding='utf-8-sig') as fh:
        rd=csv.reader(fh); h=next(rd); k=h.index('Employer Name')
        for row in rd: raw.add(' '.join(row[k].split()))
T=list(csv.DictReader(open(REPO+'/jlec_public_employers.csv')))
names={r['employer_name'] for r in T}
print('raw employers',len(raw),'table rows',len(T),'missing',len(raw-names),'extra',len(names-raw))
pub=[r for r in T if r['is_public_body'].startswith('yes')]
print('public yes',len(pub))
# independent match: lowercase alnum token sets, ignoring only 'the','of','inc'
def toks(s): return frozenset(w for w in re.sub(r'[^a-z0-9 ]',' ',s.lower()).split() if w not in {'the','of','inc'})
L=json.load(open('/Users/h/Code/foi-mail-standby/data/ledger.json'))['requests']
ag=collections.defaultdict(list)
for r in L.values(): ag[toks(r['agency'])].append(r)
C=[c for c in csv.DictReader(open(REPO+'/contracts.csv')) if not c['excluded'].strip()]
creq={c['request'] for c in C}
mine=collections.Counter(); diff=[]
for r in pub:
    hit=ag.get(toks(r['employer_name']),[])
    me='yes' if hit else 'no'
    if me!=r['in_our_foi_set']: diff.append((r['employer_name'],r['in_our_foi_set'],me,[h['agency'] for h in hit]))
    if r['in_our_foi_set']=='yes':
        ids=r['foi_request_ids'].split(';')
        got='contracts received' if set(ids)&creq else None
        if got and r['our_status']!=got: diff.append((r['employer_name'],'status',r['our_status'],got))
        if not got and r['our_status']=='contracts received': diff.append((r['employer_name'],'status says contracts but none',ids))
print('FOI yes',sum(r['in_our_foi_set']=='yes' for r in pub),'contracts',sum(r['our_status']=='contracts received' for r in pub))
print('match differences vs strict token-set matcher:',len(diff))
for d in diff: print(' ',d)
# bodies in contracts.csv that never appear in the table as public+matched
seen={i for r in pub for i in r['foi_request_ids'].split(';') if i}
print('contract requests not tied to a public JLEC employer:',sorted({c['request']+' '+c['body'] for c in C if c['request'] not in seen}))
