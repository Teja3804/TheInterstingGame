"""Is NSE's newer results filing list readable? Reads samples, saves nothing. Also times the calls."""
import urllib.request,http.cookiejar,json,time
j=http.cookiejar.CookieJar(); op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(j)); op.addheaders=[('User-Agent','Mozilla/5.0'),('Accept','application/json,text/plain,*/*')]
def g(u):
    t=time.time()
    try: b=op.open(u,timeout=60).read(); return b.decode('utf-8','replace'),round(time.time()-t,1)
    except Exception as e: return 'ERR '+str(e)[:120],round(time.time()-t,1)
B='https://www.nseindia.com/'; print('LOOK home',g(B+'companies-listing/corporate-integrated-filing')[0][:20].strip()[:20])
for u in('api/integrated-filing-results?index=equities&from_date=01-10-2026&to_date=31-10-2026','api/integrated-filing-results?index=equities&from_date=01-07-2025&to_date=31-07-2025&type=Integrated%20Filing-%20Financials&page=1&size=5000','api/integrated-filing-results?index=equities&from_date=20-12-2026&to_date=28-12-2026&page=1&size=5000','api/corporate-board-meetings?index=equities&from_date=20-12-2026&to_date=28-12-2026','api/historicalOR/bulk-block-short-deals?optionType=block_deals&from=01-12-2026&to=28-12-2026&csv=true'):
    b,t=g(B+u); 
    try:
        d=json.loads(b); r=d.get('data',d) if isinstance(d,dict) else d; print('LOOK',u[:120],t,'s',len(r),{k:v for k,v in d.items() if k!='data'} if isinstance(d,dict) else '',json.dumps(r[0])[:900] if r else '', json.dumps(r[-1])[:200] if r else '')
    except Exception: print('LOOK',u[:120],t,'s',len(b),b[:300].replace('\n','|'),'...',b[-200:].replace('\n','|'))
    time.sleep(1.5)
