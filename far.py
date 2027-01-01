# Read-only: option prices of strikes a stock was near in the weeks before and has since moved far from.
import sys,io,base64,hashlib,datetime as dt
import numpy as np,pandas as pd
sys.path.insert(0,'.')
import nse_src as n
Y=int(sys.argv[1]); N='../nse-data/'; O='../nse-options/'
f=pd.concat([pd.read_parquet(N+f'fut_{y}.parquet') for y in (Y-1,Y)])
f['m']=f.exp.dt.strftime('%Y-%m'); f=f[f.c>0]; f['p']=np.where(f.n>0,f.c,f.s)
f=f.drop_duplicates(['sym','d','m']).sort_values(['sym','m','d'])
x=pd.read_parquet(O+f'strikes_{Y}.parquet',columns=['d','sym'])
names=set(x.sym.unique()); days=sorted(x.d.unique())
need={}
for (s,m),g in f[f.sym.isin(names)].groupby(['sym','m'],sort=False):
    p=g.p.to_numpy(); d=g.d.to_numpy(); left=(g.exp-pd.to_datetime(g.d)).dt.days.to_numpy()
    for i in np.nonzero(left<=50)[0]:
        w=p[max(0,i-45):i+1]; need[(d[i],s,m)]=(w.min()/1.07,w.max()*1.07,p[i])
out=[];miss=[]
for d in days:
    raw=n._get(n.contract_path(dt.date.fromisoformat(d)))
    if raw is None: miss.append(d); continue
    z=n.parse_contracts(n._unzip(raw)); z=z[(z.kind=='O')&z.sym.isin(names)&(z.n>0)&(z.c>0)]
    m=z.exp.dt.strftime('%Y-%m'); q=[need.get((d,s,e),(0,0,1)) for s,e in zip(z.sym,m)]
    lo,hi,p=(np.array([a[i] for a in q],float) for i in range(3)); k=z.k.to_numpy(float)
    z=z[(k>=lo)&(k<=hi)&(np.abs(np.log(np.maximum(k,1e-9)/p))>.12)]
    out.append(pd.DataFrame({'d':d,'sym':z.sym,'exp':z.exp.dt.strftime('%Y-%m-%d'),'k':z.k.astype('float32'),'call':z.call,'o':z.o.astype('float32'),'c':z.c.astype('float32'),'n':z.n.astype('int32')}))
t=pd.concat(out,ignore_index=True).sort_values(['sym','exp','k','call','d']); b=io.BytesIO(); t.to_parquet(b,compression='zstd',compression_level=19,index=False); b=b.getvalue()
s=base64.b64encode(b).decode(); print('LOOK',Y,'rows',len(t),'bytes',len(b),'sha',hashlib.sha256(b).hexdigest(),'missing',miss)
for i in range(0,len(s),8000): print(f'FAR{Y}:{i//8000}:{s[i:i+8000]}')
