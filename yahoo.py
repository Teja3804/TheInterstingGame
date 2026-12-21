import yfinance as yf,pandas as pd,requests,io,os,time
exec(open('fetch.py').read().split("for s in ['RELIANCE.NS'")[0])
H={'User-Agent':'Mozilla/5.0'}; r=requests.get('https://nsearchives.nseindia.com/content/fo/fo_mktlots.csv',headers=H,timeout=30); open('out/lots.csv','wb').write(r.content)
L=pd.read_csv(io.BytesIO(r.content)); L.columns=[c.strip() for c in L.columns]; col=[c for c in L.columns if 'SYMBOL' in c.upper()][0]; fo=[str(s).strip() for s in L[col] if str(s).strip().replace('&','').replace('-','').isalnum()]
have=open('stocks.txt').read().split(); new=[s+'.NS' for s in fo if s+'.NS' not in have and s not in('Symbol','NIFTY','BANKNIFTY','FINNIFTY','MIDCPNIFTY','NIFTYNXT50')]; print('new',len(new),new)
fr=[];E=[];info=[]
for s in have+new:
    t=yf.Ticker(s)
    if s in new:
        try:
            d=t.history(start='2007-01-01',auto_adjust=False,actions=True).reset_index(); d['Date']=pd.to_datetime(d['Date']).dt.date.astype(str); d['s']=s; fr.append(d)
            i=t.info; info.append(dict(s=s,sector=i.get('sector'),name=i.get('longName'),cap=i.get('marketCap')))
        except Exception as e: print(s,'px',repr(e)[:100])
    for k in range(2):
        try: e=t.get_earnings_dates(limit=100); e=e.reset_index(); e['s']=s; e['Earnings Date']=e['Earnings Date'].astype(str); E.append(e); break
        except Exception as x: time.sleep(3); err=repr(x)[:80]
    else: print(s,'earn',err)
    time.sleep(.6)
pd.concat(fr).to_parquet('out/newpx.parquet'); pd.concat(E).to_parquet('out/earn.parquet'); pd.DataFrame(info).to_parquet('out/info.parquet'); print(len(E),'earnings')
