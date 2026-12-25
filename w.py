import yfinance as yf,pandas as pd,time,os
T="""^GSPC ^NDX ^DJI ^RUT ^VIX ^SOX XLK XLF XLE XLV XLY XLP XLU XLI XLB IGV IBB XBI SMH XME SLX KWEB EEM INDA HYG TLT GLD USO DBA LIT TAN URA COPX PICK
^N225 ^HSI 000001.SS 000300.SS ^KS11 ^TWII ^AXJO ^STI ^JKSE FXI ^FTSE ^GDAXI ^FCHI ^STOXX50E ^BVSP
^TNX ^FVX ^TYX ^IRX DX-Y.NYB INR=X JPY=X CNY=X EURUSD=X GBPUSD=X BRL=X KRW=X AUDUSD=X
CL=F BZ=F NG=F RB=F HO=F GC=F SI=F PL=F PA=F HG=F ALI=F HRC=F ZC=F ZS=F ZL=F ZW=F ZM=F CT=F SB=F KC=F CC=F OJ=F LBS=F BTC-USD
INFY WIT HDB IBN RDY TTM ACN CTSH EPAM JPM GS XOM CVX SHEL BHP RIO VALE FCX NUE MT AA TSLA GM F TM CAT DE LVMUY TEVA VTRS
^NSEI ^NSEBANK ^CNXIT ^INDIAVIX""".split()
fr=[];bad=[]
for s in T:
    for k in range(3):
        try:
            d=yf.Ticker(s).history(start='2006-01-01',auto_adjust=False)
            if len(d)>50:
                tz=str(d.index.tz); d.index=d.index.tz_localize(None).normalize(); d=d.reset_index(); d['s']=s; d['tz']=tz
                fr.append(d[['s','Date','Open','High','Low','Close','Adj Close','Volume','tz']]); break
        except Exception as e: print(s,repr(e)[:80])
        time.sleep(2)
    else: bad.append(s)
    time.sleep(.3)
x=pd.concat(fr); os.makedirs('out',exist_ok=True); x.to_parquet('out/world.parquet',compression='zstd'); print(len(x),'missing',bad)
print(x.groupby('s').agg(a=('Date','min'),b=('Date','max'),n=('Date','size'),tz=('tz','first')).to_string())
