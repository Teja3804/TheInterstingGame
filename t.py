"""Keeps only the results dates: symbol, date, time, short description (public NSE data)."""
import gzip,json,os
os.makedirs('out',exist_ok=True)
K={'meet':('bm_symbol','bm_date','bm_timestamp','bm_purpose','bm_desc'),'res':('symbol','broadCastDate','exchdisstime','filingDate','toDate','consolidated')}
for n,k in K.items():
    rows=json.load(gzip.open(f'ev/{n}.json.gz','rt')); out=[]
    for x in rows:
        if n=='meet' and 'result' not in (x.get('bm_purpose','')+' '+x.get('bm_desc','')).lower(): continue
        out.append([(x.get(c) or '')[:140] for c in k])
    with gzip.open(f'out/{n}.json.gz','wt') as f: json.dump(out,f)
    print('LOOK',n,len(rows),len(out),out[:1],os.path.getsize(f'out/{n}.json.gz'))
