import json,re
def load_map(fn,tag):
    out=[]
    for l in open(fn):
        r=json.loads(l); o=r.get('output') or r.get('json')
        if isinstance(o,str):
            try: o=json.loads(re.sub(r'^```json|```$','',o.strip()).strip())
            except: continue
        if not isinstance(o,dict): continue
        out.append({'name':r['id'],'previous_roles':o.get('previous_roles',''),'source_url':o.get('source_url',''),'evidence_quote':o.get('evidence_quote',''),'former_ohio_legislator':o.get('former_ohio_legislator',''),'linkedin_url':o.get('linkedin_url',''),'notes':o.get('notes',''),'via':tag})
    return out
with open('agent8_gem.jsonl','w') as f:
    for x in load_map('gem.jsonl','gemini web search'): f.write(json.dumps(x)+'\n')
with open('agent9_ext.jsonl','w') as f:
    for x in load_map('ext.jsonl','firm page text, DeepSeek extraction'): f.write(json.dumps(x)+'\n')
