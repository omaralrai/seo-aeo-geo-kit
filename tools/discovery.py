"""Explicitly scoped, anonymous checks. Run only against trusted test origins."""
import json,sys,re,datetime as dt,hashlib
from pathlib import Path
from urllib.parse import urlsplit,urljoin
from defusedxml import ElementTree as ET
from bs4 import BeautifulSoup
import requests
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
rules=json.loads((root/'docs/seo-aeo-geo/rules.json').read_text(encoding='utf8'))
def require(ok,msg):
    if not ok: raise ValueError(msg)

def gate(a):
    ids={r['id'] for r in rules}
    require(a['commit'] and a['environment'] and a['inventory'] and a['scope_review'],'missing scope')
    require(set(a['results'])==ids,'rule set mismatch')
    issues=[]
    for r in rules:
        k=r['id']
        v=a['results'][k]
        state=v['state']
        if state=='NA' and r['applicability']!='all' and v.get('reason','').strip(): continue
        if state=='PASS' and v.get('evidence','').strip(): continue
        if state=='WAIVED' and k not in ('D01','D02','D25','D27','D30','D34'):
            if all(v.get(x,'').strip() for x in ['approval','reason','mitigation','owner','expires']) and dt.date.fromisoformat(v['expires'])>=dt.datetime.now(dt.timezone.utc).date(): continue
        if state in ('FAIL','UNKNOWN') and r['priority'] in ('Medium','Low') and v.get('ticket'): continue
        issues.append(k)
    require(not issues,'unresolved '+','.join(issues))

def audit(c):
    base=c['origin']
    u=urlsplit(base)
    require(u.hostname and not u.username and not u.password and base==u.scheme+'://'+u.netloc and
            (u.scheme=='https' or (u.scheme=='http' and u.hostname in ('localhost','127.0.0.1'))),'origin')
    def fetch(p):
        require(p.startswith('/') and not p.startswith('//') and not re.search(r'[\\#\s]',p),'unsafe path')
        r=requests.get(base+p,timeout=12,allow_redirects=False)
        require(r.url==base+p,'URL normalization')
        return r
    def check(cond,label): require(cond,p+' '+label)
    targets=c['public']
    require(targets and set(targets).isdisjoint(c['private']),'inventory')
    for p,status in {**c['private'],**c['errors']}.items():
        r=fetch(p)
        check(status in (401,403,404,410) and r.status_code==status,'boundary or error status')
        check(c['canary'] not in r.text,'leak')
    for p,(status,to) in c['moves'].items():
        r=fetch(p)
        check(status in (301,302,307,308) and r.status_code==status and to in targets and urljoin(base+p,r.headers['Location'])==base+to,'move')
    p='/robots.txt'
    r=fetch(p)
    check(r.status_code==200 and r.content.decode('utf8').splitlines()==c['robots'],'policy drift')
    if c.get('sitemap'):
        p=c['sitemap']
        r=fetch(p)
        check(r.status_code==200 and len(r.content)<=52428800,'sitemap size/status')
        tree=ET.fromstring(r.content)
        ns='{http://www.sitemaps.org/schemas/sitemap/0.9}'
        check(tree.tag==ns+'urlset' and len(tree)<=50000,'sitemap root/count')
        loc=[e.find(ns+'loc').text for e in tree.findall(ns+'url')]
        check(len(loc)==len(tree)==len(targets) and set(loc)=={base+x for x in targets},'sitemap membership')
    titles=set()
    graph={}
    with sync_playwright() as pw:
        b=pw.chromium.launch()
        for p,term in targets.items():
            r=fetch(p)
            check(r.status_code==200 and 'text/html' in r.headers.get('Content-Type',''),'status/type')
            ctx=b.new_context(viewport={'width':390,'height':844},service_workers='block')
            ctx.route('**/*',lambda route: route.continue_() if route.request.url.startswith(base+'/') and route.request.method in ('GET','HEAD') else route.abort())
            page=ctx.new_page()
            errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.on('console',lambda m:errors.append('hydration') if m.type=='error' and 'hydrat' in m.text.lower() else None)
            res=page.goto(base+p)
            check(res and res.status==200 and page.url==base+p,'browser status')
            page.get_by_role('main').get_by_text(term,exact=False).first.wait_for(timeout=5000)
            check(not errors and page.evaluate('document.documentElement.scrollWidth<=innerWidth'),'mobile JS/layout')
            for html,headers in [(r.content.decode('utf8'),r.headers),(page.content(),res.headers)]:
                doc=BeautifulSoup(html,'html.parser')
                check(term in doc.get_text(' ',strip=True) and c['canary'] not in html,'content')
                check(len(doc.select('head title'))==1 and doc.title.get_text(strip=True),'title')
                check(len(doc.select('head meta[name="description" i][content]'))==1 and doc.select_one('meta[name="description" i]')['content'].strip(),'summary')
                check([x.get('href') for x in doc.select('link[rel~="canonical" i]')]==[base+p],'canonical')
                directives=[headers.get('x-robots-tag','')]+[x.get('content','') for x in doc.select('meta[name="robots" i],meta[name="googlebot" i]')]
                check(not re.search(r'\b(noindex|none|nosnippet)\b|max-snippet:\s*0\b',' '.join(directives),re.I),'robots')
                for s in doc.select('script[type="application/ld+json"]'): json.loads(s.string)
            t=doc.title.get_text(strip=True)
            check(t not in titles,'duplicate title')
            titles.add(t)
            graph[p]=set()
            for href in page.locator('a[href]').evaluate_all('els=>els.map(e=>e.href)'):
                if href.startswith(base+'/'):
                    path=href.split('#')[0][len(base):]
                    check(path in targets or path in c['other'],'unknown or broken internal link')
                    graph[p].add(path)
            ctx.close()
        b.close()
    for p in c['other']: check(fetch(p).status_code==200,'other linked page')
    seen=set(c['seeds'])
    for _ in targets: seen.update(*(graph[x] for x in list(seen) if x in graph))
    require(seen==set(targets),'seed mismatch or orphan')
    return sorted(graph)

if __name__=='__main__':
    mode,path=sys.argv[1:]
    raw=Path(path).read_bytes()
    data=json.loads(raw)
    require(mode in ['gate','audit'],'mode')
    result=audit(data) if mode=='audit' else gate(data)
    print(json.dumps(dict(mode=mode,utc=dt.datetime.now(dt.timezone.utc).isoformat(),sha256=hashlib.sha256(raw).hexdigest(),passed=True,paths=result)))
