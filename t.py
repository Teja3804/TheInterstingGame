"""Past results dates, results filings and dividends from NSE's public website, one month at a time."""
import requests,time,json,gzip,calendar,os,collections
os.makedirs('ev',exist_ok=True); H={'User-Agent':'Mozilla/5.0','Accept':'application/json,text/plain,*/*'}
def new():
    s=requests.Session(); s.headers.update(H); s.get('https://www.nseindia.com/companies-listing/corporate-filings-board-meetings',timeout=25); return s
s=new(); U={'meet':'https://www.nseindia.com/api/corporate-board-meetings?index=equities&from_date=%s&to_date=%s','act':'https://www.nseindia.com/api/corporates-corporateActions?index=equities&from_date=%s&to_date=%s','res':'https://www.nseindia.com/api/corporates-financial-results?index=equities&from_date=%s&to_date=%s&period=Quarterly'}
bad=collections.Counter()
for n,u in U.items():
    out=[]; cnt={}
    for y in range(2011,2028):
        for m in range(1,13):
            if (y,m)>(2027,2): continue
            a='01-%02d-%d'%(m,y); b='%02d-%02d-%d'%(calendar.monthrange(y,m)[1],m,y); rows=None
            for k in range(3):
                try:
                    r=s.get(u%(a,b),timeout=60)
                    if r.status_code==200: rows=r.json(); break
                    print('LOOK',n,a,r.status_code)
                except Exception as e: print('LOOK',n,a,'ERR',str(e)[:100])
                time.sleep(10*(k+1)); s=new()
            if isinstance(rows,dict): rows=rows.get('data',[])
            if rows is None: bad[n]+=1; rows=[]
            for x in rows:
                x={i:(v[:260] if isinstance(v,str) else v) for i,v in x.items() if v not in(None,'','-')}
                for i in('attachment','sm_isin','xbrl','sysTime','bm_attachment'): x.pop(i,None)
                out.append(x)
            cnt[y]=cnt.get(y,0)+len(rows); time.sleep(1.2)
            if (y,m)==(2024,1) and rows: print('LOOK sample',n,json.dumps(rows[0])[:900])
    with gzip.open(f'ev/{n}.json.gz','wt') as f: json.dump(out,f)
    print('LOOK',n,len(out),cnt,'months failed',bad[n],flush=True)
