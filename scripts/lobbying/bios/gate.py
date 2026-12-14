"""Code gate: re-open every URL, check name and verbatim evidence on the page."""
import json,re,html,sys,urllib.request,hashlib,os,unicodedata
os.makedirs('cache',exist_ok=True)
def fetch(u):
    p='cache/'+hashlib.md5(u.encode()).hexdigest()
    if os.path.exists(p): return open(p,encoding='utf-8').read()
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0 (Macintosh)'}),timeout=40)
        b=r.read()
        if b[:4]==b'%PDF':
            import subprocess,tempfile
            with tempfile.NamedTemporaryFile(suffix='.pdf',delete=False) as tf: tf.write(b)
            raw=subprocess.run(['pdftotext','-layout',tf.name,'-'],capture_output=True,text=True).stdout
        else: raw=b.decode('utf-8','replace')
    except Exception as e:
        return 'FETCHFAIL '+str(e)[:100]
    open(p,'w',encoding='utf-8').write(raw); return raw
def text(raw):
    raw=re.sub(r'(?is)<(script|style)[^>]*>.*?</\1>',' ',raw)
    t=html.unescape(re.sub(r'<[^>]+>',' ',raw))
    return norm(t)
def norm(t):
    t=unicodedata.normalize('NFKC',t).replace('’',"'").replace('‘',"'").replace('“','"').replace('”','"').replace('\u2013','-').replace('\u2014','-').replace('\xa0',' ').replace('\u200b',' ')
    return re.sub(r'\s+',' ',t).strip().lower()
def check(url,quote,lastname):
    raw=fetch(url)
    if raw.startswith('FETCHFAIL'): return 'fetch_fail',raw
    t=text(raw); tr=norm(raw)
    parts=[norm(p) for p in quote.split(' | ') if p.strip()]
    qok=all((q in t) or (q in tr) for q in parts)
    nok= lastname.lower() in t or lastname.lower() in tr
    return ('ok' if qok and nok else ('quote_missing' if not qok else 'name_missing')), ''
if __name__=='__main__':
    print(check(sys.argv[1],sys.argv[2],sys.argv[3]))
