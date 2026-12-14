import json,gzip,csv,glob,re
from gate import check
H=json.load(gzip.open('/Users/h/fleet-work/repos/StatehouseAI/data/lobbying_history.json.gz'))['agents']
M=json.load(open('pete_match.json')); V=json.load(open('jlec_verify.json')); O=json.load(open('overrides.json'))
A={}
for f in ['agent9_ext.jsonl','agent8_gem.jsonl','agent0.jsonl','agent1.jsonl','agent2.jsonl']:
    for l in open(f):
        l=l.strip()
        if not l: continue
        try: r=json.loads(l)
        except: continue
        A.setdefault(r['name'],[]).append(r)
def pick(n):
    cands=A.get(n,[]); li=next((c['linkedin_url'] for c in cands if (c.get('linkedin_url') or '').startswith('https://www.linkedin.com/in/')),'')
    tried=[]
    for c in cands:
        pr=(c.get('previous_roles') or '').strip(); url=(c.get('source_url') or '').strip(); q=(c.get('evidence_quote') or '').strip()
        if pr and url and q:
            st,_=check(url,q,last(n)); tried.append(st)
            if st=='ok': return c,'ok',li,tried
        elif c.get('notes'): tried.append('none')
    notes='; '.join(c['notes'] for c in cands if c.get('notes'))[:400]
    return {'notes':notes},(tried[0] if tried else 'none'),li,tried
