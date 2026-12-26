import yfinance as yf, pandas as pd, time, os
os.makedirs('out',exist_ok=True); S=[s+'.NS' for s in open('syms.txt').read().split()]+['^NSEI']
for iv,per in(('5m','60d'),('60m','730d')):
    fr=[]
    for i in range(0,len(S),20):
        for t in range(3):
            try: x=yf.download(S[i:i+20],period=per,interval=iv,group_by='ticker',auto_adjust=False,progress=False,threads=4); break
            except Exception as e: print('retry',e); time.sleep(20)
        for s in S[i:i+20]:
            if s in x.columns.get_level_values(0):
                z=x[s].dropna(subset=['Close']).reset_index(); z=z.rename(columns={z.columns[0]:'t'}); z['s']=s.replace('.NS',''); fr.append(z[['s','t','Open','High','Low','Close','Volume']])
        time.sleep(2)
    a=pd.concat(fr); a['t']=pd.to_datetime(a.t,utc=True).dt.tz_convert('Asia/Kolkata').dt.tz_localize(None); a['s']=a.s.astype('category')
    for c in('Open','High','Low','Close'): a[c]=a[c].astype('float32')
    a.to_parquet(f'out/y{iv}.parquet',index=False); print(iv,len(a),a.s.nunique(),a.t.min(),a.t.max())
