import sys,io,os,time,zipfile,requests,numpy as np,pandas as pd,yfinance as yf
Y=int(sys.argv[1]); os.makedirs('out',exist_ok=True)
days=[d.date() for d in yf.Ticker('^NSEI').history(start=f'{Y}-01-01',end=f'{Y+1}-01-01').index]
B='https://nsearchives.nseindia.com/'; ses=requests.Session(); ses.headers.update({'User-Agent':'Mozilla/5.0','Accept':'*/*'}); log=[]
def get(u):
    for k in range(3):
        try:
            r=ses.get(B+u,timeout=30)
            if r.ok: return r.content
            if r.status_code==404: return None
        except Exception as e: err=repr(e)[:80]
        time.sleep(2+3*k)
    log.append(u); return None
def unzip(b): z=zipfile.ZipFile(io.BytesIO(b)); return pd.read_csv(z.open(z.namelist()[0]),low_memory=False)
F=[];O=[];D=[];P=[]
for d in days:
    m=d.strftime('%b').upper()
    old=f"content/historical/DERIVATIVES/{d.year}/{m}/fo{d:%d}{m}{d.year}bhav.csv.zip"; new=f"content/fo/BhavCopy_NSE_FO_0_0_0_{d:%Y%m%d}_F_0000.csv.zip"
    b=None; is_new=False
    if d>=pd.Timestamp('2024-07-01').date(): b=get(new); is_new=b is not None
    if b is None: b=get(old)
    if b:
        try:
            x=unzip(b)
            if is_new:
                x=pd.DataFrame(dict(inst=x.FinInstrmTp.map(dict(STF='F',IDF='F',STO='O',IDO='O')),sym=x.TckrSymb,exp=pd.to_datetime(x.XpryDt),k=x.StrkPric,t=x.OptnTp,o=x.OpnPric,h=x.HghPric,l=x.LwPric,c=x.ClsPric,s=x.SttlmPric,n=x.TtlTradgVol,val=x.TtlTrfVal/1e5,oi=x.OpnIntrst,doi=x.ChngInOpnIntrst,lot=x.NewBrdLotQty,u=x.UndrlygPric))
            else:
                x.columns=[c.strip() for c in x.columns]
                x=pd.DataFrame(dict(inst=x.INSTRUMENT.str.strip().str[:3].map(dict(FUT='F',OPT='O')),sym=x.SYMBOL,exp=pd.to_datetime(x.EXPIRY_DT,format='%d-%b-%Y',errors='coerce'),k=x.STRIKE_PR,t=x.OPTION_TYP,o=x.OPEN,h=x.HIGH,l=x.LOW,c=x.CLOSE,s=x.SETTLE_PR,n=x.CONTRACTS,val=x.VAL_INLAKH,oi=x.OPEN_INT,doi=x.CHG_IN_OI,lot=np.nan,u=np.nan))
            f=x[x.inst=='F'].sort_values(['sym','exp']).copy(); f['i']=f.groupby('sym').cumcount(); f=f[f.i<3]; f['d']=str(d); F.append(f.drop(columns=['inst','k','t']))
            near=f[f.i==0].set_index('sym'); w=x[(x.inst=='O')&x.sym.isin(near.index)].copy(); w['px']=w.sym.map(near.s); w['fe']=w.sym.map(near.exp)
            w=w[w.exp<=w.fe+pd.Timedelta(days=35)]; w['call']=w.t.astype(str).str[0]=='C'
            g=w.groupby(['sym','call']).agg(oi=('oi','sum'),n=('n','sum'),val=('val','sum')).unstack('call').fillna(0); g.columns=[f"{a}_{'c' if b else 'p'}" for a,b in g.columns]
            e=w[w.exp==w.exp.groupby(w.sym).transform(lambda q:q[q>=pd.Timestamp(d)+pd.Timedelta(days=6)].min() if (q>=pd.Timestamp(d)+pd.Timedelta(days=6)).any() else q.max())]; e=e[(e.oi>0)&(e.s>0)]
            p=e[['sym','exp','k','call','s','c','px','oi','n']].copy(); p['m']=p.k/p.px-1
            def pick(q,call,lo,hi,at):
                z=q[(q.call==call)&(q.m>=lo)&(q.m<=hi)].copy()
                if not len(z): return pd.DataFrame(columns=['sym','k','s'])
                z['a']=(z.m-at).abs(); z=z.sort_values('a').groupby('sym').first(); return z[['k','s']]
            for nm,call,lo,hi,at in(('ac',True,-.04,.04,0),('ap',False,-.04,.04,0),('oc',True,.03,.12,.06),('op',False,-.12,-.03,-.06)):
                z=pick(p,call,lo,hi,at)
                if len(z): g[nm+'_k']=z.k; g[nm+'_s']=z.s
            g['oexp']=p.groupby('sym').exp.first(); 
            for nm,call in(('mc',True),('mp',False)):
                z=p[p.call==call].sort_values('oi').groupby('sym').last(); g[nm+'_k']=z.k
            g['d']=str(d); O.append(g.reset_index())
        except Exception as ex: log.append(f'{d} parse {ex!r}'[:200])
    if d.year>=2010:
        b=get(f"products/content/sec_bhavdata_full_{d:%d%m%Y}.csv") if d.year>=2019 else get(f"archives/equities/mto/MTO_{d:%d%m%Y}.DAT")
        if b:
            try:
                if d.year>=2019:
                    q=pd.read_csv(io.BytesIO(b)); q.columns=[c.strip() for c in q.columns]; q=q[q.SERIES.str.strip()=='EQ']; q=pd.DataFrame(dict(sym=q.SYMBOL.str.strip(),vol=pd.to_numeric(q.TTL_TRD_QNTY,errors='coerce'),dlv=pd.to_numeric(q.DELIV_PER,errors='coerce'),trades=pd.to_numeric(q.NO_OF_TRADES,errors='coerce')))
                else:
                    rows=[l.split(',') for l in b.decode('latin1').splitlines() if l.startswith('20,')]; q=pd.DataFrame([(r[2].strip(),float(r[4]),float(r[6])) for r in rows if len(r)>=7 and r[3].strip()=='EQ'],columns=['sym','vol','dlv']); q['trades']=np.nan
                q['d']=str(d); D.append(q)
            except Exception as ex: log.append(f'{d} dlv {ex!r}'[:200])
    if d.year>=2012:
        b=get(f"content/nsccl/fao_participant_oi_{d:%d%m%Y}.csv")
        if b:
            try: q=pd.read_csv(io.BytesIO(b),skiprows=1); q.columns=[c.strip() for c in q.columns]; q['d']=str(d); P.append(q)
            except Exception as ex: log.append(f'{d} part {ex!r}'[:200])
    time.sleep(.15)
for n,x in(('fut',F),('opt',O),('dlv',D),('part',P)):
    if x: y=pd.concat(x,ignore_index=True); [y.__setitem__(c,y[c].astype(str)) for c in y if n=='part']; y.to_parquet(f'out/{n}_{Y}.parquet',compression='zstd')
print(Y,len(days),'days; files',len(F),len(O),len(D),len(P),'problems',len(log)); print('\n'.join(log[:20])); open(f'out/log_{Y}.txt','w').write(f'{Y} {len(days)} {len(F)} {len(O)} {len(D)} {len(P)}\n'+'\n'.join(log))
