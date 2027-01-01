# Read-only: Nifty and Bank Nifty options and futures from NSE's daily files (public prices).
import sys,io,base64,hashlib,datetime as dt
import numpy as np,pandas as pd
sys.path.insert(0,'.')
import nse_src as n
Y=int(sys.argv[1]); N='../nse-data/'
f=pd.read_parquet(N+f'fut_{Y}.parquet',columns=['d']); days=[x for x in sorted(f.d.astype(str).str[:10].unique()) if x>='2024-07-08']
out=[];fut=[];miss=[]
for d in days:
    for a in range(8):
        try:
            raw=n._get(n.contract_path(dt.date.fromisoformat(d))); z=None if raw is None else n._unzip(raw); break
        except Exception as e:
            import time; time.sleep(20*(a+1))
    else: raise SystemExit('gave up '+d)
    if z is None: miss.append(d); continue
    z=n.parse_contracts(z); z=z[z.sym.isin(['NIFTY','BANKNIFTY'])].copy()
    day=pd.Timestamp(d); z['dte']=(z.exp-day).dt.days
    a=z[z.kind=='F']; fut.append(pd.DataFrame({'d':d,'sym':a.sym,'exp':a.exp.dt.strftime('%Y-%m-%d'),'o':a.o,'h':a.h,'l':a.l,'c':a.c,'s':a.s,'n':a.n,'oi':a.oi,'u':a.u}))
    p=a.sort_values('exp').groupby('sym').c.first(); q=z[(z.kind=='O')&(z.dte<=65)&(z.n>0)&(z.c>0)].copy()
    q['p']=q.sym.map(p); away=np.log(q.k/q.p).abs()
    q=q[away<=np.minimum(.03+.022*np.sqrt(q.dte.clip(lower=1)),.14)]
    out.append(pd.DataFrame({'d':d,'sym':q.sym,'exp':q.exp.dt.strftime('%Y-%m-%d'),'k':q.k.astype('float32'),'call':q.call,**{c:q[c].astype('float32') for c in 'ohlcs'},'n':q.n.astype('int64'),'oi':q.oi.astype('int64')}))
def send(tag,t):
    b=io.BytesIO(); t.to_parquet(b,compression='zstd',compression_level=19,index=False); b=b.getvalue(); s=base64.b64encode(b).decode()
    print('LOOK',tag,Y,'rows',len(t),'bytes',len(b),'sha',hashlib.sha256(b).hexdigest(),'missing',miss)
    for i in range(0,len(s),8000): print(f'{tag}{Y}:{i//8000}:{s[i:i+8000]}')
send('IFU',pd.concat(fut,ignore_index=True)); send('IOP',pd.concat(out,ignore_index=True).sort_values(['sym','exp','k','call','d'],ignore_index=True))
