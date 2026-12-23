import yfinance as yf,pandas as pd,time,os
os.makedirs('out',exist_ok=True); fr=[];bad=[]
for s in open('stocks.txt').read().split():
    for k in range(3):
        try:
            d=yf.Ticker(s+'.NS').history(period='730d',interval='60m',auto_adjust=False)
            if len(d): d=d.reset_index(); d['s']=s; d['t']=pd.to_datetime(d['Datetime']).dt.tz_convert('Asia/Kolkata').dt.tz_localize(None); fr.append(d[['s','t','Open','High','Low','Close','Volume']]); break
        except Exception as e: err=repr(e)[:80]
        time.sleep(3)
    else: bad.append(s)
    time.sleep(.4)
x=pd.concat(fr); x.to_parquet('out/h60.parquet',compression='zstd'); print(len(x),x.s.nunique(),x.t.min(),x.t.max(),'missing',bad)
