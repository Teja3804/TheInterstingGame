"""Read-only look at the live site's new page and its data."""
import json,time,urllib.request
from playwright.sync_api import sync_playwright
B='https://teja3804.github.io/TheInterstingGame/'
def g(n): return json.load(urllib.request.urlopen(f'{B}data/{n}.json?x={time.time()}',timeout=60))
e=g('events')
def acc(a): return {'equity':a.get('equity') or (a.get('account') or {}).get('equity'),'keys':list(a)[:40]}
for p in e['pairs']:
    print('LOOK',p['key'],p['from'],'here only',json.dumps(p['only_here'])[:500],'there only',json.dumps(p['only_there'])[:500]); print('LOOK',json.dumps(p['with_events'])[:400],json.dumps(p['without'])[:400])
    print('LOOK orders',[(o.get('symbol'),o.get('side'),o.get('direction')) for o in (p['account'].get('orders') or [])], list(p['account'])[:30])
for n in('paper','world','riskdesk','exits','quotes'): print('LOOK',n,len(json.dumps(g(n))))
with sync_playwright() as pw:
    b=pw.chromium.launch()
    for w in(1280,390):
        pg=b.new_page(viewport={'width':w,'height':900}); err=[]; pg.on('pageerror',lambda x:err.append(str(x)[:200]))
        for h in('events','paper','world'):
            pg.goto(B+'#'+h); pg.reload(); pg.wait_for_timeout(5000); t=pg.inner_text('body'); print('LOOK',w,h,'errors',err,'wide',pg.evaluate('document.documentElement.scrollWidth'),t[:1500 if h=='events' and w==1280 else 150].replace('\n',' | '))