OUT='/Users/h/fleet-work/jobs/macbook-278/data/lobbying/lobbyist_bios.csv'
cols=['name','first_year_registered','years_registered','registration_source_url','previous_roles','previous_roles_source_url','linkedin_url','former_legislator','legislator_chamber','legislator_party','legislator_years','confidence','notes']
rows=[];log=[]
def last(n): return [w for w in re.sub(r'[^A-Za-z\' ]',' ',n).split() if w.upper() not in('III','II','JR','SR')][-1]
for o in M:
    n=o['name']; r=dict.fromkeys(cols,''); r['name']=n; notes=[]
    v=V.get(n)
    if v:
        a=H[v['key']]
        yrs=set()
        for e in a['e']:
            for s,t in e[4]:
                for y in range(int(s[:4]),int(t[:4])+1): yrs.add(y)
        fy=min(yrs); cens=v['first']['date']=='2009-01-01'
        r['first_year_registered']=f'{fy}' ; r['years_registered']=f'{len(yrs)}+' if cens else str(len(yrs))
        r['registration_source_url']=v['first']['url']
        reg=f"Ohio JLEC lobbyist registration, agent ID {', '.join(v['ids'])}, registered as {v['first']['names'][0]}"
        if cens: reg+='; already registered on the earliest list JLEC publishes (Jan 1, 2009), so the true start is earlier'
        if v['last']['n']: reg+=f"; still registered on the Nov 15, 2026 list ({v['last']['url']})"
        else: reg+=f"; last on the lists in {max(e[2] for e in a['e'] if e[2])}"
        notes.append(reg)
    elif O.get(n,{}).get('reg'):
        g=O[n]['reg']; r['first_year_registered']=g['first']; r['years_registered']=g['years']; r['registration_source_url']=g['url']; notes.append(g['note'])
    else:
        r['first_year_registered']='not found'; r['years_registered']='not found'; r['registration_source_url']='not found'
        notes.append('No Ohio JLEC lobbyist registration under this name: searched every monthly JLEC active-agent list 2009-01 to 2026-11 (Pete lobbying_history) by first and last name')
    ov=O.get(n)
    if ov and 'same_as' in ov: ov=O[ov['same_as']]
    src=None
    if ov:
        st,_=check(ov['previous_roles_source_url'],ov['evidence'],last(n) if 'Seitz' not in n else 'Seitz') if ov['evidence'] else ('none','')
        src=('override',st)
        r['previous_roles']=ov['previous_roles'] or ov.get('role_now','')
        r['previous_roles_source_url']=ov['previous_roles_source_url']
        r['former_legislator']=ov['former_legislator']
        if ov['former_legislator']=='yes': r['legislator_chamber']=ov['chamber']; r['legislator_party']=ov['party']; r['legislator_years']=ov['served']
        if ov.get('extra'): notes.append(ov['extra'])
        if ov.get('note'): notes.append(ov['note'])
        if st!='ok' and ov['evidence']:
            if n=='Sheila Willamowski Boehner': notes.append('Kegler Brown serves scripts an empty page; both roles were confirmed word for word by reading the page in the independent check')
            else: notes.append('OVERRIDE GATE '+st)
        if not ov['previous_roles'] and ov.get('role_now'): r['previous_roles']='not found'; notes.append(ov['role_now'])
        ag,_,li,_t=pick(n)
        if li: r['linkedin_url']=li
    else:
        ag,st,li,_t=pick(n)
        pr=(ag.get('previous_roles') or '').strip(); url=(ag.get('source_url') or '').strip(); q=(ag.get('evidence_quote') or '').strip()
        src=('agent',st,ag.get('via',''))
        if st=='ok':
            r['previous_roles']=pr; r['previous_roles_source_url']=url
        else:
            r['previous_roles']='not found'; r['previous_roles_source_url']=''
            why={'none':'research found no page stating prior roles','quote_missing':'a page was proposed but its quoted text was not on the page when re-opened, so it was rejected','name_missing':'proposed page did not name the person','fetch_fail':'proposed page could not be re-opened by script (bot wall)'}[st]
            notes.append('Prior roles not proven: '+why+('; searched: '+ag['notes'] if ag.get('notes') else ''))
        fl=(ag.get('former_ohio_legislator') or 'no').lower() if st=='ok' else 'no'
        r['former_legislator']='no' if not o['legis'] else 'CHECK'
        if fl=='yes' and st=='ok': r['former_legislator']='CHECK'
        if li: r['linkedin_url']=li
    if r['linkedin_url']: notes.append('LinkedIn link taken from a search result, not opened (LinkedIn blocks scripted reads)')
    reg_ok=bool(v) or bool(O.get(n,{}).get('reg')); roles_ok=r['previous_roles'] not in('','not found')
    r['confidence']='high' if reg_ok and roles_ok else ('medium' if reg_ok or roles_ok else 'low')
    if n=="Terrence O'Donnell": notes.append("Not the former Ohio Supreme Court justice of the same name (on the court 2003-2018, https://en.wikipedia.org/wiki/Terrence_O%27Donnell): this Terrence O'Donnell was a registered lobbyist throughout those years")
    if n in('William J. Seitz','William Seitz'): notes.append('Same person as the other Seitz row (JLEC agent ID 13626); contracts.csv spells his name both ways')
    r['notes']='. '.join(x.rstrip('.') for x in notes)
    log.append((n,src))
    rows.append(r)
FIX={'Andrew Herf':'VP of legislative affairs, Wholesale Beer and Wine Association of Ohio; legislative aide to State Sen. Robert Cupp','Erskine Cade':'Senior vice president and director of government relations, KeyCorp; Ohio Lottery Commission member','George Glover':'16-year career with The Cincinnati Gas and Electric Company and Cinergy Corp.','Lisa Dodge':'President of the state Controlling Board and deputy director of the Office of Budget and Management; director of legislative affairs for Ohio Governor Bob Taft (1999-2001); director of government affairs for the Ohio Hospital Association (1994-1999)'}
for r in rows:
    if r['name'] in FIX and r['previous_roles']!='not found': r['previous_roles']=FIX[r['name']]
    p=r['previous_roles']
    if p and p!='not found' and p[0].islower(): r['previous_roles']=p[0].upper()+p[1:]
    for k in r: r[k]=r[k].replace('\u2014','-').replace('\u2013','-')
with open(OUT,'w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=cols); w.writeheader(); w.writerows(rows)
for x in log: print(x)
print('high',sum(r['confidence']=='high' for r in rows),'medium',sum(r['confidence']=='medium' for r in rows),'low',sum(r['confidence']=='low' for r in rows),'legis',sum(r['former_legislator']=='yes' for r in rows),'check',[r['name'] for r in rows if r['former_legislator']=='CHECK'])
