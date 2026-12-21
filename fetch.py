import yfinance as yf, pandas as pd, requests, time, io, zipfile, os
os.makedirs('out',exist_ok=True)
S=['^INDIAVIX','USDINR=X','CL=F','BZ=F','GC=F','HG=F','^GSPC','^IXIC','^TNX','^HSI','^N225','DX-Y.NYB','^VIX','NIFTY_FIN_SERVICE.NS','NIFTY_MID_SELECT.NS','^NSEMDCP50','^CNXPSUBANK','^NSEI','^NSEBANK','^CNXIT']
fr=[]
for s in S:
    try:
        d=yf.Ticker(s).history(start='2007-01-01',auto_adjust=False); print(s,len(d),d.index.min() if len(d) else None,flush=True)
        if len(d): d=d.reset_index(); d['Date']=pd.to_datetime(d['Date']).dt.date.astype(str); d['s']=s; fr.append(d[['s','Date','Open','High','Low','Close','Volume']])
    except Exception as e: print(s,'ERR',repr(e)[:200])
    time.sleep(1)
pd.concat(fr).to_parquet('out/macro.parquet')
for s in ['RELIANCE.NS','HAVELLS.NS']:
    try: e=yf.Ticker(s).get_earnings_dates(limit=100); print(s,'earnings rows',len(e)); print(e.tail(3)); print(e.head(4))
    except Exception as x: print(s,'EARN ERR',repr(x)[:300])
H={'User-Agent':'Mozilla/5.0','Accept':'*/*'}
for u in ['https://nsearchives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_20261221_F_0000.csv.zip','https://nsearchives.nseindia.com/content/historical/DERIVATIVES/2015/JAN/fo01JAN2015bhav.csv.zip','https://nsearchives.nseindia.com/content/historical/DERIVATIVES/2008/JAN/fo03JAN2008bhav.csv.zip','https://nsearchives.nseindia.com/content/fo/fo_mktlots.csv']:
    try:
        r=requests.get(u,headers=H,timeout=30); print(u,r.status_code,len(r.content))
        if u.endswith('zip') and r.ok:
            z=zipfile.ZipFile(io.BytesIO(r.content)); d=pd.read_csv(z.open(z.namelist()[0])); print(list(d.columns)); print(d.head(2).to_string())
        elif r.ok: open('out/lots.csv','wb').write(r.content)
    except Exception as e: print(u,'ERR',repr(e)[:200])
