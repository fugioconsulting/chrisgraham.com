import csv,glob,re,sys,json
J='/private/tmp/claude-501/s/409497005509/scratchpad/jlec'
emp={}
for f in sorted(glob.glob(J+'/active_*.csv')):
    d=f.split('active_')[1][:10]
    for r in csv.DictReader(open(f,encoding='utf-8-sig')):
        n=re.sub(r'\s+',' ',r['Employer Name']).strip()
        e=emp.setdefault(n,{'dates':set(),'agents':{}})
        e['dates'].add(d)
        e['agents'][r['Agent ID']]=(r['Agent F Name'].strip()+' '+r['Agent L Name'].strip()).strip()
# conservative public-body patterns: (type, regex, reason)
NOTPUB=r'\b(association|assn|coalition|council of|league|alliance|federation|foundation|inc\.?|llc|l\.l\.c|company|corp|corporation|co\.|partners|group|society|institute|chamber|union|caucus|network|organization|guild|club|lp|ltd)\b'
P=[
 ('school',r'\b(city|local|exempted village|joint vocational|community|county)? ?school district\b|\bschools\b.*\bdistrict\b|\bcareer (center|technical|tech)\b|\bjoint vocational\b|\beducational service center\b|\bESC\b|\bcity schools\b|\blocal schools\b|\bpublic schools\b|\bvocational school\b|\btechnology and career\b'),
 ('university',r'\b(university|community college|state college|technical college)\b|\bcollege\b'),
 ('county',r'\bcounty (board of )?commissioners\b|\bboard of (county )?commissioners\b|^county of\b|\bcounty$|\bcounty, ohio$|\bcounty (auditor|treasurer|engineer|prosecutor|sheriff|government)\b'),
 ('city',r'^city of\b|\bcity of\b|^village of\b|\bvillage of\b|^the city of\b'),
 ('township',r'\btownship\b'),
 ('authority',r'\bport authority\b|\btransit authority\b|\bregional transit\b|\btransportation authority\b|\bwater (district|authority)\b|\bsewer district\b|\bsanitary district\b|\bconservancy district\b|\bmetroparks?\b|\bpark district\b|\bhousing authority\b|\bconvention facilities authority\b|\bairport authority\b|\bregional (water|sewer)\b|\bsolid waste (district|authority)\b|\bdevelopment finance authority\b|\blibrary\b|\bcouncil of governments\b|\bregional planning\b|\bincome tax agency\b'),
 ('state agency',r'^ohio (department|dept\.?|office|board|commission|bureau|development services agency|facilities construction)\b|^state of ohio\b|\bohio (attorney general|secretary of state|auditor of state|treasurer)\b|^ohio turnpike|^ohio state (highway patrol)'),
 ('hospital',r'\bcounty (hospital|medical center|health system)\b|\bmemorial hospital\b|\bhospital district\b'),
]
out=[]
for n,e in emp.items():
    low=n.lower()
    t=None
    for typ,rx in P:
        if re.search(rx,low,re.I): t=typ;break
    trade=re.search(NOTPUB,low,re.I)
    out.append({'name':n,'guess':t or '','trade':'y' if trade else '','dates':sorted(e['dates']),'agents':e['agents']})
json.dump(out,open(sys.argv[1],'w'),indent=0,default=list)
import collections
print(len(out),collections.Counter((o['guess'],o['trade']) for o in out))
